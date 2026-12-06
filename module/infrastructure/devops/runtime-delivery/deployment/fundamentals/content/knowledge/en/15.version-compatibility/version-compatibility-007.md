# Update Ordering of Providers, Consumers, and Background Jobs

A distributed system rarely has only a single application version active at a time. During rolling updates, blue-green deployments, or per-service upgrades, old and new versions can run concurrently. A new API provider may serve old consumers; a new producer may emit messages that old consumers do not yet understand; a background job started the previous night may keep writing data after the application has been upgraded.

If components are updated in the wrong order, each process may remain healthy individually while no longer understanding the others' data contracts. Requests can fail due to renamed fields, messages end up in dead-letter queues, old jobs overwrite new results, or migrations prevent the previous version from starting again.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, version compatibility must be designed across the entire upgrade window, including providers, consumers, and background jobs. The key rule is identifying coexisting versions, expanding contracts first, transitioning parties in the right order, draining backlogged data, and only then removing old compatibility paths.

## 1. Why Does Update Ordering Matter?

During a release, components are not necessarily replaced simultaneously. Common scenarios:

- An API provider updates first while old clients keep sending requests.
- Consumers update via rolling update, so one group of instances reads new messages while another remains on the old version.
- A new producer emits messages with added fields while the queue still holds old messages.
- An old scheduler created jobs with payloads under the old schema; new workers must process them after deployment.
- The database schema is expanded while old background jobs still write to old columns.
- A batch job starts before the release and finishes after the release has switched to the new version.

Therefore, "successful deployment" of an individual service does not prove the overall system is compatible. Contracts between versions and data stored or transmitted across time boundaries must both be checked.

### Compatibility Window

A **compatibility window** is the period during which multiple versions or multiple data formats coexist. It begins when the first component is upgraded and ends when no component, message, job, or data still requires support for the old version.

Within this window, the system may simultaneously contain:

- New-version providers and old-version consumers.
- New-version consumers and messages under the old schema.
- New-version producers emitting new-schema messages.
- Old workers draining already-accepted work.
- Jobs scheduled by the previous version.
- Databases holding both old and new fields or structures.

Compatibility design must cover this entire set, not merely the newest version pair.

## 2. Distinguishing Providers, Consumers, Producers, and Background Jobs

A single component can hold multiple roles depending on the integration boundary.

| Role | Responsibility | Example |
|---|---|---|
| API provider | Exposes endpoints, schemas, and API behavior | `orders-service` exposes `GET /orders` |
| API consumer/client | Calls APIs and interprets responses | `checkout-service` calls `orders-service` |
| Message producer | Creates and sends events/messages | `orders-service` emits `OrderCreated` |
| Message consumer | Reads and processes events/messages | `billing-worker` receives `OrderCreated` |
| Scheduler | Creates or triggers scheduled work | `report-scheduler` emits `GenerateReport` |
| Background worker | Processes asynchronous work | `report-worker` generates report files |
| Database/schema owner | Manages storage structures and migrations | `orders-service` manages the `orders` table |

API provider/consumer and message producer/consumer relationships are similar but not identical. APIs are typically called synchronously and consumers receive responses immediately; messages can sit in queues for hours or days before processing. Consequently, message consumers must retain the ability to read old data longer.

Background jobs are also a form of consumer across time. Payloads created by a previous version may only be processed after workers have upgraded. You cannot assume every backlogged job vanishes once deployment finishes.

## 3. Two Compatibility Directions to Consider

A change may be compatible with the previous version yet incompatible with the next, or vice versa.

- **Backward compatibility:** the new version continues accepting data or calls created under the old contract.
- **Forward compatibility:** the old version can safely ignore or handle data created under the new contract.

For instance, adding an optional field to a JSON response is usually backward compatible if clients ignore unknown fields. However, renaming a required field or changing a data type can break old clients.

For messages, new consumers typically need to read both old and new schemas; new producers should emit the new schema only after all active consumers can read it.

### Compatibility Matrix

| Consumer | Old payload/API | New payload/API |
|---|---|---|
| Old consumer | Typically already supported | Safe only if consumer ignores extensions and contract permits |
| New consumer | Must be supported during transition | Supported under new version |

Never assume old consumers are always forward compatible. Some decoders reject unfamiliar fields, new enums, or unrecognized values. Verify actual behavior with contract tests.

### Safe Contract Change Rules

Usually safer when:

- Adding optional fields with sensible defaults.
- Adding new endpoints without deleting old endpoints.
- Adding enum values only when old consumers handle unknown values.
- Relaxing constraints so old consumers keep working.
- Preserving the meaning of existing fields.
- Using versioning when changes cannot be extended compatibly.

High-risk changes include removing/renaming fields, changing data types, changing units of measurement, altering status meanings, tightening validation, changing event ordering, or removing endpoints still in use.

## 4. Update Ordering for API Providers and Consumers

For synchronous APIs, a generally safe order is **provider expands first, consumers migrate second, provider retires the old contract last**.

Example: a provider wants to replace `/v1/customer-name` with `/v2/customer-profile`.

1. The provider deploys the new endpoint while keeping the old endpoint active.
2. The provider publishes the schema, semantics, timeouts, and error handling of the new endpoint.
3. Consumers are updated to call the new endpoint while retaining fallback or configuration to select the old endpoint.
4. Shift consumers in groups and monitor traffic across both endpoints.
5. Confirm all consumers have migrated, including batch jobs, external integrations, and supported old client versions.
6. Retire the old endpoint per deprecation policy.
7. Delete the old endpoint only after verifying no valid requests reach it.

~~~mermaid
sequenceDiagram
    participant P as API Provider
    participant C as API Consumer
    participant O as Observability
    P->>P: Deploy new endpoint, keep old endpoint
    P-->>C: Publish new contract
    C->>P: Call old endpoint
    C->>C: Deploy client supporting new endpoint
    C->>P: Gradually switch to new endpoint
    P->>O: Record traffic by endpoint/version
    O-->>C: Confirm consumers migrated
    P->>P: Deprecate then remove old endpoint
~~~

### When Do Consumers Need to Update Before the Provider?

Some changes require the provider to wait until consumers are ready. For example, a provider wants to begin sending a required header, requiring a new signature, or switching to a protocol old clients do not support. In that case:

1. Deploy the provider capable of accepting both old and new approaches.
2. Update consumers to send the new header/protocol without enforcing it system-wide yet.
3. Confirm new consumers operate properly.
4. Enable enforcement of the new requirement on the provider.
5. After all consumers migrate, remove the old support path.

In other words, the provider usually expands first, yet may need consumer support before the provider starts requiring or emitting new behavior. Distinguish between "the provider supports the new capability" and "the provider requires all consumers to use the new capability."

### External Consumers and Mobile Clients

Not every consumer can upgrade simultaneously. Mobile apps, external partners, IoT devices, or self-hosted customers have independent update cycles. Providers must maintain old contracts for the support window, expose versioned endpoints, or enforce pre-announced deprecation policies.

Internal deployment status cannot be used to conclude all external clients have updated.

## 5. Update Ordering for Message Producers and Consumers

For asynchronous messages, a generally safe order is **consumers understand the new schema first, then producers emit the new schema**.

Suppose a producer wants to add a `currency` field to the `PaymentRequested` message.

1. Update consumers to read old messages without `currency` and new messages with `currency`.
2. Deploy new consumers via rolling update.
3. Confirm all active consumers support the new schema.
4. Update producers to start sending `currency`.
5. Monitor consumer lag, deserialization errors, and DLQs.
6. Wait for old messages to finish processing or execute a migration/replay plan.
7. Remove old-schema read logic only when no old messages or old producers capable of emitting them remain.

~~~mermaid
flowchart TD
    A[Old consumers read v1 schema] --> B[Deploy consumers supporting v1 and v2]
    B --> C[Confirm all consumers compatible]
    C --> D[Deploy producers emitting v2 schema]
    D --> E[Queue may hold both v1 and v2]
    E --> F[Drain/replay v1 messages]
    F --> G[Confirm no v1 remains]
    G --> H[Remove v1 schema support in later release]
~~~

### Why Consumers Before Producers?

If producers emit new messages before consumers support the new schema, old consumers may:

- Reject deserialization and retry continuously.
- Send messages to the DLQ.
- Ignore the new field yet miscalculate because that field is effectively required.
- Crash or stall a partition/consumer group.
- Write incomplete data.

Deploying consumers first creates a phase where new consumers read both old and new forms. Producers can keep emitting the old form until every consumer is ready.

### When Is the Order Different?

If a change only extends the message and every old consumer has been verified to ignore unfamiliar fields, producers may emit the new field earlier. However, this must be a property verified by contract tests, not an assumption.

If producer and consumer reside in the same binary or upgrade atomically, the compatibility window may be shorter. Yet queues can still retain old messages, so new consumers must still read backlogged data.

## 6. Background Jobs Are Consumers Across Time

A background job is typically created at one point in time and executed at another. Payloads may sit in queues, databases, schedulers, or workflow engines while the application upgrades multiple times.

Example:

- Scheduler version 1 creates a `GenerateInvoice` job with field `customerId`.
- Worker version 2 is deployed afterward.
- A job sitting in the queue from the night before gets processed the next morning.
- If worker version 2 accepts only `accountId`, the old job fails even though the current scheduler already emits the new payload.

Therefore, job payloads must be treated as durable APIs. Every job should carry:

- Job type and payload schema version.
- Unique job ID.
- Immutable inputs or versioned data references.
- Idempotency key.
- Creation timestamp, deadline, and retry metadata.
- Handling rules when encountering an unsupported version.
- Observability, replay, and DLQ mechanisms.

### Upgrade Ordering for Schedulers and Workers

For payload changes, a generally safe sequence:

1. Upgrade workers to read both old and new payloads.
2. Confirm all workers can handle both forms.
3. Upgrade the scheduler to generate the new payload.
4. Monitor new jobs and backlogged jobs.
5. Wait for old jobs to complete or migrate them.
6. Remove old parsers in a subsequent release.

If old workers may still run during rollout, the scheduler must not yet generate payloads that old workers do not understand. You can temporarily keep the scheduler on the old version, pause creating new jobs, or route by job version during the transition.

## 7. Managing Queue Backlogs and Pending Messages

Queues are where data versions can outlive deployment durations. Before removing an old schema, determine how many old messages remain and the maximum time they can stay in the queue.

Questions to answer:

- What is the maximum queue retention?
- Are there delayed or scheduled messages not yet due for delivery?
- What is the current consumer lag and drain rate?
- Are there messages in retry queues or DLQs?
- Are there offline consumers still allowed to reconnect?
- Can messages be replayed from archives or event logs?
- Can old messages be safely migrated to the new schema?

Do not delete old-schema reading code simply because the primary queue is empty. Retry queues, DLQs, backups, archives, or paused workflows may still hold old payloads.

### Draining Backlogs Before Contracting

A safe workflow:

1. Identify which producers still emit the old schema.
2. Switch producers to the new schema once consumers are ready.
3. Monitor remaining old-schema message counts.
4. Handle retries and DLQs per policy.
5. Wait through maximum retention or migrate legacy data.
6. Verify no old producers/consumers can return.
7. Only then remove old schema support.

If the backlog is large, keep dual-readers longer or run a migration worker reading the old form and writing the new form. Migrations must be idempotent, checkpointed, and resumable after interruption.

## 8. Upgrade Ordering for Database Schemas and Applications

A database schema is a shared contract between code and persistent data. A breaking migration can prevent old versions from working during rollback or while old instances remain during a rolling update.

The **Expand–Migrate–Contract** pattern splits changes into phases.

### Expand

- Add new columns, tables, indexes, or endpoints.
- Retain old structures and compatible defaults.
- Avoid immediate renames/drops in the first release.
- Ensure old code keeps running against the expanded schema.

### Migrate

- Deploy code capable of reading both old and new structures.
- Shift writes to the new structure or run controlled dual-writes.
- Backfill data in batches with checkpoints.
- Compare old/new data for verification.
- Migrate consumers, workers, and reports to the new structure.

### Contract

- Confirm no code or jobs read/write the old structure.
- Confirm the rollback window has ended.
- Confirm backup and restore plans meet requirements.
- Drop old columns, tables, indexes, or compatibility paths in a separate release.

Example: renaming `customer_name` to `display_name`:

1. Add `display_name` column, keeping `customer_name`.
2. Deploy code reading `display_name` if present, falling back to `customer_name`.
3. Write both fields during transition if needed.
4. Backfill `display_name` for existing records.
5. Switch all readers and writers to `display_name`.
6. Verify no queries or jobs use `customer_name`.
7. Drop `customer_name` in a later release.

Never combine expand and contract into the same release if rollback capability between versions must be preserved.

## 9. Update Ordering Across Multiple Consumer Groups

A system may have diverse consumers sharing one contract: API clients, workers, reports, data pipelines, partners, and mobile apps. Upgrading one group does not prove every group is ready.

Maintain a consumer catalog:

| Consumer | Type | Upgrade method | Compatibility evidence |
|---|---|---|---|
| Web backend | API client | Rolling deploy | Contract tests and request telemetry |
| Mobile app | External client | Store release / adoption | Version adoption and API usage |
| Billing worker | Message consumer | Rolling deploy, drain | Deserialization tests, DLQ, and lag |
| Report job | Background task | Wait for schedule or run migration | Job version and reconciliation results |
| Data pipeline | Batch/stream consumer | Deploy per pipeline window | Schema registry and data quality |
| Partner integration | External consumer | Notice and deprecation deadline | Partner confirmation and traffic |
| Admin tool | API client | Internal release | Integration tests |

### Compatibility Inventory

Every contract should have an owner and a list of active consumers. Track them via service catalogs, schema registries, API gateway telemetry, or dependency maps.

Before deleting a field or endpoint, gather evidence of which consumers still use it. Do not ask only internal teams if the system has external clients or partners.

## 10. Dual-Read, Dual-Write, and Data Transition

During some migrations, code needs to read both old and new structures or write simultaneously to two places.

### Dual-Read

The application prefers reading the new structure, falling back to the old structure if absent. This enables gradual backfilling, though metrics are needed to track how often the fallback still triggers.

### Dual-Write

The application writes to both old and new structures during transition. Dual-writes carry non-atomicity risks when both targets are outside a single transaction. Outbox patterns, CDC, or a canonical data source can be used for retryable synchronization.

Never assume two independent writes always succeed together. Define how drift is detected, reconciled, and handled when one side fails.

### Backfill

Backfilling old data to a new structure requires:

- Running in bounded batches.
- Checkpointing to resume after stopping.
- Idempotency so reruns do not corrupt data.
- Throttling database load.
- Tracking processed records and errors.
- Comparing checksums/counts or business invariants.
- Avoiding overwriting newer updates with stale data.

When data can be updated concurrently, backfills must check versions or timestamps to avoid overwriting newer states.

## 11. Rollback Within the Compatibility Window

Rollback is more than restoring the old artifact. The old version must still read data, messages, sessions, and states created by the new version.

Before deployment, build a matrix:

| Component | Rollback question |
|---|---|
| API contract | Does the new provider still serve old endpoints? |
| Database | Is the new schema compatible with old code? |
| Messages | Do old consumers read new messages? |
| Background jobs | Can old workers process jobs created by the new scheduler? |
| Sessions/tokens | Can the old version verify and read new sessions? |
| Cache | Are key and value formats compatible? |
| External side effects | Can created transactions be reversed or deduplicated? |

If old code cannot read new data, artifact rollback can disrupt service. Options then include forward fixes, disabling capabilities, restoring data, or keeping a bridge version capable of reading both forms.

### Maintaining a Bridge Version

A bridge version is an intermediate version that understands both old and new contracts. It can be used to:

- Convert messages.
- Read both schemas.
- Write in the new format while still serving old clients.
- Act as an adapter between old and new APIs.
- Preserve rollback capability during transition.

Bridge code must have a clear expiration and removal criteria so it does not become a permanent compatibility branch.

## 12. Automating Upgrade Ordering in CI/CD

Pipelines should orchestrate ordering based on dependencies and compatibility gates rather than blindly running parallel deploys across all services.

A sample workflow:

~~~mermaid
flowchart TD
    A[Review schema/API change] --> B[Run compatibility tests]
    B --> C{Contract compatible?}
    C -->|No| X[Block release]
    C -->|Yes| D[Deploy consumers/workers dual-compatible]
    D --> E[Verify all active consumers]
    E --> F{Consumer coverage met?}
    F -->|No| X
    F -->|Yes| G[Deploy provider/producer new behavior]
    G --> H[Monitor traffic, backlog and errors]
    H --> I{Old payload/contract still used?}
    I -->|Yes| J[Keep compatibility path]
    J --> H
    I -->|No| K[Wait retention and rollback window]
    K --> L[Contract: remove old support]
~~~

### Recommended Gates

- **Schema validation:** the new schema is valid and versioned.
- **Backward/forward compatibility test:** tests old/new producer-consumer pairs.
- **Contract test:** providers and consumers meet the contract.
- **Deployment gate:** new consumers are deployed and Ready.
- **Coverage gate:** no incompatible consumers remain within required scope.
- **Backlog gate:** queues, retries, DLQs, and scheduled jobs are handled per plan.
- **Data gate:** backfill and data reconciliation pass.
- **Contract gate:** permits deleting old fields/endpoints only with proof of zero usage.

Pipelines should feature timeouts, recoverable state, and auditing. If a pipeline is interrupted between deploying consumers and producers, reruns must read actual state rather than assuming prior steps did not run.

## 13. Example: Changing the OrderCreated Schema Between orders-service and billing-worker

Suppose the current message is:

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ORD-2048",
  "customerId": "CUS-120"
}
~~~

The new version wants to add `accountId` and change how customers are represented. Do not delete `customerId` immediately because old `billing-worker` instances and backlogged messages still need it.

A safe sequence:

**Phase 1 — Consumers support both:** the new `billing-worker` reads `eventVersion` 1 and 2. If a v1 message has only `customerId`, the worker looks up `accountId` from a compatible data source or applies defined fallback rules. Consumers deploy first.

**Phase 2 — Verify consumers:** confirm all active workers, replay workers, DLQ processors, and recovery jobs understand version 2. Contract tests run against both payloads.

**Phase 3 — Producers switch:** `orders-service` starts emitting `eventVersion` 2 with `accountId`. If needed, both fields can be emitted during the transition period.

**Phase 4 — Drain backlog:** v1 messages remaining in queues, retries, and DLQs continue being processed by new workers. Dashboards track message counts by `eventVersion` and deserialization errors.

**Phase 5 — Contract:** after no producers emit v1, v1 queues/backlogs are processed, and retention and rollback windows close, the team evaluates removing the `customerId` fallback in a separate release.

If old workers need to roll back, producers must not yet emit payloads that old workers cannot understand, or a bridge consumer/route must protect recoverability.

## 14. Example: Upgrading Scheduler and Worker for Periodic Reports

Suppose `report-scheduler` version 1 creates job payloads:

~~~json
{
  "jobType": "GenerateReport",
  "jobVersion": 1,
  "reportId": "RPT-501",
  "format": "csv"
}
~~~

Version 2 wants to support `timezone` and `output destination`.

Sequence:

1. Upgrade `report-worker` to read `jobVersion` 1 and 2.
2. Run tests with old jobs created prior to release.
3. Deploy new workers via rolling update; both old and new workers read `jobVersion` 1.
4. Confirm all active workers support version 2.
5. Upgrade the scheduler to emit `jobVersion` 2.
6. Keep workers supporting version 1 for pending or retrying old jobs.
7. Monitor job successes, retries, DLQs, and processing durations.
8. After the old backlog drains and no old scheduler remains, remove the version 1 parser in a later release.

Even if the scheduler and worker deploy in the same pipeline, keep logical steps separated so workers are compatible before the scheduler emits new payloads.

## 15. Common Mistakes

- **Upgrading producers before consumers:** new messages arrive at old consumers and are rejected or mishandled.
- **Upgrading providers by immediately deleting old endpoints:** clients have not migrated yet.
- **Checking only current service versions:** overlooking pending jobs and backlogged messages.
- **Assuming unknown JSON fields are always ignored:** decoders may be strict or new enums may fail.
- **Dropping old schemas immediately after backfill:** batch jobs or old consumers may still query those fields.
- **Dual-writing without reconciliation:** two data sources diverge after a single-sided failure.
- **Committing offsets past incomplete records:** messages are skipped after restart.
- **Not versioning job payloads:** new workers do not know how to interpret old jobs.
- **Upgrading schedulers and workers out of order:** schedulers emit new data before workers are ready.
- **Overlooking external consumers:** partners or mobile clients still use the old contract.
- **Lacking a bridge version:** rollback requires an intermediate version that does not exist.
- **Lacking metrics by schema version:** teams cannot tell whether old data remains.
- **Running contract migrations too early:** the rollback window ends before all legacy tasks are processed.

## 16. Checklist for Upgrade Ordering of Providers, Consumers, and Background Jobs

### Before the Change

- [ ] Listed providers, consumers, producers, workers, schedulers, and external clients.
- [ ] Identified schema/API versions and active running versions.
- [ ] Classified changes as additive, behavior-changing, or breaking.
- [ ] Verified backward/forward compatibility via contract tests.
- [ ] Identified queue retention, retries, DLQs, and pending jobs.
- [ ] Assigned owners for each contract and prepared a rollback plan.

### During the Upgrade

- [ ] Providers expand contracts before retiring old behavior.
- [ ] Consumers support new payloads/APIs before producers require or emit them.
- [ ] New workers can read backlogged jobs and messages.
- [ ] Schedulers emit new payloads only after worker coverage is met.
- [ ] Backfills/dual-writes include checkpoints, idempotency, and reconciliation.
- [ ] Monitored deserialization errors, requests by API version, queue lag, and job versions.

### Before Contracting

- [ ] No producers still emit the old schema.
- [ ] No consumers/clients within supported scope need the old contract.
- [ ] Old queues, retries, DLQs, and scheduled jobs have been processed.
- [ ] Backfill and data validation are complete.
- [ ] The rollback window has ended or bridge/forward recovery is in place.
- [ ] Telemetry evidence and owner sign-off exist before removing old compatibility paths.

## Conclusion

Upgrade ordering depends on data flow direction and contracts. For APIs, providers usually expand capabilities first, consumers transition second, and providers retire old contracts only when no clients remain. For messages, consumers generally need to read the new schema before producers emit it. For background jobs, workers must understand new payloads before schedulers generate jobs in the new format, while still processing backlogged old jobs.

The compatibility window ends only when no instances, clients, messages, jobs, retries, or data still depend on the old compatibility path. Combining schema versioning, contract testing, expand–migrate–contract, telemetry, and rollback plans enables components to upgrade incrementally while keeping the entire system operational.
