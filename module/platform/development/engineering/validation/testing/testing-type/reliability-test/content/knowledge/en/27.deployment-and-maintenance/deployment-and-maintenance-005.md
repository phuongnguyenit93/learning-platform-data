# Coexistence of Multiple Application Versions During Transition

When deploying via rolling deployment, blue-green, or canary, the new version does not replace the entire old version at the exact same instant. During a transition window, multiple application versions may simultaneously receive traffic, read and write data, process messages, or run background tasks. This enables continuous deployment and reduces downtime, yet introduces a distinct distributed state: processes of different versions must operate concurrently over shared data and communication systems.

A release is reliable only when old and new versions are compatible while they coexist, traffic shifting is observable and controllable, and the system has a clear recovery path if the new version causes errors. Reliability testing must therefore treat the transition phase as a real operational state, rather than only testing the prior version and subsequent version in isolation.

This lesson explains how to design cross-version compatibility, manage data and protocol changes, test mixed load, handle rollbacks, and collect evidence against SLI/SLO and RTO/RPO in the deployment and maintenance reliability testing module.

## Learning Objectives

After this lesson, you will be able to:

- Explain why multiple versions coexist and identify risks during transition periods.
- Build a compatibility matrix across application versions, data schemas, APIs, and events.
- Design backward- and forward-compatible changes, especially for shared databases.
- Test rolling, blue-green, and canary deployments while old and new versions receive traffic together.
- Detect bugs caused by cross-version sessions, caches, background jobs, message consumers, or configuration.
- Define rollout stop, rollback, or roll-forward conditions based on metrics and business invariants.
- Measure the impact of mixed-version deployment on SLI/SLO and store recovery test evidence.

## 1. Why Do Multiple Versions Coexist?

In real-world deployments, instances are not replaced simultaneously. Some old instances may continue serving requests while new instances have already started. Load balancers may distribute requests to both groups; queues may contain messages emitted by old versions that new versions process; background jobs may still run while part of the worker fleet has been upgraded.

For example, an Order service transitions from version V1 to V2:

```text
Time A:  [V1] [V1] [V1] [V1]  ->  100% traffic
Time B:  [V1] [V1] [V2] [V2]  ->  mixed traffic
Time C:  [V1] [V2] [V2] [V2]  ->  V1 draining out
Time D:  [V2] [V2] [V2] [V2]  ->  100% traffic
```

At times B and C, both V1 and V2 may read or write database tables, call internal APIs, and emit events concurrently. If V2 renames a field or alters the meaning of a status that V1 does not understand, bugs may appear only during the mixed phase. Once all instances are V2, that compatibility bug may disappear from normal tests.

Common causes that prolong transition windows include:

- Rolling deployments replacing instances in batches to maintain availability.
- Canaries holding a small traffic percentage on the new version before expanding.
- Blue-green shifting traffic incrementally and keeping the old environment ready for rollback.
- Workers, schedulers, or consumers deployed on a different schedule from APIs.
- Mobile clients, desktop apps, or external partners upgrading slower than backends.
- Multi-region or multi-cluster updates rolled out sequentially to reduce blast radius.

Therefore, "running version" is not a single value. At any moment, the system may have multiple application versions, schema versions, and protocol versions active at once.

## 2. Defining Compatibility Scope

Before releasing, list all components that can communicate or share state with one another. Do not inspect only two application binaries. A version may interact with:

- API gateways, other services, and external clients.
- Databases, schemas, indexes, views, stored procedures, and existing data.
- Message brokers, event schemas, consumers, and producers.
- Shared caches, session stores, and distributed locks.
- Background workers, schedulers, cron jobs, and batch processes.
- Feature flags, remote configuration, secrets, and service discovery.
- Operational tasks such as migrations, reindexing, cleanup, and data backfills.

### 2.1. Version Matrix

A compatibility matrix specifies which component pairs must work together. For example:

| Component | Old Version | New Version | Question to Verify |
|---|---|---|---|
| API server | V1 | V2 | Can V1 and V2 concurrently accept requests from current clients? |
| Database schema | S1 | Expanded S2 | Can both V1 and V2 safely read/write the schema during transition? |
| Event producer | E1 | E2 | Can old consumers read new events? |
| Event consumer | C1 | C2 | Can new consumers process events already sitting in queues? |
| Background worker | W1 | W2 | Can both workers process the same job type without duplicate side effects? |
| Cache/session | K1 | K2 | Are cache data structures and semantics compatible? |

Not every version pair must be compatible. However, identify precisely which pairs may coexist under the deployment strategy, and which pairs must be prevented via an orchestration guard. For instance, if only one version is allowed to run a migration, enforce an orchestration lock and precondition checks before execution.

### 2.2. Backward and Forward Compatibility

**Backward compatibility:** the new version can work with data or protocols produced by the old version. For example, V2 can read records missing a new field because V1 did not write it.

**Forward compatibility:** the old version can keep operating when encountering data or protocols produced by the new version. For example, V1 ignores an extra field it does not use instead of rejecting the entire message.

During rollout, both directions are often needed at boundaries where data from both versions can appear. Do not assume a serialization library or JSON format automatically guarantees compatibility. Test actual behavior when encountering new fields, absent fields, new enum values, changed data types, or fields keeping the same name with changed meaning.

### 2.3. Protocol Change Rules

Changes are usually lower-risk when they:

- Add optional fields with clear default values.
- Add new endpoints or event types while maintaining old contracts.
- Extend enums so old clients can handle unknown values.
- Preserve the semantics and units of existing fields.
- Remove or rename components only after proving no old consumers remain.

Changes requiring strict control include removing fields, changing types, narrowing value domains, changing units, changing state semantics, changing processing order, or turning optional fields into required ones. When breaking changes are necessary, deploy the new contract alongside the old one, transition consumers and producers according to plan, and only then retire the old contract.

## 3. Database Changes While Old and New Versions Coexist

A shared database is one of the largest sources of risk. The new version may deploy before all old versions stop; thus, the schema during transition must serve both.

### 3.1. The Expand–Migrate–Contract Pattern

A common workflow has three phases:

1. **Expand:** add new structures without breaking the current version. For instance, add a nullable column or one with a compatible default; create indexes using low-lock methods if supported by the database engine.
2. **Migrate:** deploy the new application and migrate data incrementally. Dual-write old and new fields, batch-backfill data, and verify results.
3. **Contract:** only after all old versions have stopped and no consumers depend on them, drop old columns, constraints, or APIs.

Example renaming `customer_name` to `display_name`:

```text
Phase 1 - Expand:
  Add display_name, keep customer_name.
  V1 still reads/writes customer_name.
  V2 can read display_name, falling back to customer_name.

Phase 2 - Migrate:
  Backfill display_name from customer_name.
  V2 writes consistently per defined rules.
  Reconcile both fields and gradually switch readers.

Phase 3 - Contract:
  Confirm no V1 or old jobs depend on customer_name.
  Stop writing old field, then drop customer_name.
```

Do not drop the old field immediately when V2 deploys. A surviving V1 instance, an active old worker, or a manually triggered job may still need that field.

### 3.2. Safe Data Backfills

Backfills on large datasets can outlast the rollout window. Design jobs to be resumable after interruption, batched, rate-limited, and checkpointed. Jobs must be idempotent or guard against duplicate updates. If source data mutates during backfill, define how contention between live writes and migration jobs is resolved.

For example, if V1 continues updating `customer_name` while a job backfills `display_name`, a record might be overwritten with stale values. Options such as dual-write, change data capture, or watermark-based backfilling must be evaluated against the system's consistency model. Whichever option is chosen, establish the authoritative data source and final reconciliation method.

### 3.3. Schema Rollback and Destructive Migrations

Not every migration can be safely rolled back. Adding a column is usually easy to retain; dropping columns or lossy data transformations may be irreversible. Before running migrations, classify them:

- Migrations reversible without data loss.
- Migrations where the new schema can stay while rolling the application back to the old version.
- Destructive or data-transforming migrations requiring backup/restore or a separate recovery procedure.

While V1/V2 coexist, favor schema changes that keep V1 working. If V2 has already written data that V1 does not understand, rolling back the application may cause errors or data corruption. In that case, rolling forward with a compatible patch or switching to read-only mode may be safer than immediate rollback.

## 4. APIs, Events, and Message Queues

### 4.1. Inter-Service APIs

If service A has V1 and V2, service B may not have upgraded yet. Testing must cover both A-V1 calling B-V2 and A-V2 calling B-V1 if those combinations can occur during rollout.

Checkpoints:

- Do new requests contain fields the old server does not recognize?
- Do new responses contain fields or enums the old client cannot handle?
- Have error codes, timeouts, retries, or operation semantics changed?
- Have call ordering or authentication requirements changed?
- Are API versions routed properly when some instances are un-updated?

An old client may ignore an extra field, but should not silently misread a semantic change. For instance, changing an `amount` field from VND to thousands of VND may still pass numeric type validation yet cause severe data corruption. Contract tests must verify types as well as semantics, units, value ranges, and rounding rules.

### 4.2. Events and Message Queues

Messages can outlive an application version's lifecycle. An event emitted by an old producer may reach a new consumer hours later; a new event may be received by an old consumer during rollout. Therefore, testing must include new messages, old messages, and pre-release queued messages.

Useful principles:

- Attach a schema version or event type version when contracts change.
- Keep consumers capable of reading event versions that remain within queue retention limits.
- Never reuse the same field name for a different meaning.
- Ensure consumers process idempotently when messages are redelivered.
- Specify behavior for new fields, new enums, and missing fields.
- Monitor dead-letter queues and deserialization errors by producer/consumer version.

When modifying events, test producer V1 with consumer V2 and producer V2 with consumer V1 for permitted combinations. If a combination is unsupported, enforce guardrails such as separate topics, schema-based routing, or stopping old consumers before publishing new events.

### 4.3. Background Tasks and Scheduled Runs

Two worker versions may pull the same job type from a queue or trigger the same periodic task. Verify lease, lock, leader election, and idempotency mechanisms. If an old worker continues running after V2 deploys, it must not overwrite new state or duplicate external side effects.

For schedulers, check that only the allowed number of schedulers executes each task. For workers, test mid-flight upgrades: running jobs may finish on the old version, transfer to a new worker, or return to the queue. Rules must be explicit and observable.

## 5. Sessions, Caches, and Shared Configuration

### 5.1. Sessions and Tokens

During a rolling deployment, a user's first request may hit V1 and the next hit V2. If session structure changes incompatibly, users may be logged out, lose carts, or hit authentication errors. If sessions are encrypted or signed, both versions must understand the same format and handle key rotation properly.

Tests must create a session on V1 and read it on V2, and vice versa if that combination is supported. Check sessions missing new fields, unexpired old tokens, expiration times, and handling when a version cannot read a session. Never let a silent fallback turn an authentication failure into excessive permissions.

### 5.2. Caches and Distributed Locks

Shared caches may hold values written by the old version. If V2 changes structures, use versioned cache keys or a compatible conversion strategy. Determine maximum TTL to know when old data naturally expires. Flushing the entire cache can trigger a cache stampede; test load spikes after invalidation.

Distributed locks and leases are also cross-version contracts. If V2 changes lock key naming or lease time units, V1 and V2 may no longer mutually exclude each other. Test contention on the same resource and verify only one process executes the exclusive operation.

### 5.3. Configuration and Feature Flags

Two versions may interpret the same configuration differently. Check config schemas, default values, data types, flag names, and when flags are read. Turning on a new feature flag before all instances are compatible can send requests to instances that do not support it yet.

Feature flags should have an owner, toggle conditions, target scope, and a retirement plan. When disabling a flag to recover, verify both versions revert to safe behavior and do not leave data in a state the old version cannot understand.

## 6. Rollout Design and Recovery Paths

### 6.1. Rolling Deployment

Rolling deployment replaces instances in batches. In each batch, verify health checks, readiness, dependency connections, and error rates before proceeding. Settings like `maxUnavailable` and `maxSurge` affect available serving capacity and version coexistence.

Testing must cover: before replacing the first instance, when only some instances are V2, while V1 is draining, and after all instances move to V2. Verify graceful shutdown so in-flight requests are not abruptly severed, and verify readiness prevents new instances from receiving traffic before they are ready.

### 6.2. Blue-Green Deployment

Blue-green maintains two environments and switches traffic from the old environment to the new one. Test both traffic cutover and reverting back. If both environments share a database, the schema must remain compatible with both while green is verified and blue remains a rollback option.

If green writes data that blue cannot read, switching traffic back to blue can cause errors. Before cutover, specify which data green may write, synchronization rules, and rollback conditions. Writes can be restricted during verification or managed using expand–migrate–contract schema changes.

### 6.3. Canary Deployment

Canary shifts a small traffic percentage to the new version, then increases gradually as metrics meet criteria. Do not compare only aggregate HTTP 5xx rates; segment by version, endpoint, user cohort, region, and transaction type.

Predefine stop thresholds, such as error rate, p95/p99 latency, transaction success rate, deserialization error count, or data skew. Thresholds must derive from service baselines and SLOs. Canaries need enough time and traffic to observe background tasks or uncommon flows; too short a trial can miss periodic bugs.

### 6.4. Rollback or Roll-Forward Conditions

Before rollout, document:

- Conditions to continue expanding the new version.
- Conditions to halt rollout and hold the current percentage.
- Conditions to roll back to the old version.
- Conditions requiring roll-forward with a compatible patch.
- Data and schema states permitting each option.
- Decision owners and notification channels.

Rollback is not merely redeploying an old image. Inspect migrations, written data, emitted events, caches, sessions, and running jobs. If V2 created data V1 cannot read, rolling back may widen the incident. In such cases, holding V2 in a safe mode, disabling the offending feature flag, and deploying a patch may be the safer recovery path.

## 7. Testing the Multi-Version Coexistence Phase

Tests should run on production-like configurations: the same routing, database migrations, queue retention, caches, feature flags, and instance ratios. Do not just run two separate test suites for V1 and V2.

### 7.1. Compatibility Test Matrix

| Producer/Writer | Consumer/Reader | Data or Protocol | Behavior to Verify |
|---|---|---|---|
| V1 | V2 | Old schema record | V2 reads properly and applies intentional defaults |
| V2 | V1 | Expanded schema record | V1 keeps operating within committed compatibility bounds |
| Event E1 | Consumer C2 | Pre-rollout queued message | C2 processes or rejects controllably with alerts |
| Event E2 | Consumer C1 | New message | C1 reads it or deployment guards block unsupported combo |
| Session V1 | Request V2 | Valid session | User keeps state and privileges do not escalate |
| Cache V1 | Reader V2 | Old cache value | V2 reads, safely converts, or controllably bypasses |
| Worker W1 | Worker W2 | Same job type | No duplicate execution or state overwrites |
| Old scheduler | New scheduler | Shared schedules | Exclusive tasks do not run multiple times |

Tailor the matrix to combinations that can actually occur. Mark each cell explicitly as `supported`, `blocked by design`, or `not applicable`; leave no ambiguous states.

### 7.2. Fault Injection Scenarios

| Scenario | Controlled Fault Method | What to Verify |
|---|---|---|
| V1 and V2 write to same table | Send concurrent requests across both versions | No lost updates, constraint violations, or wrong overwrites |
| V2 writes new field | Write new data while V1 remains active | V1 reads properly or combo is blocked before incompatible data arises |
| V1 reads new event | Inject new-schema event into old queue | Consumer handles per contract or rejects controllably; no silent loss |
| Worker restarts mid-job | Stop worker after claiming job, before completion | Lease expires properly, job resumes safely, effects are idempotent |
| Cache holds old format | Populate V1 cache then shift traffic to V2 | V2 reads or bypasses cache safely without causing overload spikes |
| Cross-version session | Create V1 session then send request to V2 | Valid session persists; invalid session handled safely |
| Rollback after V2 writes | Let V2 write new records then revert traffic to V1 in test env | V1 does not misread data; if unsupported, runbook blocks rollback and mandates roll-forward |
| Migration running during deploy | Interrupt process at checkpoint | Migration resumes or halts safely without leaving indeterminate schema |
| Canary error rate spikes | Inject fault on a V2 endpoint | Canary auto-halts or alerts per threshold; traffic stops increasing |
| Old version fails to drain | Hold long requests or active old workers | Drain process times out and handles active jobs properly |
| Config divergence across versions | Provide incompatible configs to V1/V2 | Readiness or config check detects issue before receiving traffic |

### 7.3. Example: Schema Change in a Rolling Deployment

Suppose V1 uses only `customer_name`; V2 switches to `display_name`. Both versions write to the database during deployment.

1. Run the expand migration adding `display_name` while keeping V1 functional.
2. Run V1 tests against the new schema; verify inserts, updates, queries, and legacy reports do not fail.
3. Deploy V2 with logic reading `display_name`, falling back controllably to `customer_name` where un-backfilled.
4. While V1 and V2 coexist, issue updates from both versions on the same dataset; verify dual-write rules or authoritative source.
5. Run batched backfill, stopping and restarting the job mid-way; verify checkpoints and idempotency.
6. Reconcile record counts, values, and concurrent updates. Monitor fallback rates to track remaining unmigrated data.
7. Wait until no V1, old workers, or legacy clients depend on the old field; verify via inventory and telemetry.
8. Only then execute the contract phase to stop writing and drop the old field per approved plan.

Pass criteria include: both versions operate during the mixed phase, zero lost updates, consistent post-backfill data, safe application rollback path maintained, and contract migration does not execute before old dependencies end.

## 8. Observability and Measuring SLI/SLO During Rollout

During the mixed phase, aggregate metrics can hide errors occurring on only one version. Telemetry needs dimensions like `service`, `version`, `deployment_id`, `region`, and relevant business dimensions. Avoid putting user IDs or sensitive data in high-cardinality metric labels.

Useful SLIs include:

- Request success rate by version and endpoint.
- p50, p95, p99 latency by version.
- Inter-service call error rate by version pair.
- Deserialization failure rate, message retries, dead-letter count, and queue lag.
- Business transaction completion rate and reconciliation discrepancy count.
- Worker job completion rate, reprocessed jobs, and overdue jobs.
- Session/cache fallback rate or compatibility errors.
- Old version drain duration and backfill completion time.

SLOs should be defined at the service and business level, then sliced by version for root-cause analysis. For instance, if the request success SLO is 99.9%, a canary with an elevated error rate above baseline may need to halt even if total service error rate stays below threshold because most traffic is still on V1.

Do not observe only technical errors. A version may return HTTP 200 while recording wrong order states, miscalculating prices, or emitting events with missing fields. Combine technical metrics with data reconciliation, synthetic transactions, and business invariant checks.

## 9. RTO, RPO, and Recovery Evidence for Failed Deployments

In mixed-version deployments, RTO and RPO depend on how application and data are recovered after a faulty release.

**RTO:** measured from when recovery is triggered or rollout stop is decided until the service regains its defined operational level. Record separately: detection, decision, drain/traffic shift, starting the stable version, handling migrations, and business verification. The endpoint must include health checks and verification transactions, not merely when the deployment controller reports completion.

**RPO:** measured as data or transactions at risk of loss when reverting to the old version or restoring data. If V2 wrote data under a new schema, verify V1 can read it. If not, assess reverse conversion or restoration from backups and logs. Never assume a binary rollback automatically restores the database to its pre-deployment state.

Recovery evidence should include:

- Version and image digest of every instance before, during, and after rollout.
- Migration history, schema version, and backfill/reconciliation results.
- Traffic share by version, traffic shift events, and drain timestamps.
- Queue lag, message retries, dead-letters, and worker status.
- Rollback/roll-forward decision logs, approvers, and rationale.
- Timestamp of last confirmed transaction and post-recovery data state.
- Results of synthetic transactions, health checks, and business invariants.
- Actual RTO/RPO against targets and any approved exceptions.

A drill passes when the service returns to its defined operational level within RTO, data satisfies RPO, active versions are compatible with the current schema and protocols, and no unresolved business discrepancies remain.

## 10. Common Errors During Transition

- **Testing the new version only after rollout completes:** misses bugs appearing only when V1 and V2 run together.
- **Dropping columns as soon as V2 runs:** old instances or old workers may still access those columns.
- **Treating rollback as swapping an image:** schemas, data, events, caches, and sessions may have changed.
- **Ignoring messages already in queues:** new consumers may encounter old events after rollout finishes.
- **Not tagging telemetry with version:** canary errors drown in aggregate metrics.
- **Enabling feature flags before all instances are compatible:** requests reach instances lacking support.
- **Non-idempotent backfills:** rerun jobs overwrite new data or create duplicate records.
- **Not draining old workers:** two versions concurrently run exclusive tasks.
- **Stopping rollouts by intuition:** lacking thresholds grounded in SLOs, baselines, and data invariants.
- **Not testing old client versions:** backend upgrades while external clients still send old contracts.

## 11. Practice Workflow Before, During, and After Rollout

Before release:

1. List all versions and components that may coexist, including clients, workers, schedulers, and consumers.
2. Build the compatibility matrix across APIs, events, schemas, sessions, caches, and config.
3. Classify migrations by rollback feasibility and design expand–migrate–contract.
4. Define canary thresholds, stop conditions, rollback/roll-forward triggers, and decision owners.
5. Execute contract tests, old/new data tests, mixed load, concurrency, and fault injection.

During release:

1. Deploy in waves and verify readiness before expanding.
2. Monitor SLIs by version, service pair, endpoint, and business transaction.
3. Watch queue lag, old workers, session/cache fallbacks, and backfill progress.
4. Halt rollout on threshold breach or invariant violation; log decisions and evidence.

After release:

1. Confirm zero old instances, workers, clients, or jobs remain before contracting schemas/protocols.
2. Reconcile data and monitor fallback rates to old fields or events.
3. Remove feature flags and compatibility code per controlled plan.
4. Archive RTO/RPO reports, discovered bugs, recovery outcomes, and lessons for future deployments.

Multiple versions coexisting is a normal state in continuous delivery. A system is reliable when each version works together within defined compatibility bounds, data and protocols evolve stepwise, errors are isolated by version, and operations teams can halt or recover deployments without sacrificing business consistency.
