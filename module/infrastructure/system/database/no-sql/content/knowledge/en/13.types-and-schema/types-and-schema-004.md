# NULL, Missing Fields, Empty Strings, and Update Semantics in NoSQL

## 1. All Represent “No Data,” Yet They Are Not the Same State

In NoSQL databases, a record can be flexible in both the number and types of its fields. This flexibility is very useful as a product evolves, yet it raises a crucial question: **do an omitted field, a field set to `null`, and a field set to an empty string `""` mean the same thing?**

Consider three customer profiles:

```json
{ "_id": "U01", "name": "Lan" }
{ "_id": "U02", "name": "Minh", "nickname": null }
{ "_id": "U03", "name": "An", "nickname": "" }
```

All three records lack a meaningful nickname, yet their data states are **different**:

- `U01` has a **missing/absent** `nickname` field: the key does not exist in the document.
- `U02` has the `nickname` field with value **`null`**: the key exists, and its value is represented as null.
- `U03` has the `nickname` field equal to an **empty string `""`**: the key exists, and its value is a string of length 0.

In business logic, they can carry distinct meanings:

- *Missing*: the user has never provided a nickname; the record may belong to an older schema version.
- *Null*: the user or system explicitly recorded “no value” or “value cleared,” depending on the data contract.
- *Empty string*: the user submitted a string containing zero characters; this may be a valid value or a validation error.

**There is no universal rule that `null` means “deleted,” or that `""` means “not entered.”** Meaning must be defined by the data and API contract. If a system arbitrarily treats all three states as identical, updates, filters, defaults, indexes, and data synchronization can behave incorrectly.

## 2. Four States That Must Be Distinguished

Suppose the `nickname` field is allowed to be a string.

| State | Illustrative JSON | Field exists? | Data type | Possible business interpretation |
|---|---|---|---|---|
| **Missing** | `{}` | No | No value at path | Information not yet provided or legacy record |
| **Explicit null** | `{"nickname":null}` | Yes | Null | Explicitly recorded empty/unspecified state |
| **Empty string** | `{"nickname":""}` | Yes | String | Zero-length string |
| **Non-empty string** | `{"nickname":"Lan"}` | Yes | String | Specific nickname |

Beyond the first three states, avoid conflating other values as well:

```json
{
  "score": 0,
  "enabled": false,
  "tags": [],
  "preferences": {},
  "nickname": " ",
  "lastLoginAt": null
}
```

- The number `0` is a valid number, **not null**.
- The boolean `false` is a valid value, **not missing**.
- An empty array `[]` is **an array with 0 elements**, not an absent field.
- An empty object `{}` is **an object with no child fields**, distinct from `null`.
- `" "` is a string containing one space, **distinct from `""`**. Whether to trim depends on business rules.
- `null` only means “a null value is stored”; it does not explain *why* the information is absent.

### JSON, BSON, and Programming-Language Undefined Values

Standard JSON has a `null` literal and **no `undefined` literal**. In JavaScript, `undefined` is a separate language value; JSON serialization omits object properties whose value is `undefined`:

```javascript
const a = { nickname: undefined };
const b = { nickname: null };
const c = { nickname: "" };

JSON.stringify(a); // "{}"
JSON.stringify(b); // '{"nickname":null}'
JSON.stringify(c); // '{"nickname":""}'
```

Consequently, across a JSON API, an `undefined` value at the application layer can become **missing**, while `null` is still transmitted explicitly. Never assume every NoSQL driver or serializer stores `undefined` the same way; define the JSON contract at the API boundary and avoid relying on implicit behavior.

## 3. Why Does This Distinction Matter with Flexible Schemas?

A document database allows two documents in the same collection to have different sets of fields:

```javascript
// Record created before the application supported nickname.
{ _id: "U01", name: "Lan", schemaVersion: 1 }

// Record created after the application supported nickname.
{ _id: "U02", name: "Minh", nickname: null, schemaVersion: 2 }

// User provided a nickname.
{ _id: "U03", name: "An", nickname: "Annie", schemaVersion: 2 }
```

When `nickname` is added in version 2, old records **do not automatically gain the new field**. If new code expects the field to always be present and only checks whether its value is null, it can mishandle legacy records.

A compatible strategy is:

1. Define the meaning of missing fields on older versions.
2. Allow the read layer to handle both missing and explicit null properly during the transition.
3. If needed, run a backfill on legacy data with a version guard.
4. Once migration is complete, tighten constraints only when every write path and record conforms to the new contract.

Schema flexibility **does not eliminate the need for versioning and data constraints**.

## 4. MongoDB: Finding NULL and Missing Fields with Exact Queries

MongoDB uses BSON for documents. Consider this sample dataset:

```javascript
db.profiles.insertMany([
  { _id: "U01", name: "Lan" },
  { _id: "U02", name: "Minh", nickname: null },
  { _id: "U03", name: "An", nickname: "" },
  { _id: "U04", name: "Bình", nickname: "Bee" }
]);
```

### 4.1. Querying `{nickname: null}` Matches More Than Explicit Null

```javascript
db.profiles.find({ nickname: null });
```

In MongoDB, this predicate matches documents where `nickname` is **null or does not exist**. On the dataset above, it matches **U01 and U02**.

This is a frequent source of confusion: if the intent is “only users who explicitly stored a null value,” do not rely solely on `{nickname: null}`.

### 4.2. Matching Only Non-Existent Fields: `$exists: false`

```javascript
db.profiles.find({
  nickname: { $exists: false }
});
```

Expected result: **U01**.

`$exists: false` means the field path does not exist, not that the field exists with a null value. For nested fields or arrays, consider path structure and MongoDB's query semantics rather than extrapolating directly from a simple scalar field.

### 4.3. Matching Only Explicit Null: `$type: "null"`

```javascript
db.profiles.find({
  nickname: { $type: "null" }
});
```

Expected result: **U02**. The `$type` operator checks the BSON data type; a missing field does not have type `null`. You can use BSON type number 10 for null, though the string name `"null"` is usually easier to read.

### 4.4. Matching Present Fields Regardless of Value

```javascript
db.profiles.find({
  nickname: { $exists: true }
});
```

Result: **U02, U03, U04**. A field exists even when its value is null or an empty string. Therefore, `$exists: true` **does not mean** “contains useful information.”

### 4.5. Matching Fields with a Non-Null Value

```javascript
db.profiles.find({
  nickname: { $ne: null }
});
```

For the scalar field in this example, the condition matches values that **exist and are not null**, thus returning **U03 and U04**. The empty string `""` is still not null; if the system treats empty strings as invalid, additional filtering is required.

To find nicknames that are non-empty strings, combine conditions:

```javascript
db.profiles.find({
  nickname: {
    $type: "string",
    $ne: ""
  }
});
```

On the sample data, the result is **U04**. This filter **does not automatically exclude whitespace-only strings**, such as `"   "`. Trimming and whitespace rules should be handled in application validation/normalization, or via a different query when genuinely needed.

### 4.6. Summary Table of Results on Sample Data

| MongoDB filter | U01 missing | U02 null | U03 `""` | U04 `"Bee"` |
|---|:---:|:---:|:---:|:---:|
| `{nickname: null}` | Yes | Yes | No | No |
| `{nickname: {$exists: false}}` | Yes | No | No | No |
| `{nickname: {$exists: true}}` | No | Yes | Yes | Yes |
| `{nickname: {$type: "null"}}` | No | Yes | No | No |
| `{nickname: {$ne: null}}` | No | No | Yes | Yes |
| `{nickname: ""}` | No | No | Yes | No |

**Example scope:** this table examines a scalar `nickname` field across four simple documents. Fields containing arrays, mixed types, or nested paths may have different matching semantics and require queries designed for their actual structure.

## 5. MongoDB: `$set` and `$unset` Updates Have Different Meanings

Start from:

```javascript
{ _id: "U04", name: "Bình", nickname: "Bee" }
```

### 5.1. `$set` to Null: The Field Still Exists

```javascript
db.profiles.updateOne(
  { _id: "U04" },
  { $set: { nickname: null } }
);
```

After writing:

```javascript
{ _id: "U04", name: "Bình", nickname: null }
```

The `nickname` field remains present; `$exists: true` returns true. If business rules define null as “user explicitly cleared nickname while retaining a marker,” this may be the intended behavior.

### 5.2. `$unset`: Removes the Field from the Document

```javascript
db.profiles.updateOne(
  { _id: "U04" },
  { $unset: { nickname: "" } }
);
```

After writing:

```javascript
{ _id: "U04", name: "Bình" }
```

`$unset` removes the field from the document; the `""` value inside `$unset` is merely standard syntax indicating the operator target and **does not store an empty string**. With operator-based updates, `$unset` is completely different from `$set: {nickname: null}`.

### 5.3. `$set` to Empty String: Stores a Zero-Length String

```javascript
db.profiles.updateOne(
  { _id: "U04" },
  { $set: { nickname: "" } }
);
```

After writing:

```javascript
{ _id: "U04", name: "Bình", nickname: "" }
```

The field still exists and has type String; it does not match `{nickname: null}`. If the application requires nicknames to have at least one meaningful character, reject `""` or normalize it according to the contract.

### 5.4. Update Semantics Summary Table

| Operation | Value after write | `$exists: true` | When to use |
|---|---|---|---|
| Do not update `nickname` | Unchanged | Per prior state | Request does not intend to modify nickname |
| `$set: {nickname: null}` | Explicit null | Yes | Business logic uses null as a distinct state |
| `$unset: {nickname: ""}` | Missing | No | Want to remove the field entirely |
| `$set: {nickname: ""}` | Empty string | Yes | Empty string is allowed or must be recorded |
| `$set: {nickname: "Bee"}` | Non-empty string | Yes | Assign a specific value |

### 5.5. Updating Nested Objects Can Drop Sibling Fields

Suppose:

```javascript
{
  _id: "U05",
  profile: {
    city: "Hà Nội",
    phone: "0900000000",
    nickname: "Bé Mèo"
  }
}
```

The following two commands are **not equivalent**:

```javascript
// Only sets profile.nickname to null.
db.profiles.updateOne(
  { _id: "U05" },
  { $set: { "profile.nickname": null } }
);

// Replaces the ENTIRE profile with a new object.
db.profiles.updateOne(
  { _id: "U05" },
  { $set: { profile: { nickname: null } } }
);
```

The second command loses `city` and `phone` because it replaces the entire `profile` object. When the intent is to preserve remaining fields, use **dot notation** to update the specific nested field. Similarly, `$unset: {"profile.nickname": ""}` removes the nested field without deleting its siblings.

**Be even more careful with arrays:** using `$unset` on an array element by index can leave `null` at that slot instead of shortening the array. If you need to remove matching elements and shrink the array, consider `$pull` with an exact predicate. Never equate “removing an object field” with “removing an array element.”

## 6. Partial Update vs. Full Document Replacement: Different Consequences

A profile update API might receive:

```json
{
  "name": "New Lan"
}
```

There are two possible interpretations:

1. **Partial update:** only modify fields included in the payload; omitted fields remain unchanged.
2. **Full replacement:** the new record consists solely of the submitted fields; older fields omitted from the new representation may be dropped.

In MongoDB, update operators like `$set` and `$unset` perform targeted updates. By contrast, `replaceOne()` replaces the entire document content (subject to `_id` rules):

```javascript
// Only updates name, preserving nickname and other fields.
db.profiles.updateOne(
  { _id: "U03" },
  { $set: { name: "New An" } }
);

// Replaces the document with the new representation.
db.profiles.replaceOne(
  { _id: "U03" },
  { name: "New An" }
);
```

In the replacement command, the existing `nickname` field disappears unless included in the replacement document. `_id` is a special identifier preserved under MongoDB rules and cannot be changed to another value like an ordinary field. Thus, a handler that accidentally turns a PATCH into a full replacement can wipe out data the client did not resend.

### PATCH Differs from PUT at the API Contract Level

By common HTTP conventions, `PUT` represents updating/replacing the target representation, whereas `PATCH` describes modifications applied to a resource. However, **the exact semantics of missing/null in the body still depend on the media type and API contract**, not merely on the HTTP method name.

For example, a **custom-defined** API contract:

| PATCH payload | Business intent |
|---|---|
| `{}` | Do not modify nickname |
| `{"nickname": null}` | Remove nickname from the document |
| `{"nickname": ""}` | Store empty string if schema permits |
| `{"nickname": "Bee"}` | Set nickname to `Bee` |

This is a **contract specific to the example**, not the default meaning across all APIs. Another API might define `null` as “store explicit null” and require a separate operation to remove a field.

## 7. JSON Merge Patch and JSON Patch Are Not the Same

Two standard formats illustrate why patch semantics must be specified explicitly.

### 7.1. JSON Merge Patch (RFC 7396)

In **JSON Merge Patch**, a member with value `null` in the patch represents an action to **remove** that member from the target object.

Example initial resource:

```json
{
  "name": "Lan",
  "nickname": "Lani",
  "city": "Hà Nội"
}
```

Merge patch:

```json
{ "nickname": null }
```

Result:

```json
{
  "name": "Lan",
  "city": "Hà Nội"
}
```

In this format, `null` acts as field removal and **cannot easily express setting a field to explicit null**. If business logic requires storing null as an independent value, JSON Merge Patch may be unsuitable or require a different mechanism.

### 7.2. JSON Patch (RFC 6902)

**JSON Patch** expresses changes as an ordered list of operations:

```json
[
  { "op": "remove", "path": "/nickname" },
  { "op": "replace", "path": "/city", "value": null }
]
```

Here:

- `remove` deletes the `nickname` member from the object.
- `replace` sets `city` to explicit null (if the path exists and the operation is valid).

Because operations are explicit, JSON Patch distinguishes “remove field” from “store null.” In real APIs, you must still validate paths, per-field permissions, versioning, and concurrent update handling.

## 8. Building a PATCH Handler Without Losing the Missing vs. Null Distinction

A common application-layer mistake is reading fields in a way that returns `null` when absent, making **missing** and **explicit null** indistinguishable.

Example in JavaScript:

```javascript
const patchA = {};
const patchB = { nickname: null };
const patchC = { nickname: "" };

patchA.nickname === undefined; // true
patchB.nickname === null;      // true
patchC.nickname === "";        // true

Object.prototype.hasOwnProperty.call(patchA, "nickname"); // false
Object.prototype.hasOwnProperty.call(patchB, "nickname"); // true
Object.prototype.hasOwnProperty.call(patchC, "nickname"); // true
```

If the API defines `null` as **remove** and missing as **keep unchanged**, you can construct the update operator as follows:

```javascript
// Node.js-like pseudocode; patch has already been parsed from JSON.
function buildNicknameUpdate(patch) {
  const update = {};

  if (!Object.prototype.hasOwnProperty.call(patch, "nickname")) {
    return null; // Do not change nickname.
  }

  if (patch.nickname === null) {
    update.$unset = { nickname: "" };
  } else if (typeof patch.nickname === "string") {
    update.$set = { nickname: patch.nickname };
  } else {
    throw new Error("nickname must be a string or null");
  }

  return update;
}

// {}                  -> null (no-op)
// {nickname: null}    -> {$unset: {nickname: ""}}
// {nickname: ""}      -> {$set: {nickname: ""}}
// {nickname: "Bee"}   -> {$set: {nickname: "Bee"}}
```

This handler illustrates **semantics** only; it omits authentication, optimistic version checks, error handling, and actual database execution. In multi-field APIs, build an explicit allowlist of mutable fields, validate types and constraints per field, and only then construct the update document.

### When Using Java / Jackson

With Jackson's JSON tree, you can inspect presence directly:

```java
JsonNode patch = objectMapper.readTree(requestBody);

if (!patch.has("nickname")) {
    // Missing: do not modify nickname.
} else if (patch.get("nickname").isNull()) {
    // Explicit null: apply null semantics per API contract.
} else if (patch.get("nickname").isTextual()) {
    String nickname = patch.get("nickname").asText();
    // "" is still a string; validate separately if disallowed.
} else {
    throw new IllegalArgumentException("Invalid nickname");
}
```

A Java DTO with only `String nickname` is usually insufficient to distinguish **omitted field** from **submitted field with value null** after deserialization. Use a JSON tree, a presence-tracking wrapper, or a dedicated patch mechanism. Similarly, `Optional<String>` alone does not cleanly represent all three states: missing, null, and string.

## 9. MongoDB: Defaults, `$ifNull`, and How They Blur the Difference

### 9.1. Default Values on Read

Sometimes an application wants to display `"Nickname not set"` for both missing and null. In MongoDB aggregation, `$ifNull` treats **both null values and missing fields** as triggers for the fallback:

```javascript
db.profiles.aggregate([
  {
    $project: {
      _id: 1,
      displayNickname: {
        $ifNull: ["$nickname", "Nickname not set"]
      }
    }
  }
]);
```

On the sample data, U01 and U02 both get the default string for `displayNickname`. However, U03 has `nickname: ""`, so `$ifNull` **does not apply the fallback to an empty string**.

This is helpful for UI display, yet it **collapses missing and null at the presentation layer**. If the application needs to distinguish “never entered” from “explicitly cleared,” inspect the underlying field rather than treating `$ifNull` output as raw state.

### 9.2. Distinguishing Missing from Null in Aggregation

The `$type` aggregation expression returns the field's type; when the field is absent, it returns `"missing"`:

```javascript
db.profiles.aggregate([
  {
    $project: {
      _id: 1,
      nicknameType: { $type: "$nickname" }
    }
  }
]);
```

On the sample data, the type results are:

```text
U01 -> "missing"
U02 -> "null"
U03 -> "string"
U04 -> "string"
```

Do not confuse **the `$type` aggregation operator** with `$type` query filter conditions: they appear in different contexts and require reading the right syntax and semantics.

### 9.3. Setting Defaults on Insert vs. Update

Suppose you only want to assign a default when an **upsert inserts a new document**, without modifying existing documents:

```javascript
db.profiles.updateOne(
  { _id: "U06" },
  {
    $set: { name: "Hà" },
    $setOnInsert: { notificationLanguage: "vi" }
  },
  { upsert: true }
);
```

`$setOnInsert` applies only when an update with `upsert` results in an **insert**; it does not mean “fill in a default if a field is missing on an existing legacy document.” If legacy records need backfilling, design a dedicated job conditioned on missing fields and appropriate versions.

## 10. Schema Validation: Required, Nullable, and Empty String Are Three Separate Questions

In MongoDB, `$jsonSchema` can combine:

- `required`: the field must be **present**.
- `bsonType`: which BSON types the field accepts.
- `minLength`: string length constraint.
- `enum`: allowed value set.

Example specification:

- `name` is required and must be a non-empty string.
- `nickname` is optional; if present, only a non-empty string or null is accepted.
- `email` is optional; if present, it must be a string meeting minimum length rules.

```javascript
db.createCollection("users_validated", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["name"],
      properties: {
        name: {
          bsonType: "string",
          minLength: 1
        },
        nickname: {
          anyOf: [
            { bsonType: "null" },
            { bsonType: "string", minLength: 1 }
          ]
        },
        email: {
          bsonType: "string",
          minLength: 3
        }
      }
    }
  },
  validationAction: "error"
});
```

Explanation:

| Document | Under example rules | Why |
|---|---|---|
| `{"name":"Lan"}` | Valid | `nickname` and `email` are optional |
| `{"name":"Lan","nickname":null}` | Valid | `nickname` allows null |
| `{"name":"Lan","nickname":""}` | Invalid | String branch requires at least 1 character |
| `{"name":"","nickname":"Bee"}` | Invalid | `name` cannot be empty |
| `{"name":"Lan","email":null}` | Invalid | `email` only allows string if present |

`required` and `nullable` are not synonyms. To require a field to **be present while allowing null**, specify both `required` and a type permitting null. For **optional, yet must be a string if present**, omit it from `required` and allow only string.

`minLength: 1` does not reject whitespace-only strings. If the requirement is “non-empty after trimming,” add normalization/validation. Furthermore, never assume that validating a subset of fields automatically protects all business invariants.

## 11. Indexes and Uniqueness: Null, Missing, and Empty Strings Have Real Consequences

Suppose each account may have an email; email is optional, yet if provided it must be unique.

### 11.1. Plain Single-Field Unique Index on an Optional Field

```javascript
db.users.createIndex(
  { emailNormalized: 1 },
  { unique: true }
);
```

With a **standard single-field unique index** in MongoDB, index entries for missing or null fields can be indexed as null entries. Consequently, if multiple documents lack `emailNormalized` or have `emailNormalized: null`, the unique index may prevent them from coexisting, or index creation on existing data may fail with a duplicate-key error.

This is usually **not** the desired contract when many users are allowed to omit an email.

### 11.2. Partial Unique Index for Emails That Actually Have a String Value

One design is to index only documents where `emailNormalized` is of type string:

```javascript
db.users.createIndex(
  { emailNormalized: 1 },
  {
    unique: true,
    partialFilterExpression: {
      emailNormalized: { $type: "string" }
    }
  }
);
```

Documents with missing fields or explicit null are excluded from the index's uniqueness scope. **However, an empty string is still a String**, so multiple documents with `emailNormalized: ""` will still collide on uniqueness. If `""` means “no email,” reject it at validation or normalize it to missing/null consistently before writing.

`partialFilterExpression` only defines which documents are indexed; the application still needs normalization (e.g., case handling), validation, and proper uniqueness semantics. Collation and Unicode encoding differences can also affect what constitutes a “duplicate email.”

### 11.3. Sparse Indexes Are Not the Same as Partial Indexes

A sparse index typically **skips documents missing the indexed field**, yet a document containing the field with value `null` is still indexed. Therefore `sparse: true` does not automatically exclude explicit null or empty strings. For the rule “only valid non-empty strings must be unique,” a partial index paired with validation expresses intent much more clearly.

Index behavior can differ for compound indexes, multikey indexes, sharded collections, or other NoSQL databases. When enforcing uniqueness in a cluster, verify the rules of the exact index type and shard key.

## 12. Different NoSQL Engines Represent “Absence” Differently

Missing, null, and empty string do not share identical APIs across all NoSQL families. You must understand the semantics of the **storage model**, not just the incoming JSON payload.

### 12.1. Redis: Non-Existent Key/Field Differs from Empty String

Redis key–value strings have no native JSON null type. For a Redis string:

```redis
SET user:U01:nickname ""
GET user:U01:nickname
EXISTS user:U01:nickname

DEL user:U01:nickname
GET user:U01:nickname
EXISTS user:U01:nickname
```

- After `SET ... ""`, the key **exists** and its value is an empty string.
- After `DEL`, the key **does not exist**; `GET` returns a nil/null reply depending on protocol and client.
- `SET user:U01:nickname "null"` stores **the four-character string `null`**, not a BSON null or JSON null.
- `EXISTS` checks key presence, though races must still be handled if a client issues multiple independent commands.

Redis hashes likewise distinguish present fields from absent fields:

```redis
HSET user:U01 nickname ""
HEXISTS user:U01 nickname
HGET user:U01 nickname
HDEL user:U01 nickname
HEXISTS user:U01 nickname
```

In Redis, **TTL expiration** also causes a key to cease existing. A missing state could mean “never written,” “explicitly deleted,” or “TTL expired”; without separate events/audits or metadata, current state alone cannot tell you which occurred.

### 12.2. DynamoDB: `NULL` Attribute Is a Data Type

DynamoDB stores items with attributes. In the low-level API, explicit NULL is represented with the `NULL` attribute type:

```json
{
  "userId": { "S": "U02" },
  "nickname": { "NULL": true }
}
```

Another item may **omit the `nickname` attribute**. These are two distinct states. DynamoDB supports empty strings for certain non-key attributes, while required key attributes have stricter rules and empty strings cannot be used as partition/sort keys.

In an `UpdateExpression`:

```text
SET nickname = :newValue
REMOVE nickname
```

`SET` assigns a value of a supported type, whereas `REMOVE` deletes the attribute from the item. To store type `NULL`, assign an appropriate null attribute value rather than equating it with `REMOVE`.

Conditions such as `attribute_exists(nickname)` check whether the attribute exists; an attribute of type `NULL` **is still an existing attribute**. To check specifically for null type, use an attribute type condition rather than inferring from `attribute_exists`. Also distinguish the low-level API from SDK/document mappers, as serialized value syntax differs.

### 12.3. Wide-Column Families Such as Cassandra

In wide-column stores, “missing column,” “null value,” and “update omitting a column” interact with **tombstones**, write timestamps, and compaction strategies. For example, in Cassandra CQL, writing null to a column acts as a deletion and creates a tombstone; **UNSET** in a prepared statement differs from writing null because it skips updating that column.

You cannot blindly transplant MongoDB rules like “`$set` null keeps the field present” to Cassandra. Check driver and storage engine semantics for your specific datastore, especially in distributed systems with retries or out-of-order writes.

### General Semantics Comparison

| Engine / representation | “Absent” | “Explicit null” | Empty string | Removal action |
|---|---|---|---|---|
| MongoDB document | Field missing | BSON null | String `""` | `$unset` |
| Redis string | Key does not exist | No separate string-null type | Value `""` | `DEL` |
| Redis hash | Hash field missing | No separate hash-field-null type | Hash field `""` | `HDEL` |
| DynamoDB item | Attribute missing | `NULL` attribute type | Supported with key limits | `REMOVE` |
| Cassandra/CQL | Column has no live value per storage semantics | Can mean delete/tombstone | Has type-specific semantics | Write null / DELETE per operation |

The purpose of this table is to highlight that **engines do not have one-to-one equivalent APIs**. Never design an abstraction layer claiming “null = delete” across all datastores without verifying the semantics of every write operation.

## 13. The Three-State Model in Event Synchronization

Suppose a system publishes a `UserUpdated` event to read models. If the event only contains:

```json
{
  "userId": "U01",
  "nickname": null
}
```

consumers must know what `null` means:

- Set `nickname` to explicit null?
- Remove the attribute from the projection?
- Field was unknown at the publisher?
- An incomplete snapshot was emitted?

If the same event is consumed by MongoDB, Redis, and DynamoDB projectors, each projector must apply **business-equivalent mapping rules**, rather than relying on client-library serialization defaults.

### 13.1. Patch Events Must Carry Explicit Operations

An event contract might describe updates explicitly:

```json
{
  "eventId": "user:U01:v8",
  "userId": "U01",
  "version": 8,
  "operations": [
    { "op": "remove", "path": "/nickname" }
  ]
}
```

Or a full-state event can specify which fields are **required to be present** and what missing means in that schema version:

```json
{
  "eventId": "user:U01:v8",
  "userId": "U01",
  "version": 8,
  "eventType": "UserSnapshot",
  "state": {
    "name": "Lan",
    "nickname": null
  }
}
```

A patch event differs from a full-snapshot event. **Never interpret an omitted field in a patch as “delete” and apply that same rule to a full snapshot (or vice versa) without an explicit contract.**

### 13.2. Ordering and Idempotency

Suppose the source moved from v7 `nickname="Bee"` to v8 `nickname=null`, then v9 `nickname="B"`. If v8 arrives after v9 and the projector applies it unconditionally, the final data regresses.

Per-entity versions/sequences and safe application logic are required:

```text
if incomingVersion <= storedVersion:
    ignore old/duplicate event
else:
    atomically apply full-state or valid ordered patch
    store incomingVersion
```

For patches containing only a `remove` operation, dropping an intermediate event can leave the final state wrong; handle sequence gaps or reload a full snapshot. `null` by itself provides no protection against duplicate or out-of-order events.

## 14. Defaulting and Migration: Do Not Blindly Turn Missing into Null

Suppose version 1 lacked `preferredLanguage`. Version 2 adds UI language support.

One design option is:

```text
missing              -> undecided; UI uses browser language
explicit null        -> user chose "use system default"
string "vi" / "en"   -> explicit choice
```

If a migration automatically writes `preferredLanguage: null` to every record missing the field, the system **erases the distinction** between “never decided” and “explicitly chose default.” That can break onboarding prompts or behavioral analytics.

### When Should You Backfill?

Backfilling makes sense when the new contract states unequivocally:

> Every record is treated as having default language `"vi"`; there is no need to distinguish whether the user explicitly chose it.

Then a conditional backfill can run:

```javascript
db.profiles.updateMany(
  { preferredLanguage: { $exists: false } },
  { $set: { preferredLanguage: "vi" } }
);
```

This is a bulk write and should only run after confirming business rules, measuring affected document counts, and assessing concurrent write risks. If the source is versioned with active writers, use version-guarded updates or batched migrations with reconciliation to avoid overwriting newer user choices.

### Compatibility Strategy During Schema Changes

A practical workflow:

1. Deploy application read logic supporting both old and new schemas.
2. Deploy new write logic with explicit validation.
3. Scan and report counts of missing, null, empty string, and mistyped records.
4. Determine which cases may be normalized automatically.
5. Backfill in batches with checkpoints, rate limits, and version checks.
6. Reconcile results, isolate indeterminate records, and handle them separately.
7. Only after stabilization, tighten validators/indexes and remove legacy compatibility.

Never run a single command replacing all `null` with `""` and declare the migration finished.

## 15. Authorization and Privacy: Null Can Be a Meaningful State

A personal field such as `phoneNumber` can carry distinct semantics:

| State | Distinction that may matter |
|---|---|
| Missing | Legacy account not yet asked to provide a phone number |
| Null | User explicitly removed their phone number per policy |
| Empty string | Invalid input or UI submitted an empty string |
| Phone number | Present value, yet access permissions must still be verified |

Storing `null` does not automatically prove data has been purged from caches, search indexes, logs, replicas, or backups. When a user requests data deletion, the system must execute deletion/redaction across all representations. Conversely, if you need proof of “deletion requested” without keeping the phone number, store **dedicated audit metadata/events** rather than overloading a null value with ambiguous meaning.

When an API returns data, clients sometimes interpret a missing field differently from a field present with null. Maintain a clear contract on field visibility and presence; do not turn “unauthorized to view” into an overly revealing signal that leaks underlying data state.

## 16. Concurrency: Independent PATCH Requests Can Still Overwrite Each Other

Distinguishing missing/null/empty string only protects **field-level change intent**; it does not resolve write contention.

Example:

```text
T0: document v5, nickname="Bee", city="Hà Nội"
T1: Client A reads v5 and wants to remove nickname
T2: Client B reads v5 and wants to change city="Huế"
T3: B updates city, document advances to v6
T4: A sends a full replacement based on v5
=> risks reverting city to "Hà Nội" or dropping fields
```

Common mitigations:

- **Field-level updates** using `$set`/`$unset` instead of full document replacement when modifying a subset of fields.
- **Optimistic concurrency** via version checks or state preconditions.
- Transactions when invariants require multiple fields or resources to change together.
- Explicit conflict handling instead of blindly retrying stale payloads.

MongoDB example with versioning:

```javascript
db.profiles.updateOne(
  { _id: "U05", version: 5 },
  {
    $unset: { nickname: "" },
    $inc: { version: 1 }
  }
);
```

If the document is already at v6, `matchedCount = 0` and the API should ask the caller to reload/resolve the conflict per policy. Never drop the `version` predicate to force a write. When combining `$set` and `$unset` across multiple fields, ensure no conflicting operations target the same path.

## 17. Bugs Caused by Mapping Between API, Objects, and Database

A DTO/ORM/mapper layer can accidentally erase the three-state distinction:

| Mapping mistake | Consequence | Mitigation |
|---|---|---|
| Parsing JSON into an object without tracking field presence | Missing turns into null | Use presence-aware DTOs, JSON trees, or explicit patch ops |
| Writing `if (nickname)` | Skips `""` and other falsy values | Check field presence and type explicitly |
| Treating `null` as `$unset` across every API | Loses explicit null when business needs it | Define explicit patch contracts |
| Using full replacement for single-field updates | Unsent fields get deleted | Use targeted update operators or proper JSON Patch |
| Returning default null for missing fields everywhere | Cannot distinguish legacy from explicit clear | Preserve original state when business requires it |
| Coercing all `""` to null without rules | Loses meaningful distinction | Validate and normalize per field |
| Using `$ifNull` as proof a record had null | Conflates missing and null | Use `$exists` and `$type` to inspect |
| Adding a unique index on an optional field without considering null/missing | Duplicate-key errors when multiple records lack values | Use partial unique indexes and validation |
| Changing schema versions without handling legacy records | Runtime errors or skewed analytics | Versioned migrations and backfills |
| Treating cache nil as explicit null from source | Cannot tell missing key from expired TTL | Use cache metadata or read authoritative source |

### A Short JavaScript Anti-Example

```javascript
function incorrectPatch(profile, patch) {
  if (patch.nickname) {          // Wrong: empty string is skipped.
    profile.nickname = patch.nickname;
  }
}

function presenceAwarePatch(profile, patch) {
  if (!Object.prototype.hasOwnProperty.call(patch, "nickname")) {
    return;                     // Missing: leave unchanged.
  }

  if (patch.nickname === null) {
    delete profile.nickname;    // Only right if API defines null as remove.
  } else {
    profile.nickname = patch.nickname; // May be "".
  }
}
```

This example shows in-memory object mutation; in distributed systems, validation and version checks are still required when persisting to the datastore. Be careful with JavaScript operators like `??` and `||` as well: `??` falls back on null/undefined, whereas `||` also falls back on falsy values like `""`, `0`, and `false`.

## 18. Measuring and Reconciling Existing Data

Before changing a schema, count each state to gauge impact:

```javascript
// 1. Missing field
db.profiles.countDocuments({
  nickname: { $exists: false }
});

// 2. Explicit null
db.profiles.countDocuments({
  nickname: { $type: "null" }
});

// 3. Empty string
db.profiles.countDocuments({
  nickname: ""
});

// 4. Non-empty string
db.profiles.countDocuments({
  nickname: { $type: "string", $ne: "" }
});
```

If data contains arrays, mixed types, or nested structures, add appropriate detectors. The four counts above **do not cover** mistyped values such as numbers or booleans. Also measure unexpected types and whitespace variants if the business cares.

### Batch Scanning Instead of Mutating Everything at Once

For large collections, scan by `_id` ranges or tenant with checkpoints. Once rules are verified:

```text
scan batch:
    classify missing/null/empty/nonempty/type-error
    determine repair policy for each class
    dry-run and record counts
    conditional update with version guard
    verify changed records
    record progress and failures
```

Avoid running unconditional `updateMany` on high-traffic production collections. If a user modifies a document between scan and backfill, the job must not overwrite newer data. After migration, **reconcile** counts and sampled records rather than trusting `modifiedCount` alone as proof that all data is clean.

## 19. End-to-End Scenario: Customer Phone Number Field

Suppose a system has these rules:

- `phoneNumber` may be missing on legacy accounts.
- When present, it must be a string normalized per business rules.
- Users can **remove their phone number**.
- Empty strings must not be stored.
- Only present, valid phone numbers participate in the unique index.
- After changes, profile caches must be refreshed or invalidated.

Proposed PATCH contract:

| Request | Handling |
|---|---|
| `{}` | Leave phone number unchanged |
| `{"phoneNumber": null}` | Remove field with `$unset` |
| `{"phoneNumber": ""}` | Return validation error |
| `{"phoneNumber": "0912345678"}` | Normalize and `$set` |
| `{"phoneNumber": 123}` | Return type validation error |

Processing flow:

```text
Authenticated PATCH request
          |
          v
Check field presence and type
          |
          v
Validate and normalize number
          |
          v
Conditional update in source database
          |
          v
Commit + publish change safely
          |
          v
Invalidate/update profile cache
          |
          v
Return response with version
```

If the business needs to distinguish “never provided” from “user explicitly removed,” leaving it missing after `$unset` is **not enough**. Add an explicit status field or separate event:

```json
{
  "_id": "U01",
  "phoneNumber": null,
  "phoneStatus": "REMOVED_BY_USER",
  "phoneUpdatedAt": "2026-11-14T09:00:00Z",
  "version": 8
}
```

Or keep the field missing in the source document and record the removal in a properly authorized audit log. Which approach to choose depends on data protection requirements, lifecycle, and application semantics. **Never force a single null value to carry multiple conflicting meanings.**

## 20. Questions to Decide Before Adding a New Field in NoSQL

A design decision table can be filled out per field:

| Question | Example decision |
|---|---|
| Must the field be present? | `name` required; `nickname` optional |
| Is null allowed? | `nickname` nullable; `emailNormalized` non-null if present |
| Is empty string valid? | Disallow `emailNormalized=""`; allow `middleName=""` if justified |
| Does missing differ from explicit null in business logic? | Yes for consent/deletion tracking |
| Are defaults applied on read or write? | UI fallback when missing; backfill only if business agrees |
| What does an omitted field in PATCH mean? | Keep unchanged |
| What does `null` in PATCH mean? | Remove or set explicit null, explicitly specified |
| Does PUT/replacement drop omitted fields? | Must be documented clearly in the API |
| How are legacy records without the field handled? | Schema compatibility and controlled backfill |
| Is the field unique/indexed? | Account for null/missing/empty and scope |
| How do caches or search indexes sync field removal? | Explicit event operation or snapshot/version |
| How is data authorized and deleted? | Ownership, audit, TTL, privacy policy |

**Document this contract in schema/API specs** so frontend, backend, workers, search pipelines, and migration jobs behave consistently; otherwise, each component may invent its own interpretation.

## 21. Practice Exercises

### Exercise 1 — Classifying States

Given four documents:

```javascript
{ _id: 1 }
{ _id: 2, phone: null }
{ _id: 3, phone: "" }
{ _id: 4, phone: "0900000000" }
```

State the expected results for `{phone: null}`, `{phone: {$exists: false}}`, `{phone: {$type: "null"}}`, and `{phone: {$ne: null}}`. Explain why `{phone: null}` does not match only explicit null.

### Exercise 2 — Choosing `$set` vs. `$unset`

An API specifies that `{"nickname": null}` means delete nickname, `{}` means keep unchanged, and `{"nickname": ""}` means store an empty string. Write the MongoDB update operator for each payload. Should `updateOne` be called when the payload is empty?

### Exercise 3 — Distinguish Replace vs. Partial Update

Document before update:

```json
{ "_id": "U01", "name": "Lan", "nickname": "Lani", "city": "Huế" }
```

The client sends only `{"name":"New Lan"}`. Compare the results of using `$set` versus `replaceOne`. Which is appropriate for a PATCH API that only updates the name?

### Exercise 4 — Unique Index on an Optional Field

Many users have not registered an email. Should you create a standard single-field unique index on `emailNormalized`? Propose a suitable partial unique index and explain why `""` must be rejected or normalized.

### Exercise 5 — Upgrading from Schema v1 to v2

Schema v1 lacks `preferredLanguage`; v2 allows `"vi"`, `"en"`, or `null`. Define the meaning of missing and null, then propose a migration strategy that does not accidentally erase that distinction.

### Exercise 6 — Redis and TTL

Key `user:U01:nickname` is first stored as an empty string, then removed with `DEL` or expires via TTL. What does `GET` return in terms of state? Can `GET` alone distinguish “never stored,” “deleted,” and “expired”?

### Exercise 7 — Out-of-Order Events

Full-state event v8 sets `nickname=null` and v9 sets `nickname="Bee"`. If a projector receives v9 first and v8 afterward, what mechanism prevents regressing the state? If event v8 carries a `remove` operation instead of a full snapshot, what must you watch for if an intermediate event is lost?

### Exercise 8 — Value Types in a Java DTO

A controller binds a JSON body into a DTO containing only `String nickname`. Why is it difficult to distinguish a missing field from an explicit null? Choose between `JsonNode.has()` or a presence-tracking wrapper to implement PATCH faithfully to the contract.

## 22. Conclusion

In NoSQL, **`null`, missing fields, and empty strings are three distinct states**. This distinction goes far beyond JSON formatting; it directly impacts:

- **Queries:** MongoDB `{field: null}` matches both explicit null and missing, while `$exists` and `$type` distinguish them.
- **Updates:** `$set: null` keeps the field present; `$unset` removes the field; `$set: ""` stores an empty string.
- **APIs:** omitting a field in PATCH may mean keep unchanged, whereas `null` needs an explicit contract specifying remove vs. set explicit null.
- **Schemas and indexes:** required, nullable, empty string, and unique indexes are separate decisions.
- **Synchronization:** patch events, snapshots, cache invalidation, and migrations must preserve per-field presence semantics.
- **Databases:** Redis, MongoDB, DynamoDB, and Cassandra do not share the same semantics for storing, reading, or deleting null; one rule cannot be applied mechanically across all engines.

When designing a new field, answer first: **is the field required, is null allowed, what does an empty string mean, what is the PATCH/replace behavior, and how is legacy data handled?** Only when those decisions align across APIs, application code, datastores, and read projections will the system avoid elusive “accidental deletion,” “missed update,” “lost field,” and “wrong query” bugs.
