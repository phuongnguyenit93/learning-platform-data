# Adding Fields, Changing Types, and Running Multiple Application Versions in NoSQL

NoSQL databases commonly allow documents or items in the same collection/table to contain different sets of fields. An older record may hold only `name`; a newer record adds `preferredLanguage`; during a transition, both `fullName` and `displayName` can coexist. That flexibility does not mean the system **has no schema**: expectations around field names, data types, and semantics still live in source code, APIs, indexes, validators, events, and caches.

While users actively access a live system, we cannot shut down every service, rewrite every record, and start a single new application version all at once. During a **rolling deployment**, API V1, API V2, old workers, new consumers, and un-updated mobile apps may read and write concurrently. A seemingly simple change like switching `totalPrice` from a string to a number can crash old readers, cause old writers to overwrite new fields, or break filtering and sorting.

This lesson in the **Data Types and Schema** chapter focuses on designing schema changes that deploy incrementally, protect data, provide observability, and preserve a recovery path. Examples use MongoDB, Java, and select patterns from Redis, DynamoDB, Cassandra, and search engines; exact capabilities and limits must be verified against your **target product, version, edition, and topology**.

## 1. Schemas Still Exist in NoSQL

A schema is a contract over **shape, types, and data semantics**. Some NoSQL engines do not enforce identical structure across every record, yet applications still need to interpret them consistently.

| Layer | Where does the schema appear? | Example risk when changing |
|---|---|---|
| Record | Fields, data types, nested objects, arrays | Is `price` a string or decimal? |
| Index | Key pattern, sort/collation, type, projection | Old index does not optimize queries on new field |
| Validation | JSON Schema, database/app validators | Old writers rejected when new field becomes required |
| Java model | DTOs, entities, serializers/deserializers | Parse failures when fields are missing or mistyped |
| HTTP API | OpenAPI, JSON responses, client contracts | Older mobile apps fail to parse new responses |
| Event | Protobuf/Avro/JSON and versions | Older consumers cannot decode new events |
| Search/vector | Mappings, analyzers, embedding dimensions/models | Must rebuild/reindex |
| Cache | Key namespaces, serialized values, TTLs | V1 reads a V2-formatted cached value |

Three common categories of change:

- **Additive:** adding optional fields without changing the meaning of existing fields.
- **Transformative:** renaming, changing types, or restructuring nested objects/arrays.
- **Destructive:** deleting fields, dropping legacy format support, or changing the meaning of an existing field name.

Additive changes can be simpler, yet **are not automatically safe**, especially when readers are strict or old writers replace whole documents.

## 2. Running Example: Upgrading an Order Document

V1 stores an `Order`:

~~~json
{
  "_id": "ord-1001",
  "customerId": "u42",
  "status": "CREATED",
  "totalPrice": "19.99",
  "currency": "USD",
  "createdAt": "2026-11-14T08:00:00Z"
}
~~~

The product team wants to:

1. In V2, add `preferredLanguage` for localized emails; if legacy records lack it, the app needs a fallback.
2. In V3, replace decimal string `totalPrice` with integer minor units `totalPriceMinor`.
3. In V3, store timestamps as native dates rather than ISO strings.
4. Keep V1 and V2 running concurrently for a transition period.

A document **during the transition phase** might look like:

~~~javascript
{
  _id: "ord-1001",
  customerId: "u42",
  status: "CREATED",
  totalPrice: "19.99",          // kept for V1
  totalPriceMinor: NumberLong("1999"),
  currency: "USD",
  createdAt: "2026-11-14T08:00:00Z",
  createdAtDate: ISODate("2026-11-14T08:00:00Z"),
  preferredLanguage: "vi",
  schemaVersion: 3
}
~~~

This is **not the mandatory final format**. It is a way to preserve compatibility during transition. If V1 still reads legacy `totalPrice` and `createdAt`, deleting them immediately breaks V1. Conversely, keeping both forever adds storage overhead, risk of drift, and ambiguity over the authoritative source.

## 3. Reader–Writer Compatibility Matrix

When calling a schema “backward compatible,” specify whether you mean reader, writer, API, or event. Key questions:

| Scenario | Question |
|---|---|
| V2 reader reads V1 document | Does it handle missing fields, nulls, and old types? |
| V1 reader reads V2 document | Does it ignore unknown fields or fail parsing? |
| V1 writer updates V2 document | Does full document replacement wipe out new fields? |
| V2 writer updates V1 document | Does it convert types and populate new fields accurately? |
| V1 consumer reads V2 event | Does it still understand the payload and preserve business logic? |
| V3 reader reads V1 backup | Can it upcast historical data? |

A multi-version deployment creates this matrix:

~~~text
                      Data V1      Data V2       Data V3
Reader V1               OK        must test     may error
Reader V2            fallback        OK          must test
Reader V3            upcast        upcast           OK

Writer V1 -> V3 record:
  replaceOne may drop new fields
  updating a single old field may preserve new fields
  yet may still cause conflicts between the two formats
~~~

**Read compatibility does not prove write compatibility.** This is a common reason new fields “mysteriously vanish” after an update from an older worker.

## 4. Missing, Explicit Null, and Default Have Different Meanings

Suppose V2 adds `preferredLanguage`:

~~~json
{"_id":"ord-1"}
{"_id":"ord-2","preferredLanguage":null}
{"_id":"ord-3","preferredLanguage":""}
{"_id":"ord-4","preferredLanguage":"vi"}
~~~

States:

- **Missing:** record created before the field existed or omitted by writer.
- **Null:** explicitly set to null; may mean “unknown” or “cleared.”
- **Empty string:** field exists yet may be invalid.
- **Valid string:** meaningful language code.

MongoDB helps classify them:

~~~javascript
// Field absent.
db.orders.find({
  preferredLanguage: { $exists: false }
});

// Field has explicit BSON null value.
db.orders.find({
  preferredLanguage: { $type: "null" }
});

// Field stores a string.
db.orders.find({
  preferredLanguage: { $type: "string" }
});
~~~

The shorthand `{preferredLanguage: null}` matches both missing and `null` in MongoDB. Therefore, migrations distinguishing the two must use explicit predicates.

**Runtime defaulting** (returning `vi` when missing) is not the same as **backfilling `vi` into every old record**. Backfilling permanently alters stored data; if fallback rules later change or language depends on customer preferences, that decision has lasting consequences.

## 5. Adding Fields: Optional First, Required Later

Rollout should start with readers:

1. Ensure V2 readers can read V1 records missing `preferredLanguage`.
2. Define a clear fallback rule: read from customer profile or use a system default?
3. Deploy new readers before expecting old writers to emit the new field.
4. New writers start saving `preferredLanguage` in one consistent type.
5. Backfill legacy records if the field must transition from optional to required.
6. Measure missing, mistyped, and unexpected `null` records—not just total document counts.
7. Tighten validators only after all old writers are replaced and data is reconciled.

Example:

~~~javascript
// V2 updates specific fields, preserving fields it does not touch.
db.orders.updateOne(
  { _id: "ord-1001" },
  {
    $set: {
      status: "PAID",
      preferredLanguage: "vi"
    }
  }
);
~~~

By contrast, running `replaceOne` with a V1 object containing only old fields wipes out `preferredLanguage` stored in the document.

### 5.1. Should Every Record Be Backfilled Immediately?

Not necessarily. If most legacy records are rarely read and runtime fallback is cheap, deploy new readers first and backfill in batches later. If indexes/queries or a `required` validator depend on the new field, a full backfill may be necessary. Decide based on query needs, record volume, write cost, and deadlines.

## 6. `schemaVersion`: A Format Label, Not Magic

Some systems add a `schemaVersion` field:

~~~json
{
  "_id": "ord-2001",
  "schemaVersion": 3,
  "totalPriceMinor": 1999,
  "currency": "USD",
  "preferredLanguage": "vi"
}
~~~

It helps readers choose adapters/upcasters, identify which contract applies, and measure legacy distributions. However:

- V1 documents may lack `schemaVersion`.
- Old writers can still drop new fields on replacement.
- A document labeled version 3 might still miss fields if a migration had bugs.
- Record schema version is not application release version.
- When two teams add fields independently, a single global linear version is hard to coordinate.

For simple additive fields, feature detection may suffice. For type-breaking or subtle structural changes, explicit versioning helps. **The version must reflect actual data shape, not merely a deploy-time tag.**

## 7. Renaming a Field: Dual-Read Before Deleting the Old Field

Suppose V1 uses `fullName` and V2 wants `displayName`. Running immediately:

~~~javascript
db.users.updateMany({}, {
  $rename: { fullName: "displayName" }
});
~~~

causes V1 readers looking for `fullName` to see missing fields. V1 writers may keep writing the old field, leaving documents with both shapes.

A transitional reader:

~~~javascript
function readDisplayName(doc) {
  if (typeof doc.displayName === "string" &&
      doc.displayName.length > 0) {
    return doc.displayName;
  }

  if (typeof doc.fullName === "string" &&
      doc.fullName.length > 0) {
    return doc.fullName;
  }

  return null;
}
~~~

New writers can temporarily write both:

~~~javascript
db.users.updateOne(
  { _id: "u42" },
  {
    $set: {
      fullName: "Nguyen Mai",
      displayName: "Nguyen Mai"
    }
  }
);
~~~

However, **dual-write does not automatically keep both fields consistent**. A V1 writer can update `fullName` without updating `displayName`. You need an authoritative command handler, optimistic concurrency, or a freeze on legacy writes to that field.

Backfilling when the new field is missing:

~~~javascript
db.users.updateMany(
  {
    displayName: { $exists: false },
    fullName: { $type: "string" }
  },
  [
    { $set: { displayName: "$fullName" } }
  ]
);
~~~

This uses an aggregation pipeline update to copy from `fullName`. For large collections, execute in controlled batches rather than scanning/writing the entire collection during peak traffic.

### 7.1. Mismatches Need Clear Rules

~~~json
{"fullName":"Old Name","displayName":"New Name"}
~~~

You cannot simply “pick the new field” if the most recent update came from an old writer and was not synced to the new field. Options: one authoritative command handler, optimistic concurrency, temporarily blocking old writers on that field, or reconciling via reliable versions/timestamps. Test every option under concurrent updates.

## 8. Changing Types: Never Reuse the Same Field Name While Old Readers Exist

V1:

~~~json
{"totalPrice":"19.99","currency":"USD"}
~~~

V3:

~~~json
{"totalPriceMinor":1999,"currency":"USD"}
~~~

If `totalPrice` is changed directly to number `1999`, a V1 reader expecting a dollar string may crash or interpret `1999` as 1,999 USD instead of 19.99 USD. One field name must never carry two incompatible meanings.

Safe type changes typically require:

1. A new field whose name reflects its unit, e.g., `totalPriceMinor`.
2. New readers preferring the new field with fallback conversion from the old field.
3. New writers writing the canonical field and maintaining the old field temporarily if V1 readers still require it.
4. Backfilling old records with a well-tested converter.
5. Reconciling converted results on real records, including edge cases.
6. Stopping writes to the old field, then deleting it once legacy readers/workers/consumers are gone.

Changing a data type **changes the semantic contract**: you must preserve precision, currency, valid ranges, effective dates, and rounding rules.

## 9. Java Money Conversion Example with `BigDecimal`

For monetary prices, never use `Double.parseDouble` and multiply by 100 when exact decimal arithmetic is needed. For USD in this example, `19.99` dollars is `1999` cents. For other currencies, consult the currency's minor-unit scale rather than assuming two decimal places everywhere.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class MoneyConverter {
    private MoneyConverter() {}

    public static long parseUsdToCents(String legacy) {
        if (legacy == null || legacy.isBlank()) {
            throw new IllegalArgumentException("Missing price");
        }

        BigDecimal dollars = new BigDecimal(legacy);
        BigDecimal cents = dollars.movePointRight(2)
            .setScale(0, RoundingMode.UNNECESSARY);

        return cents.longValueExact();
    }
}
~~~

Expected cases:

~~~text
"19.99"    -> 1999
"0.01"     -> 1
"100.00"   -> 10000
"1.999"    -> error: exceeds precision for cents
"abc"      -> parse error
null       -> missing value error
~~~

If legacy data ever permitted `"19,99"`, `"$19.99"`, or thousand separators, document those formats explicitly and handle them separately. Never blindly replace all commas with dots; `"1,234"` means different things across locales.

A good backfill routes unconvertible records to an error queue rather than silently setting prices to 0.

## 10. Migrating Timestamp Strings to Native `Date`

V1:

~~~json
{"createdAt":"2026-11-14T08:00:00Z"}
~~~

V2:

~~~javascript
{ createdAtDate: ISODate("2026-11-14T08:00:00Z") }
~~~

Using a separate field avoids breaking old readers and enables building native date indexes.

Verify:

- Did old strings include timezones or offsets?
- Are there local-time strings missing timezones?
- Are there malformed timestamps, leap seconds, or varying sub-second precisions?
- Do existing queries sort lexicographically assuming uniform ISO formatting?
- When casting to `Date`, how are precision and timezone preserved?
- Did records originate across multiple timezones?

If a record stores `"2026-11-14 08:00:00"` with no timezone, you cannot assume it means 08:00 UTC. Migrations need explicit rules and quarantine for indeterminate records.

## 11. Restructuring Nested Objects and Arrays

V1 stores:

~~~json
{
  "items": ["SKU-A", "SKU-B"]
}
~~~

V2 wants:

~~~json
{
  "itemsV2": [
    {"sku":"SKU-A","quantity":1,"unitPriceMinor":1999},
    {"sku":"SKU-B","quantity":2,"unitPriceMinor":499}
  ]
}
~~~

This is more than a JSON shape change. It requires answering:

- Does a SKU appearing once in the old array mean `quantity=1`?
- Does repeating a SKU twice mean `quantity=2`?
- Do historical unit prices exist in another authoritative source?
- If only current catalog prices exist, is it valid to backfill them into historical orders?
- Do old clients still write `items` and risk dropping `itemsV2`?
- Have indexes on `items` and `itemsV2.sku` been updated and benchmarked?

If insufficient data exists to recover historical purchase prices, **never fabricate plausible-looking but historically false data**. Leave an unknown marker, log a migration error, or follow an approved remediation rule.

## 12. Expand → Migrate → Contract

This workflow enables zero-downtime schema rollouts:

~~~mermaid
flowchart TD
    A["EXPAND: schema and readers handle old/new"] --> B["New writers write new format in compatible mode"]
    B --> C["MIGRATE: backfill and reconcile"]
    C --> D{"Old writers/readers remain?"}
    D -->|Yes| E["Maintain compatibility, monitor mismatches"]
    E --> C
    D -->|No| F["CONTRACT: drop old fields, tighten validators, clean indexes"]
    F --> G["Monitor and retain recovery capability"]
~~~

### 12.1. Expand

- Deploy readers supporting both V1 and V2.
- Add new fields as optional; keep validators accepting legacy records.
- New writers populate new fields without deleting old fields while legacy consumers remain.
- Build new indexes before switching queries, budgeting for index build overhead.
- Add metrics for fallbacks, invalid/missing fields, and mismatches.

### 12.2. Migrate

- Convert legacy records to the new format with a verified converter.
- Use batching, checkpoints, and throughput throttling.
- Quarantine records with missing/bad data without guessing values.
- Reconcile old/new counts and verify old writers are not still creating schema debt.
- Track progress and remaining unconverted scope explicitly.

### 12.3. Contract

- Confirm all legacy writers, readers, and consumers have stopped or run behind adapters.
- Stop dual-writes and remove fallbacks once safe.
- Enable stricter validators if needed.
- Remove legacy fields and obsolete indexes in a dedicated cleanup migration.
- Monitor thoroughly and maintain a post-contract remediation plan.

**Contract is usually the hardest step to roll back:** once legacy fields are deleted, redeploying a V1 binary may fail outright.

## 13. Rolling Deployments and the Risk of Old Writers

During a V2 rollout, the system may simultaneously run:

~~~text
API V1: reads/writes Order V1
API V2: reads both V1/V2, writes new fields
Worker V1: still processes refunds using V1 class
Worker V2: processes using new schema
Consumer V1: still consumes V1 events
Old mobile apps: may remain un-updated for weeks
~~~

The problem is not only old readers failing on new data. **Old writers can erase new data when replacing documents.**

~~~javascript
// V1 code knows only old fields and does not retain totalPriceMinor.
db.orders.replaceOne(
  { _id: orderId },
  legacyOrderObject
);
~~~

After this write, `totalPriceMinor` vanishes. Mitigations:

- Switch to field-level updates where applicable.
- Patch older writers to preserve unknown fields before enabling V2 writes.
- Use conditional versions / optimistic concurrency.
- Route writes temporarily through a compatible command service.
- Test V1 writers against V2 documents and verify zero field loss.

If an essential V1 worker has not been upgraded yet, address it first in the rollout plan. **A tolerant V2 reader cannot save data that a V1 writer is actively dropping.**

## 14. Large-Scale Backfills with Checkpoints and Idempotency

A collection with tens of millions of records must not be updated recklessly during peak hours. Backfills need pause, resume, retry, and error isolation capabilities.

Workflow:

1. Select target records using `$exists`, `$type`, or version predicates.
2. Define converter and error-handling policies.
3. Scan along a stable key or partition with checkpoints.
4. Read the current record, convert, and write **conditionally** on the expected version.
5. Route failed records to an error queue for later handling—never silently skip them just because the cursor moved forward.
6. Bound batch size, concurrency, and rate; watch CPU, disk, and replication lag.
7. Make reruns safe after crashes; never convert the same record differently on retry.
8. Finish by counting remaining missing/mistyped records and reconciling monetary totals.

MongoDB helps classify records:

~~~javascript
db.orders.countDocuments({
  totalPriceMinor: { $exists: false }
});

db.orders.countDocuments({
  totalPrice: { $type: "string" }
});

db.orders.countDocuments({
  totalPriceMinor: { $type: "long" }
});
~~~

`Long` here is the contract chosen for this example, not the only option across all systems. Depending on business rules, `Decimal128` or another numeric type may fit, yet **writers and readers must agree on units**.

Backfill pseudocode:

~~~text
checkpoint = loadCheckpoint("price-v3")

while true:
    docs = fetchRecordsAfter(checkpoint.lastId, batchSize=500)
    if docs.empty:
        break

    for doc in docs:
        if doc.totalPriceMinor already valid:
            continue

        result = strictConvert(doc.totalPrice, doc.currency)
        if result.failed:
            recordFailure(doc.id, reason)
            continue

        conditionalUpdate(
            id = doc.id,
            expectedVersion = doc.version,
            expectedLegacyPrice = doc.totalPrice,
            set = { totalPriceMinor: result.value }
        )

    saveCheckpoint(maxIdInBatch)
    throttleIfStorageBusy()
~~~

Checkpoints are meaningful only when **failed records are persisted for retry** or caught in a final verification sweep. A scan that finishes the collection while silently skipping 2,000 failed records is not a completed migration.

### 14.1. Backfilling While Old Writers Still Run

V1 writers may continuously create new `totalPrice` records without `totalPriceMinor`. If the incoming legacy write rate exceeds backfill throughput, schema debt never shrinks. Monitor:

- Rate of new records written under the legacy schema.
- Backfill conversion success rate.
- Count of records missing the new field by day/tenant.
- Count of records overwritten by V1 losing the new field.
- Remaining time before contract criteria are met.

Never assume migration is done merely because the current batch reached the end of the initial snapshot.

## 15. Validators: Tighten After Compatibility Is Deployed

MongoDB supports schema validation. During the expand phase, new fields can remain optional while the validator runs in warning mode.

Illustrative example:

~~~javascript
db.runCommand({
  collMod: "orders",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      properties: {
        preferredLanguage: { bsonType: "string" },
        totalPriceMinor: { bsonType: "long" }
      }
    }
  },
  validationAction: "warn"
});
~~~

This example **must not be run verbatim** on a production collection because replacing a validator can drop existing rules. Retrieve and merge with current validation policies and test on staging first.

Later, once all writers support the new schema, consider adding `required` and `validationAction: "error"`. Requiring new fields before V1 writers stop causes V1 updates/inserts to fail. Also understand how validation modes treat pre-existing invalid documents and bypass privileges.

JSON Schema guards **data shape**, not cross-document business invariants such as line items summing to the order total.

## 16. Indexes and Queries Must Evolve with the Schema

V1 queries price ranges on a string field:

~~~javascript
db.orders.createIndex({ totalPrice: 1 });
~~~

V3 wants numeric ranges:

~~~javascript
db.orders.createIndex({ totalPriceMinor: 1 });
db.orders.find({
  totalPriceMinor: { $gte: NumberLong("2000") }
});
~~~

Strings like `"100"` and `"20"` sort differently lexicographically than numerically. A string index does not magically become a numeric index, and mixing types causes filters/sorts to return wrong business results.

Steps needed:

1. Define new queries and key patterns matching filters and sorts.
2. Build new indexes before shifting read traffic, budgeting for build cost.
3. Backfill the queried dataset completely.
4. Inspect `explain`/query plans on mixed-type data and post-migration data.
5. Measure read p95/p99, write amplification, memory, and disk I/O.
6. Drop old indexes only after confirming legacy consumers have stopped.

Changing the type of an existing field name in a search engine is often **disallowed in place**; you typically build a new index and reindex.

## 17. Java: Tolerant Serializers and Centralized Upcasters

An older DTO can be configured to ignore unknown fields:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public class OrderLegacyDto {
    public String id;
    public String customerId;
    public String totalPrice;
    public String status;
}
~~~

This keeps V1 readers from crashing on new V2 fields, yet does not protect against incompatible type changes or V1 writers dropping unknown fields on full replacement.

A V3 adapter reading both old and new formats:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Map;

public final class OrderAdapter {
    private OrderAdapter() {}

    public static long usdCents(Map<String, Object> data) {
        Object modern = data.get("totalPriceMinor");
        if (modern instanceof Long cents) {
            return cents;
        }

        Object legacy = data.get("totalPrice");
        if (legacy instanceof String text
            && "USD".equals(data.get("currency"))) {
            return new BigDecimal(text)
                .movePointRight(2)
                .setScale(0, RoundingMode.UNNECESSARY)
                .longValueExact();
        }

        throw new IllegalArgumentException("Unknown order price format");
    }
}
~~~

Test adapters for null, overflow, decimal scale, and currencies. In production, code must also handle BSON int/long/decimal per the active serializer contract.

Distinguish:

- **Read-time upcast:** transforms legacy records in memory without modifying the DB.
- **Write-time normalization:** all new writes emit the canonical format.
- **Backfill:** transforms already-stored records.
- **Event upcast:** transforms historical events during replay.

Avoid scattering conversion logic across multiple services, as services may handle malformed records inconsistently.

## 18. Redis / Key–Value: Versioned Namespaces or Versioned Values

Redis can store JSON under a key:

~~~redis
SET cache:order:v1:ord-1001 "{\"totalPrice\":\"19.99\",\"currency\":\"USD\"}" EX 300
~~~

If the new app writes JSON using `totalPriceMinor` under the exact same key, older cached readers parse it incorrectly. One approach is a new key namespace:

~~~text
cache:order:v1:ord-1001
cache:order:v2:ord-1001
~~~

Advantage: each client sees the format matching its version. Trade-off: duplicate cache entries, cache misses on version rollout, and separate TTL/invalidation paths. When an Order updates, invalidation logic must cover all active cache versions to prevent stale V1 entries from lingering.

With Redis hashes, adding a field via `HSET` may not break clients calling `HGET` on older fields. However, changing an existing field's type/meaning or running strict deserializers on `HGETALL` still requires a compatibility plan.

## 19. DynamoDB and Cassandra: Key/Schema Changes Differ from JSON Documents

DynamoDB lets items vary in non-key attributes, yet primary keys and GSIs govern query paths. Adding an attribute does not automatically create an efficient index; adding a GSI incurs build, storage, write, and consistency costs.

Changing partition/sort keys for a new access pattern usually requires designing a new table or projection. Conditional updates protect versions when V1/V2 writers compete.

Cassandra/ScyllaDB declares columns and primary keys explicitly via CQL:

~~~sql
ALTER TABLE customer_profiles
ADD preferred_language text;
~~~

This syntax illustrates **adding a column**; it does not populate existing rows. New readers must still handle missing/null values. Never assume primary keys, clustering order, or column types can be altered safely in place via a risk-free `ALTER`. For incompatible changes, adding new columns/tables, migrating by partition, and shifting queries must be evaluated carefully.

When working with Cassandra, account for tombstones, compaction, schema agreement, and multi-partition migration load; never rely on unbounded full scans or `ALLOW FILTERING` in production.

## 20. Search Mappings and Vector Indexes

In Elasticsearch/OpenSearch or similar engines, changing a string field mapping to numeric usually cannot be done in place on a populated index the way flexible JSON documents allow. One strategy is:

~~~text
catalog_v1 -> has keyword price
catalog_v2 -> maps numeric priceMinor

1. Create catalog_v2 with the new mapping.
2. Reindex/backfill from the authoritative data source.
3. Sync updates occurring during the build.
4. Test queries for filters, sorts, relevance, and p99 latency.
5. Switch read alias to v2 in a controlled cutover.
6. Retain a rollback path before deleting v1.
~~~

Verify alias-switch atomicity, write-alias behavior, and change replay mechanics for your exact engine version.

For vector search, changing embedding models makes old and new vectors incompatible for similarity comparison, even with identical dimensions. Track model versions, re-embed data, and route traffic by index/version rather than mixing embeddings freely.

## 21. Event Schemas: Old Data Remains in Queues and Archives

Even after the database moves to V3, a new consumer may replay V1 events from Kafka, archives, or an outbox.

V1:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ord-1001",
  "totalPrice": "19.99"
}
~~~

V2:

~~~json
{
  "eventId": "evt-1002",
  "eventType": "OrderCreated",
  "eventVersion": 2,
  "orderId": "ord-1002",
  "totalPriceMinor": 1999,
  "currency": "USD"
}
~~~

A V1 consumer understanding only `totalPrice` fails when receiving V2. Options:

- Temporarily emit both old and new fields while both versions coexist.
- Introduce a new event version paired with adapters.
- Enforce schema registry and compatibility tests across producers/consumers.
- Keep V1 upcasters alive after live V1 writers stop to support replays.
- Upgrade consumers before stopping V1 event emission.

Avro, Protobuf, and JSON follow different compatibility rules. In Protobuf, never reuse deleted field numbers; mark old tags `reserved`. In Avro, test field/default additions under your registry's specific compatibility mode—never assume every “additive” change works for every consumer.

### Redelivered and Out-of-Order Events

If a V3 event reaches a consumer before a V2 event, projections must not regress to stale data. Use event IDs, aggregate versions, or reliable ordering metadata with idempotent consumers. Schema evolution must never compromise those safeguards.

## 22. Synchronizing Projections and Avoiding Cross-System Dual Writes

An architecture with an authoritative Order store and multiple read paths:

~~~mermaid
flowchart TD
    A["Order Command API"] --> B["Orders: authoritative source"]
    B --> C["Replayable Outbox / CDC"]
    C --> D["Search index"]
    C --> E["Cache V1/V2"]
    C --> F["Analytics"]
    C --> G["Notification consumer"]
~~~

If the application writes directly to both the database and search index, one write can succeed while the other fails. During schema changes, risk grows: mappings, versions, and sync lags may differ.

A safer design commits changes alongside an outbox at the authoritative store, then lets replayable consumers update projections. Even then, handle duplicates, out-of-order messages, poison pills, lag, and backfills. No sync pipeline replaces defining **acceptable staleness** per API.

## 23. Rollback Is a Data Problem, Not Just Code

State summary:

| Stage | Easy to roll back to V1? | Why |
|---|---|---|
| Added reader supporting new format | Usually easy | Stored data has not changed |
| V2 writer adds optional field, V1 ignores it | Possible, requires testing | V1 may replace and drop new fields |
| V2 writer changes type of existing field name | High risk | V1 parsing/logic can break |
| Stopped writing old field | Not simple | V1 readers may miss required data |
| Deleted old fields / old indexes | Hard | Requires reverse migration or roll-forward |
| V2 events already in queues/consumers | Code rollback is not enough | Older consumers may still encounter new payloads |

Identify the **point of no return** before deploying. If a conversion is irreversible or legacy fields were dropped, rolling forward with a fix is often safer than redeploying an old binary.

Backups do not solve everything: restoring an entire database to a pre-migration snapshot wipes out newer Orders created afterward. Rehearse restores, reconciliation, or conditional reverse migrations.

## 24. Feature Flags and Phased Canaries

A rollout can progress through phases:

~~~text
Phase 1: 100% of readers read V1 + V2
Phase 2: 1% V2 writers, monitor mismatches and errors
Phase 3: 5% -> 25% -> 100% V2 writers
Phase 4: Batch backfill legacy data
Phase 5: 100% of readers prefer V2 fields, stop V1 writers
Phase 6: Contract once zero legacy consumers remain
~~~

A feature flag can disable new write paths, yet **does not automatically revert already-migrated data**. Monitor during canaries:

- Rate of records missing/invalid under the new schema.
- Fallback read counts and parse errors.
- Old/new field mismatches.
- Writer instances still running old versions.
- p50/p95/p99 latency, errors/timeouts, write conflicts.
- DB CPU/I/O, replication lag, index build pressure.
- Consumer/event errors and projection lag.

If mismatches appear, pause rollout expansion and establish the authoritative source before continuing backfills.

## 25. Systematic Compatibility Testing

Test suites should cover both data variants and version combinations:

| Test | Input or scenario | Expected verification |
|---|---|---|
| V2 reader + V1 data | Missing new field | Correct fallback |
| V1 reader + V2 data | Contains unknown field | No crash if contract allows |
| V1 writer + V2 record | Updates status | Does not lose `totalPriceMinor` |
| Missing vs. null | One record of each | Never conflated |
| Valid money conversion | `"19.99" USD` | `1999` cents |
| Invalid money conversion | `"1.999"`, null, overflow | Throws error; never silently coerces |
| Rename conflict | `fullName` differs from `displayName` | Precedence rule behaves properly |
| Concurrent writers | V1/V2 update same Order | Version/CAS prevents lost updates |
| Backfill restart | Crash mid-batch | Idempotent; never drops failed records |
| Event replay | V1 event from archive | V3 consumer decodes cleanly |
| Index migration | Price queries across V1/V2 | Accurate filter results and sort order |
| Rollback flag | Disable V2 writer after V2 data exists | Readers continue working |
| Cross-tenant | Two tenants with identical business ID | No permission or data cross-leak |
| Restore | Mixed-schema snapshot | Readable and resumable migration |

Not every test runs in production. Yet claiming “compatible” requires verifying every critical reader–writer pair, including background workers, queue consumers, and infrequent batch jobs.

## 26. Exercise: Upgrading Orders with Multiple Concurrent Versions

**Hypothetical context:** the `orders` collection has 500,000 legacy records. Active components include API V1, API V2, payment worker V1, and email consumer V1. V2 wants to add `preferredLanguage`; V3 wants to convert string prices to `totalPriceMinor` and timestamps to native Dates.

### A. Design

1. Write sample V1, V2, and V3 documents during the transition phase.
2. List required fields, optional fields, and missing/null rules per version.
3. Draw the V1–V3 reader/writer compatibility matrix and pinpoint incompatibilities.
4. Specify canonical money storage and currency fractional digits.
5. Write exact criteria for when legacy fields may be deleted.

### B. Code and Migration

1. Write a Java reader falling back for `preferredLanguage` and legacy prices.
2. Write conditional updates instead of full document replacements.
3. Write MongoDB queries counting records missing the new fields.
4. Design a batch backfill with checkpoints and an error queue.
5. Reconcile `totalPrice` and `totalPriceMinor` after conversion.
6. Write tests handling invalid prices, nulls, and timestamps lacking timezones.

### C. Rollout Simulation

1. Simulate a V1 writer and V2 writer updating the same Order concurrently.
2. Test a V1 `replaceOne` against a V2 record; observe field loss.
3. Sequence deployment across readers → writers → backfill → contract.
4. Propose flags/canaries and stop-rollout metrics.
5. Rehearse rollback after V2 records exist; document limitations.
6. Test replaying an `OrderCreated V1` event after V3 code is live in production.

### D. Cross-Technology Comparison

Suppose MongoDB were replaced with DynamoDB or Cassandra; explain:

- How are field/schema and key/index changes constrained?
- Do you need new fields/columns/tables instead of changing types in place?
- How do you migrate by partition/range without triggering uncontrolled scans?
- When must you reindex or build a new projection?
- How do conditional writes/versions protect old and new writers?

## 27. Common Misconceptions

| Misconception | What actually happens | Mitigation |
|---|---|---|
| “NoSQL has no schema” | Schemas live in code, APIs, indexes, and data | Manage contracts and versions |
| “Adding a field is always safe” | Strict readers or full-replace writers can break | Test old readers and old writers |
| “Missing equals null” | Can carry different business meanings | Define explicit predicates and defaults |
| “Make it required first, then backfill” | V1 writers get rejected | Optional → backfill → required |
| “One rename command finishes it” | V1 still reads/writes old field name | Temporary dual-read/dual-write |
| “Cast to float and multiply by 100 for money” | Precision loss or format errors | Exact decimals and explicit units |
| “Adding `schemaVersion` is enough” | Old writers can still wipe new fields | Test concurrency and actual writes |
| “Code rollback restores data” | Mutated data/events may become unreadable | Rollback boundaries and data repair |
| “Run backfill once and done” | Crashes, parse errors, and active old writers leave debt | Checkpoints + error queue + reconciliation |
| “Keep dual-write forever for safety” | Creates two diverging sources of truth | Contract once conditions are met |
| “Indexes auto-adapt to type changes” | Key types/mappings and sort orders differ | Build new indexes and benchmark queries |
| “New reader reading V1 is enough” | V1 writers can drop V2 fields | Verify write compatibility too |

## 28. When Can Legacy Schema Support Be Retired?

Before deleting legacy `totalPrice` strings or `fullName`, verify evidence that:

1. Zero old APIs, workers, or consumers still write the legacy format.
2. Legacy clients have explicit support policies, or servers maintain dedicated adapters.
3. Legacy data is backfilled and error cases are resolved.
4. Old/new mismatches are reconciled with accountable sign-off.
5. Queries, indexes, validators, search, and caches all use the new format.
6. Replays and backup restores can still read historical events and records.
7. Post-contract rollback expectations are documented.
8. Alerts watch for missing new fields or reappearing legacy writers.

If those criteria are unmet, keeping temporary compatibility is far cheaper than a migration that corrupts business data.

## 29. Summary

**Schema evolution in NoSQL is a multi-version operational process**, not merely editing one field in a document. For new fields, readers must handle records lacking them; for renamed or retyped fields, use transitional shapes and one clear authoritative source; for large datasets, run checkpointed, idempotent, reconciled backfills. At the same time, account for old writers, indexes, events, caches, validation, and rollbacks.

The core sequence is **expand → migrate → contract**: broaden readers first, roll out new writers safely, migrate legacy records, measure completion, and only then clean up old formats. A migration succeeds only when **both old and new data are read accurately, concurrent application versions do not lose information, business invariants remain intact, and the system retains a clear recovery path**.
