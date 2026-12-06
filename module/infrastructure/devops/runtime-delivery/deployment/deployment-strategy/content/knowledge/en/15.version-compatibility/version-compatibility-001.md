# Designing Compatibility When Versions N and N+1 Coexist

## 1. Why Must We Design for Two Coexisting Versions?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn how to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; and practice traffic shifting, health checks, release observation, ensuring data compatibility, and rollback on Kubernetes or cloud platforms. In these deployment strategies, versions N and N+1 often coexist for a period of time.

With Rolling Update, new Pods are replaced gradually, so requests can reach both versions. With Blue-Green, two environments run in parallel before and after cutover. With Canary, a portion of traffic goes to N+1 while the remainder still uses N. Even after traffic has fully shifted, workers, CronJobs, legacy mobile clients, or queue consumers can continue running version N for hours or weeks.

Therefore, a release is only safe when components that need to communicate during the overlap period can understand each other's data and contracts. If N+1 writes a value that N cannot read, an application rollback can turn into a data incident. If a new producer emits an event that an old consumer does not understand, the queue can accumulate backlog or dead-letter messages. If the cache changes its serializer while sharing the same key, subsequent requests to N can fail even if traffic to N+1 is tiny.

After this lesson, you will be able to:

- Distinguish between backward compatibility and forward compatibility.
- Define a compatibility matrix across readers, writers, and running versions.
- Design API, database schema, event, cache, session, and configuration changes for compatibility.
- Apply the Expand → Migrate → Contract workflow and defer destructive changes.
- Plan rollout, rollback, and version-skew testing when N and N+1 coexist.

## 2. Understanding Backward and Forward Compatibility Correctly

These two concepts describe the direction of compatibility between a data/contract version and the processing component.

- **Backward compatibility:** the new version N+1 can read or process data/contracts produced by the old version N. For example, new code can read database records without a new column, old event schemas, or old API responses.
- **Forward compatibility:** the old version N can continue to read or process new data/contracts produced by N+1. For example, old code ignores new optional fields or handles a new enum value via a safe fallback branch.

In rollouts with overlap and rollback capability, both directions are usually needed at shared data boundaries:

1. N+1 must be able to read data that existed before the release.
2. N must be able to read data that N+1 can write while N is still running or remains a rollback option.

Not every change requires bidirectional compatibility. If a system guarantees that old writers are completely stopped before new data is written, forward compatibility requirements can be reduced. However, that requires a controlled cutover, fencing off old writers, handling in-flight transactions, and verifying that no old consumers/clients remain. For standard Rolling Update and Canary deployments, the safer assumption is that N and N+1 can concurrently read/write shared state.

### 2.1. Simple Example

Version N stores order status with the values `PENDING`, `PAID`, and `FAILED`. Version N+1 adds `AWAITING_PAYMENT`.

- N+1 reading old records with status `PENDING`: requires backward compatibility.
- N writing or reading records with `AWAITING_PAYMENT` created by N+1: requires forward compatibility if N is still running.
- If N uses a `switch` without a default branch and fails when encountering an unknown value, the release is unsafe even if only 1% of traffic goes to N+1.

A solution may be to deploy an updated N beforehand that understands the new status without producing it yet, or defer writing the new enum until N is gone. Another option is to use an intermediate status that both N and N+1 understand.

## 3. Reader/Writer Compatibility Matrix

When designing a change, identify who produces the data (writer) and who reads the data (reader). A version can be both a writer and a reader; besides API services, there are also workers, batch jobs, analytics, mobile clients, and administrative tools.

| Reader | Writer | What Must Be Guaranteed |
| --- | --- | --- |
| N | N | Existing behavior continues to work |
| N+1 | N | N+1 understands old data, missing fields, null/default values, and old formats |
| N | N+1 | N understands new data, or N+1 does not yet write formats/values that N does not support |
| N+1 | N+1 | The new version reads data it produced itself and business flows remain correct |

For events or APIs, also include producer/consumer:

| Producer | Consumer | Verification Question |
| --- | --- | --- |
| N | N+1 | Can the new consumer read old events? |
| N+1 | N | Can the old consumer read new events? |
| N+1 | N+1 | Is the new contract implemented correctly? |

Do not check only the N/N+1 application pair. List every active consumer and the maximum duration they may remain active. An old mobile app can reconnect after several weeks; a queue consumer can process old messages after the release has completed.

### 3.1. Compatibility Matrix for a Release

Before merging a change, build a decision table like the following:

| Component | N reads current data | N+1 reads old data | N reads data written by N+1 | Action |
| --- | --- | --- | --- | --- |
| Database `orders.status` | PASS | PASS | FAIL if new enum exists | Add support for the new value in N first, or defer new writes |
| API response | PASS | PASS | FAIL if new required field exists | Keep old fields, add new field as optional |
| Event `OrderCreated` | PASS | PASS | FAIL if new schema breaks consumer N | Consumer supports new schema before producer emits it |
| Cache `cart` | PASS | PASS | FAIL if serializer changes | Version the key or deploy a multi-format reader |
| Session/token | PASS | PASS | FAIL if new claim is rejected by N | Keep old claims, add optional claim and test fallback |

The PASS/FAIL values here illustrate a change that risks breaking compatibility. Each team must verify with actual tests against the corresponding schema, payload, and binaries.

## 4. Principles for Safe Contract Design

When N and N+1 coexist, favor additive changes and preserve old behavior during the transition period.

### 4.1. Prefer Additive Changes

Changes that are generally easier to keep compatible:

- Adding optional fields with sensible defaults.
- Adding a new endpoint while keeping the old endpoint.
- Adding a table/column/index that old code does not need to know about.
- Adding an optional event field that old consumers can ignore.
- Adding a new cache namespace instead of changing the format at the old key.

Changes that commonly carry compatibility risks:

- Removing or renaming a field/column/endpoint that is still in use.
- Changing the data type, unit, or meaning of a field.
- Adding an enum value that old consumers do not handle.
- Changing the order or semantics of positional parameters.
- Changing serialization at the same cache key.
- Making an optional field required before all writers provide it.

Additive does not automatically mean safe. Adding a field with the wrong default value can corrupt business logic; adding a large index can cause load/locks; adding an enum can still break old consumers. You must check semantics, performance, and whether readers ignore unknown elements.

### 4.2. Readers Should Tolerate Old Data and Optional Fields

Reader N+1 should handle:

- Fields that do not exist yet in old records.
- Null values or schema defaults.
- Old events without new metadata.
- Payloads containing extra fields that N+1 does not know yet, if the contract allows.
- Unknown enum values via a clearly defined fallback.

Do not apply "tolerant reader" blindly. If a field determines monetary amounts, access permissions, or payment status, ignoring an unrecognized value can be more dangerous than rejecting the request. For critical fields, fail closed or route the message to an investigable error-handling flow instead of picking a wrong default.

### 4.3. Keep Semantics Stable

An `amount` field changing from VND (đồng) to cents/minor units still has the same numeric type, but its semantics have changed. A `created_at` field switching from local time to UTC can cause discrepancies if old readers interpret it differently. Contracts must document types, units, timezones, nullability, bounds, enums, ordering, and business meaning.

When old semantics cannot be preserved, create a new field/version, deploy readers that understand both, migrate the data, and retire the old field only when no dependent consumers remain.

## 5. API Compatibility Between N and N+1

### 5.1. Response Changes

Example N response:

```json
{
  "order_id": "ORD-1001",
  "status": "PAID"
}
```

N+1 response adding an optional field:

```json
{
  "order_id": "ORD-1001",
  "status": "PAID",
  "delivery_window": "10:00-12:00"
}
```

If old clients ignore unknown fields, the change can be compatible. However, if a client uses strict schema validation or deserialization that disallows unknown fields, test it beforehand. Do not turn an old field into a new required field while old clients can still send requests missing that field.

### 5.2. Request Changes

When server N+1 receives a request from client N:

- Keep old endpoints and fields while old clients remain active.
- New fields should be optional or have safe defaults.
- Do not require clients to send new fields before a client upgrade mechanism is in place.
- If an incompatible change is needed, create a new endpoint/API version with a clear deprecation plan.

### 5.3. Enums and Extensible Values

Enums are a common source of errors. If the new server returns `PARTIALLY_REFUNDED` while old clients only know `PAID` and `REFUNDED`, the client may crash or display incorrect state. Before emitting new values, check every consumer. You can use a compatible general status during the overlap period, or update clients/consumers before the server begins writing the new value.

### 5.4. Deprecation and Versioning

When you need to remove an old endpoint/field:

1. Publish the new endpoint/field and migration documentation.
2. Update clients and consumers first.
3. Track usage of the old field/endpoint by client version and caller.
4. Send deprecation notices and support deadlines.
5. Remove only when usage has stayed at 0 over a sufficiently long window and callers have confirmed migration.

Do not rely on a single zero-usage snapshot to delete immediately if clients may connect only on long cycles or batch jobs run weekly.

## 6. Database Schema Compatibility: Expand → Migrate → Contract

This is the standard process for evolving schemas when multiple application versions access the database concurrently.

### 6.1. Expand — Extend the Schema

Add new structures so that existing N code continues to work:

- Add nullable columns or columns with appropriate defaults.
- Add new tables without dropping old tables.
- Add indexes in a low-lock or online manner if the database engine supports it.
- Add constraints in a non-validated state and validate later as planned if appropriate for the database.
- Keep old columns/fields so N can continue reading and writing.

PostgreSQL example adding a new column:

```sql
ALTER TABLE orders
ADD COLUMN delivery_window TEXT;
```

This statement is a simple example; you need to evaluate locks, execution time, and the actual PostgreSQL version. For large tables, migrations must be tested on equivalent data and scale, with statement/lock timeouts and an observability plan.

### 6.2. Migrate — Transition Code and Data

Deploy N+1 capable of reading both old and new columns. If backfill is needed, run it in bounded batches that are resumable and report progress metrics. Avoid running one massive transaction that causes locks or spikes WAL/replication lag.

If you must dual-write two columns:

- Define which field is the source of truth.
- Ensure both writes occur in the same transaction when in the same database and semantically appropriate.
- Have a way to detect records updated on only one side.
- Ensure backfill does not overwrite newer data.
- Set a cutoff time to stop dual-writing and define error handling.

Dual-writing across two independent systems is not atomic by default. If one write succeeds and the other fails, you need an outbox, idempotent retries, reconciliation, or an appropriate saga workflow.

### 6.3. Contract — Remove Old Structures

Drop old columns or retire old fields only after:

- All supported applications/workers/clients are using the new structure.
- No queries, reports, jobs, or integrations depend on the old column.
- Backfill is complete and data invariants hold.
- The rollback window to N has closed, or N has been upgraded to understand the new schema.
- Backups/restores and an appropriate recovery plan are in place.

Example dropping an old column:

```sql
ALTER TABLE orders
DROP COLUMN legacy_delivery_slot;
```

This is a destructive operation and should not be run at the same time as the N+1 rollout if N still needs that column. It should normally be executed in a subsequent release after confirming no old consumers remain.

### 6.4. Example Column Replacement Sequence

Suppose N uses `customer_name` and N+1 wants to use `buyer_name`:

| Stage | Schema | Code N | Code N+1 | State |
| --- | --- | --- | --- | --- |
| Initial | Only `customer_name` exists | Reads/writes old column | Not deployed | Stable |
| Expand | Add nullable `buyer_name` | Still reads/writes old column | Not deployed | N is unaffected |
| Compatibility release | Both columns exist | Can read/write old and new if upgraded | Not writing new yet | Establishes compatibility base |
| Migrate | Both columns exist, backfill | Reads new data | Reads both, writes per chosen rule | Both forms coexist |
| Contract-ready | New data complete, no old callers remain | No old N remaining or no rollback needed | Uses new column | Awaiting final verification |
| Contract | Drop old column | No dependent binaries remain | Uses only new column | Migration complete |

If you cannot ship a compatibility release for N beforehand, N+1 must retain compatible read/write logic, or you need a cutover that quiesces old writers. Do not skip this step just because the application uses a fast Rolling Update.

## 7. Event and Message Queue Compatibility

In asynchronous systems, producers and consumers may upgrade at different times. Messages can stay in a queue longer than the rollout duration, so consumer N+1 must be able to read old events, and consumer N must be able to handle new events if both receive messages.

### 7.1. Event Schema Rules

- Add optional fields with clear defaults.
- Do not change the type or meaning of an existing field within the same schema version.
- Do not reuse removed field/tag numbers in field-tagged protocols such as Protocol Buffers.
- Add enum values only when old consumers have a safe fallback or have been updated first.
- Use a schema version or event type version for major semantic changes.
- Preserve replayability of old messages; do not assume the queue only contains newly emitted events.

Example new event adding a field:

```json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "event_id": "evt-901",
  "order_id": "ORD-1001",
  "created_at": "2026-11-30T07:00:00Z",
  "delivery_window": null
}
```

Consumer N needs to ignore unknown optional fields or use a defined fallback. If `delivery_window` is required to process a transaction type, the producer must not emit the new event until consumers support it or a separate versioned route/topic exists.

### 7.2. Producer/Consumer Upgrade Sequence

A typical safe sequence is:

1. Upgrade consumers first to understand both old and new events without requiring the new field yet.
2. Deploy the new producer while still emitting the old-compatible event or performing controlled dual-publish.
3. Gradually enable emitting the new field/format after confirming all consumers support it.
4. Monitor deserialization errors, retries, consumer lag, and the dead-letter queue.
5. Stop the old event format only after the old queue has drained and no dependent consumers remain.

If using a new topic, define how messages are synchronized/routed and prevent duplicate processing when switching consumers. Events must have IDs/idempotency so replays do not trigger side effects twice.

## 8. Cache, Session, and Token Compatibility

### 8.1. Cache Serialization

If N and N+1 share a cache key with different formats, N may read data written by N+1 that it cannot parse. Three common approaches are:

- Keep the old format throughout the overlap period.
- Upgrade readers to understand both old and new formats before writers change format.
- Version the key, e.g., `cart:v1:{id}` and `cart:v2:{id}`, with a plan to migrate/expire data.

Do not change the serializer on the same key if N can still read that key. When cache misses increase due to a namespace change, check database capacity and prevent cache stampedes.

### 8.2. Sessions and Authentication Tokens

Sessions/tokens can outlive a rollout. N+1 should understand sessions created by N. If changing claims or token formats, retain old claims during the transition period and test N's validator. Do not change signing keys or algorithms in a way that prevents old binaries from verifying still-valid tokens unless there is a clear key rotation/versioning plan.

### 8.3. Runtime Configuration

N and N+1 may read from a shared ConfigMap, environment variables, or remote config. When renaming keys or changing semantics, add the new key, support reading both, migrate the configuration, and remove the old key only when no N binaries remain. Define fallback behavior when the config service fails or a key is missing.

## 9. Legacy Clients, Workers, and Background Jobs

Mobile/desktop apps have a different upgrade lifecycle than servers. Client N may call server N+1 for a long time. API design must include a deprecation policy, version support window, and telemetry by client version.

Workers and CronJobs must also be included in the compatibility matrix:

- Can worker N process messages created by producer N+1?
- Can job N read the new schema or write data that server N+1 understands?
- Can two versions run the same job concurrently, or is leader election/leasing required?
- Are in-flight jobs during rollout drained or continued with the old binary?
- Can retries/DLQs retain messages past the Contract phase?

Do not treat a completed Deployment rollout as proof that no N code remains. Check StatefulSets, worker Deployments, CronJobs, scheduled jobs outside the cluster, serverless functions, clients, and partner integrations.

## 10. Pre-Release Version Skew Testing

Testing N and N+1 separately is not enough. You must test producer/consumer and reader/writer pairs during the overlap period.

### 10.1. Required Test Types

| Test | Goal | Example |
| --- | --- | --- |
| Contract test | Verify APIs/events do not break consumers | Client N sends requests to server N+1 |
| Compatibility test | Verify reading old/new data | Binary N reads records created by N+1 |
| Migration test | Verify safe schema upgrade | Run expand/backfill on a large data copy |
| Mixed-version integration test | Test N and N+1 communicating in the same environment | Two Deployments sharing a test DB/queue |
| Replay test | Process old messages/records | Replay events from queue/DLQ into consumer N+1 |
| Rollback test | Verify reverting to N after N+1 has written data | N reads new records and events |
| Load/soak test | Assess impact when both versions run concurrently | Connection pools, locks, cache misses, queue lag |

### 10.2. Read/Write Matrix Testing

Create data fixtures from N and N+1, then run both old and new readers:

| Data Created By | Read By N | Read By N+1 |
| --- | --- | --- |
| Schema/event N | Must pass if N is still supported | Must pass for N+1 backward compatibility |
| Schema/event N+1 | Must pass if N is still running/rollback target | Must pass |

If the "N reads N+1 data" cell fails, apply one of these options: change N+1's data to remain compatible; upgrade all N instances before writing new data; or stop writer N and accept a controlled cutover procedure. Never assume workload rollback is always safe by default.

### 10.3. Testing Migrations with Protected Realistic Data

Migrations must be dry-run on a copy with scale and data distribution equivalent to production. Check:

- Execution time, locks, I/O, WAL/replication lag, and storage capacity.
- Null records, duplicates, orphans, and anomalous legacy data.
- Resumable backfill that does not overwrite newer data.
- Queries from both N and N+1 working across every intermediate schema state.
- Backup/restore and rollback/forward-fix aligned with RPO/RTO.

Do not use unmasked production data in test environments unless authorized under data policy.

## 11. Rollout and Rollback Process with Version Overlap

A reference workflow for releases with database and API changes:

1. **Inventory:** list services, clients, workers, consumers, jobs, and integrations that may run N during overlap.
2. **Contract design:** build the reader/writer matrix and determine required backward/forward compatibility.
3. **Expand:** add schema/event/API fields in a way that N can continue running.
4. **Compatibility release (if needed):** update N to read new data/contracts without enabling new writes yet.
5. **Deploy N+1:** use Rolling Update, Blue-Green, or Canary; both N and N+1 operate safely.
6. **Migrate:** backfill and gradually shift reads/writes behind feature flags; monitor errors and data invariants.
7. **Observe:** confirm v1/v2, workers, queues, caches, DB, and old clients experience no errors.
8. **Rollback window:** keep schemas and contracts compatible so reverting to N remains possible.
9. **Contract:** remove old structures only after rollback needs end and no old consumers remain.
10. **Close:** remove old code/config, update documentation, and archive completion evidence.

### 11.1. Rollback Conditions

Before rolling back a workload to N, confirm:

- N can start up against the current schema.
- N can read values and records written by N+1.
- New events are supported by consumer N or are held for later processing.
- Cache/sessions/tokens remain compatible.
- No destructive migration has removed structures required by N.
- Worker/consumer N will not create duplicates or misprocess messages.

If these cannot be guaranteed, consider rolling back traffic while keeping the database/schema in its new state, or forward-fixing the application rather than reversing data. Binary rollback and data rollback are two separate operations; do not combine them into a single command.

## 12. Practical Example on Kubernetes

Suppose Deployment `orders-api` has 4 replicas running image N. N+1 adds column `delivery_window` and can write status `AWAITING_PAYMENT`. During rollout, Pods N and N+1 receive requests concurrently.

### 12.1. Checking the Rollout and Running Versions

```bash
# Confirm the right cluster/context.
kubectl config current-context

# Check Deployment, ReplicaSets, and Pods by version.
kubectl -n orders get deployment orders-api -o wide
kubectl -n orders get replicasets -l app=orders-api
kubectl -n orders get pods -l app=orders-api -L version -o wide

# Observe rollout status.
kubectl -n orders rollout status deployment/orders-api --timeout=180s
kubectl -n orders describe deployment orders-api
```

Attach a version label to the Pod template so queries and dashboards distinguish N from N+1. Labels do not replace release metadata in logs/traces; instrument versions consistently inside the application.

### 12.2. Viewing History and Rolling Back the Workload

```bash
kubectl -n orders rollout history deployment/orders-api
kubectl -n orders rollout undo deployment/orders-api
kubectl -n orders rollout status deployment/orders-api --timeout=180s
```

These commands only demonstrate rolling back the Pod template. Execute them only after confirming N is compatible with the current schema and data. `rollout undo` does not roll back database migrations, events, caches, or external side effects outside the cluster.

### 12.3. Checking Staged Migrations

Migrations should run via a managed job/pipeline with locking or concurrency protection, timeouts, and result logging. Avoid having every Pod run destructive migrations on startup. If using a Kubernetes Job, control permissions, retries, idempotency, and ensure only a single migration runner is allowed to execute schema changes.

## 13. Common Anti-Patterns

**Renaming or dropping a column at the same time as deploying N+1.** Still-running N Pods can fail immediately. Add the new column, switch code, backfill, and drop the old column in a later release.

**Adding a new enum without checking old consumers.** Consumers may crash, drop messages, or assign wrong states. Update consumers first or use a compatible intermediate value.

**Dual-writing without a source-of-truth rule.** Two records can diverge when one write fails. Use appropriate transactions, outbox, idempotent retries, and reconciliation.

**Letting N+1 change the cache serializer on the old key.** N can read unparseable data. Use versioned keys or readers that support both formats.

**Deleting old endpoints as soon as the new server is deployed.** Mobile clients and legacy integrations may still call them. Monitor usage and enforce a deprecation window.

**Testing N+1 only against a clean database.** Production data may contain nulls, legacy values, duplicates, or unbackfilled records. Test against representative fixtures and protected copies.

**Assuming an image rollback is sufficient.** N may not be able to read data written by N+1. Verify compatibility before opening the rollback window.

**Letting each Pod run migrations independently.** Multiple Pods can run concurrently, causing locks or races. Use an orchestrated migration job/pipeline.

## 14. Practice Exercise: Deploying N+1 While N Remains Active

An `orders-api` service runs N across 6 replicas. N+1 needs to:

1. Add the `delivery_window` column to the `orders` table.
2. Add the enum `AWAITING_PAYMENT`.
3. Update the `OrderCreated` event with a new schema containing the `delivery_window` field.
4. Change the shopping cart cache from the old JSON format to a new format.

The Rolling Update will keep N and N+1 running concurrently for about 10 minutes. Worker N may continue consuming the queue for 24 hours. Mobile client N may connect for 30 days. The system must preserve the ability to roll back the application to N during the first 2 hours after rollout.

Plan the following:

1. Build a compatibility matrix for API, database, event, cache, and session.
2. Identify which changes must be deployed before N+1.
3. Write the Expand → Migrate → Contract sequence for the `delivery_window` column.
4. Design handling for the new enum so worker N and client N do not fail.
5. Choose how to version the event and the producer/consumer upgrade order.
6. Choose how to migrate the cache format without causing N to misread keys.
7. Set rollback conditions for the 2-hour window.
8. Determine when old schema/event/cache formats can be removed, accounting for the 24-hour worker N and 30-day client N lifespans.
9. Write the tests to run before and during rollout.

### Reference Solution Approach

**Database:** add `delivery_window` as nullable first. N continues working because it does not need the new column. N+1 reads old records when the column is null. Backfill in batches after deploying compatible readers. Do not drop old fields/columns during the rollback window.

**Enum:** if worker N does not understand `AWAITING_PAYMENT`, do not emit this value while worker N is still running. Either upgrade workers first to understand the new enum with compatible behavior, or use an intermediate status already supported by N. Begin writing the new enum only when all active readers support it.

**Event:** deploy consumers supporting both old and new schemas before the producer. Keep the new field optional or emit the new event version on a separate topic/schema. Monitor queue lag, deserialization errors, and DLQ; preserve replayability for old messages.

**Cache:** use versioned keys such as `cart:v1` and `cart:v2`, or upgrade readers to understand both formats before writers change. Do not write the new JSON format to the same key that N still reads.

**Rollback:** during the first 2 hours, N must be able to read all data written by N+1. If this is not proven, limit or disable new writes, or keep the database on the expanded schema and forward-fix instead of rolling back data. The 24-hour worker N and 30-day client N lifespans can extend compatibility requirements beyond the application rollback window; run Contract only after upgrading or after the support period ends and telemetry proves no old callers remain.

## 15. Checklist Before Letting N and N+1 Coexist

- [ ] Listed all readers, writers, producers, consumers, clients, and jobs that may run N.
- [ ] Identified required backward and forward compatibility for each contract.
- [ ] API requests/responses preserve compatibility; new fields have defaults/nullability and a clear deprecation plan.
- [ ] New enums, new semantics, and unit changes have been verified against every consumer.
- [ ] Database schema is expanded first; no destructive migrations during overlap.
- [ ] Backfill is bounded, resumable, and does not overwrite newer data.
- [ ] Event consumers understand the new schema before producers emit new data.
- [ ] Cache keys/serializers are versioned or readers support multiple formats.
- [ ] Sessions, tokens, configs, and feature flags have appropriate fallbacks.
- [ ] Mixed-version integration tests, replay tests, and rollback tests are in place.
- [ ] Dashboards distinguish versions and monitor shared dependencies.
- [ ] Runbook separates rollback conditions for binaries, data, and events.
- [ ] Contract runs only after rollback needs end and no old consumers remain.

## 16. Key Operational Principles to Remember

When N and N+1 coexist, every communication boundary can become a compatibility failure point: API, database, event, cache, session, token, config, and client. Identify readers and writers, test both old and new data, and prefer additive changes. Use Expand → Migrate → Contract to extend compatibility windows, upgrade consumers before producers when required, and remove old structures only after no dependent binaries, clients, or jobs remain.

A completed rollout at the Deployment layer does not guarantee completion at the data layer. Rollback capability is trustworthy only when version N can still run against state created by N+1, or when a verified forward-fix/data-recovery plan exists. Design this before starting a release, not when you already need to roll back.
