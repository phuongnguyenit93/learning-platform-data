# Validating Input Data and Enforcing Invariants Before Calling Data Stores

## 1. Why Must Validation Start Before Any NoSQL Call?

In a Java service, data from HTTP requests, message queues, scheduled jobs, or other services can flow straight into MongoDB, Redis, Cassandra, or Neo4j. If you check only whether the driver accepts the write, the application can still persist data that is **technically well-typed yet violates business rules**: negative order quantities, blank product codes, orders transitioning from `CANCELLED` back to `PAID`, event timestamps with wrong time zones, or graph relationships linking two different tenants.

The **Data Representation** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module examines how Java works with document, key-value, wide-column, and graph NoSQL systems. When designing reads/writes across MongoDB, Redis, Cassandra, and Neo4j, validate inputs right at the application boundary—**before** building BSON documents, Redis keys/values, CQL bound statements, or Cypher parameters. At the same time, invariants involving mutable state must be enforced again using atomic operations or constraints at the authoritative store.

Learning objectives for this lesson:

- Separate **input structural validation**, **representation canonicalization**, **business invariants**, and **database concurrency constraints**.
- Build a `request → validated command → domain operation → repository → driver` pipeline with clear errors and zero invalid writes.
- Understand how `null`, numbers, money, time, IDs, collections, and untrusted inputs behave across all four NoSQL families.
- Use primitives such as MongoDB conditional updates/unique indexes, atomic Redis scripts, Cassandra conditional writes, and Neo4j constraints to protect invariants against race conditions.
- Test malicious payloads, type mismatches, duplicate requests, cross-tenant access, and concurrent requests.

> **Core principle:** Validate early to return clear errors and avoid wasted database calls; **early validation never replaces store-level atomicity and constraints** when multiple requests write concurrently.

## 2. Five Layers of Responsibility to Separate

| Layer | Key Question | Example for an Inventory Reservation Command |
|---|---|---|
| **Decoding and structural checks** (shape/type) | Does the payload have the right types, required fields, and bounded size? | `quantity` must be a JSON integer; `sku` is a string; body stays under API size limits |
| **Representation canonicalization** | Do equivalent values map to one consistent representation? | `sku` follows published format; UTC timestamps; uppercase currency codes if contract allows |
| **Value and cross-field validation** | Is each field valid and consistent with related fields? | `1 <= quantity <= 20`; `startAt < endAt`; no conflicting fields |
| **Business invariants and authorization** | Is the command allowed in the current state? | Authenticated tenant may place orders; stock cannot go negative; valid order state transitions |
| **Write-time constraints** | If two commands execute concurrently, does the state stay valid? | Conditional stock decrement `available >= quantity`; idempotency keys and unique constraints |

These layers complement rather than replace one another. For instance, Bean Validation can reject `quantity = -2`, yet between the moment the app reads `available = 5` and updates stock, another request may already have reserved 4 units. To guarantee you never oversell, the decrement itself must enforce an **atomic condition where inventory is owned**.

~~~mermaid
flowchart TD
    I["HTTP / message / batch: untrusted input"]
    D["Decode and enforce size limits"]
    V["Validation: types, ranges, formats, cross-field rules"]
    C["Canonicalize per API contract"]
    A["Authorization + immutable domain command"]
    S["Enforce business rules"]
    R["Repository: parameterized driver call"]
    G["Database: write conditions, uniqueness, transactions"]
    O["Outcome: success or mapped error"]
    I --> D --> V --> C --> A --> S --> R --> G --> O
    V -.->|"Invalid input"| O
    A -.->|"Unauthorized"| O
    G -.->|"Conflict / duplicate / timeout"| O
~~~

**Note:** the diagram shows logical evaluation order. Checks do not all require separate database queries prior to writes. For invariants depending on latest mutable state, embed the condition directly inside the update filter or transaction; a separate "pre-check" query only provides early user feedback or UI hints.

## 3. Define the Data Contract at the System Boundary

### 3.1. Never Trust Data Just Because It Deserialized

Jackson, JSON-B, or a web framework can deserialize JSON into Java objects, yet deserialization verifies only basic syntax and types. Issues can still slip through:

- Missing required fields; wrapper `Integer` receives `null`; primitive `int` silently masks missing data with defaults.
- Default configurations may coerce `"5"` into `5`, truncate decimals to integers, or ignore unknown properties. **Coercion** must be an explicit API contract choice, never an accidental default.
- Client-supplied `role`, `tenantId`, or `status` fields mapped straight onto database entities create **mass assignment** vulnerabilities.
- JSON payloads with huge arrays, deep nesting, or massive strings can exhaust memory before business validation runs.

Enforce body size, nesting depth, and array element limits at the ingress layer; for strict JSON contracts, explicitly configure unknown-property handling, coercion, and required fields. Use operation-specific DTOs—**never bind HTTP requests directly onto database entities or documents**.

For example, a reservation endpoint receives:

~~~json
{
  "sku": "SKU-A123",
  "quantity": 3,
  "requestId": "de9f3c18-8421-4a21-99d5-bc4d196b708a"
}
~~~

`tenantId`, ordering permissions, and caller identity come from the **server-side authentication context**, never from client-supplied request bodies. Similarly, `createdAt`, `version`, and initial status are typically server-controlled.

### 3.2. Define Handling for Missing, Empty, Null, and Default Values

| Input | Differing Possible Meanings | Rule to Publish |
|---|---|---|
| Field omitted | Client did not send the field | Reject if required; in PATCH may mean "no change" |
| `null` | Explicitly clearing value or absent data | Permit only on nullable fields; distinguish null from omitted in PATCH |
| `""` | Empty string | Likely invalid for IDs, yet valid for optional notes |
| `0` | Real numeric zero | Never replace with a default when zero has business meaning |
| `[]` | Empty list | May be valid; distinct from an omitted list |
| Extra fields | Newer schema version or client bug | Explicitly reject, ignore intentionally, or support controlled extensions |

For example, when updating a profile, omitting `displayName` may mean "keep existing," while `displayName: null` means "clear." A single DTO with `String displayName` collapses both into `null`. When the contract distinguishes them, use a presence wrapper, JSON Patch, or dedicated commands.

### 3.3. Canonicalization Must Follow Rules and Preserve Identity

Canonicalization does not mean "blindly trim and lowercase every string." Specify clearly:

- **Server-issued IDs:** generally do not auto-correct, because altering characters could target a different entity; reject malformed inputs.
- **Business codes:** may require uppercase or canonical formatting; if variants are accepted, canonicalize **before** checking uniqueness.
- **Display names:** valid Unicode; trim/normalize only per product rules while preserving user intent.
- **Passwords, tokens, signatures, idempotency keys:** never trim or lowercase automatically; preserve exact bytes/strings per protocol.
- **Emails / domains:** never apply arbitrary lowercasing or Unicode transforms across the entire value without an explicit identity contract.

If an application accepts `sku = " sku-a123 "` and normalizes it to `SKU-A123`, duplicate checks must use the **exact same canonical value across all write paths**. If Service A writes canonical forms while Service B writes raw strings, unique indexes may fail to prevent business duplicates.

## 4. Choose Proper Representations Before Serialization

| Data Category | In Java | In NoSQL Storage | Common Mistakes to Avoid |
|---|---|---|---|
| Money / exact decimals | `BigDecimal` with business-defined scale and precision | MongoDB `Decimal128`; Cassandra `decimal`; Redis decimal string or minor-unit integer per contract; Neo4j minor-unit integer or contracted string | Using `double` for money, losing precision; unchecked conversions |
| Integer quantities | `int`/`long` with explicit bounds | BSON `int32`/`int64`; CQL `int`/`bigint`; Redis integer string; Neo4j integer | Overflow, negative values, or exceeding business bounds |
| Absolute instants | `Instant` or unit-explicit epoch | BSON Date, CQL timestamp, Redis ISO-8601/epoch per contract, Neo4j temporal type | Mixing local time, time zones, and instants; confusing seconds and milliseconds |
| IDs | `UUID` or formatted value object | BSON UUID/string, CQL `uuid`, Redis key, constrained Neo4j property | Guessing ID type from appearance; allowing malformed keys |
| Finite statuses | Enum / domain type | Stable strings or codes with compatibility policy | Accepting disallowed statuses; renaming enums and breaking old records |
| Collections | Size- and count-bounded collections | Document arrays, Redis Sets/Lists, Cassandra collections, or Neo4j relationships | Unbounded arrays/collections, oversized JSON, full-collection scans |
| Sensitive values | Dedicated types with access controls | Store-appropriate encryption/restrictions, redacted logs and projections | Writing plaintext outside contract, logging full inputs |

**MongoDB:** BSON distinguishes multiple numeric and temporal types; control mappings explicitly. For instance, `BigDecimal` must not silently become `double` when exact currency is needed. BSON Date has millisecond resolution; if inputs carry nanoseconds, decide explicitly how to round/truncate or preserve extra metadata.

**Redis:** key-value storage provides no automatic business schema for most payloads. Strings `"001"`, `"1"`, and `"true"` cannot be treated as equivalent without a parser contract. Redis integer commands require valid integer-formatted values; you cannot call `INCR` directly on a JSON string.

**Cassandra:** CQL types form a technical boundary, not complete invariant enforcement. An events table may accept a well-typed timestamp fifty years in the future. Time-derived partition keys must use identical computation rules across writers and readers.

**Neo4j:** properties, labels, and relationships carry graph semantics. Verify that relationship endpoints belong to the same tenant and match expected direction, node labels, and states before linking. Uniqueness constraints enforce identity; they do not enforce authorization or arbitrary path rules.

## 5. Designing DTO → Immutable Command in Java

Let us build an inventory reservation API. The request carries untrusted client input; after validation, the command carries verified context for services and repositories. Example in Java 17 using `record` (rules shown illustrate a hypothetical system):

~~~java
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

// JSON payload. Integer (instead of int) detects missing/null.
record ReserveRequest(String sku, Integer quantity, String requestId) {}

// Validated values constructed by the server.
record ReserveCommand(
        String tenantId,
        String sku,
        int quantity,
        UUID requestId
) {
    ReserveCommand {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(requestId, "requestId");
        // Protect invariants even if other code constructs the command directly.
        if (!tenantId.matches("TENANT-[A-Z0-9]{3,20}")
                || !sku.matches("SKU-[A-Z0-9]{3,16}")) {
            throw new IllegalArgumentException("invalid domain identity");
        }
        if (quantity < 1 || quantity > 20) {
            throw new IllegalArgumentException("quantity out of range");
        }
    }
}

final class ReserveValidator {
    private static final Pattern SKU =
            Pattern.compile("SKU-[A-Z0-9]{3,16}");
    private static final Pattern TENANT =
            Pattern.compile("TENANT-[A-Z0-9]{3,20}");

    private ReserveValidator() {}

    static ReserveCommand validate(
            ReserveRequest input,
            String authenticatedTenantId
    ) {
        if (input == null) {
            throw new IllegalArgumentException("body is required");
        }
        // Tenant comes from authenticated identity, NOT from request body.
        if (authenticatedTenantId == null
                || !TENANT.matcher(authenticatedTenantId).matches()) {
            throw new IllegalArgumentException("invalid tenant context");
        }
        if (input.sku() == null || !SKU.matcher(input.sku()).matches()) {
            throw new IllegalArgumentException("invalid sku");
        }
        if (input.quantity() == null
                || input.quantity() < 1
                || input.quantity() > 20) {
            throw new IllegalArgumentException("quantity must be 1..20");
        }

        UUID requestId;
        try {
            requestId = UUID.fromString(
                    Objects.requireNonNull(input.requestId())
            );
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new IllegalArgumentException("invalid requestId", ex);
        }

        return new ReserveCommand(
                authenticatedTenantId,
                input.sku(),
                input.quantity(),
                requestId
        );
    }
}
~~~

Key properties:

1. **Validation completes before invoking the repository.** If `sku` is missing or `quantity` is invalid, no database command is built.
2. **Server-determined values are separated.** `ReserveRequest` has no `tenantId` field, because clients cannot choose or spoof their tenant.
3. **`ReserveCommand` is immutable per API contract.** Its compact constructor continues enforcing identity formats and quantity bounds even if created directly elsewhere; repositories can trust basic types and bounds, while never assuming database state still matches validation time.
4. **Use concrete types:** parsed `UUID`, bounded `int`. Avoid passing raw `Map<String,Object>` all the way to drivers with scattered checks.
5. **The contract does not silently normalize IDs.** Only `SKU-A123` is valid; `sku-a123` is rejected. If lowercase must be accepted, apply one uniform canonicalization rule before subsequent checks.

In production APIs, return structured error objects with error/field codes instead of raw stack traces. `IllegalArgumentException` here aids clarity; swap in a domain `ValidationException` or `Either/Result` type. Never leak internal driver exception details in responses.

### 5.1. Cross-Field Validation

For a promotion-creation command:

~~~text
promotion:
  startAt: 2026-11-29T00:00:00Z
  endAt:   2026-12-05T00:00:00Z
  discountPercent: 20
  status: DRAFT
~~~

Local constraints include `startAt < endAt`, discount percentage within business limits, and initial status equal to `DRAFT`. However, for a rule like **"one product cannot have two overlapping active promotions,"** querying first and inserting afterward is vulnerable to races. Enforce ownership, appropriate locking/transactions/serialization, and handle conflicts at commit time. Never rely on a Bean Validation database lookup as an absolute guarantee against overlapping intervals.

### 5.2. Size and Count Limits

Enforce both **character length** and **wire/storage byte size**. Under Unicode, Java `char` counts, Unicode code points, and UTF-8 byte lengths differ. A 200-character UI limit does not equal 200 bytes in a Redis key or JSON payload.

Example when the contract specifies **at most 256 UTF-8 bytes**:

~~~java
import java.nio.charset.StandardCharsets;

static void validateKey(String value) {
    if (value == null
            || value.isEmpty()
            || value.getBytes(StandardCharsets.UTF_8).length > 256) {
        throw new IllegalArgumentException("invalid key size");
    }
}
~~~

If counting code points or array elements, define and check those bounds separately. Avoid arbitrarily slicing strings by byte count, which can corrupt UTF-8 sequences or alter identifiers. Enforce overall request size limits at the HTTP/message ingress layer before parsers allocate large memory buffers.

## 6. Enforcing Invariants Under Concurrent Writes: MongoDB

### 6.1. "Checked Enough Stock" Can Still Oversell

Suppose stock has `available = 5`. Two concurrent requests each want to reserve `4` units:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as MongoDB inventory
    A->>DB: Read available = 5
    B->>DB: Read available = 5
    A->>A: 5 >= 4, valid
    B->>B: 5 >= 4, valid
    A->>DB: Subtract 4
    B->>DB: Subtract 4
    Note over DB: Without an atomic conditional write,<br/>available >= 0 invariant can break
~~~

Therefore, checking `quantity` in `1..20` is input validation, while `available >= quantity` must sit inside the MongoDB update filter.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.inc;

public final class InventoryRepository {
    private final MongoCollection<Document> inventory;

    public InventoryRepository(MongoCollection<Document> inventory) {
        this.inventory = inventory;
    }

    public boolean reserve(ReserveCommand cmd) {
        UpdateResult result = inventory.updateOne(
                and(eq("tenantId", cmd.tenantId()),
                    eq("sku", cmd.sku()),
                    gte("available", cmd.quantity())),
                inc("available", -cmd.quantity())
        );
        return result.getModifiedCount() == 1;
    }
}
~~~

Assuming the collection has a **unique index on `(tenantId, sku)`**, each SKU has exactly one inventory document per tenant. `updateOne` on a single document with a predicate and `$inc` is document-atomic; two competing requests cannot both decrement from an insufficient balance. When `modifiedCount = 0`, the application must distinguish out-of-stock, non-existent SKU, or conflict per contract; a follow-up query can help classify the failure, yet must never serve as the safety guard for the write itself.

**Unresolved issue:** if the same request is retried after a timeout, it could decrement stock a **second time**. `requestId` in `ReserveCommand` is not yet used above; it provides idempotency only when **durably persisted and checked** via unique constraints and business state within an atomic unit/transaction.

Full workflow when preventing double-reservation:

1. Key by `(tenantId, requestId)` and store a request fingerprint; identical ID with a different payload must raise a conflict.
2. Within a **multi-document MongoDB transaction**, insert the reservation/idempotency record (backed by a unique index) and conditionally decrement inventory; commit only if both succeed.
3. If inventory condition fails, do not record the reservation as succeeded.
4. On duplicate key or uncertain commit outcomes, look up the persisted reservation state by request ID and return the confirmed outcome. Retry transactions using driver-supported transient-error rules, keeping external side effects out of transaction callbacks.

If everything fits in one document, you can store bounded idempotency state inside that document and update atomically, watching array growth and document size limits. No single pattern fits every data model.

### 6.2. Database Schema Validation and Indexes

MongoDB supports collection validation with `$jsonSchema` and unique indexes. Illustrative configuration for inventory:

~~~javascript
db.runCommand({
  collMod: "inventory",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tenantId", "sku", "available"],
      properties: {
        tenantId: { bsonType: "string" },
        sku: { bsonType: "string" },
        available: { bsonType: ["int", "long"], minimum: 0 }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

db.inventory.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true }
);
~~~

This configures **an existing collection**; real deployments must audit/migrate legacy records and roll out validators/indexes safely. Database validation stops stray writers from persisting malformed types, and unique indexes prevent key duplicates. Neither enforces order state transitions, authorization, or payload mismatches on duplicate commands.

### 6.3. Optimistic Concurrency for State Transitions

For status updates, enforce **valid transitions** rather than letting clients assign arbitrary strings:

~~~javascript
db.orders.updateOne(
  {
    _id: "O-108",
    tenantId: "TENANT-ABC",
    status: "PENDING",
    version: 7
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
);
~~~

If zero documents match, either the status/version changed or the order does not exist. Return a conflict or execute an intentional retry based on that result. Never "fix" it by blindly re-reading and overwriting without checking transition validity.

## 7. Redis: Key/Value Validation and Atomic Checks at Write Time

Redis commonly stores caches, counters, sessions, or short-lived state. Because key-value pairs lack DTO-like business schemas, writers must standardize:

- **Key namespaces and versioning:** e.g., `rate:v1:{tenantId}:{userId}`; never interpolate unvalidated IDs that break consistency or collide across namespaces.
- **Value formats:** decimal integers, versioned JSON, or binary; parsers must specify accepted forms.
- **TTL and size bounds:** valid lifetimes, max element counts, payload caps, and handling of keys holding unexpected Redis types.
- **Consistency:** caches can be stale; never base critical business decisions on cached state without a freshness contract.

### 7.1. Separate Check-Then-Write Commands Create Races

Suppose you need to cap a user at `10` requests per window. Pseudocode:

~~~text
count = Redis.GET(key)
if count < 10:
    Redis.INCR(key)
    accept()
~~~

Two requests can both read `9` and both increment to `11`. Input validation passed, yet the "at most 10" invariant breaks due to **check–then–act**.

One atomic approach on a **single Redis server/key** uses a Lua script (illustrative fixed-window limiter only, not a complete anti-abuse system):

~~~lua
-- KEYS[1]: key built from validated IDs
-- ARGV[1]: positive limit, ARGV[2]: TTL in seconds, both validated
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if (not limit) or (not ttl) or limit < 1 or ttl < 1 then
    return redis.error_reply("invalid arguments")
end

local current = tonumber(redis.call("GET", KEYS[1]) or "0")
if not current then
    return redis.error_reply("invalid stored counter")
end
if current >= limit then
    return 0
end

local updated = redis.call("INCR", KEYS[1])
if updated == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return 1
~~~

Lua scripts execute sequentially relative to other commands on the same Redis server, preventing interleaving between check and increment. Keep in mind:

- Lua atomicity is scoped to **Redis execution** and does not span MongoDB or payment systems.
- This script targets simple counters; if other flows modify the key or TTL expires between external calls, keep operational rules consistent.
- In Redis Cluster, multi-key scripts must respect hash-slot routing constraints.
- Rate limits protect load; for financial limits or durable inventory, evaluate persistence/failover guarantees and authoritative sources.

### 7.2. Validating Serialized Payloads and Stale Caches

Suppose a cache stores order JSON:

~~~json
{
  "schemaVersion": 2,
  "orderId": "O-108",
  "status": "PAID",
  "version": 8
}
~~~

On read, validate `schemaVersion`, required fields, and valid enum codes before use. If parsing fails or the version is unsupported, **treat it as a cache miss and reload from the source**; never guess missing fields and return fabricated data. For derived data that may lag, critical decisions must consult the authoritative store or perform version verification.

## 8. Cassandra: CQL Types, Partition Keys, and Scoped Invariants

### 8.1. Validating Data Before Binding CQL

In wide-column stores, schemas tie directly to queries and partition keys. Sensor data example:

~~~sql
CREATE TABLE measurements_by_device_day (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    measured_at timestamp,
    event_id uuid,
    value decimal,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        measured_at, event_id
    )
) WITH CLUSTERING ORDER BY (
    measured_at DESC, event_id DESC
);
~~~

Before calling the Cassandra Java Driver, the service must verify:

1. `tenantId` comes from authenticated identity and access to `deviceId` is authorized.
2. `eventId` has a defined structure and stability so retries do not mint new events.
3. `measuredAt` lies within valid device bounds: neither unreasonably far in the future nor older than retention rules permit.
4. `bucketDay` is **derived** from `measuredAt` consistently in UTC—never accepted arbitrarily from clients. If bucketing by ingest time instead, all writers and readers must share that contract.
5. `value` passes range, scale, precision, and unit checks; reject `NaN`/Infinity from upstream floats when storing `decimal`.
6. Any `payload` has bounded size; never pack millions of events into an unbounded CQL collection.

Java example using `CqlSession` and a prepared statement:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public final class MeasurementRepository {
    private final CqlSession session;
    private final PreparedStatement insert;

    public MeasurementRepository(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
                "INSERT INTO measurements_by_device_day " +
                "(tenant_id, device_id, bucket_day, measured_at, event_id, value) " +
                "VALUES (?, ?, ?, ?, ?, ?)"
        );
    }

    public void append(
            UUID tenantId,
            UUID deviceId,
            Instant measuredAt,
            UUID eventId,
            BigDecimal value
    ) {
        // Business validation should run in the service before this method.
        LocalDate bucketDay =
                measuredAt.atZone(ZoneOffset.UTC).toLocalDate();

        session.execute(insert.bind(
                tenantId, deviceId, bucketDay, measuredAt, eventId, value
        ));
    }
}
~~~

Prepared statements with bound parameters separate CQL syntax from values, preventing literal concatenation injection. **Prepared statements do not validate authorization or full invariants.** Primary-key parameters must not be `null`; check upfront to return clear application errors. Timestamp/bucketing rules must match across all clients writing to the table.

### 8.2. Conditional Writes / LWT and Their Limits

To deduplicate writes sharing the same primary key using `eventId`, Cassandra supports:

~~~sql
INSERT INTO measurements_by_device_day (
  tenant_id, device_id, bucket_day, measured_at, event_id, value
) VALUES (?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` is a conditional write using lightweight transactions (LWT) scoped to the target key with higher write cost; check the `[applied]` flag and handle false outcomes. It prevents duplicates **only within an identical primary key**, not globally across days, tenants, tables, or partitions. If a producer resends the same `eventId` with a different timestamp, you need a separate deduplication strategy.

Never rely on "check via SELECT then INSERT" to enforce uniqueness under concurrent writers: independent `SELECT`s can both observe absence. For invariants spanning partitions, reconsider data ownership or add a coordination mechanism.

## 9. Neo4j: Node, Relationship, and Tenant Invariants

Graph NoSQL introduces another invariant dimension: properties can be properly typed while **relationships are invalid**. For example, a user in Tenant A gets linked to a security group in Tenant B, or a `User` node follows itself when business rules forbid self-loops.

### 9.1. Parameterization and Endpoint Checks

Creating a tenant-scoped relationship:

~~~cypher
MATCH (from:User {tenantId: $tenantId, userId: $fromId})
MATCH (to:User   {tenantId: $tenantId, userId: $toId})
WHERE from.userId <> to.userId
MERGE (from)-[:FOLLOWS]->(to)
~~~

At the service layer, `tenantId` comes from the authentication context, while `fromId`/`toId` are format-validated and authorized. Cypher uses **parameterized queries** for values; never concatenate IDs directly into Cypher strings to avoid injection. If clients can select dynamic labels or relationship types, enforce a strict closed allowlist in code, because structural syntax tokens cannot be parameterized like property values.

`MERGE` expresses match-or-create intent, yet **it does not solve all races, uniqueness, or business invariants automatically**. Evaluate constraints and contention in the actual graph.

### 9.2. Constraints Enforce Only What the Database Can Express

Neo4j Cypher 5 example:

~~~cypher
CREATE CONSTRAINT user_identity_unique IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.userId) IS UNIQUE;
~~~

The constraint prevents two `User` nodes from sharing `(tenantId, userId)` when both properties are present. To require properties to always exist, combine application validation with property-existence constraints available in your Neo4j edition/version. Unique constraints **do not verify** caller permissions, relationship direction, or cycle prohibition; enforce those in business logic and transactions.

### 9.3. Never Populate Sensitive Fields from Request Bodies

Suppose an API receives:

~~~json
{
  "userId": "U-123",
  "role": "ADMIN",
  "tenantId": "TENANT-OTHER"
}
~~~

If the endpoint only allows editing display name, discard or reject `role`/`tenantId` per contract; **never** run `SET u += $body` with an unfiltered request map. Build an explicit property map from the validated command to prevent mass assignment and unauthorized privilege escalation.

## 10. Cross-Store Invariants and the Limits of Pre-Validation

In a system combining MongoDB, Redis, Cassandra, and Neo4j, an order may be written to MongoDB, cached in Redis, projected by customer in Cassandra, and linked as a purchase edge in Neo4j. Suppose a client submits a payment request:

1. Validate amount/currency, order ID, and tenant context.
2. Verify at the authoritative source that the order can still be paid, using conditional writes or a transaction.
3. Persist the paid status and an outbox event within the same authoritative commit unit when reliable event emission is required.
4. Workers update Redis/Cassandra/Neo4j idempotently, with retries, checkpoints, and reconciliation.

You cannot run a `MongoClient` command and expect Redis, Cassandra, and Neo4j to roll back automatically if one target fails. Nor can API-level pre-checks turn asynchronous updates into instant consistency.

| Invariant Type | Example | Appropriate Enforcement |
|---|---|---|
| Format and value bounds | `quantity 1..20`, SKU regex | API/DTO/domain constructors before the driver |
| Identity and authorization | Users only create orders in their tenant | Authentication + authorization at service + tenant-scoped queries |
| Uniqueness | One SKU per tenant; one request ID processed once | Unique index/constraint or authoritative coordinator |
| Concurrent state validity | Transition `PENDING → PAID` only at matching version | Conditional update / transaction at the authoritative store |
| Multi-document dependency | Create reservation and decrement stock together | Transaction when supported by the store and model |
| Derived-data accuracy | One event never increments revenue twice | Idempotent consumers, versions/checkpoints, reconciliation |
| Cross-system workflows | Payment, cache update, and graph update | Authoritative store + outbox/CDC/saga as needed; convergence monitoring |

**Beware TOCTOU (time-of-check to time-of-use):** data can change between checking and writing. Therefore, invariants depending on mutable state must be attached to the **committed mutation operation**, not just checked in an earlier validation method.

## 11. Error Handling That Informs Callers Without Corrupting Data

Distinguish **invalid input**, **rejected business rules**, and **infrastructure failures**:

| Situation | Example | Reference Response / Action |
|---|---|---|
| Malformed payload | Invalid JSON, `quantity` is an object | `400 Bad Request` with field error code |
| Invalid value | `quantity = -1`, end time before start time | `422 Unprocessable Content` or `400` per API contract |
| Unauthorized | Different tenant or disallowed scope | `403` / `404` per chosen information-disclosure policy |
| State conflict | Version changed, order no longer `PENDING` | `409 Conflict` or domain conflict code |
| Duplicate request | `requestId` already processed with identical payload | Return stored result; if payload differs, return conflict |
| Uniqueness violation | Two writers create the same business key | Map to clear conflict error without exposing internal DB details |
| Timeout / unknown commit | Write succeeded yet response was lost | Query by idempotency key / authoritative source before blind retry |
| Database unavailable | Pool exhausted, replica down, partition unreachable | Bounded backoff retries with deadlines; report temporary failure |

These HTTP statuses are **design suggestions**, not universal law. What matters is publishing a consistent API contract. Never log raw payloads containing tokens, passwords, personal data, or secrets in validation logs. Track error codes/fields and correlation IDs; sanitize/bound untrusted data in logs to prevent log injection and log flooding.

## 12. Layered and Concurrency Testing

### 12.1. Minimum Test Matrix

| Test Case | Input / Condition | Expected Behavior |
|---|---|---|
| Missing field | Omitted `quantity` or `sku` | Rejected before repository runs |
| Wrong type | `quantity: "3"` in an API requiring JSON number | Rejected if contract forbids coercion |
| Out of bounds | `quantity = 0`, `quantity = 21` | Rejected; boundaries `1` and `20` accepted |
| Malformed ID | Invalid SKU characters or unparseable UUID | Rejected with stable error code |
| Cross-tenant access | Client passes a different `tenantId` | Body privilege ignored; queries scoped to authenticated tenant |
| Oversized string | `sku`/note exceeds byte/char cap | Rejected early; avoids oversized documents/cache entries |
| Duplicate request | Two requests with same `requestId` | Does not double-decrement stock when idempotency is implemented |
| Concurrent low stock | Stock 5, two requests each reserve 4 | At most one request succeeds |
| Version race | Two updates targeting version 7 | Only valid update succeeds; the other gets conflict |
| Bad Redis cache | Cache contains unknown `schemaVersion` | Discard cache and reload source, if contract allows |
| Cassandra duplicate event | Same `eventId` with differing payload/timestamp | Handled per dedup rules; never assumed identical key if partition changes |
| Invalid Neo4j relationship | Nodes in different tenants or forbidden self-loop | No edge created |

### 12.2. Meaningful Concurrency Tests

For MongoDB inventory, seed `available=5` and execute two concurrent `reserve(quantity=4)` commands with distinct request IDs. Assert the **final invariants**: `available` is non-negative, at most one command commits, and idempotency records match each request. Running only single-threaded tests misses check–then–act races.

For Redis limiters, run concurrent commands on the same key and verify accepted count never exceeds the limit within a clearly defined window; also test restart/failover if durability is required. For Cassandra, test concurrent producers, delayed records, and primary-key uniqueness; for Neo4j, run concurrent node/edge creation to verify constraints and transactions.

Run tests against real database versions and engines—not mocked repositories—because mocks never reproduce race conditions or driver semantics. Still, **validator unit tests** remain valuable for rapidly catching boundary values, nulls, invalid characters, overflows, and invalid field combinations.

### 12.3. Code Review Questions

1. Do all write paths (HTTP, event consumers, jobs, admin tools) pass through the same validation contract or equivalent protection?
2. Which values come from server identity and which come from clients? Are any sensitive fields bound straight onto entities?
3. Could normalization alter identity, cause collisions, or break signatures?
4. Do Java types preserve exact numbers, timestamps, and null-vs-omitted distinctions?
5. Is there any `SELECT/GET → if → UPDATE/SET` pattern protecting an invariant across concurrent requests?
6. Do database indexes, constraints, and transactions match business-key and tenant scopes?
7. Can duplicates, retries, or ambiguous timeouts apply an operation twice?
8. How are mismatched cache/projection versions handled under the contract?
9. Are oversized payloads, unbounded arrays, and unbounded keys blocked before stressing the database?
10. Are validation errors clear to callers and safe for logs?

## 13. Practice Exercises

**Exercise A — Monetary amounts on orders.** A client sends `{"price": 0.1, "currency": "VND"}`, and the server stores it in a Java `double`. What can go wrong?

**Hint:** `double` uses binary floating point, unsuitable for money requiring exactness. Use a representation aligned with the currency's rules (such as integer minor units or `BigDecimal` with defined scale), validate non-negative values and bounds, and never assume VND has the same decimal count as every other currency.

**Exercise B — Overwriting status.** Two requests both read an order in `PENDING`; one requests cancel and the other requests pay. Both pass service-level validation before updating. How do you prevent an illegal state overwrite?

**Hint:** Include the expected status and `version` in the conditional update at the authoritative store; a zero-match signals conflict so the application can decide the next business step.

**Exercise C — Redis rate limiting.** Two requests both read counter `9` and want to increment up to max `10`. Why are separate `GET` and `INCR` calls insufficient?

**Hint:** Race condition. Use an appropriate atomic operation such as a well-designed Lua script/primitive; validate key, limit, and TTL, and define behavior during Redis failover.

**Exercise D — Cassandra duplicates.** A consumer re-receives an event with the same `eventId`, yet computes `bucketDay` from the new ingest timestamp on a different day. Does `IF NOT EXISTS` prevent two rows?

**Hint:** No, because the primary key differs due to the different bucket. Standardize bucket derivation, event identification, and/or authoritative deduplication.

**Exercise E — Neo4j mass assignment.** A rename-user endpoint runs `SET u += $requestBody`, and a client includes `role: "ADMIN"`. How do you fix this?

**Hint:** Use a dedicated DTO for renaming that accepts only `displayName`, enforce authorization, build an explicit parameter map, and update only allowed properties—never pass raw request maps into graph queries.

## 14. Key Takeaways

- **Validate before the driver** to reject wrong types, out-of-range values, invalid formats, missing authorization, or resource-cap violations.
- **Separate untrusted DTOs from validated domain commands**; never accept server-managed roles, tenants, versions, or statuses straight from request bodies.
- **Preserve representations** of exact numbers, timestamps, IDs, nulls, and enums before converting to BSON, Redis values, CQL, or Cypher.
- **Enforce concurrency invariants at commit time** with conditional updates, unique constraints, transactions, LWTs, or atomic primitives. Pre-validation alone does not stop races.
- **Retries and idempotency are part of correctness:** a timeout does not prove a write failed; repeated requests must be handled using durable keys and stored outcomes where required.
- **Apply uniform rules across every write path** and verify with boundary tests, concurrency tests, schema evolution checks, and production error monitoring.
