# Storage Object Versioning and Backward Read Compatibility

In a NoSQL system, deploying a new Java application version does not mean all stored data is immediately converted to the new structure. MongoDB may hold documents created years ago; a JSON value in Redis may still use the old format; a Cassandra row may have a new column that has never been written; a Neo4j node may lack a newly added property or relationship. If the program only knows how to read the new structure, failures often appear **after a successful deployment**, right when encountering an old record.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Within the scope of NoSQL access from Java with MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph), we learn how to version storage objects, design backward-compatible reading of existing data, perform controlled data migration, and verify compatibility while multiple application versions run concurrently.

## 1. Why Do Storage Objects Need Versioning?

Consider a Java order system that initially stores documents as follows:

~~~json
{
  "orderId": "ORD-41",
  "customerName": "Hà",
  "totalCents": 129900,
  "createdAtMillis": 1700000000123,
  "status": "PAID"
}
~~~

After adding structured customer information and a currency object, the application wants to use the new format:

~~~json
{
  "schemaVersion": 2,
  "orderId": "ORD-41",
  "customer": {
    "displayName": "Hà"
  },
  "total": {
    "minorUnits": 129900,
    "currency": "USD"
  },
  "createdAt": "2023-11-14T22:13:20.123Z",
  "status": "PAID"
}
~~~

Both documents above describe the same order but have different **storage contracts**. If an old record is read directly into a DTO containing only version 2 fields, the program may receive `customer == null`, `total == null`, or an incorrect timestamp without a clear exception.

A system often has multiple versions coexisting simultaneously:

| Version | Description | Why does it still exist? |
| --- | --- | --- |
| V1 data | `customerName`, `totalCents`, `createdAtMillis`; no `schemaVersion` yet | Old records that have not been migrated yet |
| V2 data | `customer`, `total`, `createdAt`, `schemaVersion: 2` | New records or migrated records |
| Old application | Only knows how to read/write V1 structure | Old instances still running during a rolling deployment |
| New application | Knows how to read V1/V2; targets writing V2 | Version after upgrade |
| Consumer or background job | May still use a different structure | CDC, reporting, search index, cache, separate event processing |

Therefore, changing a Java class or editing a JSON schema **is not equivalent** to having migrated all data. You must explicitly design the behavior of readers, writers, external data-reading components, and backfill tools.

## 2. Distinguishing Version Types and Compatibility Directions

**Schema version** specifies how to interpret a storage object; **revision/ETag** typically marks data modifications to prevent lost overwrites; **application version** identifies the running build; **event version** describes the message contract. These values may be related, but they do not replace one another.

For example:

~~~json
{
  "schemaVersion": 2,
  "revision": 19,
  "orderId": "ORD-41",
  "status": "PAID"
}
~~~

Here `schemaVersion: 2` may stay unchanged across hundreds of status updates, whereas `revision` increments whenever the record changes. Do not use `revision` to decide which codec reads the document.

### Two Important Compatibility Directions

- **Backward read compatibility:** the **new** program can read data written by the **old** program. This is the primary goal during upgrades.
- **Forward read compatibility:** the **old** program can read data written by the **new** program. This is only achieved if the new format is compatible with old readers, or if the new writer continues writing the old format during a transition window.

Example matrix where a V1 reader only understands V1 and a V2 reader understands V1/V2:

| Reader | V1 Data | V2 Data |
| --- | --- | --- |
| Old application, V1-only reader | Readable | **Not guaranteed readable** |
| New application, V1 and V2 reader | Readable via normalization step | Directly readable |

A change can be **incompatible** even if it only adds fields, for example:

- A new field is required, but old data has no business-valid default value.
- Renaming `customerName` to `customer.displayName` causes old readers to no longer see the name.
- Changing `int` to `long` and then producing values exceeding the representation range of old consumers.
- Replacing `null` with "field absent" causing PATCH operations or data filters to misinterpret it.
- Changing the enum `PAID` to `SETTLED` when old consumers reject unknown values.
- Changing timestamp storage from epoch milliseconds to an ISO string, or changing timezone/precision.

**Principle:** compatibility is evaluated against **actual data and the behavior of each consumer**, and cannot simply be inferred from whether the new schema has more or fewer fields.

## 3. Designing the Versioning Contract Up Front

### 3.1. Attaching Explicit, Meaningful Versions

An easy-to-operate approach for structured documents/values is adding a positive integer `schemaVersion` field. For tabular data or graphs, the version can be a dedicated column or property.

Rules that should be applied:

1. One `schemaVersion` defines **exactly one way to interpret the data**. Increment the version only when the storage contract has a change that requires handling or verification.
2. Only treat a document **missing the version field** as V1 if the system genuinely stored unversioned legacy data and the old structural indicators are verified.
3. Do not silently treat `schemaVersion: null`, string `"2"`, negative numbers, or overly large numbers as valid versions.
4. Do not guess a future version that the reader does not yet know. Emit a categorized error, preserve the raw data, and route it to appropriate handling/quarantine.
5. Keep version metadata stable on new writes. A writer should only emit a format it has verified.
6. Store the **logical record** version separately from the modification counter (`revision`) when optimistic concurrency control is needed.

If an existing store lacks `schemaVersion`, you can use a **legacy detector** with strict rules (for example, requiring `customerName`, `totalCents`, and `createdAtMillis` with the right types). Do not write "missing version ⇒ default to V1" when the dataset may also contain corrupted documents or deleted fields.

### 3.2. Defining the V1 → V2 Transformation

| V1 Field | V2 Field | Transformation Rule |
| --- | --- | --- |
| `orderId` | `orderId` | Keep unchanged; remains the identifier |
| `customerName` | `customer.displayName` | Nest into object; reject missing/non-string values unless a business rule applies |
| `totalCents` | `total.minorUnits` | Keep 64-bit integer; do not convert through `double` |
| USD in V1 per old contract | `total.currency = "USD"` | Add USD only because every V1 record is **guaranteed** to be in USD |
| `createdAtMillis` | `createdAt` | Convert epoch milliseconds to UTC ISO-8601, preserving millisecond precision |
| `status` | `status` | Keep old enum if semantics have not changed |
| Unversioned, valid structure | `schemaVersion = 2` | Mark after transforming all fields and validating data |

Do not infer currency from user address, do not fill in amount 0 if an old record is missing `totalCents`, and do not use the current time to replace an unreadable old timestamp. **Business-incorrect defaults are a form of data corruption.**

### 3.3. Normalizing Data on Read and Choosing When to Write

There are two distinct techniques:

- **Read adaptation / upcast:** convert the old structure into the new object **in memory at read time** only, without immediately modifying stored records. Suitable when supporting multiple versions concurrently.
- **Persistent migration/backfill:** write the new structure back to the data store. Suitable for gradually retiring legacy read logic, adding new indexes or constraints, and reducing per-read conversion overhead.

When a reader normalizes V1 in memory, it must still validate the original data. If implementing **read repair** (upgrading and writing back on read), you must account for concurrency, TTL, indexes, retries, and idempotency; do not automatically write back to the database on every read without a safety mechanism.

## 4. Java Example: New Reader Reading Old Documents

The following example uses Jackson 2.x with Java records and the Java Time module. The code demonstrates an **in-memory** V1 → V2 codec that constructs a strongly typed Java object. Under the example's schema, the monetary unit in all V1 records is guaranteed by the prior contract to be USD cents.

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.time.Instant;
import java.util.List;

public final class VersionedOrderCodec {
    public record Customer(String displayName) {}
    public record Total(long minorUnits, String currency) {}
    public record OrderV2(
            int schemaVersion,
            String orderId,
            Customer customer,
            Total total,
            Instant createdAt,
            String status) {}

    private final ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .build();

    public OrderV2 decode(String json) throws JsonProcessingException {
        JsonNode parsed = mapper.readTree(json);
        if (!(parsed instanceof ObjectNode object)) {
            throw new IllegalArgumentException("Order must be a JSON object");
        }

        ObjectNode normalized = object.deepCopy();
        int version = identifyVersion(normalized);

        if (version == 1) {
            migrateV1ToV2(normalized);
        }
        // identifyVersion rejects any version other than 1 and 2.
        OrderV2 order = mapper.treeToValue(normalized, OrderV2.class);
        return validate(order);
    }

    public String encode(OrderV2 order) throws JsonProcessingException {
        validate(order);
        return mapper.writeValueAsString(order);
    }

    private int identifyVersion(ObjectNode doc) {
        JsonNode raw = doc.get("schemaVersion");

        if (raw == null) {
            // Legacy objects are recognized only when all required fields are present.
            if (isText(doc, "customerName")
                    && isLong(doc, "totalCents")
                    && isLong(doc, "createdAtMillis")) {
                return 1;
            }
            throw new IllegalArgumentException(
                    "Unrecognized legacy order: missing schemaVersion");
        }
        if (!raw.isInt()) {
            throw new IllegalArgumentException("Invalid schemaVersion type");
        }
        int version = raw.intValue();
        if (version != 1 && version != 2) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion: " + version);
        }
        return version;
    }

    private void migrateV1ToV2(ObjectNode doc) {
        String name = requireText(doc, "customerName");
        long amount = requireLong(doc, "totalCents");
        long epochMillis = requireLong(doc, "createdAtMillis");

        ObjectNode customer = mapper.createObjectNode()
                .put("displayName", name);
        ObjectNode total = mapper.createObjectNode()
                .put("minorUnits", amount)
                .put("currency", "USD"); // Per V1 contract.

        doc.set("customer", customer);
        doc.set("total", total);
        doc.put("createdAt", Instant.ofEpochMilli(epochMillis).toString());
        doc.put("schemaVersion", 2);
        doc.remove(List.of("customerName", "totalCents", "createdAtMillis"));
    }

    private static boolean isText(ObjectNode doc, String field) {
        JsonNode value = doc.get(field);
        return value != null && value.isTextual();
    }

    private static boolean isLong(ObjectNode doc, String field) {
        JsonNode value = doc.get(field);
        return value != null
                && value.isIntegralNumber()
                && value.canConvertToLong();
    }

    private static String requireText(ObjectNode doc, String field) {
        if (!isText(doc, field)) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return doc.get(field).textValue();
    }

    private static long requireLong(ObjectNode doc, String field) {
        if (!isLong(doc, field)) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return doc.get(field).longValue();
    }

    private static OrderV2 validate(OrderV2 order) {
        if (order == null || order.schemaVersion() != 2
                || order.orderId() == null || order.orderId().isBlank()
                || order.customer() == null
                || order.customer().displayName() == null
                || order.total() == null
                || order.total().minorUnits() < 0
                || !"USD".equals(order.total().currency())
                || order.createdAt() == null
                || order.status() == null
                || !List.of("NEW", "PAID", "CANCELLED")
                        .contains(order.status())) {
            throw new IllegalArgumentException("Invalid V2 order");
        }
        return order;
    }
}
~~~

Notable points:

- **Does not modify the database on read.** V1 data is converted to V2 in memory, so deploying the new reader does not yet cause backfill load or mutate stored contents.
- **Does not let records missing required data "slip through".** Both the legacy detector and `validate()` reject missing or invalid values.
- **Preserves numeric type precision.** `totalCents` is read as `long`, not through `double`. Epoch milliseconds are converted to UTC `Instant`.
- **Does not silently guess future versions.** When encountering `schemaVersion: 3`, the application raises a controlled error so the reader can be updated or the record can be routed to an inspection area.
- **Does not assume all unknown fields are safe.** In the example, the mapper may reject unknown fields when constructing the record; production contracts must decide whether to ignore or preserve fields from other systems.
- **The original contract must be clearly known.** The `USD` currency value in the example is only valid because the system confirms all V1 data uses USD; if V1 records have multiple currencies without storing the currency, the problem is **missing information**, not just missing migration code.

In real systems, it is usually better to separate version detection, step-by-step upcasters (`v1ToV2`, `v2ToV3`), and per-version validation. With many versions, chaining sequentially `V1 → V2 → V3` is generally easier to control than one multi-branch function converting all old versions directly to V3.

## 5. Testing Backward Read Compatibility

Testing should be based on **real data fixtures in their stored form**, anonymized as needed, and verify both successful reads and rejected cases. Do not only use objects generated by the new version, as that does not prove the ability to read data written by the old version.

JUnit 5 example using actual V1 JSON:

~~~java
import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

class VersionedOrderCodecTest {
    private final VersionedOrderCodec codec = new VersionedOrderCodec();

    @Test
    void newReaderCanReadVersion1WithoutVersionField() throws Exception {
        String oldRecord = """
            {
              "orderId": "ORD-41",
              "customerName": "Hà",
              "totalCents": 129900,
              "createdAtMillis": 1700000000123,
              "status": "PAID"
            }
            """;

        VersionedOrderCodec.OrderV2 order = codec.decode(oldRecord);

        assertEquals(2, order.schemaVersion());
        assertEquals("ORD-41", order.orderId());
        assertEquals("Hà", order.customer().displayName());
        assertEquals(129900L, order.total().minorUnits());
        assertEquals("USD", order.total().currency());
        assertEquals(
                Instant.parse("2023-11-14T22:13:20.123Z"),
                order.createdAt());
        assertEquals("PAID", order.status());
    }

    @Test
    void unknownFutureVersionIsRejected() {
        String unexpected = """
            {"schemaVersion":3,"orderId":"ORD-41"}
            """;
        assertThrows(IllegalArgumentException.class,
                () -> codec.decode(unexpected));
    }

    @Test
    void malformedLegacyRecordIsNotSilentlyDefaulted() {
        String invalid = """
            {"orderId":"ORD-41","customerName":"Hà","status":"PAID"}
            """;
        assertThrows(IllegalArgumentException.class,
                () -> codec.decode(invalid));
    }

    @Test
    void newRecordsAreWrittenAsVersion2() throws Exception {
        var current = new VersionedOrderCodec.OrderV2(
                2, "ORD-41",
                new VersionedOrderCodec.Customer("Hà"),
                new VersionedOrderCodec.Total(129900L, "USD"),
                Instant.parse("2023-11-14T22:13:20.123Z"),
                "PAID");

        String stored = codec.encode(current);
        assertEquals(current, codec.decode(stored));
        assertTrue(stored.contains("\"schemaVersion\":2"));
    }
}
~~~

This example tests the **JSON codec** and does not yet test database access. At the integration stage, insert raw V1 fixtures into MongoDB, Redis, Cassandra, or Neo4j according to their respective storage contracts, then read them through the real Java repository. Tests must verify mapping/structural factors that the database can alter: `long` types, timestamps, null/missing fields, nested objects, TTLs, and index/query behavior.

### Minimum Test Matrix

| Case Group | Input Data | Expectation |
| --- | --- | --- |
| Unversioned legacy | Valid V1 structure | Read into V2 DTO without unintended write-backs |
| V1 with `schemaVersion: 1` | Valid types | Upcast according to rules |
| Current V2 | Full V2 fields | Read without mutating values |
| V1 missing monetary field | Missing `totalCents` | Reject or route to error-handling queue; do not substitute 0 |
| `null` field vs. missing | `customerName: null` vs. missing `customerName` | Distinguish per contract; do not substitute empty string |
| Altered numeric type | `totalCents: 1299.5` or string | Reject if contract requires 64-bit integer |
| Time and timezone | Epoch milliseconds, pre-1970 values | Exact `Instant` point in time, independent of host timezone |
| Unknown enum | `status: "REFUNDED"` | Explicit support policy or clear error; do not default to `NEW` |
| Future version | `schemaVersion: 3` | Do not misinterpret as V2 |
| Nested data | Valid/invalid `customer` type | Read properly or fail validation |
| Write and read back | V2 writer → V2 reader | Preserve values, types, units, and precision |
| Rolling upgrade | Old writer + new reader, new writer + old reader | Both scenarios tested according to rollout plan |

In particular, test **the old writer when it updates data already written by the new writer**. If the old writer deserializes a V2 document, drops unknown fields, and performs a full replacement write, new data may be lost even if the old application throws no error. Tests should simulate the exact update/replace operation used by the repository.

## 6. Rolling Deployment: Expand First, Contract Later

Changing a schema in a single deploy easily causes failures when instances are not upgraded simultaneously. The **expand–migrate–contract** strategy is generally safer:

~~~text
Phase A    V1 storage; V1 Reader, V1 Writer
      |
      v
Phase B    New reader reads V1 + V2;
             writer still emits V1 while old consumers remain
      |
      v
Phase C    Ensure no V1-only readers remain;
             switch writer to V2 after verification
      |
      v
Phase D    Controlled V1 -> V2 backfill;
             all readers still support V1 and V2
      |
      v
Phase E    Verify no V1 data/consumers remain;
             retire legacy logic per policy
~~~

Phases may need adjustment for large datasets, multi-region replication, or scheduled batch consumers. The critical rule is that **every relevant component's ability to read the new format must be ready before the writer starts emitting the new format**.

### Safely Re-runnable Backfill

A good backfill program has the following properties:

1. **Idempotent:** re-running does not duplicate records or corrupt already upgraded data.
2. **Concurrency-conditioned:** checks `schemaVersion` or `revision` before writing; does not overwrite data just modified by another request.
3. **Batched:** rate-limits records/second, maintains checkpoints, and resumes after errors; respects production load.
4. **Failure tracking:** records failed records, causes, bounded retries, and manual remediation paths.
5. **Independent of unstable ordering:** uses stable key-based cursors/pagination; avoids skipping records inserted or deleted during scanning.
6. **Observable:** tracks V1/V2 record counts, successful conversions, write conflicts, validation errors, and DB p95/CPU/IO.
7. **Correctness preservation:** verifies counts, totals, referential relationships, and before/after sampling.

Specifically, if a backfill reads `revision=7` and an API updates the order to `revision=8`, writing back the old snapshot—even with an updated `schemaVersion`—can lose the newer update. Use optimistic concurrency control or conditional atomic updates; on conflict, re-read and decide whether to retry per policy.

### Rollback Once the Writer Has Started Writing V2

Code rollback is different from data rollback. If V1 code cannot read V2 and V2 data already exists, simply rolling the application back to V1 can worsen the incident. One of the following tested options must be in place:

- Keep the **most recent older application build that includes a V2 reader** as the rollback target.
- Pause the V2 writer, keep the app capable of reading both versions, fix the bug, and redeploy.
- Use a V2 → V1 downcast **only when lossless** and with well-defined handling of new fields; never force a version downgrade just to roll back.
- Maintain appropriate backup/restore capabilities if the change risks data corruption; do not treat backups as a substitute for a deliberate logical rollback plan.

Across all phases, distinguish codec errors, missing-data errors, consistency/replica-lag issues, and concurrent-overwrite errors. These root causes require different remedies.

## 7. Practical Rules by NoSQL Engine

### 7.1. MongoDB: Documents Can Contain Multiple Schema Versions

MongoDB allows documents in the same collection to have different structures. This is an advantage during rolling upgrades, but it also means **a new schema does not automatically alter existing data**.

Recommendations:

- Use a `schemaVersion` field in documents or an equivalent convention; explicitly define how unversioned documents are handled.
- In Java, use a codec/mapper or adapter layer to read old `Document`/BSON into current domain objects; check `Decimal128`, `Date`, `int64`, `null`, and missing fields.
- When changing `customerName` to `customer.displayName`, ensure indexes/queries are transitioned in a controlled manner. If a new query filters only on `customer.displayName`, V1 documents may be missed even though the reader can parse them when queried by `_id`.
- During backfill, use conditional updates on `_id` and `revision`/`schemaVersion`, batched according to load; avoid `replaceOne` with objects that strip unknown fields.
- Tighten schema validation only after old data and all relevant writers comply, or use rules that intentionally permit the transition period.

Example filter to find unversioned V1 documents:

~~~javascript
// Run on a test dataset or with appropriate read permissions.
db.orders.find({
  schemaVersion: { $exists: false },
  customerName: { $type: "string" }
}).limit(20);
~~~

Before running backfill in production, check additional required fields and their types. Selecting documents solely by `$exists: false` is insufficient to distinguish valid legacy records from corrupted data.

Example conditional update, applied only after reading and confirming a V1 record, **without concurrently modifying these fields outside revision control**:

~~~java
// collection: MongoCollection<Document>; oldId and normalized data.
// revision=7 is the value read from the record.
var filter = Filters.and(
        Filters.eq("_id", oldId),
        Filters.exists("schemaVersion", false),
        Filters.eq("revision", 7));

var update = Updates.combine(
        Updates.set("schemaVersion", 2),
        Updates.set("customer", new Document("displayName", customerName)),
        Updates.set("total", new Document("minorUnits", cents)
                .append("currency", "USD")),
        Updates.set("createdAt",
                Instant.ofEpochMilli(createdAtMillis).toString()),
        Updates.unset("customerName"),
        Updates.unset("totalCents"),
        Updates.unset("createdAtMillis"),
        Updates.inc("revision", 1));

var result = collection.updateOne(filter, update);
if (result.getMatchedCount() != 1) {
    // Document changed or no longer matches: re-read, verify, or retry.
}
~~~

This snippet illustrates only the update part; variables, imports, repository lifecycle, and conflict-handling logic must be implemented in the real integration layer. Only datasets **with `revision`** as shown can use the filter above; if legacy data lacks `revision`, use another appropriate CAS/transaction mechanism rather than assuming `revision=7`. The example set chooses `createdAt` as an ISO string; if a project chooses BSON `Date`, both the adapter and migration must store it according to that exact contract.

### 7.2. Redis: Value Versioning, TTL, and Atomic Writes

With Redis key-value storage, applications often serialize the entire value into JSON or a binary format. When the value structure changes, Redis keys may still hold V1 payloads. Key considerations:

- **Every cache reader** must handle old payloads or actively invalidate and reload from the primary data source if the cached data is reproducible.
- When V1 reading is no longer supported, if Redis holds the **sole business data**, deleting keys to "fix errors" causes data loss; a proper migration/backup procedure is required.
- If writing back upgraded values, preserve TTL according to contract. A default `SET` command may alter or clear the previous expiration depending on how it is used.
- Do not perform a naive `GET → modify payload → SET` in a multi-writer environment if newer updates could be overwritten; consider `WATCH/MULTI` or Lua/CAS depending on the actual access pattern.
- If using Redis Hashes, version by hash fields or key prefix contracts rather than assuming every value is a JSON object.

Strategies to consider: keep existing keys with multi-version readers, use a new prefix `order:v2:<id>` with a clear transition period, or invalidate cache if backed by a source of truth. When using a new key prefix, define dual-read, dual-write, and old-data cleanup behavior; do not treat the two namespaces as automatically identical.

### 7.3. Cassandra: CQL Schema and Row Content Evolution

Cassandra has an explicit CQL schema for columns, UDTs, and collections, so adding fields differs from JSON documents:

- Columns can be added via controlled schema changes, but **old data does not automatically receive values for the new column**; the driver reads null if never written.
- For UDTs or custom codecs, adding fields requires testing both old and new codecs, missing values, and readability during schema propagation.
- Distinguish a **null column** from **`UNSET` in `UPDATE`**: `UNSET` leaves the column untouched, whereas setting null can create a tombstone/delete the value; do not treat the two behaviors as equivalent.
- Partition-based backfill must be rate-limited, checkpointed, and avoid creating excessive tombstones or compaction pressure. Avoid uncontrolled full table scans on a serving cluster.
- When rewriting columns that have TTLs, verify the TTL and actual recency; a rewrite can unintentionally alter expiration time.

Example adding a version column to an existing table:

~~~sql
ALTER TABLE orders ADD schema_version int;
~~~

After adding the column, old rows read `schema_version = null` until backfill or a writer updates them. The Java reader should only interpret null as the legacy version if the previous schema **genuinely lacked that column** and old-data verification rules exist. Some systems need optimistic concurrency via lightweight transactions (`IF ...`), but LWTs have overhead and are not the default for every backfill; design based on contention levels and SLOs.

### 7.4. Neo4j: Property Versioning and Graph Evolution

Neo4j stores data in nodes, relationships, and properties. Upgrading a version may involve adding a property to a node or changing the **graph model**: replacing an address string with an `:Address` node linked via `[:HAS_ADDRESS]`.

- Attach `schemaVersion` to the root node when the node contract changes; if needed, use separate versions for relationship types or graph projections.
- Old data missing properties can be handled with `coalesce` **only when the default is business-valid**. Do not turn every missing property into a fabricated value.
- When expanding a graph, legacy properties and new relationships may coexist during transition. Readers must understand both and prioritize the designated source.
- Backfill using batched transactions, checking unique constraints and idempotency so retries do not create duplicate nodes or relationships.
- When contracting old data, remove legacy properties/relationships only after all related consumers and queries have migrated.

Example checking nodes without a version:

~~~cypher
MATCH (o:Order)
WHERE o.schemaVersion IS NULL
RETURN o.orderId AS orderId, o.customerName AS customerName
LIMIT 20;
~~~

`IS NULL` in Neo4j also matches non-existent properties, so it does not by itself tell whether an unversioned node is valid legacy data or missing data due to an error. When migrating to relationships, ensure no duplicate `:Customer` or `:Address` nodes are created and that Java queries do not return multiplied results due to multiple graph paths.

## 8. Ensuring Data Correctness During Large-Scale Migrations

A migration plan must provide enough visibility to verify **no data loss, no semantic corruption, and no system overload**.

### 8.1. Before Migration

- Count V1/V2 records and anomaly types by data source, collection/table/key group.
- Inspect real record samples: numeric types, timezones, null/missing fields, lists/nested objects, unknown enums.
- Define business invariants: non-negative amounts, unique order IDs, meaningful timestamps, order-to-customer relationships.
- Define one-way mappings and cases where **new data cannot be derived**. Those cases need an enrichment plan or manual handling, not guessed defaults.
- Verify restorable backups/recovery points, rollback paths, and indirect consumers before running the migration.
- Estimate scan duration, CPU, memory, I/O, index impact, and retry volume; run on representative test data.

### 8.2. During Migration

~~~text
Scan records in batches with checkpoints
           |
           v
Identify schemaVersion + validate source data
           |
           +-- Invalid --> Controlled logging + quarantine
           |
           v
Upcast V1 -> V2 in memory
           |
           v
Validate V2 contract
           |
           v
Conditional update write (schemaVersion/revision)
           |
           +-- Conflict --> Re-read, evaluate, bounded retry
           |
           v
Measure success, checkpoint, sample-check data
~~~

To track progress, collect metrics: remaining legacy records, conversion rate/s, validation error rate, write conflicts/s, retry count, latency of production operations, and database CPU/I/O/compaction/replication lag. If error rate or p99 exceeds acceptable thresholds, throttle or pause the backfill per the runbook.

### 8.3. After Migration

Verification should not rely solely on "the job finished":

| Reconciliation Check | Expected Outcome |
| --- | --- |
| Record count | No missing or duplicated records outside valid ongoing changes |
| `schemaVersion` distribution | Remaining V1 records equal 0 or match an approved exception list |
| Total monetary amount / orders | Invariant relative to the comparison dataset/snapshot version |
| Dates and times | Preserved UTC instant and committed precision |
| Nested data | Required fields, relationships, and collection sizes match expectations |
| Queries/indexes | Java filters/queries see upgraded legacy records |
| Indirect consumers | CDC, cache, search index, analytics, and graph projections are synced/reconciled |
| Retries/timeouts | No spike in record processing errors or lasting SLO degradation |

For continuously changing data, counts/reconciliations must align to the same logical boundary or watermark; otherwise differences may simply reflect new transactions. A data conversion can be **schema-valid** yet **business-incorrect** if currency units, timezones, enum states, or relationships change semantics.

## 9. Backward Read Compatibility in Multi-Store Java Applications

A real-world service may store authoritative orders in MongoDB, cache them in Redis, log events in Cassandra, and maintain a customer–order graph in Neo4j. Structural evolution does not happen simultaneously across all four stores.

~~~text
MongoDB (source of truth)    : Order V1 + V2
             |
             +----> Redis cache           : V1 or V2 payload, separate TTL
             |
             +----> Cassandra event log   : V1/V2 event format, immutable
             |
             +----> Neo4j projection      : V1/V2 node/relationship model
~~~

Distinguish clearly:

- **Source object:** data model and `schemaVersion` at the source of truth.
- **Cache:** can be rebuilt if the source is complete; requires invalidation or multi-version readers during transition.
- **Event log:** written events are generally kept immutable; consumers must upcast old events or handle them by separate `eventVersion`. Do not rewrite all emitted events without a dedicated migration and reconciliation design.
- **Projection/graph:** can be regenerated from the source/events given complete coverage and ordering; requires watermarks and idempotency to avoid duplicate relationships.

For example, MongoDB has upgraded to Order V2 while Redis still holds V1 JSON. If Java reads the cache directly into `OrderV2`, failures may occur only on cache hits, while cache misses reading from MongoDB succeed normally. Similarly, a Cassandra consumer reading V1 events may fail after a restart even though the main application was upgraded long ago. Therefore, compile **an inventory of every read path and every consumer**, not just the primary repository.

### Operational Observability and Handling Incompatible Data

Operations teams should monitor these signals:

- Count of each `schemaVersion` encountered by readers per engine and operation.
- Count of successful and failed legacy upcasts, categorized by bounded reason codes.
- Count of future/unknown-version records and records sent to quarantine.
- Backfill rate and remaining legacy records per batch/checkpoint.
- Deserialization errors by driver/application version after deployment.
- Ratio of remaining V1/V2 cache entries, TTLs, and fallback count to the primary data source.

Metrics should use low-cardinality labels such as `engine`, `operation`, `schema_version`, and `result` (from a finite set of values); do not attach order IDs, raw JSON, customer names, or sensitive keys to metrics. Sampled traces/logs may include controlled correlation IDs for investigation.

When encountering an unsupported version, prefer an **explicit error that leaves data untouched** and captures sufficient diagnostic details. "Blindly trying to read as the latest version" can turn bad data into a falsely valid object.

## 10. Hands-On Lab: Upgrading Order V1 to V2 Without Breaking Old Data

**Context:** A Java order-management API has been running for a long time with MongoDB, with Redis caching a subset of orders. New requirements add a customer object and currency unit, and the application uses rolling deployment across instances. MongoDB still contains many V1 documents without `schemaVersion`; some Redis keys still hold V1 payloads.

### Implementation Requirements

1. **Define the V1/V2 contract:** specify every field, type, null/missing rule, currency, timezone, enum, and valid version conditions. Document which fields cannot be derived from V1.
2. **Implement the V1/V2 reader:** build a strictly validating upcaster like the Jackson example; ensure `decode(V1)` produces a V2 DTO with accurate values and `decode(V2)` preserves all information.
3. **Create test data:** insert V1/V2 documents into a real MongoDB via Testcontainers or a test environment; insert corresponding V1/V2 JSON into Redis. Include a fixture with Unicode, an amount larger than `double`'s safe integer range, and a pre-epoch timestamp.
4. **Test rolling deployment:** before enabling the V2 writer, deploy the new reader and verify the API still reads all V1 records. Once all consumers are compatible, enable the V2 writer and confirm no old code misreads records.
5. **Conditional backfill:** migrate in batches with checkpoints, using `revision`/CAS to prevent overwriting concurrent updates; implement conflict retries and error-record reporting.
6. **Reconcile:** compare counts, monetary totals at the same watermark, nested fields, timestamps, statuses, and remaining V1 record counts; verify the cache does not serve bad data after the writer switches.
7. **Test rollback:** simulate a bug in the new writer and execute a rollback to **a build still capable of reading V2**; verify V2-written data remains readable.
8. **Retire legacy:** remove V1 code and old fields only after confirming zero V1 write sources, zero old readers, zero remaining V1 records needing processing, and verified retention consumers/archives.

### Sample Result Report

| Item | Achieved Result | Cases Requiring Handling |
| --- | --- | --- |
| Reading unversioned V1 | New reader returns accurate V2 DTO | Records missing required fields are rejected |
| Reading V2 | Preserves money, timestamp, nested objects | Future V3 is rejected in a controlled manner |
| Writing V2 | `schemaVersion: 2`, valid schema | Old writer must not overwrite V2 |
| Migration | Zero data loss, zero duplicates, idempotent | Revision conflicts are handled |
| Production load | Latency/errors within SLO | Backfill throttles when DB is overloaded |
| Redis cache | V1 keys are read or intentionally regenerated | TTL/races are controlled |
| Reconciliation | Counts, monetary totals, statuses, relationships match | Anomalous records are tracked separately |
| Rollback | Fallback version reads V1/V2 | Do not run V1-only reader once V2 has been written |

The criteria above are lab requirements; specific counts and thresholds must be chosen according to the target environment's data and SLOs.

### Self-Check Questions

1. How do `schemaVersion`, `revision`, application version, and event version differ?
2. Why does a new reader being able to read V1 not mean an old reader can read V2?
3. Why can "adding a new field" sometimes still break compatibility with old consumers?
4. How do you determine that an unversioned document is valid V1 rather than a corrupted document?
5. Why must a migration not default currency from user location if old data did not store currency?
6. During a rolling deployment, why should readers be upgraded before writers emit the new structure?
7. How can a backfill without `revision`/CAS lose concurrent updates?
8. When Redis cache still holds V1 while MongoDB has V2, how do you design fallback and TTL handling?
9. Why are Cassandra's `schema_version = null` and Neo4j's `schemaVersion IS NULL` alone insufficient to prove a valid legacy record?
10. When is it safe to remove V1 read logic without causing future errors?

A sound data evolution plan always begins with **contracts and a compatibility matrix**, followed by **readers accepting old data**, **writers switching at the right time**, **controlled backfill**, and **evidence-based reconciliation**. Across MongoDB, Redis, Cassandra, and Neo4j, storage mechanics differ, but the shared goal is that data written by earlier versions continues to be interpreted accurately—even while the Java system is upgrading or rolling back.
