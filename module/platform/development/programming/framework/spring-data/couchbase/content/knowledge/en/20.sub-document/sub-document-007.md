# Updating Arrays and Counters Inside a Document

## 1. The Problem: Modifying Part of JSON Instead of Replacing the Whole Document

In **SPRING_DATA_COUCHBASE**, applications build their Couchbase data access layer with Spring Data document mapping, repositories, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. A very common data-layer pattern is **updating an array or counter inside a JSON document**:

- Adding the `"featured"` label to a product's `tags` list.
- Appending an event to `recent_events`.
- Inserting an element at a specific position in `photos`.
- Recording another view by incrementing `stats.views`.
- Decrementing `stats.pending` when a task finishes.
- Updating both a counter and metadata together inside the same document.

Reading the entire document → modifying the Java object → saving the entire document makes sense when you must validate the whole aggregate. However, for small changes, Couchbase's **Sub-document KV API** lets you apply operations directly on JSON paths via `Collection.mutateIn(...)`. Where appropriate, this shrinks payloads and avoids some client-side read–modify–write hazards.

The key is choosing **the exact operation semantics**:

- `arrayAppend` and `arrayPrepend` add elements to the end or start of an array.
- `arrayInsert` inserts an element at a specific **index**.
- `arrayAddUnique` checks whether a value already exists, though it supports only a subset of JSON types and **does not guarantee ordering**.
- `replace` or `remove` with paths like `tags[0]` affects the element at the **current position**, not by business ID.
- `increment` and `decrement` perform integer arithmetic directly on the server, with semantics distinct from standalone KV counter documents.

This lesson focuses on correctness for **arrays and counters inside a single document**, along with concurrent writers, CAS, idempotency, TTL, indexes, and Spring Data boundaries.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish array append/prepend/insert/add-unique and element replace/remove.
2. Write correct Java SDK 3.x signatures, especially `List<?> values` for the three add/insert array operations.
3. Understand the difference between an **array index** and a **business identifier**.
4. Use `increment`/`decrement`, decode new counters from `MutateInResult`, and handle missing fields.
5. Distinguish sub-document counters from full-document counters, integer bounds, and overflow/underflow.
6. Combine array operations and counter operations in one atomic `mutateIn`.
7. Use CAS, markers/idempotency, and conditional retries when logic depends on a snapshot.
8. Apply the same principles with Spring Data repositories/templates, the reactive SDK, SQL++ array indexes, and integration tests.

## 2. Sample Document Used Throughout

Suppose bucket `shop`, scope `app`, collection `products` holds document key `product::BOOK-01`:

```json
{
  "_class": "product-document",
  "schema_version": 2,
  "sku": "BOOK-01",
  "title": "Spring Data Couchbase Handbook",
  "tags": ["java", "spring"],
  "photos": [
    {"photo_id": "front", "url": "/images/front.jpg"},
    {"photo_id": "back", "url": "/images/back.jpg"}
  ],
  "stats": {
    "views": 41,
    "likes": 7,
    "pending_reviews": 2
  },
  "recent_events": [
    {
      "event_id": "evt-100",
      "type": "PUBLISHED",
      "at": "2026-11-20T00:00:00Z"
    }
  ],
  "preferences": {
    "supported_locales": ["vi-VN", "en-US"]
  }
}
```

Commonly used paths:

| JSON Path | Current Value | JSON Type |
| --- | --- | --- |
| `tags` | `["java","spring"]` | array of strings |
| `tags[0]` | `"java"` | string |
| `photos` | Two objects | array of objects |
| `photos[1].photo_id` | `"back"` | string |
| `stats.views` | `41` | integer |
| `stats.likes` | `7` | integer |
| `stats.pending_reviews` | `2` | integer |
| `recent_events` | One event | array of objects |
| `preferences.supported_locales` | Two locales | array of strings |

The document key is not a JSON path. A single `mutateIn` targets **only one key in one collection**; updating multiple keys under strong invariants requires transactions or a dedicated reconciliation design.

### 2.1. Operation Selection Flowchart

```mermaid
flowchart TD
    A["Need to update a field in JSON"] --> B{"Target type?"}
    B -->|"Array"| C{"How is the element targeted?"}
    B -->|"Integer counter"| H["increment / decrement"]
    C -->|"Append to end"| D["arrayAppend"]
    C -->|"Prepend to start"| E["arrayPrepend"]
    C -->|"Insert at index"| F["arrayInsert"]
    C -->|"Add unique primitive"| G["arrayAddUnique"]
    C -->|"Replace or remove known index"| I["replace / remove"]
    H --> J["CAS when logic depends on snapshot"]
    I --> J
    D --> K["Single mutateIn by document key"]
    E --> K
    F --> K
    G --> K
    J --> K
```

A diagram does not replace business decisions: when uniqueness by `photo_id` or a non-negative stock floor is needed, server operations do not enforce those rules automatically.

## 3. Obtaining the SDK Collection for the Right Bucket/Scope/Collection

Examples use **Couchbase Java SDK 3.x** with a `Cluster` configured and managed by the Spring application; never hard-code credentials or create a new client per request.

```java
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInResult;

Collection products = cluster
    .bucket("shop")
    .scope("app")
    .collection("products");

String id = "product::BOOK-01";
```

`Collection` here is `com.couchbase.client.java.Collection`, not `java.util.Collection`.

In applications using `CouchbaseRepository`, confirm that both the repository and SDK point to `shop.app.products`. Using the same key across a different scope or collection hits a different document or triggers `DocumentNotFound`.

### 3.1. Request Shape

```java
MutateInResult result = products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("featured"))
    )
);
```

Components:

- `id`: document key.
- Outer `List.of(...)`: list of `mutateIn` **specs**.
- `"tags"`: JSON path pointing to the stored **array**.
- Inner `List.of("featured")`: list of **values to append to the array**.
- `result.cas()`: document CAS after the mutation succeeds.

The two nested `List.of` calls serve different roles. Passing `"featured"` directly instead of a list of values does not match `arrayAppend(String, List<?>)` in the current Java SDK.

## 4. `arrayAppend` — Appending to the End of an Array

To append `"featured"` to `tags`:

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("featured"))
    )
);
```

If `tags` was previously:

```json
["java", "spring"]
```

after the request succeeds it becomes:

```json
["java", "spring", "featured"]
```

`arrayAppend` is a **JSON-array-aware operation**, not raw-byte string concatenation like some full-document append primitives.

### 4.1. Appending Multiple Elements in One Spec

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("featured", "bestseller"))
    )
);
```

The inner list supplies two values appended sequentially at the end of the array. If you want to append **a single element that is itself a JSON array** (nested array), wrap that nested array as **one element** in the list and test your serializer. Never confuse Java `List` nesting levels with final element counts when dealing with nested structures.

### 4.2. Appending Objects to an Array

`recent_events` is an array of objects. You can append an event:

```java
import com.couchbase.client.java.json.JsonObject;

JsonObject event = JsonObject.create()
    .put("event_id", "evt-101")
    .put("type", "TAG_ADDED")
    .put("tag", "featured")
    .put("at", "2026-11-25T09:00:00Z");

products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "recent_events", List.of(event))
    )
);
```

`JsonObject` is a JSON-compatible value supported by the SDK. However, the SDK does not invoke Bean Validation, Spring Data auditing callbacks, or `CouchbaseCustomConversions` for arbitrary Java domain objects.

### 4.3. Append Does Not Prevent Duplicates

Two requests appending `"featured"` produce:

```json
["java", "spring", "featured", "featured"]
```

If tags must be duplicate-free, consider `arrayAddUnique` **along with its data-type restrictions**, or build explicit deduplication. When appending events that need unique `event_id`s, `arrayAppend` does not inspect IDs inside objects.

## 5. `arrayPrepend` — Prepending to the Start of an Array

To place a tag at the front of the array:

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayPrepend(
            "tags", List.of("recommended"))
    )
);
```

Before:

```json
["java", "spring"]
```

After:

```json
["recommended", "java", "spring"]
```

`arrayPrepend` fits when array order carries meaning, such as a priority or display list. Still:

- Every existing index shifts right.
- Duplicates can occur just like with append.
- Never prepend into an unbounded event log without a retention policy.
- If another client addresses `tags[0]` from an earlier snapshot, it will target the wrong item after a prepend.

## 6. `arrayInsert` — Inserting at a Specified Position

`arrayInsert` requires **the path to end with an array index**, such as `tags[1]`. Given `tags` as `["java","spring"]`:

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayInsert(
            "tags[1]", List.of("database"))
    )
);
```

After success:

```json
["java", "database", "spring"]
```

Indexing is **0-based**. Here index 1 specifies the **insertion position**, rather than replacing the existing `"spring"` element.

### 6.1. Differences Among the Three Operations

| Goal | Spec | Path |
| --- | --- | --- |
| Append to end of `tags` | `arrayAppend("tags", List.of(value))` | Points to array |
| Prepend to start of `tags` | `arrayPrepend("tags", List.of(value))` | Points to array |
| Insert at position 1 | `arrayInsert("tags[1]", List.of(value))` | Points to **array index** |

Calling `arrayInsert("tags", ...)` without an index violates its semantics. Calling `replace("tags[1]", value)` **replaces** the existing element rather than inserting.

### 6.2. The Index Must Be Valid and the Array Must Exist

If an array has only two elements, `tags[100]` is not a valid target to pad 98 empty slots. The server returns an invalid index/path error. Even when the array is long enough, test boundary insertions on your target server/SDK and never pass unvalidated indexes from a frontend.

**Very common pitfall:** per current Java SDK Javadoc, `ArrayInsert.createPath()` is deprecated and the server **does not support** path creation for `arrayInsert`. Calling it causes `mutateIn` to throw `CouchbaseException`. If you need to create the parent/array first, use `arrayAppend`/`arrayPrepend` with `createPath()`, or initialize a valid JSON structure in another mutation.

### 6.3. Positional Insertion Is Not Insertion by Business ID

To insert a photo before the photo with `photo_id="back"`, Sub-document paths do not support predicates like `photos[?photo_id="back"]`. You must:

1. Read the array or enough metadata to determine the current index.
2. Capture the document CAS from the same snapshot.
3. Locate the position of `"back"`.
4. Send `arrayInsert("photos[index]", ...)` with CAS.
5. On conflict, re-read and recompute the index.

If your workload frequently updates by `photo_id`, consider a keyed object, document-per-photo, or a model storing explicit ordering separately.

## 7. `arrayAddUnique` — Adding Elements with Constrained Set Semantics

When `tags` must contain unique primitives, the Java SDK provides:

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAddUnique(
            "tags", "featured")
    )
);
```

If `"featured"` is already present, the SDK throws `PathExistsException` and **does not add a second copy**. This is a key distinction from `arrayAppend`.

### 7.1. Limitations to Remember

Per Java SDK documentation:

- `arrayAddUnique` does not support arrays containing JSON **floats, objects, or arrays** under current semantics; those cases throw `PathMismatchException`.
- Attempting to add a value of an unsupported type throws `CannotInsertValueException`.
- **The position of the inserted element is undefined**; do not treat the resulting array as ordered.
- Server comparison rules are not customizable per-field unique constraints or Java comparators.

For instance, never call `arrayAddUnique("photos", JsonObject{...})` expecting deduplication by `photo_id`. Objects sharing a `photo_id` but differing in URL must be handled by explicit business logic.

### 7.2. Distinguishing Duplicates from System Errors

When catching `PathExistsException` because a tag is already present, an `ensureTagPresent` API may **intentionally** treat the resulting state as satisfied after verifying the cause and preconditions. Never swallow every exception blindly:

- `PathMismatch` indicates the array contains incompatible types.
- `DocumentNotFound` indicates the key does not exist.
- Timeouts represent unknown outcomes.
- Permission or durability errors do not mean "tag already exists."

For request-level idempotency, clearly define which final states count as success and read back when needed.

## 8. Replacing or Removing an Existing Array Element

Sub-document array ops go beyond append/prepend. When you know the current position:

```java
// Replace the first tag (does not insert):
products.mutateIn(
    id,
    List.of(
        MutateInSpec.replace("tags[0]", "jvm")
    )
);
```

Removing the element at position 1:

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.remove("tags[1]")
    )
);
```

For `tags=["java","spring","couchbase"]`:

- `replace("tags[0]","jvm")` → `["jvm","spring","couchbase"]`.
- `remove("tags[1]")` → `["java","couchbase"]`.

**Removing shifts the indexes** of subsequent elements. This creates risks whenever a client holds an older index from an earlier read.

### 8.1. Updating a Field Inside an Array of Objects

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.replace(
            "photos[1].url", "/images/back-new.jpg")
    )
);
```

This means "update `url` of whichever element **is currently at index 1**," not "update the photo with `photo_id='back'`." If another writer prepended a photo, index 1 now refers to a different photo. CAS is the standard way to ensure a snapshot-derived index has not gone stale.

### 8.2. Arrays Should Hold Elements with Compatible Lifecycles

Good fits for arrays:

- Short, bounded tag lists typically read as a whole.
- Ordered photo lists for a single product.
- A bounded number of recent events with a clear retention limit.

Data structures to reconsider:

- Unbounded audit logs.
- Financial ledgers.
- Event lists needing uniqueness across multiple fields.
- Items requiring frequent independent updates.
- Data queried at large scale by element attributes without suitable indexes/`UNNEST`.

A hot document with a huge array becomes a bottleneck even if each request only appends a few bytes.

## 9. When the Array Does Not Exist Yet: `createPath()` and Initialization

If a document lacks `preferences.supported_locales` and needs an element added, a plain `arrayAppend` throws `PathNotFound`.

In Java SDK 3.x, `arrayAppend` and `arrayPrepend` support `createPath()` to create missing parent paths and arrays when valid:

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "preferences.supported_locales", List.of("fr-FR"))
            .createPath()
    )
);
```

This option creates missing paths when allowed by the schema, yet you must account separately for:

- `preferences` completely missing.
- `preferences` existing as an object.
- `preferences` currently being a string or number.
- `supported_locales` holding JSON null.
- `supported_locales` existing as an object instead of an array.
- V1 schemas storing locales under `languages`.

`createPath()` **must not be treated as a type-conversion tool or automatic migration**. Never enable it on paths prone to typos that could generate unintended fields.

### 9.1. Initializing an Array Explicitly

Another approach for explicit schema management:

```java
import com.couchbase.client.java.json.JsonArray;

products.mutateIn(
    id,
    List.of(
        MutateInSpec.insert(
            "metadata.tags", JsonArray.create())
            .createPath()
    )
);
```

Once the empty array exists per contract, array operations can target that path. Two separate requests to initialize and append **are not jointly atomic**; if you need to create the array and append an item in one mutation, use a single spec supporting those semantics and test on a real server.

### 9.2. Do Not Use `arrayInsert(...).createPath()`

Current SDK Javadoc states explicitly that the server does not support `createPath` for `ArrayInsert`. Although the method may appear on the type, it is deprecated and unusable unlike `arrayAppend(...).createPath()`. This is a prime example of why you must verify **server capabilities**, not just IDE autocomplete.

## 10. Root Array Documents vs. Nested Arrays

Not every Couchbase document has to have a root object. A document can hold a root JSON array:

```json
["java", "spring"]
```

To append to a root array, the SDK supports empty path `""` on compatible operations:

```java
import com.couchbase.client.java.json.JsonArray;

products.upsert("tags::BOOK-01", JsonArray.create());

products.mutateIn(
    "tags::BOOK-01",
    List.of(
        MutateInSpec.arrayAppend(
            "", List.of("featured"))
    )
);
```

Resulting root body:

```json
["featured"]
```

This example creates **a separate document** `tags::BOOK-01` rather than updating `tags` inside `product::BOOK-01`. Splitting tags into a separate document trades away joint product atomicity and requires matching query/consistency design.

For root-array documents, Spring Data repository entity mapping may not apply if entities expect root objects and `_class` type hints. Use root-array documents only when every producer and consumer agrees on that storage contract.

## 11. JSON Value Types and Serializer Effects on Arrays

`MutateInSpec.arrayAppend(String, List<?>)` accepts a list of Java values encoded to JSON. Common types:

```java
// Primitive string
MutateInSpec.arrayAppend("tags", List.of("featured"));

// Primitive integer
MutateInSpec.arrayAppend("stats.milestones", List.of(10, 20));

// JSON object
JsonObject photo = JsonObject.create()
    .put("photo_id", "side")
    .put("url", "/images/side.jpg");

MutateInSpec.arrayAppend("photos", List.of(photo));
```

Note that `stats.milestones` is valid only if that path is an array (or created per policy), not a number.

### 11.1. Domain Objects Bypass Spring Data Converters

If Java entities contain `SkuCode`, `Money`, `Instant`, or custom records, raw SDK mutations **do not automatically invoke** Spring Data's `CouchbaseCustomConversions` to produce storage JSON.

Better practice:

1. Define the JSON representation (string, number, object).
2. Convert domain values via a verified adapter/mapper.
3. Pass JSON-compatible values to `MutateInSpec`.
4. Read back raw JSON and entities through the repository in integration tests.
5. Verify type hints, `@Field`, and `schema_version`.

Never pass a `List<JavaDomainObject>` assuming it serializes to the same JSON shape as repository `save`.

### 11.2. Nested Arrays Are Not "Adding Multiple Values"

When you want an array to be **one element** inside another array, construct the proper JSON nesting and verify the result. `arrayAppend("matrix", List.of(innerArray))` appends one array element, whereas `arrayAppend("matrix", List.of(1,2))` appends two numeric elements. Pick `JsonArray` or a compatible JSON structure and inspect the raw output body.

## 12. Reading Array Length with `LookupInSpec.count`

To get the number of tags without downloading the entire array:

```java
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;

LookupInResult result = products.lookupIn(
    id,
    List.of(
        LookupInSpec.count("tags"),
        LookupInSpec.get("stats.views")
    )
);

int tagCount = result.contentAs(0, Integer.class);
long views = result.contentAs(1, Long.class);
```

Here:

- `count("tags")` counts array elements (not distinct tags if duplicates exist).
- `result.contentAs(0,...)` reads the **first spec's** result, not `tags[0]`.
- `get("stats.views")` reads the numeric field without incrementing it.
- Lookup specs within one `lookupIn` execute on the same document version, though another writer can modify the document afterward.

**Never read `count` and then call `arrayInsert("tags[count]",...)` to simulate append** under concurrent writers. To append at the end, call `arrayAppend` directly to avoid index races.

## 13. `increment` — Server-Side Numeric Increments

An error-prone way to record views:

```java
// Anti-pattern: right path, but missing CAS/optimistic locking.
var doc = products.get(id).contentAsObject();
var stats = doc.getObject("stats");
long views = stats.getLong("views");
stats.put("views", views + 1);
products.replace(id, doc);
```

That code addresses `stats.views`, yet two clients can read the same old value and overwrite each other, causing a **lost update**. Using CAS with full-document replace detects conflicts; for simple increments, sub-document increment avoids a client-side read–modify–write loop altogether.

Sub-document counters perform addition on the server:

```java
MutateInResult result = products.mutateIn(
    id,
    List.of(
        MutateInSpec.increment(
            "stats.views", 1)
    )
);

long newViews = result.contentAs(0, Long.class);
long casAfter = result.cas();
```

If `stats.views` starts at `41` with no other writers, the result is `42`. When two clients call `increment` concurrently, the server applies both increments without Java reading and rewriting the stale number.

### 13.1. Result Index Ordering

When a request has multiple specs:

```java
MutateInResult result = products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("new")),
        MutateInSpec.increment(
            "stats.views", 1)
    )
);

long newViews = result.contentAs(1, Long.class);
```

The counter is the **second spec**, so you read at index `1`. `MutateInResult.contentAs` does not index into a JSON array; it reads the output of the matching spec. A standard `arrayAppend` does not return the whole updated array like a lookup.

## 14. `decrement` — Server-Side Numeric Decrements

Example decrementing `pending_reviews` when a review is approved:

```java
MutateInResult result = products.mutateIn(
    id,
    List.of(
        MutateInSpec.decrement(
            "stats.pending_reviews", 1)
    )
);

long pendingNow = result.contentAs(0, Long.class);
```

If the field starts at `2`, after one successful decrement it becomes `1`.

### 14.1. Decrement Does Not Enforce "Non-Negative" Automatically

If `stats.pending_reviews` is `0`, decrementing by `1` produces a negative value because sub-document counters are **signed integers**, not clamped at 0. Enforcing the invariant `pending_reviews >= 0` requires:

- Reading the current state alongside CAS.
- Checking the current value and business preconditions.
- Executing the mutation with CAS.
- Re-reading and re-evaluating on conflict.
- Or choosing another workflow/transaction model if counts span multiple documents.

Never use `decrement` for payments or inventory deductions without validating balance/stock.

### 14.2. `decrement` Takes a Positive `delta` to Subtract

`MutateInSpec.decrement("stats.pending_reviews", 1)` expresses **subtracting 1**. Never pass a negative delta to "subtract a negative and add," as that obscures intent and can violate API assumptions/validation. To add, use `increment`.

## 15. Missing Counter Fields: Distinguish the Field from Its Parent

Per Java SDK Javadoc, when a numeric field does not exist, `increment` creates it with value `delta`, and `decrement` creates it with value `-delta`.

Suppose `stats` is an object lacking `shares`:

```json
{"stats":{"views":41}}
```

Calling:

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.increment(
            "stats.shares", 1)
    )
);
```

creates `stats.shares = 1` under sub-document counter semantics. However, if **parent `stats` is also missing**, consider `createPath()`:

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.increment(
            "stats.shares", 1)
            .createPath()
    )
);
```

`createPath()` creates missing parent objects when valid. It **does not** turn a string `stats` into a schema-compliant object. Migration is required if the stored JSON has the wrong type.

### 15.1. Do Not Let Newly Created Counters Hide Schema Bugs

If the domain requires every V2 product to have `stats.views`, letting `increment` silently create a missing field can hide broken documents. Consider:

- Initializing counters explicitly when creating entities.
- Checking `schema_version` and required fields during migrations.
- Writing integration tests for both V1 and V2.
- Keeping counter logic inside an adapter responsible for the data contract.
- Emitting metrics whenever a counter is unexpectedly absent rather than silently creating it.

## 16. Numeric Types, Range, and Overflow/Underflow

Sub-document counters are not general-purpose arithmetic for every JSON number. Couchbase Java SDK documentation states:

- Counter values must fit **signed 64-bit integers**.
- Sub-document counters range from `-9223372036854775807` to `9223372036854775807` per current documentation.
- Incrementing/decrementing past those bounds **throws an error** instead of silently wrapping around.
- JSON string `"41"` and JSON number `41` are distinct types; never assume the server coerces strings to integers.
- JSON decimals/floats or objects at a counter path are not treated as valid integer counters.

Example type error:

```json
{
  "stats": {
    "views": "41"
  }
}
```

`increment("stats.views",1)` on this data is a **schema/type mismatch** requiring producer fixes or migration. Never catch the error and `upsert("stats.views",42)` without knowing what the historical value means.

### 16.1. Boundary Testing

Write tests for:

- Counter at `0`.
- Negative counter still within valid range.
- Counter near maximum value.
- Counter near minimum value.
- Counter not yet existing.
- Parent path not yet existing.
- Counter stored as JSON string, float, null, or object.
- Delta large enough to trigger overflow/underflow.

Use small numbers in business examples, yet never skip overflow tests merely because normal traffic rarely hits the limit.

## 17. Sub-document Counters vs. Full-Document KV Counters

Couchbase has dedicated **KV counter documents**, which differ from numeric fields inside JSON.

| Criterion | Sub-document Counter | Full-document KV Counter |
| --- | --- | --- |
| Location | JSON field like `stats.views` | Dedicated document storing only the counter value |
| API | `mutateIn` + `increment/decrement` | `Collection.binary().increment/decrement` or SDK equivalent |
| JSON structure | Lives alongside other fields | Binary counter representation, not a normal JSON object |
| Documented range | Signed integer, can be negative | Unsigned 64-bit, non-negative |
| Overflow/underflow | Fails with error outside bounds | Different KV counter semantics; check wrap/clamp rules in docs |
| Atomicity with other fields | Can combine with array/field specs in one `mutateIn` | Not automatically atomic with other document keys |
| SQL++ queries on JSON field | Can query `stats.views` with matching index | Never assume binary counter documents are JSON entities |
| Best fit | Counters tightly coupled to an aggregate | Standalone counters with independent lifecycles/write rates |

Full-document counters use unsigned 64-bit semantics and different wrap/underflow behavior from sub-document counters. Never apply identical business logic or range assumptions across both APIs.

### 17.1. Modeling Anti-Pattern Example

If a system uses `Collection.binary().increment("views::BOOK-01", ...)` and then calls repository `findById("views::BOOK-01")` expecting a JSON `ProductDocument`, the mapping path is incompatible. Build a separate adapter for counter documents or keep `stats.views` inside product JSON depending on your goals.

A standalone counter reduces contention on the product document, at the cost of losing single-`mutateIn` atomicity with the rest of the product JSON.

## 18. Combining Array and Counter Ops in **One** Atomic Mutation

A use case: when adding a new tag to a product, simultaneously increment `stats.tag_updates` and record an event.

```java
JsonObject event = JsonObject.create()
    .put("event_id", "tag-op-101")
    .put("type", "TAG_ADDED")
    .put("tag", "featured");

MutateInResult result = products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("featured")),
        MutateInSpec.increment(
            "stats.tag_updates", 1),
        MutateInSpec.arrayAppend(
            "recent_events", List.of(event))
    )
);

long tagUpdates = result.contentAs(1, Long.class);
```

**A multi-spec `mutateIn` is atomic on a single document**: if `recent_events` has the wrong type and the append fails, the `tags` and counter changes from that request **are not partially committed**.

Preconditions in this example:

- `tags` and `recent_events` are arrays.
- Parent `stats` exists.
- Counter `tag_updates` is an integer or allowed to initialize.
- `event` is JSON-compatible.
- The application has already checked authorization and duplicate rules.

### 18.1. One Request Does Not Guarantee Business Deduplication

If the same command is sent twice:

- `arrayAppend("tags",...)` can add a duplicate tag.
- `increment("stats.tag_updates",1)` increments twice.
- `arrayAppend("recent_events",...)` appends a duplicate event.

Atomicity protects **the specs inside each request**, not exactly-once command execution across retries or duplicate events. Use idempotency keys/markers and CAS when the workflow requires them.

### 18.2. Spec Count Limit

Per Sub-document documentation, each request allows at most **16 specs**. If you must edit 20 array paths and counters, never split them into two requests and claim they remain jointly atomic. Consider:

- Can a nested object update be consolidated without losing sibling fields?
- Does the invariant truly require every field in the same document?
- Can the workflow split into idempotent steps with reconciliation?
- Is a CAS-guarded full-document replace better than multi-spec Sub-document?

## 19. Concurrency: Server-Side Ops vs. Java Read–Modify–Write

### 19.1. Two Concurrent Increments

Suppose `stats.views=41`.

```text
Client A: increment(stats.views, 1)
Client B: increment(stats.views, 1)
```

The server processes each increment as a KV mutation. If both succeed, the total increase is 2, avoiding the lost update where both clients read 41 and write 42.

### 19.2. Yet Array Indexes Can Shift

```text
Snapshot A: photos[0]="front", photos[1]="back"
Client B: arrayPrepend(photos, "hero")
Client A: replace(photos[1].url, "back-new.jpg")
```

After the prepend, `photos[1]` is `front`, no longer `back`. The replace is still atomic, yet executes **on the wrong element** if Client A does not guard its snapshot with CAS.

### 19.3. CAS Is Required When Logic Depends on Read State

```java
LookupInResult snapshot = products.lookupIn(
    id,
    List.of(
        LookupInSpec.get("photos")
    )
);

long observedCas = snapshot.cas();
// Parse photos from the snapshot, locate the photo_id to edit
// and determine its index at read time.
// Example after confirming back is at index 1.

int targetIndex = 1;

products.mutateIn(
    id,
    List.of(
        MutateInSpec.replace(
            "photos[" + targetIndex + "].url",
            "/images/back-new.jpg")
    ),
    MutateInOptions.mutateInOptions()
        .cas(observedCas)
);
```

This snippet illustrates CAS; in production **never hard-code an index**—parse and locate `photo_id` from the snapshot. On CAS mismatch, re-read `photos`, re-resolve the ID, and retry with bounded attempts.

CAS applies to **the entire document**: even a writer only incrementing `stats.views` changes CAS. That is the trade-off between snapshot correctness and contention on hot documents.

## 20. When to Skip CAS vs. When Conditional Checks Are Mandatory

Not every operation requires a prior read:

- Independent `increment("stats.views",1)`: server-side arithmetic eliminates the Java read → modify → write cycle.
- `arrayAppend("recent_events", List.of(event))`: appends without knowing length first, provided uniqueness and domain preconditions are not required.
- `arrayAddUnique("tags", "featured")`: the server checks duplicates per supported semantics, though duplicate responses still need an error policy.

Use **lookup + CAS** when:

- Decrements must never push a counter below 0.
- An array element must be updated by a business ID resolved from a snapshot.
- Appends are only valid under a specific status, permission, or version.
- Transitions from `PENDING` to `PUBLISHED` must happen at most once.
- You must prevent overwriting stale entities.

CAS does not replace business validation, yet it prevents concurrent updates from invalidating checked preconditions right before mutation.

## 21. Retries and Idempotency with Arrays and Counters

A `mutateIn` may commit on the server before the client times out waiting for the response. In that situation, the client cannot assume the mutation failed.

| Operation | Risk of Retrying the Same Request | Prevention |
| --- | --- | --- |
| `arrayAppend` | Adds a duplicate | Operation ID / readback / deduplication. |
| `arrayPrepend` | Adds a duplicate; shifts indexes again | Verify whether the request already applied. |
| `arrayInsert` | Inserts twice or at the wrong position after first mutation | Never retry stale path/index; CAS/readback. |
| `arrayAddUnique` | Second call hits PathExists | Verify final state and error type before treating as success. |
| `increment` | Increments twice | Idempotency marker, reconciliation. |
| `decrement` | Decrements twice; can go negative | Domain validation, idempotency marker. |
| `replace("tags[0]",x)` | Can replace the wrong item if indexes shifted | CAS and re-locate element by ID. |

### 21.1. Command Markers

For instance, each tag write carries `operationId="add-tag::BOOK-01::req-101"`. You can write `metadata.last_tag_operation_id` **in the same mutation** as the tag/counter/event to support post-timeout reconciliation.

However, a "last" marker can be overwritten by the next operation; it is insufficient as a permanent idempotency store. If commands must execute at most once over long periods, design an event log keyed by operation ID, CAS/conditional writes, or transactions/outbox across multiple documents.

### 21.2. Never Swallow All Exceptions and Blindly Retry

Counter-example:

```java
// Never use an unconditional catch-all like this:
try {
    products.mutateIn(
        id,
        List.of(
            MutateInSpec.increment("stats.likes", 1)
        )
    );
} catch (RuntimeException ignored) {
    products.mutateIn(
        id,
        List.of(
            MutateInSpec.increment("stats.likes", 1)
        )
    );
}
```

If the first response was lost after the server incremented, this code increments twice. Also never retry `PathMismatch` from a broken schema or authorization failures.

## 22. Domain Invariants: Counters Are Not Monetary Balances

A counter under `stats` fits views, clicks, visits, or pending-task counts **once semantics are controlled**.

Never use `increment/decrement` as a default substitute for:

- Inventory deductions where stock must never go negative across concurrent orders.
- Money transfers requiring debits and credits across **two accounts**.
- Ledgers requiring reconciliation and immutable audits.
- Monetary balances needing `BigDecimal`/scale/currency precision.
- One-time increments requiring per-user idempotency.

For example, deducting `stock_available` only when `stock_available >= qty` cannot be enforced automatically by a plain `decrement`. When an invariant spans stock documents and order documents, a single-key `mutateIn` cannot ensure joint atomicity.

Use transactions, conditional logic, CAS, idempotency, and event/ledger patterns tailored to the domain. The optimization target here is **correctness**, not merely smaller payloads.

## 23. TTL/Expiry and Mutation Durability

TTL is document metadata, not a JSON field inside `stats` or `tags`. A `mutateIn` can specify whether to preserve or set expiry.

### 23.1. Preserving Existing Expiry

```java
import com.couchbase.client.java.kv.MutateInOptions;

products.mutateIn(
    id,
    List.of(
        MutateInSpec.increment("stats.views", 1)
    ),
    MutateInOptions.mutateInOptions()
        .preserveExpiry(true)
);
```

### 23.2. Setting a New Expiry Intentionally

```java
import java.time.Duration;

products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "recent_events", List.of(event))
    ),
    MutateInOptions.mutateInOptions()
        .expiry(Duration.ofDays(7))
);
```

This is strictly a technical example: **never put a 7-day TTL on a full product document** if business rules require products to persist long-term. For event retention, store events separately instead of expiring the product document.

Expiry and preserve-expiry options depend on server/SDK versions and bucket max TTL; verify actual behavior in integration tests. Never combine contradictory expiry options without understanding precedence.

### 23.3. Durability

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("featured")),
        MutateInSpec.increment(
            "stats.tag_updates", 1)
    ),
    MutateInOptions.mutateInOptions()
        .durability(DurabilityLevel.MAJORITY)
);
```

Durability governs persistence/replication guarantees, not whether SQL++ indexes have updated. Nor does it prevent duplicate events on retries.

| Concept | Question Answered |
| --- | --- |
| Atomicity | Do specs inside one `mutateIn` commit together on one document? |
| CAS | Is the document still at the version that was read and checked? |
| Durability | How strongly is the mutation persisted/replicated? |
| Idempotency | Can retrying a command produce double effects? |
| Query consistency | Do SQL++/GSI queries see the new mutation at query time? |
| Transaction | How is an invariant spanning multiple document keys protected? |

## 24. Spring Data Couchbase: What Does Template Support?

`CouchbaseTemplate` and `ReactiveCouchbaseTemplate` are not synonymous with the Java SDK `Collection`. Template's Sub-document scope **depends on your resolved Spring Data Couchbase version**.

Versions from Spring Data Couchbase 5.1 onward provide fluent `mutateInById(Class<T>)` for documented path mutations, including:

- `withInsertPaths(...)`
- `withUpsertPaths(...)`
- `withReplacePaths(...)`
- `withRemovePaths(...)`

`arrayAppend`, `arrayPrepend`, `arrayInsert`, `arrayAddUnique`, `increment`, and `decrement` belong to Java SDK `MutateInSpec`; **never invent** `withArrayAppendPaths` or `withIncrementPaths` on Template unless your version's Javadoc documents them.

### 24.1. Template Single-Field Patch Example

```java
// Illustrates only versions supporting mutateInById.
// ProductDocument and patch are created/validated by the application.

couchbaseTemplate.mutateInById(ProductDocument.class)
    .withReplacePaths("title")
    .one(patch);
```

`patch` is an entity with a valid ID and `title` field. This uses a **Spring Data mapped property path**, unlike raw JSON path `"stats.views"` passed directly to the SDK.

### 24.2. SDK Arrays/Counters Bypass Spring Data Mapping

```java
products.mutateIn(
    id,
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("featured")),
        MutateInSpec.increment(
            "stats.views", 1)
    )
);
```

The SDK does not automatically invoke:

- `MappingCouchbaseConverter` and `CouchbaseCustomConversions`.
- `@Field` or `@TypeAlias` to rewrite JSON paths.
- Entity callbacks or auditing/validation hooks.
- `@Version` to extract CAS from Java entities.

Thus, if Java property `viewCount` maps to `stats.views`, use **the exact storage JSON path**. If a converter stores a collection as a string or unexpected object, array mutations will hit `PathMismatch`.

### 24.3. Repository Saves Can Conflict After SDK Mutations

An entity read by a repository carries an older CAS/`@Version`. When an SDK subdoc increment changes the document CAS, saving that stale entity triggers an optimistic locking conflict when locking is configured properly. This is desirable lost-update protection.

If the repository writes full bodies **without CAS**, it can overwrite array/counter changes just applied by the SDK. Test interoperability before mixing both write paths on one collection.

## 25. Reactive and Asynchronous Sub-document Operations

### 25.1. Reactive SDK with `Mono<MutateInResult>`

```java
import reactor.core.publisher.Mono;
import com.couchbase.client.java.kv.MutateInResult;

Mono<Long> viewsMono = products.reactive()
    .mutateIn(
        id,
        List.of(
            MutateInSpec.increment(
                "stats.views", 1)
        )
    )
    .map(result ->
        result.contentAs(0, Long.class)
    );
```

The publisher executes upon subscription. Never call blocking `products.mutateIn(...)` inside a WebFlux event loop; use the reactive SDK or an explicit scheduler design if bridging blocking code is unavoidable.

### 25.2. Reactive Append

```java
Mono<MutateInResult> appendMono = products.reactive()
    .mutateIn(
        id,
        List.of(
            MutateInSpec.arrayAppend(
                "tags", List.of("reactive"))
        )
    );
```

Chaining `Mono`s with `flatMap` does not create a transaction across mutations. Two `Mono`s targeting two document keys remain two independent KV requests.

### 25.3. CompletableFuture

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<MutateInResult> future = products.async()
    .mutateIn(
        id,
        List.of(
            MutateInSpec.increment(
                "stats.likes", 1)
        )
    );

CompletableFuture<Long> updated = future.thenApply(
    result -> result.contentAs(0, Long.class)
);
```

Async/reactive changes how completion and errors are observed; it **does not change** JSON path semantics, CAS, overflow protection, array uniqueness, or atomicity.

### 25.4. Testing with Reactor

```java
import reactor.test.StepVerifier;

StepVerifier.create(viewsMono)
    .assertNext(value -> {
        assert value >= 1L;
    })
    .verifyComplete();
```

In integration tests, assert **the exact expected fixture value** rather than only `>=1L`. Also test error signals for path mismatch, CAS conflicts, and counter overflow.

## 26. SQL++ on Arrays and Counters, and GSI Indexes

Sub-document operations use key-based KV access, **requiring no GSI to locate documents**. Yet when searching products by tags or filtering by views in SQL++, you need the Query service and matching indexes.

### 26.1. Finding Products Tagged `featured`

```sql
SELECT META(p).id AS productId,
       p.title,
       p.tags
FROM `shop`.`app`.`products` AS p
WHERE ANY tag IN p.tags
      SATISFIES tag = "featured"
      END;
```

For array workloads, consider an **array index**:

```sql
CREATE INDEX ix_products_tags
ON `shop`.`app`.`products` (
    DISTINCT ARRAY tag FOR tag IN tags END
);
```

An index design can vary depending on predicates, selectivity, and schema. Run `EXPLAIN` to confirm which index the optimizer actually selects.

### 26.2. Counting High-View Products

```sql
SELECT META(p).id AS productId,
       p.stats.views AS views
FROM `shop`.`app`.`products` AS p
WHERE p.stats.views >= 1000;
```

Illustrative index:

```sql
CREATE INDEX ix_products_views
ON `shop`.`app`.`products` (
    stats.views
);
```

`increment("stats.views",1)` alters the JSON body, so indexes covering `stats.views` must still be updated by GSI. Small Sub-document payloads **do not eliminate** index maintenance.

### 26.3. Read-After-Write and Query Consistency

`lookupIn` by ID reads from KV; SQL++ queries via secondary indexes may not reflect the mutation immediately until the index catches up to the requested consistency level.

When verifying results:

1. Call `lookupIn` directly on `product::BOOK-01`.
2. Inspect actual JSON paths and value types.
3. Run SQL++ with appropriate scan consistency when read-after-write is required.
4. Use `EXPLAIN` to inspect the index plan.
5. Never conclude a counter/array mutation failed simply because SQL++ does not immediately return the record.

## 27. Data Pitfalls: Arrays, Sets, and Counters Each Have Distinct Semantics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `arrayAppend` fails to compile | Passed scalar instead of `List<?>` | Pass `List.of(value)`. |
| Append creates duplicate tag | No uniqueness check | Use `arrayAddUnique` for supported types or domain dedup. |
| `arrayAddUnique` throws PathMismatch | Array contains floats/objects/arrays | Change data model or enforce set rules separately. |
| `arrayAddUnique` ignores ordering | Inserted position is undefined | Do not use for ordered lists. |
| `arrayInsert` invalid index | Index out of range or array missing | Check index and schema. |
| `arrayInsert(...).createPath()` fails | Server does not support createPath on ArrayInsert | Use append/prepend with createPath or initialize array. |
| `replace("photos[1]...")` edits wrong photo | Client held stale index | Lookup + CAS + re-find `photo_id`. |
| `remove("tags[0]")` shifts indexes | Array is an ordered sequence | Never cache index as identity. |
| `increment` returns type mismatch | Field is string/float/object/null | Schema validation/migration. |
| New counter appears unexpectedly | Subdoc counter can create missing targets | Initialize/validate schemas explicitly. |
| `decrement` goes negative | Counter is signed without a business floor | Read + validate + CAS. |
| Counter overflow | Exceeded signed 64-bit bounds | Return clear error; never wrap silently. |
| Retry increments twice | Ambiguous timeout, non-idempotent op | Markers/idempotency/readback. |
| Repository misses newly updated field | Raw SDK used wrong JSON path or bypassed converters | Contract tests with `@Field` and raw JSON. |
| SQL++ misses new tag | GSI index consistency | KV lookup, scan consistency, `EXPLAIN`. |
| Document loses TTL or expires early | Unclear mutation expiry policy | Test `preserveExpiry`/`expiry`. |
| Collection permission error | Insufficient RBAC or wrong scope | Check permissions and routing. |

Never catch `RuntimeException` broadly and retry everything. Path/schema errors differ from CAS conflicts, and CAS conflicts differ from ambiguous timeouts.

## 28. Designing a Typed Persistence Adapter

To prevent clients from editing arbitrary JSON paths:

```java
public interface ProductEngagementPort {
    long recordView(String productId);

    void addTag(String productId, String tag);

    void insertPhotoBefore(
        String productId,
        String expectedPhotoId,
        String newPhotoId,
        String newUrl);
}
```

The implementing service can:

- `recordView`: SDK `increment("stats.views",1)`.
- `addTag`: validate tag, choose `arrayAddUnique` when types are supported.
- `insertPhotoBefore`: lookup photos + CAS + resolve current index.
- Enforce authorization by tenant/product key.
- Translate SDK exceptions into clear domain errors.
- Emit metrics for retries, CAS conflicts, duplicate tags, and schema mismatches.

### 28.1. Simple View-Recording Pattern

```java
import java.util.List;
import java.util.Objects;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;

public final class ProductEngagementStore
        implements ProductEngagementPort {

    private final Collection products;

    public ProductEngagementStore(Collection products) {
        this.products = Objects.requireNonNull(products);
    }

    @Override
    public long recordView(String productId) {
        MutateInResult result = products.mutateIn(
            productId,
            List.of(
                MutateInSpec.increment(
                    "stats.views", 1)
            )
        );
        return result.contentAs(0, Long.class);
    }

    @Override
    public void addTag(String productId, String tag) {
        if (tag == null || tag.isBlank()) {
            throw new IllegalArgumentException("Invalid tag");
        }
        products.mutateIn(
            productId,
            List.of(
                MutateInSpec.arrayAddUnique("tags", tag)
            )
        );
    }

    @Override
    public void insertPhotoBefore(
            String productId, String expectedPhotoId,
            String newPhotoId, String newUrl) {
        throw new UnsupportedOperationException(
            "Implement lookup + CAS + stable ID lookup");
    }
}
```

The last method intentionally **does not fake** a positional update that could corrupt data: in real code, read the current array, locate the photo by `photo_id`, pass CAS, bound retries, and check authorization. This skeleton clarifies adapter responsibilities rather than serving as full production code.

## 29. Integration Tests: Seeding an Isolated Fixture

Use a test collection and dedicated key `product::subdoc::test-007`:

```java
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;

String testId = "product::subdoc::test-007";

JsonObject fixture = JsonObject.create()
    .put("tags", JsonArray.from("java", "spring"))
    .put("photos", JsonArray.from(
        JsonObject.create().put("photo_id", "front"),
        JsonObject.create().put("photo_id", "back")
    ))
    .put("stats", JsonObject.create()
        .put("views", 41)
        .put("likes", 7)
        .put("pending_reviews", 2))
    .put("recent_events", JsonArray.create())
    .put("schema_version", 2);

products.insert(testId, fixture);
```

`insert` requires the key not to exist yet. In test suites, generate unique per-test IDs and clean up afterward. Never run against production collections.

### 29.1. Testing Append and Prepend

```java
products.mutateIn(
    testId,
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("featured"))
    )
);

products.mutateIn(
    testId,
    List.of(
        MutateInSpec.arrayPrepend(
            "tags", List.of("recommended"))
    )
);

LookupInResult after = products.lookupIn(
    testId,
    List.of(
        LookupInSpec.get("tags")
    )
);

JsonArray tags = after.contentAsArray(0);

// On an isolated fixture, expected:
// ["recommended", "java", "spring", "featured"]
```

Use JUnit assertions on individual elements and length rather than relying solely on `JsonArray` reference equality if equality semantics differ. Remember these are **two requests** with no shared atomicity between append and prepend.

### 29.2. Testing Array Insert and Index Shifting

On a fresh fixture:

```java
products.mutateIn(
    testId,
    List.of(
        MutateInSpec.arrayInsert(
            "tags[1]", List.of("database"))
    )
);
```

Re-read `tags` to verify `["java","database","spring"]`. Test out-of-range indexes and `arrayInsert(...).createPath()` in negative tests when your SDK version exposes the deprecated method, expecting server rejection.

### 29.3. Testing Unique Primitives

```java
products.mutateIn(
    testId,
    List.of(
        MutateInSpec.arrayAddUnique(
            "tags", "featured")
    )
);

// Calling again with the same value must be verified as a duplicate;
// do not assume arrayAddUnique returns a deterministic new order.
```

Add negative fixtures containing JSON floats, objects, or arrays inside the target array. Confirm `PathMismatch`/`CannotInsertValue` according to exceptions/causes returned by your SDK version.

### 29.4. Testing Increment/Decrement

```java
MutateInResult incremented = products.mutateIn(
    testId,
    List.of(
        MutateInSpec.increment("stats.views", 1),
        MutateInSpec.decrement(
            "stats.pending_reviews", 1)
    )
);

long viewsNow = incremented.contentAs(0, Long.class);
long pendingNow = incremented.contentAs(1, Long.class);

assert viewsNow == 42L;
assert pendingNow == 1L;
```

Use a **fresh** fixture for this test; if other cases also increment views, base expectations on an isolated setup or reset fixture. Both specs execute as one atomic mutation on the same document.

### 29.5. Testing Atomic Failure

Prepare a fixture where `tags` is an object instead of an array:

```json
{
  "tags": {"a":"java"},
  "stats": {"views":41}
}
```

Send:

```java
products.mutateIn(
    testId,
    List.of(
        MutateInSpec.increment("stats.views", 1),
        MutateInSpec.arrayAppend(
            "tags", List.of("featured"))
    )
);
```

The request is expected to fail with path mismatch; re-read `stats.views` and assert it remains `41`. Without asserting readback, the test does not prove atomicity.

### 29.6. Testing Stale CAS After Index Shift

1. Client A reads `photos` with CAS `A`.
2. Client B prepends a new photo to `photos`, shifting array indexes.
3. Client A attempts to update `photos[1].url` using CAS `A`.
4. Expect a CAS conflict, preventing modifying the wrong photo.
5. Client A re-reads, resolves the new index by `photo_id`, re-evaluates rules, and retries.

### 29.7. Testing Timeout/Idempotency

Simulate a lost response after `increment` or `arrayAppend`. Verify the application **does not immediately resend** before reconciling the stored operation ID or value. Never break production connections; use failure injection or test doubles and verify actual state via KV.

## 30. Production-Readiness Test Matrix

| Group | Scenario | Expectation |
| --- | --- | --- |
| Append | Existing string array | Appends at the end in order. |
| Prepend | Existing string array | Prepends at the start; old indexes shift. |
| Insert | Valid index | Inserts at position without replacing old values. |
| Insert invalid | Out-of-range index | Fails without modifying body. |
| Insert createPath | Call `arrayInsert.createPath` | Unsupported by API/server; clear error. |
| Append createPath | Missing parent/array when valid | Creates per tested SDK version semantics. |
| Parent wrong type | Parent is string, target is array | PathMismatch; no data loss. |
| Unique | Absent primitive string/int | Added without assuming position. |
| Unique duplicate | Value already present | PathExists or equivalent. |
| Unique unsupported | Float/object/array | Fails per semantics; no blind fallback. |
| Remove index | Delete `tags[0]` | Array shrinks; indexes shift. |
| Replace index | Existing index | Replaces the element in the current snapshot. |
| Missing counter | `stats.new_counter` absent | Initialized to delta per SDK contract. |
| Missing parent | `stats` absent | Uses `createPath` or fails clearly. |
| Counter type | String/float/object | Fails without guessing types. |
| Counter negative | Decrement from 0 | Domain logic detects negative values. |
| Counter overflow | Near signed max/min | Fails without silent wraparound. |
| Multi-spec success | Array append + increment | Both update together. |
| Multi-spec failure | One spec hits path mismatch | No partial commit. |
| CAS | Document changed after lookup | Conflict; re-read. |
| Ambiguous timeout | Lost response after mutation | No double increment/append. |
| TTL | Preserve or set expiry | Matches retention policy. |
| Durability | Majority when cluster supports | Meets SLA; latency measured. |
| Spring mapping | SDK then repository read | Field names and type hints stay aligned. |
| SQL++ | Query by array and counter | Appropriate indexes and consistency. |
| Reactive | `Mono` success/error | Subscribed and verified. |
| Security | User tries unwhitelisted path | Rejected by application. |

## 31. Performance Optimization and Data Design

Sub-document can save bandwidth compared to resending full JSON, yet real gains depend on workload:

- Document and array sizes.
- Fraction of fields actually modified.
- Number of KV requests; `lookupIn` + `mutateIn` is two round trips unless the workflow already needs a snapshot.
- CAS contention on hot documents.
- GSI maintenance on `tags` and `stats.views`.
- Durability policy.
- Retry volume on timeouts and CAS conflicts.
- Growing size of event arrays.
- CPU/GC cost of full Java entity deserialization vs. raw JSON specs.
- p50/p95/p99 latency, throughput, and network bytes.

### 31.1. When Should Counters Move to a Separate Document?

If `stats.views` is incremented thousands of times per second, every mutation increases CAS contention on the product document. Consider:

- A dedicated counter document `views::BOOK-01`.
- Sharded counters or aggregation for very high throughput.
- Dedicated analytics/event pipelines instead of updating on every page view.
- Batching or eventual consistency where acceptable.

Moving a counter to another key **gives up joint atomicity** with product JSON in a single `mutateIn`. Base that choice on business invariants and acceptable consistency levels.

### 31.2. When Should Event Logs Not Live in a Long Array?

For `recent_events`, enforce an element cap or retention window. If history requires long-term auditing, design separate event documents with deterministic IDs and idempotency policies. Unbounded append-only arrays can hit document-size limits and make queries, backups, and rebalances expensive.

## 32. Hands-on Exercises

### Exercise 1 — Ordered Append, Prepend, and Insert

Create `tags=["java","spring"]`. Sequentially append `"featured"`, prepend `"recommended"`, and insert `"database"` at index 2. Use `lookupIn` to read back after each step; explain why indexes shifted and when all three operations belong in one mutation.

### Exercise 2 — Testing `arrayAddUnique` Limits

On an array of primitive strings, add a new tag with add-unique and call it again with the same tag. Observe the duplicate error. Create an array containing objects or JSON floats, test the operation, and explain why add-unique cannot enforce uniqueness by `photo_id`.

### Exercise 3 — Array Indexes and CAS

Client A reads `photos` with `back` at index 1. Client B prepends a new photo. Client A tries updating `photos[1].url` without CAS, then repeats on a separate fixture with CAS. Compare the outcomes and implement a retry that re-resolves index by `photo_id`.

### Exercise 4 — Missing Arrays and `createPath()`

Create a document lacking `preferences.supported_locales`, test `arrayAppend` without `createPath`, then with `createPath`. Change `preferences` to a scalar in another fixture to observe the mismatch. Test `arrayInsert(...).createPath()` and explain why it is unsupported.

### Exercise 5 — Counter Signs and Overflow

Create `stats.views=41` and increment by 1; create `stats.pending_reviews=0` and decrement by 1. Check the domain invariant `pending_reviews >= 0` and design a CAS guard. Write boundary tests around signed 64-bit limits and verify overflow/underflow rejections.

### Exercise 6 — Missing Counters and Parents

With `stats` present but `shares` absent, increment `shares`. On another document lacking `stats`, run `increment(...).createPath()`. Inspect raw JSON and decide whether V2 schemas should allow auto-creating required fields.

### Exercise 7 — Atomic Array and Counter Combination

In one `mutateIn`, append an event and increment `stats.tag_updates`. Create a broken fixture where `recent_events` is not an array; confirm **no** increment commits. Compare with two separate `mutateIn` calls.

### Exercise 8 — Retries and Idempotency

Assign an operation ID to a tag-addition event. Simulate a lost response after mutation. Implement logic checking the marker, state, and CAS before retrying; explain why `arrayAddUnique` alone does not make increments or event appends exactly-once.

### Exercise 9 — Spring Data Interoperability

Save a `ProductDocument` via repository using `@Field` and `@Version`. Increment `stats.views` via the raw SDK, re-read the entity, and try saving the stale entity. Observe optimistic locking and verify whether the SDK invokes `CouchbaseCustomConversions`.

### Exercise 10 — SQL++ Array Indexes

Create `ix_products_tags`, run an `ANY tag IN p.tags ...` query, and inspect `EXPLAIN`. Append a tag via KV and compare direct `lookupIn` against SQL++ across scan consistency levels. Measure index maintenance impact under high mutation rates.

### Exercise 11 — Reactive Implementation

Use `products.reactive().mutateIn` to increment a counter and verify the result with `StepVerifier`. Inject a `PathMismatch` error in the pipeline without calling `block()` on the event loop. Compare with the async SDK's `CompletableFuture`.

### Self-Check Questions

1. How do `arrayAppend` and `arrayPrepend` differ from raw full-document byte append/prepend?
2. What is the `values` parameter type for `arrayAppend/arrayPrepend/arrayInsert` in Java SDK 3.x?
3. How does `arrayInsert("tags[1]",...)` differ from `replace("tags[1]",...)`?
4. Why does `arrayInsert` require the path to end with an array index?
5. Is `ArrayInsert.createPath()` supported by the server?
6. Does `arrayAddUnique` guarantee the position of the newly added element?
7. Which JSON types cause `arrayAddUnique` to be unsupported per current documentation?
8. When does `arrayAddUnique` report a duplicate, and how do you handle it in an idempotent API?
9. Why can `arrayAddUnique` not enforce uniqueness by `photo_id`?
10. Why can appending the same tag twice create duplicates?
11. Why does `remove("tags[0]")` affect the indexes of subsequent elements?
12. Is an array index a stable ID for a business object?
13. Why does `lookupIn.count("tags")` not count unique values?
14. Why should you not read `count` and then insert at index `count` to simulate concurrent append?
15. Which API returns the new value of `increment("stats.views",1)`?
16. Does `MutateInResult.contentAs(1,Long.class)` read a JSON array index or a spec index?
17. Do a missing counter target and a missing parent follow the same semantics?
18. When is `increment(...).createPath()` needed?
19. Does `decrement` at zero automatically prevent negative numbers?
20. How do the integer limits of sub-document counters differ from full-document counters?
21. How do server subdoc counters handle overflow/underflow?
22. Why are counters unsuitable as the sole primitive for deducting money or stock?
23. Is a `mutateIn` combining an array append and a counter increment atomic on the document?
24. If one spec fails with `PathMismatch`, does an earlier `increment` spec commit?
25. Does CAS protect the version of a single path or the entire document?
26. When is CAS unnecessary for server-side increments, and when is CAS necessary for array indexes?
27. What risk arises if a client blindly retries after a timeout on `increment`?
28. Why can `arrayAddUnique` prevent duplicate tags without protecting other events or counters?
29. Why does raw SDK Sub-document not automatically invoke Spring Data custom conversions?
30. When is `CouchbaseTemplate` not the right API for array/counter operations?
31. Why might a SQL++ query fail to see a newly added tag even after a successful KV mutation?
32. When should counters or event logs be split into separate document keys?
33. Does a reactive `Mono` turn two mutations on different keys into a transaction?
34. Which tests require a real Couchbase Server to verify paths, indexes, CAS, and overflow?

## 33. References

- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): array ops, unique sets, counters, limits, atomicity, `createPath`, and concurrency.
- [Couchbase Java SDK — MutateInSpec API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInSpec.html): `arrayAppend/arrayPrepend/arrayInsert/arrayAddUnique/increment/decrement` signatures.
- [Couchbase Java SDK — ArrayInsert API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/ArrayInsert.html): warning that `createPath()` is deprecated/unsupported.
- [Couchbase Java SDK — Increment API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/Increment.html): numeric field counters and path creation.
- [Couchbase Java SDK — MutateInResult API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInResult.html): decoding post-mutation counter values and CAS.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): differences between KV access and Sub-document.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): CAS and optimistic concurrency.
- [Couchbase Java SDK — Durability](https://docs.couchbase.com/java-sdk/current/howtos/durability.html): durable write levels and latency impact.
- [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): version-dependent `mutateInById`.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Field`, `@Version`, and JSON contracts.
- [Couchbase Server — Indexing Arrays](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-arrays.html): SQL++ `ANY` and array indexes.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): GSI on JSON paths.

> **Conclusion:** To update **arrays**, choose `arrayAppend`/`arrayPrepend`/`arrayInsert` for ordering and positions, or `arrayAddUnique` only when data types and unordered semantics fit. To update **counters**, use `increment`/`decrement` under Sub-document integer semantics while guarding overflow and business invariants. A single `mutateIn` can combine multiple specs **atomically on one document**, yet CAS, idempotency, expiry, Spring Data mapping, SQL++ consistency, and multi-document transactions still require explicit design.
