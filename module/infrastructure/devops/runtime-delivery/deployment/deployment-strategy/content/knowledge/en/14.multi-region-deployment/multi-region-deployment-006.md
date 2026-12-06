# Coordinating Changes With Data Replication and Shared Services

## 1. Why Does Multi-Region Deployment Require Coordinating More Than a Single Rollout?

In a multi-region system, each region may run its own application cluster, gateway, cache, and workers, yet the regions typically serve one product together and share portions of data or platform services. A release therefore does not merely swap images in each cluster. It can simultaneously impact:

- Applications running across multiple regions and versions still serving requests.
- Database primaries/replicas, replication mechanisms, and write authority.
- Event brokers, queues, schema registries, and consumers across regions.
- Caches, session stores, object storage, and search indexes.
- Identity providers, secret managers, certificates, DNS, global load balancers, and service meshes.
- Shared services such as payments, notifications, auditing, feature flags, and telemetry.

If each region is updated independently without compatibility rules, one region may emit messages using a new schema while consumers in another region only understand the old schema. A new application may write data before replicas receive it; when traffic shifts to a backup region, applications there might read unsynchronized data. A shared credential or API change can break connectivity in multiple regions simultaneously.

The goal of multi-region change coordination is to ensure **every combination of versions, data, and dependent services can coexist safely throughout the rollout and rollback window**. You must define deployment order, write authority, acceptable replication lag, per-region health gates, and how to handle mid-flight regional failures.

## 2. Identifying Topology and Shared Scope

### 2.1. Common Data Models

| Model | How it works | Coordination points during release |
| --- | --- | --- |
| **Active-Passive** | One primary region accepts writes; a backup region holds a copy and stands ready to be promoted | Prevent standby apps from accepting writes autonomously; check replication lag, writer promotion, and fencing |
| **Single-Writer, Multi-Reader** | One writer serves multiple regions reading from the primary or replicas | Schema changes must stay compatible with writers and readers in all regions; measure read lag |
| **Active-Active** | Multiple regions receive requests and can write concurrently | Requires clear ownership, conflict resolution, idempotency, or partitioned data modeling |
| **Cell/Regional Data** | Each region/cell owns a subset of tenants or data | Must identify which region owns which tenant/record and how ownership transfers on failover |
| **Shared Global Service** | Multiple regions share a central database, queue, identity, or service | Changes can affect the whole system; check capacity and compatibility before rollout |

Do not infer the data model solely from a network diagram. A system with multiple database endpoints is not necessarily active-active; it may have only one writer and multiple read replicas. Document where writes go, where reads go, where events are processed, and how writer authority transfers during failover.

### 2.2. Mapping Components per Region

Before releasing, compile an inventory:

| Component | Region A | Region B | Region C | Shared or dedicated? |
| --- | --- | --- | --- | --- |
| API/worker Deployment | Version and replicas | Version and replicas | Version and replicas | Usually dedicated per cluster |
| Gateway/load balancer | Listeners and routes | Listeners and routes | Listeners and routes | Global policies may be shared |
| Database | Writer/reader/replica | Writer/reader/replica | Writer/reader/replica | Must describe replication topology |
| Queue/event | Brokers, topics, consumers | Brokers, topics, consumers | Brokers, topics, consumers | Can be local or global |
| Cache/session | Endpoints and namespaces | Endpoints and namespaces | Endpoints and namespaces | Must define consistency |
| Secret/certificate | Versions and identities | Versions and identities | Versions and identities | Management source may be shared |
| Feature flags | Provider/cache/revision | Provider/cache/revision | Provider/cache/revision | Must know propagation behavior |
| Observability | Agents and dashboards | Agents and dashboards | Agents and dashboards | Needs unified region/release labels |

For each component, record owner, endpoint, version, dependencies, failure domain, change procedure, and recovery plan. Especially flag services with global blast radius such as identity, DNS, schema registry, payment routing, and secret distribution.

### 2.3. Distinguishing Regional and Global Changes

- **Regional change:** affects only one cluster, region, or cell. For example, changing the image of a Deployment in Region A.
- **Global change:** affects multiple regions or all regions. For example, changing a shared event schema, root certificate, API contract, or DNS policy.
- **Coordinated change:** consists of multiple regional changes that must follow an order under one release record. For example, deploying new consumers in all regions before producers begin emitting new events.

Global changes typically require upfront compatibility checks and separate controlled rollouts. Do not let a pipeline execute all changes concurrently just because they belong to the same release.

## 3. Designing a Version Compatibility Matrix

### 3.1. Why Is Version Skew a Problem?

During rollout, regions rarely switch versions at the exact same moment. Region A may run v2 while Region B still runs v1; some consumers may be upgraded while producers have not changed; database replicas may receive schemas or new data slower than application instances.

Therefore, the release must define supported combinations:

| Component | Combinations to verify |
| --- | --- |
| Application | Can v1/v2 coexist during the rollout period? |
| API | Can old clients/consumers call the new API and vice versa? |
| Database schema | Can the expanded schema serve both v1 and v2? |
| Event/message | Do old/new producers and old/new consumers understand the contract? |
| Cache/session | Are keys, serialization, and session formats compatible? |
| Config/secret | Can regions run different revisions during the transition window? |
| Feature flag | Is flag state uniform or intentionally different by region/cohort? |

Build a **compatibility matrix** before rollout. If a combination is unsupported, establish a transition order ensuring that combination never appears in production.

### 3.2. Expand-Migrate-Contract for Shared Schemas

When multiple regions access a shared database or schema, do not execute a destructive migration right before updating all applications. Use the three-phase workflow:

1. **Expand:** add new columns, tables, indexes, or fields without breaking the current version.
2. **Migrate:** backfill/transform data in rerunnable batches, monitoring locks, replication lag, and invariants.
3. **Contract:** remove old structures only after all regions, workers, clients, and rollback paths no longer need them.

For example, v2 needs a `delivery_window` column. First add it as nullable and let v1 keep running. Next deploy code able to read both old and new data. Backfill data, enable the feature per region where appropriate, and only set `NOT NULL` or drop the old column in a later release after all consumers have transitioned.

Do not run migrations concurrently in each region if those migrations modify the same database. Designate one migration owner with locking/leader election, timeouts, and recorded schema revisions so two pipelines do not execute simultaneously.

### 3.3. API and Event Schema Compatibility

For APIs:

- Add optional fields before requiring clients to send new fields.
- Do not change the meaning of existing fields while old versions still use them.
- Maintain old endpoints/versions during the transition window.
- Verify timeouts, retries, authentication, and authorization across regions.

For events:

- New consumers should read old events.
- Old consumers must ignore new fields if the contract allows, or producers must preserve the old format until all consumers are upgraded.
- Use schema versions and compatibility rules in the schema registry.
- Monitor consumer lag, dead-letter queues, and deserialization failure rates.

Do not emit new events simply because a producer in one region has upgraded if consumers in other regions are not ready yet.

### 3.4. Caches, Sessions, and Object Formats

Frequently overlooked changes:

- Cache keys changing prefixes or serialization formats.
- Session cookies/tokens changing claims or signing keys.
- Object storage changing paths, metadata, or encryption keys.
- Search indexes changing mappings while query services in other regions have not updated.
- Files or blobs written by v2 that v1 workers cannot read.

During the rollout window, maintain the ability to read both old and new formats if regions share access. For signing keys/certificates, deploy trust for the new key before signing with it; revoke the old key only after the overlap period expires and all regions are verified.

## 4. Coordinating With Replication and Write Authority

### 4.1. Measuring Replication Lag Before and During Rollout

Replication lag is the delay between data committed at the source and data readable at a replica. Lag can spike when:

- Backfills or migrations generate heavy write volume.
- The new version increases write rates or emits more events.
- Cross-region networking slows down or disconnects.
- Replicas lack CPU, I/O, or bandwidth.
- Consumers process slowly or backlogs grow.

Track signals suited to the data technology:

- Database replication delay / seconds behind source.
- WAL/binlog/LSN or replication slot lag.
- Replica apply queues and transaction replay rates.
- Event broker consumer lag and dead-letter counts.
- Object replication backlogs and last-synchronized object timestamps.
- Search index refresh/replication delays.

Define lag thresholds based on RPO, business requirements, and failover capability. Do not apply a universal threshold across all systems. If lag exceeds thresholds, halt promotion or shift writes per verified runbook.

### 4.2. Do Not Change Writers Arbitrarily

In active-passive or single-writer topologies, there must be one authoritative writer at a time. Before promoting a backup region:

1. Identify the current writer and replication state.
2. Prevent the old writer from continuing writes if partition risks exist.
3. Use a fencing token/epoch or equivalent mechanism to reject the old writer.
4. Promote the replica following database procedures.
5. Update application endpoints/secrets/connection routing.
6. Verify write/read consistency before opening write traffic.

Changing DNS or connection strings alone without fencing the old writer can cause split-brain: two regions accepting writes concurrently and creating data conflicts.

### 4.3. Active-Active Requires Clear Conflict Rules

If multiple regions write concurrently, a conflict-handling strategy is mandatory:

- Data ownership by tenant/partition/region.
- Version vectors, logical clocks, or timestamps with deterministic rules.
- Conflict-free data types or merge functions where suitable.
- Idempotency keys and deduplication for transactions.
- Reconciliation processes and detection of duplicate writes/lost updates.

Do not assume last-write-wins is always safe. Clock skew, event ordering, and business domains such as payments can mean the newest timestamp is not the correct outcome.

### 4.4. Read-After-Write and Region Switching

After a user writes data in Region A and the next read routes to Region B, B's replica may not have received the commit yet. Choose semantics:

- Route the session back to the writer/data-owning region for a period.
- Use consistency tokens or commit positions to wait for replicas to catch up.
- Read from the writer for operations requiring read-after-write.
- Accept eventual consistency and reflect it clearly in the product.

Do not use an unsynchronized read replica to confirm a recently committed transaction failed, as the user may retry and create duplicate transactions.

## 5. Coordinating With Shared Services

### 5.1. Building a Dependency Graph and Update Order

A release may depend on multiple shared services. Determine ordering from compatibility relationships:

| Component | Common preparation order | Risk if updated out of order |
| --- | --- | --- |
| Schema/database | Expand before app; contract last | Old apps or un-upgraded regions cannot read schema |
| Consumer/event schema | Compatible consumers before producers emit new events | Messages go to dead-letter or get dropped |
| Identity/certificate | Distribute new trust/credentials before switching usage | Widespread TLS/auth failures |
| Cache/session | Support new and old formats during overlap window | Users logged out or cached data unreadable |
| Shared API | Compatible backend/provider before new client/consumer | Requests from old regions fail |
| Feature flag | Provider/rules ready before enabling | Regions evaluate flags differently or fail open unexpectedly |
| Telemetry | Dashboards/alerts and release labels before rollout | Unable to identify failing region/version |

Specific ordering depends on the dependency graph. You may deploy a compatibility adapter first, then switch consumers and producers. Explicitly note which dependencies must be ready globally before any region enables a feature.

### 5.2. Shared Services Are a Separate Blast Radius

A global service can impact every region even if an application is deployed in only one region. Examples:

- A secret manager policy change preventing all Pods from fetching credentials.
- A feature flag provider outage causing multiple regions to fall back to different defaults.
- A global rate limit change blocking requests from multiple regions at once.
- A schema registry compatibility mode change blocking producers/consumers everywhere.
- A payment gateway or identity provider with shared quotas.

For global changes, run separate rollouts, canary the service itself if possible, and maintain a rollback plan that does not depend on the same failing control plane.

### 5.3. Aggregate Capacity and Per-Region Capacity

A shared dependency can experience sudden load spikes when multiple regions roll out together:

- Database connection pools growing as new Pods start concurrently.
- Cold caches increasing queries to the database.
- New queue consumers creating backlogs or reprocessing messages.
- Identity/payment APIs receiving bursts of token/authorization requests.
- Telemetry pipelines receiving extra logs/traces from debug modes.

Limit rollout concurrency by region and by dependency. Do not check only individual cluster capacities; inspect total quotas and capacity of shared services.

## 6. Planning Rollouts by Region and Wave

### 6.1. Do Not Pick the First Region Solely for Low Traffic

The canary region must be small enough to bound blast radius yet representative of meaningful differences. Select the first region based on:

- Architecture and dependencies similar to remaining regions.
- Enough traffic/workloads to generate signal within the observation window.
- Ability to verify critical data flows and integrations.
- Available operations team and support plan during the release window.
- Not coinciding with sensitive business periods or critical batch runs.

Next, include regions with distinct characteristics in subsequent waves: high latency, strict data laws, different cloud quotas, heavy traffic, different client mixes, or local dependencies. A tiny-traffic region may help with smoke tests yet fail to prove load handling or global compatibility.

### 6.2. Example Wave Rollout

~~~text
Wave 0: Lab / pre-production
        |
Wave 1: One canary region with representative traffic
        |
Wave 2: A group of regions with same topology but different workloads
        |
Wave 3: High-traffic regions or unique dependency/latency traits
        |
Wave 4: Remaining regions
        |
Wave 5: Complete, hold rollback window, then contract
~~~

A wave is a deployment group, not necessarily a single region. You can roll out one region sequentially or multiple regions with independent blast radii in parallel. Increase concurrency only when global dependencies have enough capacity and each region can be halted individually.

### 6.3. Per-Region Release Manifest

Each region needs a record containing:

- Release ID, image digest, and build provenance.
- App version and config revision.
- Schema revision and event schema version.
- Secret/certificate references and versions.
- Feature flag state and cohort.
- Region/cluster, wave, deployment timestamp, and approver.
- Replication lag, health gates, and smoke test results.
- Route revision and rollback target.

Example structure:

~~~yaml
release:
  id: orders-2.8.0-build-2410
  image: registry.example.com/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
  app_version: 2.8.0
  schema_revision: 42
  event_schema_revision: 7
  config_revision: orders-prod-r21
  regions:
    ap-southeast-1:
      wave: 1
      state: canary
    eu-west-1:
      wave: 2
      state: pending
~~~

This is illustrative metadata, not a manifest to apply directly. Do not record secret values in release records. Store records in an audited system linked to pipeline runs.

### 6.4. Per-Wave Coordination Workflow

1. Check global dependencies and compatibility matrix.
2. Verify target region has quotas, capacity, routes, and credentials.
3. Deploy app with new features OFF if behind a feature flag.
4. Check readiness, synthetic requests, and local dependencies.
5. Confirm replication lag, consumer lag, and schema compatibility.
6. Open a small cohort/traffic share in the region.
7. Compare metrics by region, version, and business flow.
8. Promote only when both regional and global gates pass.
9. Record wave state and prepare the next wave.

If a wave enters HOLD, dependent waves must stop. Do not let a pipeline continue on schedule while a region lacks sufficient evidence.

## 7. Regional and System-Wide Health Gates

### 7.1. Regional Gate

Each region must verify:

- Pod/instance Ready, restarts, scheduling, and resource saturation.
- Gateway routes, TLS, DNS, and synthetic requests originating from that region.
- API error rate, p95/p99 latency, and throughput.
- Database connections, local replica lag, and read/write consistency.
- Queue lag, consumer health, and event deserialization failures.
- Local dependencies and external APIs within quota/latency bounds.
- Business KPIs and data integrity for the region's cohort.

### 7.2. Global Gate

An individual region can look healthy while the overall system degrades. Monitor:

- Global request success and latency by user origin.
- Total write rate, database primary load, and cross-region replication lag.
- Total queue lag, event throughput, and duplicate events.
- Shared API quotas, rate limits, and identity/payment errors.
- Global load balancer distribution and failover rates.
- Duplicate/conflicting data or cross-region reconciliation mismatches.
- Total reserve capacity if one region must absorb another region's traffic.

### 7.3. PASS, HOLD, and ABORT

| State | Condition | Action |
| --- | --- | --- |
| **PASS** | Regional and global metrics pass; replication/data compatibility pass; sufficient samples | Promote to next wave |
| **HOLD** | Missing telemetry, rising replication lag, unstable dependency, or insufficient sample size | Hold current wave, do not expand |
| **ABORT/ROLLBACK** | Data loss, split-brain, widespread auth errors, critical SLO breach, or uncontrolled side effects | Stop promotion, isolate region, and run recovery runbook |

Set thresholds based on SLOs, RPO/RTO, and each system's baseline. Do not apply one latency or replication lag threshold across all regions.

## 8. Orchestrating Deployments on Kubernetes and Cloud

### 8.1. Separating Contexts and Releases per Cluster

With multiple Kubernetes clusters, pipelines must explicitly target context/cluster before every operation. Example read commands:

~~~bash
kubectl config get-contexts
kubectl --context=cluster-ap-southeast-1 -n prod rollout status deployment/orders --timeout=5m
kubectl --context=cluster-ap-southeast-1 -n prod get pods -l app=orders -o wide
kubectl --context=cluster-eu-west-1 -n prod rollout status deployment/orders --timeout=5m
kubectl --context=cluster-eu-west-1 -n prod get pods -l app=orders -o wide
~~~

Context names are examples; substitute verified contexts. Do not rely on the shell's default context for production operations. Every step must log cluster, namespace, release ID, and operator.

### 8.2. Per-Region Kustomize Overlays

One way to manage configuration is a shared base with per-region overlays:

~~~text
deploy/
  base/
    deployment.yaml
    service.yaml
  overlays/
    ap-southeast-1/
      kustomization.yaml
    eu-west-1/
      kustomization.yaml
~~~

Overlays can customize endpoints, replicas, resources, topology spread, storage classes, or region labels. Do not copy full manifests into independent copies when a shared base works; drift across regions becomes hard to detect. Still, every regional difference must be explicitly declared and reviewed.

Example image section in an overlay:

~~~yaml
images:
  - name: registry.example.com/orders
    newName: registry.example.com/orders
    digest: sha256:REPLACE_WITH_APPROVED_DIGEST
~~~

Replace the placeholder digest with the approved digest. Inspect rendered output for each overlay before the GitOps controller syncs.

### 8.3. Orchestration via Pipeline/GitOps

Pipelines should use a state machine or release controller recording per-region states:

~~~text
PENDING
  -> PRECHECKED
  -> DEPLOYED
  -> HEALTHY
  -> CANARY
  -> PROMOTED
  -> COMPLETE

Exception branches:
  HEALTHY -> HOLD
  CANARY -> ABORTED
  PROMOTED -> ROLLBACK_REQUIRED
~~~

Allow state transitions only when corresponding gates pass. Ensure idempotency so pipeline retries do not deploy or migrate twice. Limit concurrent region rollouts and lock the release so two pipelines cannot modify the same resource or schema simultaneously.

### 8.4. Do Not Let the Control Plane Become a Single Point of Failure

If a release orchestrator or GitOps control plane in one region coordinates all regions, its failure can block or corrupt system-wide rollouts. Ensure:

- Durable, audited release state storage.
- A mechanism to pause/freeze all waves.
- Separation of regional deploy permissions and global promotion permissions.
- A way to verify actual state if the control plane loses connectivity.
- Avoiding infinite automatic retries of non-idempotent changes.

## 9. Handling a Regional Failure Mid-Rollout

### 9.1. Freeze Promotion Before Fixing

When one region fails:

1. Pause the current wave and dependent waves.
2. Record release ID and app/config/schema revisions for every region.
3. Determine what traffic and data passed through the failed region.
4. Identify current writer/consumer ownership.
5. Check whether remaining regions have capacity if traffic must shift.
6. Choose rollback, roll forward, or isolating the region based on root cause.

Do not rush to roll back every region if the fault is confined to one local route. Conversely, if the fault lies in a schema or shared service, do not restrict mitigation to one region.

### 9.2. Failover During Rollout

If the primary region fails while the standby region runs an older version:

- Verify standby has schema/API/event compatibility with current data.
- Check replication lag and determine how much data may not be replicated yet.
- Fence the old writer before promoting the new writer.
- Update routing and connection endpoints per runbook.
- Monitor request retries, idempotency, and ambiguous transactions.
- Halt rollout of the new version until topology stabilizes.

Do not concurrently fail over the database, switch routes, and keep rolling out the app without establishing dependency order. Changing multiple layers at once obscures root causes and raises split-brain risk.

### 9.3. Network-Isolated Region

When connectivity breaks between regions:

- Determine which region retains write authority and active consistency policy.
- Prevent both sides from accepting writes if the system lacks multi-writer conflict resolution.
- Restrict certain operations or switch to read-only if business rules permit.
- Monitor queues/outboxes for replay after connectivity returns.
- Upon reconnection, reconcile replication, event ordering, and duplicates before reopening full traffic.

### 9.4. Failback After an Incident

Failback is not simply pointing DNS back to the old region. Perform:

1. Verify the old region has recovered and runs the right version/config.
2. Synchronize data from the current writer back to the old region.
3. Check replication lag is 0 or within approved thresholds.
4. Fence and transfer writer ownership per procedure.
5. Shift traffic incrementally, verifying sessions and read-after-write.
6. Monitor business KPIs and retain a fallback path if failback fails.

## 10. Multi-Region Rollback: App, Routing, and Data Are Three Separate Actions

### 10.1. Per-Region Application Rollback

You can revert one region to the previous image/config if:

- The old artifact remains available.
- Current schema and data are compatible with old code.
- Event producers/consumers remain compatible.
- Old secrets/certificates have not been revoked.
- That region does not hold exclusive writer ownership needed differently.

Rolling back one region can extend version skew longer than planned. Document supported duration and version bounds; do not leave an old region running indefinitely once a contract is retired.

### 10.2. Routing Rollback

Shifting traffic away from a failed region only changes the path. It does not automatically stop workers, undo messages, or restore data. Inspect:

- In-flight requests and connection draining.
- CronJobs, schedulers, and consumers in the isolated region.
- Sessions, caches, and client retries.
- Route revisions, DNS TTL, and global load balancer health.

### 10.3. Schema and Data Rollback

Destructive migrations cannot always be reversed safely. If data has been written in a new format:

- Prefer rolling forward if code can be fixed to handle current data.
- Use backups/PITR only after assessing RPO, newly created data, and cross-region impact.
- Reconcile queues/events and external systems after restore.
- Do not restore an old replica over a new writer without understanding replication lineage.

### 10.4. Keeping the Rollback Window Long Enough

The rollback window must cover:

- Deployment time across all regions.
- Batch, billing, reconciliation, and event replay cycles.
- Detection time for rare bugs.
- Time for replication to catch up and verify consistency.
- Recovery time for regions or dependencies.

Contract schemas, delete old artifacts, or revoke old credentials only after all regions are complete and data owners confirm zero remaining dependencies.

## 11. Case Study: Releasing orders v2.8 Across Three Regions

**Context:** `orders` runs in `ap-southeast-1`, `eu-west-1`, and `us-east-1`. The database has a writer in `ap-southeast-1` and read replicas in the other two regions. Queues have consumers in each region. v2.8 adds the `delivery_window` field and event schema revision 7.

### 11.1. Pre-Release

1. Confirm v1 reads the schema after adding `delivery_window` as nullable.
2. Deploy consumers capable of reading both old and new event schemas across all regions.
3. Verify registries, secrets, certificates, feature flags, and telemetry in all three regions.
4. Check database replication lag and queue consumer lag.
5. Record per-region release manifests and designate the migration owner.
6. Finalize RPO/RTO, HOLD/ABORT thresholds, and wave stop authority.

### 11.2. Wave Deployment

| Wave | Region | Scope | Condition before next wave |
| --- | --- | --- | --- |
| 0 | Pre-production | Test migrations, events, failover, and rollback | Compatibility matrix passes |
| 1 | ap-southeast-1 | Canary fraction of traffic, as this is the writer region | Write/read, queues, latency, and data integrity pass |
| 2 | eu-west-1 | Deploy v2, check read replica and consumers | Replication lag within threshold, read path accurate |
| 3 | us-east-1 | Deploy v2 and verify latency/consumers | Regional/global gates pass |
| 4 | All three | Enable feature by cohort then expand | Business KPIs and reconciliation pass |

Region ordering is illustrative. If the writer region does not have the smallest blast radius, another region may serve as canary first, provided topology and write authority are checked. Do not pick the first region solely based on low traffic.

### 11.3. If Region B Fails After Deployment

1. Halt promotion of remaining regions.
2. Determine whether Region B failed in app, consumer, routing, or replica.
3. If only the app failed and schema stays compatible, roll back Region B's app.
4. If consumers failed, pause consumers and retain messages in the queue.
5. If replication lag breaches thresholds, do not route write traffic to B.
6. Verify already-processed data and events before resuming.
7. Continue waves only after regional/global gates pass again.

## 12. Multi-Region Release Coordination Runbook

### Phase A – Preparation

- Lock release ID, digest, config, schema, and event schema.
- Build dependency graph, compatibility matrix, and ownership.
- Confirm replication topology, writer, and failover/fencing.
- Check quotas/capacities per region and shared services.
- Define waves, guardrails, sample size, RPO/RTO, and rollback window.

### Phase B – Compatibility Expansion

- Deploy compatible consumers/APIs before producers/clients if needed.
- Expand schemas and verify all replicas.
- Distribute new secret/certificate trust before switching credentials.
- Update cache/session readers to read both old and new formats.
- Verify telemetry, dashboards, and alerts by region/release.

### Phase C – Wave-by-Wave Rollout

- Deploy candidate with features OFF or small traffic.
- Check readiness, smoke tests, and dependencies.
- Monitor replication lag, event lag, and regional/global metrics.
- Enable features or ramp traffic per gates.
- Record release state per region; do not promote when any gate holds.

### Phase D – Completion and Contract

- Confirm all regions reached release targets.
- Reconcile data, events, queues, and business KPIs.
- Retain old versions/configs/credentials throughout the rollback window.
- Contract schemas and remove compatibility code only after approval.
- Update release records and post-deployment review.

## 13. Practice: Coordinating Changes With Replication and Shared Services

**Context:** An `orders` service runs in three regions sharing one database writer and two read replicas. The new release changes schema, event contract, and payment adapter credentials. Learners must design the deployment sequence so old regions do not lose serving capability.

### Part A – Mapping

1. Diagram the active-passive/single-writer topology and replication paths.
2. List app, database, queue, consumer, payment, identity, secrets, and routing per region.
3. Flag global dependencies and owners.
4. Identify existing versions and combinations that must be supported.

**Deliverables to record:** topology map, dependency graph, and compatibility matrix.

### Part B – Ordering Changes

1. Identify which migrations must Expand first.
2. Identify which consumers must understand the new event schema before producers.
3. Determine when to distribute new credentials/certificates.
4. Choose migration owner and locking mechanism.
5. Build regional wave rollouts justified by representativeness and blast radius.

**Deliverables to record:** change sequence, owner, gates, and rollback target per step.

### Part C – Rehearsing Rollout and Replication

1. Deploy candidate in the canary region with feature OFF.
2. Monitor replication lag, read-after-write, and consumer lag.
3. Open small traffic and verify business KPIs.
4. Simulate replication lag breaching thresholds or consumer failures.
5. Pause the wave and define conditions to resume.

**Deliverables to record:** before/after metrics, propagation times, per-region states, and PASS/HOLD decisions.

### Part D – Rehearsing Failover and Rollback

1. Simulate the writer region losing connectivity.
2. Define fencing, standby promotion, and route updates.
3. Verify the standby's app version can read current schemas/events.
4. Simulate single-region rollback and reconcile data.
5. Write a failback plan and conditions to reopen rollout.

**Completion criteria:** learners demonstrate the coordination order across app/schema/event/shared services; distinguish regional and global gates; control writer ownership and replication lag; and handle mid-rollout regional failure without causing split-brain or data loss.

## 14. Pre-Deployment Multi-Region Checklist

### Topology and Compatibility

- [ ] Active-passive, single-writer, active-active, or cell ownership identified.
- [ ] Per-region inventory and dependency graph exist.
- [ ] Compatibility matrix covers app/API/schema/event/cache/session.
- [ ] Version skew budget and old-version deprecation deadline exist.
- [ ] Migrations have an owner, locking, and an Expand-Migrate-Contract plan.

### Replication and Data

- [ ] Writers and write authority per region are defined.
- [ ] Replication lag and consumer lag have metrics/alerts.
- [ ] Fencing/epoch exists to prevent split-brain on writer promotion.
- [ ] Read-after-write and consistency behaviors are defined.
- [ ] Idempotency, deduplication, and reconciliation exist for events/transactions.
- [ ] Backup/PITR, RPO/RTO, and restore tests have been verified.

### Shared Services

- [ ] APIs, identity, payments, secrets, certificates, caches, and telemetry are evaluated.
- [ ] Shared services have capacity for concurrent rollout and failover traffic.
- [ ] Consumers are compatible before producers emit new contracts.
- [ ] Feature flag/config propagation per region is observable.
- [ ] Global changes have dedicated rollout/rollback plans.

### Rollout and Recovery

- [ ] Waves, release manifests, and per-region states exist.
- [ ] Canary region is representative; unique regions have verification waves.
- [ ] Regional and global health gates are defined.
- [ ] System-wide promotion pause/freeze mechanism exists.
- [ ] Failover/failback are rehearsed without causing split-brain.
- [ ] App, routing, and data rollbacks are treated as separate actions.
- [ ] Rollback window is long enough before contracting or revoking old artifacts/credentials.

**Key takeaway:** safe multi-region deployment depends on change ordering and compatibility for as long as multiple versions coexist. Prepare schemas, event consumers, and shared services before enabling features; measure replication lag and keep write authority unambiguous; roll out in waves with both regional and global gates; and contract only once all regions finish, data is reconciled, and the rollback window closes.
