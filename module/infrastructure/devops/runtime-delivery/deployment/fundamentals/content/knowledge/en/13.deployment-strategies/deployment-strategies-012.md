# Comparing Deployment Strategies for Stateful or Shared-Data Applications

When an application holds state in memory, writes to a database, processes messages, or shares storage with other components, deploying a new version is more complex than swapping a pool of stateless containers. During rollout, old and new versions may run concurrently, read/write the same data, or process the same work. If they are incompatible, the system risks data loss, overwritten results, duplicate message processing, or being unable to roll back to the previous version.

Therefore, deployment strategy selection must rest on **how state is stored and shared**, **cross-version compatibility**, **impact scope during traffic shifts**, and **data recoverability**. No rollout strategy guarantees safety on its own if schemas, message formats, sessions, or background jobs are incompatible.

## 1. Identifying Where State Resides

Before picking a strategy, distinguish the types of state an application uses:

| State Type | Examples | Risk During Version Replacement |
|---|---|---|
| Instance in-memory state | Temporary carts, local sessions, RAM caches, counters | Lost when instances are replaced; does not migrate automatically to new instances |
| Shared persistent state | Databases, object storage, files on shared volumes | Old and new versions may read/write the same data under conflicting rules |
| Message-borne state | Queues, event logs, in-flight messages, dead-letter queues | New producers may emit messages old consumers cannot parse; retries can trigger duplicates |
| Coordination state | Leader leases, locks, scheduler state, checkpoints | Two versions may claim the same role or drop work during handoff |
| Client-side state | Cookies, tokens, local storage, WebSocket connections | Clients may continue sending payloads using old protocols or schemas |
| Distributed cache state | Redis, distributed caches, search indexes | Keys, serialization formats, or invalidation rules change between versions |

An application is called stateless at the request-handling tier when instances need no unique in-memory session state to serve the next request. That does not mean the whole system has no state: databases, queues, and caches remain stateful dependencies that must be managed during deployment.

## 2. Why Must Old and New Versions Be Compatible During Transition?

In rolling updates, canaries, or blue-green deployments sharing a database, two application versions can coexist simultaneously. One version may write data using the new schema while the other understands only the old schema.

For example, version `2.4` reads column `full_name`; version `2.5` switches to `first_name` and `last_name`. If a migration drops `full_name` at rollout start, remaining `2.4` replicas fail. If `2.5` writes only the two new columns, rolling back to `2.4` leaves old code reading empty or stale data.

Before rollout, build a compatibility matrix:

| Producer/Writer | Consumer/Reader | Question to Verify |
|---|---|---|
| Old app | Current schema | Does current operation stay intact? |
| New app | Current schema | Can the new version run before migration completes? |
| Old app | Expanded schema | Do new columns or indexes affect old code? |
| New app | Expanded schema | Can new code read/write both old and new structures properly? |
| Old consumer | New message | Can old consumers ignore new fields or handle the new format? |
| New consumer | Old message | Can new consumers still parse messages sitting in queues? |

A rollout is safe only when every version combination capable of coexisting during transition is supported, or the system isolates them so they never touch the same data concurrently.

## 3. Comparing Deployment Strategies

Common strategies vary in coordination overhead and risk when applications hold state:

| Strategy | Replacement Method | Advantages for Stateful Systems | Risks and Prerequisites |
|---|---|---|---|
| Recreate | Stop old version, then start new version | Prevents two versions writing concurrently during cutover; straightforward for exclusive workloads | Incurs downtime; must stop work safely, persist state, and plan recovery |
| Rolling update | Replace instances in waves | Preserves serving capacity; limits instances replaced at once | Old/new coexist; schemas, messages, and sessions must be compatible |
| Blue-green | Build new environment in parallel, then shift traffic | Validates new environment before cutover; keeps old environment as rollback path | Both environments may touch shared data; avoid dual writes and control side effects |
| Canary | Shift a fraction of traffic or workload to new version | Limits blast radius and observes behavior under live load | Both versions coexist; needs traffic segmentation, compatible data, and reliable metrics |
| Shadow traffic | Duplicate requests to new version without exposing outputs | Validates new code against live-like requests prior to serving | Must block writes/side effects or isolate data; requests may hold sensitive info |
| Phased migration | Transition schemas/data in batches or steps | Controls large data changes with checkpoints | Lengthens transition; requires dual-read/write management, reconciliation, and phase state |

Recreate can suit workers or services with in-memory state that can stop and restart cleanly. Rolling fits when versions are compatible and instances can swap incrementally. Blue-green helps validate an environment independently, yet neither creates a separate database nor guarantees data rollback. Canary caps traffic scope, though if the new version writes incompatible data, even a tiny slice of traffic can irreversibly alter shared state.

## 4. Recreate: Full Stop Before Starting the New Version

Recreate stops old instances before starting new ones. During the transition, the service may have zero instances serving requests. This avoids two versions running and writing data together, at the cost of downtime and managing in-flight work.

Recreate can fit when:

- The workload has a single instance or exclusive leader.
- Old and new versions cannot read/write data concurrently.
- In-flight work can finish or checkpoint prior to stopping.
- A maintenance window is acceptable and clients implement proper retries.
- New version startup can be verified before reopening traffic.

The workflow should stop accepting new work, drain requests/messages, save checkpoints, verify state is persisted, stop the old version, and then start the new one. If the new version fails to start, know how to restart the old version and whether schemas/data remain compatible.

Recreate does not undo data changes automatically. If a destructive migration runs before the new version starts, restarting the old version may still fail. Separate destructive migrations from process replacement or have tested restore/roll-forward plans.

## 5. Rolling Update: Replacing Batches of Instances

Rolling updates launch new instances in batches, wait for readiness, and only then terminate old instances. This retains partial capacity throughout rollout and suits multi-replica services.

For stateful systems, watch:

- **Schema compatibility:** old and new versions can run side by side during rollout.
- **Sessions:** local sessions must move to a shared store, or clients must tolerate reconnecting/re-authenticating.
- **Message processing:** old and new consumers must understand queued messages; avoid unintended concurrent processing of the same job.
- **Cache formats:** serialization or cache key changes need a compatibility phase and explicit invalidation.
- **Capacity:** concurrent old and new instances can increase database connections, memory, CPU, and consumer counts.
- **Shutdown:** old instances must drain requests and checkpoint work before exiting.

For example, a Kubernetes `Deployment` uses `maxSurge` to add extra new Pods and `maxUnavailable` to bound simultaneous replacements. Those parameters manage Pod capacity; they do not automatically solve schema compatibility or write locking.

Rolling works when the application is engineered for temporary version overlap. Otherwise, use Recreate or prepare a compatibility transition phase beforehand.

## 6. Blue-Green: Parallel Environments, Potentially Shared State

Blue-green creates a new green environment while blue keeps serving. Once green is verified, traffic switches to green while blue stays up during the rollback window.

For stateful applications, define which environment may write to each data source:

- If blue and green write to the same database, the schema must support both versions.
- If each environment has its own database, plan synchronization, replication, data cutover, and the authoritative source of truth.
- If both consume the same queue, prevent duplicate message processing or side effects from the inactive environment.
- If sessions reside in blue's memory, switching traffic to green drops sessions or forces re-login.
- If caches are shared, formats and invalidation rules must stay compatible throughout the rollback window.

A safe option runs green in read-only or side-effect-blocked mode during validation. Once green passes gates, transfer write/consumer authority in an explicit order before switching traffic. Keeping blue up does not mean blue may continue mutating data post-cutover.

Rolling back to blue is safe only if blue can read data created by green and no breaking migration occurred. Otherwise, execute a roll-forward or dedicated data recovery procedure.

## 7. Canary: Bounding Traffic While Protecting Shared Data

Canary routes a portion of requests, tenants, or users to the new version. Operators compare error rates, latency, and business outcomes against baseline before expanding.

Canary limits exposed users, yet does not automatically isolate data mutations. A canary request can update a shared record that the old version reads moments later. Therefore:

- Keep schemas and message formats compatible with the old version.
- Decide whether canary is allowed to write or stays read-only initially.
- For side effects, use idempotency and auditing to track executed actions.
- Do not route canary requests to execute the same business operation twice without deduplication.
- Compare metrics by version so canary faults are not masked by aggregate numbers.
- Define stop criteria and traffic-reversal procedures before starting.

Canary can pair with feature flags or tenant segmentation. Still, if tenants share data or cross-interact, traffic boundaries do not equal data boundaries. Assess data relationships before treating a canary cohort as isolated.

## 8. Shadow Traffic: Testing Without Producing Side Effects

Shadow traffic mirrors production requests to the new version to compare responses or measure performance without returning shadow responses to users. This helps catch compatibility issues prior to cutover.

For stateful systems, shadow requests must be tightly controlled:

- Run the shadow version read-only or against isolated databases/caches.
- Block emails, payments, webhooks, messages, jobs, or any external side effects.
- To compare write paths, use data copies or simulated environments—never write alongside production.
- Strip or mask sensitive data per policy before mirroring requests.
- Keep correlation IDs for output comparison without leaking raw payloads.
- Measure response diffs, queries, latency, and errors without overloading shared dependencies.

Simply duplicating HTTP requests without disabling writes lets shadow deployments create duplicate orders, charges, or notifications. Build explicit shadow-mode protections into the application and audit libraries, consumers, and dependencies for side effects.

## 9. Changing Databases via Expand-and-Contract

When schemas change, separate adding new structures from deleting old ones. The expand-and-contract pattern lets old and new versions run together during transition.

A typical sequence:

1. **Expand:** add new columns, tables, or indexes without breaking old code.
2. **Deploy compatibility code:** new application code understands both old and new structures; dual-write during transition if required.
3. **Backfill:** migrate legacy data in batches with checkpoints, load throttling, and idempotent reruns.
4. **Validate:** verify row counts, aggregates, foreign keys, and business invariants.
5. **Switch reads/writes:** shift traffic gradually to the new structures while tracking errors and performance.
6. **Observe rollback window:** confirm no old consumers remain and the new version is steady.
7. **Contract:** drop old columns, tables, or indexes in a separate change once no dependencies remain.

```mermaid
flowchart TD
    A[Old schema] --> B[Expand: add new schema]
    B --> C[Deploy code compatible with old and new]
    C --> D[Batch backfill]
    D --> E[Validate and reconcile]
    E --> F[Switch reads/writes to new schema]
    F --> G[Rollback window ends and consumers verified]
    G --> H[Contract: remove old schema]
```

Use dual-writes cautiously. Writing to two places without transactions or reconciliation risks succeeding in one store and failing in the other. Consider transactional outbox, CDC, idempotent retries, or a single canonical source of truth to prevent divergence.

Not every change needs dual-writes. If the new schema can be derived from legacy data or the app can read both formats temporarily, pick the simplest approach that preserves compatibility and recoverability.

## 10. Version-Compatible Messages, Events, and Consumers

In asynchronous systems, producers and consumers may deploy at different times. Queued messages emitted by an old producer might be handled by a new consumer, or vice versa.

Core principles:

- Prefer compatible schema evolution: add optional fields with sensible defaults, keep existing field semantics intact, and never repurpose old fields.
- Consumers should ignore unknown fields where formats and contracts permit.
- Producers stop emitting legacy formats only after old consumers are gone and legacy backlogs are drained.
- Include schema versions or event type versions when formats must be distinguished.
- Use idempotency keys and deduplication for side-effecting messages.
- Verify dead-letter queues and replayability before switching consumers.

For breaking changes, publish new event versions in parallel during transition, use adapters, or introduce new topics/queues and migrate consumers step by step. Avoid letting two consumers process the same business event without explicit partitioning or idempotency.

## 11. Sessions, Caches, and In-Memory State

An application may hold sessions, temporary carts, workflows, or caches in per-instance RAM. Replacing instances drops that state unless persisted or transferred.

Design options:

- **Externalize state:** store sessions/workflows in a shared database or distributed cache.
- **Stateless tokens:** use signed tokens so clients carry needed state, with appropriate TTLs and revocation.
- **Sticky sessions:** pin clients to an instance temporarily; remember instances can still terminate and sticky routing does not prevent data loss.
- **Graceful drain:** stop accepting new sessions, let active ones finish, or signal clients to reconnect.
- **Versioned serialization:** when serializing state into caches/stores, ensure old and new versions can deserialize it during transition.
- **Cache namespaces:** introduce new key/version namespaces on format changes, then transition and expire old caches safely.

Sticky sessions merely reduce cross-instance hops; they do not replace durable storage. If a new version changes session layouts, support reading both formats or expire sessions proactively with notice.

## 12. StatefulSets, Volumes, and Workloads with Stable Identities

Some workloads require stable identities, ordered startup, or dedicated volumes, such as database nodes, brokers, or distributed storage engines. Kubernetes `StatefulSet` provides stable Pod identities and dedicated `PersistentVolumeClaim` bindings per replica, yet does not automatically make upgrades safe.

Before rolling out a stateful workload:

- Confirm upgrade ordering and application quorum/replication rules.
- Verify protocol compatibility between old and new node versions.
- Validate backups, snapshots, and volume restore procedures.
- Check whether volumes can reattach across nodes or have topology constraints.
- Inspect partitions, leader election, replication lag, and cluster health before each step.
- Never replace multiple nodes concurrently if doing so breaks quorum or drops redundancy below thresholds.
- Prepare procedures to halt rollout and recover a node if an upgrade fails.

For database clusters, upgrade order often depends on primary/replica roles and cross-version replication limits. Follow vendor-supported upgrade procedures; never apply generic rolling updates to stateful clusters without checking their compatibility matrix.

## 13. Selecting a Strategy by System Characteristics

Use these questions to pick a strategy:

1. **Can two versions run concurrently?** If not, consider Recreate or a controlled-downtime switchover.
2. **Does state live in instance memory?** If yes, externalize state, drain, or accept notified session resets.
3. **Do both versions read/write the same schema?** If not yet, run expand-and-contract or phased migrations before rollout.
4. **Are there message backlogs or independent producers/consumers?** If yes, check schema evolution and upgrade ordering.
5. **Can traffic scope be limited?** If yes, Canary catches defects safely; otherwise use tightly gated cutovers.
6. **Can an independent environment be built?** If yes, Blue-Green eases pre-cutover checks, while still requiring shared-data controls.
7. **Are there irreversible side effects?** If yes, Shadow must block side effects; Canary needs bounds and idempotency.
8. **Are ordering or quorum required?** If yes, upgrade node-by-node/role-by-role per the stateful system's guide.
9. **Is rollback safe for written data?** If not, prepare roll-forward, restore, or compensation rather than relying solely on old images.

## 14. Illustrative Selection Matrix

| System Characteristics | Typically Suitable Strategy | Key Prerequisites |
|---|---|---|
| Stateless API, multiple replicas, compatible schema | Rolling or Canary | Solid readiness, ample capacity, per-version metrics |
| Service with local sessions | Recreate with drain, or Rolling after externalizing sessions | Shared session store or controlled reconnects |
| Stateful app sharing a database | Rolling/Canary after expand-and-contract; Blue-green if data compatible | Compatibility matrix, phased migrations, write controls |
| Queue-processing worker | Rolling or Recreate per consumer group | Draining, proper ACK/NACK, idempotency, compatible message schemas |
| Database/broker cluster | Stateful upgrade by node/role | Quorum, replication, backups/restores, vendor-supported steps |
| Major change needing live-request checks | Shadow first, then Canary or Blue-green | Block writes/side effects in shadow, sanitize sensitive data |
| Incompatible change with acceptable downtime | Recreate or maintenance-window migration | Backups/restores, stop writers, tested recovery plan |

This is an initial selection guide. Real architectures often combine strategies: shadow to verify, expand schemas, canary a request subset, roll out the remainder, and contract schemas after the rollback window.

## 15. Example: Upgrading an Ordering Platform with Database and Queue

Suppose the platform runs `orders-api`, `order-worker`, PostgreSQL, and a queue. The new version adds `delivery_window` to orders and adds a field to the `OrderCreated` event.

A phased plan could be:

1. **Prepare schema:** add nullable `delivery_window` column without removing old fields.
2. **Prepare consumers:** deploy workers capable of reading both old and new events; handle the new field when present.
3. **Deploy compatible API:** the new API still writes fields needed by old workers while writing the new field compatibly.
4. **Canary API:** shift a small traffic slice, monitoring order errors, latency, and written data.
5. **Deploy workers:** roll out new consumers, verifying backlog and dead-letter queues.
6. **Backfill if needed:** update legacy orders in checkpointed, reconciled batches.
7. **Ramp traffic:** expand the new API once invariants and metrics pass.
8. **Finish transition:** stop emitting old event formats once legacy consumers are gone and backlogs clear.
9. **Contract:** drop legacy fields/schemas only after the rollback window ends and all consumers have migrated.

If canary detects errors, traffic can revert to the old API because the schema retains old fields and new events stay compatible with old consumers. If a migration had dropped old fields or broken old consumers, rollback would be unsafe; hence contraction happens separately later.

## 16. Common Mistakes

- **Assuming Blue-Green always rolls back cleanly:** both environments may share a database, and green may write data blue cannot parse.
- **Assuming Canary limits data blast radius:** a single canary request can still alter shared data or trigger system-wide side effects.
- **Running rolling updates with incompatible schemas:** concurrent old and new versions corrupt reads/writes.
- **Shadowing traffic without blocking writes:** mirrored requests generate duplicate transactions or messages.
- **Unreconciled dual-writes:** two writes diverge when one store fails.
- **Rolling back only the container image:** ignoring migrations, emitted messages, cache formats, and external side effects.
- **Relying on sticky sessions to protect state:** terminated instances still lose in-memory sessions.
- **Upgrading multiple stateful nodes simultaneously:** breaks quorum or replication redundancy.
- **Dropping old schemas as soon as new code deploys:** lingering old consumers or instances fail.
- **Ignoring message backlogs:** legacy events get processed after consumers switch versions.

## 17. Checklist Before Choosing a Deployment Strategy

- [ ] Inventory state across memory, databases, caches, queues, volumes, and clients.
- [ ] Identify writers, readers, producers, consumers, and owners for every state source.
- [ ] Verify compatibility between old and new versions across schemas and message formats.
- [ ] Determine whether two versions can coexist or Recreate/maintenance window is required.
- [ ] Pick rollout scope and traffic-limiting controls accordingly.
- [ ] Enforce side-effect controls, idempotency, deduplication, and job-overlap prevention.
- [ ] Prepare session migration, cache strategy, and connection draining.
- [ ] Verify backups/restores, checkpoints, and data recovery paths.
- [ ] Define stop conditions, rollback, roll-forward, or compensation procedures.
- [ ] Prepare technical and business metrics segmented per version.
- [ ] Establish rollout ordering across APIs, workers, schemas, and stateful dependencies.
- [ ] Decouple schema contraction or old-data cleanup from the rollback retention phase.

For systems holding state or shared data, choosing a deployment strategy must start from the lifecycle of data and its consumers before deciding how instances swap or traffic shifts. Rolling, blue-green, canary, recreate, and shadow can all serve effectively when compatibility, side effects, and recoverability are designed explicitly. Only after state transitions cleanly and all consumers leave legacy structures should teams execute contraction and clean up transitional resources.
