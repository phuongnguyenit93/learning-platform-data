# Verifying Compatibility Across Coexisting Application Versions

During a rolling, blue-green, or canary deployment, multiple application versions can run concurrently for a period of time. New versions start up before all old versions stop; in-flight requests may continue on old instances; old and new workers may consume from the same queue; scheduled jobs may run from either version. If one version changes a schema or protocol in a way the other cannot understand, the system can fail even though each version works properly in isolation.

Verifying compatibility across coexisting versions is the process of identifying and testing the combinations of application versions, data schemas, APIs, messages, and configurations that can appear during deployment, rollback, or recovery. The goal is to ensure running versions can read, write, exchange, and process data under compatible contracts throughout the transition window.

In Operational Readiness, the team must prove that a release does not require all instances to switch versions at the exact same instant if the deployment strategy permits coexistence. Both backward and forward compatibility, migration sequencing, worker behavior, in-flight data writes, rollback, and conditions for removing legacy structures must be checked. For the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, this forms part of data change control, recoverability, SLI/SLO protection, and the Go/No-Go decision before production.

## Why Can Versions Coexist?

A production system rarely replaces every process at a single instant. Common scenarios include:

- Rolling updates replacing replicas incrementally while older replicas continue serving.
- Blue-green deployments keeping both old and new environments active during traffic cutover.
- Canary releases routing only a subset of requests to the new version.
- Autoscaling spinning up new instances before old instances are drained and terminated.
- Workers, schedulers, or consumers being updated in batches independently of APIs.
- Long-lived requests, WebSockets, streams, or background jobs continuing after rollout starts.
- Rollbacks bringing an older version back after the new version has already written data.
- Multiple regions or clusters deploying at different times.
- Mobile, desktop, or partner integrations updating slower than backend services.

Consequently, the compatibility window can outlast the rollout itself. A new API may deploy today while older clients call it for weeks. A new worker may write messages in a new schema while old consumers are still running. A migration may add a new column while old instances continue writing to the old column until retired.

Do not test only version `N` and version `N+1` in isolation. Test the combinations that can actually meet in practice: old application against new schema, new application against old schema prior to migration, old producer with new consumer, new producer with old consumer, and old application after the new version has written data.

## Dimensions of Compatibility to Consider

Compatibility is not just whether the application can start up against the database. Different data and communication contracts can evolve independently.

| Compatibility Dimension | What to Verify | Example Divergence Causing Failure |
|---|---|---|
| Application ↔ Database schema | Columns, tables, data types, constraints, indexes, defaults, and query semantics | Old version inserts without specifying a new `NOT NULL` column that lacks a default |
| Application ↔ API | Request/response fields, statuses, validation, semantics, and authentication | Backend drops a field old clients still read, or alters error code meaning |
| Producer ↔ Consumer | Event/message schemas, required fields, enums, ordering, and versioning | New producer sends an enum value unrecognized by old consumers |
| Worker ↔ Queue/Job state | Payloads, checkpoints, locks, leases, retries, and job statuses | Old worker reads a new message but cannot interpret the new state |
| Application ↔ Cache | Key formats, serialization, TTL, and invalidation | New version writes a serialized object that the old version cannot deserialize |
| Application ↔ Session/Token | Session formats, cookies, token claims, and key rotation | Old version cannot read sessions written by the new version |
| Application ↔ Search/Index | Mappings, analyzers, document shapes, and aliases | Old version writes documents incompatible with the new mapping |
| Application ↔ Configuration | Feature flags, environment variables, and defaults | Old version does not understand new config values or a flag is enabled prematurely |
| Application ↔ File/Object format | File schemas, metadata, compression, and encryption | Old version fails to read new files written to a shared bucket |
| Application ↔ External client | SDKs, webhooks, partner contracts, and protocols | Partner sends a legacy payload after the new endpoint drops compatibility fields |

For each dimension, document who the producer is, who the consumer is, which contract is used, and how long two versions can coexist. If a component cannot be updated simultaneously, include it in the compatibility matrix.

## Backward Compatibility and Forward Compatibility

These two terms must be defined relative to the specific direction of change, as teams sometimes use them differently.

- **Backward compatibility:** the new version can continue reading or processing data, requests, or messages created in the old format.
- **Forward compatibility:** the old version can continue operating when encountering data or messages created in the new format, within the bounds of the designed contract.

For example, a new version adds an optional `displayName` field to a response. Old clients can usually ignore unknown fields and keep working; the new version can also read old records where the field is absent. However, if the new version changes `customerId` from a number to a string, both old clients and old data can break.

Never assume every parser ignores unknown fields. Some serializers, validators, generated clients, or strictly configured schemas reject unknown fields. Verify the actual behavior of the libraries, schema registries, and clients in use.

### Example Matrix

| Change | New App Reading Old Data | Old App Reading New Data | Notes |
|---|---|---|---|
| Add nullable column | Usually works | Usually works if old app does not require a fixed schema | Check ORMs, `SELECT *`, triggers, and schema validation |
| Add optional response field | Can read old responses if defaulted | Works only if old client ignores unknown fields | Test real parsers/clients |
| Rename or drop column | Fails without a compatibility layer | Fails | Requires expand-contract across multiple releases |
| In-place data type change | May require conversion | Usually high risk | Use a new column or phased compatible migration |
| Add enum value | New app can handle old values | Old app may fail on strict parsers or exhaustive switches without default | Upgrade consumers first or delay producer emission |
| Add optional message field | New consumer can read old messages | Old consumer depends on ignoring unknown fields | Use schema evolution and registry checks |
| Change serialization format | Compatible only with legacy reader | Likely incompatible | Requires dual-read or versioned envelopes during transition |

This matrix is a guide, not a substitute for testing. A change that appears compatible at the schema layer can still break the application through ORMs, stored procedures, `SELECT *` queries, generated code, caches, or triggers.

## Expand-Contract Strategy for Schema Changes

Expand-contract is a multi-step approach to deploying data changes so old and new versions operate together during transition. Rather than dropping or altering a structure currently in use directly, the team expands the schema so both versions can use it, migrates code and data incrementally, and only contracts the schema once no legacy consumers remain.

### Phase 1: Expand

Add new structures without breaking the current version. For instance, add a nullable column, a new table, a new index, or an optional field. Avoid adding mandatory constraints immediately if the old version does not write those values yet. For large indexes, use low-lock or online/concurrent index creation per database capabilities.

In this phase:

- The new schema still allows the old application to read and write.
- The new application does not strictly depend on unbackfilled data yet.
- Migrations can run independently, with timeouts and lock mitigation plans.
- Destructive changes such as dropping columns, in-place renames, or incompatible type changes are not performed.

### Phase 2: Deploy Compatible Version

Deploy the new application version capable of working with both the old and new schemas. If data needs to move, this version can dual-read or dual-write for a bounded period. Feature flags can control reading or writing the new path for staged rollout and observation.

A critical requirement is that the new version continues handling legacy records where the new field is not yet populated. If it assumes the new column is always populated upon deploy, the rollout can fail before the backfill completes.

### Phase 3: Backfill and Data Transformation

Run a batched backfill to populate the new data from the legacy data. Monitor throughput, locks, replication lag, storage, errors, and progress. The backfill must be idempotent, checkpointed, and resumable if a worker stops.

During backfill:

- Define how concurrently updated records are handled.
- Prevent slow batches from overwriting newer data with stale values.
- Reconcile counts and content against business rules.
- Re-run or repair failed batches without creating duplicates.
- Do not switch readers exclusively to the new column before completeness criteria are met.

### Phase 4: Switch Reads/Writes

Once new data is complete and verified, switch the application to read from or write to the new structure. Use feature flags, traffic percentages, or tenant groups to roll out gradually. Observe errors, latency, fallback rates, and data divergence.

If dual-write is used, have a strategy for when a write succeeds in one store and fails in the other. Do not treat two independent writes as an atomic transaction. You may need an outbox, a shared database transaction, event replay, or reconciliation to detect and fix drift.

In particular, while the old version is still running, legacy writers may update only the legacy column or format. If the new version already prefers reading the new field, new data can go stale immediately after a write from an old instance. Before switching readers, ensure all writers update the new representation, or put a controlled compatibility sync mechanism (such as a temporary trigger or change capture) in place with reconciliation. Designate a single authoritative source of truth for each phase to prevent sides from overwriting each other.

### Phase 5: Contract

Only after all old instances, old workers, clients, or dependent jobs are retired should the old structures be removed. Verify via version inventory, access telemetry, query logs, consumer lag, batch schedules, and remaining rollback window.

Contraction can include dropping old columns, removing legacy fields, stopping dual-writes, removing compatibility adapters, or retiring feature flags. Because this step can destroy rollback capability, it requires separate approval and evidence. Do not perform contraction in the same wave as expansion if the deployment strategy requires old versions to coexist.

```mermaid
flowchart TD
    A[Current schema and App N] --> B[Expand: add compatible structures]
    B --> C[Deploy App N+1 able to read old/new schema]
    C --> D[Backfill and reconcile data]
    D --> E[Switch reads/writes to new structure]
    E --> F[Observe and confirm no legacy consumers remain]
    F --> G[Contract: remove legacy structures]
    G --> H[Complete and update compatibility baseline]
```

## Example: Renaming a Database Column

Suppose the `customers` table has a `full_name` column, and the new version wants to use `display_name`. Renaming the column directly can immediately break the old version when it runs SQL queries referencing `full_name`.

### Compatible Rollout Approach

1. **Expand:** add nullable `display_name`; keep `full_name`.
2. **Compatible deploy:** the new version reads `display_name` if populated, otherwise falling back to `full_name`. On writes, it updates both via a reconcilable mechanism.
3. **Backfill:** populate `display_name` for legacy records from `full_name` in batches. Protect concurrently updated records using version/timestamp or appropriate update predicates.
4. **Verify:** compare record counts, null counts, normalized values, and updates occurring during backfill.
5. **Switch:** the new version prefers reading/writing `display_name`; stop old versions and verify no queries reference `full_name`.
6. **Contract:** after the rollback window closes and all consumers are confirmed migrated, stop dual-writing and only then drop `full_name`.

Example expansion migration:

```sql
ALTER TABLE customers
  ADD COLUMN display_name text;
```

Example simple batched backfill:

```sql
UPDATE customers
SET display_name = full_name
WHERE display_name IS NULL
  AND id >= :batch_start
  AND id < :batch_end;
```

This SQL only illustrates the concept. Choose batch keys, transaction sizes, lock timeouts, and concurrency conditions based on the actual database. If `full_name` can change during backfill, ensure new values are not overwritten by an older batch. Conditional updates by version or change capture for reconciliation can be used.

Do not add `NOT NULL` to `display_name` immediately upon adding the column if data is not yet backfilled and the old version does not write it. Once completeness is reached and all writers update the new column, consider adding the constraint in a separate step, checking impact and rollback capability.

## API Compatibility During Rollout

Backend and clients are often released independently. A new API may need to serve older mobile apps, partner integrations, or batch clients that cannot upgrade simultaneously.

Changes are generally safer when:

- Optional fields are added instead of mandatory fields.
- Semantics and data types of existing fields remain unchanged.
- Clients ignore unknown fields where protocols and parsers support it.
- The server accepts old requests throughout the published compatibility window.
- Legacy endpoints/versions are maintained for the defined deprecation period.
- Appropriate defaults and validation apply when new fields are absent.
- Old field names are not reused with different meanings.

High-risk changes include removing fields, changing types, altering units of measure, changing timezone semantics, modifying enums in ways strict parsers reject, changing ordering or business semantics, and making previously optional fields required.

### Deprecation and Sunset

When retiring an API or legacy field, communicate the deprecation timeline, replacement version, migration path, and sunset date. Use telemetry to identify active callers, distinguish internal clients from partners, and contact integration owners. Do not remove an API merely because the new backend is deployed if supported legacy clients remain.

During rollout, the server may support both old and new request shapes, but avoid letting the two shapes produce diverging semantics. Normalize to a single internal model and test combinations of absent fields, nulls, defaults, and invalid values.

## Message and Event Compatibility Between Producers and Consumers

In asynchronous systems, producers and consumers are usually deployed independently. A consumer may process messages that have sat in a queue for hours or days prior to rollout. Thus, the compatibility window can exceed the lifetime of a synchronous request.

Schema evolution principles:

- Add optional fields with defaults or rules for handling missing fields.
- New consumers must be able to read old messages.
- New producers emit new fields/enums only after required consumers support them.
- Old consumers safely handle unknown fields where the schema format allows.
- Do not change the semantics of existing fields without versioning the contract.
- Retain readability of old messages across retention, replay, and DLQ periods.
- Use a schema registry or contract tests if supported by the platform.

When using Avro, Protobuf, JSON Schema, or other formats, configure the proper compatibility mode and understand the differences between backward, forward, and full compatibility. Schema registry rules do not replace consumer logic testing: a syntactically valid schema can still alter business meaning.

### Enums and Unknown Values

Old consumers may use exhaustive switch statements or strict parsers. When a new producer sends a new enum value, an old consumer might crash or send messages to a DLQ. You can add an `UNKNOWN`/fallback branch if semantics allow, but never map arbitrary unknown values to a business action that could corrupt data.

The safe sequence is typically to deploy consumers capable of understanding the new value first, then enable producers to emit that value. While old consumers still exist, producers must keep emitting old values or delay the feature until the compatibility window closes.

### Long-Lived Messages and Replay

Old messages may be replayed from DLQs or event archives after multiple versions have been deployed. Verify whether new consumers can read old schemas and whether old consumers might still receive new messages. You can maintain an envelope with `eventType`, `schemaVersion`, `eventId`, and a UTC timestamp, provided `schemaVersion` is actually enforced by rules rather than treated as a decorative field.

If consumers need multiple handler versions, route by event type/schema version and test replay. Do not remove legacy serializers or adapters before retention, replay windows, and reconciliation requirements have expired.

## Workers, Schedulers, and In-Flight Jobs

Rolling deployments can result in two worker versions consuming from the same queue or running schedules simultaneously. Beyond payload schemas, check compatibility for job states, checkpoints, leases, locks, idempotency keys, and message acknowledgments.

For example, a new version renames a job status from `PENDING` to `READY_TO_RUN`. If an old worker only understands `PENDING`, it may skip or mishandle the job. A new worker might write checkpoints in a new format that an old worker cannot resume after rollback.

Before rollout, determine:

- Can old and new workers concurrently read/write the state table?
- Are in-flight jobs completed, drained, or cleanly handed off?
- Could schedulers trigger duplicate periodic runs while both versions are active?
- Do leases and locks include fencing/versioning to prevent stale holders from continuing to write?
- Are messages acknowledged before or after durable persistence?
- Do retries and DLQs keep schemas compatible with remaining consumers?
- Can workers roll back without losing checkpoints or misinterpreting state?

If workers cannot coexist safely, you need a strategy to pause intake, drain, transition by group, or ensure only one version holds ownership at a time. That decision must appear in the rollout plan and runbook.

## Caches, Sessions, and Ephemeral Data

Caches and sessions are often overlooked in compatibility testing because they can be flushed on restart. However, flushing all caches or sessions in production can trigger load spikes, log users out, or discard unpersisted state.

### Cache Keys and Serialization

If a new version changes cache keys or object formats, the old version may fail to read newly cached entries. Strategies include:

- Versioning namespaces or key prefixes, e.g., `customer:v2:{id}`.
- Letting the new version read both old and new formats during the transition window.
- Writing the new format to a separate namespace, switching readers gradually, then deleting old keys.
- Setting appropriate TTLs so legacy entries expire naturally once no readers remain.
- Assessing cache stampede risk when invalidating or switching namespaces.

### Sessions and Tokens

If sessions are stored server-side or cookies hold serialized state, the new version must read old sessions during coexistence. You can keep the legacy format, support dual-read, or use a session store with a stable schema. When rotating signing keys, use a key rotation strategy that accepts tokens signed by the old key within their validity window while bounding the acceptance window.

Do not treat mass session invalidation as the default solution if users hold active sessions. If invalidation is unavoidable, evaluate user impact, security implications, and re-login load.

## Compatibility Matrix Testing

A compatibility matrix enumerates the version and schema combinations requiring verification. Build the matrix from the rollout strategy, coexistence duration, supported clients, and rollback capability.

Example:

| Application | DB Schema | Producer | Consumer | Test Objective |
|---|---|---|---|---|
| App N | Schema N | Event N | Consumer N | Current baseline |
| App N | Schema N+1 (expand) | Event N | Consumer N | Old app continues working after expansion migration |
| App N+1 | Schema N+1 (expand) | Event N | Consumer N | New app reads legacy data and expanded schema |
| App N+1 | Schema N+1 | Event N+1 | Consumer N+1 | New path works after consumer upgrade |
| App N | Schema N+1 with data written by N+1 | Event N+1 | Consumer N | Verify rollback capability / old consumer reading new data if permitted |
| App N+1 | Schema N+1 post-backfill | Event N+1 | Consumer N+1 | New data is complete and new flow is stable |
| App N+1 | Schema N+2 post-contract | Event N+2 | Consumer N+2 | Old version retired; verify new baseline |

Not every combination is valid. For instance, App N with Schema N+2 post-contract may be intentionally excluded because it lies outside the rollback window. However, the team must document the contract timing and prove no dependent instances or clients remain.

### Testing Levels

1. **Schema/contract tests:** verify types, fields, constraints, enums, defaults, and semantics between producers and consumers.
2. **Compatibility integration tests:** run old and new versions against real schemas, queues, or APIs in a representative environment.
3. **Rolling deployment tests:** simulate old and new instances serving simultaneously and verify requests, writes, and background jobs.
4. **Rollback tests:** revert to the old version after the new version has written data and verify behavior.
5. **Replay tests:** process legacy messages, DLQs, and event archives using the new consumer.
6. **Soak/observation:** maintain coexistence long enough to surface periodic jobs, long sessions, and consumer lag.

### Checking Data and Invariants

After running tests, verify business invariants rather than just status codes. For example:

- A transaction has a single final outcome even if both versions process retries.
- Every new record contains required fields per the active contract.
- Old and new values convert equivalently according to business rules.
- No orphan records, duplicate events, or duplicate sequences exist.
- Total counts or total amounts between both representations match within defined tolerances.
- Consumers do not skip new events or send valid messages to the DLQ en masse.
- Rollback does not lose data written by the new version.

## Controlling Rollout and Rollback

Compatibility tests must match the real deployment model. A test on a single process does not prove a rolling update is safe if production runs multiple replicas, independent workers, and long-lived requests.

### Before Rollout

- Identify coexisting versions and expected maximum coexistence duration.
- Confirm the schema has been expanded before deploying the new app if it depends on those structures.
- Confirm the new app reads legacy data and the old app is not broken by the expanded schema.
- Check producers/consumers, caches, sessions, and external clients.
- Document the final rollback boundary and any irreversible migrations.
- Prepare dashboards, guardrails, canaries, and personnel authorized to halt rollout.

### During Rollout

Deploy in batches or by traffic percentage. Track errors by version, latency, database query/errors, migration lag, dual-write mismatches, queue lag, DLQ counts, cache misses, and business metrics. If the new version corrupts data or breaks the old version, stop rollout before expanding.

While both versions run, observe how real traffic is distributed. Load balancers may route consecutive requests from the same user to different versions; sessions and caches must support that. Do not rely on sticky sessions as the sole safeguard unless guaranteed by the architecture.

### Rolling Back After the New Version Has Written Data

Rolling back a binary does not automatically roll back data. Before reverting to the old version, verify whether it can read data written by the new version. If the schema was expanded and the old app ignores new columns, rollback may be safe. If the new app wrote enum values or formats the old app cannot parse, rollback can fail immediately on startup or request handling.

A rollback plan should specify:

- Last compatible application and schema versions.
- Which migrations are strictly additive and which are destructive.
- Whether new data can be read by the old version.
- Whether reverse data conversion is needed or traffic can simply revert to the old binary.
- Whether producers/workers must be paused to avoid writing more new-format data.
- How messages, caches, sessions, and jobs created by the new version are handled.
- Decision criteria for rollback, owners, and post-rollback verification steps.

Do not run destructive down migrations by reflex when rolling back the application. In many situations, keeping the expanded schema and rolling back to a compatible binary is the lower-risk option. Down migrations should only run when safe reverse data conversion is proven and suitable backups/restore plans exist.

### Rollback Boundary (Point of No Return)

Contract migrations typically create a rollback boundary: once an old column is dropped or data is converted to a format the old version cannot read, reverting to the old binary is no longer safe. The release plan must state the boundary, when it is reached, and required approvals. If rollback is required past the boundary, backup restore, a forward fix, or a controlled reverse conversion migration may be necessary.

## Observing Compatibility in Production

During coexistence, telemetry must distinguish application versions and data paths. Without version tags, errors affecting only old instances can be masked by aggregate success rates.

Signals to monitor:

- Request rate, error rate, and latency by application version/build.
- Database query errors from missing columns, type mismatches, constraints, or serialization.
- Fallback rate from the new field to the old field.
- Unbackfilled record count, null counts, and mismatches between dual columns.
- Dual-write success/failure and reconciliation backlog.
- Producer/consumer versions, schema versions, deserialization errors, and DLQ counts.
- Cache key versions, deserialization failures, miss ratios, and evictions.
- Session/token validation failures by version.
- Worker/job versions, checkpoint formats, duplicate executions, and lock/lease conflicts.
- Count of instances/clients still using legacy APIs or fields.
- Time since last access to legacy structures.

Metrics should use cardinality-bounded labels such as release version, service, endpoint, or schema version. Do not put user IDs, request IDs, or arbitrary data values into metric labels. Use controlled logging/tracing for detailed investigation.

### Conditions to Close the Compatibility Window

Do not contract simply because the rollout dashboard reports 100% new instances. Confirm:

- No old instances, workers, schedulers, or jobs remain active.
- No supported clients/partners still send legacy contracts, or an approved deprecation plan is in place.
- No old messages require legacy consumers, or new consumers can read the entire retention/replay window.
- Backfill has achieved completeness and reconciliation shows no mismatches beyond thresholds.
- Telemetry confirms zero access to legacy structures over an adequate observation window.
- The rollback window has closed, or authorized approvers accept losing old-version rollback.
- Backups and recovery plans match the risk of the contraction step.

If a consumer cannot be proven gone, keep the compatibility adapter or defer contraction. Never infer "no longer used" from a short observation window if clients run monthly or quarterly schedules.

## Example: Deploying a New API Version with Schema Changes

An order service wants to replace `customer_name` with `display_name` and add a `PENDING_REVIEW` status. Production runs multiple API replicas, event-consuming workers, and an older mobile application.

The team executes in sequence:

1. Migration adds nullable `display_name`, retains `customer_name`, and builds required indexes using a low-lock method.
2. The new API version is tested to read both columns and fall back when `display_name` is missing. On writes, it updates both representations via a reconcilable mechanism.
3. New workers deploy before producers emit `PENDING_REVIEW`. Legacy consumers are confirmed not to receive the new enum during coexistence.
4. Legacy data is backfilled in batches, checking concurrency and comparing normalized values.
5. A canary routes a portion of traffic to the new API; dashboards monitor errors by version, mismatches, fallbacks, queue lag, and order creation journeys.
6. Once backfill completes, the team switches readers to `display_name`, then stops dual-writes after an observation and verification period.
7. The team confirms old mobile clients still receive compatible response contracts and no legacy workers remain.
8. Past the rollback window, owners approve contraction: removing fallback code, dropping support for the old field, and dropping `customer_name` in a separate release.

If a rollback is needed at step 5, the old version can still read `customer_name` because it still exists and is maintained. If rollback is needed after step 8, the old binary may no longer be compatible; the release plan must then prescribe a forward fix or approved recovery workflow instead of assuming any prior version can be restored at will.

## Sample Compatibility Matrix and Change Plan

The following YAML illustrates how allowed combinations and verification conditions can be recorded. This is not a mandatory standard schema; organizations can map it to their release or migration tracking systems.

```yaml
service: orders-api
change:
  id: DATA-CHANGE-024
  description: "Introduce display_name alongside customer_name"
  owner: "service-owner"
  compatibility_window: "until-legacy-consumers-retired"
versions:
  old_app: "2026.11"
  new_app: "2026.12"
  old_schema: "schema-v12"
  expanded_schema: "schema-v13-expand"
  contracted_schema: "schema-v14-contract"
matrix:
  - app: "2026.11"
    schema: "schema-v13-expand"
    allowed: true
    evidence: "test-old-app-expanded-schema"
  - app: "2026.12"
    schema: "schema-v13-expand"
    allowed: true
    evidence: "test-new-app-expanded-schema"
  - app: "2026.11"
    schema: "schema-v14-contract"
    allowed: false
    reason: "legacy column removed"
rollout:
  steps:
    - "expand schema"
    - "deploy compatible application and consumers"
    - "backfill and reconcile"
    - "switch reads/writes"
    - "observe and retire legacy consumers"
    - "contract schema after approval"
rollback:
  last_safe_version: "2026.11 with expanded schema"
  destructive_migration_applied: false
  owner: "release-manager"
```

The versions, IDs, and evidence paths in this example are illustrative values. A real matrix must list all combinations that can occur during rollout, including workers, clients, and message schemas where relevant.

## Integrating into the Operational Readiness Review

The ORR must inspect compatibility across the entire rollout window, not only the end state after every instance is upgraded. Reviewers should check:

1. Is there an inventory of application versions, workers, schedulers, clients, and consumers that can coexist?
2. Is there a compatibility matrix covering database schemas, APIs, messages, caches, sessions, and file formats?
3. Are backward/forward compatibility directions defined for specific producers and consumers?
4. Does the migration use expand-contract and avoid destructive operations during coexistence?
5. Is the backfill idempotent, checkpointed, load-bounded, and reconciled?
6. Does dual-write handle one side succeeding while the other fails?
7. Do workers and schedulers avoid duplicate processing or writing incompatible checkpoints?
8. Has rollback been tested after the new version has written data?
9. Are the rollback boundary and contract approver identified?
10. Does telemetry differentiate errors by version and schema?
11. Are clear exit conditions defined for closing the compatibility window and removing legacy structures?
12. Does the runbook explain how to halt rollout, preserve schema, roll back binaries, or apply a forward fix?

Evidence can include migration plans, compatibility matrices, contract tests, integration tests across old/new versions, rolling deployment rehearsals, rollback reports, backfill reconciliations, version-scoped dashboards, and contract decisions. All evidence must tie to the tested release candidate, schema version, configuration, and environment.

If it has not been proven that the old version can read new data or that the new version can read old data, do not expand rollout based solely on each version running independently. When a destructive migration is unavoidable, define the rollback boundary, recovery path, and corresponding approval before execution.

## Compatibility Verification Checklist

- [ ] List application versions, workers, schedulers, clients, and consumers that may coexist.
- [ ] List relevant database schemas, APIs, events/messages, caches, sessions, and file formats.
- [ ] Define backward/forward compatibility in the exact direction of change.
- [ ] Test strict parsers, enums, defaults, nulls, data types, and business semantics.
- [ ] Deploy expansion migrations before the new version depends on the new structures.
- [ ] Verify the new version handles old data and the old version is not broken by the expanded schema.
- [ ] Ensure backfill supports batching, checkpointing, idempotency, concurrency control, and reconciliation.
- [ ] Ensure dual-write handles partial failures and mismatch detection.
- [ ] Upgrade producers/consumers in proper order; cover old messages, DLQs, and replay windows.
- [ ] Keep cache/session and token formats compatible during coexistence.
- [ ] Test rolling deployment and rollback after the new version has written data.
- [ ] Separately approve the rollback boundary and destructive contract step.
- [ ] Ensure telemetry separates errors, traffic, and data by application/schema version.
- [ ] Establish measurable conditions to close the compatibility window.
- [ ] Document decision owners, stop conditions, rollback, and forward fix in the runbook.

Items that do not apply must record a reason. Passing items require evidence from the exact versions and schemas. Do not declare compatibility merely because a migration succeeded or health checks are green; prove that actual coexistence combinations function properly.

## Common Pitfalls

- **Testing only the new version against the new schema:** overlooks old apps running during a rolling deployment. Test the version/schema pairs that can actually interact.
- **Renaming or dropping columns in the same release:** old versions fail immediately while still running. Use multi-step expand-contract.
- **Adding mandatory constraints before backfill:** old apps do not populate the new field and inserts fail. Enforce only once all writers are compatible and completeness is reached.
- **Assuming unknown fields are always ignored:** strict parsers or generated clients may reject them. Test real serializers and clients.
- **Emitting new enum values before old consumers are retired:** old workers may crash or route messages to the DLQ. Upgrade consumers first or keep producers on legacy values.
- **Dual-writing without reconciliation:** one side succeeds while the other fails, leaving persistent data drift. Use an outbox, controlled retries, and reconciliation.
- **Backfilling without handling concurrent writes:** slow batches overwrite newer values. Use versions/conditions or change capture to synchronize.
- **Treating binary rollback as data rollback:** old versions may fail to read newly written formats. Test rollback after new data exists.
- **Contracting as soon as rollout reaches 100%:** scheduled clients, workers, or batch jobs may still use old structures. Check telemetry across the full compatibility window.
- **Ignoring old messages and DLQs:** new consumers may encounter payloads from weeks prior. Keep readers compatible throughout the replay/retention window.
- **Flushing caches/sessions to solve format changes:** causes mass logouts or cache stampedes. Version keys and transition cleanly.
- **Not defining the rollback boundary:** teams discover too late that a migration removed the ability to revert. Document destructive steps and obtain approval before contracting.
- **Not observing by version:** failures on one instance group are masked by aggregate metrics. Tag metrics, logs, and traces with version using bounded cardinality.

Verifying compatibility across coexisting versions enables data changes to unfold in controlled steps. When schemas are expanded first, applications and consumers support both old and new contracts, data is backfilled and reconciled, and legacy structures are removed only after dependency windows close, teams can roll out and roll back with lower risk. Readiness decisions must rest on the version matrix, test results, and operational evidence for the exact combinations that can appear in production.
