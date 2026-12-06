# Enums, Lookup Codes, and Handling Unrecognized Values

## 1. The Enum Problem in Multi-Version Storage Systems

In Java, an `enum` describes a set of values known at compile time. For example, a shipment might have statuses `CREATED`, `IN_TRANSIT`, `DELIVERED`, and `CANCELLED`. However, data in MongoDB, Redis, Cassandra, Neo4j, or inter-service events can outlive a specific Java version reading it. A newer service may write a `RETURNING` status while an older instance has not yet been upgraded.

The snippet below throws `IllegalArgumentException` if stored data contains a Java constant name not yet declared:

```java
enum ShipmentStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED
}

ShipmentStatus status = ShipmentStatus.valueOf(rawStatus);
```

The problem is not that `enum` is always wrong. The problem is assuming **every value ever written already exists in the current Java codebase**. That assumption fails easily when services deploy independently, multiple versions run concurrently, events are replayed, caches hold data from newer versions, or historical records contain older codes.

This lesson belongs to the **Data Representation** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. We explore how to design lookup codes and map them through Java drivers when accessing document, key-value, wide-column, and graph stores—preserving unrecognized values across versions without breaking read/write logic, transactions, consistency, or error handling.

After this lesson, you will be able to design stable storage codes, decide when to use an enum versus a data-driven lookup table, distinguish unknown codes from missing fields and type errors, preserve unrecognized codes across round-trips, plan version rollouts, and test real data paths.

## 2. Distinguishing Storage Codes, Java Enums, and Display Labels

These three representations serve three distinct purposes:

| Layer | Example | Purpose |
| --- | --- | --- |
| Wire/storage code | `in_transit` | Stable value across APIs, DBs, and events |
| Java constant | `ShipmentStatus.IN_TRANSIT` | Type safety and branching on known logic |
| Display label | "In transit" | Localized UI presentation, free to change |

Display labels should never be stored as DB keys: changing a translation from "Shipping" to "In transit" should not require data migration. Java constant names should not implicitly act as the data contract either. Refactoring `IN_TRANSIT` to `ON_THE_WAY` changes `Enum.name()`; legacy data and other consumers may no longer understand it.

Define stable codes explicitly:

```java
enum ShipmentStatus {
    CREATED("created"),
    IN_TRANSIT("in_transit"),
    DELIVERED("delivered"),
    CANCELLED("cancelled");

    private final String code;

    ShipmentStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

When renaming a Java constant without changing its meaning, the `in_transit` code stays intact. Conversely, **changing the meaning of an already published code** is a breaking data contract change requiring impact analysis across all consumers that stored or interpreted that code.

A lookup-code contract should publish: category name, wire data type, character set and naming rules, uniqueness scope, who is authorized to add codes, effective dates, deprecation policy, and handling for unrecognized values.

Never store `Enum.ordinal()`: constant positions shift whenever entries are added, removed, or reordered. Numeric codes can work when **numeric values are independently and permanently assigned in the protocol**, rather than relying on Java enum declaration order. For string codes, note that `"01"` differs from `"1"` and from the integer `1`.

### 2.1. Never Silently Normalize Stored Data

At the write boundary, you may enforce that new codes contain only lowercase ASCII letters and underscores. However, when reading historical data, silently calling `trim()`, lowercasing, or stripping diacritics can hide data corruption or destroy strings needed for reconciliation.

If a legacy code must be supported, declare an **explicit alias** per the contract. For instance, `on_route` should map to `in_transit` only if business owners confirm the two codes genuinely share the same meaning. Never guess semantics from spelling similarity.

## 3. Closed Enum or Data-Managed Lookup Table?

Not every catalog belongs in a Java enum.

| Criterion | Closed Enum | Data-Driven Lookup Table |
| --- | --- | --- |
| Who adds values | Development team via software releases | Administrators, config systems, or external catalog providers |
| Change frequency | Low, tightly coupled to business logic | Frequent across markets, tenants, or products |
| Applied rules | Branching rules mostly known at compile time | Requires metadata/rules to avoid hardcoding |
| Deployment | Adding a code may require updating consumers | Data updates do not necessarily require code deploys |
| Primary risk | Older services fail to recognize new enum values | Stale reference caches, mismatched catalog versions |

Workflow states with well-defined transitions generally suit enums. By contrast, product categories, business-managed region codes, and carrier service types added continually by partners suit data-driven catalogs with an authoritative source.

You can combine both: `ShipmentStatus` as a closed enum, and `CarrierServiceCode` as a string validated against a managed catalog. Choosing MongoDB, Redis, Cassandra, or Neo4j does not dictate whether a list is closed or open; **ownership of value changes and business needs** do.

## 4. Distinguishing Unknown, Absent, and Malformed Values

When reading a code from JSON, BSON, CQL, or a Redis Hash, distinguish each case:

| Input Data | State | Meaning |
| --- | --- | --- |
| `"status_code": "in_transit"` | Known | Current Java version supports both code and semantics |
| `"status_code": "returning"` | Unrecognized | Contract-valid string, unknown to this code version |
| Missing `status_code` field | Missing | Legacy schema, partial projection, or write bug |
| `"status_code": null` | Explicit null | Field present without a value |
| `"status_code": 42` | Wrong type | Data violates the type contract |
| `"status_code": ""` | Malformed | Empty string, typically invalid under code conventions |

An **unrecognized** value may still be valid data from a newer version. **Wrong-type** data may indicate a schema bug warranting alerts. A missing field could be a pre-migration record, while `null` may carry specific meaning if permitted by the contract.

Using `Optional<ShipmentStatus>` for all cases obscures the difference between "new code," "no data," and "invalid data." Check presence/null/type **before** mapping to a domain type. A missing required field can be handled via migration or error reporting, rather than silently defaulting to `CANCELLED` or `DELIVERED`.

### 4.1. Use-Case-Specific Policies for the Same Unknown Code

| Use Case | Encountering Unknown `returning` | Appropriate Policy |
| --- | --- | --- |
| History display page | No matching UI label yet | Show "New status" or a neutral label; preserve raw code |
| Editing notes | Does not need to interpret status | Update only the note; preserve original status |
| Refund eligibility | Unknown status semantics | Do not allow automatically; route to a version with full knowledge |
| Status transition | Unknown valid transitions | Reject or delegate to a service supporting the new code |
| Statistical reports | Cannot categorize precisely yet | Group into an "other/reconcile" bucket; never count as delivered |
| Creation API | Client submits unsupported code | Reject cleanly unless the API contract allows open codes |

**Being able to read and preserve** a value does not grant permission to **make business decisions on misunderstood data**. For payments, authorization, sensitive retention, or account locking, an unrecognized status should fail safely.

## 5. Java Model That Preserves Unrecognized Values

You can use a Java 17 sealed interface to separate known enums from valid unrecognized values:

```java
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

sealed interface ObservedShipmentStatus
    permits ShipmentStatus, UnrecognizedShipmentStatus {
    String code();
}

enum ShipmentStatus implements ObservedShipmentStatus {
    CREATED("created"),
    IN_TRANSIT("in_transit"),
    DELIVERED("delivered"),
    CANCELLED("cancelled");

    private final String code;

    ShipmentStatus(String code) {
        this.code = code;
    }

    @Override public String code() {
        return code;
    }
}

record UnrecognizedShipmentStatus(String code)
    implements ObservedShipmentStatus {

    UnrecognizedShipmentStatus {
        Objects.requireNonNull(code, "status code");
        if (code.isBlank()) {
            throw new IllegalArgumentException("blank status code");
        }
    }
}

final class ShipmentStatusCodec {
    private ShipmentStatusCodec() {}

    private static final Map<String, ShipmentStatus> KNOWN =
        Arrays.stream(ShipmentStatus.values()).collect(
            Collectors.toUnmodifiableMap(
                ShipmentStatus::code, Function.identity()));

    static ObservedShipmentStatus readRequired(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("missing or blank status code");
        }

        ShipmentStatus known = KNOWN.get(raw);
        return known != null ? known : new UnrecognizedShipmentStatus(raw);
    }

    // Preserves observed code; never use to invent new status decisions.
    static String writeObserved(ObservedShipmentStatus status) {
        return Objects.requireNonNull(status, "status").code();
    }

    // When the system actively chooses a new status,
    // accept only enum constants this version truly understands.
    static String writeNewDecision(ShipmentStatus status) {
        return Objects.requireNonNull(status, "status").code();
    }

    static boolean mayRefund(ObservedShipmentStatus status) {
        return status == ShipmentStatus.CANCELLED;
    }
}
```

Example:

```java
ObservedShipmentStatus known =
    ShipmentStatusCodec.readRequired("in_transit");
ObservedShipmentStatus future =
    ShipmentStatusCodec.readRequired("returning");

System.out.println(known == ShipmentStatus.IN_TRANSIT); // true
System.out.println(future instanceof UnrecognizedShipmentStatus); // true
System.out.println(ShipmentStatusCodec.writeObserved(future)); // returning
System.out.println(ShipmentStatusCodec.mayRefund(future)); // false
```

This pattern handles **syntactically valid unknown codes**. Before calling the codec, the decoding layer must verify string type, maximum length, character set, and field presence; `null` or a nested document in the status field must be handled separately.

There are two write paths with distinct intents: `writeObserved` preserves values read from storage, whereas `writeNewDecision` lets the current Java version originate only codes it understands. Never turn unknown-preservation into allowing clients to inject arbitrary codes.

### 5.1. Why a Single `UNKNOWN` Constant Is Usually Not Enough

A common shortcut:

```java
enum ShipmentStatus {
    CREATED, IN_TRANSIT, DELIVERED, CANCELLED, UNKNOWN
}

static ShipmentStatus parse(String raw) {
    try {
        return ShipmentStatus.valueOf(raw);
    } catch (IllegalArgumentException ex) {
        return ShipmentStatus.UNKNOWN;
    }
}
```

This both relies on Java constant names and destroys the original string. If a document holds `returning`, an older service reads it as `UNKNOWN` and may save the entire document back with `status_code = "UNKNOWN"`. Once a newer service supporting `returning` is deployed, the real value has already been lost.

An "Unknown" label is fine in UI displays or report summaries, **provided the original raw value is preserved** in the model or source record. Additionally, the snippet above fails to separate `null`, missing fields, and wrong types.

### 5.2. Never Grant Permissions by Negating a Single Status

Dangerous example:

```java
// Broken once a new "pending_review" status is introduced:
boolean canSignIn = !"suspended".equals(rawAccountStatus);
```

If a newer version produces `pending_review`, old code allows sign-in even though policy never approved it. For sensitive actions, **explicitly list allowed statuses**:

```java
boolean canSignIn = "active".equals(rawAccountStatus);
```

This illustrates a single status check; real policies require additional checks as well. The principle is that an unknown status must never be permitted merely because it differs from a denied code.

## 6. Decoding at JSON, BSON, Driver, and Event Boundaries

Data can arrive from HTTP JSON, Kafka/event streams, MongoDB documents, Redis Hashes, Cassandra rows, or Neo4j records:

```mermaid
flowchart LR
    J[JSON / HTTP] --> D[Validate presence, type, format]
    E[Events] --> D
    B[(NoSQL storage)] --> D
    D --> K[Known enum]
    D --> U[Unrecognized + raw code]
    D --> X[Missing / null / malformed]
    K --> P[Business policy]
    U --> P
    X --> V[Migration or validation error]
    P --> W[Display or safe operation]
```

The decoding layer should validate in order:

1. Is the field present, accounting for legacy data rules?
2. Is explicit `null` allowed?
3. Is the physical type a string (or specified wire type)?
4. Does the code exceed max length or violate syntax rules?
5. If syntactically valid, is the code recognized by this version?
6. Apply the use-case policy for known or unknown results.

Some Jackson enum deserialization settings turn unknown values into `null` or a default constant, which **does not preserve the original code on round-trip**. For forward compatibility, bind to a DTO containing the raw string or use a custom deserializer that captures the raw string before invoking your codec.

DTO example separating wire data from domain:

```java
record ShipmentWireDto(
    String shipmentId, String statusCode, long version) {}

record ShipmentView(
    String shipmentId,
    ObservedShipmentStatus status,
    long version) {}

final class ShipmentMapper {
    static ShipmentView toView(ShipmentWireDto dto) {
        return new ShipmentView(
            dto.shipmentId(),
            ShipmentStatusCodec.readRequired(dto.statusCode()),
            dto.version());
    }
}
```

A record with a plain `String` field alone cannot distinguish omitted JSON fields from explicit JSON `null` if deserialization collapses both. If the contract requires distinguishing them, preserve presence at the JSON boundary before creating the record.

In event consumers, an unrecognized code may be ignored functionally if the event does not require status for its action, while still preserving/recording it per contract. If the consumer uses status to debit funds, grant permissions, or delete data, it must fail cleanly or route to exception handling when it encounters an unknown code.

## 7. Representing Codes Across NoSQL Systems

| Store | Basic Representation | What to Verify |
| --- | --- | --- |
| **MongoDB** | BSON string field `status_code` | Query indexes, legacy document schemas, full replacements overwriting unknown codes |
| **Redis** | String, Hash field, or JSON payload with stable code | Multi-version cache, TTL/eviction, freshness relative to source of truth |
| **Cassandra** | `text` column with schema matching partition/clustering | Queries aligned with partition; new codes do not break Java mapping |
| **Neo4j** | String property such as `s.status_code` | Property indexes, filter predicates, preserving property during unrelated updates |

### 7.1. MongoDB and the Risk of Document Overwrites

Example document (illustrative JSON):

```json
{
  "_id": "shipment-101",
  "status_code": "returning",
  "version": 8,
  "note": "Customer requested afternoon delivery"
}
```

If an older Java service does not recognize `returning` and only needs to edit `note`, update only that specific field:

```javascript
db.shipments.updateOne(
  { _id: "shipment-101", version: 8 },
  {
    $set: { note: "Rescheduled delivery" },
    $inc: { version: 1 }
  }
);
```

Check `matchedCount` to detect conflicts. This illustrates a version-conditional single-document update and **does not automatically provide multi-document transactions**.

If queries frequently filter by status, evaluate an index based on real query patterns:

```javascript
db.shipments.createIndex({ status_code: 1, updated_at: -1 });

db.shipments.find({ status_code: "in_transit" })
  .sort({ updated_at: -1 })
  .limit(20);
```

Enum fields typically have low cardinality, so a standalone index on status may have poor selectivity; check plans with `explain` on representative data. Never use localized display labels like `"In transit"` as filter keys.

### 7.2. Redis: Cache Misses Differ from `UNKNOWN` Status

Redis may hold payloads written by a newer Java version while older readers are still running. Readers must preserve raw codes and apply safe display policies. However, **cache misses, expired TTLs, and key evictions** reflect replica availability—completely distinct from reading an unrecognized status code.

If cache keys embed status values (such as `shipments:in_transit`), new codes may affect key sets and invalidation patterns. If cached schemas cannot be read safely by older versions, consider versioned keys/payloads and bounded TTLs.

Never rely on an eventually updated cache alone for payment or inventory operations requiring authoritative current status.

### 7.3. Cassandra: `text` Codes Do Not Replace Partition Keys

Example event history table:

```sql
CREATE TABLE shipment_events_by_id (
    shipment_id text,
    occurred_at timestamp,
    event_id uuid,
    status_code text,
    PRIMARY KEY ((shipment_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Here queries are designed around `shipment_id` and time. `status_code` is a regular column. Do not expect `WHERE status_code = 'returning'` across all records to perform well without a dedicated read model. Making status the partition key just because it is an enum can create huge/hot partitions and couple data distribution directly to catalog changes.

The Java driver reads a `text` column containing a new code without issue; exceptions usually happen at mapping time (e.g., `Enum.valueOf`) and must be handled there.

### 7.4. Neo4j: Enum as a Property When It Is an Attribute

Example:

```cypher
CREATE (s:Shipment {
  id: 'shipment-101',
  status_code: 'returning'
});
```

If `status_code` is used frequently as a starting filter, evaluate a property index:

```cypher
CREATE INDEX shipment_status IF NOT EXISTS
FOR (s:Shipment) ON (s.status_code);
```



## 8. Preserving Unknown Codes During Data Updates

Common failure sequence during multi-version rollouts:

1. Newer Service B writes `status_code = 'returning'` to a record.
2. Older Service A does not know the code and maps it to `UNKNOWN`.
3. Service A only wants to edit `note`, yet serializes and replaces the entire document.
4. Service A writes `status_code = 'unknown'`, erasing the original string.
5. When B reads the record back, the true `returning` code is gone.

Combine these safeguards:

- Keep raw codes in read models, such as `UnrecognizedShipmentStatus("returning")`.
- Update only the specific fields changed by the operation rather than replacing entire entities.
- Use optimistic concurrency with version fields or conditional filters to reduce lost updates.
- Enforce write authorization: older services must not invent or alter statuses they do not understand.
- Test round-trips and real updates through each store's adapter.

Codec check example:

```java
ObservedShipmentStatus state =
    ShipmentStatusCodec.readRequired("returning");

String savedCode = ShipmentStatusCodec.writeObserved(state);
if (!"returning".equals(savedCode)) {
    throw new AssertionError("Lost the original code");
}
```

This test proves only that the codec preserves the code; it does not test the Java drivers or update paths in MongoDB, Redis, Cassandra, or Neo4j. Add integration tests exercising the full read–modify–write path.

**Preserving an unknown code differs from allowing status transitions.** If a user asks to transition from `returning` to `delivered` and the older service does not recognize that transition, reject cleanly or route to a capable version.

### 8.1. Conditional Writes, Transactions, and Timeouts

A use case like "mark delivered and finalize payout" depends on current status. Protect both **business rules** and **concurrent write correctness**. Even an atomic update can break business logic if the initial status condition is misinterpreted.

- The domain model defines allowed state transitions.
- Adapters use conditional updates or transactions matching the invariant's scope.
- Multi-store or multi-service updates require an authoritative source and proper coordination.
- On post-write timeouts where the outcome is unknown, design retries with idempotency keys and reconciliation.

Never handle an unknown status by defaulting it and then executing side-effectful transactions.

## 9. Renaming Codes, Aliases, and Deprecation

Renaming a Java constant from `IN_TRANSIT` to `ON_THE_WAY` does not require changing the stored code. Keeping `code = "in_transit"` when semantics have not changed is the lowest-risk option.

If you genuinely need to change the wire code from `in_transit` to `on_route`, plan compatibility steps:

1. Verify whether both codes share identical semantics.
2. Update consumers to read both old and new codes.
3. Announce when new producers will start emitting the new code.
4. Monitor historical records, caches, replayed events, and un-upgraded clients.
5. Backfill with reconciliation counts if required; retire the old code only once no consumers depend on it.

Aliases must be declared **explicitly**:

```java
static ObservedShipmentStatus readLegacyAware(String raw) {
    if ("on_route".equals(raw)) {
        return ShipmentStatus.IN_TRANSIT;
    }
    return ShipmentStatusCodec.readRequired(raw);
}
```

This is valid only when both codes are confirmed equivalent. Moreover, mapping `on_route` directly to `IN_TRANSIT` may drop the literal string `on_route` on write-back: if round-trips must preserve the original string, keep **both raw code and decoded meaning** or avoid rewriting the status field.

Never reuse a retired code for a different meaning. When producers and consumers deploy independently, reusing the same string with two meanings causes harder-to-trace protocol bugs than introducing a new unrecognized code.

### 9.1. Reader-First Rollout

A typically safe rollout sequence:

1. Inventory all readers: Java services, mobile apps, batch jobs, dashboards, Redis caches, event consumers, reports.
2. Deploy **unknown-tolerant reading that preserves raw codes** across compatible readers.
3. Implement official business logic for the new code; upgrade any consumer whose actions depend on it.
4. Enable producers to emit the new code in a controlled rollout.
5. Monitor unknown rates, mapping errors, blocked operations, and consumer versions.
6. Only after compatibility is verified, migrate/backfill and retire legacy codes if required.

Never assume all readers upgrade simultaneously. Events may be replayed months later; caches linger across deployments; client apps stay on older versions.

## 10. Lookup Codes Across Multiple Stores: Which Is Authoritative?

Suppose authoritative shipment status lives in MongoDB, Redis holds caches, Cassandra records event history, and Neo4j maintains a relationship projection for analytics.

```mermaid
flowchart LR
    A[Java command] --> S[(Authoritative store)]
    S --> O[Outbox / change event]
    O --> R[(Redis cache)]
    O --> H[(Cassandra history)]
    O --> G[(Neo4j projection)]
    R --> Q[Read application]
    H --> Q
    G --> Q
```

This is **one architectural option**—not every system needs all four stores. When using replicas and projections, determine:

- When Redis and the primary store disagree, which source decides authoritative state?
- When an event carrying a new code reaches an older reader, should the reader skip it, store the raw code, or halt processing?
- If a consumer temporarily skips unrecognized events, is replay/rebuild supported after upgrade?
- How are duplicate, delayed, or out-of-order events handled so older states never overwrite newer states?
- What version, sequence, or conditional write protects consistency?

**Unknown codes** and **stale data** are distinct issues. A cache may hold a known but outdated code, whereas a newly written record may hold an unknown yet current valid code. Never rely solely on an asynchronous cache to authorize refunds or access checks when business rules require authoritative state.

For dynamic catalogs, provide distribution, refresh, versioning, TTL, and invalidation mechanisms. Not finding a code in a catalog cache does not prove the code is absent from the authoritative source.

## 11. Unknown Codes in Security and Sensitive Business Logic

A common anti-pattern is negation: "If status is not suspended, allow login." Once `pending_review` is introduced, users may gain unintended access.

Write explicit allow policies with an indeterminate branch:

```java
enum AccessDecision {
    ALLOW, DENY, INDETERMINATE
}

static AccessDecision decideLogin(String rawStatus) {
    if ("active".equals(rawStatus)) {
        return AccessDecision.ALLOW;
    }
    if ("suspended".equals(rawStatus)
            || "closed".equals(rawStatus)) {
        return AccessDecision.DENY;
    }
    return AccessDecision.INDETERMINATE;
}
```

This shows a single status check, not a complete login policy. In fail-closed systems, `INDETERMINATE` must never become `ALLOW`, though it can be logged and monitored to highlight readers that do not yet recognize new codes.

Apply the same rule to payments, refunds, sensitive data classification, authentication methods, retention, and deletion rules. **You may continue displaying unknown data** while **blocking actions until the status is understood**.

## 12. Common Data Representation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Storing `Enum.ordinal()` | Reordering or inserting constants corrupts numeric codes | Store stable codes independent of enum order |
| Relying on unmanaged `Enum.name()` | Refactoring Java names breaks stored data compatibility | Declare explicit `code()` |
| Calling `valueOf` directly on external data | New codes crash readers | Decoder with known/unrecognized/malformed branches |
| Converting unknown codes to `UNKNOWN` and saving back | Destroys original code | Preserve raw code; use partial updates |
| Treating missing/null/malformed as unknown | Masks schema bugs and migrations | Separate presence, null, type, and unknown |
| Picking a default status to avoid errors | Can trigger wrong business actions | Apply use-case policies; fail closed when needed |
| Storing localized UI labels as keys | Copy edits corrupt data references | Use stable codes; keep display labels separate |
| Making every catalog a Java enum | Requires code deploys whenever admins add entries | Use dynamic catalogs with an authoritative source |
| Treating every code as an unvalidated free string | Cannot validate semantics; fragmented data | Enforce contracts and code governance |
| Putting raw unknown codes in metric tags | High cardinality and potential data leaks | Group unknown metrics; log under strict controls |

Never use `ordinal()` for workflow ordering—e.g., assuming "DELIVERED follows IN_TRANSIT, so any later constant is complete." Workflows are **branching state machines**, not monotonic lists. Upon encountering an unknown code, valid transitions cannot be guessed from enum position.

## 13. Observing Unrecognized Codes in Production

A tolerant reader should not ignore unknown codes silently. Track:

- Counts and rates of `known`, `unrecognized`, `missing`, `null`, and `malformed` values by **catalog type**.
- Business actions blocked due to unrecognized statuses.
- Writer and reader versions correlated with when new codes appear.
- Update conflicts or attempts to overwrite unknown statuses.
- Deserialization errors and reconciliation results against the authoritative store.

Avoid putting arbitrary unknown codes, `shipmentId`, or `customerId` into metric labels, as cardinality can grow unboundedly. For investigation, log raw codes with length limits, access controls, sampling, and PII redaction. Primary dashboards should aggregate across bounded outcome categories.

If unrecognized counts spike right after enabling a new code, verify the rollout plan. If unexpected codes appear outside planned changes, investigate ingest sources, schema drift, serializer bugs, or out-of-band data edits.

## 14. Testing Codecs and Multi-Version Services

Unit tests validate codecs, yet cannot prove NoSQL adapters preserve codes end-to-end. Add integration tests and mixed-version tests where old consumers read data written by new producers:

| Scenario | Input | What to Verify |
| --- | --- | --- |
| Known | `in_transit` | Maps to `ShipmentStatus.IN_TRANSIT` |
| Valid unknown | `returning` | Preserves raw code |
| Round-trip | Read and re-serialize `returning` | Original string unchanged |
| Missing | Field omitted | Handled per contract; no fabricated default status |
| Null | Field is null | Handled explicitly as null |
| Malformed | Number or object instead of string | Fails with validation/schema error |
| Empty string | `""` | Rejected per code rules |
| Partial update | Edit note on a `returning` record | Raw code remains untouched |
| Concurrent writes | Old reader and new writer update together | No unintended lost updates |
| Sensitive action | Refund attempt on unknown status | Blocked safely |
| Replay & projection | Event with new code reaches old consumer | No data corruption; recovery path exists |

Java example:

```java
final class StatusCodecChecks {
    public static void main(String[] args) {
        assert ShipmentStatusCodec.readRequired("created")
            == ShipmentStatus.CREATED;

        ObservedShipmentStatus future =
            ShipmentStatusCodec.readRequired("returning");

        assert future instanceof UnrecognizedShipmentStatus;
        assert "returning".equals(
            ShipmentStatusCodec.writeObserved(future));

        assert !ShipmentStatusCodec.mayRefund(future);

        boolean failed = false;
        try {
            ShipmentStatusCodec.readRequired("");
        } catch (IllegalArgumentException ex) {
            failed = true;
        }
        assert failed;
    }
}
```

Java `assert` statements require enabling assertions with `-ea`. In real projects, use JUnit or an equivalent test framework so checks never depend on JVM flags.

### 14.1. Testing Old Readers Against New Data

1. Newer version B writes `returning` to a test store.
2. Older version A reads it and displays a neutral label without crashing.
3. A is asked to edit the note and save changes.
4. B reads back and confirms status is still `returning`.
5. A receives a refund or status-transition request and rejects it safely.
6. Also send the data through Redis cache, Cassandra events, and Neo4j projections; verify the raw code is preserved or recoverable.

This test is essential because unit suites for A and B can both pass independently while failures emerge only when A updates records created by B.

## 15. Practice Lab: Adding Return Statuses

A Java system already uses these codes:

```text
created
in_transit
delivered
cancelled
```

Now `return_requested` and `returning` are added. Older services remain active; MongoDB holds authoritative status, Redis caches views, Cassandra stores events, and Neo4j maintains a relationship projection.

Complete these steps:

1. Write an enum with explicit codes and a reader with an unknown branch preserving raw codes.
2. Specify responses for known codes, unknown codes, missing fields, null, and wrong types.
3. Define UI, note-editing, refund, and status-transition policies when encountering `returning`.
4. Propose a reader/writer rollout order, unknown monitoring, and rollback plan.
5. Create integration tests for BSON containing new codes, independent field updates, and old consumers handling new events.
6. Analyze the risks of simultaneously renaming `in_transit` to `on_route`.

**Self-assessment criteria:** your solution must identify which codes are stable, where authority resides, how data is preserved, and where actions must be blocked because the running version does not yet understand the status.

## 16. Pre-Release Checklist

Before shipping lookup codes into storage designs, verify:

1. Codes are stable, independent of enum names, `ordinal`, and display labels.
2. Each catalog is classified as either a closed enum or authoritative dynamic data.
3. Readers distinguish known, unknown, missing, null, and malformed per contract.
4. Valid unknown codes are preserved, including through read–modify–write cycles.
5. Sensitive business logic never grants permissions from unrecognized codes.
6. Indexes and partitions are designed around actual query patterns.
7. Readers roll out before producers emit new codes; aliases and migrations are controlled.
8. Tests cover round-trips, partial updates, concurrency, and mixed versions.
9. Unknown metrics, bounded logs, and alerting are in place.
10. Across multiple stores, the authoritative source, cache/projection staleness, and resync paths are defined.

**Closing principle:** an enum is how Java expresses values **the current version understands**, whereas durable data can carry values **the current version does not yet understand**. Sound design preserves information, surfaces anomalies, and prevents wrong business decisions as systems continue evolving.
