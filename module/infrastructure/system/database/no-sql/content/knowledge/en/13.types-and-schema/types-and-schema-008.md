# Schema Validation, Default Values, and Boundary-Value Testing

Many NoSQL databases allow storing documents or items with flexible structures: two records in the same collection can have different fields, new fields can appear after an application upgrade, and some engines do not require declaring all data types upfront. That flexibility helps while evolving a product, yet **it does not mean data needs no schema**.

In practice, APIs still need to know that item quantities are positive integers, currency codes belong to an allowed set, timestamps parse cleanly, order statuses transition only along valid paths, and an omitted field means something different from a field sent as **`null`**. Without agreeing on these rules, invalid data can linger quietly in the database, surfacing only during queries, index builds, version upgrades, aggregations, or downstream synchronization.

**Schema validation** checks structure and value types before or during writes. **Default values** define what happens when a value is not provided. **Boundary-value validation** ensures limits—minimums, maximums, empty values, excessive lengths, deep nesting, numeric overflows, timestamp formats, and missing fields—are handled intentionally.

This lesson places these concepts in the context of **NoSQL data types and schemas**: document databases like MongoDB, item/key–value stores like DynamoDB and Redis, wide-column stores like Cassandra/ScyllaDB, alongside APIs and event consumers. The goal is not turning every NoSQL engine into a rigid relational table, but establishing a **verifiable, safely evolvable data contract**.

## 1. “Schemaless” Does Not Mean “No Data Contract”

A collection might accept both documents:

~~~json
{
  "orderId": "O-101",
  "quantity": 2,
  "status": "PENDING"
}
~~~

~~~json
{
  "orderId": "O-102",
  "quantity": "two",
  "status": "unknown"
}
~~~

Both are syntactically valid JSON. However, the second document violates the application contract if **`quantity`** must be an integer and **`status`** only accepts **`PENDING`**, **`PAID`**, or **`CANCELLED`**.

Distinguish three layers:

| Layer | Example | What does it guarantee? |
| --- | --- | --- |
| **Data syntax** | JSON parses cleanly; BSON uses supported types | Payload can be decoded under the encoding |
| **Schema and validation** | `quantity` is integer 1–1,000; `status` is in enum | Shape, types, bounds, and local field constraints |
| **Business invariants** | Never oversell stock; no double payments; unique order IDs | Correctness under concurrency and across records |

A schema-valid document can still violate invariants. For instance, **`stock = 0`** and a new order claiming one unit can be two separate well-typed documents, yet the system as a whole has oversold inventory.

Conversely, a database unique constraint or conditional update can protect a critical invariant that JSON Schema alone cannot enforce. **Validation, uniqueness, transactions, and authorization complement one another** and cannot substitute for each other arbitrarily.

## 2. Three Forms of Schema in NoSQL Systems

### 2.1. Declared Database Schema

Some engines require typed column declarations at table creation. Cassandra/ScyllaDB under CQL is an example: declaring **`text`**, **`int`**, **`bigint`**, **`timestamp`**, **`uuid`**, **`list`**, **`map`**, or **`set`**. This schema lets the database check type compatibility on writes, yet **does not automatically enforce** domain rules like positive quantities, valid email syntax, or legal state transitions.

### 2.2. Document Schema Validators

MongoDB supports **collection validators** and **`$jsonSchema`** constraints, validating required fields, BSON types, enums, numeric bounds, string lengths, and more. Enabling validation, handling legacy records, and controlling validator bypasses must be configured explicitly.

### 2.3. Application-Layer and Stream Schemas

DynamoDB, Redis, and many key–value stores accept varying attributes/values across keys. In those systems, APIs, services, message consumers, and event contracts enforce most structural checks. The database still enforces **primary keys, key attribute types, and update conditions**, yet that is not a general payload validator.

A system can combine all three:

~~~text
HTTP API / Event consumer
    -> parse and check payload size
    -> validate request schema
    -> normalize and apply defaults
    -> check authorization + business invariants
    -> conditional update / transaction
    -> database validation or storage constraints
    -> publish normalized event
~~~

Never rely on **a single layer**: API validators can be bypassed by import scripts; database validators do not know user permissions; consumer checks cannot reject bad API calls early.

## 3. Running Example: Order Data Contract

Suppose the system receives a create-order request:

~~~json
{
  "orderId": "O-101",
  "quantity": 2,
  "unitPriceMinor": 125000,
  "currency": "VND",
  "processingMode": "STANDARD",
  "note": null
}
~~~

We define:

| Field | Data type | Required? | Constraints | Default |
| --- | --- | --- | --- | --- |
| **orderId** | String | Yes | 3–64 chars, defined ID format | None |
| **quantity** | Integer | Yes | 1 to 1,000 | None |
| **unitPriceMinor** | Appropriate integer/long | Yes | 0 to business price cap | None |
| **currency** | String | Yes | e.g., `VND` or `USD` | None |
| **processingMode** | String enum | No | `STANDARD` or `EXPRESS` | `STANDARD` when missing |
| **note** | String or null | No | Max 500 chars | None; missing differs from null |
| **tenantId** | String | Server-supplied | Derived from trusted identity | Client cannot choose |
| **status** | String enum | Server-supplied | Initially `PENDING` | `PENDING` on creation |
| **createdAt** | Date/time | Server-supplied | Exact UTC instant | Server creation timestamp |
| **schemaVersion** | Integer | Server-supplied | Supported schema version | `2` for new records |

Crucially, the **request schema** and **stored schema** do not need to match identically. A client must not arbitrarily send **`status = PAID`** simply because the stored record has a `status` field. Likewise, `tenantId` and `createdAt` may be required database attributes, yet must be set by the server.

### 3.1. Request, Normalized State, and Stored Record

~~~text
Client request:
    orderId, quantity, unitPriceMinor, currency,
    processingMode?, note?

Server:
    validate structure
    apply processingMode default if field is missing
    attach tenantId from auth
    set status=PENDING
    set createdAt=UTC clock
    set schemaVersion=2
    verify invariants and persist

Stored document:
    complete set of fields the system commits to storing
~~~

This separation prevents confusing **API defaults** with **database defaults**, and makes ownership of every field unambiguous.

## 4. Example JSON Schema for Requests

For JSON received over HTTP, most structural contracts can be expressed in standard JSON Schema. Illustrative example using JSON Schema Draft 2020-12:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateOrderRequest",
  "type": "object",
  "required": [
    "orderId",
    "quantity",
    "unitPriceMinor",
    "currency"
  ],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 3,
      "maxLength": 64,
      "pattern": "^[A-Za-z0-9_-]+$"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 1000
    },
    "unitPriceMinor": {
      "type": "integer",
      "minimum": 0,
      "maximum": 9000000000000
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    },
    "processingMode": {
      "type": "string",
      "enum": ["STANDARD", "EXPRESS"],
      "default": "STANDARD"
    },
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  },
  "additionalProperties": false
}
~~~

The schema makes it explicit: **`processingMode`** is not in `required`; yet **if present**, it must be one of the two allowed strings. **`note`** intentionally permits `null`. Undeclared fields are rejected by **`additionalProperties: false`**.

### 4.1. Important: `default` in JSON Schema Does Not Auto-Write Values

In standard JSON Schema, the **`default`** keyword is primarily **metadata/annotation**. A validator is not required to mutate input and inject missing fields. Some libraries offer a mode that populates defaults, yet that behavior is a **library feature**, not a universal guarantee of the schema format.

Example:

~~~json
{
  "orderId": "O-101",
  "quantity": 2,
  "unitPriceMinor": 125000,
  "currency": "VND"
}
~~~

This request is **valid** even without `processingMode`. After validation, if the application layer wants to store `STANDARD`, it must **explicitly apply the default**, then validate and persist the normalized object.

Never assume putting **`default: "STANDARD"`** in a schema causes MongoDB, DynamoDB, Redis, or arbitrary JSON libraries to write that field automatically.

### 4.2. JSON Schema Does Not Completely Match MongoDB `$jsonSchema`

MongoDB uses a **BSON-type-oriented** variant featuring keywords like **`bsonType`** and version-specific JSON Schema support/restrictions. Do not copy an entire Draft 2020-12 schema into a collection validator assuming every keyword behaves identically.

Request JSON Schema and MongoDB **`$jsonSchema`** on stored documents should be treated as **two related contracts**, authored and verified for their respective tools.

## 5. Distinguishing Missing, Null, Empty, Zero, and False

A major source of bugs is collapsing all “empty-looking” values into one meaning.

| Input state | Example | Distinction that may matter |
| --- | --- | --- |
| **Missing/omitted** | No `processingMode` field | Client omitted it; default may apply. |
| **Null** | `"processingMode": null` | Client explicitly sent `null`; may be an error or a remove command depending on API. |
| **Empty string** | `"processingMode": ""` | String field exists yet is empty; typically invalid for enums. |
| **Whitespace-only** | `"note": "   "` | Contains whitespace characters; should it be trimmed or preserved? |
| **Zero** | `"quantity": 0` | Valid number type yet violates `min=1`. |
| **False** | `"sendEmail": false` | Valid boolean, not missing data. |
| **Empty array** | `"items": []` | Valid array type yet may violate `minItems=1`. |
| **Empty object** | `"metadata": {}` | Valid object type; may be permitted. |
| **Wrong type** | `"quantity": "2"` | String rather than integer, even if parseable. |

### 5.1. Defaulting Bugs with Falsy Values

In JavaScript:

~~~javascript
// Wrong when 0 or false are valid values:
const retryCount = input.retryCount || 3;
const enabled = input.enabled || true;

// Difference: ?? falls back only on null or undefined.
const retryCount2 = input.retryCount ?? 3;
const enabled2 = input.enabled ?? true;
~~~

However, even **`??`** treats **`null`** as a fallback trigger. If the contract states **default only when missing, and reject `null`**, check property presence explicitly:

~~~javascript
const hasMode = Object.prototype.hasOwnProperty.call(
  input,
  "processingMode"
);

let processingMode;

if (!hasMode) {
  processingMode = "STANDARD";
} else if (
  input.processingMode === "STANDARD" ||
  input.processingMode === "EXPRESS"
) {
  processingMode = input.processingMode;
} else {
  throw new Error("processingMode must be STANDARD or EXPRESS");
}
~~~

This pattern avoids silently turning **`processingMode: null`** into `STANDARD`. In real systems, verify `input` is a proper object within size bounds before inspecting properties.

### 5.2. Missing and Null in MongoDB Queries

In MongoDB, querying a field for `null` matches **both documents missing the field and documents with explicit `null`**:

~~~javascript
// Matches documents missing note or with note = null.
db.orders.find({ note: null });

// Matches only documents lacking the note field.
db.orders.find({ note: { $exists: false } });

// Matches only documents where note has BSON type null.
db.orders.find({ note: { $type: "null" } });
~~~

If business logic distinguishes “customer never entered a note” from “customer cleared the note,” conflating missing and `null` breaks queries, migrations, and analytics. Define the distinction explicitly in the contract.

## 6. Strategies for Applying Default Values

Defaults are not merely filler values. They express **business rules when information is omitted**.

They can be applied at:

| Location | Advantage | Risk to control |
| --- | --- | --- |
| **API/service layer** | Has auth, context, version, and request semantics | Other workers/importers may bypass it if not shared. |
| **Serialization/DTO layer** | Reduces parsing boilerplate | Easily conflates missing and explicit null; varies by library. |
| **Database update expressions** | Close to write point; atomic when using proper primitives | Supports limited expressions; not a universal write default. |
| **Event consumers** | Handles old/different event versions | May diverge from producer semantics without shared contracts. |
| **Legacy read layer** | Old records remain readable when fields are missing | Can mask unmigrated data and yield inconsistent query/index results. |
| **Backfill/migration** | Materializes defaults into old records | Must determine historically valid defaults and guard against concurrent writes. |

### 6.1. Defaults at Creation Time

Example:

~~~text
processingMode:
    missing -> STANDARD
    null    -> REJECT
    EXPRESS -> ACCEPT

createdAt:
    not accepted from client
    server assigns commit/receive timestamp
    per chosen policy

status:
    not accepted from client
    server stores PENDING on creation
~~~

When using current time as a default, specify **which clock** and **at which step**. “Default `createdAt = now`” produces different timestamps across retries without idempotency; a retried create after timeout could mint a different timestamp.

### 6.2. Defaults When Reading Legacy Data

Suppose schema v1 lacked `processingMode`, whereas v2 uses `STANDARD`.

~~~text
Document v1:
    {orderId:"O-101", quantity:2}

Document v2:
    {orderId:"O-102", quantity:2, processingMode:"STANDARD"}
~~~

The read layer may return **`STANDARD`** for v1 documents under compatibility rules. However, **the field still does not exist in the stored record**, so an index or query filtering on `processingMode` will not match v1 as expected. Read-time fallback does not replace **backfilling** when queries, sorts, or aggregations depend on the new field.

More importantly, for historical orders, **was `STANDARD` genuinely the true historical behavior?** Never retroactively stamp a new default onto old records if it alters fees, entitlements, or legal obligations.

### 6.3. Never Re-Apply Defaults on Every Update

If a record already has **`processingMode = EXPRESS`**, updating `note` must not reset `processingMode` back to `STANDARD` merely because the `PATCH` payload omits `processingMode`.

~~~text
Stored:
    processingMode = EXPRESS
    note = "deliver in the afternoon"

PATCH:
    note = "deliver during business hours"

Correct result:
    processingMode = EXPRESS
    note = "deliver during business hours"
~~~

Defaults normally belong **at creation** or **at version migration**, not as an implicit reset whenever a field is omitted from an update request.

## 7. Ordering of the Validation and Normalization Pipeline

A sound pipeline separates **validity checks** from **intentional data transformations**:

~~~mermaid
flowchart TD
    A[Receive HTTP/event payload] --> B[Bound bytes, depth, and parse]
    B --> C[Check allowed fields and types]
    C --> D[Apply defaults only for missing per contract]
    D --> E[Validate normalized object]
    E --> F[Authorization and cross-field business rules]
    F --> G[Conditional write / transaction / uniqueness]
    G --> H[Stored schema validation]
    H --> I[Commit and publish normalized event]
~~~

In practice some steps may interleave, yet keep these invariants intact:

1. **Never parse unbounded payloads** before checking byte limits.
2. **Never silently coerce types** so an invalid input mutates into a different value unknown to the caller.
3. **Never apply defaults on explicit `null`** unless the contract explicitly mandates it.
4. **Never accept sensitive `tenantId`/`role`/`status` from external inputs** when the server owns them.
5. **Never validate before reading and then write unconditionally** for invariants subject to concurrency.
6. **Never emit events as committed** before the authoritative store commits per the chosen protocol.

Some validators support transformations such as trimming, coercion, or defaulting. When using those features, specify **which object is mutated** and **re-validate after transformation**. That is tool behavior, not standard JSON Schema behavior.

## 8. Boundary-Value Testing for Integers, Floats, and Money

Suppose `quantity` must be between 1 and 1,000.

| Input | Expected outcome | Reason |
| --- | --- | --- |
| `1` | Valid | Exact lower bound |
| `1000` | Valid | Exact upper bound |
| `0` | Reject | Below min |
| `-1` | Reject | Negative value |
| `1001` | Reject | Exceeds max |
| `1.5` | Reject | Not an integer |
| `"2"` | Reject or convert explicitly per API | Wrong JSON type; no silent coercion |
| `null` | Reject | Required field cannot be null |
| Huge integer | Reject | Exceeds safe data type bounds |
| `NaN`, `Infinity` | Reject | Not valid standard JSON numbers |
| Missing value | Reject | `quantity` is required |

### 8.1. Numeric Overflow and Precision Loss

Different formats and languages have different numeric bounds:

- Java **`int`** is a signed 32-bit integer; **`long`** is signed 64-bit.
- JavaScript **`Number`** uses IEEE 754 binary64 floating-point; it cannot represent all integers beyond **`Number.MAX_SAFE_INTEGER`** accurately.
- MongoDB distinguishes BSON numeric types: `int32`, `int64`, `double`, `decimal128`.
- DynamoDB encodes `Number` attributes under service precision/range rules; clients must convert values properly rather than assuming JavaScript `Number` handles arbitrary large numbers.
- Cassandra CQL distinguishes **`int`**, **`bigint`**, **`decimal`**, **`float`**, and **`double`**.

Example:

~~~javascript
const unsafeId = 9007199254740993;

// Do not use Number to preserve integers beyond the safe range:
console.log(Number.isSafeInteger(unsafeId)); // false
~~~

If an ID, amount, or counter can exceed the language's safe numeric bounds, choose matching types and serialization **across the entire data path**, not just in the database. String IDs are usually far safer than forcing identifiers into numbers.

### 8.2. Money and Rounding

Never add monetary amounts using **`float`/`double`** assuming exact currency arithmetic.

~~~text
unitPriceMinor = 125000 (defined minor unit)
quantity       = 2
lineTotalMinor = 250000
~~~

Guard multiplication against overflow and apply fees/discounts in the agreed rounding order. Across currencies with different minor scales, an integer “minor unit” is only meaningful when currency and scale rules are known.

**Price 0** may be valid for free items, whereas **quantity 0** may be invalid for creating an order. Never apply the exact same “must be > 0” rule blindly to every numeric field.

## 9. Strings and Unicode: Boundaries Are More Than Length

A valid string also depends on encoding, normalization, and identifier rules.

Cases to examine:

- Empty string **`""`** and whitespace-only strings **`"   "`**.
- Should leading/trailing whitespace be preserved; does trimming alter valid display names?
- Is length measured in **UTF-8 bytes**, **Unicode code points**, or user-perceived characters (*grapheme clusters*)?
- Vietnamese accented characters can have distinct Unicode sequences that look visually identical.
- Do casing, Vietnamese diacritics, collation, and case-folding affect uniqueness?
- Are control characters, newlines, zero-width characters, bidirectional controls, or emojis allowed?
- Can extremely long strings cause memory spikes, oversized indexes, or log bloat?
- Do IDs allow spaces, hyphens, or international characters, or ASCII only?
- Do emails and URLs need dedicated rules for format/IDN/punycode?

### 9.1. Validating “Display Names” Differs from “Identifiers”

~~~text
displayName:
    Allows Unicode and Vietnamese diacritics.
    Min/max bounds per UX and data safety.
    May preserve intentional spaces.

orderId:
    Allows only characters defined by the ID contract.
    Bounded length and uniqueness.
    Do not use displayName as a storage key without canonicalization.

username:
    Requires explicit normalization/case-fold rules.
    Uniqueness must be enforced by the database
    via keys, unique indexes, or conditional writes.
~~~

For instance, **`"Nguyễn"`** and a string using combining Unicode marks look identical yet have different bytes. You cannot simply lowercase strings and assume uniqueness works across all languages. Contracts should lock down the normalization algorithm (if applied) before generating keys, and plan safe migrations whenever algorithms change.

### 9.2. Check Byte Limits Before Storage

A field with **`maxLength: 500`** characters is not guaranteed to occupy at most **500 bytes**. UTF-8 uses multiple bytes for many Unicode characters. When databases, indexes, or message brokers enforce byte limits, measure the serialized byte length. Also bound total document size and nesting depth so many small fields cannot add up to an oversized payload.

## 10. Dates, Times, and Timezones as Boundary Data

An application might receive:

~~~text
2026-11-14T10:30:00Z
2026-11-14T17:30:00+07:00
2026-11-14
2026-11-14 10:30
~~~

The first two lines represent the same instant using different offsets. The third line is a **calendar date** with no instant. The last line lacks a timezone, failing to identify a unique instant.

Distinguish:

- **Instant/timestamp:** an absolute point in time, typically serialized in UTC.
- **Local date:** a business calendar date such as birthdate, invoice date, or stay date.
- **Local time:** time of day, possibly unbound to a date or timezone.
- **Zoned date/time:** local time paired with a named timezone such as `Asia/Ho_Chi_Minh`.
- **Offset:** `+07:00` is only an offset at a specific moment, not a substitute for full timezone rules.

### 10.1. Temporal Edge Cases to Test

| Scenario | Validation question |
| --- | --- |
| Non-existent date | Is `2026-02-30` rejected? |
| Leap year | For which years is Feb 29 valid? |
| Offsetless timestamp | Does the API accept it or require an offset? |
| Month/year rollover | How are buckets computed in the business timezone? |
| Daylight saving time | How are repeated or non-existent local times handled? |
| Late-arriving events | Grouped by event time or processing time? |
| Client-sent `createdAt` | Must clock tampering be prevented? |
| `expiresAt` before `createdAt` | Is it allowed; how is cross-field validation enforced? |

Example rules:

~~~text
createdAt:
    server-assigned as a UTC instant.

businessDay:
    computed in the agreed business timezone,
    not by slicing the first 10 characters of arbitrary timestamp strings.

expiresAt:
    must be strictly after createdAt for a valid lease/expiration.
~~~

A schema checking only **`bsonType: date`** does not enforce **`expiresAt > createdAt`**. Cross-field constraints require domain logic, expressive validators, or transactions depending on design.

## 11. Objects, Arrays, Collections, and Nested Payloads

NoSQL schemas frequently contain arrays and objects, yet many bugs span beyond a single scalar field.

Example order request:

~~~json
{
  "orderId": "O-101",
  "items": [
    { "sku": "P-100", "quantity": 2 },
    { "sku": "P-100", "quantity": 1 }
  ]
}
~~~

Each element may be well-typed individually, yet if the contract requires **each SKU to appear at most once**, this request violates the cross-item rule. JSON Schema can bound element counts or whole-item uniqueness, whereas “unique by `sku` property only” usually requires custom logic or representing `items` as a map keyed by `sku`.

Bounds to decide explicitly:

- **`minItems`/`maxItems`:** can a cart be empty; what is the maximum line count?
- **`minProperties`/`maxProperties`:** how many keys may `metadata` contain?
- **Maximum depth:** can 1,000-level nested objects exhaust parser memory/stack?
- **Total payload size:** many small fields—say 100,000 keys—create huge payloads.
- **Duplicate JSON keys:** how does the parser handle repeated property names—reject or “last wins”?
- **Duplicate array elements:** are duplicates allowed; uniqueness over whole items or a sub-key?
- **Array order:** does element order carry meaning?
- **Mixed element types:** are heterogeneous arrays `[1, "two", null]` permitted?
- **Empty collections vs. null:** do they differ across your database and drivers?

### 11.1. Avoid Unbounded Arbitrary Metadata

A field like:

~~~json
{
  "metadata": {
    "anything": "value"
  }
}
~~~

can be handy for extensibility, yet must not remain unbounded if indexed, logged, returned via APIs, or emitted in events. Define **namespace allowlists**, max key length, max key count, total byte size, and allowed value types, especially when external clients supply metadata.

## 12. MongoDB: Collection Validators with `$jsonSchema`

MongoDB clearly illustrates a flexible schema that still supports database-level validation. A new **`orders`** collection can be created with a validator (illustrative `mongosh` syntax):

~~~javascript
db.createCollection("orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "tenantId",
        "orderId",
        "quantity",
        "unitPriceMinor",
        "currency",
        "status",
        "processingMode",
        "createdAt",
        "schemaVersion"
      ],
      properties: {
        tenantId: {
          bsonType: "string",
          minLength: 1
        },
        orderId: {
          bsonType: "string",
          minLength: 3,
          maxLength: 64
        },
        quantity: {
          bsonType: "int",
          minimum: 1,
          maximum: 1000
        },
        unitPriceMinor: {
          bsonType: "long",
          minimum: 0
        },
        currency: {
          enum: ["VND", "USD"]
        },
        status: {
          enum: ["PENDING", "PAID", "CANCELLED"]
        },
        processingMode: {
          enum: ["STANDARD", "EXPRESS"]
        },
        createdAt: {
          bsonType: "date"
        },
        schemaVersion: {
          bsonType: "int",
          minimum: 2
        },
        note: {
          bsonType: ["string", "null"],
          maxLength: 500
        }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
~~~

A valid record using matching BSON types:

~~~javascript
db.orders.insertOne({
  tenantId: "T1",
  orderId: "O-101",
  quantity: NumberInt(2),
  unitPriceMinor: NumberLong("125000"),
  currency: "VND",
  status: "PENDING",
  processingMode: "STANDARD",
  createdAt: ISODate("2026-11-14T10:30:00Z"),
  schemaVersion: NumberInt(2),
  note: null
});
~~~

### 12.1. BSON Types Differ from JSON Types

Standard JSON Schema has **`integer`** or **`number`**, whereas MongoDB stores **BSON** with **`int`**, **`long`**, **`double`**, and **`decimal`**. A number that looks like an integer in JSON or JavaScript might be serialized by a driver into a different BSON type than the validator expects.

If the schema mandates **`unitPriceMinor`** as **`long`**, writers must consistently serialize it as BSON int64. Never “fix” mismatches by loosening the validator to accept all numeric types if business rules demand strict integer bounds and precision.

### 12.2. `required` Does Not Forbid `null`

**`required`** checks field presence. If a field is present with value `null`, it is not missing; whether it passes depends on type constraints. For example, **`note`** may be `null` because **`bsonType: ["string","null"]`** allows it, whereas **`quantity: null`** fails **`bsonType: "int"`**.

### 12.3. Extra Fields and `_id`

To reject undeclared fields, consider **`additionalProperties: false`** per MongoDB's supported syntax. Remember MongoDB documents always carry **`_id`**; enabling `additionalProperties: false` requires **declaring/allowing `_id`** in the schema to avoid rejecting valid documents with IDs. The example above leaves `additionalProperties` unset to isolate that concern.

For security, never rely on this alone against mass assignment: still enforce an **API-level allowlist** and prevent clients from setting system fields like `role`, `tenantId`, or `status`.

## 13. MongoDB: Validation Modes and Pre-Existing Data

When adding a validator to an existing collection, separate **write evaluation mode** from **existing stored data state**.

Common options:

- **`validationAction: "error"`**: rejects writes violating the validator within the configured scope.
- **`validationAction: "warn"`**: logs violations while permitting writes; suited for observing before tightening, not true enforcement.
- **`validationLevel: "strict"`**: applies validation to inserts and updates governed by the validator.
- **`validationLevel: "moderate"`**: handles pre-existing documents that already violate the validator more leniently; verify exact semantics for your MongoDB version.

On a populated collection, updating the validator **does not automatically backfill or clean legacy documents**. Documents created before enabling the rule can still hold mistyped fields. **Audit existing data**, count invalid records, fix them in batches, or apply versioned transitions.

Additionally, authorized import tools can pass **`bypassDocumentValidation`** on supported operations. Operational procedures must lock down permissions rather than assuming every write path goes through identical validation.

### 13.1. Single-Document Validation Does Not Guarantee Uniqueness

If **`orderId`** must be unique per tenant, `minLength` validation is insufficient. Create an appropriate unique index:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);
~~~

Similarly, if transitioning from `PENDING` to `PAID` may happen only once, guard the update with a condition filter:

~~~javascript
const result = db.orders.updateOne(
  {
    tenantId: "T1",
    orderId: "O-101",
    status: "PENDING"
  },
  {
    $set: { status: "PAID" }
  }
);

if (result.modifiedCount !== 1) {
  // Order does not exist, is not in PENDING, or nothing changed.
}
~~~

The validator checks that **`status` belongs to the enum**, yet does not know **`PENDING → PAID`** is valid while **`CANCELLED → PAID`** is forbidden. Status/version preconditions or business transactions must protect state transitions.

## 14. DynamoDB: Flexible Schema, Yet Keys and Write Conditions Are Critical

DynamoDB does not require declaring every attribute of every item upfront. A table defines primary keys, optional indexes, and API type/size limits; non-key attributes can vary across items.

Example item in DynamoDB API `AttributeValue` format:

~~~json
{
  "PK": { "S": "TENANT#T1" },
  "SK": { "S": "ORDER#O-101" },
  "quantity": { "N": "2" },
  "unitPriceMinor": { "N": "125000" },
  "currency": { "S": "VND" },
  "status": { "S": "PENDING" },
  "processingMode": { "S": "STANDARD" }
}
~~~

The database enforces that **`PK`/`SK`** satisfy key schemas, yet does not enforce **`quantity` 1–1,000**, **`status` enum**, or **non-negative `unitPriceMinor`** on every `PutItem` just because the application documented them in code.

### 14.1. Validate Before `PutItem`

The service layer should:

1. Parse inputs and reject type mismatches.
2. Source `tenantId` exclusively from authenticated identity.
3. Apply defaults for missing fields per contract.
4. Validate the complete item about to be written.
5. Use **`PutItem`** with a **`ConditionExpression`** to prevent overwriting an existing key when uniqueness is required.

Conceptual example:

~~~text
PutItem:
    PK = TENANT#T1
    SK = ORDER#O-101
    ... validated attributes

ConditionExpression:
    attribute_not_exists(PK)
~~~

The condition on `PutItem` checks **whether an item already exists** at that key; it **does not replace general payload validation**.

### 14.2. Conditional Updates Protect Current State

If payment capture is allowed only from `PENDING`:

~~~text
UpdateItem:
    Key = (PK, SK)

UpdateExpression:
    SET #status = :paid

ConditionExpression:
    #status = :pending

ExpressionAttributeNames:
    #status = "status"

Values:
    :paid = "PAID"
    :pending = "PENDING"
~~~

This checks the **current item state** atomically during update to handle concurrency. Request validation and idempotency/transactions are still needed if multiple items are involved.

### 14.3. `if_not_exists` Is Not a System-Wide Default

In DynamoDB `UpdateExpression`, **`if_not_exists(path, value)`** sets a fallback when an attribute is absent during that update. While useful for certain mutations:

- It does not cause all `PutItem`/`UpdateItem` calls to enforce schema defaults automatically.
- It does not validate incoming fields carrying invalid values.
- An attribute of type **`NULL`** still exists; never silently treat it as missing.
- Under concurrent writers, check preconditions and business intent to avoid unintended writes.

Whenever a default affects secondary indexes or authorization, **explicitly write the normalized value** rather than relying solely on read-time fallbacks.

## 15. Cassandra/ScyllaDB: Column Schemas and Value-Domain Validation

CQL represents a NoSQL family with explicit table schemas:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id text,
    quantity int,
    unit_price_minor bigint,
    currency text,
    status text,
    processing_mode text,
    created_at timestamp,
    schema_version int,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

The database checks CQL column types on write. However, **`quantity int`** accepts any signed 32-bit integer, not **`quantity >= 1`**. **`status text`** does not restrict values to a business enum.

Writes from services must still validate:

~~~text
quantity: integer, 1..1000
unit_price_minor: >= 0, within bigint bounds and business cap
currency: within allowed set
status: per state machine
processing_mode: service-assigned default if missing
~~~

For conditional updates, a CQL engine supporting lightweight transactions uses syntax like:

~~~sql
UPDATE orders_by_id
SET status = 'PAID'
WHERE tenant_id = ? AND order_id = ?
IF status = 'PENDING';
~~~

LWT carries specific performance costs and semantics per engine/version; it provides concurrency control **for the declared condition**, rather than turning arbitrary multi-table CQL statements into serializable relational transactions.

### 15.1. Missing, Null, UNSET, and Tombstones

In CQL, omitting a column, passing **`null`**, or using driver/bound-statement **`UNSET`** produces different behavior regarding existing values and tombstones. Never treat all three identically when building PATCH APIs or migrations.

In addition:

- Primary keys must be supplied in valid format per API contract.
- Collection types carry specific update/delete semantics.
- TTL expires values; a field missing due to TTL differs semantically from a field that was never created.
- Some wide-column engines offer `counter` columns with distinct schema/retry rules compared to `bigint`.
- Cassandra and ScyllaDB differ in features and versions; never copy unverified default or validation assumptions from one to the other.

Therefore, domain validation and defaulting generally belong in the service/consumer layer, while the CQL schema enforces storage types and key structure.

## 16. Redis and Search Indexes: Do Not Confuse Command Types with Data Schemas

### 16.1. Redis

Redis strings, hashes, sets, and sorted sets each have their own operations. Example:

~~~redis
HSET order:T1:O-101 quantity 2 status PENDING processingMode STANDARD
HGETALL order:T1:O-101
~~~

A hash accepts arbitrary field names; **`HSET`** does not know `quantity` must be 1–1,000 or `status` belongs to an enum. **`HINCRBY`** checks that a value fits integer arithmetic, yet that does not replace a full-object schema.

If Redis stores JSON via modules or extensions, verify the specific version/module and its validation capabilities. Never assume every JSON setup in Redis includes MongoDB-style collection validators.

When Redis acts as a **cache**, use versioned schemas and fallbacks, yet never let the cache become the sole guardian of critical invariants if durability/consistency cannot meet business guarantees.

### 16.2. Elasticsearch/OpenSearch and Mappings

A search index defines a **mapping** specifying how fields are indexed (keyword, date, numeric, text). Dynamic mapping can auto-register new fields or, under strict settings, reject unrecognized fields. However:

- A mapping is not a complete validator for required fields and cross-field rules.
- Some engines support **`coercion`** or **`ignore_malformed`** per mapping; unchecked, they can make indexed results diverge from expectations.
- **`null_value`** specifies a substitute value indexed when a field is null, yet does not rewrite **`_source`** into a stored default.
- Search data is usually a **read model**; the authoritative source still requires its own schema and transactions.

Never conclude source data is valid merely because search queries execute without error.

## 17. Java: API-Layer Validation and Detecting Missing vs. Null Cleanly

In Java backends, combine Jakarta Bean Validation with JSON parsing and domain logic. Example create DTO:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.PositiveOrZero;

public record CreateOrderRequest(
    @NotBlank String orderId,
    @NotNull @Min(1) @Max(1000) Integer quantity,
    @NotNull @PositiveOrZero Long unitPriceMinor,
    @NotNull @Pattern(regexp = "VND|USD") String currency,
    String processingMode,
    String note
) {}
~~~

Annotations express part of the schema; the service must still:

- Enforce `orderId` length and pattern.
- Enforce business caps on monetary values.
- Distinguish **omitted `processingMode`** from **explicit `processingMode: null`**, if required by contract.
- Cap `note` at 500 characters.
- Assign `tenantId`, `status`, and `createdAt` server-side.
- Protect uniqueness/state transitions via database operations.
- Return structured validation errors without leaking internal database exceptions.

### 17.1. Why Simple DTOs Fail to Distinguish Missing vs. Null

Under typical deserialization configs, both requests:

~~~json
{}
~~~

~~~json
{
  "processingMode": null
}
~~~

produce an object with **`processingMode == null`**. If the contract dictates that only missing gets the default, binding straight into that DTO **loses field presence information**.

Inspect presence using **Jackson `JsonNode`** or a tri-state wrapper (missing/null/value):

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.Set;

public final class RequestDefaults {
    private static final Set<String> MODES =
        Set.of("STANDARD", "EXPRESS");

    public static String resolveProcessingMode(JsonNode root) {
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        JsonNode mode = root.get("processingMode");

        // get(...) returns null when the field is absent.
        if (mode == null) {
            return "STANDARD";
        }

        // Explicit JSON null is not missing.
        if (!mode.isTextual()) {
            throw new IllegalArgumentException(
                "processingMode must be a string"
            );
        }

        String value = mode.textValue();

        if (!MODES.contains(value)) {
            throw new IllegalArgumentException(
                "Unsupported processingMode"
            );
        }
        return value;
    }
}
~~~

This snippet illustrates **one** field to clarify semantics; avoid hand-rolling an entire JSON Schema validator when mature libraries already fit the project. With Jackson, consider rejecting duplicate JSON properties and strict type coercion rather than relying on a library version's default coercion quirks without verification.

### 17.2. Request Validation Is Not Database Validation

Even thorough DTO validation is bypassed when writes come from batch jobs, importers, test fixtures, migrations, or event consumers. Those paths must share the same contract, plus database-level constraints where supported.

Moreover, **`@Min`** annotations cannot prevent two concurrent requests from reading `stock = 1` and both decrementing it. Use **conditional updates/transactions** to protect concurrency invariants.

## 18. PUT, PATCH, and JSON Merge Patch: What Does a Missing Field Mean?

Update semantics govern both defaults and validation.

### PUT — Replace the Entire Resource per Contract

A `PUT` API typically expects a **full representation**. If `processingMode` is required in the stored representation and omitted by the client, the server needs an explicit rule: reject, apply the API default, or preserve the old value? Never mix conventions inconsistently across endpoints.

### PATCH — Modify Only Specified Fields

In a typical partial update:

~~~json
{
  "note": "Deliver at reception desk"
}
~~~

Omitted fields must **remain unchanged**. Never reset `status`, `price`, or `processingMode` to defaults.

### JSON Merge Patch — `null` Means Removal

If an API adopts **JSON Merge Patch** (RFC 7396), a member with **`null`** in the patch object means **remove that member** from the target, not “store JSON null.” That is why APIs must document which PATCH semantics they implement:

~~~json
{
  "note": null
}
~~~

With JSON Patch (RFC 6902), deletion is explicitly represented via **`op: remove`**. Neither standard applies automatically to every `PATCH` endpoint; a product can define custom PATCH rules, provided they are documented.

### 18.1. Validate the Resulting State, Not Only the Patch Fragment

Even a patch containing one well-typed field can leave the resulting document in an invalid cross-field state.

Example:

~~~text
stored:
    startAt = 10:00
    endAt   = 12:00

patch:
    startAt = 13:00
~~~

The new `startAt` parses fine on its own, yet **`startAt < endAt`** is violated. Validate the **resulting state** within the proper update boundary. Under concurrent edits, use versioning/CAS or transactions so you never validate against a stale snapshot and overwrite newer state.

## 19. Cross-Field Validation and Invariants Beyond Static Schemas

Many rules inspect multiple fields:

~~~text
If processingMode = EXPRESS:
    shippingAddress must be complete.
If couponCode is not null:
    discountAmount must be validly determined.
expiresAt must be after createdAt.
paidAmount cannot exceed amountDue without dedicated logic.
status = PAID must carry a valid paymentId.
~~~

These can be partially expressed via **`if/then/else`**, **`oneOf`**, or validator expressions depending on tooling; however, support varies widely across JSON Schema libraries, MongoDB validators, and application languages. Not every rule fits cleanly inside a static schema file.

More importantly, many rules depend on **data outside the document**:

- Username must be unique within the tenant.
- Reservation must not double-book an active seat.
- Stock cannot go negative under concurrent checkouts.
- Coupon must still be valid and within usage quota.
- `ADMIN` role cannot be granted unless the caller is authorized.

These go beyond syntax validation. They require **reading authoritative reference data with proper consistency**, checking authorization, unique indexes, transactions, or conditional writes, plus timeout/retry handling.

## 20. Schema Evolution: Moving from Version 1 to Version 2

NoSQL flexibility means a collection may hold multiple document versions simultaneously for a long time. Manage this via **schema evolution**, rather than waiting for old data to vanish on its own.

Suppose:

~~~json
{
  "orderId": "O-101",
  "quantity": 2,
  "schemaVersion": 1
}
~~~

V2 adds **`processingMode`**, **`currency`**, and **`createdAt`**. Decisions needed:

1. Can `currency` for legacy orders be inferred from tenant/store, or must it come from historical records?
2. Was `processingMode` for legacy orders truly equivalent to `STANDARD`?
3. Does `createdAt` exist in logs or another source? Never stamp all old orders with migration execution time.
4. Do new queries filter on `processingMode`/`currency`? If so, is read fallback sufficient or is a backfill required?
5. Are old app instances still writing v1 during rolling deployment?
6. Do old consumers understand v2 events?
7. Will DB validation reject legacy records when updating unrelated fields?
8. If the backfill has a bug, can you roll back without breaking updates written afterward?

### 20.1. Expand → Migrate → Contract

A phased rollout is far safer than an abrupt hard schema switch:

~~~mermaid
flowchart TD
    A[Measure legacy data and invalid cases] --> B[Expand: readers accept v1 and v2]
    B --> C[New writers write v2 with explicit defaults]
    C --> D[Backfill v1 in checkpointed batches]
    D --> E[Reconcile counts, indexes, and semantics]
    E --> F[Tighten validation / stop v1 writers]
    F --> G[Contract: remove fallback once safe]
~~~

The expand phase supports both v1/v2; migration normalizes legacy records; contract enforces v2. Never tighten **`required`** in the database while most legacy records remain unmigrated and legacy writers remain active, if doing so breaks valid API calls.

### 20.2. Backfills Must Not Overwrite Newer Updates

A migration job reads a v1 document, and concurrently a live request updates that order. If the job writes back the whole stale document with `processingMode` added, it overwrites the newer update. You need:

- Updates targeting only the added fields.
- Conditions on **`schemaVersion`/`version`** or missing fields.
- Small batches, checkpoints, and idempotent retries.
- Conflict tracking; never unconditionally overwrite on retry.
- Tested rollback and reconciliation of converted records.

Illustrative MongoDB idea:

~~~javascript
db.orders.updateMany(
  {
    processingMode: { $exists: false },
    schemaVersion: 1
  },
  {
    $set: {
      processingMode: "STANDARD",
      schemaVersion: 2
    }
  }
);
~~~

This example is **only valid if every v1 record genuinely defaulted to `STANDARD` and lacked no other v2 fields**. In production, convert the complete schema and quarantine/resolve exceptions before declaring migration complete.

## 21. Schema Validation for Events and Asynchronous Systems

A database record may be valid while the event published to a broker breaks consumers—for instance, a producer renames **`unitPriceMinor`** to **`price`** while older consumers still expect the old name.

An event contract should include:

~~~json
{
  "eventId": "E-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "aggregateId": "O-101",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-14T10:30:00Z",
  "payload": {
    "tenantId": "T1",
    "quantity": 2,
    "unitPriceMinor": 125000,
    "currency": "VND",
    "processingMode": "STANDARD"
  }
}
~~~

Verify:

- Does the **producer** emit events matching the declared version with all required fields and types?
- Can **consumers** process older versions still in queues or replays?
- Which defaults are materialized by the producer; should consumers infer new defaults from old events?
- Do new fields preserve backward/forward compatibility per policy?
- Did any field change semantics while keeping the same name?
- Are duplicate and out-of-order events guarded by `eventId` and `aggregateVersion`?
- Are message size limits, nesting depth, PII, and retention addressed?

A **schema registry** or typed format like Avro/Protobuf helps enforce compatibility, yet valid structure still does not solve **idempotency, business invariants, or event ordering**.

## 22. Security Risks of Loose Validation

Weak schemas do not merely cause data bugs—they can open security vulnerabilities.

### 22.1. Mass Assignment

Client sends:

~~~json
{
  "orderId": "O-101",
  "quantity": 2,
  "status": "PAID",
  "tenantId": "another-tenant",
  "isAdmin": true
}
~~~

If the service blindly copies every request field into the stored document, clients can overwrite server-owned fields. Enforce an **allowlist of mutable fields**, derive tenant from authentication, and check authorization on state transitions. A DB validator can block undeclared fields, yet cannot decide which caller is authorized to transition `status` from `PENDING` to `PAID`.

### 22.2. Key Injection and Dynamic Update Paths

Never build dynamic operator commands or nested update paths directly from unvalidated user objects. In MongoDB, validate/sanitize data used in filters and updates; in Redis, never concatenate untrusted `tenantId` inputs into keys accessing another tenant's data. Use parameterized APIs, field-name allowlists, and strict tenant scoping.

### 22.3. Resource-Exhaustion Payloads

A massive JSON body, arrays with hundreds of thousands of elements, or deeply nested objects can exhaust CPU/RAM before business logic even runs. Enforce body byte limits, parser depth caps, element count limits, timeouts, and batch size limits at the ingress boundary—do not wait for the database to reject oversized items.

### 22.4. Validation Errors Must Be Information-Safe

API error responses should tell callers which field failed without leaking internal schemas, database queries, other tenants' data, or secrets. Never dump full requests containing personal data to logs solely for debugging. Log error codes, field paths, `requestId`, and appropriately authorized telemetry.

## 23. Designing Consistent Validation Error APIs

Validation errors should be machine-readable and actionable for client developers:

~~~json
{
  "error": "VALIDATION_FAILED",
  "message": "Request payload does not satisfy the contract",
  "requestId": "req-123",
  "details": [
    {
      "path": "quantity",
      "code": "OUT_OF_RANGE",
      "min": 1,
      "max": 1000
    },
    {
      "path": "processingMode",
      "code": "INVALID_ENUM",
      "allowed": ["STANDARD", "EXPRESS"]
    }
  ]
}
~~~

Distinguish error classes:

| Error category | Example | Meaning |
| --- | --- | --- |
| **INVALID_JSON** | Malformed JSON syntax | Payload could not be parsed. |
| **UNKNOWN_FIELD** | Client sends `isAdmin` | Undeclared field is not permitted. |
| **TYPE_MISMATCH** | `quantity = "two"` | Wrong data type. |
| **MISSING_REQUIRED** | `orderId` omitted | Required field missing. |
| **EXPLICIT_NULL_NOT_ALLOWED** | `quantity = null` | Field present, yet `null` is forbidden. |
| **OUT_OF_RANGE** | `quantity = 0` or `1001` | Valid type, yet outside allowed range. |
| **INVALID_FORMAT** | Invalid timestamp | Fails format/semantic rules. |
| **BUSINESS_CONFLICT** | `orderId` already exists | Conflicts with current state. |
| **STATE_TRANSITION_DENIED** | `CANCELLED → PAID` | Violates state machine. |
| **FORBIDDEN** | Caller edits another tenant's field | Authorization failure, not just schema error. |

Specific HTTP status codes depend on API contracts; many APIs use **400** for invalid input, **409** for state/uniqueness conflicts, and **403** for authorization failures—follow existing system conventions rather than inventing rigid overrides. What matters most is **accurate classification**, so clients do not endlessly retry permanently invalid inputs.

## 24. Boundary-Value Test Matrix

Tests should partition the **input domain**: typical valid cases, exact boundaries, out-of-bounds, missing, null, wrong types, and security-sensitive inputs.

| Category | Test case | Expected result under example contract |
| --- | --- | --- |
| Quantity | `1` | Accept |
| Quantity | `1000` | Accept |
| Quantity | `0`, `-1`, `1001` | Reject |
| Quantity | `1.5`, `"2"`, `null` | Reject |
| Price minor | `0` | Accept if free items are allowed |
| Price minor | Negative value | Reject |
| Price minor | Over cap or precision lost on parse | Reject |
| Currency | `VND` | Accept |
| Currency | `"vnd"`, `"EUR"` if not in enum | Reject or map per explicit policy |
| Processing mode | Missing | Default to `STANDARD` |
| Processing mode | `null` | Reject; do not default |
| Processing mode | `EXPRESS` | Accept |
| Note | Missing | Preserve missing per contract |
| Note | `null` | Accept per contract |
| Note | 500-character string | Accept |
| Note | 501-character string | Reject |
| Order ID | Empty, too long, invalid characters | Reject |
| JSON object | Undeclared `isAdmin` field | Reject |
| JSON object | Duplicate property name | Reject per parser policy |
| Array | Empty, `> maxItems`, mistyped element | Per defined rules |
| Time | Non-existent date, missing timezone | Reject if offset instant is required |
| PUT/PATCH | `processingMode` omitted in `PATCH` | Preserve existing value |
| Legacy record | Missing new field | Read via compatibility or backfill; never silently misinterpret |
| Concurrent writes | Two requests with same `orderId` | At most one create succeeds |
| Import/consumer | Out-of-schema payload | Blocked or quarantined per policy |

Test **`min-1, min, min+1, max-1, max, max+1`** for numeric bounds and lengths, not only “happy-path” inputs. For Unicode strings, test combining marks, emojis, Vietnamese diacritics, whitespace, and different normalization forms.

### 24.1. Property-Based and Fuzz Testing

Beyond hand-written cases, automatically generate:

- Integers around `int32`/`int64` boundaries and business ranges.
- Random strings with Unicode, control characters, and large lengths.
- Deeply nested JSON, empty arrays, and mistyped elements.
- Missing, null, or duplicate fields.
- Dates/times around month ends, leap years, and timezones.
- Sequences of PATCH updates transitioning across multiple schema versions.

Key property:

~~~text
For every accepted CreateOrderRequest:
    quantity ∈ [1, 1000]
    currency ∈ {VND, USD}
    processingMode ∈ {STANDARD, EXPRESS}
    tenantId is the authenticated tenant
    initial status is PENDING
    stored record satisfies stored schema
~~~

Also write dedicated concurrency/transaction tests: generating valid single requests does not prove **two valid concurrent requests** preserve uniqueness or avoid overselling.

## 25. Cross-Layer Testing to Prevent Divergent Schema Interpretations

A crucial lesson in NoSQL is that **the same field passes through many distinct systems**:

~~~text
Frontend JSON
    -> API parser
    -> Java DTO
    -> Domain model
    -> Driver serialization
    -> Database BSON/item/column
    -> CDC event
    -> Consumer
    -> Search index/cache
    -> Read API
~~~

For example, `unitPriceMinor` is a **`long`** in Java yet a JavaScript consumer parses it into an unsafe `Number`; `createdAt` is an instant in the DB yet exported without a timezone; or `processingMode` is missing in v1 documents while the search index only knows v2.

Contract testing should include:

1. **Round-trip tests:** write via driver and read back, verifying types and precision stay intact.
2. **Cross-language tests:** pass identical payloads across Java/JavaScript or diverse producers/consumers.
3. **Schema compatibility tests:** new readers handle old records/events per policy, and old readers handle newly added fields gracefully.
4. **Migration tests:** backfills do not drop fields or overwrite concurrent updates.
5. **Index/query tests:** missing/null/defaulted records query properly on migrated data.
6. **Authorization tests:** clients cannot mutate system fields via create/patch/bulk endpoints.
7. **Failure tests:** when one stage rejects invalid data, no partial commit or invalid event leaks downstream.
8. **Retention/TTL tests:** fields disappearing due to TTL/deletion are not misinterpreted as business defaults if their meaning differs.

## 26. Rolling Out Validation on an Already-Populated Collection

Suppose a production system holds 10 million documents where some `quantity` values are strings from an older version. Turning on a strict validator immediately can break updates touching those legacy documents.

A controlled rollout workflow:

~~~mermaid
flowchart TD
    A[Define contract and field ownership] --> B[Inventory existing types and bad data]
    B --> C[Enforce validation in producers/APIs]
    C --> D[Observe warn/shadow validation if supported]
    D --> E[Backfill legacy data in checkpointed batches]
    E --> F[Reconcile counts and queries/indexes]
    F --> G[Enable database enforcement]
    G --> H[Monitor errors and follow rollback plan]
~~~

Detailed steps:

1. **Inventory data:** count missing, null, mistyped, out-of-range, unknown enum, and extraneous fields per `schemaVersion`.
2. **Lock down policy:** which values can be auto-repaired, which need operator review, and which must be quarantined?
3. **Fix all write paths first:** APIs, consumers, importers, and batch jobs must all obey the contract.
4. **Shadow/warn validation:** collect validation metrics without blocking writes if the engine supports a warn mode.
5. **Small-batch backfill:** checkpointed, idempotent, version-conditioned, and rate-limited.
6. **Reconcile:** verify `schemaVersion`, remaining invalid records, new indexes, and query impact.
7. **Enable enforcement:** pick explicit action/level per DB version, avoiding unexpected disruptions to legacy updates.
8. **Monitor:** validation error rates, migration failures, rejected requests, write latency, and retries.
9. **Conditional rollback:** if tightening a rule breaks traffic, have a way to relax/revert without losing records updated in the meantime.

Never mutate millions of records with an unconditional update just to “populate a new field” without checking historical semantics.

## 27. Common Mistakes

**“NoSQL is schemaless, so validation isn't needed.”** Applications always have contracts. Bad data causes failures during parsing, indexing, calculations, or migrations.

**“`required` means non-null and non-empty.”** `required` only checks presence; `null`, empty strings, and range limits require separate rules.

**“Putting `default` in JSON Schema makes the database assign it.”** `default` is an annotation in the standard; applying defaults must be done explicitly by tools or application code.

**“Missing and `null` are always equivalent.”** They differ in request semantics, PATCH, queries, indexes, and update expressions.

**“Using `||` for defaults is safe.”** It silently overwrites `0` and `false`, which are valid values in many contracts.

**“Numbers in JSON always fit `long` accurately.”** Libraries and languages differ in numeric ranges, precision, and coercion.

**“Database validators replace business transactions.”** A schema-valid order can still collide on ID, make illegal state transitions, or oversell stock without conditional writes.

**“A new schema automatically fixes old documents.”** Changing a validator does not backfill history, and strict modes can break updates on legacy records.

**“Omitting a field in PATCH means reset to default.”** In partial updates, omitting a field normally means leave it unchanged.

**“Having enough fields to save is enough for read models.”** Fields defaulted only on read may be unindexed; direct database queries still see them as missing.

**“All JSON databases share the same JSON Schema.”** MongoDB `$jsonSchema`, API JSON Schema libraries, and search mappings are distinct mechanisms.

**“Validating before writing prevents overselling.”** Pre-write checks on stale reads can be invalidated by concurrent transactions; conditional writes or transactions are required.

## 28. Practice Lab: Coupon Validator

Build a coupon creation API with this model:

~~~json
{
  "couponCode": "WELCOME10",
  "tenantId": "T1",
  "discountType": "PERCENT",
  "discountValue": 10,
  "maxUses": 100,
  "usedCount": 0,
  "validFrom": "2026-11-14T00:00:00Z",
  "validUntil": "2026-12-31T23:59:59Z",
  "enabled": true
}
~~~

### Requirements

- **`couponCode`** is a string with defined format and length; unique within a tenant.
- **`discountType`** is only **`PERCENT`** or **`FIXED_AMOUNT`**.
- If `PERCENT`, **`discountValue`** falls within an allowed range, e.g., 1–100.
- If `FIXED_AMOUNT`, the value must be positive and paired with an appropriate currency.
- **`maxUses`** may be omitted if “unlimited” is valid, yet never silently treat `null = 0` without explicit policy.
- **`usedCount`** starts at 0 and is server-managed; clients must not submit it to grant themselves quota.
- **`validUntil`** must be after **`validFrom`**.
- **`enabled`** defaults to `true` on creation, yet an explicit `false` must be preserved.
- When redeeming a coupon, guarantee **`usedCount < maxUses`** (when capped) and never double-count retried `requestId`s.

### Exercises for Learners to Solve

1. Write the request schema distinguishing client-owned and server-owned fields.
2. Decide what **missing**, **`null`**, and **`0`** mean for `maxUses`.
3. Create a boundary test table for percent = `0`, `1`, `100`, `101`, floats, and strings.
4. Define how to validate timestamps when clients send different timezones.
5. Identify which rules can be enforced by JSON Schema and which belong in domain/database logic.
6. Propose a unique constraint or conditional create for **`(tenantId, couponCode)`**.
7. Design a conditional update or transaction preventing `usedCount` from exceeding `maxUses` under concurrent redemptions.
8. Describe how to migrate v1 coupons lacking `enabled` when some legacy coupons had already been paused.
9. Define the PATCH API semantics for explicit `null` vs. missing fields.
10. Write a retry test with the same `requestId` after timeout ensuring `usedCount` is not incremented twice.

This exercise highlights that **structural payload validation** and **protecting invariants under concurrent writes** must work together, yet rely on different mechanisms.

## 29. Pre-Deployment Decision Checklist

~~~text
[ ] Separate request schema and stored schema defined where needed.
[ ] Client-owned, server-owned, and consumer-owned fields identified.
[ ] Every field has clear required/optional/nullability rules.
[ ] Missing, null, empty, zero, and false are distinguished.
[ ] Defaults apply only at defined times and conditions.
[ ] Data types serialize accurately across all languages/drivers.
[ ] Numeric ranges, precision, overflow, and currencies checked.
[ ] Date/time/timezone and cross-field rules defined.
[ ] String normalization, byte/char lengths, and uniqueness specified.
[ ] Arrays/objects have element count, depth, and size bounds.
[ ] Database validators/constraints configured for the exact engine.
[ ] Unique keys, state transitions, and concurrency protected separately.
[ ] PUT/PATCH semantics and explicit null handling documented.
[ ] Legacy data has audit, schemaVersion, and migration plan.
[ ] Producer/consumer events enforce compatibility and validation.
[ ] APIs return categorized errors without leaking sensitive data.
[ ] Boundary, fuzz, round-trip, concurrency, and rollback tests exist.
~~~

This checklist is an implementation aid, not a substitute for reading version-specific documentation or testing in a real environment.

## Conclusion

**Schema validation** prevents structurally invalid and mistyped data; **default values** handle omitted fields consistently with policy; **boundary-value testing** protects numeric, string, temporal, array/object, and size limits that easily fail in rare edge cases. In NoSQL, these responsibilities are distributed across the database, API, drivers, and consumers depending on the engine.

Good design starts with an **explicit contract for requests and stored records**, distinguishes **missing/null/empty/zero/false**, applies defaults at the right lifecycle moment, plans migrations for legacy records, and tests real boundaries. At the same time, maintain a clear boundary: **schema-valid data is not necessarily business-correct under concurrency**. Uniqueness, state transitions, quotas, and inventory still require conditional writes, transactions, or appropriate protocols.

A reliable NoSQL system is not one that forbids schema changes, but one that can **evolve schemas while interpreting both old and new data accurately, validating consistently, and recovering cleanly when errors occur**.
