# Optional Fields, Multi-Version Data, and Compatible Reads

## 1. The Real-World Problem: One Application Must Read Heterogeneous Records

In a **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** system, a Java application accesses NoSQL stores such as MongoDB, Redis, Cassandra, and Neo4j. These stores allow differing data layouts: documents may have different sets of attributes, Redis values can be serialized as JSON, Cassandra tables can add columns, and Neo4j nodes may or may not hold certain properties. However, **flexible storage does not automatically produce compatible data reads**.

Suppose version 1 of the customer service stores:

```json
{
  "_id": "customer-17",
  "fullName": "Nguyễn An",
  "phone": "0900000017"
}
```

After an upgrade, new data is written with the structure:

```json
{
  "_id": "customer-18",
  "schemaVersion": 2,
  "displayName": "Nguyễn Bình",
  "nickname": null,
  "marketingConsent": false,
  "phone": "0900000018"
}
```

Both documents coexist because legacy data has not been migrated yet, or an older application version is still writing. If Java reads only the `displayName` field, old records can lose their names; if absent `marketingConsent` defaults to `true`, the system may perform actions not permitted by the user.

This lesson in the **Access Models** chapter focuses on answering:

1. How do we distinguish **a missing field**, **a field with `null`**, **an empty value**, and **an actual value**?
2. How can we read multiple data versions while still returning a clean Java model?
3. Which changes are compatible, and how do we upgrade gradually when the application, cache, indexes, and database are out of sync?
4. How do document, key-value, wide-column, and graph models differ in representing optional fields?

## 2. An Optional Field Is Not Just a `null` Value

For a `nickname` attribute, at minimum distinguish:

| Data State | JSON Example | Possible Meaning |
|---|---|---|
| **Missing / absent** | `{"id":"c1"}` | Never written, absent in legacy schema, or unknown |
| **Explicit null** | `{"id":"c1","nickname":null}` | Recorded as having no nickname, or deletion request depending on contract |
| **Empty value** | `{"id":"c1","nickname":""}` | String field present containing an empty string |
| **Populated value** | `{"id":"c1","nickname":"An"}` | Specific value |

The first three states are **not inherently identical**. Some APIs treat `null` and missing the same way, whereas a partial-update API typically must distinguish them.

For example, the contract of `PATCH /customers/c1` might state:

```json
{}
```

Means *do not modify nickname*.

```json
{"nickname": null}
```

Means *clear the existing nickname*.

```json
{"nickname": "An"}
```

Means *set a new nickname*.

That is **API semantics**; when persisting to MongoDB, the application may choose `$unset` (removing the field) or `$set` to BSON `null`. If it needs to remember that a user explicitly cleared it, a separate status field or change history may be required.

In particular, never lose these valid values:

- `false`: user *did not consent*, distinct from *not yet asked*.
- `0`: quantity equals zero, distinct from *no measurement yet*.
- `[]`: list explicitly recorded as empty, distinct from *not loaded/not stored*.
- `""`: empty string, possibly invalid for a name yet valid for another field.

**Rule:** before introducing defaults or type conversions, define each state's business meaning. Never silently substitute convenient defaults merely to avoid deserialization failures.

## 3. Why Does Multi-Version Data Exist?

Sources of heterogeneous record shapes include:

- Application upgrades from `fullName` to `displayName` while old documents remain untouched.
- A release adds `marketingConsent`; earlier records lack this field.
- Rolling deployments across multiple instances: old and new instances temporarily read/write concurrently.
- Data imported from external feeds, restored from old snapshots/backups, or served from caches holding old-schema copies.
- Event-emitting systems where consumers replay messages produced by an earlier version.

Distinguish three concepts that all carry the word "version":

| Attribute | Question It Answers | Example |
|---|---|---|
| **`schemaVersion`** | Which structure does the record follow? | `1` uses `fullName`; `2` uses `displayName` |
| **`revision` or `etag`** | Has the record been updated since it was last read? | `revision: 12` used for optimistic locking |
| **API/event version** | Which exchange contract do caller and receiver use? | `/api/v2` or `CustomerUpdatedV2` |

Do not use `schemaVersion` in place of a revision number. Two records on schema v2 may have revisions 3 and 100 respectively. Conversely, a record migrated to schema v2 may retain the same business values.

### 3.1. Types of Schema Changes

| Change | Illustration | Compatibility Risk |
|---|---|---|
| Add optional field | Add `nickname` | Old readers must ignore unknown fields; new readers must handle missing |
| Add required field | Add required `countryCode` | Legacy data lacks values; must have derivation rule or valid backfill |
| Rename | `fullName` → `displayName` | Old readers miss new name; new readers miss old name |
| Change type | `phone` string → list of phone numbers | Old deserializers and logic can fail |
| Change semantics | `status="ACTIVE"` shifts meaning | Even without type changes, business outcomes can break |
| Remove field | Drop `phone` | Legacy consumers still depending on the field will fail |
| Change nesting | `phone` → `contacts.phone` | Needs adapters reading both shapes and rewritten queries/indexes |

Adding fields is usually easier than renaming or changing types, **but only compatible if readers tolerate new fields and writers/validators do not assume every record already has them**.

## 4. Compatible Read Contract: Mapping Legacy Data to Current Model

Design a unified **canonical read model** so the rest of the Java application does not need to know every storage version.

```mermaid
flowchart LR
    A[Document v1] --> C[Version-aware reader]
    B[Document v2] --> C
    C --> D[Validate and normalize]
    D --> E[Current CustomerView]
    E --> F[Service / API / business logic]
```

A clear contract for the example:

- Absent `schemaVersion` is interpreted as **v1**, *only because we know our system's legacy data followed that convention*.
- v1 reads the name from `fullName`; v2 reads the name from `displayName`.
- `nickname` may be missing, null, or a string; do not collapse states before the business layer decides.
- Missing `marketingConsent` means **UNKNOWN**; `false` is **DENIED**, `true` is **GRANTED**. The safe behavior for UNKNOWN is not sending marketing, while recording UNKNOWN separately so the user can be asked later.
- Required fields with wrong types or unsupported schema versions must be flagged as data errors; never silently convert them to empty strings.

### 4.1. Java: Explicitly Representing All Three States of an Optional Field

`java.util.Optional<T>` works well for expressing presence/absence in many read methods, but `Optional.ofNullable(value)` collapses *missing* and *null* into `Optional.empty()`. For partial updates or data requiring three-state distinction, model explicit types (Java 17+):

```java
sealed interface OptionalText
        permits Missing, ExplicitNull, TextValue {}

record Missing() implements OptionalText {}
record ExplicitNull() implements OptionalText {}
record TextValue(String value) implements OptionalText {}

final class OptionalTextReader {
    static OptionalText read(
            org.bson.Document document, String field) {
        if (!document.containsKey(field)) {
            return new Missing();
        }

        Object value = document.get(field);
        if (value == null) {
            return new ExplicitNull();
        }
        if (value instanceof String text) {
            return new TextValue(text);
        }
        throw new IllegalArgumentException(
            "Invalid data type in field " + field);
    }
}
```

Checking `containsKey` before `get` is crucial: `Map.get` or `Document.get` returns `null` for both an absent field and a field explicitly holding null.

### 4.2. Java: Mapping v1 and v2 to a Single `CustomerView`

The example below assumes `_id` and `schemaVersion` are stored as String/Int32 respectively; adjust if the system uses BSON `ObjectId` or other numeric types.

```java
import org.bson.Document;

enum ConsentState {
    UNKNOWN, GRANTED, DENIED
}

record CustomerView(
    String id,
    String displayName,
    OptionalText nickname,
    ConsentState marketingConsent
) {}

final class CustomerReader {
    static CustomerView read(Document source) {
        int version = readVersion(source);

        String name = switch (version) {
            case 1 -> requireText(source, "fullName");
            case 2 -> requireText(source, "displayName");
            default -> throw new IllegalArgumentException(
                "Unsupported schemaVersion: " + version);
        };

        return new CustomerView(
            requireText(source, "_id"),
            name,
            OptionalTextReader.read(source, "nickname"),
            readConsent(source)
        );
    }

    private static int readVersion(Document document) {
        if (!document.containsKey("schemaVersion")) {
            return 1; // Only valid for verified legacy data.
        }
        Object value = document.get("schemaVersion");
        if (value instanceof Integer version) {
            return version;
        }
        throw new IllegalArgumentException(
            "schemaVersion must be BSON Int32");
    }

    private static String requireText(
            Document document, String field) {
        Object value = document.get(field);
        if (value instanceof String text && !text.isBlank()) {
            return text;
        }
        throw new IllegalArgumentException(
            "Missing or invalid type for required field: " + field);
    }

    private static ConsentState readConsent(Document document) {
        if (!document.containsKey("marketingConsent")) {
            return ConsentState.UNKNOWN;
        }
        Object value = document.get("marketingConsent");
        if (!(value instanceof Boolean consent)) {
            throw new IllegalArgumentException(
                "marketingConsent must be Boolean when present");
        }
        return consent
            ? ConsentState.GRANTED : ConsentState.DENIED;
    }

}
```

This snippet reuses `OptionalText`, `Missing`, `ExplicitNull`, `TextValue`, and `OptionalTextReader` from the prior block. `readVersion` does not treat `null` as v1: if a writer actively stored `schemaVersion: null`, that is corrupted data, unlike a legacy record **missing the field**.

This read model can be used inside a data-access repository/DAO or mapper:

```java
Document stored = collection.find(
    com.mongodb.client.model.Filters.eq("_id", "customer-17")
).first();

if (stored != null) {
    CustomerView customer = CustomerReader.read(stored);
    // Service works with CustomerView without branching on v1/v2 itself.
}
```

**Note on automatic mappers:** Jackson, Spring Data, and BSON POJO codecs each have distinct behavior for absent fields, defaults, setters, and `null`. Verify actual configuration; do not assume direct deserialization into a Java record preserves evidence of missing fields. With Jackson's tree model, `JsonNode.path("x")` yields `MissingNode`, whereas a field explicitly written as `null` yields `NullNode`.

### 4.3. Preserving Unknown Fields and Handling Future Versions

A reader can **ignore new properties that do not affect the current contract** for forward-compatible reads. However, encountering `schemaVersion = 3` when understanding only v1/v2 is insufficient evidence to read it as v2: v3 may have altered an attribute's semantics.

When an unsupported version is encountered, define a clear policy: reject with a categorized error code, route the message to a dead-letter/retry queue, or fall back to reading shared fields only when the contract permits. Logs/metrics should record version and error type while avoiding logging sensitive data indiscriminately.

If a service reads a document and **replaces the entire document** solely from `CustomerView`, newer fields it does not understand may be wiped out. In multi-version writer environments, prefer targeted field updates or preserving unknown fields on write-back.

## 5. Partial Updates: Separating "Omitted" from "Delete Request"

Suppose a Java handler receives a PATCH body parsed into `Document patch`. To update `nickname` in MongoDB:

```java
if (patch.containsKey("nickname")) {
    Object requested = patch.get("nickname");
    Bson update;

    if (requested == null) {
        // PATCH contract defines null as clearing the nickname.
        update = Updates.unset("nickname");
    } else if (requested instanceof String name) {
        update = Updates.set("nickname", name);
    } else {
        throw new IllegalArgumentException(
            "nickname must be string or null");
    }

    collection.updateOne(Filters.eq("_id", customerId), update);
}
// If patch omits nickname: do not issue an update for this field.
```

The snippet assumes `org.bson.conversions.Bson`, `com.mongodb.client.model.Updates`, and `Filters` are imported, and authentication/authorization already checked. It demonstrates **update semantics**; production code still needs `matchedCount` checks, error/timeout handling, validation, and optionally optimistic locking.

If you need to distinguish "actively declined providing a nickname" from "never asked," `$unset` erases that difference; use an explicit `null` or a status field per your data contract instead.

To prevent lost updates when two users edit concurrently, one strategy maintains a separate `revision`:

```javascript
db.customers.updateOne(
  { _id: "customer-18", revision: 7 },
  {
    $set: { displayName: "Bình Nguyễn" },
    $inc: { revision: 1 }
  }
);
```

If `matchedCount = 0`, the record may have changed or not exist; the application must distinguish cases and handle conflicts properly. Do not increment `schemaVersion` on **every** update: that is `revision`'s job.

## 6. Differences Across the Four NoSQL Storage Models

### 6.1. MongoDB: Heterogeneous Documents and Missing/Null Queries

MongoDB allows documents in the same collection to have different fields. Yet querying with `null` must be understood accurately:

```javascript
// Matches documents where nickname = null OR nickname does not exist.
db.customers.find({ nickname: null });

// Only documents missing the nickname field.
db.customers.find({ nickname: { $exists: false } });

// Only documents containing nickname with BSON Null type.
db.customers.find({ nickname: { $type: "null" } });

// Field nickname exists, even when its value is null.
db.customers.find({ nickname: { $exists: true } });
```

If the application queries by missing/deleted state, choose a consistent representation before designing indexes. Evaluate `partial index`, `sparse index`, and query predicates with `explain("executionStats")`; index types handle missing-field documents differently. Add application validation or collection schema validators where appropriate to block malformed types from entering.

Changing `phone` from String to Object impacts Java mappers as well as existing filters, projections, and indexes. Flexible schemas do not eliminate migration costs.

### 6.2. Redis: Flexible Keys, Yet Value Formats Remain a Contract

In Redis, storing a JSON string under `customer:17` leaves Redis seeing only raw bytes; **Java owns understanding the JSON version**:

```text
SET customer:17 '{"schemaVersion":2,"displayName":"Nguyễn An"}'
GET customer:17
```

Changing JSON field order or names can break legacy readers even though `GET` still succeeds.

When using a Redis Hash:

```text
HSET customer:17 displayName "Nguyễn An"
HGET customer:17 nickname
HEXISTS customer:17 nickname
```

`HGET` returns nil when a field does not exist. Hashes have no native JSON `null` value; if distinguishing "missing" from "explicit null" matters, use serialized JSON, a separate flag field, or an explicit encoding convention.

Cached entries can outlive a new schema rollout. Pick a strategy: **version inside value**, **version inside key name** (e.g., `customer:v2:17`), event-driven cache eviction, or sensible TTLs. Changing key prefixes prevents new readers from decoding stale caches erroneously, though it drops cache hit rates during cutover and can spike primary store load. TTL bounds lifetime; it is not an automatic freshness guarantee.

### 6.3. Cassandra: Adding Columns and Controlling Updates via `unset`

In Cassandra, adding a regular column does not force immediate rewrites of all existing rows:

```sql
ALTER TABLE customer_profile ADD nickname text;

SELECT customer_id, display_name, nickname
FROM customer_profile
WHERE customer_id = 'customer-17';
```

Old rows lacking `nickname` read back as absent/`null` in the application layer. In CQL, writing `NULL` to a column logically deletes that cell and can create a **tombstone**; it does not mean "present JSON null" like BSON. Cassandra Java Driver 4 provides `unset` on bound statements to **omit sending a change for a bound variable** in an update, distinct from `setToNull`. That distinction is vital for PATCH handlers.

However, merely adding a column does not make arbitrary queries on that column fast. Cassandra still prioritizes partition keys and clustering columns; an added optional column does not create an access path. Finding all customers with a given `nickname` requires redesigning queries/tables or using an evaluated indexing mechanism.

During migrations, check effects on partition sizes, tombstones, compaction, TTLs, and consistency levels, and throttle full-table scans/rewrites so they do not degrade live traffic.

### 6.4. Neo4j: Nodes Without Properties and Optional Relationships

Nodes can carry differing sets of properties. Neo4j does not store properties with a `null` value as an independent state: setting `null` **removes the property**.

```cypher
MATCH (u:User {id: $userId})
SET u.nickname = null
RETURN u;
```

Checking for an absent property:

```cypher
MATCH (u:User)
WHERE u.nickname IS NULL
RETURN u.id;
```

If business logic must distinguish "not collected yet" from "confirmed none," model that state using a dedicated property, label, or domain relationship—do not rely on property nullness.

For **optional relationships**, use `OPTIONAL MATCH` to keep the root node even when no matching edge exists:

```cypher
MATCH (u:User {id: $userId})
OPTIONAL MATCH (u)-[:HAS_ADDRESS]->(a:Address)
RETURN u.id AS userId, a.city AS city;
```

If no address relationship exists, `city` returns `null`. That **does not prove the city was deliberately set to null**; it may simply reflect a missing relationship.

## 7. Rolling Out Schema Changes with Old and New Versions Coexisting

A common rollout strategy is **expand → migrate → contract**.

```mermaid
flowchart LR
    A[Readers understand v1 only] --> B[Deploy readers handling v1 and v2]
    B --> C[Writers start writing v2]
    C --> D[Batch backfill v1]
    D --> E[Verify no legacy readers remain]
    E --> F[Drop v1 schema support when safe]
```

**Phase 1 — Expand (widen read capability).** Deploy new readers capable of reading v1 and v2. If legacy writers remain active, check whether they read-modify-write entire documents—doing so could strip newly added fields.

**Phase 2 — Switch writers.** Once all running readers understand v2, let writers emit the new structure. If legacy clients still genuinely depend on `fullName`, maintain compatibility/dual-write fields temporarily or place a translation layer on the appropriate access path. Dual-writes must designate one authoritative value rule so `fullName` and `displayName` never diverge.

**Phase 3 — Controlled backfill.** Rate-limit batch conversions of v1 records to v2. Jobs must be idempotent; updates should check version/revision or matching preconditions to avoid overwriting concurrent live edits during migration. Track progress via per-version counts and conversion errors.

**Phase 4 — Contract (narrow legacy support).** Remove old fields and v1 read code only after confirming no old writers/readers remain and no messages, snapshots, caches, or documents will be reprocessed as v1. Rollback plans must also account for v2 records already created by new writers.

This sequence is a standard rollout pattern. In multi-service architectures, upgrading **readers before writers** is especially critical whenever legacy readers might encounter new records. Two schemas may coexist across more than a single deployment window.

### 7.1. Safer Backfill Example Using Version Conditions

Suppose v1 data never has `schemaVersion` and always has a valid `fullName`. Convert documents by ID conditioned on legacy state still intact:

```javascript
db.customers.updateOne(
  {
    _id: "customer-17",
    schemaVersion: { $exists: false },
    fullName: "Nguyễn An"
  },
  {
    $set: {
      displayName: "Nguyễn An",
      schemaVersion: 2
    }
  }
);
```

Checking `schemaVersion` and `fullName` lowers the risk of a job reading stale data and accidentally overwriting a recently upgraded or renamed document. In production, if `revision` is consistently managed, conditioning on `revision` is even better. After each batch, monitor matched, skipped, and errored counts; never assume `matchedCount = 0` means "successfully migrated" without checking why.

## 8. Consistency, Transactions, and Failures During Mixed Versions

**Schema changes also alter system behavior** because different components may observe different versions:

- **Lagged cache:** MongoDB already stores v2 while Redis still holds v1 JSON. Current readers must tolerate v1 or caches must be invalidated per contract.
- **Lagged search index:** a new field is not yet indexed across all documents. Filter/search outcomes may differ between old and new records.
- **Replica reads:** depending on replication lag and read concern/consistency, queries may observe states from different points in time.
- **Staggered deployments:** service A writes v2 while service B is not upgraded yet. Verify cross-service reads during rolling deployments.
- **Partially written data:** a multi-document, multi-table, or cross-store migration can fail mid-way. No automatic transaction spans MongoDB, Redis, Cassandra, and Neo4j.
- **Repeated retries/backfills:** tasks must be idempotent and avoid generating wrong values or overwriting newer edits.

On a single MongoDB document, updating multiple fields in **one update command** is document-atomic; optimistic locking is still required under concurrent writers. Across other stores, transaction/atomicity bounds vary by operation and configuration. Never infer that "updating `schemaVersion`" means downstream caches or search indexes are synchronized.

The `marketingConsent` field illustrates business risk: if missing means UNKNOWN, marketing dispatch must treat UNKNOWN as **not permitted to send**, while data-quality reporting must still separate UNKNOWN from DENIED to avoid distorting consent rates.

## 9. Compatibility Testing and Operational Observability

At minimum, build a **stored-data fixture suite** covering these cases:

| Case | Expectation |
|---|---|
| v1 document missing `schemaVersion`, having `fullName` | Maps to current CustomerView with correct name |
| v2 document having `displayName` plus unknown fields | Reader handles per contract, preserves unknown fields on partial update |
| Missing `nickname` | Reads as `Missing` |
| `nickname: null` | Reads as `ExplicitNull` |
| `nickname: ""` | Reads as `TextValue("")`; validity depends on validation rules |
| `marketingConsent: false` | Reads as `DENIED`, not UNKNOWN |
| Missing `marketingConsent` | Reads as `UNKNOWN`, blocks marketing send |
| Wrong type for `displayName` or v2 missing name | Raises observable data error |
| Unsupported `schemaVersion: 3` | Rejected or routed to defined handling flow |
| PATCH omitting `nickname` | Keeps previous value |
| PATCH setting `nickname: null` | Deletes per contract, not treated as "no change" |
| Re-run backfill / concurrent edits | No double side effects and never overwrites newer updates |

For Java integration tests, run these fixtures through the real driver/codec of each critical database, because behavior for `null`, missing, unset, and deserialization can differ from mocks. Also test an older application instance running alongside a new writer.

Useful metrics include document ratios by `schemaVersion`, read errors from unknown versions or bad types, backfill success/failure counts, p95/p99 read latency, cache misses after schema transitions, and index sync lag. Logs should carry internal IDs and structured error codes for tracing while avoiding unnecessary personal data.

## 10. Common Design Mistakes

| Mistake | Why It Is Dangerous | Remedy |
|---|---|---|
| Treating missing, null, and `false` identically | Loses business meaning, breaks consent/permission logic | Define each state; use explicit types when needed |
| Defaulting all absent or null `schemaVersion` to v1 | Hides corrupt records; masks broken writers | Treat *missing* as legacy only when backed by evidence |
| Letting old readers read v2 data with renamed fields | Deserialization errors or lost names | Deploy compatible readers before writers |
| Overwriting whole documents from narrow DTOs | Erases newer fields unknown to the reader | Use partial updates or preserve unknown fields |
| Adding a Cassandra column and assuming it is queryable | Forces broad scans/filters | Design access paths and validate with real queries |
| Using `null` to mean "deleted" on a Neo4j property | Neo4j deletes the property, losing state distinction | Store explicit status properties if needed |
| Migrating everything in one uncontrolled burst | Spikes load, collides with live writes | Batch backfill, check preconditions, retry idempotently |
| Using one `version` field for schema and optimistic locking | Hard to distinguish schema shifts from concurrent writes | Separate `schemaVersion` and `revision` |
| Dropping legacy readers right after deploying v2 | Old snapshots, events, and caches still need reading | Contract support only after verifying full data lifecycle |

## 11. Practice Exercise

**Scenario:** The `orders` collection currently holds two formats:

v1 document (no `schemaVersion`):

```json
{
  "_id": "o-100",
  "total": 150000,
  "address": "12 Đường A"
}
```

v2 document:

```json
{
  "_id": "o-101",
  "schemaVersion": 2,
  "totalAmount": 150000,
  "shippingAddress": {
    "line1": "12 Đường A",
    "city": "Hà Nội"
  },
  "deliveryNote": null
}
```

Complete these tasks:

1. Sketch `OrderView` in Java and the v1/v2 mapper, explicitly handling `total` vs. `totalAmount` and `address` vs. `shippingAddress`.
2. Explain the three states of `deliveryNote`: missing, `null`, and empty string. Which one represents "no change" in PATCH?
3. Write a test table containing at least one wrong-type record, one unsupported-version record, and one missing-required-field record.
4. Design the rollout sequence for reader/writer/backfill when two Java instances run different versions concurrently. Identify the point of no return where rolling back to the old reader breaks once new writers emit unreadable records.
5. When switching Redis cache from JSON v1 to v2, weigh reading both formats concurrently, renaming keys, or invalidating. Analyze trade-offs in cache hits, correctness, and database load.

### Self-Check Questions

- Why is `Document.get("field") == null` insufficient to conclude a field is **absent**?
- If `marketingConsent = false`, may it default to UNKNOWN? Why or why not?
- How does `schemaVersion` differ from `revision`, and why do they change at different cadences?
- Why can using `Optional<String>` lose information in PATCH operations?
- Why does adding an optional property to a Neo4j node or column to Cassandra not automatically enable filtering by that attribute?
- When encountering a record with a newer schema than the reader supports: when may new fields be ignored, and when must the record be rejected?

**Key takeaway:** NoSQL data can vary across time and application instances. A Java system achieves compatible reads when it defines clear contracts for missing/null/values, tracks schema versions, translates legacy records into a validated current model, deploys readers ahead of writers, and tracks legacy data lifecycles. The same business semantics must be encoded appropriately for MongoDB, Redis, Cassandra, and Neo4j.
