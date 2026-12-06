# Missing Fields, Null, ObjectId, and Numeric Types in BSON

## 1. Real-World Problem: MongoDB Is Not Plain JSON

In Java applications, MongoDB data frequently passes through `Document`, POJOs, REST DTOs, and JSON. The surface similarity between documents and JSON makes development fast, yet hides differences that carry real business meaning:

- A **missing** `discount` field differs from `discount: null`.
- An `_id` of BSON type **ObjectId** differs from an `_id` storing a **String**, even when both share the exact same hex digits.
- `100` can be stored as **Int32**, **Int64**, **Double**, or **Decimal128**; Java must not treat them as the same runtime type.
- A monetary amount `19.95` represented in exact decimal differs from a binary `double` approximating `19.95`.
- JSON parsed at an API boundary may coerce types differently from actual BSON in storage.

Consider two nearly identical-looking documents:

```javascript
// Document A: field age does not exist at all.
{ _id: ObjectId("65c000000000000000000001"), name: "Lan" }

// Document B: field age is present with BSON Null.
{ _id: ObjectId("65c000000000000000000002"), name: "Minh", age: null }
```

If Java code checks `doc.get("age") == null`, both cases yield the same result. Yet in a **PATCH** request, "age omitted" may mean **keep unchanged**, whereas "age = null" may mean **clear the previously entered value**.

This lesson belongs to the **MongoDB Foundations** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. Alongside MongoDB, the module examines Java access to Redis, Cassandra, and Neo4j; understanding BSON types accurately is critical to **avoid losing information when representing or transferring data across stores**.

Objectives after this lesson:

1. Distinguish missing fields, `null`, and valid values across queries, updates, and Java mappers.
2. Understand `ObjectId`, Extended JSON representations, parsing, and ID type validation.
3. Compare BSON `Int32`, `Int64`, `Double`, and `Decimal128` along with their respective limits.
4. Use the Java Sync Driver for controlled reads and writes, preventing bad casts and precision loss.
5. Design indexes, schema validation, migrations, and round-trip tests for heterogeneous data.

## 2. The BSON Model and the Role of Extended JSON

**BSON (Binary JSON)** is the binary format used to represent MongoDB documents, featuring a richer type system than standard JSON. Standard JSON has a single generic number type, whereas BSON distinguishes several numeric types; JSON also has no native `ObjectId` type.

Example of a document using distinct BSON types:

```javascript
{
  _id: ObjectId("65c000000000000000000010"),
  sku: "P-101",
  inventory: NumberInt(25),
  totalVisits: NumberLong("9007199254740993"),
  rating: 4.5,
  price: NumberDecimal("19.95"),
  archivedAt: null
}
```

This is `mongosh` display notation, **not standard JSON** suitable for sending verbatim over a REST API.

When BSON type fidelity must be preserved in JSON, MongoDB defines **Extended JSON**. Its *canonical* form looks like:

```json
{
  "_id": { "$oid": "65c000000000000000000010" },
  "inventory": { "$numberInt": "25" },
  "totalVisits": { "$numberLong": "9007199254740993" },
  "rating": { "$numberDouble": "4.5" },
  "price": { "$numberDecimal": "19.95" },
  "archivedAt": null
}
```

The `$oid`, `$numberLong`, and `$numberDecimal` wrappers encode BSON type metadata in Extended JSON; they **do not mean** MongoDB stores those wrapper objects as nested subdocuments in storage.

### 2.1. Plain JSON Easily Loses Type Fidelity

Suppose an API returns:

```json
{
  "inventory": 25,
  "totalVisits": 9007199254740993,
  "price": 19.95
}
```

JSON parsers in different languages interpret numbers differently. In particular, JavaScript `Number` cannot represent every integer above **2^53 − 1** exactly; consequently, `9007199254740993` risks rounding when parsed by standard JavaScript clients.

For monetary amounts or very large integers, REST APIs typically define **explicit contracts**—such as decimal strings for `price.amount` and strings for `totalVisits` when consumers lack 64-bit integer precision. Never assume a 1–1 type equivalence between JSON APIs and BSON.

### 2.2. Schema Contracts Matter More Than Display Formatting

Seeing `25` in a console printout is not enough to know whether the value is actually BSON `Int32` or `Int64`. Seeing `null` might be the output of a serializer rather than a user explicitly submitting null.

Always verify the **actual stored schema** and how each layer serializes values rather than guessing from UI output.

## 3. Three Field States: MISSING, NULL, and VALUE

For an optional field, three states carry distinct meaning:

| State | Example | Possible Domain Interpretation |
|---|---|---|
| **MISSING** | `{ name: "Lan" }` | Unknown, never provided, or not applicable |
| **NULL** | `{ name: "Lan", age: null }` | Field present with explicit empty value, or logically cleared |
| **VALUE** | `{ name: "Lan", age: 26 }` | Concrete stored value subject to validation |

There is no single universal business meaning for `null`. A system must specify:

- Does a missing field mean "not entered yet" or "use default"?
- Does `null` mean "unknown," "explicitly cleared by the user," or "not applicable"?
- Are both missing and null allowed in the same collection?
- How should a partial-update API distinguish "omit field" from "set field to null"?

In many systems, **standardizing on a single representation of "no value"** simplifies things. When legacy data already mixes missing and null, transitions must be planned deliberately without silently altering semantics.

### 3.1. Why Java `Optional` Falls Short for PATCH

`Optional<T>` expresses presence vs. absence of a value, so it cannot simultaneously distinguish:

1. Field **absent from the PATCH payload**.
2. Field present in payload with `null`.
3. Field present in payload with a concrete value.

If a deserializer collapses the first two cases into `Optional.empty()`, the application service cannot tell whether to preserve or clear the field.

A three-state type makes intent explicit:

```java
public sealed interface FieldPatch<T>
    permits Keep, Clear, SetValue {
}

public record Keep<T>() implements FieldPatch<T> {
}

public record Clear<T>() implements FieldPatch<T> {
}

public record SetValue<T>(T value) implements FieldPatch<T> {
    public SetValue {
        Objects.requireNonNull(value, "value");
    }
}
```

The HTTP layer parses the incoming payload into these three states according to the API contract. The domain decides whether clearing is legal; the MongoDB adapter maps it to `$set` or `$unset`.

## 4. Querying MongoDB: `null` Typically Matches Missing Fields Too

The query:

```javascript
db.customers.find({ middleName: null })
```

in MongoDB typically matches documents where `middleName` is BSON `null` **or the field does not exist**.

Therefore:

> Never use `{ field: null }` to conclude that a document definitely contains a field with BSON Null.

Sample dataset:

```javascript
db.customers.insertMany([
  { _id: "C-1", name: "Lan" },
  { _id: "C-2", name: "Minh", middleName: null },
  { _id: "C-3", name: "Thảo", middleName: "Ngọc" }
])
```

Query behaviors:

| Query | Illustrative Matches | Meaning |
|---|---|---|
| `{ middleName: null }` | C-1, C-2 | Field is null **or missing** |
| `{ middleName: { $exists: false } }` | C-1 | Missing field only |
| `{ middleName: { $exists: true } }` | C-2, C-3 | Field present, including null |
| `{ middleName: { $type: "null" } }` | C-2 | Field has BSON type Null |
| `{ middleName: { $ne: null } }` | C-3 | Value present and non-null in a suitable scalar-field model |

Keep in mind that **array** fields follow element-matching rules that affect `$type` and comparisons: an array containing `null` can match null-related predicates. The table above assumes `middleName` is **scalar** or absent; do not apply it blindly to unverified mixed-type data.

### 4.1. Matching Only Fields with BSON Null

```javascript
db.customers.find({
  middleName: { $type: 10 }
})
```

In BSON, type code **10** represents Null. Using the type alias `"null"` improves readability:

```javascript
db.customers.find({
  middleName: { $type: "null" }
})
```

### 4.2. Checking Field Existence vs. Valid Value

```javascript
// Includes middleName: null.
db.customers.find({
  middleName: { $exists: true }
})

// Only documents lacking middleName.
db.customers.find({
  middleName: { $exists: false }
})
```

If a business rule requires a non-empty middle name string, `$exists: true` is insufficient: the field could be null, a number, an empty string, an array, or corrupt data. Enforce schema validation at boundaries and add type/format predicates on queries where appropriate.

### 4.3. Avoid Confusing with SQL NULL

In SQL, `column = NULL` is not how you test for null; you use `IS NULL`. MongoDB uses its own query semantics: `field: null` matches **null or missing**. You cannot carry SQL intuition straight over to MongoDB.

## 5. Querying Missing and Null with the Java Sync Driver

The MongoDB Java Sync Driver provides `Filters` to build BSON queries without concatenating JSON strings:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.BsonType;
import org.bson.Document;

// MongoCollection<Document> customers is already initialized.

List<Document> missing = customers.find(
    Filters.exists("middleName", false)
).into(new ArrayList<>());

List<Document> present = customers.find(
    Filters.exists("middleName", true)
).into(new ArrayList<>());

List<Document> explicitNull = customers.find(
    Filters.type("middleName", BsonType.NULL)
).into(new ArrayList<>());

List<Document> nullOrMissing = customers.find(
    Filters.eq("middleName", null)
).into(new ArrayList<>());
```

Key takeaways:

- `Filters.eq("middleName", null)` **does not** distinguish MISSING from NULL.
- `Filters.exists("middleName", true)` only confirms the field exists, **not** that it is non-null.
- `Filters.type("middleName", BsonType.NULL)` fits well-defined scalar fields; account for array behavior if the schema permits arrays.
- Never pass uncontrolled client-supplied field names into filters; constrain queryable fields per API and index design.

### 5.1. Auditing Legacy Data Across the Three Buckets

You can inspect a collection using counts:

```javascript
const missing = db.customers.countDocuments({
  middleName: { $exists: false }
});

const explicitNull = db.customers.countDocuments({
  middleName: { $type: "null" }
});

const nonNullString = db.customers.countDocuments({
  middleName: { $type: "string" }
});
```

If the schema allowed arrays, objects, or numbers on this field, the sum of these three counts need not equal the total document count. Before migrating, classify **every present data type**, including unexpected dirty values.

## 6. `$set: null` Differs from `$unset`

These two updates yield different BSON structures:

```javascript
// Field remains present with value null.
db.customers.updateOne(
  { _id: "C-3" },
  { $set: { middleName: null } }
)

// Field middleName is removed from the document.
db.customers.updateOne(
  { _id: "C-3" },
  { $unset: { middleName: "" } }
)
```

In `$unset`, the value on the right is just an operator placeholder; the goal is removing the field, not setting an empty string.

In Java:

```java
customers.updateOne(
    Filters.eq("_id", "C-3"),
    Updates.set("middleName", null)
);

customers.updateOne(
    Filters.eq("_id", "C-3"),
    Updates.unset("middleName")
);
```

If "clear middle name" means representing missing, use `unset`. If the contract expects an explicit null field to remain, use `set(..., null)`. **Never switch casually between them** when audits, syncs, or queries distinguish them.

### 6.1. PATCH APIs Must Define Clear Semantics

Example custom contract:

```json
{}
```

Means leave `middleName` unchanged.

```json
{"middleName": null}
```

Means clear the value and transition to missing (if the API adopts that convention).

```json
{"middleName": "Ngọc"}
```

Means update to the string `"Ngọc"`.

That rule is **defined by the API**, not dictated by MongoDB forcing JSON `null` to map to `$unset`. JSON Merge Patch, JSON Patch, and custom PATCH designs may differ on `null`/removal semantics; document the policy in the API contract and unit tests.

### 6.2. Using `version` for Concurrent Updates

```java
UpdateResult updated = customers.updateOne(
    Filters.and(
        Filters.eq("_id", "C-3"),
        Filters.eq("version", expectedVersion)
    ),
    Updates.combine(
        Updates.unset("middleName"),
        Updates.inc("version", 1L)
    )
);
```

The update remains atomic on a single document; if `version` does not match, the field must not be considered cleared. Null/missing state can change between concurrent requests, so APIs need optimistic locking when preventing lost updates.

## 7. Reading `Document` in Java Without Conflating Missing and Null

`Document` exposes a `Map<String, Object>`-like API. Writing:

```java
Object value = doc.get("middleName");
if (value == null) {
    // Field could be ABSENT or hold BSON null.
}
```

fails to distinguish the two states.

Check `containsKey` first:

```java
static FieldPatch<String> readMiddleName(Document doc) {
    if (!doc.containsKey("middleName")) {
        return new Keep<>();
    }

    Object raw = doc.get("middleName");
    if (raw == null) {
        return new Clear<>();
    }

    if (!(raw instanceof String name)) {
        throw new IllegalArgumentException(
            "middleName must be string or null"
        );
    }
    return new SetValue<>(name);
}
```

This function reuses the three-state type from Section 3 to capture field **presence** on read; since `Keep`/`Clear` are PATCH-oriented names, production designs can introduce a neutral domain type such as `Absent/ExplicitNull/Present`. The point is preserving presence metadata.

### 7.1. `Document.getString` Is Not a General Type Converter

```java
String text = doc.getString("middleName");
```

If the field holds a number or an unexpected object, do not expect the driver to coerce it into a valid string. Typed getters on `Document` expect matching data types; mismatches can throw exceptions like `ClassCastException`.

When inspecting legacy data, read the raw `Object` and classify it first; **never** catch all exceptions and return `null`, which turns corrupt data into "not entered."

### 7.2. `BsonDocument` Distinguishes Explicit Null

With `BsonDocument`, BSON types are explicit:

```java
BsonDocument doc = new BsonDocument();
doc.put("middleName", BsonNull.VALUE);

// Check presence.
boolean hasField = doc.containsKey("middleName");

// BsonNull is a BSON value, not Java null.
BsonValue raw = doc.get("middleName");
boolean isExplicitNull = hasField && raw.isNull();
```

If the field is missing, `doc.get("middleName")` returns Java `null`; if present as BSON Null, the value has `BsonType.NULL`. Check `containsKey` or equivalent before inspecting value types.

## 8. `ObjectId`: A BSON Identifier Distinct from Hex Strings

MongoDB uses `_id` as each document's unique identifier within a collection. `ObjectId` is **one BSON type** commonly used for `_id`, though MongoDB **does not require every `_id` to be an ObjectId**: strings, numbers, UUIDs/Binary, and other supported types are valid within MongoDB's constraints.

Example:

```javascript
{ _id: ObjectId("65c000000000000000000001"), name: "A" }
{ _id: "65c000000000000000000001", name: "B" }
```

These two documents have differently typed `_id` fields and are therefore **two distinct identifiers**, even though their displayed hex text matches.

### 8.1. What Is the Structure of an `ObjectId`?

A modern ObjectId is **12 bytes** long, typically printed as **24 hexadecimal characters**:

| Component | Size | High-Level Meaning |
|---|---:|---|
| Timestamp | 4 bytes | Unix timestamp in seconds when the ID was generated |
| Random value | 5 bytes | Random value distinguishing processes/machines in generation |
| Counter | 3 bytes | Incrementing counter within the generating process |

Drivers generate ObjectIds according to the format specification; applications should not slice ID strings to construct access rights, payment sequence numbers, or secrets.

### 8.2. `ObjectId` Does Not Guarantee Global Commit Order

ObjectIds are **roughly ordered by creation time** thanks to the leading 4-byte timestamp. However:

- Timestamp resolution is only **one second**.
- Different processes use different random values and counters.
- Machine clocks can drift.
- An ID can be generated **before insert or transaction commit**.
- Clients may supply self-generated IDs rather than server-assigned write timestamps.

Therefore, **never use ObjectId order as proof of transaction order, causal ordering, or latest event**. When business logic needs ordering or versioning, use explicit version fields, sequence/event IDs, and proper synchronization.

### 8.3. `ObjectId` Is Not a Security Mechanism

Knowing a document's ObjectId does not substitute for authentication, tenant authorization, or ownership checks. Timestamps are embedded inside ObjectIds, so do not treat them as unguessable authorization secrets.

## 9. Working with `ObjectId` in the Java Sync Driver

`org.bson.types.ObjectId` is the standard Java representation:

```java
import org.bson.types.ObjectId;

ObjectId id = new ObjectId();
String hex = id.toHexString();

if (!ObjectId.isValid(hex)) {
    throw new IllegalArgumentException("Invalid ObjectId");
}

ObjectId restored = new ObjectId(hex);
assert id.equals(restored);
```

You can inspect the approximate creation time contained in an ObjectId:

```java
Date approximateCreationTime = id.getDate();
```

`getDate()` extracts the embedded timestamp; it **does not** replace an application-managed `createdAt` field, nor does it guarantee exact insert or commit time.

### 9.1. Querying by `_id` Must Use the Exact Type

If `_id` is stored as an ObjectId in MongoDB:

```java
String incomingId = "65c000000000000000000001";

if (!ObjectId.isValid(incomingId)) {
    throw new IllegalArgumentException("Invalid product ID");
}

ObjectId objectId = new ObjectId(incomingId);

Document product = products.find(
    Filters.eq("_id", objectId)
).first();
```

Do not write:

```java
// WRONG if _id in DB is ObjectId:
products.find(
    Filters.eq("_id", incomingId)
).first();
```

The second query searches for a **String** `_id`. It will not automatically coerce a 24-char hex string into a BSON ObjectId.

Conversely, if a collection intentionally stores `_id` as a String, **do not force** every ID through `ObjectId` merely because it looks like hex. The ID type is a **schema decision** that must stay consistent from write to read.

### 9.2. Reading IDs from a `Document`

```java
ObjectId id = doc.getObjectId("_id");
String publicId = id.toHexString();
```

This works when the schema guarantees `_id` is an ObjectId. If legacy data mixes Strings and ObjectIds, `getObjectId` can throw a type exception.

An explicit checking mapper:

```java
static String readIdForApi(Document doc) {
    Object raw = doc.get("_id");

    if (raw instanceof ObjectId oid) {
        return oid.toHexString();
    }
    if (raw instanceof String text) {
        return text;
    }
    throw new IllegalArgumentException(
        "Unexpected MongoDB _id type"
    );
}
```

Use such a mapper **strictly at API output boundaries**, without assuming you can query back unambiguously without preserving type info. If two differently typed IDs share the same display string, returning an untyped string introduces ambiguity. The cleaner design is **choosing a single ID type per collection/domain** or using explicit prefixes/type discriminators.

## 10. IDs Across Domain, REST, and Multiple Stores

An adapter boundary can wrap identifiers in a domain type:

```java
public record ProductId(String value) {
    public ProductId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ProductId is required");
        }
    }
}
```

Conversion depends on the storage schema:

```java
static ObjectId toMongoId(ProductId productId) {
    String raw = productId.value();
    if (!ObjectId.isValid(raw)) {
        throw new IllegalArgumentException(
            "ProductId is not a Mongo ObjectId"
        );
    }
    return new ObjectId(raw);
}
```

The domain does not need to import `ObjectId` when business identity is storage-agnostic. The MongoDB repository adapter handles the conversion while APIs can expose string representations.

### 10.1. Avoid Duplicating Conflicting ID Rules Across Four Datastores

Suppose MongoDB stores source products with `_id: ObjectId(...)`, Redis caches keys `product:<hex>`, Neo4j stores property `productId: "<hex>"`, and Cassandra tables key by `product_id text`. Secondary stores may conveniently hold **string ID representations**, provided you establish:

- What is the canonical source ID type and normalized format?
- Is hex casing normalized consistently?
- When consuming source events, are type/namespace markers preserved to prevent collisions?
- When a client sends a malformed ID, is it rejected as a **validation error** rather than "not found" or "database unavailable"?
- Can MongoDB-generated IDs and business-generated IDs coexist in the same service, and if so, how are they distinguished?

This is an end-to-end contract issue, not just a single line calling `new ObjectId(...)`.

### 10.2. Extended JSON vs. REST ObjectIds

```json
{
  "_id": { "$oid": "65c000000000000000000001" }
}
```

This is Extended JSON for ObjectId, **distinct** from typical REST JSON:

```json
{
  "id": "65c000000000000000000001"
}
```

REST APIs do not have to leak `$oid` syntax; use explicit DTOs serialized per consumer contracts.

## 11. BSON Numeric Types: One Number, Multiple Representations

Common BSON numeric types:

| BSON Type | Typical Java Type on `Document` Read | Characteristics | Best Used For |
|---|---|---|---|
| **Int32** | `Integer` | 32-bit signed integer | Small counts, bounded integer codes |
| **Int64** | `Long` | 64-bit signed integer | Counters, versions, large integers |
| **Double** | `Double` | 64-bit binary floating point | Measurements/scores tolerating approximation |
| **Decimal128** | `Decimal128` | Decimal with up to 34 significant digits | Currency, exact decimals within supported domain |

BSON also includes Boolean, String, Date, Binary, Array, Embedded Document, ObjectId, and Null; you cannot read arbitrary fields generically as `Number` or `String`.

### 11.1. Bounds of Int32 and Int64

`Int32` range:

\[
-2^{31} \le x \le 2^{31}-1
\]

`Int64` range:

\[
-2^{63} \le x \le 2^{63}-1
\]

Do not cram an ever-growing counter into `Int32` just because current counts are small. At the same time, storing `Int64` does not solve precision loss when passing large integers through JSON parsers limited to 53-bit integer precision.

### 11.2. Double Is an Approximate Binary Representation

`double` uses IEEE 754 binary floating point. For example:

```java
double result = 0.1 + 0.2;
System.out.println(result); // 0.30000000000000004
```

For ratings, probabilities, or measurements with tolerances, this may be acceptable. For prices, tax amounts, or financial totals requiring exact decimal math, use `BigDecimal` and an exact BSON representation.

### 11.3. `Decimal128` Is Not Unbounded `BigDecimal`

MongoDB `Decimal128` encodes decimals with **up to 34 significant digits** and an exponent range defined by IEEE 754 decimal128. `java.math.BigDecimal` can hold precision/scale values outside that range.

Converting `BigDecimal` to `Decimal128` **can fail** if the value falls outside representable bounds. Never catch that failure and fall back to `double` just to "make it save"; that introduces uncontrolled precision loss.

`Decimal128` also supports special format values like NaN and Infinity. If the domain allows only finite numbers, mappers must validate finiteness before converting to `BigDecimal`.

## 12. Writing Numeric Types from Java: Express Intent at the Boundary

With the Java Sync Driver, `Document` accepts corresponding Java types:

```java
import org.bson.Document;
import org.bson.types.Decimal128;
import java.math.BigDecimal;

Document product = new Document("_id", new ObjectId())
    .append("sku", "P-101")
    .append("inventory", 25)                    // Integer -> Int32
    .append("totalVisits", 9007199254740993L)   // Long -> Int64
    .append("rating", 4.5d)                    // Double -> Double
    .append("priceAmount",
        new Decimal128(new BigDecimal("19.95"))) // Decimal128
    .append("archivedAt", null);                // BSON Null

products.insertOne(product);
```

Note: this exact mapping holds for `Document` with standard codecs; if using POJO codecs or custom registries, verify the effective codecs.

### 12.1. Never Construct `BigDecimal` from a `double`

```java
BigDecimal good = new BigDecimal("19.95");
BigDecimal alsoGood = BigDecimal.valueOf(1995, 2);

BigDecimal bad = new BigDecimal(19.95);
// Carries binary floating-point approximation from the double literal.
```

`BigDecimal.valueOf(double)` differs from `new BigDecimal(double)`, yet for monetary amounts with exact decimal inputs, **prefer raw decimal strings** or integer minor units; avoid passing values through `double` whenever possible.

### 12.2. Units Must Also Be Explicit

BSON types describe numeric representation, **not physical or currency units**. For example:

```json
{
  "priceAmount": {"$numberDecimal":"19.95"},
  "currency": "USD",
  "weightGrams": {"$numberLong":"2500"}
}
```

`priceAmount` needs `currency` and scale/rounding rules; `weightGrams` puts its unit right in the field name. Never force consumers to guess whether `19.95` means USD, EUR, or VND.

## 13. Reading Numbers from `Document`: Avoid Unsafe Direct Casts

A common mistake:

```java
Long visits = doc.getLong("totalVisits");
Integer inventory = doc.getInteger("inventory");
```

These two lines **work only when** the stored fields actually match `Long` and `Integer` respectively. If legacy documents stored `totalVisits` as Int32, `doc.getLong("totalVisits")` does not auto-convert Int32 to Long—it can throw `ClassCastException`.

### 13.1. A Mapper Explicitly Accepting Int32 and Int64

Suppose the domain reads a non-negative integer fitting into `long`:

```java
static long readNonNegativeLong(Document doc, String field) {
    if (!doc.containsKey(field)) {
        throw new IllegalArgumentException(
            "Missing numeric field: " + field
        );
    }

    Object raw = doc.get(field);
    final long value;

    if (raw instanceof Integer i) {
        value = i.longValue();
    } else if (raw instanceof Long l) {
        value = l;
    } else {
        throw new IllegalArgumentException(
            "Field must be BSON Int32 or Int64: " + field
        );
    }

    if (value < 0) {
        throw new IllegalArgumentException(
            "Negative value not allowed: " + field
        );
    }
    return value;
}
```

This helper **intentionally rejects** `Double` and `Decimal128`: if `quantity` held `19.9` as Double, calling `longValue()` would silently truncate the fractional part.

If a schema permits `Decimal128` while requiring an integral value, validate finiteness and bounds and call `BigDecimal.longValueExact()`, never lossy `longValue()`.

### 13.2. Should You Use `Number.longValue()` Everywhere?

Never as a default:

```java
Number raw = (Number) doc.get("quantity");
long quantity = raw.longValue(); // May truncate .9 or overflow.
```

For `Double`, `longValue()` performs Java narrowing conversion/saturation, which does not equal "reading an exact BSON integer." For `BigDecimal`, `longValue()` silently drops fractional parts and overflows.

**Inspect the runtime type first, and use exact conversions when needed.**

### 13.3. When the Business Requires Strictly Int64

A schema specifying `version` as BSON Int64 may deliberately **reject Int32**, even when numerically equal. Doing so catches misbehaving writers early. Accepting both types should be reserved for **controlled compatibility windows**.

## 14. Reading Numbers via `BsonDocument`: Checking Types Before Decoding

`BsonDocument` holds `BsonValue` wrappers with explicit types:

```java
BsonDocument bson = new BsonDocument()
    .append("inventory", new BsonInt32(25))
    .append("totalVisits", new BsonInt64(9007199254740993L))
    .append("price", new BsonDecimal128(
        new Decimal128(new BigDecimal("19.95"))
    ));

BsonValue inventory = bson.get("inventory");
if (inventory != null && inventory.isInt32()) {
    int value = inventory.asInt32().getValue();
}

BsonValue visits = bson.get("totalVisits");
if (visits != null && visits.isInt64()) {
    long count = visits.asInt64().getValue();
}

BsonValue price = bson.get("price");
if (price != null && price.isDecimal128()) {
    BigDecimal amount =
        price.asDecimal128().getValue().bigDecimalValue();
}
```

Explicit BSON types are particularly helpful when:

- Writing custom codecs.
- Reading mixed-type legacy datasets.
- Validating schema migrations and inputs across producers.
- Distinguishing BSON Null from Java null and missing fields.

The trade-off is verbosity. Once schemas are normalized, POJO/record mappers are more concise, though boundary validation remains necessary.

## 15. `Decimal128` and Money: Proper Bidirectional Conversion

A simple money value object:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
```

This lesson focuses on representation. Real systems also need scale, sign, rounding, and possibly versioning policies on `Money`. Never let a BSON mapper invent those business rules.

### 15.1. Mapping to/from BSON

```java
static Document toBsonMoney(Money money) {
    return new Document(
        "amount", new Decimal128(money.amount())
    ).append(
        "currency", money.currency().getCurrencyCode()
    );
}

static Money fromBsonMoney(Document stored) {
    if (stored == null) {
        throw new IllegalArgumentException("Missing money document");
    }

    Decimal128 decimal = stored.get("amount", Decimal128.class);
    String currencyCode = stored.getString("currency");

    if (decimal == null || currencyCode == null) {
        throw new IllegalArgumentException("Incomplete money");
    }

    return new Money(
        decimal.bigDecimalValue(),
        Currency.getInstance(currencyCode)
    );
}
```

This mapper assumes `amount` is a finite `Decimal128` convertible to `BigDecimal` and `currency` is a valid code. When encountering another BSON type, NaN/Infinity, or out-of-policy values, fail with a data error rather than defaulting to `Money(0, USD)`.

### 15.2. Are Integer Minor Units Always Better Than `Decimal128`?

You can store `priceMinor = 1995L` for 19.95 USD. That gives exact integer arithmetic within `long` and maps cleanly in Java. However:

- You still must store `currency`.
- Not all currencies have two fractional digits.
- Some unit prices or exchange rates require precision **finer than the smallest currency unit**.
- Very large totals can overflow `long`.
- Changing the scale policy later requires a schema migration.

Both `Decimal128` and Int64 minor units have legitimate uses. **Never pick `Double`** merely for easy JSON serialization when exact monetary values are required.

### 15.3. Rounding Is a Business Rule, Not Codec Behavior

Example:

```java
BigDecimal rawTax = new BigDecimal("19.95")
    .multiply(new BigDecimal("0.075")); // 1.49625

BigDecimal roundedTax = rawTax.setScale(
    2, RoundingMode.HALF_EVEN
);
```

`HALF_EVEN` is only one example; taxes and monetary calculations require explicit business rules rather than a universal default. **Never silently round inside a converter** just to fit a value into `Decimal128`.

## 16. Numeric Operations in MongoDB Are Type-Sensitive

### 16.1. `$inc` with Missing, Null, or Mistyped Fields

```javascript
db.products.updateOne(
  { _id: "P-101" },
  { $inc: { totalVisits: NumberLong("1") } }
)
```

Key `$inc` behaviors:

- If the field **does not exist**, `$inc` can create the field with the increment value per operator rules.
- If the field is **`null`**, null is not treated as 0; the operation may error.
- If the field holds a non-numeric value, the operation errors.
- Resulting numeric types and bounds after incrementing must be checked, especially near type boundaries.

If an application initializes `totalVisits = null` and expects `$inc` to treat it like missing, that is a schema bug.

### 16.2. Use `$inc` Instead of Unconditional Read-Modify-Write

Unsafe:

```java
Document p = products.find(Filters.eq("_id", id)).first();
long visits = p.getLong("totalVisits");
products.updateOne(
    Filters.eq("_id", id),
    Updates.set("totalVisits", visits + 1)
);
```

Two clients reading the same count concurrently can lose an increment. For simple counters, an atomic single-document update:

```java
products.updateOne(
    Filters.eq("_id", id),
    Updates.inc("totalVisits", 1L)
);
```

is far safer. Still, if a client times out after sending, **blind retries** of the entire use case must be guarded against via driver semantics/idempotency; when counting each business intent strictly once, use operation IDs or dedicated deduplication.

### 16.3. Numeric Types Can Change Under Arithmetic

MongoDB numeric operations follow operator- and context-specific type promotion and overflow rules. Never assume adding to `Int32` will forever remain BSON `Int32`, or that aggregations always return `Int64`.

After aggregations, inspect **actual output types**. Computed results can differ from source field types due to arithmetic promotion or accumulator behavior.

## 17. Numeric Comparison, `$type`, and Query Matching

In many MongoDB comparisons, **BSON numeric types** are compared across a shared numeric value equivalence. For example, Int32 `25` and Int64 `25` can match the same numeric predicate.

This **does not** mean Java typed getters can cast interchangeably between them.

### 17.1. Value Matching Differs from Type Checking

```javascript
// Match by numeric value:
db.products.find({ inventory: 25 })

// Match documents where inventory is BSON Int32:
db.products.find({ inventory: { $type: "int" } })

// Match documents where inventory is BSON Int64:
db.products.find({ inventory: { $type: "long" } })

// Match documents where inventory is BSON Decimal128:
db.products.find({ inventory: { $type: "decimal" } })
```

`$type` is useful for **auditing data drift** and migrations. It should not become a permanent patch for unstandardized writer schemas.

### 17.2. `$type: "number"` Matches the Numeric Group

MongoDB supports the `"number"` type alias for BSON numeric types in supported query contexts:

```javascript
db.products.find({
  inventory: { $type: "number" }
})
```

It does not mean "positive integer only" or "safely convertible to Java `long`." Doubles can hold fractions and Decimal128 can hold wide precision; business validators still need range and scale checks.

### 17.3. Sorting, Indexing, and Precision

`Double` may fail to distinguish adjacent large integers due to binary precision limits. Using `Double` for order numbers, large counters, or money can make range queries and sorts behave unexpectedly.

When designating a field as an index key or version guard, **standardize its exact type** and verify that writers do not mix Int32, Int64, String, and Double.

### 17.4. `$sum` and Output Types

```javascript
db.orders.aggregate([
  { $group: { _id: "$currency", total: { $sum: "$amount" } } }
])
```

When documents mix types for `amount` or span varying bounds, aggregation results may promote types or yield unexpected calculations. For financials:

- Store `amount` consistently as `Decimal128` or minor units with complete metadata.
- Aggregate **within the same currency** before converting currencies under business rules.
- Verify input ranges, overflow/precision, and output types via integration tests.

## 18. Indexes: How Missing Fields and Null Affect Uniqueness

A schema with an optional `email` field can fail when adding a **unique index**.

Example:

```javascript
db.customers.createIndex(
  { email: 1 },
  { unique: true }
)
```

With a **single-field unique index**, documents missing `email` and documents with `email: null` can both contribute null index entries, causing uniqueness collisions across multiple such documents. Collections allowing multiple customers without an email therefore need a different indexing strategy.

### 18.1. Sparse Indexes

A **sparse index** omits entries for documents missing the indexed field per MongoDB's sparse rules. However, documents **containing the field with `null`** are typically still indexed; a unique sparse index **does not automatically allow unlimited explicit nulls**.

Therefore, never assume `sparse: true` handles missing and null identically.

### 18.2. Partial Unique Index for String Emails

For example, enforcing uniqueness only on string emails:

```javascript
db.customers.createIndex(
  { email: 1 },
  {
    unique: true,
    partialFilterExpression: {
      email: { $type: "string" }
    }
  }
)
```

In a schema where `email` is **scalar**, this index skips documents lacking `email` or having `email: null`, while enforcing uniqueness across all indexed string emails.

Things to keep in mind:

- If the schema permits arrays or unexpected types, review the filter and validation rules carefully.
- Exact binary string uniqueness/collation differs from "case-insensitive email"; design normalization/collation explicitly.
- Partial indexes apply only to documents matching their filter; queries and query plans must include matching predicates to use the index effectively.
- Indexes are an additional safeguard, not a substitute for business and input validation.

### 18.3. Indexes Do Not Automatically Repair Dirty Data

Creating a unique index **will fail** if existing collection documents already contain duplicates within the index's scope. Before migrating, audit data, resolve duplicates, and account for concurrent writes.

## 19. Schema Validation: Allowing Flexibility While Enforcing Boundaries

MongoDB lets documents in a collection vary in fields and types, yet **that does not mean applications should abandon validation**.

Illustrative `$jsonSchema` rules:

```javascript
db.runCommand({
  collMod: "products",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["sku", "inventory", "priceAmount"],
      properties: {
        sku: {
          bsonType: "string"
        },
        inventory: {
          bsonType: "long",
          minimum: 0
        },
        priceAmount: {
          bsonType: "decimal"
        },
        archivedAt: {
          bsonType: ["date", "null"]
        }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
})
```

Assuming `products` already exists, this schema requires `inventory` as **BSON Int64**, `priceAmount` as `Decimal128`, and permits `archivedAt` (when present) to be Date or Null. `required` enforces **field presence** only—it does not forbid `null` if `bsonType` allows `"null"`.

**Deployment caution:** before enabling strict validation, audit existing documents and all active writers. Switching `inventory` from Int32 to Int64 via validator alone can break older writers; stage the migration properly.

### 19.1. Domain Validation and DB Validation Complement Each Other

- Domain validation protects invariants: non-negative prices, valid currencies, stock bounds, monotonic versions.
- Adapters verify BSON types, precision, and serialization.
- MongoDB validators protect storage against external writers bypassing the application, within configured schema capabilities.

Never assume a schema validator covers every business rule, especially cross-field invariants, state workflows, or cross-database relationships.

## 20. POJO Codecs vs. Spring Data MongoDB: Do Not Mix Mapping Models

Java offers multiple ways to work with MongoDB:

1. `MongoCollection<Document>`: manipulates BSON fields via `Document`.
2. `MongoCollection<BsonDocument>`: enforces explicit BSON value types.
3. POJO codecs with `CodecRegistry`/`PojoCodecProvider`: maps Java objects by codec rules.
4. Spring Data MongoDB: uses `MongoTemplate`/repositories with Spring mapping annotations and converters.

**These are not the same mapping engine.** For instance, the driver's `org.bson.codecs.pojo.annotations.BsonId` does not mean every Spring Data setup treats it identically; Spring Data uses `org.springframework.data.annotation.Id` and its own converters.

### 20.1. POJOs Collapse Null and Missing

Given a Java POJO:

```java
public class Customer {
    private String middleName;

    public String getMiddleName() {
        return middleName;
    }

    public void setMiddleName(String middleName) {
        this.middleName = middleName;
    }
}
```

After decoding, `middleName == null` **could** mean BSON null or a missing field. If the application must distinguish them for auditing or PATCH semantics, this POJO lacks enough information. You need:

- A dedicated three-state mapper/DTO in the adapter.
- Explicit field-presence metadata.
- Or a unified domain schema that intentionally treats both identically.

### 20.2. Null Serialization Policies Can Alter Stored Data

Depending on the codec/converter/configuration, serializing a Java `null` property may **omit the field** or **write BSON Null**. Never assume from a class definition that MongoDB receives the exact shape you expect.

During partial updates, converting a POJO to a document and calling `replaceOne` can **erase legacy fields** the request never touched. Prefer targeted `$set`/`$unset` for PATCH and write contract tests inspecting post-write BSON.

### 20.3. A Valid DTO Does Not Guarantee Canonical BSON

Suppose a Spring controller accepts `long inventory`, while a background job writes `Document.append("inventory", 25)` and stores Int32. Both writers produce an arithmetic "25," yet typed getters, validators, and schema migrations behave differently.

Rule: **each field has one canonical storage type**, respected by every adapter.

## 21. Phased Migrations: Standardizing Missing/Null and Numeric Types

Suppose a legacy `products` collection contains:

```javascript
[
  { _id: "P-1", stock: 10 },
  { _id: "P-2", stock: NumberLong("15") },
  { _id: "P-3", stock: "20" },
  { _id: "P-4", stock: null },
  { _id: "P-5" }
]
```

Target design: `inventory` is always non-negative BSON Int64, and `stock` is retired after migration. You cannot just write `(Long) doc.get("stock")` or run `$rename` and declare success.

### 21.1. Safe Migration Workflow

1. **Audit:** tabulate `stock` by BSON type, missing/null, negative values, overflows, duplicate IDs, and malformed documents.
2. **Define semantics:** does missing/null mean "unknown" or "0 stock"? Never fill in `0` without business approval.
3. **Deploy compatible readers:** accept known legacy types explicitly while failing on unparseable strings or out-of-range numbers.
4. **Standardize writers:** all new writes emit `inventory` as Int64 without creating new dirty types.
5. **Batched backfill:** convert documents incrementally using operation IDs, versions, or conditional guards so concurrent updates are not overwritten.
6. **Reconcile:** count records by type, compare aggregate sums, and check boundary values rather than just counting documents.
7. **Enable validation:** once readers/writers are ready and data is clean, block legacy representations.
8. **Contract compatibility:** remove `stock` and legacy reader branches only after all old producers/consumers are gone and a rollback plan exists.
9. **Check downstream stores:** ensure Redis caches, Cassandra snapshots, and Neo4j projections agree on `inventory` semantics.

### 21.2. Why You Cannot Convert Numeric Types by Blind Casting

Consider:

```text
"20" (String) -> 20L  : possibly valid if policy allows parsing
15 (Int32)   -> 15L  : exact within range
15.9(Double) -> 15L  : drops fractional part
Decimal128 1e40 -> long : overflows range
null -> 0L          : alters business meaning
missing -> 0L       : may mask ingestion errors
```

Each row represents a domain/schema decision, not a casual Java cast.

### 21.3. Migrating `ObjectId` Is Riskier Than Changing Display Formatting

If a legacy collection uses String `_id` and a new design wants ObjectId, changing `_id`'s type is unlike migrating an ordinary field: `_id` serves as primary key, index key, foreign reference, and projection key. A proper strategy may involve:

- Keeping the old ID as an external ID and introducing ObjectIds only for new records.
- Creating a new collection or controlled identity mapping table if replacement is mandatory.
- Migrating references across related documents, cache keys, events, Cassandra, and Neo4j.
- Ensuring differently typed IDs never collapse onto the same API string.
- Bounded dual-read/dual-write phases with rollback and reconciliation plans.

Never run a script to "convert every 24-char hex string to ObjectId" when those strings are **valid business IDs** under the existing policy.

## 22. Durability and Consistency Do Not Fix Type Mismatches

A system can write with `writeConcern(MAJORITY)` and read with `ReadConcern.MAJORITY`, yet those concerns **never** turn a mistyped BSON field into the right type.

If writer A stores `version` as String and writer B stores `Long`, data is **schema-inconsistent** even when replication works flawlessly.

Similarly:

- MongoDB transactions guarantee atomicity within supported boundaries, not distinguishing missing from null when a mapper discards presence.
- A Redis cache storing JSON strings does not inherently know the source `priceAmount` was `Decimal128`.
- Cassandra `decimal` maps differently from BSON `Decimal128`.
- Neo4j does not share the exact same property type system as BSON.

Thus **data representation, consistency, and durability are three orthogonal axes**. Choosing strong driver concerns does not replace serialization design and validation.

## 23. Common Mistakes and Better Approaches

| Anti-Pattern | Consequence | Better Approach |
|---|---|---|
| Treating `doc.get("field") == null` as missing field | Conflates explicit Null with MISSING | Use `containsKey` and type checks |
| Querying `{field: null}` to find explicit Null | Matches documents missing the field too | Use `$type: "null"` on scalar schemas |
| Using `$set: null` when intending to remove a field | Field stays present; affects indexes/queries | Use `$unset` when the contract expects missing |
| Using `$unset` when explicit null should be recorded | Loses metadata about clearing action | Define semantics beforehand |
| Querying ObjectId with a hex String | Fails to match despite identical hex | Parse `ObjectId` per schema |
| Using `ObjectId.getDate` as transaction timestamp | Wrong when ID predates commit or clocks skew | Store explicit source-managed `createdAt`/version |
| Treating ObjectId as an authorization secret | Guessable/leaked info, bypasses permissions | Independent AuthN/AuthZ |
| Calling `getLong` on legacy Int32 | Runtime type exceptions | Migrate or use an explicit dual-type mapper |
| Calling `Number.longValue()` on Double | Silent truncation/overflow | Check type and use exact conversions |
| Storing prices as Double | Rounding drift, no decimal policy | `Decimal128` or integer minor units |
| Calling `new BigDecimal(double)` | Introduces binary rounding error | `new BigDecimal("...")` |
| Collapsing all BSON numbers into JSON Number | Consumer precision loss | Contracted wire formats |
| Unique index on optional email without handling nulls | Duplicate key errors across users lacking emails | Partial index / intentional validation |
| Mapper replaces entire document on PATCH | Erases unmentioned fields | Targeted `$set`/`$unset` updates |
| Migrating null/missing to 0 by default | Changes inventory semantics | Domain policy + reconciliation |

## 24. Round-Trip and Schema Contract Testing

A lesson on data types is incomplete without tests that **actually write, read, and assert BSON types**.

### 24.1. Minimum Test Matrix

| Data / Case | Expected Outcome |
|---|---|
| Missing `middleName` | Java sees MISSING; `$exists: false` matches |
| `middleName: null` | Java sees explicit NULL; `$type: "null"` matches |
| `middleName: "Ngọc"` | VALUE with exact String type |
| `$set: null` vs. `$unset` | Two distinct BSON states |
| `_id: ObjectId(...)` | Found when queried by `ObjectId` |
| Querying same hex as String | Does not match `ObjectId` automatically |
| `inventory: Int32(25)` | Int32 mapper succeeds; `getLong` is not expected to auto-convert |
| `inventory: Int64(25)` | Int64 mapper succeeds |
| `totalVisits = 9007199254740993L` | Java Long round-trips cleanly; JSON API avoids rounding |
| `Decimal128("19.95")` | Round-trips to exact `BigDecimal` value |
| Value exceeding `Decimal128` range | Mapper throws error instead of falling back to `Double` |
| Double `0.1 + 0.2` | Demonstrates need for explicit precision policy |
| Int64 near `Long.MAX_VALUE` | Incrementing handles/guards overflow |
| Legacy doc `stock: "20"` | Migration parses per policy |
| Legacy doc `stock: null` | Not silently coerced to `0` without confirmation |
| Partial unique email index | Multiple missing/null allowed; duplicate string blocked |

### 24.2. JUnit Examples for Field Presence and IDs

```java
@Test
void documentDistinguishesMissingAndNull() {
    Document missing = new Document("_id", "C-1");
    Document explicitNull = new Document("_id", "C-2")
        .append("middleName", null);

    assertNull(missing.get("middleName"));
    assertNull(explicitNull.get("middleName"));

    assertFalse(missing.containsKey("middleName"));
    assertTrue(explicitNull.containsKey("middleName"));
}

@Test
void objectIdDiffersFromItsHexString() {
    ObjectId id = new ObjectId(
        "65c000000000000000000001"
    );
    String hex = id.toHexString();

    assertNotEquals(id, hex);
    assertEquals(id, new ObjectId(hex));
}
```

These are unit tests on Java objects; **they do not prove MongoDB stored the data with the right codecs**. To verify MongoDB behavior, run integration tests doing real inserts/queries against a matching test database version.

### 24.3. JUnit Examples Checking Numeric Types at the Adapter

```java
@Test
void rejectsWrongNumericTypesInsteadOfTruncating() {
    Document int32 = new Document("quantity", 25);
    Document int64 = new Document("quantity", 25L);
    Document doubleValue = new Document("quantity", 25.5d);

    assertEquals(
        25L, readNonNegativeLong(int32, "quantity")
    );
    assertEquals(
        25L, readNonNegativeLong(int64, "quantity")
    );
    assertThrows(
        IllegalArgumentException.class,
        () -> readNonNegativeLong(doubleValue, "quantity")
    );
}

@Test
void moneyDecimal128RoundTripsInJava() {
    Money original = new Money(
        new BigDecimal("19.95"),
        Currency.getInstance("USD")
    );

    Money restored = fromBsonMoney(toBsonMoney(original));
    assertEquals(
        0,
        original.amount().compareTo(restored.amount())
    );
    assertEquals(original.currency(), restored.currency());
}
```

`BigDecimal.compareTo` checks numeric equality; if your application must preserve exact trailing scale for display or auditing, add dedicated tests and metadata for that requirement.

### 24.4. Query Tests Against a Real Database

A solid integration test suite should verify:

1. Creating three documents: missing field, null, and String.
2. Querying `eq(field, null)` vs. `type(field, NULL)` on a scalar field.
3. `$set: null` and `$unset` producing the expected BSON documents.
4. Inserting an `ObjectId` `_id` and a matching hex String `_id` in separate documents; querying by each returns only its matching document.
5. Writing Int32, Int64, Double, and Decimal128; reading via `BsonDocument` to confirm exact `BsonType`.
6. Applying a partial unique index in a test collection; testing duplicate emails alongside missing/null fields.
7. Testing legacy/mistyped document handling without masking errors as "not found."
8. End-to-end checks through the Java driver and JSON API to catch precision loss across boundaries.

There is no need to cram every check into one giant test method. Type semantics tests pay long-term dividends when upgrading drivers, Spring Data, or JSON libraries.

## 25. Case Study Exercise: Products and User Profiles

Suppose we have two collections:

```javascript
// products
{
  _id: ObjectId("65c000000000000000000101"),
  sku: "P-101",
  inventory: NumberInt(12),
  priceAmount: NumberDecimal("19.95"),
  currency: "USD"
}

// customers
{
  _id: "C-101",
  name: "Lan",
  middleName: null
}
```

A Java application receives:

```json
{
  "productId": "65c000000000000000000101",
  "customerId": "C-101",
  "patch": { "middleName": null }
}
```

**Tasks:**

1. Why can `products.find(Filters.eq("_id", productIdString))` return not found even though the product exists?
2. What is the difference between `customers.find({middleName: null})` and `customers.find({middleName: {$type: "null"}})`?
3. For a PATCH contract where `null` means clearing the value, choose between `Updates.unset` and `Updates.set(null)` and justify it.
4. When old documents store `inventory` as Int32 while the new Java model expects `Long`, how should writers and migrations adapt?
5. Which type should store `19.95 USD`? What must be avoided when returning JSON to browsers?
6. Write a test ensuring ObjectId and a matching hex String are not confused.
7. Design a partial unique index for optional `email`, enforcing uniqueness only on string values.
8. If Redis caches product JSON and Neo4j projections store string IDs, specify the contract for reliably reading back the authoritative MongoDB product.

**Guided Answers:**

- Query `_id` with `new ObjectId(productIdString)` after validation because `products._id` is an ObjectId. `customers._id` is a String, so query it as a String.
- `field: null` matches both null and missing; `$type: "null"` matches explicit BSON Null on scalar fields.
- When the API defines `null` as clear-to-missing, choose `$unset`; do not assume every API uses the same convention.
- New writers normalize to BSON Int64; readers/migrations handle legacy Int32 explicitly, backfill, and lock down the schema once clean.
- Use BSON `Decimal128` or minor units per policy; APIs must not force JSON/JavaScript clients to read exact financial decimals as `Double`.
- Test ObjectId/string types, query behavior, and duplicate indexes on real MongoDB; keep ID canonicalization consistent across replicas/projections.

## 26. MongoDB Java Code Review Checklist

Before merging an adapter or migration, verify:

1. **Are fields allowed to be missing?** What do MISSING and BSON NULL mean in the domain?
2. **Does omitting a field in PATCH mean keep or clear?** Does the API use an explicit three-state mapping?
3. **Are null queries intentional?** Should you use `eq(null)` or `$type: "null"` / `$exists`?
4. **Are updates using the right operator?** `$set: null` differs from `$unset`.
5. **What exact type is `_id`?** ObjectId, String, or another type? Do APIs preserve type/namespace?
6. **Are ObjectId timestamps misused?** Are `createdAt` and `version` used for business ordering?
7. **Which numeric fields use Int32, Int64, Double, Decimal128?** Are ranges and precision documented?
8. **Do Java getters match stored BSON types?** No unsafe casts or lossy `longValue()` calls?
9. **Does currency handling use `Decimal128`/`BigDecimal` properly?** Never routed through Double?
10. **Does the JSON API preserve large integers and exact decimals?** Have JavaScript `Number` limits been considered?
11. **Do POJO/Spring Data/custom Codecs share a consistent null serialization policy?** No accidental field drops?
12. **Do unique/sparse/partial indexes handle missing/null as intended?**
13. **Is schema validation staged properly?** Could legacy writers emit mismatched types?
14. **Do migrations handle missing, null, string numbers, overflows, and concurrent writes?**
15. **Do tests verify BSON types on a real database?** Not merely comparing JSON output?
16. **Are type-mismatch errors exposed instead of masked as `NOT_FOUND` or defaults?**
17. **Does data flowing from MongoDB to Redis/Cassandra/Neo4j preserve semantics, precision, and IDs?**

## 27. Takeaways

- **BSON is not plain JSON.** MongoDB has ObjectId, Int32, Int64, Double, Decimal128, Null, and more; JSON APIs need explicit contracts.
- **MISSING differs from BSON Null.** `{field: null}` typically matches both; `$exists` and `$type` distinguish them within a defined schema.
- **`$set: null` is not `$unset`.** PATCH endpoints must separate "omitted," "explicit null," and "concrete value."
- **ObjectId differs from a hex String.** `Filters.eq("_id", hexString)` will not match a document whose `_id` is an ObjectId; parse IDs at boundaries and enforce schema consistency.
- **ObjectId is neither a commit sequence number nor an authorization token.** Its timestamp is only approximate creation time at second resolution.
- **BSON numeric types govern Java getters and validation.** `Integer`, `Long`, `Double`, and `Decimal128` must not be cast blindly across types.
- **`Decimal128` suits many monetary values but has finite bounds**; construct `BigDecimal` from strings and never fall back to `Double` to hide precision issues.
- **Matching numeric values in queries differs from matching exact BSON types.** `$type` and schema validators catch drift.
- **Unique indexes are affected by missing/null values.** Pick partial/sparse indexes intentionally; never treat them as identical.
- **Migrations are more than renaming fields.** Classify legacy types, verify scale/overflow, standardize writers, reconcile backfills, and protect secondary store outputs.
- **Test real BSON behavior** with MongoDB integration tests covering field presence, typed IDs, numeric precision, queries, and index enforcement.
