# Testing Missing Fields, NULLs, Exact Numerics, and Dates/Times

## 1. A Small Data-Type Bug Can Become a Major Business Bug

Suppose a Java application stores orders in a NoSQL database. A record looks like:

```json
{
  "orderId": "O-1001",
  "customerId": "C-22",
  "discount": null,
  "amount": "199.90",
  "createdAt": "2026-11-14T08:30:00Z",
  "deliveryDate": "2026-11-16"
}
```

An update API sends:

```json
{
  "deliveryDate": null
}
```

Should `deliveryDate: null` mean **clear the expected delivery date**, **delivery date unknown**, or **no change**? What if the API omits `deliveryDate` altogether? Does `discount: null` mean no promo code, a zero discount, or not yet calculated? When Java reads `amount` as a `double`, is the money still exact? If `createdAt` is stored as a string without an offset, will two machines in different timezones interpret the same instant?

These questions go beyond JSON representation. They determine how NoSQL stores data, evaluates update conditions, queries indexes, computes monetary totals, sorts timestamps, and syncs to downstream systems.

This lesson belongs to **Database NoSQL**, chapter **Correctness Testing**, on **"Testing Missing Fields, NULLs, Exact Numerics, and Dates/Times"**.

> **Key principle:** Do not only verify that a typical value can be written and read back. Verify what happens when a field is **absent**, **present with NULL**, **zero or empty**, when numbers **exceed precision limits**, and when timestamps **cross timezones, date boundaries, or TTL expiry**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **missing**, **explicit null**, **empty**, **zero**, and **default** across JSON/APIs and each NoSQL engine.
2. Design distinct contracts for create, replace, upsert, PATCH, and migrations.
3. Verify Java serialization/deserialization so missing and NULL are never silently merged.
4. Use appropriate queries to distinguish missing vs. explicit null in MongoDB and DynamoDB, and understand Cassandra/Redis limitations.
5. Test numeric types, overflow, precision, scale, rounding, and financial math across storage layers.
6. Choose `BigDecimal`, integer minor units, BSON `Decimal128`, or matching numeric types within their exact limits.
7. Distinguish `Instant`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `ZonedDateTime`.
8. Design tests for UTC, epoch seconds/milliseconds, DST, precision loss, inclusive/exclusive ranges, and TTLs.
9. Write unit, integration, contract, and property-based tests that catch boundary defects.
10. Verify data end-to-end across API → Java → NoSQL → CDC/read models → backup/restore.
11. Build test matrices, define oracles, and report discrepancies reproducibly.

## 2. Five Easily Confused Field States

A logical field `discount` can appear in multiple forms:

| State | Sample JSON | *Possible* Meaning | What Tests Must Ask |
|---|---|---|---|
| **Missing** | `{}` | Never supplied, ignore on PATCH, apply default | Should the field be created? |
| **Explicit NULL** | `{"discount":null}` | Explicitly absent/unset, request to clear | Does it differ from missing? |
| **Zero** | `{"discount":0}` | Valid numeric zero | Is it confused with null/false? |
| **Empty string** | `{"discount":""}` | Blank string, possibly invalid | Is it validated properly? |
| **Concrete value** | `{"discount":12.50}` | Defined number | What are its type/precision/scale? |

Other fields also have `false`, empty array `[]`, empty object `{}`, or empty set. Those are **present values**, not missing or null.

### 2.1. Missing Is Information About *Presence*

In a JSON object, missing means the property key does not exist. It is not a JSON literal and there is no `"field": missing` syntax. `null`, by contrast, is a valid JSON value.

### 2.2. NULL Does Not Mean the Same Thing in Every Engine

- MongoDB has a BSON `Null` type and can distinguish it from an absent field.
- DynamoDB has an explicit `AttributeValue.NULL` type, distinct from an absent attribute.
- Cassandra represents CQL `null` / missing cells using tombstone semantics; it does not preserve the same document-level distinction between absent and stored explicit null.
- Redis distinguishes a missing key from an empty string, yet has no native JSON `NULL` type in plain strings.

### 2.3. Zero Is a Value

A `0` discount can be a valid calculation result. Buggy checks like `if (!discount)` in JavaScript conflate `0`, empty string, `false`, `null`, and `undefined`. In Java, `BigDecimal.ZERO` is not `null`.

### 2.4. Empty Can Be a Business State

`"notes":""` might mean the user cleared the note text, whereas `"notes":null` means unspecified—or both might be invalid depending on the contract. **Never guess semantics from the data type alone.**

### 2.5. Defaults Should Appear Only When Specified by Contract

When a legacy record lacks `currency`, defaulting to `VND` may be acceptable if the schema version permits it, or it may need rejection if the real currency is unknown. A wrong default corrupts money silently while the system appears "healthy."

## 3. Define a Data Contract Before Writing Tests

A contract should specify per field:

| Field | Required on Create? | Null Allowed? | Missing on PATCH | Type and Constraints |
|---|---|---|---|---|
| `orderId` | Yes | No | Unchanged, usually immutable | String, non-blank |
| `customerId` | Yes | No | Unchanged, API-dependent | String |
| `discountMinor` | Optional | No if present | Unchanged | Integer >= 0 |
| `deliveryDate` | No | Yes if clearable | Unchanged | ISO local date |
| `createdAt` | Server-generated | No | Unchanged | UTC `Instant`, immutable |
| `amount` | Yes | No | Changed only via workflow | Exact decimal string / typed decimal |
| `metadata` | No | Per policy | Unchanged | Schema-governed object |
| `tags` | No | No if present | Unchanged | Array/set, may be empty |

This is an **illustrative contract**, not universal for every product.

### 3.1. Questions Along the Data Path

1. What does the client send?
2. Which type does the JSON parser produce?
3. Can the Java DTO distinguish missing from `null`?
4. Does validation reject, default, or normalize?
5. Which NoSQL type does the driver emit?
6. Does reading back from the DB alter anything?
7. Do queries and indexes observe the exact intended value?
8. Do CDC, search, caches, and backups preserve meaning?
9. Can clients running different versions decode it?

### 3.2. Three Classes of Invariants

**Presence invariant:** required fields are always present in any valid record.

**Value invariant:** when a field holds a value, it satisfies domain constraints (e.g., `amount >= 0`).

**Transition invariant:** PATCH omitting a field never alters it, while PATCH with explicit `null` clears it only when permitted.

### 3.3. What Is Expected?

If create receives `{"amount":null}`, the contract may require HTTP 400/422 with zero DB writes. If PATCH omits `amount`, the contract may require keeping the existing value rather than inserting `amount=0`. Derive your oracle from the contract before asserting.

## 4. Distinguishing Create, Replace, Upsert, and PATCH

The same payload carries different semantics depending on the operation.

### 4.1. Create

Missing required field → reject. Missing optional field → store as missing or apply a documented default.

### 4.2. Replace

Replace usually overwrites the entire resource/document with the new representation. Missing optional fields disappear, unlike PATCH. Verify whether your update layer performs full replacement or selective mutation.

### 4.3. PATCH

A common contract:

```text
field absent           => keep unchanged
field present as null  => clear/unset if nullable/clearable
field present as value => validate and set
```

However, **JSON Merge Patch (RFC 7396)** uses `null` to **remove a member**, not to store an explicit `null`. **JSON Patch (RFC 6902)** uses explicit `add`/`replace`/`remove` operations and can set JSON `null` as a value. Do not mix the two specs or call arbitrary JSON bodies Merge Patch.

### 4.4. Upsert

If a record does not yet exist, upsert creates it; missing/default semantics may differ from when it already exists. Test **both insert and update branches**. In particular, ensure `$setOnInsert` or serializer defaults never overwrite existing fields with `null`.

### 4.5. Migration

Schema migrations process legacy records: missing may mean "feature did not exist yet" rather than user-selected `null`. Upcasters must inspect schema versions and avoid inventing guesses on historical data.

## 5. Three-State Test Matrix for Create / PATCH

Suppose `nickname` is nullable and clearable via PATCH.

| Stored Before | PATCH Body | Expected After | Common Bug |
|---|---|---|---|
| Missing | `{}` | Missing | Auto-creates `null` |
| `null` | `{}` | `null` | Deletes field |
| `"An"` | `{}` | `"An"` | Resets to default |
| `"An"` | `{"nickname":null}` | Cleared per API contract | Ignores `null` |
| Missing | `{"nickname":null}` | Explicit `null` or removed per spec | Conflates semantics |
| `"An"` | `{"nickname":""}` | Empty string or validation reject | Treats empty as `null` |
| `"An"` | `{"nickname":"Bình"}` | `"Bình"` | Updates wrong field |
| `"An"` | `{"nickname":false}` | Type rejection | Coerces to string |
| `"An"` | `{"nickname":0}` | Type rejection | Coerces to missing |

A system using JSON Merge Patch chooses **remove member** for explicit `null`; if you need stored present-null, pick another API/operation contract. Lock down the contract and update expected outputs before running tests.

### 5.1. Key Negative Tests

- Sending the wrong type must never silently coerce.
- Sending an immutable field must not modify it.
- Sending `null` for a required field must not fall back to a default.
- Sending a create payload missing a required field must not insert a partial record.
- Replaying the same idempotent PATCH payload twice must not duplicate side effects.

## 6. Java DTOs: Why `Optional<T>` Is Not Enough

A DTO:

```java
public record PatchOrder(
    String note,
    java.math.BigDecimal discount
) {}
```

deserializes with `note == null` for **both** JSON bodies:

```json
{}
```

```json
{"note":null}
```

If business logic sees only Java `null`, it cannot tell whether the client **omitted** the field or **requested clearing** it.

`Optional.ofNullable(value)` similarly collapses missing and explicit-null into `Optional.empty()`. That is fine when the API treats both identically, but fails for three-state PATCH.

### 6.1. A Three-Branch State Algebra

```java
public sealed interface FieldPatch<T>
    permits FieldPatch.Absent,
            FieldPatch.Clear,
            FieldPatch.SetValue {

    record Absent<T>() implements FieldPatch<T> {}
    record Clear<T>() implements FieldPatch<T> {}
    record SetValue<T>(T value) implements FieldPatch<T> {
        public SetValue {
            java.util.Objects.requireNonNull(value);
        }
    }
}
```

Meaning:

- `Absent`: leave unchanged.
- `Clear`: unset or set to `null` per contract.
- `SetValue`: validated non-null value.

**Do not expose this sealed interface directly as a Jackson DTO without configuring custom deserializers.** A controllable approach is reading the JSON tree and mapping the three cases explicitly.

### 6.2. Illustrative Patch Application

```java
static String applyNote(
    String oldValue,
    FieldPatch<String> patch
) {
    if (patch instanceof FieldPatch.Absent<?>) {
        return oldValue;
    }
    if (patch instanceof FieldPatch.Clear<?>) {
        return null;
    }
    return ((FieldPatch.SetValue<String>) patch).value();
}
```

In real Java persistence, storing `null` differs from **removing a field from a NoSQL record**. The repository layer must emit the right operation: `$set: null` differs from `$unset` in MongoDB.

### 6.3. Do Not Let Patch Clears Fall into Create Defaults

Default values belong to the create/insert path, not PATCH. If `Optional<String> note` uses `orElse("")` inside a patch handler, a request omitting `note` silently wipes existing notes.

## 7. Jackson `JsonNode`: Detecting Explicit Null vs. Missing

Jackson's tree model preserves presence metadata when reading PATCH JSON.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Objects;

public final class PatchReader {
    private static final ObjectMapper JSON = new ObjectMapper();

    public static FieldPatch<String> notePatch(String body)
        throws Exception {
        JsonNode root = JSON.readTree(body);

        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("JSON object required");
        }

        if (!root.has("note")) {
            return new FieldPatch.Absent<>();
        }

        JsonNode node = Objects.requireNonNull(root.get("note"));
        if (node.isNull()) {
            return new FieldPatch.Clear<>();
        }
        if (!node.isTextual()) {
            throw new IllegalArgumentException("note must be text or null");
        }
        return new FieldPatch.SetValue<>(node.textValue());
    }
}
```

### 7.1. Easily Confused Methods

| Jackson API | Missing Field | Explicit JSON Null | Concrete Value |
|---|---|---|---|
| `root.has("note")` | `false` | `true` | `true` |
| `root.hasNonNull("note")` | `false` | `false` | `true` |
| `root.get("note")` | Java `null` | `NullNode` | Value node |
| `root.path("note")` | `MissingNode` | `NullNode` | Value node |

**Never use `hasNonNull` to decide whether PATCH supplied a field**, because it collapses missing and explicit-null.

### 7.2. JUnit 5 Verification

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PatchReaderTest {
    @Test
    void distinguishesAbsentNullAndValue() throws Exception {
        assertInstanceOf(
            FieldPatch.Absent.class,
            PatchReader.notePatch("{}")
        );

        assertInstanceOf(
            FieldPatch.Clear.class,
            PatchReader.notePatch("{\"note\":null}")
        );

        FieldPatch<String> result =
            PatchReader.notePatch("{\"note\":\"ABC\"}");

        assertInstanceOf(FieldPatch.SetValue.class, result);
        assertEquals(
            "ABC",
            ((FieldPatch.SetValue<String>) result).value()
        );
    }

    @Test
    void rejectsWrongTypes() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PatchReader.notePatch("{\"note\":123}")
        );
    }
}
```

This is a **parser unit test** and does not prove the DB stores or reads back accurately; pair it with repository integration tests.

## 8. Serialization: When a "Skip Nulls" Setting Breaks Semantics

JSON libraries offer options to serialize only non-null properties, such as Jackson's `JsonInclude.Include.NON_NULL`. If a PATCH client or outbox producer must emit explicit `null` to clear a field, this option strips the property and turns "clear" into "no change."

### 8.1. Bidirectional Tests

- Serialize a DTO with `note=null`: is the output `{"note":null}` or `{}`?
- Does deserializing `{}` differ from `{"note":null}`?
- Does serialize-then-deserialize preserve patch semantics?
- Does a new DTO with a field default accidentally populate missing legacy fields on write?

### 8.2. Dangerous Default Getters

`getDiscount()` returning `BigDecimal.ZERO` when the backing value is `null` masks missing data. That may suit UI rendering, whereas persistence and reconciliation must preserve "unknown" rather than turning incomplete data into a valid zero.

### 8.3. Java Primitive Types

`int`, `long`, and `boolean` cannot represent `null`. If a parser maps missing `quantity` to `0` or absent `enabled` to `false`, presence information is lost. Use boxed types with validation or presence-aware DTOs per contract.

### 8.4. Do Not Assume JSON Parser Tests Are Enough

Pair DTO serialization tests with database driver conversions, index/query tests, and CDC pipelines, since any layer can inject defaults, strip nulls, or alter types.

## 9. MongoDB: Missing Fields vs. BSON Null

In MongoDB, documents can hold:

```javascript
db.orders.insertMany([
  { _id: "m1" },
  { _id: "n1", discount: null },
  { _id: "z1", discount: 0 },
  { _id: "v1", discount: NumberDecimal("12.50") },
  { _id: "e1", discount: "" }
])
```

### 9.1. Query Matching Both Null and Missing

```javascript
db.orders.find({ discount: null })
```

Under standard MongoDB query semantics, equality with `null` matches documents **containing explicit `null` OR missing the field**. Never use this query alone to claim you separated the two states.

### 9.2. Querying Explicit Null Only

```javascript
db.orders.find({
  discount: { $type: 10 }
})
```

BSON type number `10` is `Null`. For nested paths or arrays, consult docs and test your exact schema; this expression illustrates a direct scalar field.

### 9.3. Querying Missing Only

```javascript
db.orders.find({
  discount: { $exists: false }
})
```

### 9.4. Querying Present Fields (Including Null)

```javascript
db.orders.find({
  discount: { $exists: true }
})
```

### 9.5. Querying Non-Null

A common MongoDB pattern is:

```javascript
db.orders.find({
  discount: { $ne: null }
})
```

When strict types and value domains matter, combine schema/type validation rather than relying solely on `$ne: null`. For example, a decimal number and string `"12.50"` are not equivalent just because they display similarly.

### 9.6. Illustrative Expected Table

| `_id` | `{discount:null}` | `$type:10` | `$exists:false` |
|---|:---:|:---:|:---:|
| `m1` | Yes | No | Yes |
| `n1` | Yes | Yes | No |
| `z1` | No | No | No |
| `v1` | No | No | No |
| `e1` | No | No | No |

### 9.7. Never Generalize from One Simple Query

Especially with arrays and nested documents, dot-path queries and null checks have subtle edge cases. Test with realistic shapes: scalar fields, arrays, nested objects, missing parents, explicit-null parents, and missing child fields.

## 10. MongoDB: `$set`, `$unset`, and Replace Have Different Effects

Given:

```javascript
{ _id: "O42", note: "Call before delivery" }
```

### 10.1. Setting Explicit Null

```javascript
db.orders.updateOne(
  { _id: "O42" },
  { $set: { note: null } }
)
```

Afterward, `note` **exists** with BSON `Null`.

### 10.2. Removing a Field

```javascript
db.orders.updateOne(
  { _id: "O42" },
  { $unset: { note: "" } }
)
```

Afterward, `note` **does not exist**.

### 10.3. No Change

If a PATCH payload omits `note`, the update builder must emit no operation for `note`. Both `$set: null` and `$unset` are mutations, not no-ops.

### 10.4. Replace

`replaceOne` replaces the entire document (subject to MongoDB `_id` immutability). If the replacement omits `note`, the field vanishes even if the client only meant to change `status`. Verify whether each API uses update or replace, especially inside repository abstractions.

### 10.5. Upsert

When `upsert: true`, test both existing and missing documents. `$setOnInsert` provides defaults for the insert branch without turning a PATCH on an existing record into a data reset.

### 10.6. Races with Concurrent Updates

Concurrent PATCHes may need CAS/version guards. Test missing/null semantics alongside optimistic locking: a stale update must never accidentally clear fields because an absent field was parsed as `null`.

## 11. MongoDB: JSON Schema Validation and Indexes with Null

MongoDB supports `$jsonSchema` validation, with key nuances:

- `required` checks field presence.
- `bsonType` constrains the BSON type.
- A field can be present-`null` and still satisfy `required` if the schema allows `"null"`.
- If a required field must be both present and non-null, exclude `"null"` from `bsonType` and add value constraints.
- Systems with schema evolution must test legacy documents and validation levels/actions.

### 11.1. Illustrative Schema

```javascript
{
  $jsonSchema: {
    bsonType: "object",
    required: ["orderId", "amount"],
    properties: {
      orderId: { bsonType: "string" },
      amount: { bsonType: "decimal" },
      note: { bsonType: ["null", "string"] }
    }
  }
}
```

This is a validation fragment for reference, not a complete collection-creation command. `amount` requires BSON `Decimal128`; writing a Java `double` (stored as BSON `Double`) will be rejected rather than silently converted.

### 11.2. Unique Indexes and Missing / Null

MongoDB single-field unique indexes follow specific rules for missing/null keys, and sparse, partial, multikey, and compound indexes behave differently. A key test is inserting **multiple documents missing `email`** and **multiple documents with `email: null`**, verifying unique behavior against the exact index definition.

Do not assume a sparse index handles every null/missing business rule automatically. To enforce "unique email when present as a non-null string," use a **partial filter expression** aligned with the type/schema and verify with positive/negative inserts.

### 11.3. Queries and Indexes Are Different Oracles

A `{field: null}` query matches both missing and explicit null, while index key indexing has its own details. Test query semantics and index/constraint semantics **separately**.

## 12. DynamoDB: `AttributeValue.NULL` vs. Absent Attributes

A DynamoDB item is a map of explicitly typed attributes. An attribute may be completely absent or typed as `NULL`:

```json
{
  "PK": {"S": "ORDER#O42"},
  "SK": {"S": "DETAIL"},
  "discount": {"NULL": true}
}
```

If key `discount` is absent from the map, it is **missing**. `{"NULL":true}` is neither `{"N":"0"}` nor `{"S":""}`.

### 12.1. Checking Presence

Condition expressions:

```text
attribute_exists(discount)
attribute_not_exists(discount)
```

`attribute_exists(discount)` returns true whenever the attribute exists—even if its type is `NULL`. Thus checking existence alone does not prove a usable value is present.

### 12.2. Checking `NULL` Type

DynamoDB supports `attribute_type(path, type)` in expressions, passing type tokens like `"NULL"` via string expression attribute values.

Conceptual example:

```text
ConditionExpression: "attribute_type(#d, :nullType)"
ExpressionAttributeNames:  {"#d":"discount"}
ExpressionAttributeValues:
  {":nullType":{"S":"NULL"}}
```

This fragment follows DynamoDB JSON conventions, not a full HTTP request. Test expressions against the actual SDK, operation, and engine.

### 12.3. Checking Present-Number Fields

Build conditions such as:

```text
attribute_exists(#d) AND attribute_type(#d, :numberType)
```

where `:numberType` is string `"N"`. If business rules require `amount >= 0`, add numeric condition checks and Java validation.

### 12.4. `if_not_exists` Is Not `if_null`

`if_not_exists(path, value)` applies its fallback only when the attribute **does not exist**. If the attribute exists with type `NULL`, the fallback does not trigger. Test this explicitly to avoid unexpected failures or assumptions about `amount=0`.

### 12.5. `UpdateExpression` and `REMOVE`

- `SET #d = :v` with `:v` typed `NULL` creates an explicit-null attribute.
- `REMOVE #d` deletes the attribute.
- Omitting `#d` from the update preserves it.

Test these together on the same item with conditional version checks to confirm semantics.

### 12.6. Do Not Confuse Empty Strings and Empty Sets

DynamoDB has specific rules for empty strings/binary in non-key attributes and disallows empty sets per service semantics; key attributes carry stricter rules. If your application maps `""` to `null` and a serializer flips types, test SDK and validation behavior explicitly rather than guessing "all empties are forbidden."

### 12.7. DynamoDB Local Does Not Prove All Cloud Policies

Local emulators are helpful for expression logic, but do not replace testing IAM, throttling, Streams, TTLs, and cloud service limits in approved environments. Test mapping and condition expressions across both unit and integration tiers.

## 13. DynamoDB Java SDK: Three States of an Attribute

Building items with AWS SDK v2:

```java
import java.util.HashMap;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

public final class DynamoNullable {
    public static Map<String, AttributeValue> missing() {
        Map<String, AttributeValue> item = new HashMap<>();
        item.put("PK", AttributeValue.builder().s("ORDER#O42").build());
        return item;
    }

    public static Map<String, AttributeValue> explicitNull() {
        Map<String, AttributeValue> item = missing();
        item.put(
            "discount",
            AttributeValue.builder().nul(true).build()
        );
        return item;
    }

    public static Map<String, AttributeValue> zero() {
        Map<String, AttributeValue> item = missing();
        item.put(
            "discount",
            AttributeValue.builder().n("0").build()
        );
        return item;
    }
}
```

This helper constructs item fragments to compare representations, **not a `PutItem` call**. After writing and reading back:

```java
Map<String, AttributeValue> item = DynamoNullable.explicitNull();

boolean present = item.containsKey("discount");
boolean isNullType = present &&
    Boolean.TRUE.equals(item.get("discount").nul());

org.junit.jupiter.api.Assertions.assertTrue(present);
org.junit.jupiter.api.Assertions.assertTrue(isNullType);
```

When `discount` is absent, `item.get("discount")` returns Java `null`. When `AttributeValue.NULL` is present, the map entry is a non-null `AttributeValue` with `nul() == true`. Never collapse the two cases.

## 14. Cassandra: CQL `null`, Missing Cells, and `UNSET`

Cassandra defines column schemas without necessarily storing a cell for every column in every row. Through CQL reads, an absent cell surfaces as `null`. Therefore Cassandra **does not preserve a distinction between "field missing" and "field explicitly stored as BSON Null" like document stores do**.

### 14.1. Two Distinct Java Driver Operations

CQL drivers distinguish:

- **Unset bind variable:** applies no mutation to that column in the statement.
- **Bind `null`:** applies CQL null/cell-deletion semantics, which can generate a tombstone.

Depending on the DataStax/Apache Java driver version, statement builders expose methods like `unset(...)` and `setToNull(...)`. Never treat them as equivalent.

### 14.2. Logical Example

```text
Existing row:
  order_id=O42, note="Morning delivery"

UPDATE note = UNSET
  -> note is untouched by that binding

UPDATE note = null
  -> note is deleted/nulled per CQL mutation semantics
```

This illustrates driver binding semantics; `UNSET` in client bindings is not a universal CQL literal. Use prepared/bound statements appropriate for your driver version.

### 14.3. Cassandra `null` and Tombstones

Deleting a cell can leave a tombstone for consistency and compaction. Never infer from `SELECT note` returning `null` that an "explicit-null field" sits in storage like MongoDB. If the domain must distinguish **never supplied** from **intentionally cleared**, store explicit state such as `note_state`, revision metadata, or an event ledger.

### 14.4. Empty Strings and Zero

Cassandra `text` can hold an empty string, and `decimal` can hold `0`. Never coerce them into `null` inside Java setters without explicit validation.

### 14.5. Cassandra Tests

- Insert a row without binding an optional cell.
- Update with `unset` and assert the prior value remains.
- Update with `setToNull` and assert the value is cleared.
- Read under the intended consistency level.
- Test TTL expiration and tombstone behavior.
- Test concurrent conditional writes/LWTs if used.

To test permissions, quorum, and repair, run a multi-node Cassandra staging cluster; a single-node mock is insufficient.

## 15. Redis: Missing Keys, Empty Strings, and Sentinels

Redis string keys lack a native typed JSON-null. Example:

```text
GET order:O42:note
-> nil (key does not exist)

SET order:O42:note ""
GET order:O42:note
-> "" (empty string, key exists)

SET order:O42:note "null"
GET order:O42:note
-> "null" (four text characters, not a JSON NULL type)
```

### 15.1. Test the Right Data Structure

Redis Hashes store distinct fields where `HGET` returns nil for missing fields; RedisJSON (if installed) has module-specific JSON semantics requiring separate tests. Never lump all Redis types under one contract.

### 15.2. Sentinel Strings Are Fragile

Storing `"NULL"` or `"-"` as a sentinel is an application convention that collides if real user data ever matches the sentinel. Use structured serialization with type tags when preserving three-state semantics.

### 15.3. TTL and Missing Keys

A missing key can mean:

- Never written.
- Explicitly deleted.
- Expired via TTL.
- Evicted by memory policy.
- Not yet cache-populated.
- Lost after failover or persistence gap.

`GET == nil` does not prove a business field is missing in the authoritative DB. Test cache fallback, invalidation, and version/expiry handling.

### 15.4. Never Use Redis Cache as the Sole Oracle

If MongoDB stores explicit `null` while the caching layer strips the field during serialization, tests checking only the cache will miss semantic drift. Verify API, source, cache, and fallback independently.

## 16. Cross-System Mapping: Never "Drop a State"

Suppose MongoDB source records hold three cases:

```text
A: field missing
B: field BSON Null
C: field Decimal128("0.00")
```

A CDC projector writes to DynamoDB or a search index. If a mapper naively writes:

```java
if (value == null) {
    return null;
}
```

then A and B may collapse together. A consumer reading only DynamoDB can no longer tell whether the source field was missing or explicit null.

### 16.1. Illustrative Mapping Contract

| Source State | Transport Schema | Target Representation |
|---|---|---|
| Missing | Field omitted from event, or presence flag `false` | Target missing |
| Explicit null | Presence `true` + null value | DynamoDB `NULL` / JSON `null` if valid |
| Zero decimal | Value + decimal type/scale | DynamoDB `N("0.00")` |
| Empty string | String type, length 0 | Empty string if target allows |
| Delete event | Operation type `DELETE` / tombstone | Remove record/field per protocol |

### 16.2. Not Every Target Can Hold All States

If a target (e.g., a Cassandra cell) cannot natively distinguish null from missing per domain rules, choose an explicit representation such as `field_state`, event type, or structured payload with presence markers—or explicitly document the information loss in the contract.

### 16.3. Schema Evolution

Adding `discount` to a new schema does not imply legacy events/records had `discount: null`. Version-aware deserializers determine whether a missing field in v1 defaults to zero or remains unknown.

### 16.4. End-to-End Verification

Create fixtures A/B/C, write via API, read the source, emit CDC, read the target, restore from backup, and read again. Assert **presence + type + value + version**, never just `String.valueOf(value)`.

## 17. "Number" Is Not a Single Type

A number traverses multiple representations:

```text
HTTP JSON number
    -> Java parser (Integer, Long, Double, BigDecimal)
       -> driver type (BSON Int64, Double, Decimal128, DynamoDB N ...)
          -> NoSQL storage/index/aggregation
             -> CDC serializer / JSON API
                -> JavaScript Number / BigInt / decimal library
```

Every conversion step can:

- **Round**.
- **Overflow**.
- **Lose significant digits**.
- **Lose scale** (`0.10` becomes `0.1`).
- **Flip sign or unit**.
- **Change type** (integer to floating point).
- **Break sort order** (numeric sort becomes lexicographic sort).
- **Turn invalid into default** (missing amount becomes `0`).
- **Fail serialization** on unrepresentable `NaN`/`Infinity`.

### 17.1. Choose Numeric Representations by Domain

| Need | Recommended Representation | Rationale |
|---|---|---|
| Small integer counts | `int`/`Integer` when range suffices | Lightweight and easy to validate |
| Very large counters | `long`/`BigInteger` | Explicit overflow/limit checks |
| Money in minor units | `long amountMinor` + currency where range fits | Exact addition/subtraction |
| Money/prices needing arbitrary decimals | `BigDecimal` + precision/scale contract | Avoids binary floating point |
| Approximate scientific quantities | `double` with defined error tolerance | Performance with bounded error |
| Exact percentages / FX rates | `BigDecimal` + rounding mode | Governed by domain policy |
| Long numeric IDs | String or precise integer encoding | Prevents JS `Number` corruption |
| Unix timestamps | Integer seconds/millis with explicit unit | Never use floating-point dates |

### 17.2. "Two Decimal Places" Is Not Enough

A monetary specification also needs:

- Currency code.
- Minor-unit convention for that currency.
- Whether negatives are allowed.
- Maximum bounds.
- Rounding mode.
- Intermediate calculation precision.
- Tax and rate semantics.
- Conversion and aggregation invariants.

### 17.3. Never Compare Strings as Numbers Unintentionally

`"9"` > `"10"` lexicographically in many systems, even though $9 < 10$ numerically. If decimals are stored as strings, index and range queries require order-preserving encodings or typed numerics.

## 18. Why `double` Is Unsuitable for Exact Money

In binary floating point, common decimal fractions such as `0.1` cannot be represented exactly. Java example:

```java
double a = 0.1;
double b = 0.2;
System.out.println(a + b); // typically: 0.30000000000000004
System.out.println(a + b == 0.3); // false
```

This is not a Java bug; it is inherent to IEEE 754 binary floating-point arithmetic.

### 18.1. Why This Is Severe

For accounting, discounts, and taxes, tiny discrepancies accumulate into:

- Charging or refunding wrong amounts.
- Miscomputed taxes.
- Broken ledger invariants.
- Failed equality/range queries.
- Source/target reconciliation mismatches.
- Totals shifting when summation order changes.

### 18.2. Test Arithmetic Operations, Not Just Storage Roundtrips

Storing `0.10` accurately does not guarantee `0.10 + 0.20` computes accurately if Java converts through `double`. Test end-to-end across **input, calculation, persistence, query, and output**.

### 18.3. Tolerances Apply Only When Approved by Business

For sensor or ML metrics, asserting `abs(a - b) <= epsilon` fits an error budget. For exact monetary domains, "off by a few cents is fine" is unacceptable.

## 19. Java `BigDecimal`: Construction, Scale, and Rounding

### 19.1. Construct from Strings

```java
import java.math.BigDecimal;

BigDecimal price = new BigDecimal("0.10");
BigDecimal tax = new BigDecimal("0.20");
BigDecimal total = price.add(tax);

System.out.println(total.toPlainString()); // 0.30
```

Avoid:

```java
BigDecimal inaccurate = new BigDecimal(0.1);
```

The `double` constructor captures the exact binary floating-point value and expands it into an unwanted long decimal string. `BigDecimal.valueOf(0.1)` uses the canonical string representation of `double` and is safer than the direct constructor, yet for business inputs you should **parse from decimal strings or integer minor units directly**.

### 19.2. Scale and Equality

```java
BigDecimal x = new BigDecimal("1.0");
BigDecimal y = new BigDecimal("1.00");

System.out.println(x.equals(y));    // false
System.out.println(x.compareTo(y)); // 0
```

`BigDecimal.equals` compares both value and scale. `compareTo` compares numeric value only. Tests must clarify whether the domain requires preserving original scale.

### 19.3. Where Is Rounding Required?

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal gross = new BigDecimal("10.005");

BigDecimal money = gross.setScale(
    2,
    RoundingMode.HALF_UP
);
// money = 10.01
```

Without an explicit rounding mode, different layers may disagree. For non-terminating divisions (e.g., `1/3`), `BigDecimal.divide` without a rounding context throws `ArithmeticException`.

### 19.4. Testing Division

```java
BigDecimal ratio = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    6,
    RoundingMode.HALF_EVEN
);
// 0.333333
```

Do not apply one rounding mode blindly across all domains: payments, interest, FX rates, and fees carry distinct policies.

### 19.5. Preserve Scale or Normalize?

A financial system may require prices at `scale=2` and FX rates at `scale=8`. Calling `stripTrailingZeros()` can alter scale and switch string output to scientific notation in certain cases. When scale carries business meaning, normalize per **schema contract** rather than stripping trailing zeros indiscriminately.

## 20. Java: Exact Money with Integer Minor Units

For VND or any currency with defined minor units, an app can store:

```json
{
  "amountMinor": 19990,
  "currency": "VND"
}
```

Note that `amountMinor` is an integer in the **smallest unit defined by the business schema**; never assume every currency has two decimal places. The value `19990` here is illustrative; conversion rules must follow the currency and contract.

### 20.1. Converting `BigDecimal` to Minor Units

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class MoneyCodec {
    private MoneyCodec() {}

    public static long toMinorUnits(
        String decimalText,
        int fractionDigits
    ) {
        BigDecimal amount = new BigDecimal(decimalText);

        return amount
            .setScale(fractionDigits, RoundingMode.UNNECESSARY)
            .movePointRight(fractionDigits)
            .longValueExact();
    }

    public static BigDecimal fromMinorUnits(
        long minorUnits,
        int fractionDigits
    ) {
        return BigDecimal.valueOf(minorUnits)
            .movePointLeft(fractionDigits);
    }
}
```

If the input has more non-zero fractional digits than allowed, `RoundingMode.UNNECESSARY` throws an exception (while trailing zeros that keep exact value remain valid). `longValueExact()` throws if the value overflows `long` or retains a fractional remainder.

### 20.2. Unit Tests

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MoneyCodecTest {
    @Test
    void roundTripsWithoutLoss() {
        long units = MoneyCodec.toMinorUnits("123.45", 2);
        assertEquals(12345L, units);

        assertEquals(
            0,
            MoneyCodec.fromMinorUnits(units, 2)
                .compareTo(new java.math.BigDecimal("123.45"))
        );
    }

    @Test
    void rejectsFractionalMinorUnit() {
        assertThrows(
            ArithmeticException.class,
            () -> MoneyCodec.toMinorUnits("1.234", 2)
        );
    }

    @Test
    void rejectsOverflow() {
        assertThrows(
            ArithmeticException.class,
            () -> MoneyCodec.toMinorUnits(
                "999999999999999999999", 2
            )
        );
    }
}
```

### 20.3. Arithmetic Overflow

Summing amounts:

```java
long sum = Math.addExact(amountA, amountB);
```

`Math.addExact` throws `ArithmeticException` on `long` overflow. Never rely on `amountA + amountB` followed by checking `sum < 0` as a complete overflow guard.

### 20.4. Never Let Clients Choose Arbitrary Currency Scales

If a caller passes `fractionDigits=0` to bypass validation, the contract breaks. Fraction digits and rounding policies must come from trusted currency/schema configuration, never unchecked request parameters.

## 21. JSON Numbers and Integer Limits in JavaScript

The JSON grammar permits numeric tokens with decimals or exponents, yet **JSON does not require** parsers to preserve arbitrary precision.

JavaScript `Number` uses IEEE 754 binary64 and represents integers exactly only within:

\[
[-(2^{53}-1),\,2^{53}-1]
\]

Beyond that range, two distinct integer IDs can parse to the exact same value.

### 21.1. Boundary Test

```javascript
const n = 9007199254740993;
console.log(n === 9007199254740992); // true in JS Number
```

If the server emits numeric ID `9007199254740993` as a JSON number, the frontend loses precision immediately upon parsing.

### 21.2. Mitigations

- Serialize large IDs/counters as strings when exact roundtrips through JS are required.
- Use `BigInt` with explicit parsers/serializers per contract; `JSON.stringify` does not serialize `BigInt` natively.
- Use decimal strings or typed representations for large monetary amounts.
- Test with real clients, not solely Java backends.

### 21.3. Boundary Values to Test

- $2^{31}-1$, $2^{31}$.
- $2^{63}-1$, $2^{63}$.
- $2^{53}-1$, $2^{53}$, and $2^{53}+1$.
- `0`, `-0` (where distinguishable by type/language), negatives.
- Very small values, exponents, high decimal counts.
- Leading zeros in string IDs (e.g., `"00042"`) must be preserved.

### 21.4. Do Not Assume Every JSON Number Deserializes as `BigDecimal`

Jackson offers configuration flags to deserialize floating values as `BigDecimal` or parse directly from strings, depending on target type and settings. When scale matters, test exact lexical representation as well as numeric equality.

## 22. MongoDB BSON Numeric Types and `Decimal128`

Common MongoDB BSON numeric types:

- `Int32`.
- `Int64`.
- `Double`.
- `Decimal128`.

Their representations, ranges, indexing, aggregation, and serialization semantics differ. MongoDB `Decimal128` supports **at most 34 significant decimal digits** per IEEE 754 decimal128—not arbitrary-length `BigDecimal` precision.

### 22.1. Test Exact BSON Types

```javascript
db.prices.insertMany([
  { _id: "p1", price: NumberInt(1) },
  { _id: "p2", price: NumberLong("1") },
  { _id: "p3", price: 1.0 },
  { _id: "p4", price: NumberDecimal("1.00") }
])
```

While values may compare numerically equal in some operations, **type identity**, precision, and scale still matter. Verify types using `$type` or driver codecs rather than UI displays showing `"1"`.

### 22.2. `Decimal128` from Java

The Java MongoDB driver provides `org.bson.types.Decimal128`:

```java
import java.math.BigDecimal;
import org.bson.types.Decimal128;

BigDecimal amount = new BigDecimal("199.90");
Decimal128 bson = new Decimal128(amount);

BigDecimal roundTrip = bson.bigDecimalValue();
assert roundTrip.compareTo(amount) == 0;
```

Verify BSON `Decimal128` precision/exponent bounds and driver behavior before persisting. An overly long `BigDecimal` cannot be represented accurately as `Decimal128`; validate and reject rather than silently truncating digits.

### 22.3. Mixed Numeric Schemas

If legacy records store `Double` while new records store `Decimal128`, queries and aggregations can behave unexpectedly. Migrations must specify conversion rules explicitly—you cannot always recover the exact original decimal from a precision-lost `Double`.

### 22.4. `Decimal128` and JSON APIs

MongoDB Extended JSON represents `Decimal128` with markers like `{"$numberDecimal":"199.90"}`. Generic REST APIs often prefer decimal strings over raw JSON numbers. Test client parsing, sorting, formatting, and equality independently.

### 22.5. Uniqueness, Indexes, and Ranges Across Mixed Types

When collections mix int32, int64, double, and decimal, verify business comparisons and index constraints for your MongoDB version rather than assuming identical display strings imply identical identity. For monetary fields, enforce a single canonical representation via schema validators and migrations.

## 23. DynamoDB: Numbers Transmitted as Decimal Strings

In low-level DynamoDB `AttributeValue`, type `N` encodes numbers as strings:

```json
{
  "amount": {"N": "199.90"},
  "quantity": {"N": "3"}
}
```

DynamoDB enforces service limits on numeric precision (typically up to **38 significant decimal digits**). Never send a `BigDecimal` exceeding that precision expecting the database to keep it verbatim.

### 23.1. Java SDK v2

```java
import java.math.BigDecimal;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

BigDecimal amount = new BigDecimal("199.90");

AttributeValue av = AttributeValue.builder()
    .n(amount.toPlainString())
    .build();

BigDecimal decoded = new BigDecimal(av.n());
```

Test real `GetItem`/`Query` roundtrips and numeric expressions in a sandbox rather than stopping at `AttributeValue.builder()`, which only constructs an in-memory request object.

### 23.2. Protecting Precision and Scale

DynamoDB number semantics focus on numeric value rather than preserving lexical formatting like `"1.00"` vs. `"1"` across all read paths. If scale carries business meaning, store explicit scale/unit metadata or canonicalize beforehand.

### 23.3. Conditional Numeric Updates

Inventory example:

```text
SET available = available - :qty
CONDITION available >= :qty
```

Verify `available` is a numeric `AttributeValue` and the operation executes atomically per service expression semantics. Missing or `NULL` must never silently coerce to `0`.

### 23.4. Overflow and Precision Boundaries

Test numbers with 37, 38, and 39 significant digits plus extreme exponents in a real environment per vendor limits. On rejection, the API must return a clear validation error rather than silently truncating to 38 digits and accepting the order.

### 23.5. Sort Key Types

If using String sort keys for numbers, `"10"` and `"2"` sort differently lexicographically than numerically. For numeric range queries, use numeric key types or fixed-width / order-preserving encodings per contract.

## 24. Cassandra: `decimal`, `varint`, and Floating Types

Cassandra CQL provides:

- `tinyint`, `smallint`, `int`, `bigint` for signed integers.
- `varint` for variable-length integers.
- `decimal` for exact `BigDecimal`-style decimals.
- `float`/`double` for approximate binary floating point.

### 24.1. Java Driver Mapping

In supported drivers, CQL `decimal` maps to Java `BigDecimal` and `varint` maps to `BigInteger`. Even when DB columns use exact decimal types, the **application layer** must still enforce precision, scale, and rounding policies.

### 24.2. Timestamps Are Not Arbitrary Numbers

CQL `timestamp` represents an instant in time, not an arbitrary decimal fraction. If nanosecond precision is required, pick an appropriate schema/type and verify it; never assume Cassandra `timestamp` retains 9 nanosecond digits.

### 24.3. Aggregations and Overflow

`SUM`/`COUNT` operations carry specific result types and limits. Verify driver return types across many rows, negative values, large values, and null/missing cells; never parse aggregate results through `double` when exactness is required.

### 24.4. Empty vs. NULL in CQL

A `decimal` value of `0` differs from a null cell. Queries, serializers, and upserts must preserve this distinction or document explicitly when the domain merges them.

## 25. Redis: Integer Counters vs. Floating Counters

Redis provides `INCRBY` for integer arithmetic and `INCRBYFLOAT` using floating numeric representations with Redis-specific precision and behavior limits.

### 25.1. When Exact Money Is Required

Never use `INCRBYFLOAT` for a money ledger simply because the command looks convenient. Use minor-unit integers (with overflow checks), validated atomic scripts/protocols, or a database offering exact decimals and transactions.

### 25.2. Verify String Parsing

Redis strings `"0010"`, `"10"`, and `"10.0"` differ lexically. When Java reads with `Long.parseLong` or `BigDecimal`, define canonical formats and reject invalid strings.

### 25.3. Test Overflow and Atomicity

Verify:

- Integer max/min bounds.
- Concurrent client increments.
- Retries after unknown-outcome timeouts.
- Replication/failover durability.
- TTL/eviction interactions.
- Absent keys on `INCR` (which follow server command semantics) vs. explicit application sentinels.

An accurate increment in one process does not guarantee **exactly-once** behavior across failovers and retries. Operation IDs and idempotency remain necessary whenever each increment represents a business action.

## 26. Testing Numeric Rounding: Boundary Scenario Table

| Data | Check Path | Expected / What Must Be Specified |
|---|---|---|
| `0.1+0.2` | Java `double` | Recognized as inexact |
| `0.10+0.20` | Java `BigDecimal` from strings | Exact numeric result |
| `1.0` vs. `1.00` | `BigDecimal.equals`/`compareTo` | Scale vs. numeric equality |
| `1/3` | `BigDecimal.divide` | Explicit precision/rounding policy |
| `10.005` | Round to 2 decimals | Explicit rounding mode |
| `-0.00` | API/DB serialization | Normalize or preserve sign/scale |
| `999...` 39 digits | DynamoDB Number | Reject if over limit |
| `999...` 35 digits | BSON `Decimal128` | Validate precision/range |
| $2^{53}+1$ | JavaScript JSON Number | Preserve integer identity |
| $2^{63}$ | Java `long` parser | Reject / use `BigInteger` |
| `""` vs. `"0"` | Redis numeric parser | Do not conflate |
| `null` vs. `0` | Aggregate sum | Explicit contract |
| `1e-9` | Decimal storage | Do not round to 0 outside policy |
| `NaN`/`Infinity` | JSON/DB parser | Standard JSON forbids these literals |
| `1000000000000.01` | Decimal serial/DB/CDC | End-to-end exactness |
| `"00042"` | String ID | Preserve leading zeros |

### 26.1. Verify API Response Types

If the DB holds `Decimal128("199.90")` while the API emits `199.9` as a JSON number, numeric value matches yet lexical scale is lost. If the contract specifies fixed decimal strings, responses must format `"199.90"`.

### 26.2. Do Not Rely on Log Text for Expected Values

Log formatters can print `1.0` and `1.00` identically. Oracles must inspect typed values, scale where relevant, and exact persisted representations.

### 26.3. Verify Cross-Record Aggregations

Summing 10,000 item prices must match domain rounding rules even when shard distribution or aggregation order varies. With floats, summation order alters rounding error; exact decimals or minor units avoid this drift.

## 27. Testing Numeric Conversions Across Java–NoSQL–JSON–CDC

An end-to-end verification flow:

```mermaid
flowchart LR
    A["API input decimal text"] --> B["Java BigDecimal / amountMinor"]
    B --> C["NoSQL typed decimal/integer"]
    C --> D["CDC/event schema"]
    D --> E["Read model/warehouse"]
    E --> F["API/client response"]
    F --> G["Roundtrip oracle"]
```

At each boundary, check:

1. Presence and null status.
2. Numeric type.
3. Exact value.
4. Scale/format if required by contract.
5. Unit/currency.
6. Overflow and error handling.
7. Schema version.
8. Query sorting and filtering.
9. Idempotent updates and replay.
10. Backup and restore compatibility.

### 27.1. CDC Must Never Coerce Decimals to `double`

If CDC serializes `BigDecimal` through a JavaScript `Number`-based JSON parser, 19-digit decimals corrupt silently. Use versioned decimal logical types or string schemas with producer/consumer contract tests.

### 27.2. Restored Data Must Match Logical Value

Reading a backup into a newer target may alter physical representation (e.g., `Decimal128` → `String`) under an approved migration; verifiers must compare **typed logical values** and schema versions, not raw JSON bytes.

### 27.3. Never Query Numeric Strings Arbitrary Ranges

If a read model index stores `amount` as a string, price-range filters can break. Include schema-mapping and range-query tests.

## 28. "Dates and Times" Span Distinct Concepts

A distributed system may store:

- The instant a server received a request.
- A birth date (calendar year/month/day only).
- A customer-selected delivery hour in local timezone.
- A 15-minute payment deadline.
- A token expiration instant.
- An accounting date, which may differ from the UTC date.
- A database commit timestamp, not necessarily equal to the application request timestamp.

Using `String` or `Date` uniformly for all of these can pass on a developer laptop yet fail whenever region or timezone changes.

### 28.1. Choosing the Right `java.time` Types

| Java Type | Represents | Use When |
|---|---|---|
| `Instant` | A point on the UTC timeline | `createdAt`, event `committedAt` |
| `LocalDate` | Calendar date without timezone | Birth dates, business dates |
| `LocalTime` | Time of day without zone | Store opening hours on a schedule |
| `LocalDateTime` | Date+time **without zone or offset** | Raw input before attaching a zone |
| `OffsetDateTime` | Local date-time with a fixed offset | APIs accepting `+07:00` or `-04:00` |
| `ZonedDateTime` | Date+time with IANA zone rules | Appointments in `Asia/Ho_Chi_Minh` |
| `Duration` | Exact timeline span | 15-minute timeout |
| `Period` | Calendar span in days/months/years | Adding one calendar month |
| `Clock` | Injectable time source | Deterministic testing |
| `ZoneId` | Timezone rule set | Converting business day to UTC |

### 28.2. UTC Does Not Mean Every Field Is an `Instant`

`deliveryDate="2026-11-16"` does not necessarily equal `2026-11-16T00:00:00Z`. For a customer in Vietnam, "the 16th" is a local calendar date; converting it to UTC midnight can render as the 15th in another timezone.

### 28.3. One `Instant` Has Multiple Local Representations

```text
2026-11-14T08:30:00Z
2026-11-14T15:30:00+07:00
```

Both strings denote the **exact same instant**. Tests comparing events should compare `Instant`, not assert identical formatted strings.

### 28.4. An Offset Is Not a Timezone

`+07:00` is an offset at a specific moment. `Asia/Ho_Chi_Minh` is a region identifier backed by IANA timezone database rules. For future scheduling in DST-observing regions, storing only today's offset is insufficient if local rules shift.

## 29. Java: Same `Instant`, Different Display

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant instant = Instant.parse("2026-11-14T08:30:00Z");

ZonedDateTime local = instant.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
);

System.out.println(local);
// 2026-11-14T15:30+07:00[Asia/Ho_Chi_Minh]
```

In tests:

```java
import static org.junit.jupiter.api.Assertions.*;

assertEquals(
    instant,
    local.toInstant()
);
```

### 29.1. Tests Must Not Depend on Default JVM Timezone

Calling:

```java
LocalDateTime.now()
```

depends on the JVM's default timezone and real wall clock. For UTC event timestamps, use `Instant.now(clock)` and serialize with explicit offsets. For business calendar dates, pass the business `ZoneId` explicitly rather than reading the server host's zone.

### 29.2. Why Formatted Strings May Differ

`Instant.toString()` varies fractional-second digit length depending on the value. If the contract requires only the same instant, compare typed `Instant`s. If a protocol requires fixed-width lexical sorting, specify a canonical formatter with fixed precision.

### 29.3. Verifying Inputs with Offsets

```java
import java.time.OffsetDateTime;

OffsetDateTime value = OffsetDateTime.parse(
    "2026-11-14T15:30:00+07:00"
);

assertEquals(
    Instant.parse("2026-11-14T08:30:00Z"),
    value.toInstant()
);
```

Never strip the offset and parse as `LocalDateTime` when the client supplied an instant in time.

## 30. Storing Dates and Times in NoSQL: Engine-Specific Types

### 30.1. MongoDB BSON Date

BSON `Date` stores instants as **64-bit signed milliseconds since the Unix epoch**. It preserves neither the original IANA timezone nor nanosecond precision.

```javascript
db.events.insertOne({
  eventId: "E1",
  occurredAt: ISODate("2026-11-14T08:30:00.123Z")
})
```

When reading back in Java, expect `Instant` truncated to milliseconds if the input carried nanoseconds.

### 30.2. DynamoDB Has No Native Timestamp Type

Common convention:

```json
{
  "createdAt": {"S":"2026-11-14T08:30:00.123Z"},
  "expiresAtEpochSeconds": {"N":"1794650000"}
}
```

The `expiresAtEpochSeconds` number here only illustrates numeric typing; in actual tests, **compute it directly from your `Instant` fixture** so placeholder numbers are not mistaken for exact dates.

You can store epoch millis/seconds as `N` or ISO 8601 UTC strings. Standardize **unit, precision, and format** across services and align mappings with queries and sorting.

### 30.3. Cassandra CQL Date/Time

Cassandra provides `date`, `time`, `timestamp`, and `timeuuid`, each with distinct precision and semantics. CQL `timestamp` stores millisecond epochs without original timezones; test driver conversions explicitly.

### 30.4. Redis

Redis values can hold epoch timestamps as strings/integers or inside JSON modules. Redis TTL manages key expiration separately and is not equivalent to an application-stored `expiresAt` field.

### 30.5. Type Mismatches Between Documents and Indexes

A `createdAt` stored as BSON `Date` in the source but indexed as a `String` in search can alter range and sort behavior if formatting varies. Test query and index mappings, not just single-record roundtrips.

## 31. Precision Loss: Nano → Micro → Milli → Second

A Java `Instant` carries nanosecond precision:

```java
Instant original =
    Instant.parse("2026-11-14T08:30:00.123456789Z");
```

After storing in BSON `Date` (milliseconds) and reading back, expect:

```java
import java.time.temporal.ChronoUnit;

Instant expected = original.truncatedTo(ChronoUnit.MILLIS);
// 2026-11-14T08:30:00.123Z
```

### 31.1. Test Against the Contracted Precision

Do not assert `original.equals(roundTrip)` when storage holds milliseconds and the contract defines truncation/rounding. Instead assert:

```text
roundTrip == normalizeToStoragePrecision(original)
```

Normalize **only when the business contract permits precision loss**. If ordering requires microseconds, choose storage and representations that preserve microseconds.

### 31.2. Rounding Differs from Truncation

`2026-11-14T08:30:00.123900Z` reduced to milliseconds becomes `.123` under truncation or `.124` under rounding. Drivers and schemas must state behavior explicitly. Test timestamps on both sides of the boundary.

### 31.3. Precision and Unique Keys

If an event ID relies on nanosecond `createdAt` while the DB stores milliseconds, two events can collide on the same key/bucket. Never rely solely on timestamp precision for uniqueness; include sequences, UUIDs, or operation IDs.

### 31.4. Negative Epochs

For pre-1970 timestamps, integer division truncating toward zero differs from floor division. Test conversions on negative Unix epochs if the domain stores historical pre-1970 dates.

### 31.5. Epoch Seconds vs. Milliseconds

In 2026, epoch seconds have 10 digits while milliseconds have 13. Never infer units purely from "length 10 vs. 13" because of boundary/negative epochs and unpadded numbers; encode units explicitly in schemas and validate them.

## 32. ISO 8601 Strings and Chronological Sorting

An API may store `createdAt` as an ISO string. Lexicographic sorting matches chronological sorting **only when** formatting is properly canonicalized.

### 32.1. Mixed Offsets

```text
2026-11-14T15:30:00+07:00
2026-11-14T08:30:00Z
```

These strings sort differently lexicographically despite representing the same instant. Normalize to UTC when using string sort keys.

### 32.2. Mixed Fractional Precision

```text
2026-11-14T08:30:00Z
2026-11-14T08:30:00.100Z
```

In ASCII, `'Z'` sorts after `'.'`, so naive text sorting **diverges** from chronological order unless fractional digits have fixed width.

### 32.3. Canonical Fixed-Width Formatters

Use fixed-width UTC strings with milliseconds:

```text
2026-11-14T08:30:00.000Z
2026-11-14T08:30:00.100Z
2026-11-14T08:31:00.000Z
```

Or use numeric epoch timestamps with explicit units. When supporting range queries, verify index and sort behavior across multiple boundary records, not just a single scalar.

### 32.4. Date-Only Strings Differ from Timestamp Strings

`2026-11-14` (`LocalDate`) sorts chronologically in zero-padded ISO format, yet does not represent UTC midnight. Never convert a birth date into an `Instant` just to "make querying easier."

## 33. Business Calendar Dates and Timezone-Aware Queries

Suppose a user requests orders for **November 14, 2026 in Vietnam time**. Do not query UTC source records using:

```text
[2026-11-14T00:00:00Z, 2026-11-15T00:00:00Z)
```

because that window reflects the UTC day, not the day in `Asia/Ho_Chi_Minh`.

### 33.1. Exact UTC Window for a Local Business Day

```text
Local business day: 2026-11-14
Zone: Asia/Ho_Chi_Minh

Start: 2026-11-13T17:00:00Z
End:   2026-11-14T17:00:00Z
```

Use a **start-inclusive, end-exclusive** interval:

\[
start\le timestamp<end
\]

This avoids brittle `23:59:59.999` hacks that miss events when sources carry microsecond or nanosecond precision.

### 33.2. Java Conversion from `LocalDate` to UTC Window

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public record UtcWindow(Instant startInclusive,
                        Instant endExclusive) {

    public static UtcWindow forDay(
        LocalDate day,
        ZoneId businessZone
    ) {
        Instant start = day
            .atStartOfDay(businessZone)
            .toInstant();

        Instant end = day.plusDays(1)
            .atStartOfDay(businessZone)
            .toInstant();

        return new UtcWindow(start, end);
    }
}
```

### 33.3. Timezone Unit Test

```java
import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;

class UtcWindowTest {
    @Test
    void convertsVietnameseDayToUtc() {
        UtcWindow w = UtcWindow.forDay(
            LocalDate.of(2026, 11, 14),
            ZoneId.of("Asia/Ho_Chi_Minh")
        );

        assertEquals(
            Instant.parse("2026-11-13T17:00:00Z"),
            w.startInclusive()
        );
        assertEquals(
            Instant.parse("2026-11-14T17:00:00Z"),
            w.endExclusive()
        );
    }
}
```

### 33.4. Never Add `Duration.ofHours(24)` for Every Local Day

In DST-observing timezones, a calendar day can last 23 or 25 hours. `day.plusDays(1).atStartOfDay(zone)` accurately computes the **next calendar day**; adding 24 hours to an `Instant` does not always match.

## 34. DST: Non-Existent Hours and Repeated Hours

Vietnam does not currently observe DST, but global applications serve customers in DST zones. In `America/New_York` in 2026:

- **2026-03-08 02:30** is a **non-existent** local time because clocks jump from 02:00 to 03:00.
- **2026-11-01 01:30** is an **ambiguous** local time occurring twice when clocks fall back.

### 34.1. Never Attach a `ZoneId` to `LocalDateTime` Without a Policy

Java's `LocalDateTime.atZone(zone)` applies default resolution rules for gaps and overlaps—shifting gap times or picking an offset on overlaps. When scheduling requires precision, define an explicit policy: reject, pick earlier/later offset, or require the client to supply an offset.

### 34.2. Checking Valid Offsets

```java
import java.time.*;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");
ZoneRules rules = zone.getRules();

LocalDateTime gap =
    LocalDateTime.of(2026, 3, 8, 2, 30);
List<ZoneOffset> gapOffsets = rules.getValidOffsets(gap);
// Expected: 0 offsets (non-existent local time)

LocalDateTime overlap =
    LocalDateTime.of(2026, 11, 1, 1, 30);
List<ZoneOffset> overlapOffsets =
    rules.getValidOffsets(overlap);
// Expected: 2 offsets (repeated local time)
```

### 34.3. Testing Scheduling Semantics

If a user schedules `01:30` on DST fall-back day, an API receiving `2026-11-01T01:30` without a zone offset cannot determine a unique `Instant`. Test the contract: reject, prompt for offset, or apply documented policy.

### 34.4. A Day of 23 or 25 Hours

```java
import java.time.*;

ZoneId ny = ZoneId.of("America/New_York");

Duration springDay = Duration.between(
    LocalDate.of(2026, 3, 8).atStartOfDay(ny).toInstant(),
    LocalDate.of(2026, 3, 9).atStartOfDay(ny).toInstant()
);

Duration fallDay = Duration.between(
    LocalDate.of(2026, 11, 1).atStartOfDay(ny).toInstant(),
    LocalDate.of(2026, 11, 2).atStartOfDay(ny).toInstant()
);

// Expected: springDay = 23 hours, fallDay = 25 hours.
```

Never rely on the test host's default timezone or unrecorded tzdata versions; for future appointments, timezone rule updates can also shift expected behavior.

## 35. Date-Only and `LocalDate` Are Not UTC Midnight Timestamps

Fields like:

```json
{
  "birthDate": "1997-02-01",
  "accountingDate": "2026-11-14",
  "appointmentLocalDate": "2026-11-16"
}
```

are **calendar dates**, not necessarily unique instants on the timeline.

### 35.1. A Common Bug

An app stores a `LocalDate` as `2026-11-14T00:00:00Z`, and a frontend in a negative UTC offset displays `2026-11-13`. When a field is date-only, transmit `YYYY-MM-DD` or an equivalent date type rather than forcing it through a UTC instant for display.

### 35.2. When an Instant Is Truly Needed

An appointment at 09:00 in Hanoi requires `ZoneId=Asia/Ho_Chi_Minh` and conversion rules to `Instant`. An event `createdAt` requires `Instant` directly.

### 35.3. Leap Days and Month Ends

- `2024-02-29` is a valid `LocalDate`.
- `2026-02-29` is invalid.
- `2026-01-31.plusMonths(1)` applies calendar clamping rules.
- `Period.ofMonths(1)` differs from `Duration.ofDays(30)`.

Test according to whether the domain specifies "add one calendar month" or "add $30 \times 24$ hours," never mixing the two.

## 36. TTL in DynamoDB: Epoch Seconds, Not Milliseconds

DynamoDB Time to Live (TTL) requires a **Number attribute holding Unix epoch time in seconds** per service design. A classic bug is writing epoch milliseconds instead.

### 36.1. Computing TTL in the Right Unit in Java

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class TtlCalculator {
    public static long expiresAtSeconds(
        Clock clock,
        Duration ttl
    ) {
        Instant now = Instant.now(clock);
        return now.plus(ttl).getEpochSecond();
    }
}
```

### 36.2. Wall-Clock-Independent Test

```java
import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;

class TtlCalculatorTest {
    @Test
    void addsMinutesInSeconds() {
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-14T00:00:00Z"),
            ZoneOffset.UTC
        );

        long value = TtlCalculator.expiresAtSeconds(
            fixed, Duration.ofMinutes(15)
        );

        assertEquals(
            Instant.parse("2026-11-14T00:15:00Z")
                .getEpochSecond(),
            value
        );
    }
}
```

### 36.3. DynamoDB TTL Deletion Is Asynchronous

DynamoDB background TTL deletion carries no SLA to purge items at the exact `expiresAt` second like a synchronous delete; expired items can still be returned after the TTL timestamp before sweeping completes.

Therefore, if tokens must not be accepted past expiry, **the read path must check `expiresAt <= now` itself** and fail closed. Never treat "not yet purged by DB" as proof of validity.

### 36.4. Test TTL Across All Layers

- Stored epoch is in seconds.
- Queries read numeric type.
- Application rejects expired records.
- Background deletion is eventual.
- Stream events clean up derived projections where needed.
- Backup/restore never resurrects expired access.
- Clock skew and security tolerances match policy.

## 37. Cassandra TTL and Redis Expiration

### 37.1. Cassandra TTL

Cassandra TTL applies in seconds per supported operations/schemas. A cell or row can expire logically before compaction removes tombstones. Test:

- `TTL=0` or omitted TTL per engine version semantics.
- Whether updates replace or preserve existing TTL as intended.
- Missing cell vs. expired value.
- Tombstones and reconciliation when a replica goes offline.
- Read consistency levels and clock skew.
- Whether restoring an old snapshot resurrects expired values.

Never measure TTL correctness solely by "disk files shrank," since compaction and logical visibility are separate mechanisms.

### 37.2. Redis Expiration

Redis supports expiration in seconds or milliseconds depending on the command:

```text
EXPIRE session:abc 900
PEXPIRE session:abc 900000
TTL session:abc
PTTL session:abc
```

Commonly, `TTL` returns:

- `-2` if the key does not exist.
- `-1` if the key exists with no expiration.
- Non-negative remaining seconds (for `TTL`).

Do not confuse `TTL=0` (sub-second remaining) with a definitely deleted key; expiration has engine-specific resolution and scheduling behavior.

### 37.3. Cache TTL and Security Expiry

If a token expires at 10:00, even if the Redis key lingers due to lazy expiration or a bug, the API must still reject the token based on authoritative expiry time. Security invariants must never rely solely on background eviction.

### 37.4. Restoring Backups

TTL keys inside a snapshot may already be expired relative to restore time and disappear when restored hours or days later. Tests must distinguish **expected expiration** from **unintended data loss**.

## 38. Distributed Clocks, Clock Skew, and Event Ordering

NoSQL clusters span multiple machines; node clocks can drift relative to each other.

### 38.1. Timestamps Are Not Universal Sequence Numbers

Two events with `createdAt`:

```text
A: 10:00:00.100Z
B: 10:00:00.099Z
```

do not guarantee B occurred causally before A if clocks are skewed. When ordering matters, use commit indexes, log offsets, revisions, causal metadata, or an appropriate protocol.

### 38.2. Conditional Last-Write-Wins

Some engines/conflict strategies use timestamps to pick winners. Clock skew can give a newer write a lower timestamp than an older write or vice versa. Test concurrent updates and engine consistency semantics explicitly; never use `updatedAt` as a CAS token unless the contract genuinely supports it.

### 38.3. Never Blindly Trust Client-Provided Timestamps

A user can submit `createdAt` far in the future. If a field represents server creation time, the server must generate or validate it. Keep `clientEventTime` distinct from `receivedAt` / `committedAt`.

### 38.4. Measure Elapsed Durations with a Monotonic Clock

`Instant.now()` works for wall-clock timestamps, whereas measuring timeouts and latencies inside a JVM should use monotonic time such as `System.nanoTime()` (or duration APIs built on it) to stay immune to wall-clock jumps and NTP adjustments.

### 38.5. Backup and CDC Timestamps Have Provenance

Do not assume every `event.timestamp` is source commit time. It could be emission time, broker ingestion time, or processing time. Freshness and RPO tests must state the exact clock source and scope.

## 39. Testing Time with Fixed Clocks

Services calling `Instant.now()` inside every method are hard to test at boundaries; inject `Clock` instead.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class TokenPolicy {
    private final Clock clock;

    public TokenPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isValid(Instant expiresAt) {
        Objects.requireNonNull(expiresAt);
        return Instant.now(clock).isBefore(expiresAt);
    }

    public Instant newExpiry(Duration ttl) {
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("Positive TTL required");
        }
        return Instant.now(clock).plus(ttl);
    }
}
```

### 39.1. Boundary Unit Tests

```java
import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;

class TokenPolicyTest {
    @Test
    void expiresExactlyAtBoundary() {
        Instant t = Instant.parse("2026-11-14T10:00:00Z");
        TokenPolicy policy = new TokenPolicy(
            Clock.fixed(t, ZoneOffset.UTC)
        );

        assertTrue(policy.isValid(t.plusNanos(1)));
        assertFalse(policy.isValid(t));
        assertFalse(policy.isValid(t.minusNanos(1)));
    }
}
```

A policy may allow a grace period for clock skew in certain workflows, but it must be explicitly specified. Never introduce accidental grace windows when security requires exact expiration.

### 39.2. Test Across Different Timezones

With the same `Instant` fixture, execute logic with `businessZone` set to `Asia/Ho_Chi_Minh` and `America/New_York`; derived `LocalDate`/day buckets may shift while the underlying `Instant` remains identical.

### 39.3. Avoid Flaky Tests

Never write:

```java
Thread.sleep(1000);
assertEquals(0, ttl(...));
```

expecting deterministic behavior across every CI runner. Use a fake `Clock` for domain expiry logic, and bounded polling with tolerances matching documented engine delays for DB TTL integration tests.

## 40. Date/Time and TTL Test Matrix

| Scenario | Data | What Must Be Verified |
|---|---|---|
| ISO with Z | `2026-11-14T08:30:00Z` | Parsed to exact `Instant` |
| ISO with offset | `2026-11-14T15:30:00+07:00` | Equivalent `Instant` |
| Missing zone | `2026-11-14T08:30:00` | Reject or apply local contract |
| Date-only | `2026-11-14` | Never shifted to wrong calendar day |
| Micro/nano precision | `.123456789Z` | Storage precision / normalization |
| 1970 boundary | Epoch `-1/0/+1` | No unit or sign bugs |
| Epoch seconds vs. millis | `17946...` | Schema unit enforced |
| DST spring gap | New York `2026-03-08 02:30` | Reject/resolve per policy |
| DST fall overlap | New York `2026-11-01 01:30` | Offset ambiguity handled |
| Local day query | `2026-11-14` in Vietnam | Correct UTC range |
| Start/end boundaries | Event right on `endExclusive` | Not double-counted across days |
| Month end | Jan 31 + 1 month | Calendar semantics |
| Leap dates | `2024-02-29`, `2026-02-29` | Valid/invalid handled |
| Future dates | `2100` or `9999` | Range/format/DB limits |
| Historical dates | Pre-1970 | Negative epoch conversion |
| TTL just before expiry | `expiresAt = now + 1 ns` | Still valid per app |
| TTL at exact expiry | `expiresAt = now` | Expired per app |
| Async DB TTL | Expired item still stored | Read path fails closed |
| Redis TTL `-1`/`-2` | No expiry vs. missing | Never conflated |
| Cassandra tombstone | Expired cell + replica lag | Never resurrected |
| Backup/restore | Old snapshot + later delete | No stale permissions/data |

### 40.1. Verify Timestamp Type and Precision Against Real Storage

An `Instant.parse` unit test does not prove BSON `Date` or Cassandra `timestamp` kept precision. Run integration write–read and CDC–restore tests.

### 40.2. Test Sorting and Range Queries

Seed records right before, right at, and right after `startInclusive` and `endExclusive`; verify queries return exact matches, avoid cross-day duplication during pagination, and handle fractional nanoseconds properly.

### 40.3. Test Clock Skew and Timeouts

If the application accepts client-supplied timestamps, test fixtures skewed by $\pm 5$ minutes per policy to verify rejection, clamping, or explicit separation of `clientEventTime` from `serverReceivedTime`.

## 41. Layered Testing Strategy

A strong suite avoids cramming everything into heavy E2E tests while also refusing to rely solely on mocked repositories.

| Layer | What Must Be Proven | Tools / Techniques |
|---|---|---|
| **Unit** | Presence mapping, validation, `BigDecimal` math, date conversion | JUnit 5, Jackson, `java.time` |
| **Serialization contract** | JSON absent/null/type/precision on the wire | Real `ObjectMapper` config, golden fixtures |
| **Repository integration** | Driver emits exact BSON/`AttributeValue`/CQL/Redis types | Test database instance |
| **Query/index integration** | `$exists`, condition expressions, ranges, unique indexes, TTL | Real indexes and schemas |
| **Service integration** | Create/PATCH/upsert API preserves state semantics | HTTP tests + DB container/emulator |
| **Event contract** | Producer/consumer preserve decimal/date/null semantics | Schema registry / CDC fixtures |
| **End-to-end** | API → source → events → read model → API accuracy | Staging/test environment |
| **Restore/migration** | Backups, schema versions, deletion histories | Isolated restore/replay |
| **Concurrency** | CAS, retries, idempotency protect integrity | Parallel clients, fault injection |
| **Property-based** | Wide domain coverage, invariants, roundtrips | jqwik / QuickTheories / custom generators |

### 41.1. Unit Tests Do Not Prove Persistence

In-memory `BigDecimal.add` can pass while the MongoDB codec writes a `Double`. Run real-driver write–read tests with actual collection validators and index definitions.

### 41.2. Emulators Are Not Full Cloud Services

DynamoDB Local validates expressions and serialization well, yet does not reproduce all IAM policies, background TTL scheduling, transaction limits, Streams, or production throttling. Likewise, standalone Redis does not reproduce Redis Cluster slot routing.

### 41.3. Multi-Node Staging for Consistency and Tombstones

Single-node Cassandra tests cannot prove tombstone repair or consistency-level behavior across replica lag. Those require multi-node test clusters, fault injection, and documented test scope.

### 41.4. Driver Configuration Is Part of the Test

Running tests with default codecs/serializers that differ from production hides bugs. Pin versions, indexes, schema validators, credentials, read/write concerns, consistency levels, timezone settings, and TTL policies in integration suites.

## 42. Property-Based Testing for Missing, Null, Numerics, and Dates

Instead of 10 static examples, property-based tests explore broad combinations across input domains.

### 42.1. Presence Generator

```text
FieldState<T> =
  Missing
  | ExplicitNull
  | Value(T)
```

Also generate:

- Missing parent and missing child.
- Explicit-null parent and explicit-null child.
- Empty array/object/string.
- Boolean `false`/`true`.
- Zero/negative/positive.
- Boundary-length strings and Unicode.

**Property:** For PATCH, a missing field leaves business state unchanged. Explicit `null` enforces the exact clear/reject contract. Concrete values validate and persist accurately.

### 42.2. Numeric Generator

Vary `BigDecimal` across sign, precision, scale, integer digits, exponent, fractional digits, currency, and rounding cases—weighting boundaries heavily:

- `0`, `-0` (where representable), $\pm 1$.
- `0.1`, `0.2`, `0.3`.
- `.005`, `.015`, `.025`, `.995`.
- Schema maximums.
- $2^{31}$ / $2^{53}$ / $2^{63}$ boundaries.
- 34/35 significant digits (`Decimal128`).
- 38/39 significant digits (DynamoDB).
- Very small positive numbers.

**Property:** Any value within storage limits encodes and decodes with exact logical value; anything outside limits fails cleanly with zero silent truncation.

### 42.3. Date/Time Generator

- Random `Instant` across supported ranges.
- Random `ZoneId` and `LocalDate`.
- DST gap/overlap fixtures.
- Leap days and month ends.
- Exact expiry boundaries.
- Fractional nanoseconds.
- Pre- and post-Unix epoch.
- Multiple offset variants for the same `Instant`.

**Property:** Converting an `Instant` to a zone and back preserves the exact instant; `LocalDateTime` without a zone does not guarantee a unique roundtrip.

### 42.4. Never Reuse Implementation Code as the Oracle

If both the serializer and the test expectation call the same buggy helper, property tests pass falsely. Derive expectations from independent references—such as precomputed UTC intervals or minor units parsed from exact decimal strings.

### 42.5. Shrinking and Reproducibility

On failure, save the seed and shrunk input; log typed values, schema versions, and timezones without leaking PII. A rare 35-digit precision bug is actionable only when reproducible.

## 43. Golden Fixtures and Versioned Contracts

NoSQL schema evolution means old records, new records, and events from different service versions coexist.

### 43.1. A Golden Fixture Set

```json
{
  "schemaVersion": 1,
  "orderId": "OLD-01",
  "amount": 199.9
}
```

```json
{
  "schemaVersion": 2,
  "orderId": "NEW-01",
  "amount": "199.90",
  "currency": "USD",
  "createdAt": "2026-11-14T08:30:00Z"
}
```

These records **cannot be treated as equivalent** without a migration contract explaining v1's numeric `amount` and currency source. Upcaster tests must clarify whether missing `currency` in v1 has a proven default or triggers unknown/rejection.

### 43.2. Scenarios to Retain

- v1 missing a field because the schema lacked it.
- v2 field explicitly `null` because a user cleared it.
- v2 `amount` stored as an exact decimal string.
- v3 changing a date from timestamp to `LocalDate`.
- v3 altering defaults.
- Legacy documents holding wrong types from historical bugs.
- CDC events using an older schema while the DB upgraded.

### 43.3. Key Rule for Backward Compatibility

Never use a default to erase the historical meaning of "missing" when old records never captured that value. If a migration must backfill a value, record provenance/audit or mark `source=INFERRED` per domain rules.

### 43.4. Testing Rolling Deployments

During rollouts, old-writer/new-reader and new-writer/old-reader pairs coexist and may interpret nulls, dates, and decimals differently. Contract tests must validate all supported compatibility pairs—not just the new version talking to itself.

### 43.5. Event Schemas for Logical Decimals and Dates

Avro, Protobuf, and JSON Schema encode decimals and timestamps via differing logical types or conventions. Producers and consumers must align on units, precision, scale, nullability, and defaults. Test real wire payloads, not only Java getters.

## 44. Testing Queries, Sorting, Indexes, and Aggregations

Writing a value accurately and querying it wrongly is still a correctness failure.

### 44.1. Presence Filters

Test MongoDB:

- `field=null`.
- `$exists: false`.
- `$exists: true`.
- `$type: 10`.
- `$ne: null`.
- Nested and multikey fields.

Test DynamoDB:

- `attribute_exists`.
- `attribute_not_exists`.
- `attribute_type=NULL`.
- Numeric comparisons on type `N`.
- `UpdateExpression` `SET` vs. `REMOVE`.

Test Cassandra:

- Reading null/absent cells.
- Driver `unset` vs. `setToNull` mutations.
- TTL-expired cells.
- Read consistency under replica lag.

Test Redis:

- `GET` missing vs. empty string.
- `HGET` missing hash field.
- Expired/evicted key behavior.
- Numeric parsing of Redis strings.

### 44.2. Monetary Range Queries

Given values `-1`, `0`, `2`, `9`, `10`, `10.01`, `100`, filtering `[9, 11)` must return `9`, `10`, `10.01` under numeric ordering. If stored as strings, lexicographic order breaks this.

### 44.3. Date Range Queries

Given timestamps:

```text
start - 1ns
start
start + 1ns
end - 1ns
end
end + 1ns
```

Under `start <= timestamp < end`, only records inside the interval match; if storage precision is milliseconds, use representable fixtures or normalize explicitly rather than asserting nanosecond boundaries on a millisecond DB.

### 44.4. Index Uniqueness with Null

Unique indexes permit or forbid multiple missing/null documents depending on the engine and index options. Test multi-record inserts/upserts, parallel writes, and expected exceptions rather than only reading index definitions.

### 44.5. Aggregations with Missing / Null

`COUNT`, `SUM`, and `AVG` handle missing and null differently across engines. Define expectations explicitly:

```text
values: [missing, null, 0, 10]
countPresent?
countNonNull?
sumNumeric?
averageNumeric?
```

Never return `10 / 4` if the domain requires averaging only valid non-null values; define the denominator explicitly and test engine behavior.

## 45. Concurrency and Idempotency with Nullable Fields

Single-threaded tests can pass while concurrent updates lose data.

### 45.1. Serialization-Induced Lost Updates

T1 reads:

```json
{"version":5,"note":"A","discount":null}
```

T2 updates `note` to `"B"` and bumps `version=6`. T1 updates `discount=0` via a **full document replace** based on version 5, wiping `note="B"` unless guarded by CAS.

### 45.2. Required Tests

- Read record at version 5.
- Two clients patch distinct fields concurrently.
- Repository enforces conditional version / ETag / CAS.
- Stale updates fail or retry with domain-compliant merge rather than silently overwriting.
- Presence of untouched fields remains preserved.

### 45.3. Idempotency When Clearing Fields

A request to clear `note` may retry after a timeout. While unsetting is usually state-idempotent, audit trails, events, or billing side effects may duplicate. Guard with operation IDs and inbox/outbox deduplication where required.

### 45.4. TTLs and Concurrent Refresh

One client reads a token near expiry while another refreshes expiry. Test ordering and conditional writes; never use `now` from two skewed hosts as a CAS token when the protocol needs a sequence or version.

### 45.5. Decimal Increments

Use atomic updates or transactions instead of client-side read-modify-write for balances. Test multiple concurrent increments summing accurately, including retries after unknown outcomes. Exact decimal types alone do not prevent lost updates.

## 46. CDC, Cache, and Read-Model Verification

A subtle failure occurs when MongoDB stores exact `Decimal128` and `BSON Date`, yet a search projector turns:

```text
decimal 199.90 -> floating 199.9
Instant 08:30:00.123Z -> local time 15:30:00 without zone
explicit-null -> missing
```

### 46.1. Producer–Consumer Tests

Fix event IDs, aggregate revisions, and schema versions. For each fixture, assert:

- Producer serialized exact type and precision.
- Consumer deserialized exact type and precision.
- Target persisted exact presence, type, and value.
- Duplicate events cause zero extra effects.
- Out-of-order events never overwrite newer revisions.
- Delete events prevent resurrection.

### 46.2. Cache Invalidation

When the source PATCHes `note=null`, cache invalidation/reload must preserve the null/absent contract. If Redis uses sentinel strings, verify sentinels cannot collide with valid values.

### 46.3. Search Index Mapping

Date timezones/precision, numeric mappings (integer vs. float vs. `scaled_float`), and null indexing rules can diverge from the source. Test search queries and filters, not just returned JSON documents.

### 46.4. Backup / Restore

Seed fixtures before backup and restore into a sandbox. Test presence, null, decimal precision, dates, TTLs, and post-backup deletions. If a restore brings back a privacy-deleted record, suppression/version policies must block visibility.

### 46.5. Snapshot / Cutoff Alignment

Compare source and target at the same source watermark/snapshot. If CDC is still lagging, a difference may be lag rather than a serialization bug; record `sourceVersion`, `targetVersion`, and the cutoff.

## 47. Shared Reusable Fixture Set Across Layers

A shared catalog covering key states:

| Fixture ID | Field | Logical Value | Target Property |
|---|---|---|---|
| `F01` | `note` | Missing | Distinct from null |
| `F02` | `note` | Explicit null | Preserve / clear |
| `F03` | `note` | Empty string | Distinct from missing |
| `F04` | `discount` | Exact zero | `0` is not null |
| `F05` | `amount` | `0.10` | Binary float test |
| `F06` | `amount` | `999999999999.99` | Large decimal |
| `F07` | `amount` | `10.005` | Rounding policy |
| `F08` | `quantity` | `long` overflow boundary | Reject / `BigInteger` |
| `F09` | `eventId` | `9007199254740993` as string | JS-safe roundtrip |
| `F10` | `createdAt` | `2026-11-14T08:30:00.123456789Z` | Precision |
| `F11` | `createdAt` | `2026-11-14T15:30:00+07:00` | Equivalent `Instant` |
| `F12` | `deliveryDate` | `2026-11-14` | Date-only |
| `F13` | `appointment` | NY DST gap | Invalid local time |
| `F14` | `appointment` | NY DST overlap | Ambiguous local time |
| `F15` | `expiresAt` | `now - 1ns` | Expired |
| `F16` | `expiresAt` | `now` | Exact boundary |
| `F17` | `expiresAt` | `now + 1ns` | Still valid |
| `F18` | `note` | Nested object missing parent | Dot path |
| `F19` | `amount` | Wrong type `"not-number"` | Reject |
| `F20` | `deletedAt` | Past deletion | No resurrection |
| `F21` | `currency` | Missing legacy record | Migration oracle |
| `F22` | `metadata.tags` | Empty array | Empty vs. null |
| `F23` | `quantity` | Negative zero text | Normalization |
| `F24` | `eventTime` | Pre-1970 | Signed epoch |

### 47.1. Golden Inputs and Outputs

Record input JSON, expected parsed state, expected DB type, expected query matches, expected API output, and expected event projection per fixture. Document timezone and precision normalizations right in the fixture contract.

### 47.2. Never Copy Production PII into Fixtures

Use synthetic IDs, amounts, dates, and masked data. Testing missing fields, decimals, and dates almost never requires real customer records; prioritize reproducibility.

## 48. Observability and Production Investigation

No test suite predicts every legacy anomaly. In production, telemetry surfaces emerging data-contract failures:

- Rate of documents missing required fields by schema version.
- Rate of explicit nulls.
- Numeric parsing, overflow, and rounding rejections.
- Unexpected BSON types or DynamoDB `AttributeValue` types.
- Java JSON codec mapping failures.
- Events with source/target decimal mismatches.
- Invalid or ambiguous datetime inputs.
- Skewed date-range query outputs.
- Expired TTL keys still being authorized.
- CDC schema incompatibilities.
- Backup/restore checksum mismatches.
- Duplicate or out-of-order events.
- Records with implausible future `updatedAt` timestamps.
- Tenant data-isolation failures.

### 48.1. Never Log Sensitive Raw Values

A structured validation log:

```json
{
  "event.name": "DATA_CONTRACT_VALIDATION_FAILED",
  "field": "amount",
  "reason": "PRECISION_EXCEEDED",
  "schema_version": 3,
  "db.system": "dynamodb",
  "operation_kind": "create_order"
}
```

Never log tokens, emails, full order payloads, or payment details just to debug an oversized decimal.

### 48.2. Separate Business Rejections from Infrastructure Failures

An HTTP 422 for invalid decimal precision is application validation. A DynamoDB timeout is infrastructure. Never lump both into one undifferentiated `DB_ERROR` metric.

### 48.3. Correlate via Operation IDs

When failures appear downstream in CDC projections, capture trace ID, event ID, operation ID, schema version, source version, target version, and watermark—not merely timestamps.

## 49. Common Anti-Patterns

| Anti-Pattern | Consequence | Better Practice |
|---|---|---|
| Using `Optional` for both missing and explicit null | Conflates two states | Presence-aware patch type |
| Sharing boxed null for create defaults and PATCH | Accidentally clears fields | Separate operation contracts |
| Defaulting missing `amount=0` | Turns unknown into free money | Required validation / migration |
| Using `hasNonNull` to detect PATCH fields | Ignores explicit-null clears | `has` + `isNull` |
| Using `$set: null` instead of `$unset` | Leaves present-null affecting queries/indexes | Pick the exact operator |
| Querying Mongo `{field:null}` for explicit nulls | Also matches missing fields | `$type: 10` |
| Using DynamoDB `attribute_exists` for non-null | `NULL` still exists | Check type + contract |
| Treating Cassandra `UNSET` as `null` | Deletes/preserves cells wrongly | Separate bound variables |
| Treating Redis `nil` as source missing | Confuses cache miss/TTL | Source fallback |
| Storing money in `double` | Precision and rounding bugs | `BigDecimal` / `amountMinor` |
| `new BigDecimal(0.1)` | Binary expansion noise | Parse decimal text |
| Using `BigDecimal.equals` for numeric checks | Scale causes false mismatches | `compareTo` for numeric equality |
| Omitting rounding mode | Inconsistent results or exceptions | Explicit rounding contract |
| Sending integer IDs $> 2^{53}$ as JSON numbers | JS corrupts identity | Strings / precise encoding |
| Storing BSON `Double` for money | Approximate decimals | `Decimal128` / `long` |
| Sending >38-digit `BigDecimal` to DynamoDB | Rejections / invalid values | Precision validation |
| Storing numeric amounts as strings and sorting lexically | Broken range queries | Typed numeric / index |
| Using timestamp strings without timezones | Instant shifts across hosts | ISO offset/`Z` or typed timestamps |
| Storing birthdays as UTC midnight | Shifts displayed date | `LocalDate` |
| Relying on default JVM timezone | Works on one machine only | Explicit `ZoneId` / `Clock` |
| Adding 24h for every calendar day | Breaks across DST | Next `LocalDate` start |
| Parsing DST gap/overlap without policy | Wrong appointments | Valid offset checks |
| Writing epoch millis to DynamoDB TTL | Wrong expiration | Epoch seconds |
| Assuming TTL jobs delete at exact expiry | Expired tokens accepted | Validate expiry on read path |
| Using `Thread.sleep` for ms-exact TTL tests | Flaky CI | Fixed `Clock` / bounded polling |
| Comparing JSON strings to check `Instant` equality | Differing offsets fail | Parse `Instant` |
| Unit-testing without driver tests | Persistence type loss | Real DB integration tests |
| Checking only row counts after restore | Misses missing/duplicate rows | IDs, revisions, checksums |
| Rebuilding indexes with new serializer untested | Read-model drift | End-to-end fixtures |
| Skipping mixed schema versions | Legacy data fails | Golden fixtures / upcasters |
| Using timestamps as idempotency keys | Duplicates on retries | Stable operation IDs |
| Logging PII in validation errors | Data leak | Safe structured telemetry |

## 50. Six Real-World Failure Investigations

### 50.1. PATCH Wipes Notes When Client Omits the Field

**Symptom:** A user updates delivery status, and `note` turns into `null`.

**Path:**

```text
PATCH {"status":"READY"}
   -> Jackson DTO {status="READY", note=null}
   -> repository builds $set {status:"READY", note:null}
   -> MongoDB stores explicit-null
```

**Root cause:** DTO collapsed absent and explicit null; update builder updated every DTO property.

**Required test:** Given `note="Morning delivery"`, PATCHing only `status` leaves `note` untouched. If clearing `note` is permitted, explicit `null` emits `$set` or `$unset` per contract; otherwise reject.

**Fix:** Presence-aware parser, update operations emitted only for supplied fields, optimistic locking on concurrent updates, and real repository tests.

### 50.2. A Free Item Becomes "Price Missing"

**Symptom:** API errors on 100%-discounted items due to:

```javascript
if (!item.amount) {
  throw new Error("amount missing");
}
```

**Root cause:** JavaScript truthiness conflates `0` with missing, `null`, `NaN`, and `""`.

**Required test:** `amount=0` succeeds when domain permits; missing/`null` rejects or follows its own state; whether `"0"` is accepted follows the input schema.

**Fix:** Check **presence and type** explicitly before checking numeric domain bounds; never use truthiness as schema validation.

### 50.3. Tiny Monetary Discrepancies Between DB and Reports

**Symptom:** MongoDB source holds `Decimal128`, an event projector emits JSON numbers, and warehouse totals differ slightly.

**Possible causes:** CDC serializer coerced `Decimal128` to `double`; frontend/warehouse aggregated via binary float; rounding occurred at different steps; target schema used float.

**Required test:** Fixtures `0.10`, `0.20`, `10.005`, and 18–34 significant digits; verify typed logical values at every boundary rather than checking only the final sum once.

**Fix:** Decimal logical types or decimal strings on the wire, `BigDecimal`/minor-units in Java, explicit currency/scale rounding contracts, and exact numeric target columns.

### 50.4. End-of-Day Orders Shift to the Next Day

**Symptom:** A November 14 Vietnam-time report omits orders placed at 00:30 on the 14th while UTC dashboards match.

**Root cause:** Query bounded by UTC midnight instead of local business day; or ISO timestamps with offsets were parsed into zoneless `LocalDateTime`.

**Required test:** An order at `2026-11-13T17:30:00Z` must fall inside `2026-11-14` for `Asia/Ho_Chi_Minh`; an order right on `endExclusive` must be excluded.

**Fix:** Compute UTC windows from `LocalDate` + `ZoneId`, use start-inclusive/end-exclusive ranges, and test cross-zone boundaries.

### 50.5. Expired Token Still Accepted

**Symptom:** DynamoDB TTL timestamp has passed, yet `GetItem` still returns the item and the API grants access.

**Root cause:** Relying on background TTL deletion for authorization instead of comparing `expiresAt` against the server clock.

**Required test:** Fixed `Clock` at the exact expiry boundary while the expired item still sits in the sandbox DB. The API must reject it regardless of whether background deletion has run.

**Fix:** Enforce expiry checks on the read path per policy, treating DB TTL strictly as storage cleanup; verify epoch seconds and clock skew.

### 50.6. Backup Restore Resurrects Deleted Customer Data

**Symptom:** Restoring a backup taken before a deletion request causes an old account to reappear in a read model.

**Root cause:** The restore pipeline failed to replay deletion ledgers/tombstones, and the serving layer ingested stale records without visibility checks.

**Required test:** Synthetic deletion event with a version higher than the backup snapshot; restore in sandbox → replay suppressions → queries and APIs must not surface the deleted record.

**Fix:** Version-aware restore/reconciliation, deletion ledger retention, fail-closed serving gates, and CDC no-gap verification.

## 51. Practice Exercises

### Exercise 1 — Distinguishing Missing and Null

Given two JSON payloads:

```json
{}
```

```json
{"discount":null}
```

**Task:** Describe differences across create, PATCH, MongoDB, and DynamoDB; when is collapsing the two states acceptable?

### Exercise 2 — Empty Is Not Missing

Compare `nickname=""`, `nickname=null`, and missing `nickname`.

**Task:** Design a coherent API contract; build a table of create/replace/PATCH operations and expected final states.

### Exercise 3 — Jackson Presence

Given `{}`, `{"note":null}`, and `{"note":"A"}`:

**Task:** Write parsing logic with `JsonNode.has/get/isNull`, and explain why `hasNonNull` cannot determine PATCH presence.

### Exercise 4 — JSON Merge Patch vs. JSON Patch

**Task:** If you genuinely need to store BSON explicit `null` (without removing the field), explain why you must choose appropriate API semantics rather than assuming RFC 7396 `null` stores `null`.

### Exercise 5 — MongoDB Queries for Missing/Null

A collection has documents missing `discount`, with `discount: null`, and with `discount: 0`.

**Task:** Write queries matching missing+null, explicit-null only, missing only, and field-present. Predict matching counts for each query.

### Exercise 6 — MongoDB Mutations

A record has `note="A"`. Compare `$set: {note: null}`, `$unset: {note: ""}`, and a PATCH body omitting `note`.

**Task:** Show expected `$exists` / `$type` results after each case.

### Exercise 7 — Unique Indexes

Business rules require `email` to be unique only when present and a non-null string.

**Task:** Design the MongoDB index/validation strategy and negative tests for missing, null, duplicate, and wrong-type values.

### Exercise 8 — DynamoDB `NULL`

DynamoDB item A lacks `discount`, item B has `{"NULL":true}`, and item C has `{"N":"0"}`.

**Task:** Use `attribute_exists`, `attribute_not_exists`, and `attribute_type` to distinguish all three without coercing any to `0`.

### Exercise 9 — DynamoDB `if_not_exists`

An item contains explicit-null `discount`.

**Task:** Analyze what happens in an update expression using `if_not_exists`; why does the fallback not always execute?

### Exercise 10 — Cassandra `UNSET`

A prepared statement has an optional `note` column.

**Task:** Distinguish binding `unset` vs. `setToNull`; describe cell/tombstone effects and design an integration test.

### Exercise 11 — Redis Missing Keys

`GET` returns `nil`, empty string `""`, or `"null"`.

**Task:** Design an encoder/decoder contract preserving application states without sentinel collisions.

### Exercise 12 — Decimal Arithmetic

Compute `0.1 + 0.2` using Java `double` vs. `BigDecimal` from strings.

**Task:** Explain binary representation error and choose the proper comparator for money.

### Exercise 13 — `BigDecimal` Equality

Compare `BigDecimal("1.0")` and `BigDecimal("1.00")`.

**Task:** Contrast `equals` and `compareTo`; when must scale be tested as an invariant?

### Exercise 14 — Rounding

Price `10.005` must be stored to 2 decimal places.

**Task:** Compute results under at least two rounding modes and write tests enforcing the policy mode.

### Exercise 15 — Minor Units

A currency has `fractionDigits=2`. Inputs: `123.45`, `123.456`, and a value exceeding `long`.

**Task:** Write tests for `MoneyCodec.toMinorUnits` rejecting fractional minor units and overflows.

### Exercise 16 — JavaScript $> 2^{53}$

A REST API returns integer ID `9007199254740993` as a JSON number.

**Task:** Demonstrate the precision loss in JS `Number` and design a response schema preserving the ID.

### Exercise 17 — MongoDB Numeric Types

A collection holds `Int32(1)`, `Int64(1)`, `Double(1.0)`, and `Decimal128("1.00")`.

**Task:** Design type-identity, serialization, and precision tests; propose a canonical monetary schema.

### Exercise 18 — DynamoDB 38-Digit Precision

Decimal inputs carry 37, 38, and 39 significant digits.

**Task:** Define validation boundaries and integration tests preventing silent rounding of invalid values.

### Exercise 19 — Cassandra `decimal`/`varint`

A CQL table defines `decimal amount` and `varint counter`.

**Task:** Map to Java types; test large/negative values and aggregate return types.

### Exercise 20 — Lexical Sort Queries

A read model stores `amount` as strings: `"2"`, `"9"`, `"10"`, `"100"`.

**Task:** Compare string vs. numeric ordering and design a numeric key or encoding for accurate range queries.

### Exercise 21 — `Instant` with Offsets

Compare `2026-11-14T08:30:00Z` and `2026-11-14T15:30:00+07:00`.

**Task:** Verify via `Instant` and explain why raw string comparison fails.

### Exercise 22 — `LocalDate` and Vietnam Time

Compute the UTC interval for `2026-11-14` in `Asia/Ho_Chi_Minh`.

**Task:** Write a start-inclusive/end-exclusive range query and test boundary events.

### Exercise 23 — DST Gap

A customer schedules `2026-03-08 02:30` in New York.

**Task:** Check valid offsets and choose an API rejection/resolution contract.

### Exercise 24 — DST Overlap

A customer schedules `2026-11-01 01:30` in New York.

**Task:** Identify both valid offsets and explain why `LocalDateTime` alone cannot determine a unique `Instant`.

### Exercise 25 — Storage Precision

Java creates `Instant` `2026-11-14T08:30:00.123456789Z` and writes it to BSON `Date`.

**Task:** Specify expected millisecond-precision readback and write contract tests without asserting intact nanoseconds.

### Exercise 26 — Date-Only

`birthDate="1997-02-01"` was converted to UTC midnight; UIs in negative offsets display the previous day.

**Task:** Redesign the schema and test end-to-end across JSON/Java/NoSQL/frontend.

### Exercise 27 — DynamoDB TTL

A TTL attribute stores epoch milliseconds instead of seconds.

**Task:** Catch the unit error, write `Clock.fixed` tests, and distinguish DB TTL cleanup from security expiry.

### Exercise 28 — Redis TTL

Redis returns `TTL=-2`, `TTL=-1`, and `TTL=0`.

**Task:** Explain each state and why a `sleep(1000)` test is flaky.

### Exercise 29 — Cassandra Tombstones

An optional cell receives `setToNull`, and a long-offline replica later rejoins.

**Task:** Verify replication, tombstone, and repair semantics; never rely on a null query alone as proof of deletion preservation.

### Exercise 30 — CDC Coercing Decimals to `double`

MongoDB source uses `Decimal128`, the event consumer uses JSON `Number`, and the target stores `float`.

**Task:** Build an end-to-end test catching precision loss and propose a suitable schema/serializer.

### Exercise 31 — Schema Evolution

Record v1 omits `currency`, v2 has `currency: null`, and v3 has `currency="USD"`.

**Task:** Design a version-aware upcaster that avoids guessing defaults without business evidence.

### Exercise 32 — Concurrency with PATCH

Two clients concurrently modify different fields on a version-5 record.

**Task:** Combine CAS/version guards with presence-aware patching to prove zero lost updates.

### Exercise 33 — Restore After Privacy Delete

An old backup contains a record deleted from the source.

**Task:** Use a deletion ledger, version checks, and read authorization to prevent resurrection.

### Exercise 34 — Comprehensive Test Plan

A Java app uses MongoDB as source, DynamoDB for inventory, Redis cache, a Cassandra analytics read table, and Kafka CDC.

**Task:** Design fixtures, test layers, precision/NULL/date contracts, same-watermark verifiers, fault injection, TTLs, migrations, metrics, and pass/fail reporting.

## 52. Implementation Checklist

### Presence and NULL

- [ ] Contracts defined for missing, explicit-null, zero, and empty?
- [ ] Required/optional fields specified per operation?
- [ ] Separate semantics for create, replace, upsert, and PATCH?
- [ ] JSON Merge Patch and JSON Patch distinguished?
- [ ] Java DTOs preserve presence where required?
- [ ] `Optional` not relied upon to infer explicit-null?
- [ ] Jackson `has`/`isNull` verified?
- [ ] `NON_NULL` serializers do not drop clear requests?
- [ ] MongoDB `$exists`/`$type`/`$set`/`$unset` tested?
- [ ] DynamoDB `NULL` vs. missing/`if_not_exists` tested?
- [ ] Cassandra `unset` vs. `setToNull`/tombstone tested?
- [ ] Redis `nil` vs. empty/sentinel/TTL tested?
- [ ] Legacy schema defaults grounded in business rules?

### Exact Numerics

- [ ] Domain selects `int`/`long`/`BigInteger`/`BigDecimal`/`double` explicitly?
- [ ] Money avoids binary floating point by default?
- [ ] Currency, units, fraction digits, and rounding modes explicit?
- [ ] `BigDecimal.equals` vs. `compareTo` tested?
- [ ] Overflows tested with `Math.addExact`/`longValueExact`?
- [ ] Numeric boundaries $2^{31}$/$2^{53}$/$2^{63}$ covered?
- [ ] MongoDB BSON numeric types and `Decimal128` tested?
- [ ] DynamoDB Number precision and exponent limits tested?
- [ ] Cassandra `decimal`/`varint` tested?
- [ ] Redis counters, retries, and idempotency tested?
- [ ] API/JSON/JS clients preserve large integer IDs?
- [ ] CDC and read models avoid coercing exact decimals to floats?
- [ ] Numeric range, sort, and aggregate queries accurate?

### Dates and Times

- [ ] `Instant` and `LocalDate` never conflated?
- [ ] Offsets and `ZoneId` preserved/interpreted accurately?
- [ ] Zero dependence on default JVM timezone?
- [ ] UTC / ISO offset equivalence tested?
- [ ] Epoch seconds vs. milliseconds tested?
- [ ] Fractional precision tested across BSON/CQL/storage?
- [ ] Pre-epoch, leap dates, and month ends tested?
- [ ] DST gaps and overlaps tested with IANA zones?
- [ ] Range queries use start-inclusive/end-exclusive intervals?
- [ ] Blind +24h arithmetic avoided for calendar days?
- [ ] `Clock.fixed` used for deterministic expiry tests?
- [ ] DynamoDB TTL epoch seconds and async deletion accounted for?
- [ ] Redis `TTL`/`PEXPIRE` and Cassandra TTL tested?
- [ ] Security expiry enforced on read paths, not just TTL cleanup?
- [ ] Clock skew and timestamp provenance documented?

### Testing Practices

- [ ] Unit tests cover parsers, numerics, and time?
- [ ] Serialization/golden contract fixtures maintained?
- [ ] Real-driver integration tests verify schemas and indexes?
- [ ] Emulator limitations documented?
- [ ] Full E2E tests cover CDC, cache, and read models?
- [ ] Versioned migration and restore tests exist?
- [ ] Property-based boundary generators in place?
- [ ] Concurrency, CAS, retry, and idempotency tests run?
- [ ] Indexes, queries, and aggregations verified with real types?
- [ ] Same-cutoff/version checks used for source-target reconciliation?
- [ ] Privacy deletion and tombstone tests included?
- [ ] Test data synthetic with zero PII?
- [ ] Test failures capture inputs, seeds, and schema versions reproducibly?
- [ ] Expected semantics derived from contracts, not guessed from code?

## 53. References

Verify semantics and APIs against your **exact driver, server, and library versions** when building tests:

- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) — semantics of `null` in merge patches.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) — add/remove/replace operations.
- [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259) — JSON grammar and numeric interoperability.
- [MongoDB — Query for Null or Missing Fields](https://www.mongodb.com/docs/manual/tutorial/query-for-null-fields/) — null equality, `$exists`, `$type`.
- [MongoDB — BSON Types](https://www.mongodb.com/docs/manual/reference/bson-types/) — Int32/Int64/Double/Decimal128/Date.
- [MongoDB — Update Operators](https://www.mongodb.com/docs/manual/reference/operator/update/) — `$set`, `$unset`.
- [MongoDB — Schema Validation](https://www.mongodb.com/docs/manual/core/schema-validation/) — BSON types and required fields.
- [MongoDB — Unique Index Properties](https://www.mongodb.com/docs/manual/core/index-unique/) — missing/null/index constraints.
- [DynamoDB — Naming Rules and Data Types](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.NamingRulesDataTypes.html) — Number/NULL types and limits.
- [DynamoDB — Condition and Filter Expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.OperatorsAndFunctions.html) — `attribute_exists`, `attribute_type`.
- [DynamoDB — Update Expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.UpdateExpressions.html) — `SET`/`REMOVE`/`if_not_exists`.
- [DynamoDB — Time to Live](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html) — epoch seconds and async deletion.
- [AWS SDK for Java 2.x DynamoDB](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/examples-dynamodb.html) — Java SDK data mapping.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL types, TTL, tombstones, and consistency.
- [Apache Cassandra DataStax/Apache Java Driver Documentation](https://docs.datastax.com/en/developer/java-driver/latest/) — prepared/bound statements and null/unset behavior by version.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/) — key expiration.
- [Redis — TTL](https://redis.io/docs/latest/commands/ttl/) — TTL result semantics.
- [Redis — INCRBYFLOAT](https://redis.io/docs/latest/commands/incrbyfloat/) — numeric counter behavior.
- [Java 17 — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html) — exact decimal arithmetic, scale, rounding.
- [Java 17 — java.time](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/package-summary.html) — `Instant`, `LocalDate`, `ZoneId`, `Clock`.
- [Java 17 — Math.addExact](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html) — overflow checks.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — `JsonNode`/serializer configuration.
- [JUnit 5](https://junit.org/junit5/docs/current/user-guide/) — tests, parameterization, assertions.
- [Testcontainers Java](https://java.testcontainers.org/) — integration tests with containerized databases.
- [jqwik](https://jqwik.net/) — property-based testing on the JVM.
- [IANA Time Zone Database](https://www.iana.org/time-zones) — timezone rules.
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — type/range validation and injection safety.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — data representation, consistency, and schema evolution.

Query and driver snippets in this lesson are educational models. As engines evolve, syntax and limits can change; verify against your target version before production use.

## 54. Conclusion

In NoSQL, a valid value is more than plausible-looking JSON. It carries **presence state**, **numeric type**, **precision**, **temporal semantics**, and **update contracts**. A mistake in any layer—client, serializer, Java repository, driver, database, CDC, cache, search, or restore—can distort business data.

Four essential testing pillars:

1. **Missing fields and NULLs:** separate missing, explicit null, empty, and zero; specify create/replace/PATCH/upsert semantics; test MongoDB `$exists/$type/$set/$unset`, DynamoDB `NULL`, Cassandra `UNSET`, and Redis nil/empty.
2. **Exact numerics:** pick `BigDecimal` or integer minor units for money; verify precision, scale, rounding, overflow, and BSON `Decimal128`, DynamoDB `N`, and JS `Number` bounds end-to-end across math, storage, queries, and events.
3. **Dates and times:** use `Instant` for points in time, `LocalDate` for calendar dates, and `ZoneId` for local schedules; test DST, epoch units, millisecond/nanosecond precision, TTLs, and start-inclusive/end-exclusive ranges.
4. **Testing strategy:** combine unit, serialization, repository integration, E2E/CDC, property-based boundaries, concurrent updates, schema migrations, and restores against shared contracts and fixtures.

A central rule: **never force any layer to guess whether missing means null or zero, whether `0.10` can round to `0.1`, or whether "the 14th" is UTC or local time.** Define these in schema and business contracts, and test every boundary where information could be lost.

Ask this question when signing off on a NoSQL API:

> **If a client omits a field in a PATCH, sends explicit `null` in another request, enters `0.10` for money, and schedules delivery at 01:30 on a DST transition day, can the system interpret, store, query, sync, and restore every value without altering its meaning—and is there a reproducible test for each case?**

When the answer rests on **explicit contracts, proper types, boundary tests, and cross-layer verification**, your NoSQL system has a solid foundation for **data correctness**, not just exception-free happy paths.
