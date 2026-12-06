# Distinguishing Additive Changes from Contract-Breaking Changes

During a release, old and new versions can coexist: Rolling Update replaces Pods in waves, Blue-Green keeps two environments during traffic cutover, Canary sends only a fraction of requests to the new version, and external clients may continue using an old API after the server updates. Therefore, a code change is safe only when communicating components still understand one another's data and behavioral contracts.

An **additive change** extends a contract so existing users continue operating normally. A **breaking change** causes an existing consumer, producer, or workflow to no longer satisfy the contract. This distinction is not solely about adding or deleting fields: changing meaning, units, permissions, processing order, or error behavior can also break a contract even when the JSON structure does not change.

This lesson focuses on identifying changes, verifying compatibility between old and new versions, and sequencing releases to support rollback. Examples apply to APIs, databases, events/messages, configuration, and workloads on Kubernetes or cloud platforms.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish additive changes, breaking changes, and changes that appear additive yet still fail consumers.
2. Explain backward compatibility and forward compatibility from producer and consumer perspectives.
3. Evaluate compatibility across APIs, database schemas, event schemas, and configurations when two versions run concurrently.
4. Design an expand-migrate-contract workflow to add, migrate, and remove data structures.
5. Choose deployment order across producers, consumers, and migrations to reduce risk.
6. Combine contract testing, telemetry, and feature flags with Rolling Update, Blue-Green, Canary, or Recreate.
7. Define safe rollback conditions once data has been written by the new version.

## 1. What Is a Version Contract?

### 1.1. Contract Between Producer and Consumer

The producer creates or supplies data; the consumer receives and uses that data. A system can have many producer/consumer pairs:

- The API server is the response producer; web/mobile clients are consumers.
- The API client is the request producer; the API server is the consumer.
- A service emitting events is the producer; workers or analytics pipelines are consumers.
- An application writing to a database is the data producer; applications reading the database are consumers.
- A Helm chart, ConfigMap, or secret/config service supplies configuration to a workload.

A contract encompasses structure, data types, required/optional fields, valid values, business semantics, processing order, possible errors, permissions, and timing assumptions. Two versions can share the exact same schema yet remain incompatible if they interpret it differently.

### 1.2. Compatibility Must Be Evaluated Across the Transition Period

A release rarely replaces every component simultaneously. For instance, a Rolling Update can have v1 and v2 Pods both receiving traffic; Blue-Green may keep Blue running after Green receives traffic; mobile clients may update weeks after the server. Therefore, do not test only v2 working with itself—test every combination that can appear:

| Producer | Consumer | Question to Answer |
| --- | --- | --- |
| Old producer | Old consumer | Does current behavior still work? |
| New producer | Old consumer | Does the old consumer understand the new data/behavior? |
| Old producer | New consumer | Does the new consumer tolerate old data or missing new fields? |
| New producer | New consumer | Do both new components work together properly? |

During rollout, the middle two combinations are usually the largest source of failures. They correspond to backward and forward compatibility depending on producer/consumer roles.

### 1.3. A Contract Is Not Just a Schema

For example, an API returns `amount: 100`. The schema may remain integer, yet the meaning shifts from "VND (đồng)" to "thousands of VND." Clients report no parse error, yet display or bill the wrong amount. Semantic changes can also break contracts:

- Timestamps switch from local time to UTC while keeping the same field name.
- An endpoint that previously returned final results now returns an intermediate state.
- An event previously emitted after commit now emits before commit.
- A business error that previously returned `409` now returns `200` with an error status in the body.
- An operation that used to be idempotent now triggers side effects on every retry.
- A field previously allowed to be null is now rejected.

During release reviews, ask "what assumptions are consumers relying on?" rather than only "did the schema change?"

## 2. Additive Changes

### 2.1. Characteristics

A change is generally considered additive when it adds capabilities without removing or altering existing usage. Examples:

- Adding a new endpoint while keeping the old endpoint functional.
- Adding an optional response field while old consumers ignore unknown fields.
- Adding an optional request field that old servers ignore, while new servers still handle requests missing that field.
- Adding a nullable database column that old code neither reads nor writes.
- Adding a new event type that old consumers can safely ignore.
- Adding a configuration option with a compatible default.

"Additive" does not automatically mean "safe." Check whether consumers perform strict schema validation, whether the field is truly optional, whether payloads exceed size limits, and whether new behavior creates side effects.

### 2.2. Adding an Optional Response Field

Old response:

```json
{
  "id": "order-1001",
  "status": "confirmed"
}
```

New response adds `estimated_delivery_at`:

```json
{
  "id": "order-1001",
  "status": "confirmed",
  "estimated_delivery_at": "2026-12-02T09:00:00Z"
}
```

This change is typically compatible if old consumers ignore unknown fields and new consumers accept the field being missing or null. It can break consumers if:

- The client uses JSON Schema with `additionalProperties: false`.
- The deserializer is configured to reject unknown properties.
- Generated client code expects the exact old field set.
- Payload size exceeds gateway or client limits.
- The client interprets the new field in a different unit or timezone.

When adding response fields, inspect actual old consumers rather than relying purely on JSON theory.

### 2.3. Adding an Optional Request Field

Suppose the new server supports `delivery_note`:

```json
{
  "address_id": "addr-42",
  "delivery_note": "Gọi trước khi giao"
}
```

For a safe rollout:

- The new server must handle old requests lacking `delivery_note`.
- The old server must ignore the new field if new clients can hit old servers, or clients must wait until all servers support that field.
- If the old server rejects unknown fields, new clients must not send the field until routing guarantees traffic hits only new servers.
- The default when missing must remain compatible with old behavior.

A field marked optional in the new schema whose new code still rejects empty values can break old requests. Optionality must hold consistently from schema through validation and business logic.

### 2.4. Adding a New Endpoint or Event Type

Adding `GET /v2/reports` is generally additive if old endpoints stay intact, permissions are verified, and new resources have sufficient capacity. Adding event `OrderDeliveryEstimated` is generally additive if old consumers ignore unknown event types and the broker/schema registry allows it.

Risks arise when:

- Consumers use exhaustive `switch` statements and crash on the new event type.
- The API gateway allowlists only old routes and errors on the new endpoint.
- IAM permissions or network policies do not yet permit access to the new endpoint.
- The new event is emitted at a rate that overloads consumers or the broker.
- A consumer treats any unrecognized event as an error to retry indefinitely.

### 2.5. Adding a Nullable Database Column

Old schema:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL
);
```

Additive migration:

```sql
ALTER TABLE orders
ADD COLUMN delivery_note VARCHAR(500) NULL;
```

This is typically an expansion change because old code still reads and writes existing columns. Still, inspect locks, migration duration, replication lag, index space, and ORM behavior. An `ALTER TABLE` can cause locks or large scans depending on the database engine/version and table size.

## 3. Breaking Changes

### 3.1. Removing or Renaming a Field

Before:

```json
{
  "id": "order-1001",
  "customer_name": "Nguyen An"
}
```

After, returning only:

```json
{
  "id": "order-1001",
  "display_name": "Nguyen An"
}
```

Clients reading `customer_name` may get null or throw errors. The safe transition is to add `display_name`, keep returning `customer_name` during transition, update consumers, measure usage of the old field, and stop emitting the old field only after the announced deprecation period.

### 3.2. Changing Data Types, Formats, or Units

Common breaking examples:

- `amount` from integer to string or floating point.
- `created_at` from epoch milliseconds to ISO-8601 under the same field name.
- `price` from VND to USD or from minor units to major units.
- `is_active` boolean to a multi-value status string.
- ID from sequential integer to UUID while consumers still parse integers.

To change representation, add a new field or new version, migrate consumers first, and remove the old field only after verification. Never silently change units or meaning under the same field name.

### 3.3. Adding Enum Values Can Be a Breaking Change

Suppose an API currently has `status` values `pending`, `confirmed`, `cancelled`. The new version adds `partially_refunded`. For a consumer with logic:

```text
switch status:
  case pending: ...
  case confirmed: ...
  case cancelled: ...
  default: throw UnsupportedStatus
```

The new enum value breaks old consumers even though the schema remains string. In distributed systems, handle enums with a tolerant-reader approach where appropriate: consumers implement an explicit unknown branch, logging/metrics, and a safe fallback. However, not every unknown status can be treated as a normal status; define explicit business behavior.

### 3.4. Tightening Validation or Changing Defaults

An API that previously accepted missing `phone` now requires it. A nullable database column becomes `NOT NULL`. A config default previously `false` changes to `true`. These changes can invalidate old requests, records, or environments.

Even without schema changes, tightening length limits, formats, numeric bounds, rate limits, or permissions can break existing clients. Analyze existing data and real consumers before altering validation.

### 3.5. Changing Behavior and Semantics

Examples of breaking changes invisible to schema diffs alone:

- An endpoint returns uncommitted results instead of waiting until commit.
- Retrying with the same idempotency key previously returned the same result, and now creates a new transaction.
- An API previously sorted descending by time and now guarantees no order.
- Error codes change from `409 Conflict` to `400 Bad Request`, breaking client retry or display logic.
- An event is emitted before transaction commit, causing consumers to miss corresponding database rows.
- Field `total` previously included tax and now excludes tax.

Contract tests must verify observable behavior, not only JSON shape.

## 4. Backward Compatibility and Forward Compatibility

### 4.1. Producer/Consumer Definitions

In this lesson:

- **Backward compatible:** a new producer/server continues supporting old consumers/clients.
- **Forward compatible:** a new consumer/client handles data or behavior from an old producer/server.

A rollout change typically needs both directions if old and new versions can cross-communicate during transition.

### 4.2. Example Matrix

| Scenario | Backward Compatibility | Forward Compatibility |
| --- | --- | --- |
| New server adds optional response field; old client ignores unknown fields | Usually satisfied | New client must tolerate missing field from old server |
| New client sends optional request field; old server ignores unknown fields | New server must handle old requests missing field | Old server must accept new requests with field, or client must not send it yet |
| New server drops old response field | Fails if old client still reads field | New client needs fallback when old server lacks new field |
| New server adds enum value | Old client must handle unknown value | New client must handle old values |
| Database adds nullable column | Old code keeps running unless new constraints block it | New code must tolerate old records with null |
| Database drops old column | Old code can no longer read/write | New code cannot run against old schema if it requires new column |

The terms "backward" and "forward" are sometimes defined differently by specific schema formats or protocols. When working with a schema registry, Avro, Protobuf, or other tools, verify the tool's own definition. In release reviews, explicitly name the producer, the consumer, and which compatibility direction must hold.

### 4.3. Bidirectional Compatibility in a Rolling Window

Suppose v1 and v2 run concurrently during a Rolling Update. If v2 sends a new field to v1 and v1 rejects unknown fields, the two versions are incompatible even if v2 passes standalone tests. If v2 requires a new field that requests from v1 omit, the reverse fails as well.

Before release, build a consumer/provider table and verify every pair that can occur during rollout—including legacy external clients, background workers, cron jobs, mobile apps, and integration partners.

## 5. API Compatibility

### 5.1. Safe Change Principles

- Add new endpoints instead of redefining existing endpoints.
- Add response fields as optional and verify strict client parsing.
- Add request fields with compatible defaults; do not immediately require old clients to send them.
- Retain old fields throughout the deprecation window.
- Never change type, units, timezone, or semantics under the same field name.
- Consumers should handle unknown enums/fields appropriately for the business domain.
- Use versioning when the old contract cannot be maintained.

### 5.2. Phased Deprecation

Example moving from `customer_name` to `display_name`:

1. Server adds `display_name` while still returning `customer_name`.
2. New clients read `display_name`, falling back to `customer_name` during transition.
3. Monitor client versions, logs, or telemetry to see who still reads the old field.
4. Notify external consumers of deprecation, deadlines, and migration steps.
5. Stop returning `customer_name` only after usage meets exit criteria and key consumers confirm.

You cannot tell whether a client uses an old response field from server traffic alone without proper telemetry. For mobile clients or external partners, upgrade cycles can outlast server deployment lifecycles.

### 5.3. API Versioning

You can version via path (`/v1`, `/v2`), header, or media type. Versioning helps when breaking changes cannot be made additively. Define:

- Parallel support window for versions.
- Deprecation and sunset policy.
- Auth, rate limits, metrics, and owners per version.
- Migration paths for consumers and partners.
- How old versions are retired at deadline.

Do not create a new version for every small change; additive changes can usually stay within the same version when consumer compatibility is preserved.

## 6. Database Schema Compatibility

### 6.1. Why Do Databases Require a Dedicated Strategy?

Databases are often read and written by multiple application versions concurrently. In Rolling Update, old Pods may remain active after a migration runs. In Blue-Green, Blue and Green may share one database. If the schema is compatible only with new code, rolling workloads back to old code can fail.

Database migrations can also run long, lock tables, or cause replication lag. Therefore, decouple migrations from application deployment and design intermediate schemas to support both old and new code.

### 6.2. The Expand-Migrate-Contract Model

```mermaid
flowchart LR
    A[Old schema + App v1] --> B[EXPAND: add new field/column]
    B --> C[App v1 and v2 run concurrently]
    C --> D[MIGRATE: backfill and switch consumers]
    D --> E[Verify no reads/writes to old field]
    E --> F[CONTRACT: drop old field in later release]
```

**Expand:** add columns, tables, indexes, or new structures so old applications keep running.

**Migrate:** deploy code capable of reading/writing the new structure, backfill data, switch consumers, and verify completeness.

**Contract:** remove old structures only after all code paths, workers, reports, integrations, and rollback windows no longer depend on them.

### 6.3. Example: Renaming a Column

Do not rename `customer_name` directly to `display_name` while v1 code is still running. Follow these steps:

**Step 1 — Expand:** add the new column:

```sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200) NULL;
```

**Step 2 — Controlled dual-read/dual-write:** v2 code reads `display_name` if present and falls back to `customer_name`; on writes, update both columns during transition if needed.

**Step 3 — Backfill:** migrate old data in load-bounded batches:

```sql
UPDATE customers
SET display_name = customer_name
WHERE display_name IS NULL;
```

For large tables, never run an unbounded statement during peak hours if it risks locks, long transactions, or replication lag. Use batches/cursors, track progress, and make execution safely resumable after interruption.

**Step 4 — Migrate consumers:** move services, reports, and workers to the new column; monitor queries still reading `customer_name`.

**Step 5 — Contract:** in a later release, after the rollback window closes and no old consumers remain, drop the old column.

### 6.4. Migrations That Look Additive Yet Can Break

- Adding a `NOT NULL` column without a compatible default breaks inserts from old code.
- Adding a default can cause old data to be misinterpreted semantically.
- Adding an index can increase I/O, locking, or migration duration depending on the database.
- Changing numeric types can lose precision or alter rounding.
- Adding constraints can fail on historical data that violates the new rule.
- Changing collation/encoding can alter sorting or uniqueness.
- Directly renaming tables/columns breaks queries from the old version.

Test migrations on datasets close to production size and distribution, evaluating locking, rollback, and safe re-runnability.

## 7. Event, Message, and Schema Registry Compatibility

### 7.1. Consumers Often Update Slower Than Producers

Events can sit in a broker for hours or days before a consumer reads them. After a producer emits a new schema, an old consumer may read the new message well after deployment. Thus, compatibility must hold not just during rollout, but potentially across message retention and consumer lifecycles.

### 7.2. Safe Event Changes

Example new event adding an optional field:

```json
{
  "event_type": "OrderConfirmed",
  "event_version": 1,
  "order_id": "order-1001",
  "confirmed_at": "2026-11-30T10:00:00Z",
  "delivery_window": null
}
```

Old consumers must ignore the new field if unused. New consumers must tolerate old events lacking `delivery_window`. Check schema registry compatibility modes, serializers/deserializers, and how consumers handle unknown/missing fields.

### 7.3. Breaking Changes in Events

- Renaming or removing a field still used by consumers.
- Changing field types or units.
- Changing event types without keeping consumer mappings.
- Altering event semantics (e.g., `OrderPaid` changing from "captured" to "authorized").
- Changing ordering/partition keys so consumers process out of order.
- Adding enum values while old consumers crash on unknown values.

### 7.4. Protobuf and Field Numbers

In Protocol Buffers, field numbers are part of the wire contract. Never reuse the field number or name of a deleted field for a new meaning. Reserve retired field numbers/names per Protobuf rules and keep types/semantics compatible. Adding a new field with a new number is generally safer than renaming/reusing, though you must still inspect presence, defaults, and consumer generated code.

## 8. Configuration and Client Compatibility

### 8.1. Config Is Also a Contract

Changing environment variable names, value types, defaults, or YAML structure can prevent old workloads from starting. For example, renaming `PAYMENT_TIMEOUT_MS` to `PAYMENT_TIMEOUT` without keeping an alias breaks old versions or old charts.

During transition:

- Accept both old and new keys if needed.
- Define precedence when both are present.
- Emit warnings when the old key is still used.
- Update charts, manifests, secrets, and automation.
- Remove the old alias only after all consumers have switched.

### 8.2. Mobile and Desktop Clients

Clients installed on user devices do not update simultaneously with servers. New servers must continue supporting client versions within the support policy. If new clients need a new API or field, enable it only when servers can serve it; if new servers send new fields/enums, old clients must handle them or the server must restrict exposure by client version.

### 8.3. Feature Flags Do Not Automatically Create Compatibility

Flags can keep new behavior OFF while deploying code, yet both branches must still compile, start up, and avoid breaking schemas. If v2 code requires a new column even with the flag OFF, the schema must be expanded first. If the OFF branch is no longer compatible with new data, toggling the flag OFF does not guarantee safe rollback.

## 9. Impact of Compatibility on Deployment Strategies

| Strategy | Period Requiring Compatibility | Risk If Contract Breaks | Mitigation |
| --- | --- | --- | --- |
| Recreate | External clients, workers, and data may still use old contract; rollback needs old code on current schema | Downtime and rollback fails to start if schema changed | Prepare compatible migrations, backup/restore, and test old clients |
| Rolling Update | Old and new Pods run concurrently, exchange APIs/events, and share database | Cross-version requests/events; failures appear only during overlap | Ensure backward/forward compatibility, contract tests, and expand-migrate-contract |
| Blue-Green | Blue and Green coexist; Blue may need to resume after cutover | Green writes data Blue cannot read; route rollback fails | Keep schema compatible with both slots during rollback window |
| Canary | Stable and Canary receive traffic concurrently; subset of users/tenants hits new version | Only Canary cohort hits contract bugs, or new data breaks Stable later | Bound scope, cross-version test, monitor data, and plan rollback |

### 9.1. Recreate Does Not Eliminate Compatibility Requirements

Recreate stops old Pods before creating new Pods in that Deployment, reducing in-workload coexistence. However, mobile clients, workers in other Deployments, queued events, and background jobs may still use the old contract. Rollback also requires old versions to read current data. Therefore, Recreate is not an excuse to run immediately destructive migrations.

### 9.2. Rolling Update Requires Bidirectional Compatibility

During rollout, a Service may send requests to either old or new Pods. If v2 is compatible only with v2, errors appear intermittently depending on which backend gets selected. Stage-test with both versions running concurrently and simulate cross-version requests/events.

### 9.3. Blue-Green Requires Compatibility Across the Rollback Window

Blue may be kept warm for rollback. If Green writes new data, Blue must be able to read that data, or you need a forward-fix/restore plan. Never drop old columns, alter semantics, or emit messages Blue cannot understand before the rollback window closes.

### 9.4. Canary Requires Cohort and Shared-Data Analysis

Canary may receive only 1–5% of traffic while still writing to the shared database. A transaction created by Canary may be processed by a Stable worker. Hence, limiting traffic percentage does not limit data blast radius. Check downstream consumers and shared data across cohorts.

## 10. Compatible Release Workflow

### 10.1. Before Making Changes

1. List producers, consumers, and supported versions.
2. Identify contract changes across API, database, events, config, and semantics.
3. Classify as additive or breaking; determine required compatibility directions.
4. Test old and new consumers via contract/integration tests.
5. Design an expand-migrate-contract migration if schemas change.
6. Estimate how long clients/partners may remain on old versions.
7. Document the rollback window and data conditions permitting rollback.

### 10.2. During Rollout

- Deploy expansions first: new fields/columns/events can be safely ignored.
- Keep consumers accepting both old and new data.
- Enable producers to emit new data only after required consumers support it.
- Open Canary or small cohorts; monitor errors by version and request type.
- Do not run contract migrations while consumers or rollbacks still depend on old structures.

### 10.3. After Rollout

- Verify no requests/events/queries still use old fields.
- Monitor consumer lag, retries, dead-letter queues, and parse errors.
- Reconcile data after backfills and dual-writes.
- Wait out the defined rollback window before contracting.
- Clean up old code paths, old schemas, config aliases, and flags once no consumers remain.
- Archive schema versions, migration IDs, image digests, and test evidence.

## 11. Contract Testing and Observing Compatibility

### 11.1. Contract Tests

Contract tests verify that producers meet consumer expectations. They can test:

- Required, optional, and nullable fields and data types.
- Enum values, formats, units, and semantics.
- Status codes, error codes, timeouts, and idempotency.
- Event ordering and partition keys.
- Permissions and behavior when fields are missing/unknown.

Consumer-driven contract tests shine when separate teams own separate services. Consumers publish expectations; providers run verification before release. Contract tests do not replace integration, load, or security tests, yet they catch breaking changes early.

### 11.2. Version Matrix Testing

Build a test matrix for pairs that can coexist:

| Producer | Consumer | Test Required |
| --- | --- | --- |
| v1 | v1 | Current baseline |
| v2 | v1 | New server/producer with old consumer |
| v1 | v2 | New consumer with old data/server |
| v2 | v2 | Interactions between new components |

For databases, include old/new schemas and backfilled/unbackfilled data. For events, test historically stored messages and new messages. For mobile clients, test all versions still under support.

### 11.3. Telemetry to Detect Compatibility Errors

Monitor:

- API 4xx/5xx, parse/deserialization errors, and unknown enums.
- Consumer lag, retries, dead-letter rates, and schema validation failures.
- Database errors such as unknown column, constraint violation, and null violation.
- Query logs still referencing old columns.
- Request share by client version and backend version.
- Business outcome discrepancies between Stable and Canary.

Attach `service_version`, `schema_version`, `client_version`, or `event_type` to relevant metrics and logs. Avoid putting user IDs, tokens, or sensitive data in metric labels.

## 12. Rollback and Limits of Reverting to an Old Version

### 12.1. Code Rollback Does Not Roll Back Schemas

Kubernetes commands:

```bash
kubectl -n production rollout history deployment/orders-api
kubectl -n production rollout undo deployment/orders-api
kubectl -n production rollout status deployment/orders-api --timeout=300s
```

These commands revert the Pod template to the previous revision. They do not reverse migrations, restore dropped columns, retract emitted events, or repair data written under new semantics. Before rolling back, confirm the old version can run against the current schema and data.

### 12.2. When Should You Not Roll Back Directly?

Do not revert straight to old code if:

- The database dropped or retyped an old field required by old code.
- New data cannot be interpreted properly by old code.
- New events have been emitted that old consumers cannot understand.
- Irreversible external side effects have already executed.
- Migrations altered permissions, constraints, or transaction ordering.

In those cases, you may need a forward-fix, an adapter/translation layer, a recovery migration, or a backup restore per data policy. Assess RPO and impact before restoring, as restores can discard valid transactions committed after the backup point.

### 12.3. Rollback Plans Must State Compatibility Explicitly

A strong rollback plan documents:

- Which version/artifact can be reverted to.
- Minimum schema required by that version.
- Event/config/client versions it understands.
- What data was written by the new version and how to handle it.
- Whether immediate rollback is safe or forward-fix is required.
- Decision owners and expected recovery time.

## 13. Operational Scenarios

### Scenario A — Response Field Added, Yet Old Clients Fail

Server v2 adds `delivery_window` to responses. An old mobile client uses a strict deserializer and rejects unknown fields.

**Analysis:** the change looks additive in JSON yet is incompatible with the actual consumer. Make clients tolerant, route by client version, or use API versioning. Before expanding rollout, check old-client share and parse-error telemetry.

### Scenario B — Enum Value Added, Crashing Workers

Producer emits `OrderPartiallyRefunded`, yet old workers know only three statuses and throw an exception on unrecognized values.

**Analysis:** adding an enum value breaks exhaustive consumers. Update workers to handle unknown values or deploy compatible consumers before the producer emits new values. Monitor dead-letter queues and retries.

### Scenario C — Rolling Update Alters Database Column Too Early

A migration renames `customer_name` to `display_name` before all v1 Pods are replaced. Old Pods begin throwing query errors.

**Analysis:** the migration breaks the contract while two versions run concurrently. Use expand-migrate-contract: add the new column, perform controlled dual-read/write, backfill, migrate consumers, and drop the old column in a subsequent release.

### Scenario D — Blue-Green Rollback Cannot Read Data

Green writes `amount_minor` in minor units; Blue reads only `amount` in major units. After cutover, the team switches the Service selector back to Blue and displayed amounts are wrong.

**Analysis:** route rollback succeeded, yet the data contract was incompatible. You need a distinct new field with explicit semantics, an adapter, or a compatible migration; never change units under the same field name.

### Scenario E — Small Canary Impacts the Entire System

Canary receives only 2% of requests yet emits a new event schema into a shared topic. Stable consumers fail to parse the event and backlog grows.

**Analysis:** a small request percentage does not contain shared-event blast radius. Stop the producer from emitting the new schema, inspect consumers and dead-letter queues, deploy tolerant consumers first, and then re-enable Canary.

## 14. Pre-Release Compatibility Review Runbook

| Step | Action Required | Evidence Required |
| --- | --- | --- |
| 1. Inventory | List active producers, consumers, clients, and versions | Dependency/consumer map |
| 2. Diff contract | Compare API/schema/event/config and semantics | Reviewed contract diff |
| 3. Classify | Mark additive, breaking, or undetermined | Compatibility decision and rationale |
| 4. Test matrix | Run old/new producer-consumer combinations | Contract/integration test results |
| 5. Data plan | Design expand, backfill, dual-read/write, contract | Migration plan and rollback constraints |
| 6. Release order | Choose consumer-first/producer-later or proper sequence | Approved release sequence |
| 7. Observe | Monitor parse errors, DB, event lag, and client versions | Version-segmented dashboards/alerts |
| 8. Promote | Expand traffic/features when gates pass | Approvals and evidence |
| 9. Contract | Remove old fields only after no consumers remain | Usage evidence and owner sign-off |
| 10. Close | Record versions, migrations, artifacts, and rollback decisions | Complete release record |

## 15. Version Compatibility Checklist

### Before Release

- [ ] Listed producers, consumers, workers, clients, and integration partners.
- [ ] Identified structural, data-type, semantic, validation, and permission changes.
- [ ] Classified additive vs. breaking based on actual consumers.
- [ ] Verified backward and forward compatibility for the transition period.
- [ ] Ran contract tests and the old/new version matrix.
- [ ] Planned database migrations with expand-migrate-contract where needed.
- [ ] Evaluated event schemas, enums, Protobuf field numbers, and retention.
- [ ] Rollback plan confirms old code can read current data.

### During Release

- [ ] Deployed expansions before producers emit new data.
- [ ] Old and new consumers can process data during the rollout window.
- [ ] Canary/Blue-Green/rolling metrics are split by version.
- [ ] No contract migration runs while consumers or rollbacks still depend on old fields.
- [ ] Monitoring parse errors, DB errors, queue lag, and client versions.

### After Release

- [ ] Backfills and dual-writes are reconciled.
- [ ] No consumers remain using old fields/schemas/configs.
- [ ] Rollback window has closed and owner approval granted before contracting.
- [ ] Removed old code paths/fields as planned.
- [ ] Archived migration IDs, schema versions, artifact digests, and test results.

## 16. Practice Exercises

### Exercise 1 — Classify API Changes

For each change, classify as additive or breaking and state conditions for it to be safe:

1. Add optional response field `estimated_delivery_at`.
2. Remove response field `customer_name`.
3. Add enum `partially_refunded`.
4. Change `amount` from VND to USD while keeping the same field name.
5. Add endpoint `GET /v2/reports` while keeping old endpoints intact.

**Hint:** 1 is usually additive if old consumers ignore unknown fields and new consumers tolerate missing fields; 2 is breaking; 3 can break exhaustive consumers; 4 breaks semantics; 5 is usually additive if auth, quotas, and routing are compatible.

### Exercise 2 — Choose Deployment Order

Worker v2 requires `delivery_window` in events, while the current producer does not emit it yet. Propose a deployment sequence so workers do not error during Rolling Update.

**Hint:** deploy workers capable of processing both old and new events first; verify consumers are running cleanly; then have producers begin emitting the field. New consumers must have defaults/fallbacks when the field is missing.

### Exercise 3 — Design a Column-Rename Migration

An application wants to rename `customer_name` to `display_name` in a large production table. Outline the expand, migrate, and contract steps, including backfill approach and conditions to drop the old column.

**Hint:** add a nullable column, deploy code with compatible read/write, backfill in batches, migrate all consumers, measure old-column usage, wait out the rollback window, then drop. Verify locks, replication lag, and migration re-runnability.

### Exercise 4 — Evaluate Blue-Green Rollback

Green has received traffic and written data under the new schema. Blue is still running but does not understand a new enum value. Should you simply switch the Service selector back to Blue? What should be prepared?

**Hint:** no, if Blue can error reading new data/events. Maintain compatible schemas/enums, adapters, or forward-fixes; reconcile data and establish rollback constraints before cutover.

### Exercise 5 — Handle a Canary Emitting a New Event

A 1% Canary emits a new event type onto a shared topic. Stable consumers begin retrying and backlog builds. State containment actions and the re-release order.

**Hint:** stop the producer from emitting the new event or revert Canary to Stable, inspect backlog/dead-letter queues; deploy consumers tolerant of the new event first, test the matrix, then turn the producer back on at low traffic and observe.

## Key Takeaways

- Additive changes extend a contract, yet are safe only when old and new consumers handle new or missing fields/values properly.
- Breaking changes include removals/renames, type/unit/semantic shifts, stricter validation, new enums for strict consumers, and behavioral changes.
- Backward compatibility protects old consumers from new producers; forward compatibility lets new consumers process data from old producers.
- Rolling Update and Blue-Green require compatibility while two versions coexist; even a small Canary can affect shared data or events.
- Databases should use expand-migrate-contract; never rename or drop columns before all old consumers have migrated.
- Contract tests must check both structure and behavior; monitor versions, parse errors, queue lag, and old-field usage.
- Code rollback does not automatically roll back schemas, events, data, or side effects; old versions must be able to read current data state.
- Execute contract/removal only after the rollback window closes, no old consumers remain, and verification evidence exists.
