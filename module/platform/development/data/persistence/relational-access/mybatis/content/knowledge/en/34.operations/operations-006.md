# Managing Compatibility Across Mappers, Schemas, and Application Versions

A mapper that works on a developer's machine is not guaranteed to work during a deployment. In a rolling deployment, multiple application versions may access a single database concurrently, while schema migrations usually take effect across all of those versions at once.

Because MyBatis lets you write SQL explicitly, the application must also explicitly manage the contract between SQL, schema, and the Java model. MyBatis neither rewrites old SQL to new column names automatically nor makes an old `TypeHandler` understand every new data value.

This lesson belongs to the **Operations** chapter of **MYBATIS**, presenting how to build a compatibility matrix, roll out via expand-and-contract schema phases, control data migrations, and define rollback boundaries. Examples focus on keeping mappers, parameters, results, and transactions consistent while multiple versions run together.

## 1. Three Contracts Must Be Maintained Simultaneously

```mermaid
flowchart LR
    A[Application version] --> B[Java Mapper and XML or annotation SQL]
    B --> C[Database schema and data]
    C --> D[JDBC ResultSet and metadata]
    D --> E[ResultMap, TypeHandler, and Java model]
    E --> A
```

The three core contracts:

| Contract | Content Requiring Compatibility |
|---|---|
| Java calling mapper | Statement name, parameter names, argument types, return type, and result cardinality |
| SQL interacting with database | Tables, columns, types, constraints, defaults, sequences, privileges, and dialect |
| Database returning data to Java | Aliases, value types, nulls, constructors, properties, and TypeHandlers |

A deployment might not alter any mapper signature yet still break the third contract. For example, the database starts containing a new enum state that an old handler cannot read.

Conversely, XML mappers might change parameter binding from `#{status}` to `#{filter.status}` even when the schema has not changed at all. If XML and the mapper interface are out of sync in version, errors surface immediately inside the application.

## 2. Application Version Does Not Equal Schema Version

Do not enforce a simplistic rule that application version 12 can only run against schema version 12. A safe deployment typically needs a schema supporting both the currently running version and the incoming version.

Describe compatibility in terms of capabilities or support ranges:

```text
Release A requires the old tables and columns.
Release B requires the expanded schema, while still maintaining old-compatible behavior.
Release C switches to reading the new data after data migration completes.
Schema contraction is applied only when no version needs the old structure.
```

Some migrations only add indexes or optimize data and do not require all applications to bump versions simultaneously. Conversely, a migration renaming a column can break multiple older releases immediately.

Document the running conditions and rollback conditions for each release rather than inferring them from sequence numbers.

## 3. Classifying Changes Before Deployment

| Change | Potential Impact | Conditions to Check |
|---|---|---|
| Add nullable column | Old inserts, SELECT *, auto-mapping | Do SQL statements list columns explicitly and can models tolerate new metadata? |
| Add NOT NULL column | All old writers | Do old writers omit the column to use default or pass null? Is existing data valid? |
| Rename or drop column | Old SQL | Are any versions or jobs still referencing the old name? |
| Widen numeric range | Old Java and handlers | Could new values overflow the old Java type range? |
| Change date/time type | Driver, handler, and data semantics | Are timezone, precision, and conversions still accurate? |
| Add enum value | Old readers | How do old handlers and business logic handle the new value? |
| Add unique constraint | Existing data and concurrent writers | Are duplicates cleaned up and write errors handled properly? |
| Change sequence or auto-generated key | Inserts and generated-key assignment | Are mappers, privileges, and drivers compatible? |
| Change resultMap or model constructor | Java results | Do aliases, types, and instantiation match the actual SQL? |

"Additive change" is only an initial classification and does not guarantee safety by itself. For instance, adding a column will still break an `INSERT INTO table VALUES (...)` that omits column names due to a value-count mismatch.

## 4. Keep Java Mappers and SQL Resources in the Same Artifact

A release should package together:

- Mapper interfaces.
- Corresponding XML mappers or annotations/providers.
- Related DTOs, models, and `resultMap` definitions.
- `TypeHandler`s, aliases, and plugins needed by mappers.
- Factory creation and resource loading configuration.

Do not edit XML directly on one instance and treat that as the shared state of the release. With multiple replicas, each instance may be running different resources; a restart can also wipe out the edit.

### 4.1 Verify Resources Inside the Packaged Artifact

Tests should run against the packaged mapper XML, not just Java classes in an IDE. Common pitfalls:

- XML not copied into the artifact.
- `mapper-locations` paths valid only in the source directory.
- New Java classes paired with old XML.
- Two resources defining the same statement ID.
- Mapper attached to a different factory than the one loading the XML.

A `SqlSessionFactory` initializing successfully confirms part of the configuration, but does not prove every SQL statement has been prepared or executed against the target schema. Many column-name errors only appear when the statement actually runs.

## 5. Use Expand, Migrate, Contract

Three phases:

```mermaid
flowchart LR
    A[Expand: add new capability while keeping old structure] --> B[Migrate: backfill data and transition reads and writes]
    B --> C[Contract: remove old structure when no dependencies remain]
```

### Expand

Add new columns, tables, or capabilities in a way that lets the old version keep functioning. Do not immediately rename anything the old version still uses.

### Migrate

Deploy compatible code, backfill old data, verify consistency, and switch readers/writers in the designed order.

### Contract

Drop old structures only after all applications, jobs, batches, and supported rollback targets no longer need them.

This workflow separates "the schema has room for the new data" from "all data and all writers have switched to the new contract." Those two states rarely complete at the same time.

## 6. Example: Renaming full_name to display_name

Suppose the initial schema is:

```text
customer
  id
  full_name
```

The application wants to use column `display_name`. Renaming directly will break old versions' SQL referencing `full_name`.

### 6.1 Expand the Schema

Example PostgreSQL DDL:

```sql
ALTER TABLE customer
ADD COLUMN display_name VARCHAR(200);
```

This is a syntax example only. Execution time, lock level, and DDL impact must be evaluated for the actual database engine, version, and table size.

After this step, the old application still reads and writes `full_name`. That the new column exists does not mean its data is complete or up to date.

### 6.2 Compatible Release Reads Old Source and Writes Both Columns

Call the old version A0 and the compatible version A1. While A0 and A1 run concurrently, designate `full_name` as the authoritative source.

A1 can use the new Java model while still reading the old column via an alias:

```xml
<resultMap id="customerViewMap" type="example.api.CustomerView">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
</resultMap>

<select id="findById" resultMap="customerViewMap">
    SELECT id,
           full_name AS display_name
    FROM customer
    WHERE id = #{customerId,jdbcType=BIGINT}
</select>
```

Aliasing decouples the new Java property name from the old physical column name. It does not make an A0 application understand the new column name if the old column is dropped.

A1 writes both in the same operation:

```xml
<update id="rename">
    UPDATE customer
    SET full_name = #{displayName,jdbcType=VARCHAR},
        display_name = #{displayName,jdbcType=VARCHAR}
    WHERE id = #{customerId,jdbcType=BIGINT}
</update>
```

A1's inserts must also populate both columns if that is the chosen transition strategy.

A0 writes only the old column, so `display_name` may remain stale during coexistence. That is acceptable here because all readers still treat `full_name` as the primary source.

### 6.3 Do Not Use COALESCE as Automatic Synchronization

The expression:

```sql
COALESCE(display_name, full_name)
```

only picks the first non-null value. If `display_name` was populated and then A0 updates `full_name`, the expression can still return the stale value in `display_name`.

Null fallback does not reconcile two columns that have diverged. The read strategy must rely on the authoritative source and how every writer updates, not simply which column currently holds a value.

### 6.4 Complete Data After Stopping A0 Writers

You can backfill incrementally during rollout, but you must re-check after all writers touching only the old column have stopped.

An illustrative synchronization statement in PostgreSQL:

```sql
UPDATE customer
SET display_name = full_name
WHERE display_name IS DISTINCT FROM full_name;
```

For large tables, execute by key ranges or an appropriate chunking mechanism, managing transactions and progress rather than running one massive transaction by default.

`IS DISTINCT FROM` in the example compares null cases too. On other databases, use the equivalent dialect expression.

Do not backfill only `display_name IS NULL` rows if non-null rows could also have been skewed by old writers. Verify the true invariant: both columns match according to the conversion rule.

### 6.5 Switch Readers and Finally Drop Old Writers

Call A2 the version that reads `display_name` while still writing both, and A3 the version that only reads and writes `display_name`.

A deployment sequence might be:

| Phase | Coexisting Versions | Source Used by Readers | Condition |
|---|---|---|---|
| Expand | A0 and A1 | `full_name` | Old column not yet dropped |
| Complete sync | A1 | `full_name` | No A0 writers left; data synchronized |
| Switch readers | A1 and A2 | Old or new | Both versions write both columns; invariant maintained |
| Switch writers | A2 and A3 | `display_name` | No readers left relying on `full_name` |
| Contract | A3 | `display_name` | No writers or rollback targets need the old column |

Once A3 begins updating only the new column, the old column may no longer stay current. Thus rolling back to A1, which reads the old column, is no longer safe merely because the column still exists.

Only when no supported version references `full_name` should you consider dropping the column:

```sql
ALTER TABLE customer
DROP COLUMN full_name;
```

This multi-step example shows that compatibility is not just whether SQL executes cleanly; it also ensures versions see the same data semantics.

## 7. Identify All Writers, Not Only HTTP Pods

Before switching data sources or dropping columns, inventory:

- Application instances serving requests.
- Queue workers and messages that may be retried.
- Long-running scheduled jobs, imports, and batches.
- Operational scripts and external integrations.
- Other applications sharing the database.
- Related stored procedures or triggers.
- Releases still permitted as rollback targets.

A previously started job may still hold old mappers and SQL even after all HTTP deployments have moved to the new version. With batches, also account for statements queued but not yet flushed.

The "no old dependencies remaining" criterion must rest on the actual lifecycle of all writers and readers, not merely the count of ready new replicas.

## 8. Data Changes Can Break Readers Despite Compatible DDL

### 8.1 New Enum Values

Suppose old Java understands only:

```text
NEW, ACTIVE, CLOSED
```

The new application begins writing `SUSPENDED`. The database column remains `VARCHAR`, yet old readers may fail to map the new value to an enum or lack appropriate business logic.

Decide:

- Deploy readers that understand the new value before enabling writers to produce it.
- Use a feature flag or activation step once enough compatible readers are live.
- Design unknown-value handling when the business domain allows.

Do not map every unknown value into an active/permitted state if doing so violates rules. Fallback behavior must be part of the domain design.

### 8.2 Wider Numeric Columns May Overflow Old Java Readers

Changing a column from a smaller range to a larger range may not immediately break old SQL. However, once new values exceed the `Integer` range used by the old model, conversion errors emerge.

Type readability and value ranges must be tested with boundary values, not only small pre-migration values.

### 8.3 Nulls and Defaults

Adding a default to the schema does not mean all old writers use that default. An insert omitting the column and an insert explicitly passing null behave differently.

Before adding `NOT NULL`, ensure:

1. Existing data satisfies the constraint.
2. No supported writers continue producing null.
3. Mappers bind the right types if null remains valid in other columns.
4. Input errors are handled per contract rather than relying solely on database exceptions.

## 9. Writing Mappers to Reduce Unnecessary Coupling

### 9.1 Use Explicit Column Lists

```sql
SELECT id, display_name, status
FROM customer;
```

and:

```sql
INSERT INTO customer (display_name, status)
VALUES (?, ?);
```

express the contract better than statements depending on the entire structure or column order.

`SELECT *` does not always make MyBatis fail immediately when a column is added, yet it alters the result set and metadata unintentionally. With constructor mapping, custom handlers, or strict mapping checks, the impact can be sharper.

### 9.2 Separate Write Models by Operation

An update changing a name should not inadvertently rewrite every property of a stale entity read earlier in the request:

```xml
<update id="rename">
    UPDATE customer
    SET display_name = #{displayName,jdbcType=VARCHAR}
    WHERE id = #{customerId,jdbcType=BIGINT}
</update>
```

If an old version executes full-row updates, it can overwrite values just updated by the new version, especially when the two versions understand different sets of fields.

Use intent-based updates and concurrency controls when needed. Having two columns or two versions makes this risk more visible, but the root cause is an insufficiently narrow write contract.

### 9.3 Keep resultMap Aligned with Column Labels

SQL aliases are a useful transition tool, yet every `column`, `property`, constructor argument, and `TypeHandler` must still align.

A property becoming null after a release may be a mismatched alias rather than missing database data. Tests must assert values, not just confirm the mapper throws no exception.

## 10. Migrations Must Be Managed as Ordered Changes

A migration workflow should have:

- Clear identifiers and application order.
- State or history showing which migrations completed.
- A way to prevent multiple processes from applying the same change uncoordinated.
- Preconditions and postconditions on data.
- Tracking for long backfills and resumption after errors.
- Evaluation of locks, I/O, and duration on representative data.

Do not let individual replicas execute arbitrary DDL statements without an appropriate migration management mechanism.

### Chunked Backfills

For a re-runnable backfill, define partitioning keys, post-commit checkpoints, and meaningful update conditions on repeats. Track clearly which transactions have committed.

In the column-rename example, an in-progress backfill does not permit switching readers to the new column immediately. Completion criteria and invariant checks are required before flipping reads.

A successful DDL command does not prove data backfill is complete. Those are two separate operational states.

## 11. Building a Compatibility Test Matrix

For each release, define supported app/schema pairs and coexistence schedules. Example from the rename scenario:

| Version | Old schema without new column | Expanded schema | Schema with old column dropped |
|---|---|---|---|
| A0 reads/writes old | Works per old contract | Can work, but only during initial compatibility phase | Not supported |
| A1 reads old, writes both | Not supported on write paths needing new column | Supported per phase invariant | Not supported |
| A2 reads new, writes both | Not supported | Supported once new data is ready | Not supported |
| A3 reads/writes new only | Not supported | Supported once no old readers need synced data | Supported |

This matrix does not imply all "expanded schema" rows can run together simultaneously. The phase conditions in the rollout table must still hold.

### Tests to Execute

1. The currently running version continues reading and writing after the expand migration.
2. The compatibility version reads old data accurately and writes transition fields properly.
3. Versions allowed to coexist do not break data invariants.
4. Nulls, new enums, and boundary values are handled properly.
5. `resultMap`, generated keys, and handlers work with the target driver.
6. Batches or long jobs complete under the permitted schema.
7. Rollback to supported releases still reads and writes properly, not merely starts up.
8. Packaged artifacts actually load the right XML and statements.

Use a database with the dialect and capabilities matching the deployment environment. Embedded databases do not prove DDL locking behavior, vendor-specific types, or generated keys of the production driver.

## 12. Checking Schema Capabilities at Application Startup

You can verify the application connects to the right database and has required capabilities via migration history, metadata, or controlled checks.

Avoid checking only "can connect" and treating that as proof all mappers are compatible. A successful connection does not confirm that columns, privileges, and data required by the release are ready.

Nor should you force the schema version number to equal the release number if the design allows multiple releases to run on one expanded schema.

If a new feature is enabled after data migration, verify executability and backfill state before serving that path. A feature flag helps only if every relevant access path honors it.

When the application does not meet support conditions, surface a clear error or operational state per deployment design instead of serving traffic and returning random SQL errors to users.

## 13. Caches and Sessions Also Carry Version Contracts

Migrations executed outside mappers do not automatically trigger MyBatis cache invalidation via write statements.

Scenarios to check:

- Cached results still hold pre-backfill data.
- Serialized DTOs change between releases.
- Shared cache providers across instances store objects incompatible with new classes.
- Same statement ID and SQL, yet result mapping or data semantics changed.
- Long-lived sessions or transactions still use models and SQL from an older release.

Cache keys do not automatically carry a domain or schema version tag across every application change. When sharing caches across releases, implement versioning, conversion, or invalidation policies suited to the provider.

Do not treat clearing the cache as a substitute for data migration. Clearing the cache only forces re-reading; if the schema or data still fails to satisfy the new model, errors will recur.

## 14. Application Rollback and Schema Rollback Are Separate Decisions

An expand migration can often remain in place during an application rollback: unused new columns do not necessarily have to be dropped immediately.

Conversely, once new data is written or old structures are dropped, rolling back to old code may no longer be safe. Reasons include:

- Old code does not understand new enum values.
- Old columns still exist but are no longer updated.
- Old code needs a column that was dropped.
- Data was transformed in a non-reversible way.
- Old writers will corrupt invariants that new readers rely on.

Therefore, define valid rollback targets at each step. Do not automatically run a destructive down-migration just because the new application hit a bug.

Sometimes rolling forward with a compatible fix release is necessary rather than reverting to an older release. That decision must rest on schema state, data state, and active writers.

## 15. Monitoring Rollouts with Cross-Checkable Evidence

Useful operational facts:

| Fact | Purpose |
|---|---|
| Instance release/build ID | Know which mappers and models are handling requests |
| Migration and backfill status | Distinguish column presence from valid data |
| Instance and job counts by version | Confirm whether old dependencies remain |
| Statement ID and error type | Isolate old SQL, mapping, or new data issues |
| Null rate or invalid values after mapping | Catch silent failures beyond exceptions |
| Conversion progress and invariants | Decide when readers can switch |
| Latency, lock waits, and pool metrics | Detect migration impact on workload |

When "column not found" appears, compare which release's statement hit which schema. When enum or numeric conversion errors appear, check when data entered the expanded value range.

A lone exception name rarely suffices to tell whether it is a new SQL bug or a disallowed pair of coexisting versions.

## 16. Practical Workflow for a Mapper Change with Migration

1. Describe the old contract, new contract, and involved writers/readers.
2. Classify schema and data-range changes that could break old versions.
3. Design an expand step that preserves old call paths.
4. Build a transition release with synchronized mapper XML, models, and handlers.
5. Backfill and verify data invariants against the authoritative source.
6. Switch readers/writers according to the tested coexistence matrix.
7. Document valid rollback targets after each step.
8. Contract the schema only after all old dependencies are gone.

Compatibility must be managed in both structure and data semantics. When mappers, schemas, and application versions follow a clear transition path, MyBatis keeps its explicit SQL strengths without forcing deployments to swap every component at the exact same instant.