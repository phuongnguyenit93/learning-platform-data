# Adding New Attributes or Structures Before Code Starts Using Them

A data change often starts with the need to add a new field, table, record type, or attribute. For instance, an order service needs to store delivery instructions; a payment service needs to track multiple attempts for a transaction; an event needs a source identifier. If new code is deployed before the storage structure or data contract is ready, the application may query a non-existent column, write to an uncreated table, or emit messages that old consumers do not understand.

The safe approach is to **expand the data structure first, and then deploy code that uses it**. This is the expand step in the expand-and-contract strategy. The new structure is added in a manner that remains compatible with the currently running application version. Only after the migration completes and is verified does the new application version begin reading or writing that attribute. Making the attribute required and removing old structures happen later in separate changes.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this ordering is especially important when rolling deployments cause old and new versions to run concurrently for a period. Databases, message brokers, and consumers may be accessed simultaneously by multiple versions. Therefore, a migration is only considered safe when all versions that must coexist can work with the data structure during the transition phase.

## 1. Why Must Structures Be Added Before Code Uses Them?

Applications and data structures have a dependency relationship. Code may reference columns, tables, indexes, data types, or fields in a message schema. If the structure does not exist yet, the corresponding operation fails.

For example, a new version of `orders-api` wants to save `delivery_note` into the `orders` table. If the new code rolls out before the migration, order creation requests may run `INSERT` or `UPDATE` statements containing `delivery_note` while the database lacks that column. The result is query failures and incomplete transactions.

If the migration is performed first in a compatible way:

- The old version continues reading and writing existing columns.
- The new column exists, remaining `NULL` or unused.
- The new version deployed afterward can start writing the new attribute.
- Old and new instances can access the database concurrently during a rolling update.

Adding first decouples schema changes from code changes. It creates a transition window where the structure is ready while the new behavior is not yet activated.

## 2. Backward-Compatible Expansion Principles

A change is considered compatible during transition when currently supported application versions can continue operating with the new structure.

Common principles:

- Add new columns as nullable before requiring every record to have a value.
- Add new tables without altering the semantics or constraints of old tables.
- Add optional fields to message or API schemas following compatibility rules.
- Keep the names, types, and meanings of existing fields unchanged.
- Do not drop or rename fields still used by the old version.
- Do not change constraints in a way that invalidates legacy data or old code.
- Define default values and behavior clearly when the new field has no data yet.

An additive migration can still cause disruption if it requires long table locks, rewrites all data, or builds indexes in a way that blocks writes. Therefore, "additive-only" does not automatically mean "zero-risk". Inspect how the database engine executes DDL, table size, and production load.

## 3. Compatibility Matrix Between Schema and Application Versions

In a rolling deployment, instances are not replaced all at once. Therefore, every combination that can occur must be checked.

| Application Version | Old Schema | Expanded Schema |
|---|---|---|
| Old code | Works before change | Must keep working |
| New code using new field | May fail if deployed out of order | Works after migration completes |

The safe order is:

1. Expand the database.
2. Verify the new structure is ready across relevant databases or shards.
3. Deploy new code capable of using that structure.
4. Monitor the version and data transition.

The combination of new code with the old schema is generally unsupported once code accesses the new field. Pipelines should prevent new code from deploying before its corresponding migration.

Workers, cron jobs, consumers, reports, and admin tools must also be accounted for. An API might already be updated while an old batch job still reads the schema under prior assumptions.

## 4. The Expand-and-Contract Workflow

Expand-and-contract breaks a breaking change into multiple small phases. The expand phase creates the new structure while old code can still use it. The migration phase updates code and data. The contract phase happens only when no consumers still need the old structure.

A typical cycle:

1. **Expand:** add new columns, tables, fields, or structures compatibly.
2. **Deploy compatibility code:** deploy code that understands the new structure while still handling old data states.
3. **Backfill:** populate historical data if business rules require it.
4. **Switch usage:** gradually move reads or writes to the new structure.
5. **Verify:** validate data, consumers, and migrated workloads.
6. **Contract:** in a later release, apply required constraints or remove old structures once safe.

~~~mermaid
flowchart TD
    A["Assess current structures and consumers"] --> B["Expand: add compatible new structure"]
    B --> C["Verify migration on target databases"]
    C --> D["Deploy compatible code"]
    D --> E["Backfill data if needed"]
    E --> F["Switch reads/writes to new structure"]
    F --> G["Verify all consumers have switched"]
    G --> H["Contract in a separate release"]
~~~

Do not bundle expand, backfill, read/write switchover, and contract into a single migration. When each step can be observed and paused independently, teams can isolate root causes and recover more easily.

## 5. Designing New Attributes Before Creating Migrations

Before adding a field, clarify the meaning of the data and how it will be used. A syntactically valid field name is not enough to guarantee data correctness.

Define:

- Field name and business definition.
- Data type, length, precision, and unit of measurement.
- Whether the field can be absent (nullable).
- Whether a default value carries business meaning or is merely a technical placeholder.
- Which component is the source of truth.
- Which components read and write the field.
- Whether historical data needs backfilling.
- Whether the field contains sensitive or personal data.
- Validation rules and handling of invalid values.
- When the field can become mandatory.

For example, `delivery_note` may be optional text. If a user enters no delivery instructions, `NULL` may mean "not provided". Do not automatically replace `NULL` with an empty string if the two states mean different things to the business.

For monetary amounts, timestamps, coordinates, or units, define representation conventions before creating the field. For instance, an `amount` needs a `currency`; a `timestamp` needs a timezone or UTC convention. Changing data types after multiple consumers adopt them is usually far harder than designing them properly upfront.

## 6. Adding Nullable Columns Before Making Values Mandatory

A common approach is adding a new column as nullable. Old code does not need to supply a value, and existing records remain valid.

Illustrative example:

~~~sql
ALTER TABLE orders
ADD COLUMN delivery_note TEXT NULL;
~~~

The statement above only illustrates the concept. Exact syntax and locking impact depend on the database engine and version. Before running in production, inspect documentation for the DBMS in use, table size, DDL duration, and write availability during migration.

After the column is created:

- Old code that does not reference the new column continues working.
- New code can read `NULL` values and handle them per defined rules.
- New code can begin writing values when provided by users.
- Historical data remains `NULL` until a backfill plan runs.

Even if a field is meant to be mandatory, avoid adding `NOT NULL` immediately upon column creation on a populated table. Create the compatible structure, populate and verify the data first, and then add the constraint in a later step.

### Why Is NULL Often Safer Than an Arbitrary Default?

A default can assign every legacy record the exact same value even if it does not reflect reality. For example, defaulting `delivery_note` to "None" might prevent the system from distinguishing users who confirmed no instructions are needed from records where the data was never collected.

If a default is needed for new records, clarify whether it carries business meaning. Also check whether the database engine performs a table rewrite or takes a long lock when adding a column with a default.

## 7. Adding New Tables or Relational Structures

Not every change is adding a column. A new business capability may require a separate table to store data with an independent lifecycle.

For example, an order may have multiple delivery attempts. Instead of adding multiple columns like `attempt_1`, `attempt_2`, `attempt_3` to the `orders` table, the team can create a `delivery_attempts` table.

~~~sql
CREATE TABLE delivery_attempts (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    attempted_at TIMESTAMP NOT NULL,
    status VARCHAR(32) NOT NULL
);
~~~

This example does not show all required indexes, foreign keys, ID generation types, or partitioning strategies. Specific details must match the database engine and actual load.

When adding a new table:

- The old table remains intact and continues to be used by old code.
- The new table is created before new code writes to it.
- Rules linking to parent records must be clear.
- Indexes should serve expected queries.
- Deletion, archiving, and retention policies must be defined.
- Read/write permissions for the application and migration roles must be scoped appropriately.
- New consumers are activated only after the table and its dependencies are ready.

When adding foreign keys on large tables, constraint validation can be slow or take locks depending on the database. Some engines support adding constraints as unvalidated and validating them separately; exact methods depend on the engine used.

## 8. Indexes and Constraints Are Part of Structural Changes

A new column may be created quickly, yet queries using that column will be slow without an index. Conversely, building an index on a large table can spike I/O, CPU, or block writes.

Before creating an index, verify:

- Which queries will filter, join, or sort on the new field?
- What are the expected cardinality and data distribution?
- Will the index noticeably increase write overhead?
- Does the database support online or concurrent index creation?
- Can the index build resume if interrupted?
- Are temporary disk space and I/O headroom sufficient?

Avoid habitually indexing every field. Indexes must tie back to actual queries and be verified with execution plans or appropriate testing.

Constraints such as `NOT NULL`, `UNIQUE`, `CHECK`, or foreign keys must also be applied in order. With unnormalized legacy data, adding a constraint immediately can fail or block writes. Data may need checking and cleanup of violations before enabling the constraint.

## 9. Adding Fields to API and Message Schemas

Data structures do not live solely in databases. They also exist in JSON APIs, events, message brokers, exchange files, or data warehouse schemas.

When adding a field to an API response, check whether old consumers accept unknown fields. Many clients ignore unknown fields, but some using strict parsers or fixed-type deserialization may reject the payload.

For API requests, new fields should initially be optional if old clients do not send them yet. The server must have deterministic behavior when the field is absent.

For events or messages:

- New producers can emit the new field following compatible schemas.
- Old consumers must be able to ignore unknown fields if formats and libraries support it.
- New consumers must handle old messages that lack the new field.
- Schema registries should enforce appropriate compatibility modes.
- Never reuse field identifiers of deleted fields in field-numbered formats.
- Test both new producers with old consumers and old producers with new consumers.

For example, adding `delivery_zone` to an `OrderCreated` event can be an additive change. New consumers must handle legacy events without `delivery_zone`; old consumers must not crash upon receiving new events containing it. If the new field is required to process a flow, deploy compatible consumers before producers start emitting data that depends on it.

## 10. Running Migrations Independently of Code

Migrations should run and be verified as a separate step in the pipeline. This allows the pipeline to enforce ordering and prevents new code from running ahead of the schema.

A migration workflow typically involves:

1. Checking whether the migration ID has already run.
2. Verifying the target environment and database.
3. Checking permissions and dependency states.
4. Executing DDL using the appropriate strategy.
5. Verifying that columns, tables, indexes, or schema versions are present.
6. Recording the migration ID, timestamp, and outcome.
7. Allowing the code deployment stage to proceed only once conditions pass.

Migrations need safe re-run behavior or a migration history mechanism so the pipeline does not accidentally re-execute inappropriate operations. Never assume all DDL statements are idempotent. If a migration runs partially and fails, inspect database state before retrying.

The migration account should have necessary permissions scoped appropriately to the schema. Application runtime accounts should not hold schema-administration privileges just to perform normal data reads and writes.

## 11. Checking DDL Impact Before Production

Adding a column or table can have vastly different impacts depending on the database engine, version, and data volume. Evaluate:

- Does the DDL require an exclusive lock?
- Could the lock last long enough to block write requests?
- Does it rewrite the entire table or rebuild indexes?
- Does it consume heavy WAL, transaction logs, or temporary space?
- Could replication lag spike?
- Can the migration be safely canceled?
- If the connection drops, how is the DDL's state determined?
- Should it run during off-peak hours or shard by shard?

Testing migrations against a database with production-like size and data distribution provides far better insight than an empty database. Measure execution duration, lock waits, I/O, and impact on active workloads.

If a migration risks long locks, look for online DDL options or break operations down according to engine capabilities. Do not rely on a syntax labeled "online" by name alone without verifying the limitations and prerequisites of that database version.

## 12. Backfilling Historical Data

After adding a field, new data and old data may be in different states. If business requirements dictate that historical records have values for the new field, a backfill is needed.

Backfilling is the process of updating existing records according to the new rules. It should be treated as a separate data task with progress tracking, load limits, and resumability after interruption.

A safe workflow:

1. Identify the source data used to derive the new value.
2. Validate sample data and transformation rules.
3. Test on a replica or small subset.
4. Split data into bounded batches.
5. Update only unprocessed records or records lacking a value.
6. Write checkpoints recording the last completed batch.
7. Rate-limit execution to avoid starving production traffic of resources.
8. Track counts of processed, skipped, and failed records.
9. Ensure re-runs produce identical results and never overwrite newer data.
10. Reconcile totals and check data quality upon completion.

### Idempotency and Avoiding Overwriting New Data

Backfills may re-run after failures. Therefore, operations must be idempotent or use clear update conditions. If the application has already written a new value for a record, the backfill must not overwrite it with a value derived from legacy data.

An illustrative statement might update only when the new column is still `NULL`:

~~~sql
UPDATE orders
SET delivery_note = legacy_delivery_instruction
WHERE id > :last_id
  AND id <= :batch_end
  AND delivery_note IS NULL;
~~~

This is SQL pseudocode illustrating the principle; parameter syntax and performance depend on the database. If source data changes concurrently, define rules for source precedence and conflict handling.

### Do Not Run Large Backfills in a Single Transaction

A long-running transaction can hold locks, generate massive logs, spike replication lag, and make rollbacks expensive. Split into batches, commit incrementally, and monitor impact. Batch sizes should be measured rather than set overly large simply to finish faster.

## 13. Reading and Writing During the Transition Phase

During a rolling deployment, old and new code may run concurrently. Behavior must be designed so the two versions do not lose each other's data.

A common pattern:

- Old code continues reading old fields.
- New code reads the new field if populated, or falls back to the old field during transition.
- New code writes the new field per defined rules.
- Backfill populates historical data.
- After data is verified, new code switches fully to the new field.

Watch out for ORMs or full-row update statements. An old instance that reads a row before new code writes the new field and then saves the entire row could inadvertently overwrite the new field with `NULL` or a stale value. Prefer partial updates modifying only the columns the operation actually owns, and verify ORM behavior when the schema changes.

### Dual-Writes Can Create Two Sources of Truth

One transition technique is writing both the old and new fields simultaneously. This helps maintain compatibility, but creates risk if one write succeeds and the other fails.

If dual-write is necessary, define:

- Write order and behavior when one side fails.
- How to retry without duplicating data.
- The authoritative source in case of divergence.
- How discrepancies are detected and repaired.
- When to stop writing the old field.

Do not use dual-write merely for convenience. Whenever possible, pick one authoritative source of truth and use transactions, outbox, or a controlled synchronization mechanism to avoid half-completed states.

## 14. When Should the New Field Become Mandatory?

Once the new field is added, code is using it, and historical data is backfilled, the team may want to apply `NOT NULL` or other constraints.

Before doing so, confirm:

- All existing records hold valid values.
- All active writers populate the new field.
- No legacy workers or batch jobs remain that create records missing the field.
- All replicas and consumers run compatible versions.
- No import processes or admin tools omit the field.
- Data checks find zero `NULL` or invalid values.
- Adding the constraint will not cause unacceptable locks or downtime.

This can be split into two changes: first deploy code that always writes the new value; afterward audit the data and add the constraint. In some databases, constraints can be added unvalidated and validated separately, though specifics depend on the engine.

Do not turn a field `NOT NULL` merely because a backfill finished once. A still-active old writer could insert a record missing the field right after the check.

## 15. Compatibility Testing Before and During Rollout

Testing must cover version combinations, not just new code against the new schema.

Important test cases:

- Old code running against the expanded schema.
- New code running against the expanded schema.
- New code handling legacy un-backfilled records.
- New code handling `NULL` or missing fields.
- Old consumers receiving new payloads with added fields.
- New consumers receiving old payloads without the field.
- Backfill running concurrently with live write traffic.
- Migration retried after interruption.
- Application rollback after new code has already written to the new field.

If the new field impacts business logic, test boundary values, invalid data, and missing-value states. Testing solely with a freshly created record is rarely sufficient.

## 16. Observing Migration Progress and Data Transition

Signals are needed to know whether the structure has been added, how far data conversion has progressed, and how much the code is using the new field.

Useful indicators:

- Migration version and completion status.
- DDL execution time and lock wait times.
- Number of completed backfill batches.
- Count of records still missing the new field.
- Count of skipped records or conversion errors.
- Replication lag and database load.
- Rate of requests falling back to the old field.
- Success rate of writing the new field.
- Schema or query error counts.
- Rate at which consumers reject new payloads.

Metrics and logs should include migration revision, application version, or schema version where appropriate. Avoid logging sensitive data contents just to debug a migration.

Before advancing steps, run reconciliation queries or reports confirming processed record counts. "Job completed" is insufficient if a subset of data was skipped or misconverted.

## 17. Rollback After the New Structure Is Added

An advantage of additive migrations is that code can usually be rolled back without dropping the new structure. If the new version has bugs, the team can revert the application to the old version while the new column or table remains present and unused.

This is generally much safer than immediately dropping the column or table. Dropping structures can destroy new data already written by the new code, while immediately breaking any instance still running the new version.

Distinguish between:

- **Code rollback:** reverting artifacts or routing to the stable version.
- **Data rollback:** restoring or converting changed data back.
- **Schema rollback:** removing or reversing database structures.

These three are not synonymous. For additive changes, code can usually be rolled back while keeping the schema. If the new field has already received data, do not drop it simply to "make the database look like before". Leaving an unused structure in place is usually far less risky.

If the structure needs to be removed, wait until verifying no code, jobs, consumers, reports, or tools use it; then execute a contract in a separate change.

## 18. Example: Adding Delivery Instructions to Orders

Suppose a team wants to add a `delivery_note` field for buyers to enter delivery instructions. The `orders` table currently lacks this field. The service runs multiple replicas and requires a rolling deployment.

**Step 1 — Expand schema**

Add `delivery_note` as nullable. Verify the column exists on the primary database and relevant replicas/shards. Old code continues reading and writing existing fields only.

**Step 2 — Deploy compatible code**

Deploy the new version able to read `delivery_note` when populated and handle `NULL` on legacy records. Keep the feature disabled initially behind a feature flag. New code writes the field only when requests include instructions.

**Step 3 — Backfill if needed**

If business rules require migrating instruction text from a legacy source, run a batched backfill. If no equivalent exists in the old system, do not fabricate dummy values just to populate the column.

**Step 4 — Enable feature**

Turn on the feature flag for an internal group or a small percentage of users. Monitor write errors, read errors, `NULL` rates, and delivery outcomes.

**Step 5 — Verify and apply constraints if appropriate**

If the field remains optional, leave it nullable. If business requirements change so every new order must have a value, deploy code enforcing that rule first before considering constraints on corresponding data.

**Step 6 — Contract**

If a temporary field or table was used during transition, drop it only after all consumers have switched and data has been reconciled. Do not drop `delivery_note` just because of a code rollback; it is an additive structure that can safely remain.

~~~mermaid
sequenceDiagram
    participant DB as Database
    participant Old as Old Code
    participant New as New Code
    participant Ops as Deployment Team
    Ops->>DB: Add nullable delivery_note
    DB-->>Ops: Verify new schema
    Old->>DB: Read/write legacy fields
    Ops->>New: Rolling deploy compatible version
    New->>DB: Read new field, handle NULL
    New->>DB: Write delivery_note when provided
    Ops->>Ops: Monitor and expand feature flag
    Ops->>DB: Reconcile data before constraint if needed
~~~

This example illustrates dependency ordering: the database is expanded first, and new code uses it afterward. During the rollout, old code keeps working because existing structures remain intact.

## 19. Additive Changes Still Require Caution

Not every change labeled "additive" is compatible with every consumer.

### Adding Enum Values

A new enum value can break old code if an exhaustive switch/case lacks a default branch. Before producers emit the new value, update consumers so they safely handle unknown values.

### Adding JSON Fields

Clients using strict parsers may reject undeclared fields. Check how client libraries and schema validation handle unknown properties.

### Adding Event Fields

Old consumers may fail to understand new payloads. Verify schema registry compatibility modes and unknown-field tolerance.

### Adding Tables or Columns with Triggers

New triggers can alter the write behavior of old code even if the code is unaware of the new structure. Check side effects, trigger ordering, and added load.

### Adding Constraints or Indexes

Constraints can cause legacy writes to fail if data does not comply. Indexes can increase write costs or cause locks during creation.

Therefore, assess impact on consumers and database behavior rather than checking only whether the DDL uses `ADD`.

## 20. Common Deployment Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Deploying code before migration | Queries target missing fields or tables | Place migration gate before application rollout |
| Adding `NOT NULL` immediately on populated tables | DDL fails, locks, or forces table rewrite | Add nullable, backfill, verify, then add constraint |
| Running backfill in one giant transaction | Logs grow, long locks, replication lag | Batch, checkpoint, and rate-limit |
| Backfill overwriting new data | Application updates lost | Update only eligible records and define source of truth |
| New code assumes field always has a value | Errors on historical records | Handle `NULL` during transition phase |
| Old consumers reject new fields | Message or API requests fail | Test bidirectional compatibility before emitting data |
| ORM writes entire row back | New field overwritten by old instances | Use partial updates and check ORM mappings |
| Dropping structure immediately on code rollback | Data loss or running new code fails | Keep additive schema and contract later |
| Index creation DDL blocks traffic | Increased latency or downtime | Verify engine online DDL and measure on representative data |
| Retrying a partially run migration blindly | Schema left in indeterminate state | Track migration IDs and check state before retry |

## 21. Putting Schema-First Ordering into CI/CD

Pipelines should explicitly model the dependency between migrations and application rollouts.

A reference pipeline:

1. Build artifacts and run code tests.
2. Validate migrations, schema diffs, and compatibility.
3. Run the expand migration on the target environment.
4. Verify schema version and new structures.
5. Deploy compatible code via rolling or canary rollout.
6. Monitor query errors, latency, and instance status.
7. Run backfill separately if required.
8. Reconcile data and consumers.
9. Switch read/write behavior to the new structure.
10. In a later release, perform contraction if the old structure is no longer needed.

Migration and backfill can be two separate jobs. Creating a column is usually much faster than populating millions of rows; separating them helps bound resources and lets you pause backfill without blocking compatible code rollouts.

Pipelines should store migration versions, artifact digests, and schema versions to trace the exact combination deployed.

## 22. Pre-Usage Checklist for New Structures

Before rolling out new code, the team should confirm:

- Are business meaning, data type, and nullability defined?
- Have all required databases, shards, or target environments been migrated?
- Will old code continue operating with the expanded schema?
- Can the migration cause locks, table rewrites, or replication lag spikes?
- Are indexes and constraints designed for actual queries?
- Does the new field have a meaningful default or should it stay `NULL`?
- Does new code handle historical data not yet backfilled?
- Do old consumers tolerate the new field in APIs or events?
- Is backfill idempotent, batched, and protected against overwriting new data?
- Could ORMs or query builders overwrite the new field?
- Do metrics track migration, backfill, and new field usage rates?
- Can code roll back while retaining the new schema?
- Are mandatory constraints and cleanup separated into distinct steps?
- Is there an assigned owner to verify readiness before expanding the rollout?

Once code begins using the new structure, continue monitoring query errors, missing-field rates, invalid data, and consumer behavior. Proceed to the next step only when evidence confirms the structure and code are compatible.

## 23. Connecting Data Structure Changes to the Deployment Lifecycle

Adding new attributes or structures before code uses them is a rule of deployment ordering. It lets schemas move forward first while keeping running versions operational. When migrations are decoupled from code, teams can verify structures, deploy compatible versions, convert data, and apply constraints or remove old structures only after consumers are ready.

In rolling deployments, maintaining compatibility throughout the entire period where old and new versions coexist is vital. Account for databases, APIs, events, workers, batch jobs, and operational tools alike. Backfills must be bounded and resumable; code rollbacks should not automatically trigger deletion of expanded schemas.

When expand, deploy, backfill, switch, and contract are executed under control, data changes become an observable and recoverable part of the release process. Teams can add new capabilities without forcing the entire system to switch versions all at once.
