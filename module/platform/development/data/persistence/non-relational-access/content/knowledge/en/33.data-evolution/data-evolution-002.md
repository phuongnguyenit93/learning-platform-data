# Adding, Renaming, Changing Type, or Removing Fields in Phases

## 1. Data Evolution Is Changing Contracts Across Multiple Application Versions

In Java systems accessing NoSQL stores, data outlives the lifecycle of a single application release. When a new version is released, the database still holds documents, hashes, rows, or nodes in the old structure; meanwhile, old and new versions can run concurrently during a rolling deployment. If you rename a field or change a data type in a single release without a compatibility strategy, old records may be misread and new records may cause the old application to fail.

The **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module covers Java access to MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Although many NoSQL systems have flexible structures, **the application schema still exists** as API contracts, DTOs, queries, indexes, keys, data types, and business invariants. "Schema-less" does not mean "no migration needed."

This lesson focuses on four types of changes:

1. **Adding fields**: introducing new attributes into the data model and handling records that do not have them yet.
2. **Renaming fields**: gradually transitioning from an old name to a new name while still supporting legacy data and applications.
3. **Changing field types**: converting data representation and meaning while ensuring no loss of precision or semantic drift.
4. **Removing fields**: deprecating usage, stopping writes, and finally cleaning up old data/schemas once preconditions are met.

The objective is a rollout that is controllable, safely re-runnable, observable in progress, and backed by a recovery plan on failure.

## 2. Why Should You Not Bulk-Modify Data Before Updating the Application?

Suppose a user dataset has the following shape:

```json
{
  "_id": "u-101",
  "name": "Nguyễn An",
  "age": 24,
  "priceText": "129.90"
}
```

The new version wants to use:

```json
{
  "_id": "u-101",
  "displayName": "Nguyễn An",
  "age": 24,
  "priceAmount": { "$numberDecimal": "129.90" },
  "schemaVersion": 2
}
```

If `name` and `priceText` are deleted immediately in the database:

- An older running Java Pod may read `name` as `null`, causing errors or blank displays.
- An older batch job may write `name` back, creating dual-version data.
- Query filters, sorts, or indexes using the old name may break or lose performance.
- The `priceText` field may contain invalid values like `"N/A"`; casting everything without a validation step will break the migration mid-run.
- The new application may read `displayName` but encounter documents that have not yet been backfilled.

The primary risk lies not in `$rename` or `ALTER TABLE` statements, but in **the window where multiple schemas and multiple code versions coexist**. You must explicitly design which version reads and writes which format.

## 3. Change Types and Compatibility Levels

| Change | Common Safe Rollout Pattern | Key Risks |
|---|---|---|
| Add optional field | Reader tolerates missing; new writer starts writing; backfill if needed | Confusing missing field with `null` or default value |
| Add required field | Treat as optional temporarily; backfill; verify; tighten validation last | Existing data does not satisfy the required constraint |
| Rename `name → displayName` | Reader supports both; writer dual-writes during transition; backfill; switch reads; stop old writes | Conflicting values between the two fields |
| Change type `"129.90" → Decimal128` | Introduce new clearly named field; parser/validator; dual-write both formats; switch readers; backfill | Precision loss, parse errors, overflow, unit mismatch |
| Remove unused field | Verify all clients and queries stopped depending on it; stop writes; delete data in batches | Old clients, indexes, reports, or CDC still reading it |
| Change partition/primary key or relationship model | Design new table/key/collection or graph; copy and cut over | Different data distribution, query plans, and consistency |

Three compatibility modes can be distinguished:

- **Backward compatibility:** new code can read data and messages produced by older versions.
- **Forward compatibility:** old code can still handle data or messages written by newer versions within contract bounds.
- **Mixed-version compatibility:** two versions run concurrently while keeping data accurate.

For example, a new reader using `displayName ?? name` provides backward compatibility for old data. However, a new writer writing only `displayName` can break forward compatibility because the old reader still only knows `name`. Thus, **deployment order of readers and writers matters just as much as field structure**.

## 4. The Expand → Migrate → Contract Rollout Pattern

The **expand–migrate–contract** pattern splits risky changes into multiple verifiable releases.

```mermaid
flowchart LR
    A[Current state: old schema] --> B[Expand: code understands both old and new]
    B --> C[New writer writes compatible data]
    C --> D[Migrate: backfill historical data]
    D --> E[Verify: measure coverage, detect conflicts]
    E --> F[Cutover: reader prefers new format]
    F --> G[Contract: stop writing and remove old format]
    G --> H[Data only in new format]
    E -->|Not ready| D
```

### 4.1. Expand: Broaden Read Capability Before Removing Anything

Deploy an application capable of reading both representations. For a rename:

```text
Old record:    { name: "An" }
Mixed record:  { name: "An", displayName: "An" }
New record:    { displayName: "An" }

Transitional reader:
  if displayName is valid -> read displayName
  if displayName is absent -> read valid name
  if both exist but differ -> record conflict and apply explicit policy
  if both are missing or wrong type -> return data error / default per contract
```

In this phase, retain old queries and indexes while old Pods/jobs still need them. Run compatibility tests of the new reader across all data shapes.

### 4.2. Writing Both Representations During the Transition Window

Once the new read code is deployed everywhere, writers can write both old and new fields concurrently:

```json
{
  "_id": "u-101",
  "name": "Nguyễn An",
  "displayName": "Nguyễn An"
}
```

**Dual writes must guarantee both fields represent the same business value.** In MongoDB within a single document, one `updateOne` using `$set` updates both fields atomically at the document level. Across two collections or two different databases, two write commands do not automatically form a shared transaction; you need synchronization, idempotent retries, and partial-failure handling.

Do not keep dual-writing indefinitely: every legacy-support branch increases complexity. Set an end date based on observed usage evidence, not just a projected release calendar.

### 4.3. Migrate: Backfill Historical Data

Backfill reads old records and populates the new field, usually running in bounded batches. The job must be:

- **Idempotent:** re-running does not corrupt data or duplicate outcomes.
- **Checkpointed:** records the processed boundary; resumes after failures without skipping records.
- **Non-overwriting on newer data:** uses version/old-value match conditions, CAS, or suitable transactions.
- **Rate-limited:** keeps query latency, compaction, replication lag, and GC within budget.
- **Per-record error reporting:** does not silently skip unconvertible values.
- **Independently reconciled:** completion rate is not measured solely by scanned record count.

### 4.4. Cutover and Contract

Once data is backfilled, no old writers are observed, and new queries/indexes meet SLOs, readers switch to using the new field as the authoritative source. After an observation window:

1. Stop writing the old field.
2. Remove old-field read fallback branches once rollback to the older version is no longer required.
3. Remove queries, indexes, constraints, and DTOs using the old field in a safe order.
4. Remove the old field in batches or via the engine's appropriate mechanism.
5. Re-measure and verify data, latency, storage usage, and recovery posture.

**Contract is the compatibility-breaking phase**; it must typically happen last, after confirming all relevant clients have upgraded.

## 5. Designing a Reader/Writer Version Matrix

Before releasing, build a compatibility matrix instead of guessing "the new code will still work."

| Record Format | Reader v1 (`name` only) | Reader v2 (both) | Reader v3 (`displayName` only) |
|---|---|---|---|
| `name` only | Readable | Readable via fallback | Unreadable |
| Equal `name` and `displayName` | Readable | Readable | Readable |
| `displayName` only | Unreadable | Readable | Readable |
| Both present but different | Reads old (potentially stale) | Must detect and handle | Reads new, still needs conflict handling |

For writers, also consider:

| Writer | What It Writes | Consequence |
|---|---|---|
| v1 | `name` only | Backfill must catch up with newly generated writes |
| v2 | Both `name` and `displayName` | Supports rolling deploy and rollback to older readers |
| v3 | `displayName` only | Incompatible with reader v1 |

Illustrative release schedule:

- **Release A:** roll out reader v2 to all Pods and read jobs; writers still write the old format.
- **Release B:** writer v2 updates both fields, ensuring all write paths have switched.
- **Migration job:** backfill historical data and resolve conflicts.
- **Release C:** readers prefer the new format; monitor fallbacks and verify data.
- **Release D:** stop writing the old format after meeting compatibility conditions and the rollback window.
- **Release E:** delete old data/fields, drop old indexes and legacy code branches.

Steps can be tuned per architecture, but **never switch to writer v3 while reader v1 remains a valid runnable rollback target**.

## 6. Adding Fields: Missing, Null, and Default Are Not Synonymous

NoSQL stores often allow records with and without a new attribute to coexist. Distinguish clearly:

- **Missing:** the field does not exist.
- **Null:** the field exists with a `null` value or an engine-specific null marker.
- **Default:** a value derived by the application when the field is absent.
- **Invalid:** the field exists with the wrong type or fails validation.
- **Legacy value:** a value under the old contract that may require conversion.

Example adding `marketingOptIn` to a user document:

```json
{ "userId": "u1", "email": "a@example.invalid" }
{ "userId": "u2", "email": "b@example.invalid", "marketingOptIn": false }
{ "userId": "u3", "email": "c@example.invalid", "marketingOptIn": null }
```

If the system manages marketing consent, **you cannot automatically interpret a missing field as `true`**. Define valid states according to business rules—for instance, missing/unknown does not mean opted in.

In Java:

```java
record UserConsent(
    String userId,
    Boolean marketingOptIn // null if legacy/unknown
) {
    boolean canSendMarketingEmail() {
        return Boolean.TRUE.equals(marketingOptIn);
    }
}
```

During the expand phase, DTOs can treat the field as nullable/optional. Only after backfilling and proving all records are valid should required constraints be enforced at API, validation, or database layers (if supported). For fields with business-meaningful defaults (such as `currency`), decide based on data history rather than blindly applying an inaccurate default to old records.

**Adding a field does not automatically update old records.** Even though Cassandra allows `ALTER TABLE ADD`, existing rows do not automatically get a new value; even though MongoDB has flexible schemas, queries and aggregations must still handle records missing the field.

## 7. Renaming Fields: Compatible Reads and Conflict Handling

Renaming `name` to `displayName` is more than changing a Java property name. Places to inspect:

- `filter`, `sort`, projection, aggregation, and secondary index queries.
- DTOs, JSON serialization, cache keys/values, event messages, and search indexes.
- Batch jobs, webhooks, reports, dashboards, and CDC consumers.
- Validation rules, unique constraints, and field-level access controls.
- Mobile apps or services that have not upgraded yet.
- Backups and previously exported data.

### 7.1. Define Precedence Instead of Arbitrary Fallbacks

The following code models data during the transition window:

```java
record UserRaw(String name, String displayName) {}

static String readDisplayName(UserRaw raw) {
    String newer = raw.displayName();
    String older = raw.name();

    // Example: both are valid values, or null when field is absent.
    if (newer != null && older != null && !newer.equals(older)) {
        throw new IllegalStateException(
            "Conflicting name fields; record requires reconciliation");
    }
    if (newer != null) return newer;
    if (older != null) return older;
    throw new IllegalStateException("Missing required display name");
}
```

This is a **strict policy for the illustrative problem**: encountering two differing values triggers an alert/reconciliation workflow rather than silently picking one. In another domain, you might choose the field tied to a trusted version or `updatedAt`; however, you must verify what truly reflects the latest update rather than trusting client clock times.

If data may contain empty strings or whitespace, apply uniform validation; `null` and an empty string do not necessarily mean the same thing.

### 7.2. Safe Dual-Write Within One MongoDB Document

Java Sync Driver example:

```java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;

import com.mongodb.client.MongoCollection;
import org.bson.Document;

// collection is already initialized; id and value are validated.
collection.updateOne(
    eq("_id", id),
    combine(
        set("name", value),
        set("displayName", value)
    )
);
```

For **a single document**, both `$set` operations belong to the same update and apply atomically at the document level. That does not mean atomicity across multiple documents or other stores. If an old writer still updates only `name`, backfill may encounter `name` newer than `displayName`; when divergence is detected, you need conflict resolution or complete writer migration before cutover.

## 8. Changing Field Types: Preserving Semantics and Precision

Changing a type is not just calling `String.valueOf` or casting. Determine:

1. **Old type:** string, int, long, float, decimal, date, UUID, JSON object?
2. **New type:** does it have a different value domain and unit representation?
3. **Unit:** is `129.90` VND, USD, an exchange rate, or points?
4. **Precision:** is rounding permitted? Under which rule?
5. **Exceptional values:** `""`, `"N/A"`, `"1,299.00"`, `NaN`, overflow, negative?
6. **Rollback capability:** can old writers read the new value or an old-value copy?

Example changing `priceText: "129.90"` to `priceAmount: Decimal128` in MongoDB. For monetary domains, Java should use `BigDecimal` and BSON `Decimal128` where appropriate:

```java
import java.math.BigDecimal;
import org.bson.types.Decimal128;

static Decimal128 parseLegacyPrice(String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("Missing price");
    }

    // Example legacy contract always uses a dot and exactly two decimal digits.
    if (!raw.matches("[0-9]+\\.[0-9]{2}")) {
        throw new IllegalArgumentException("Invalid price format");
    }

    BigDecimal amount = new BigDecimal(raw);
    return new Decimal128(amount);
}
```

Using `new BigDecimal(raw)` avoids going through `double`, since binary floating-point cannot accurately represent decimal fractions. Converting to `Decimal128` must also respect the range and precision supported by the BSON type. If choosing `long priceMinorUnits` (such as cents), define clear unit conversion, scale, and overflow rules; you cannot assume every currency has two decimal places.

**Recommendation when changing types:** introduce a **new field with a clear semantic name** first—such as `priceAmount`—rather than changing the type in place under the same name `price` while older readers remain. This lets readers distinguish versions and reduces mixed-type pitfalls.

### 8.1. Classifying Records During Backfill

| Data Category | Action |
|---|---|
| Old data in valid format | Convert and write the new field |
| Old data missing, valid authoritative source exists | Pull from verified source and record conversion origin |
| Malformed string | Route to remediation list; do not guess |
| Value exceeds precision/range | Report error; clarify rounding/overflow policy |
| New field already present and consistent | Skip to preserve idempotency |
| New field differs from converted old field | Reconcile to avoid overwriting newer data |
| Record updated between backfill read and write | Use CAS/conditional filter; re-read on conflict |

A migration is complete only when **every in-scope record is validly converted or explicitly dispositioned**, not merely when the job reaches the end of the cursor.

## 9. Idempotent and Conditional Backfill

### 9.1. Why Must Re-Runs Be Safe?

Batch migrations can stop due to network timeouts, Pod restarts, failovers, rate limits, or job cancellations. If the next run duplicates records or overwrites newer values, the migration causes more harm than the original issue.

Core pattern:

```text
If newField is absent and oldField still matches the value read:
    write newField = convert(oldField)
Otherwise:
    skip or classify conflict
Save completed checkpoint; subsequent runs can safely repeat
```

### 9.2. MongoDB Java Example: Conditional Name Backfill

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.set;

import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.types.ObjectId;

static boolean migrateOne(
        MongoCollection<Document> users,
        ObjectId id,
        String observedLegacyName) {

    // Write only when the new name is missing and the old name has not changed.
    var filter = and(
        eq("_id", id),
        exists("displayName", false),
        eq("name", observedLegacyName)
    );

    return users.updateOne(
        filter,
        set("displayName", observedLegacyName)
    ).getModifiedCount() == 1;
}
```

The `exists("displayName", false)` condition prevents overwriting a new field that has already been written. Matching `name` prevents the job from writing a stale value after the record was renamed. If the write fails to match, the worker should re-read and classify; do not treat every `modifiedCount = 0` as an error.

At large scale:

- Scan using a stable key, split into sensible batches, and enforce resource limits.
- Save checkpoints at completed boundaries; if old writers still create new records, run a catch-up phase or re-scan the dataset.
- Set timeouts, budgeted retries, rate limits, and batch ID logging.
- Run against representative staging/test data before wide rollout.
- Never run an unconditional `updateMany` to change a field type across millions of actively updated documents.

**Completing one pass does not mean data has converged.** During backfill, old writers may still insert documents lacking the new field. Before contracting, verify signals that all writers have stopped producing the old shape or have a catch-up sync mechanism.

### 9.3. Handling Conflicts While the Application Is Writing

Two common strategies:

- **Stop old writers before the final backfill:** easier to reason about, but requires coordinated rollout and may constrain rollback.
- **Use versions/CAS and catch-up:** keeps the system online; each record carries a version or trusted timestamp, backfill updates only if unchanged, and subsequent sweeps catch changes.

With CDC/change streams, you can backfill a snapshot and then catch up via event cursors/resume tokens. You must handle duplicates, gaps, event ordering, and potential token expiration. **Change streams do not automatically make cross-store transformations atomic.**

## 10. MongoDB: Flexible Documents, Synchronized Indexes and Queries

MongoDB lets documents in the same collection have different fields. This helps expand–migrate–contract, but also makes schema drift hard to spot without metrics and validators.

Implementation notes:

1. **Adding fields:** new writers populate the field, readers handle missing/null; conditional collection validation can be added after data is normalized.
2. **Renaming:** create the new field or use `$rename` per plan; in multi-version online systems, prefer compatible readers + dual-write + backfill.
3. **Changing types:** add a new field with the target type and validated conversion; avoid mixing strings and `Decimal128` under the same field name if consumers cannot handle both.
4. **Removing fields:** stop all old writers, remove via controlled `$unset`; inspect indexes, aggregations, and exports.
5. **Transitioning indexes:** build indexes for new queries before switching reads; keep old indexes until old queries are retired.
6. **Changing nested field paths:** pay special attention to projections, query paths, array updates, and schema validation.

Example migration update operations:

```javascript
// Illustrative on a test dataset; do not run broadly while old writers exist.
db.users.updateMany(
  { displayName: { $exists: false }, name: { $type: "string" } },
  [ { $set: { displayName: "$name" } } ]
);

// After all readers/writers have switched and been verified:
db.users.updateMany(
  { name: { $exists: true } },
  { $unset: { name: "" } }
);
```

The aggregation pipeline update in the first example reads `name` at update time **per document**, though across documents it is not a collection-wide transaction. Evaluate resource cost and pace batches appropriately; bulk operations on very large collections can impact latency and replication.

To check coverage:

```javascript
db.users.countDocuments({ displayName: { $exists: false } });

db.users.countDocuments({
  name: { $exists: true },
  displayName: { $exists: true },
  $expr: { $ne: ["$name", "$displayName"] }
});
```

These two counts are illustrative and can be expensive on large datasets. States like `missing`, `null`, `wrong type`, and `conflict` should be aggregated into buckets with proper index planning or sampling. If `displayName` can validly be `null` under business rules, do not equate `$exists: true` with "correctly migrated."

## 11. Redis: Modifying Hash Structures, Keys, and Cache Values

Redis is commonly used as a cache or key-value store. When evolving data, distinguish **fields inside a hash** from **the format of an entire value**.

### 11.1. Redis Hash: Adding or Renaming Fields

Suppose:

```text
HGETALL user:101
name "Nguyễn An"
age 24
```

The dual-write phase can use a single hash update command:

```redis
HSET user:101 name "Nguyễn An" displayName "Nguyễn An"
HMGET user:101 name displayName
```

`HSET` with multiple field–value pairs is atomic on a single key. Once all readers and writers have switched, remove the old field:

```redis
HDEL user:101 name
```

Across millions of keys, iterate in batches with `SCAN` while handling concurrently created or deleted keys; `SCAN` does not provide a point-in-time snapshot and may return duplicate keys under mutation. Before deleting, confirm no consumers still read the old field and no newly created keys carry the old schema.

### 11.2. Keys Containing JSON or Binary Payloads

If the value is a JSON string, `GET` retrieves the entire payload; modifying an inner field requires reading, parsing, and rewriting the whole value, which can overwrite concurrent writers. Use `WATCH/MULTI/EXEC` transactions, bounded Lua scripts, or RedisJSON path commands (if that module is used) as needed. When calling an unconditional `SET`, be careful because **the existing TTL can be wiped** unless you pass a TTL-preserving option such as `KEEPTTL` on supported versions.

### 11.3. Renaming Keys

Renaming namespace `user:101` to `account:101` impacts all readers/writers and can change the **hash slot** in Redis Cluster. `RENAME` is not a general-purpose migration strategy across slots, across clusters, or over high-traffic keyspaces. Plan batched key copying, preserve TTLs, check for duplicates/overwrites, and delete old keys only after readers switch.

If Redis is purely a cache rebuildable from an authoritative source, it is often safer to **introduce a `v2:` prefix, run time-bounded dual-read, warm the new cache**, and let old keys expire. Measure cache miss rates and load on the source database.

## 12. Cassandra: Schema Changes with Partition and Type Constraints

Cassandra enforces an explicit CQL schema. Being able to add or drop columns does not mean types or primary keys can be altered arbitrarily.

Initial table example:

```sql
CREATE TABLE users_by_id (
    user_id uuid PRIMARY KEY,
    name text,
    price_text text
);
```

The expand phase can add new columns:

```sql
ALTER TABLE users_by_id ADD display_name text;
ALTER TABLE users_by_id ADD price_amount decimal;
```

Once the schema updates and drivers/sessions observe the aligned schema version, Java readers must handle old rows that have no data in the new columns. Backfill by partition key with rate-limited writes, appropriate consistency levels, and careful write timestamps.

**Do not assume you can `ALTER TABLE ... TYPE` or `RENAME` arbitrary columns like in a relational database.** Support depends on version and column kind, and primary keys, clustering keys, and UDTs impose strict constraints; changing query models or partition keys usually requires a **new table** followed by copy/backfill and query switch. For complex migrations, creating `users_by_id_v2` is cleaner than mutating the old model under live traffic.

### 12.1. Timestamps, TTLs, and Tombstones

In Cassandra, the write strategy is part of data semantics:

- Cell timestamps determine winners under concurrent updates; backfilling with inappropriate timestamps can overwrite newer writes even if the job runs later.
- TTLs are attached per cell/value; writing a new field does not automatically copy the old column's TTL. If the contract requires identical expiration, compute the remaining TTL accurately.
- Deleting columns, tables, or data generates tombstones and compaction overhead and is not a free operation.
- Replication consistency levels and eventual consistency can cause reads across nodes to differ during migration.
- Schema changes take time to propagate across a cluster; do not roll out code requiring a new column before the schema is ready everywhere.

Java dual-write example for a single record:

```java
// PreparedStatement prepared with CQL:
// UPDATE users_by_id SET name = ?, display_name = ? WHERE user_id = ?
var bound = updateUserName.bind(newName, newName, userId);
session.execute(bound);
```

Updating multiple columns in the same partition has Cassandra's single-partition guarantees, which differ from multi-system transactions. **Do not extrapolate these guarantees to two tables or two partitions** without verifying exact atomicity and isolation semantics.

### 12.2. Lossless Type Changes

If `price_text` contains inconsistent strings, backfill `price_amount decimal` from Java after parsing. Produce an invalid/missing report and keep the old column during the rollback window. Do not assume writing a new value removes the old one; in Cassandra both columns coexist until explicitly cleaned up by schema/data contraction.

## 13. Neo4j: Flexible Properties, Controlled Relationships and Constraints

Neo4j allows nodes and relationships to carry varying property sets. You can migrate `p.name` to `p.displayName` by adding the new property and later removing the old one, though queries, indexes, constraints, and applications still depend on property names.

Batched migration example:

```cypher
MATCH (p:Person)
WHERE p.displayName IS NULL AND p.name IS NOT NULL
WITH p
LIMIT $batchSize
SET p.displayName = p.name
RETURN count(p) AS migrated
```

This query updates a bounded number of nodes in **a single run**, repeatable until no eligible nodes remain. It handles nodes missing `displayName`; also monitor cases where `displayName` already exists with a conflicting value. In Cypher, non-existent properties and `null` both satisfy `IS NULL`; check your data contract if missing vs. explicit null must be distinguished.

For new required properties, plan appropriate indexes and constraints before or at cutover. Property index example:

```cypher
CREATE INDEX person_display_name IF NOT EXISTS
FOR (p:Person) ON (p.displayName);
```

Remove the old property only after all queries have migrated:

```cypher
MATCH (p:Person)
WHERE p.name IS NOT NULL
WITH p LIMIT $batchSize
REMOVE p.name
RETURN count(p) AS cleaned
```

For batched update queries, account for retries, shifting node sets, and concurrent writes. When changing **property types** such as string to number, do not rely blindly on `toInteger`/`toFloat` for arbitrary input; define invalid values, rounding, and target type semantics. At the graph-model level, changing relationship types or relationship structure typically requires creating new relationships and migrating queries in phases, rather than treating it like a simple field rename.

## 14. Impact on Indexes, Queries, Schema Validation, and CDC

Across all four engines, migration does not end once records hold the new field.

| Dependency | Risk on Field Change | Required Action |
|---|---|---|
| Filters/sorts/projections | Queries still read old names or wrong types | Locate and update all queries/callers; test on mixed data |
| Indexes | New queries are slow or old indexes waste storage | Build new indexes before cutover; check plans; drop old ones afterward |
| Constraints/validators | Old data fails new constraints | Relax/expand validator, backfill, then tighten in phases |
| Serializers/deserializers | Old JSON/DTOs drop new fields or fail parsing | Run contract tests across client versions |
| Cache | Cached keys/values serve old schema post-deploy | Add versions/prefixes, TTLs, invalidation, warm-up |
| Change Data Capture | Consumers fail on new events or reprocess wrongly | Version events, ensure idempotent handling and checkpoints |
| Search/read models | Only source updated; derived indexes stay stale | Rebuild/replay or dual-update with reconciliation |
| Backup/restore | Old backups carry old schema; restored data breaks new code | Test restoring old data through new readers and running migration |
| Reports/exports | SQL/CQL/Cypher queries or field maps diverge | Reconcile reports and exports across versions |
| Access controls | New fields contain unguarded sensitive data | Review masking, logging, projections, and ACLs |

A frequent issue is **divergence between the source of truth and read models**. For instance, MongoDB holds the new `displayName` while Redis still stores old JSON; if a reader checks cache first without handling the old schema, some users see inconsistent names. Align cache versioning or refresh mechanisms with the migration plan.

## 15. Observing and Controlling Migration Progress

A technically sound job needs metrics to decide when to advance to the next phase.

| Metric | Meaning |
|---|---|
| `legacy_records_total` | In-scope records still containing only the old schema |
| `new_field_coverage_ratio` | Ratio of records with a **valid** new field per validator |
| `migrate_attempts_total{outcome}` | Counts of successes, skips, conflicts, and errors |
| `legacy_new_conflict_total` | Records where the two representations disagree |
| `migration_checkpoint_age_seconds` | Processing lag relative to changing data |
| `legacy_read_fallback_total` | Times readers fell back to the old field |
| `old_writer_requests_total` | Remaining write volume from older versions |
| `migration_db_latency_p95` | Database impact under real traffic |
| `replication_lag / compaction / pool_wait` | Engine-specific side effects from backfill |
| `read_errors_by_schema_version` | Parse/validation errors from old, new, or conflicting data |

Never put raw user IDs, keys, or unbounded schema strings into metric labels. Logs/traces may carry controlled IDs to investigate failing records; mask sensitive data.

### 15.1. Signal-Based Phase Gate Criteria

Illustrative criteria:

- Old writers have stopped generating legacy-format writes over a sufficiently long observation window.
- 100% of in-scope records have a valid new field or reside in a dispositioned exception list.
- Unresolved conflicts equal 0 per business criteria.
- Legacy read fallbacks drop to 0 or remain only for explicitly excluded sources.
- New queries meet latency/error SLOs and new indexes are ready.
- Tested backups/restores and a code rollback plan exist before deleting data.
- Downstream service owners confirm parsers/consumers have upgraded.

The 100% figure is the contract target in this example; for archived legacy data under retention policies or optional fields, other thresholds may apply as long as the denominator dataset is explicitly defined.

## 16. Testing Data and Applications Across Multiple Versions

### 16.1. Data State Matrix Testing

At minimum, cover these cases:

| Data State | Transitional Reader Expectation |
|---|---|
| `name` only | Reads successfully via fallback |
| `displayName` only | Reads successfully from new field |
| Both identical | Reads successfully |
| Both different | Detects conflict; does not silently ignore |
| Both missing | Returns error/default per contract |
| Wrong type for `displayName` | Classified as bad data; not counted as migrated |
| Valid `priceText` | Converts to `Decimal128` with zero precision loss |
| Malformed `priceText` | Routed to error bucket; not replaced with 0 |
| Old writer writes during backfill | No lost updates; detected/caught up |
| Backfill re-runs same record | No duplicates or overwriting newer field |

### 16.2. JUnit 5 Example for Rename Reader

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class UserMigrationReaderTest {

    @Test
    void readsLegacyValueWhenNewFieldIsMissing() {
        assertEquals(
            "An",
            readDisplayName(new UserRaw("An", null))
        );
    }

    @Test
    void readsNewValueWhenLegacyIsMissing() {
        assertEquals(
            "An",
            readDisplayName(new UserRaw(null, "An"))
        );
    }

    @Test
    void rejectsConflictInsteadOfHidingIt() {
        assertThrows(
            IllegalStateException.class,
            () -> readDisplayName(new UserRaw("An", "Bình"))
        );
    }
}
```

This test assumes `UserRaw` and `readDisplayName` from Section 7 are accessible to the test class. For integration tests, use real databases/containers to verify exact `missing/null/wrong type` shapes and conditional updates.

### 16.3. Concurrency Testing

Design synchronization points to reproduce race conditions deterministically:

```mermaid
sequenceDiagram
    participant T as Test
    participant M as Migrator
    participant W as Writer
    participant DB as NoSQL
    T->>M: Read old name
    M->>DB: Query record
    DB-->>M: name = "An"
    T->>W: Allow update
    W->>DB: Write name = "Bình" and displayName = "Bình"
    DB-->>W: Success
    T->>M: Resume backfill
    M->>DB: CAS if name == "An" and displayName missing
    DB-->>M: Mismatch; skip and reconcile
    M-->>T: Does not overwrite "Bình"
```

Avoid random threads and `Thread.sleep` hoping to trigger races. Use barriers/latches or controlled phased execution. Also test dropped connections between update and ACK, since migration jobs may not know whether an update succeeded; idempotent conditions handle retries safely.

### 16.4. Rolling Deploy and Rollback Testing

Run mixed old/new Pods against a dataset containing both old and new records:

1. Deploy compatible readers while old writers still exist.
2. Release dual-writing writers; read/write across both v1/v2 clients.
3. Backfill while generating concurrent writes; measure conflicts and coverage.
4. Roll code back to a verified compatible version and verify read/write behavior.
5. Switch to writer v3 (new field only) after gates pass, confirming old readers are gone.
6. After contract, test restoring an old backup and executing the mandatory migration before serving.

Never assume rollback is just `kubectl rollout undo`: if old data was deleted or incompatibly transformed, reverting to old code **will not restore old fields**.

## 17. Rollback, Backups, and Pausing Migrations

Every phase should have an explicit stop switch and known stop consequences.

| Phase | Code Rollback Possible? | Data Rollback Possible? | Decision to Record |
|---|---|---|---|
| Expand reader | Usually yes | Not needed | Monitor parser errors and retention window |
| Dual write | Yes if writer maintains old field | Data has extra field; usually no immediate delete needed | Old client compatibility |
| Backfill | Usually yes | Can pause and resume if idempotent | Checkpoints, reconciliation, and conflicts |
| Cutover to new read | Yes if old field remains fully maintained | Usually no data rollback needed | Conditions to re-enable fallback |
| Stop old writes | Revert to old code only if data remains compatible | Not automatic | Plan to return to old writer |
| Delete old field/schema | Potentially **unsafe** | Requires verified backup/restore or rebuild | Compatibility-breaking decision, retention period |

Before the contract phase, have verified backups or recovery procedures and document **the point of no return**. Do not delete old fields merely because the migration ran once. If new writes have occurred only in the new format, restoring an old backup verbatim can **lose subsequent writes**; that is not a safe rollback without replay/reconciliation.

## 18. Practical Scenario: Java Product Catalog System

**Context:** A product API has the fields:

```json
{
  "productId": "p-1001",
  "name": "Bàn phím",
  "priceText": "129.90",
  "currency": "USD",
  "schemaVersion": 1
}
```

New model:

```json
{
  "productId": "p-1001",
  "displayName": "Bàn phím",
  "priceAmount": { "$numberDecimal": "129.90" },
  "currency": "USD",
  "schemaVersion": 2
}
```

MongoDB is the source of truth, Redis caches product summaries, Cassandra stores price-change events, and Neo4j stores recommendation relationships `(:Product)-[:RELATED_TO]->(:Product)`. Java services undergo rolling deployments, so multiple versions coexist.

### 18.1. Phased Migration Design

**Phase A – Expand:**

- Readers handle `name/displayName` and `priceText/priceAmount` with strict validation.
- API outputs preserve the old client contract; do not change response fields unilaterally if breaking.
- Add new fields to the data model; build indexes/queries if needed and test both old and new records.
- Redis cache uses version fields or prefixes; Cassandra/Neo4j consumers understand the new event schema before producers switch format.

**Phase B – Dual Write:**

- Every product update in MongoDB writes both versions with identical values.
- The new format uses `BigDecimal`/`Decimal128`; the old format is retained only for compatibility.
- Events carry schema versions or compatible payloads; producers do not emit new-consumer-only events while old consumers remain active.

**Phase C – Backfill:**

- Scan documents by `productId` or another stable key.
- For name: conditionally write `displayName`, never overwriting newer updates.
- For price: parse strings per the legacy contract, categorize invalid entries, conditionally write `priceAmount`, and never round arbitrarily.
- Update Redis cache under the new version or let old keys expire by TTL while warming the new cache.
- Reconcile graphs/events using immutable `productId`, never database internal IDs.

**Phase D – Cutover and Contract:**

- Check coverage, conflict counts, fallback reads, parser errors, consumer lag, and p95 latency.
- Switch readers to the new fields and verify no old Pods/jobs remain.
- Stop writing old fields first; observe across a representative traffic cycle.
- Remove old fields, queries/indexes, and legacy code only after proving zero remaining dependencies and validating backup/rollback plans.

### 18.2. Exercises to Perform

1. Build the v1/v2/v3 reader matrix across old, mixed, new, and malformed records.
2. Write JUnit 5 tests for `parseLegacyPrice` covering `"0.00"`, `"129.90"`, `"1,299.00"`, `"N/A"`, negative numbers, and oversized values. State the exact contract outcome for each case.
3. Write the conditional MongoDB driver/command backfill; build a test where a writer updates the price after the job reads but before it writes.
4. Simulate 10,000 documents with 100 malformed entries; report migrated, skipped, and manual-remediation counts.
5. Switch Redis cache from v1 → v2, measuring cache hit/miss rates and ensuring the source DB is not overloaded.
6. Verify Cassandra consumers and Neo4j queries consume the new event fields/schema correctly.
7. Present the rollback plan during dual-write and after old fields are removed.

### 18.3. Acceptance Criteria

- All valid records read accurately across mixed phases.
- Zero precision loss when converting money to the new type.
- Backfill is idempotent, never overwrites newer values, checkpoints progress, and reports invalid records.
- Zero legacy consumers or writers still depend on removed fields at contract time.
- Source data, Redis cache, Cassandra events, and Neo4j graph reconcile by business ID.
- Evidence exists for performance, correctness, completion time, and recovery if interrupted.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting old names while v1 code still runs | Null/errors or legacy field re-created | Expand readers, dual-write, confirm zero v1 clients |
| Using `newField ?? oldField` without checking conflicts | Diverging versions stay hidden | Define source of truth and conflict policy |
| Changing type in place under the same field name | Java parsers break on mixed-type data | Introduce a new field and explicit conversion |
| Converting money via `double` | Precision/rounding errors | Use `BigDecimal`/`Decimal128` or scaled minor units |
| Unconditional backfill | Overwrites changes from newer writers | Conditional/CAS updates and controlled retries |
| Treating scan completion as migration completion | Old writers continue creating legacy records | Monitor old writers and run catch-up |
| Dropping Cassandra columns immediately | Schema propagation, tombstones, read compatibility issues | Switch reads/writes first; clean up last |
| Treating Redis `SCAN` as a fixed snapshot | Skips or miscounts mutating keys | Verified iteration and catch-up mechanism |
| Measuring only updated record count | Ignores parse failures and conflicts | Track valid coverage, error buckets, and reconciliation |
| Failing to build indexes before switching readers | Slow new queries and timeouts | Build indexes and inspect plans before cutover |
| Rolling back code after deleting old data | Old code cannot read remaining data | Identify compatibility boundaries and restore plans |
| Forgetting CDC, caches, and batch jobs | Dual-generation data persists indefinitely | Inventory all consumers; version events and caches |

## 20. Pre-Completion Checklist

- [ ] Classified change type (add, rename, type change, or remove) and business impact.
- [ ] Built reader/writer compatibility matrix, old/new data shapes, and rolling deploy plan.
- [ ] New readers handle missing/null/invalid values and conflicts explicitly.
- [ ] Transitional writers preserve old client contracts during the required window.
- [ ] Idempotent backfill strategy with CAS/checkpoints, rate limiting, and resume support.
- [ ] New type verified for precision, range, units, and timestamps/TTLs where applicable.
- [ ] Indexes, queries, validation, CDC, caches, events, and read models inventoried.
- [ ] Metrics cover **valid** coverage, conflicts, fallback reads, old writers, and latency.
- [ ] Tested against concurrent writes, network errors, retries, and rolling deployments.
- [ ] Reconciled data across MongoDB, Redis, Cassandra, and Neo4j according to their roles.
- [ ] Per-phase rollback plan and backup/restore tested prior to contract.
- [ ] Old fields removed only after proving zero consumer dependencies remain.

## 21. Key Takeaways

NoSQL data evolution must start with **compatibility contracts**, not field-update commands. Adding fields requires handling missing records; renaming requires multi-version reader/writer support; changing types requires preserving meaning and precision; removing fields must happen only after all legacy dependencies are gone.

For Java accessing MongoDB, Redis, Cassandra, and Neo4j, the expand → migrate → verify → contract workflow enables gradual rollout, verification, and safe stopping points. A migration is complete only when data, code, indexes, events, and derived read systems align under the new contract, backed by testing and operational observability.
