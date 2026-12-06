# Assessing Data, API, and Configuration Compatibility

An application version can build cleanly and pass unit tests yet still fail when deployed alongside a currently running version. The cause often lies in shared contracts between the application and other systems: data structures, APIs, queue messages, or runtime configuration. During a rolling deployment, old and new versions may even run concurrently. A change that works only with the new version can break requests, jobs, or data produced by the old version.

**Compatibility assessment** is the process of determining which components and versions can operate together safely before, during, and after a deployment. In DEVOPS_DEPLOYMENT_FUNDAMENTALS, this assessment guides migration ordering, API release strategies, configuration delivery, and when old structures can safely be removed. It also determines whether rollback is feasible or whether roll-forward or separate data recovery is needed.

## 1. Compatibility Has Multiple Dimensions

A deployment change can affect several contracts at once. Identify at least four categories:

- **Data compatibility:** can the application version read and write data created by the previous version? Have schemas, data types, constraints, indexes, or storage formats changed?
- **API compatibility:** can clients and dependent services continue calling endpoints, sending requests, and parsing responses from the new version?
- **Configuration compatibility:** does the application understand the environment variables, config files, default values, and secret references currently supplied?
- **Message and protocol compatibility:** can producers and consumers exchange messages, events, or payloads already sitting in queues without losing the ability to process them?

Compatibility also has a time dimension. A change must be evaluated against the running version, the version being rolled out, un-upgraded clients, and consumers that might process older messages hours or days later. Testing the new version in isolation is not enough.

## 2. Distinguishing Backward Compatibility and Forward Compatibility

These two concepts are commonly used when evaluating schema, API, and message changes:

**Backward compatibility** means the new version can work with data or inputs created under old conventions. For example, a new application can still read database rows that do not yet have values in a newly added column.

**Forward compatibility** means the old version can continue processing data or inputs created under new conventions, within designed limits. For example, an old consumer ignores an unknown new event field instead of rejecting the entire message.

In rollouts where multiple versions coexist, both directions may be required. The new version usually must read old data; the old version may need to keep running while the new version has already started writing data. The required level of compatibility depends on deployment order and how data is transformed.

| Change | Backward compatibility question | Forward compatibility question |
|---|---|---|
| Add nullable column | Can new code read old rows without the column? | Does old code ignore the new column on read/write? |
| Add API response field | Can new clients handle responses from the old server? | Do old clients ignore the new field from the new server? |
| Add event type | Can new consumers handle old events? | Do old consumers ignore or safely handle new events? |
| Rename config key | Does the new version accept the old name during transition? | Does the old version work when the new config is added? |

Do not assume adding a field is always safe. A client using a strict parser may reject unknown response fields; a database trigger or stored procedure may depend on column count; a consumer may treat an unknown enum as an error. Compatibility must be verified against actual contracts and implementations.

## 3. Assessing Data and Schema Compatibility

A database schema is a contract between the application and stored data. Schema changes can impact queries, ORM mappings, reports, background jobs, stored procedures, ETL pipelines, and other services sharing the database.

Before migrating, determine:

- Which tables, columns, data types, constraints, indexes, views, triggers, or procedures change?
- How do old and new application versions access those objects?
- Does existing data contain nulls, duplicates, or formats violating new assumptions?
- Does the change require backfilling or transforming existing data?
- Will the migration lock tables, generate heavy I/O, or increase query duration?
- Are consumers outside the primary application reading this schema?
- If the rollout stops midway, can the migration resume safely or does it require a separate recovery step?

### Generally Lower-Risk Changes

Some changes can preserve compatibility if designed carefully:

- Adding a nullable column when old code does not depend on a fixed column count.
- Adding a table or index that does not alter existing query results.
- Adding an optional field with an appropriate default and read logic that handles old data.
- Widening data type bounds without changing how values are interpreted.

However, these changes still require checking constraints, triggers, `SELECT *` queries, ORM mappings, and shared consumers. For instance, adding a `NOT NULL` column without a default fails on populated tables; adding a large index can increase load or lock tables depending on the database and index creation method.

### Changes That Risk Breaking Compatibility

These operations require an explicit transition plan:

- Dropping or renaming columns, tables, endpoints, or message fields.
- Changing data types or units of measurement, such as integer to string or seconds to milliseconds.
- Changing the meaning of existing values without converting data.
- Adding mandatory constraints when existing data does not yet satisfy them.
- Changing data encoding, normalization, or partitioning.
- Narrowing valid enum values or business states.

A change can preserve a field name and still break compatibility if the field's meaning changes. For example, if `amount` was previously stored in VND and the new version interprets the same value in thousands of VND, the schema remains valid while business results become wrong. Therefore, assessment must inspect data semantics, not only structure.

## 4. Using the Expand–Migrate–Contract Strategy

For potentially breaking schema changes, split the change into phases so old and new versions can operate together safely during the rollout window.

```mermaid
flowchart LR
    A[Expand schema] --> B[Deploy code compatible with old and new]
    B --> C[Backfill or migrate data]
    C --> D[Switch reads and writes]
    D --> E[Verify no old consumers remain]
    E --> F[Contract old schema]
```

**Expand:** add new structures without removing old structures. For example, add a nullable `delivery_status` column while keeping `status`.

**Deploy compatible code:** release a version able to read both old and new structures. During transition, code may dual-write both fields or maintain an explicit mapping rule.

**Migrate/backfill:** convert historical data to the new structure in bounded batches. Backfills should be resumable after interruption, checkpointed, and idempotent on rerun.

**Switch:** shift primary reads and writes to the new structure. Monitor errors, remaining unmigrated row counts, drift between the two fields, and any consumers still using the old structure.

**Contract:** delete the old column or code path only after confirming all application versions, jobs, reports, and consumers no longer depend on it. This step usually occurs in a later release, once the rollback window to the old version has closed.

Do not combine expand and contract into a single deployment if the old version might still run. If you roll back to old code after the old column has been dropped, the application may fail to start or queries may fail.

## 5. Checking API and Client Contract Compatibility

An API is a contract between provider and consumer. The provider may be a backend service; consumers may be web/mobile apps, partners, workers, or other internal services. Before release, verify requests, responses, errors, authentication, and business semantics.

Changes to review:

**Endpoints and methods:** changing paths, HTTP methods, or routing can make old clients unable to reach the service.

**Request schemas:** renaming fields, changing types, turning optional fields into required ones, or adding new enums can cause old clients to send invalid requests.

**Response schemas:** removing fields, changing types, altering nested structures, or changing null representation can break client response parsing.

**Status codes and errors:** changing `404` to `403`, switching from synchronous errors to asynchronous handling, or altering error codes can break consumer retry and error-handling logic.

**Semantics:** keeping the same request while changing result ordering, units, pagination rules, or idempotency still breaks the contract even if the schema looks unchanged.

**Authentication and permissions:** changing scopes, audiences, token claims, or permission checks can lock out clients even though the endpoint still exists.

API changes are generally safer when adding optional fields, keeping old field meanings intact, and letting consumers ignore unknown data. But this holds true only if clients and frameworks actually allow unknown fields to be ignored. For incompatible changes, use versioned endpoints, content negotiation, or a deprecation period with clear announcements and deadlines.

### Consumer-Driven Contract Testing

Contract tests verify that a provider satisfies the expectations its consumers rely on. Consumers specify the requests and responses they require; the provider runs tests to verify the contract before release. This catches accidental field removals or behavior changes that internal provider tests miss.

Include key consumers: web apps, supported mobile app versions, internal services, partners, and background workers. Mobile apps may upgrade weeks slower than backends; testing only against the latest client version can miss compatibility bugs.

## 6. Message and Asynchronous Data Compatibility

Queues and event streams create another contract type: a producer writes a message at one time, and a consumer may process it minutes or days later. During that interval, schemas and consumer code may have changed.

Before altering a message schema, determine:

- Can old and new producers both emit messages during rollout?
- Can old and new consumers read messages from both producers?
- How long might backlogged messages in queues continue using the old schema?
- Do consumers ignore unknown fields and handle default values properly?
- Will changing enums, required fields, or encoding send old messages to a dead-letter queue?
- Can messages be replayed after upgrading consumers?

A safe approach is to add optional fields, preserve old interpretations, and deploy consumers capable of reading both formats before producers start writing the new format. Remove old fields only after queue backlogs, dead-letter queues, and related producers/consumers have been drained or updated.

With a schema registry, choose a compatibility mode matching your rollout pattern and serializer/deserializer capabilities. Configuring backward, forward, or full compatibility enforces certain schema constraints, but it does not replace business semantic testing or real consumer checks.

## 7. Assessing Configuration Compatibility

Configuration is also a contract between the pipeline, platform, and application. A new version may require new environment variables, rename keys, change data types, or alter defaults. If configuration is not updated in lockstep or is incompatible with the old version, the application can fail to start or misbehave.

Questions to answer:

- Is a new configuration key mandatory? If missing, does the application have a safe default?
- Is the old key still supported during the transition period?
- Have data types or units changed, e.g., is `TIMEOUT=30` seconds or milliseconds?
- Are valid values, min/max bounds, and formats validated?
- Are secret references named properly, scoped to the right environment, authorized, and valid?
- Is configuration loaded at startup or reloadable? Do changes require restarts?
- Can coexisting old and new versions share a single configuration set?

When renaming a key, support both new and old keys during a transition period. Have the application prefer the new key, log a warning when the old key is used, and drop support for the old key in a later release after confirming all environments are updated.

Never change defaults silently if they affect security or business behavior. For instance, changing `TLS_REQUIRED` from `false` to `true` can prevent an older integration from connecting to an endpoint without TLS configured. Default changes must be noted clearly in release notes and tested against real configuration.

## 8. Compatibility Matrix During Rollout

During a rolling deployment, multiple versions can run simultaneously. A matrix helps identify version pairs requiring verification:

| Component | Old version | New version | What to verify |
|---|---|---|---|
| Application code | 3.3.x | 3.4.0 | Can both versions run concurrently during rollout? |
| Database schema | Schema N | Schema N+1 | Does old code work with N+1, and does new code read N data? |
| API provider | API v1 | Extended API v1 | Can old clients keep sending requests and reading responses? |
| Message producer | Event v1 | Event v1 with new field | Can old consumers process the new events? |
| Configuration | Old key | New and old keys | Can both versions use the configuration during transition? |

Not every combination must be supported indefinitely. Clearly identify combinations that exist during the rollout and rollback windows. For instance, if old code only supports schema N, migration N+1 must wait until old code is replaced, or schema N compatibility must be preserved until the rollback window ends.

A sequence diagram clarifies the ordering:

```mermaid
sequenceDiagram
    participant DB as Database
    participant Old as App 3.3
    participant New as App 3.4
    DB->>DB: Expand schema N+1
    Old->>DB: Continue using old fields
    New->>DB: Read old and new fields
    DB->>DB: Backfill existing records
    New->>DB: Switch to new field
    Old->>DB: Old version removed after rollout
    DB->>DB: Contract schema in later release
```

## 9. Types of Tests Needed Before Deployment

Compatibility assessment should be backed by multi-level testing:

- **Schema migration test:** apply migrations on a representative copy of data; check duration, locks, constraints, backfills, and resumability after interruption.
- **Old/new application compatibility test:** run the old version against the new schema and the new version against old data.
- **API contract test:** verify the provider fulfills contracts of supported consumers.
- **Consumer/provider integration test:** run real cross-service flows including authentication, errors, and timeouts.
- **Message compatibility test:** test old and new producers/consumers with sample messages, backlogs, and replays.
- **Configuration validation test:** check required keys, defaults, data types, boundary values, secret references, and environment-specific settings.
- **Rollback test:** verify whether old code can run with the post-migration schema, API, and configuration; if not, test the roll-forward plan.
- **End-to-end test:** confirm critical business flows remain accurate after combining all components.

Test data should include historical rows, null values, boundary values, non-standard data, and edge cases. Generating only fresh data matching the new schema can miss bugs when the application reads historical data.

## 10. Example: Upgrading Orders API from 3.3 to 3.4

Suppose version `3.4.0` needs to move delivery status from `status` to `delivery_status`, add `estimated_arrival` to the API response, and rename config key `ROUTE_TIMEOUT` to `DELIVERY_ROUTE_TIMEOUT`.

If the column, API field, and config key are renamed in a single release, running `3.3.x` instances may fail immediately once the schema or config changes. Old clients may also fail to understand the new response. The team should break the change into steps:

1. Add nullable `delivery_status` column; keep `status` so 3.3 code continues operating.
2. Release 3.4 code capable of reading both columns and supporting both old and new config keys. When the new key is present, prefer it; if only the old key exists, log a warning.
3. Backfill data from `status` to `delivery_status` in batches, tracking migrated row counts and ensuring safe rerun.
4. Add `estimated_arrival` as an optional response field; verify old clients ignore unknown fields or keep a separate API version if clients do not.
5. Run contract tests, historical data tests, and test 3.3 code against the expanded schema.
6. Roll out 3.4 in small batches, watching query errors, response contracts, and order processing rates.
7. Only after all instances and consumers have migrated, the 3.3 rollback window has closed, and data is verified, schedule a subsequent release to drop `status` and the old config key.

If the 3.4 rollout must roll back before the contract step, 3.3 code can still use `status`. Had the old column already been dropped, rollback would no longer be safe. That is why the contract step should be separated from the initial rollout.

## 11. Deciding to Proceed, Delay, or Change the Plan

Compatibility assessment outcomes should lead to clear decisions. Classify them as follows:

| Outcome | Example | Action |
|---|---|---|
| Compatible | Optional field added; both old and new code handle it | Proceed per rollout plan |
| Compatible with transition | Requires dual-read/dual-write or temporary support for old keys | Proceed in phases and track transition deadline |
| Breaking but schedulable | Dropping old API or column after consumers migrate | Split into separate release with deprecation window and consumer confirmation |
| Incompatible or unknown | Old code cannot read new schema; unknown which clients call endpoint | Halt rollout, gather evidence, or redesign change ordering |

When breaking changes are discovered, options include keeping old structures longer, adding a translation layer, versioning the API, deploying consumers before producers, delaying the migration, or preparing roll-forward. Do not rely on rollback as the default fallback once data has been irreversibly transformed.

## 12. Pre-Release Compatibility Assessment Checklist

Before allowing rollout, the owner must confirm:

- Producers, consumers, clients, and jobs depending on changed schemas/APIs/configs/messages are listed.
- Backward and forward compatibility requirements across rollout and rollback windows are defined.
- Migrations preserve compatibility with the running version or follow an approved transition order.
- Historical data, nulls, boundary values, and backlogged messages have been tested.
- API contract tests cover supported clients and critical error behaviors.
- New configuration has schemas, defaults, validation, and a transition plan for old keys.
- Consumers and producers can operate together during the upgrade phase.
- Backfills include checkpoints, load limits, and safe reruns.
- Criteria exist for post-migration data verification and post-rollout compatibility error monitoring.
- Rollback or roll-forward has been evaluated against actual schema and data state.
- Removal of old structures has its own completion criteria and does not occur while dependencies remain.

Assessing data, API, and configuration compatibility gives teams visibility into the contracts a deployment might alter. When contracts are tested against old versions, new versions, and real consumers, teams can sequence migrations and rollouts safely, preserve recoverability, and prevent a small change from causing a system-wide outage.
