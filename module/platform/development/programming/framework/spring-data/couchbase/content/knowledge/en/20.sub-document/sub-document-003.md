# lookupIn and mutateIn at the Java SDK Layer

## 1. Why Operate Directly Through the Couchbase Java SDK?

In the **SPRING_DATA_COUCHBASE** module, learners build the Couchbase data access layer through entity mapping, repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection management, indexes, TTL, CAS, transactions, and reactive APIs. These approaches complement one another; not every operation should fetch an entire Java entity and `save` the whole JSON document.

Suppose a user profile document is tens of kilobytes long, yet the application only wants to:

- Fetch `profile.display_name` for display.
- Check whether `profile.phone` exists.
- Increment `stats.views` by one.
- Append a tag to `tags`.
- Update `preferences.locale` while leaving all other fields untouched.

The Couchbase Java SDK provides two **Key-Value Sub-document** methods:

- `Collection.lookupIn(id, specs)`: reads one or more JSON paths.
- `Collection.mutateIn(id, specs)`: mutates one or more JSON paths within **the same document**.

The application sends **the document key, list of operations, and JSON paths** instead of loading the entire body just to modify one property. This can reduce network transfer and serialization overhead when accessing only a small slice of a document.

**Sub-document does not create an independent child document.** All paths remain inside the same Couchbase document, sharing the document key, CAS, and expiry/TTL. `lookupIn` and `mutateIn` here belong to the KV service, which is **different** from SQL++ `SELECT`/`UPDATE` and not automatically generated methods of `CouchbaseRepository`.

### Lesson Objectives

After this lesson, you will be able to:

1. Obtain the right Java SDK `Collection` from bucket/scope/collection and pick sync/async/reactive methods.
2. Write `LookupInSpec.get/exists/count`, read `LookupInResult`, and handle per-spec errors.
3. Write `MutateInSpec` for objects, arrays, and counters; understand `MutateInResult`.
4. Use `MutateInOptions` for CAS, expiry, durability, timeout, and deliberate store semantics.
5. Distinguish atomicity of multiple specs in **one request** from multiple requests or multiple documents.
6. Handle MISSING/NULL/wrong-type JSON paths, legacy schemas, serializers, and exceptions.
7. Design integration tests, observe performance, and coordinate safely with Spring Data.

## 2. Data Model and Processing Flow

Suppose the application uses document key `user::42` in collection `shop`.`app`.`users`:

```json
{
  "_class": "user-document",
  "schema_version": 2,
  "profile": {
    "display_name": "Lan",
    "city": "Da Nang"
  },
  "stats": {
    "views": 17,
    "likes": 3
  },
  "tags": ["member", "new"],
  "preferences": {
    "locale": "vi-VN",
    "notifications": true
  }
}
```

If you only need `display_name` and `views`, `get(id)` returns the entire body; `lookupIn` requests only those two paths. If you need to increment `views`, `mutateIn` can use a server-side counter without sending a replacement body.

```mermaid
flowchart TD
    A["Java service"] --> B{"Document key known?"}
    B -->|"No"| C["SQL++ or design a key lookup"]
    B -->|"Yes"| D{"Requirement?"}
    D -->|"Whole aggregate"| E["Repository / CouchbaseTemplate / get"]
    D -->|"A few fields"| F["Collection.lookupIn"]
    D -->|"Modify a few paths"| G["Collection.mutateIn"]
    F --> H["KV Sub-document"]
    G --> H
    E --> I["Mapping / SDK full document"]
```

Key distinctions to keep in mind:

| Concept | Role |
| --- | --- |
| Document key `user::42` | Selects one document in the collection. |
| JSON path `profile.display_name` | Selects part of the body. |
| `LookupInSpec` | Describes a read operation; does not modify the body. |
| `MutateInSpec` | Describes a write operation; can change CAS. |
| `LookupInResult` | Returns content/status by spec position and CAS. |
| `MutateInResult` | Returns CAS/mutation metadata and output from certain specs like counters. |
| SQL++ | Queries across a set of documents, with its own query planning/indexes and consistency. |
| Spring Data mapping | Converts Java entity ↔ JSON; not invoked automatically by raw SDK subdoc. |

## 3. Obtaining the Right `Collection` in the Java SDK

The code snippets use Couchbase Java SDK 3.x (exact method names/options should be checked against your project's actual dependencies). Assume `Cluster` is managed via secure configuration or a Spring bean and the application has permissions for the target collection.

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

// cluster has already been set up by the application; do not hard-code credentials.
Collection users = cluster.bucket("shop")
    .scope("app")
    .collection("users");

String key = "user::42";
```

This is a **Couchbase SDK Collection**, not `java.util.Collection`.

- `shop`: bucket holding the data.
- `app`: scope.
- `users`: collection.
- `key`: document ID, such as `user::42`.

Before operating, verify the environment, RBAC, where `Cluster` is initialized, and SDK client lifecycle. Never create/close a `Cluster` per HTTP request. If a Spring Data repository points to a different collection, `users.lookupIn(...)` will **not** automatically switch to the repository's collection.

### 3.1. Common Imports Setup

```java
import java.time.Duration;
import java.util.List;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.LookupInOptions;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;
```

The examples below assume `users` is an initialized `Collection` variable. Several snippets are **method bodies** to focus on the API rather than standalone Java files with class declarations, dependency injection, and imports.

## 4. `lookupIn`: API, Specs, and Results

Primary API shape:

```java
LookupInResult result =
    users.lookupIn(key, List.of(
        LookupInSpec.get("profile.display_name")
    ));
```

Or pass `LookupInOptions`:

```java
LookupInResult result = users.lookupIn(
    key,
    List.of(LookupInSpec.get("profile.display_name")),
    LookupInOptions.lookupInOptions()
        .timeout(Duration.ofSeconds(2))
);
```

`LookupInOptions` configures options specific to a lookup call; do not confuse it with `MutateInOptions`, which is for writes.

### 4.1. Three Basic Read Specs

| `LookupInSpec` | Result of Interest | When Suitable |
| --- | --- | --- |
| `get(path)` | JSON value at path | Need field/nested object/array content. |
| `exists(path)` | Boolean indicating whether path exists | Only need presence check, saving payload. |
| `count(path)` | Number of elements in an array/object | Need count without transferring the whole array/object. |

Example:

```java
LookupInResult result = users.lookupIn(
    "user::42",
    List.of(
        LookupInSpec.get("profile.display_name"),
        LookupInSpec.exists("profile.phone"),
        LookupInSpec.count("tags")
    )
);

String name = result.contentAs(0, String.class);
boolean hasPhone = result.exists(1);
int tagCount = result.contentAs(2, Integer.class);
```

**Indexes 0, 1, and 2 are the positions of the specs in the request**, not positions inside the `tags` JSON array. `result.contentAs(0, String.class)` reads the first `get` result; `result.exists(1)` reads the second `exists` result.

### 4.2. Reading the Right JSON Type

If the JSON body contains:

```json
{
  "stats": {"views": 17},
  "profile": {"display_name": "Lan"}
}
```

you can read:

```java
LookupInResult result = users.lookupIn(
    "user::42",
    List.of(
        LookupInSpec.get("stats.views"),
        LookupInSpec.get("profile")
    )
);

long views = result.contentAs(0, Long.class);
JsonObject profile = result.contentAsObject(1);
String name = profile.getString("display_name");
```

`contentAs(index, Class<T>)` decodes according to the configured serializer and target class. `contentAsObject(index)` is convenient when the path points to an object; `contentAsArray(index)` suits arrays; `contentAsBytes(index)` returns raw JSON bytes for a path.

Do not assume a serializer always decodes numbers into the exact same wrapper type across pipelines. Choose `Long.class`/`Integer.class` according to actual values, numeric range, and your project's codec; add tests for boundary values. For money, never implicitly convert through `double` when exact precision is required.

### 4.3. Reading an Array or Element

```java
LookupInResult result = users.lookupIn(
    "user::42",
    List.of(
        LookupInSpec.get("tags"),
        LookupInSpec.get("tags[0]")
    )
);

JsonArray tags = result.contentAsArray(0);
String firstTag = result.contentAs(1, String.class);
```

In path `tags[0]`, index 0 selects **the first element of the array**; it has nothing to do with spec index 1 used for decoding.

### 4.4. Multiple Lookup Specs in One Request

Couchbase executes read specs within a single `lookupIn` against **the same document version**, rather than reading each path in separate KV round trips. This is useful when combining multiple consistent values at lookup time. However, **after the lookup returns**, another writer can still update the document; if the next step is a snapshot-dependent mutation, use CAS.

Current Sub-document documentation states a limit of **at most 16 specs** per request. Do not split an atomic check across multiple requests and assume they all read from the same snapshot.

## 5. Unsuccessful Lookups: Per-Spec Errors vs. Request-Level Errors

`lookupIn` has important semantics: specs in the same request **have independent success/failure statuses**, even while reading the same document version.

Example:

```java
LookupInResult result = users.lookupIn(
    "user::42",
    List.of(
        LookupInSpec.get("profile.display_name"),
        LookupInSpec.get("profile.unknown_field"),
        LookupInSpec.exists("profile.unknown_field")
    )
);

String name = result.contentAs(0, String.class);
boolean found = result.exists(2); // false

// contentAs(1, String.class) for a non-existent path
// may throw PathNotFoundException when accessing content.
```

Key takeaways:

- One `get` on a missing path does not automatically fail the other read specs.
- `exists` is ideal when checking an optional path without reading its value.
- Check results/decoding individually at spec positions that may fail.
- A non-existent document key is a **document-level** error, distinct from a missing JSON path.

Narrow handling pattern:

```java
import com.couchbase.client.core.error.subdoc.PathNotFoundException;

LookupInResult result = users.lookupIn(
    "user::42",
    List.of(LookupInSpec.get("profile.phone"))
);

try {
    String phone = result.contentAs(0, String.class);
    // Use when the field has a valid value.
} catch (PathNotFoundException e) {
    // Handle per the optional field contract; do not invent arbitrary defaults.
}
```

### 5.1. MISSING, NULL, and Type Mismatch

The three JSON bodies below carry different semantics:

```json
{"profile": {}}
```

```json
{"profile": {"phone": null}}
```

```json
{"profile": {"phone": {"country_code": "+84"}}}
```

Respectively: `phone` is MISSING; `phone` exists but is JSON null; `phone` is a JSON object (not a string). Never build a data-quality policy assuming all three turn into Java `null`.

A `get("profile.phone")` may return null in the second form; reading as `String.class` in the third violates the contract. Test separately and distinguish path-access errors from deserialization/validation errors.

### 5.2. Reading from Replicas Is a Different Consistency Choice

On Couchbase Server **7.6 and newer**, the Java SDK supports `lookupInAnyReplica`/`lookupInAllReplicas` depending on version capabilities:

```java
LookupInResult fromReplica = users.lookupInAnyReplica(
    "user::42",
    List.of(
        LookupInSpec.get("stats.views")
    )
);
```

Replica reads may return a **less recent version** than the active copy depending on replication lag. `lookupInAnyReplica` does not automatically satisfy requirements to read the latest state for conditional updates. Never use a replica read as the direct basis for sensitive financial/inventory decisions without evaluating consistency.

## 6. `mutateIn`: API for Modifying One or More Paths

Primary API shape:

```java
MutateInResult result = users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "profile.city", "Ha Noi")
    )
);
long casAfter = result.cas();
```

`MutateInSpec` describes each change, and `MutateInResult` returns metadata from a successful mutation. You can pass `MutateInOptions` when CAS, durability, expiry, timeout, or outer document store semantics are needed.

### 6.1. Mutation Specs on Objects

| Spec | Meaning | When Does It Fail? |
| --- | --- | --- |
| `insert(path,value)` | Adds a field **only if it does not exist** | Field already exists; missing parent; invalid path/type. |
| `upsert(path,value)` | Adds if absent or replaces if present | Missing parent when path creation is disabled; wrong type/path. |
| `replace(path,value)` | Replaces a field **that already exists** | Missing field; path mismatch; document does not exist. |
| `remove(path)` | Deletes a field/path | Path does not exist or invalid operation. |

Example adding a secondary preference:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.insert(
            "preferences.timezone", "Asia/Ho_Chi_Minh")
    )
);
```

If `preferences.timezone` already exists, `insert` fails instead of overwriting. To allow either creating or replacing a field, use `upsert`:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.upsert(
            "preferences.locale", "en-US")
    )
);
```

`upsert` **at the path level** differs from `Collection.upsert(id, body)` at the document level. By default, the outer document must already exist for `mutateIn`; creating a new document is a **separate** option on `MutateInOptions`.

### 6.2. Why Not Use `upsert` Instead of Every Spec?

For a required field like `profile.display_name`, an `upsert` succeeding while the field was missing can hide a corrupted schema. `replace` is valuable because it enforces that the field already exists in the expected spot. For fields designed as optional, `upsert` fits better.

In sensitive domains, choose specs based on **the data contract and expected presence**, not merely to minimize exceptions.

## 7. Creating Nested Paths with `createPath()`

Suppose the current document lacks the `preferences.accessibility` object:

```json
{
  "preferences": {
    "locale": "vi-VN"
  }
}
```

An `upsert("preferences.accessibility.large_text", true)` call can fail because the parent `preferences.accessibility` does not exist yet.

In SDK 3.x, you can use:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.upsert(
            "preferences.accessibility.large_text", true)
            .createPath()
    )
);
```

Effect: allows creating required intermediate objects when possible. **It is not an automatic migration**:

- If `preferences` is a string, it cannot safely turn it into an object without losing data.
- If the old schema used another name such as `pref`, `createPath` does not know to move the old value.
- If a required field is missing due to corrupted data, creating a new one does not explain the root cause.
- If the nested JSON requires auditing, schema version, or business constraints, those must still be enforced at the application layer.

Do not blindly enable parent creation on every mutation; a typo in a path could generate an unintended JSON tree.

## 8. Modifying Multiple Paths Atomically with One `mutateIn`

Example changing locale and incrementing views:

```java
MutateInResult result = users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "preferences.locale", "en-US"),
        MutateInSpec.increment(
            "stats.views", 1)
    )
);
```

For **the same document key**, specs in a mutation request are applied with **atomicity**: if one mutation spec fails, the entire request leaves no partially updated state.

Keep these distinct:

| Case | Shared Atomicity? |
| --- | --- |
| Two specs in one `mutateIn(id,List.of(...))` | Yes, on one document. |
| Two sequential `mutateIn` calls with the same ID | No shared atomicity across the two requests. |
| `mutateIn("user::42",...)` and `mutateIn("user::43",...)` | Does not become a multi-document transaction. |
| One `lookupIn` followed by one `mutateIn` | Two requests; another writer can interleave. |
| Two documents sharing a business transaction | Requires a transaction or dedicated consistency design. |

**Limit:** each `lookupIn` or `mutateIn` can contain at most **16 specs** per current Sub-document SDK documentation. If you need more, split operations while recognizing that initial atomicity no longer spans all requests.

### 8.1. What Happens When One Spec Fails?

Suppose:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "profile.city", "Ha Noi"),
        MutateInSpec.insert(
            "profile.display_name", "Duplicate name")
    )
);
```

If `display_name` already exists, `insert` may fail with `PathExistsException` (sometimes wrapped as a multi-mutation exception depending on SDK/protocol). Do not assume `profile.city` was committed merely because its spec came first. On a failed `mutateIn` request, treat the error and document state atomically—never emit an audit log claiming "city updated successfully" independently.

## 9. `MutateInResult`, CAS, and Counter Results

Certain mutation specs such as `increment`/`decrement` return **the new counter value**:

```java
MutateInResult result = users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.increment(
            "stats.views", 1)
    )
);

long viewsNow = result.contentAs(0, Long.class);
long casAfter = result.cas();
```

Indexes in `MutateInResult.contentAs(index,...)` also correspond to the spec's position in the request. Do not expect an ordinary `replace` to return the replaced field value like a `lookupIn`; if you need the post-write value, you already sent it or can read it back.

`cas()` is **the document's CAS after a successful mutation**. It is neither the body field `schema_version` nor the document key.

### 9.1. Sub-document Counters Are Not General Floating-Point Numbers

`increment("stats.views",1)` and `decrement("stats.views",1)` operate on **integers** under Couchbase counter semantics. Do not use them like `BigDecimal` arithmetic for currency or exchange rates.

Couchbase documentation notes that subdoc counters check overflow/underflow within the supported signed integer range. When the counter field does not exist yet, the server can initialize it per counter semantics; if parent paths are missing, `createPath()` may be required. Verify value ranges and actual error behavior on your running SDK/server.

## 10. Array Operations: Java SDK Signature Notes

Common array operations in `MutateInSpec`:

- `arrayAppend(path, List<?> values)`: appends **one or more values** to the end of an array.
- `arrayPrepend(path, List<?> values)`: prepends one or more values to the start.
- `arrayInsert(pathWithIndex, List<?> values)`: inserts at an array position.
- `arrayAddUnique(path, Object value)`: attempts to add a unique value under SDK-supported semantics.

**Important signature note:** in the current Java SDK, `arrayAppend`/`arrayPrepend`/`arrayInsert` accept a `List<?>`. To append **one** string, pass `List.of("vip")` rather than assuming an overload taking `"vip"` directly.

### 10.1. Append and Prepend

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.arrayAppend(
            "tags", List.of("vip"))
    )
);

users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.arrayPrepend(
            "tags", List.of("featured"))
    )
);
```

If the array was `["member","new"]`, append adds `"vip"` at the end; prepend adds `"featured"` at the start. Neither automatically prevents duplicates.

### 10.2. Inserting at an Array Position

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.arrayInsert(
            "tags[1]", List.of("trial"))
    )
);
```

Path `tags[1]` selects **the insertion position**. For a two-element array, index 1 inserts between the two elements. Do not call `arrayInsert("tags",...)` expecting positional insertion, because this spec requires the path to end with an array index.

### 10.3. Adding a Unique Value

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.arrayAddUnique(
            "tags", "vip")
    )
);
```

If `"vip"` is already present, the operation throws `PathExistsException`. Per current documentation, `arrayAddUnique` has limitations: it may throw `PathMismatchException` if the array contains JSON floats, objects, or arrays, and adding those types can fail similarly. The position of the inserted element **is not guaranteed**; do not treat the array as a sorted set.

### 10.4. Object Arrays and Business Uniqueness

If `items` contains:

```json
{
  "items": [
    {"line_id": "L1", "sku": "BOOK-01", "qty": 2},
    {"line_id": "L2", "sku": "PEN-02", "qty": 3}
  ]
}
```

To update `items[1].qty`, you can use:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace("items[1].qty", 5)
    )
);
```

This only works if document `user::42` actually has `items` in that shape and `L2` is still at index 1. In a multi-writer environment, array indexes can shift on inserts/removes. When updating by `line_id`, read the array/IDs, resolve the index, and write with CAS; or use a more suitable keyed-object or document-per-line model.

**A Sub-document path is not a SQL++ predicate**: there is no syntax that locates `items[?line_id="L2"]` by business key.

## 11. Reading a Snapshot Then Updating with CAS

Suppose a business rule states: only change `preferences.locale` when its current value is `vi-VN`.

```java
import java.util.List;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;

LookupInResult snapshot = users.lookupIn(
    "user::42",
    List.of(
        LookupInSpec.get("preferences.locale")
    )
);

String locale = snapshot.contentAs(0, String.class);
long observedCas = snapshot.cas();

if ("vi-VN".equals(locale)) {
    users.mutateIn(
        "user::42",
        List.of(
            MutateInSpec.replace(
                "preferences.locale", "en-US")
        ),
        MutateInOptions.mutateInOptions()
            .cas(observedCas)
    );
}
```

CAS is a token tied to the **entire document**: if another writer alters any part of the document after the lookup, CAS changes and the conditional mutation is rejected with `CasMismatchException`.

### 11.1. When Is CAS Not Required?

An independent `increment("stats.views",1)` or two `arrayAppend` calls can run directly on the server without the client reading first; for these operations, the SDK/server protects single-document mutations without pulling a read-modify-write cycle into the application.

Conversely, use CAS when:

- The mutation condition depends on a value just read.
- You need to guarantee an array index still points to the same element.
- You need compatibility with stale entities already loaded by a Spring Data repository.
- You need to avoid overwriting changes from another writer.

This **does not mean** every change to the same document must conflict if CAS is omitted. Couchbase can safely serialize many direct subdoc mutations at the operation level; CAS is the control mechanism for **snapshot-dependent intent**.

### 11.2. Retrying Correctly on CAS Mismatch

Never blindly retry the same path if the document changed. Instead:

1. Catch `CasMismatchException`.
2. Re-read the field or array governing the logic.
3. Re-validate invariants and re-resolve indexes if needed.
4. Loop with the new CAS within bounded retry/backoff limits.
5. Return a business conflict if the state is no longer valid.

For example, updating a line item using an old index without re-reading the array could write to **the wrong line** after another writer inserted an element at the front.

## 12. `MutateInOptions`: Many Policies Live on the Request, Not the Spec

`MutateInSpec` describes which part of the JSON is modified. `MutateInOptions` controls conditions applied to the request/document:

| Option | Meaning | What to Remember |
| --- | --- | --- |
| `cas(long)` | Conditional write matching current CAS | Protects the read–evaluate–write cycle. |
| `expiry(Duration/Instant)` | Sets document expiration time | Metadata, not a JSON field. |
| `preserveExpiry(true)` | Requests preserving existing expiry | Do not set a new expiry simultaneously for the same intent. |
| `durability(...)` | Sets durable write level | May increase latency; depends on cluster/server. |
| `timeout(Duration)` | Sets client-side operation timeout | Timeout does not prove the mutation did not happen. |
| `storeSemantics(StoreSemantics)` | Controls whether outer document must exist or be created | Distinct from `upsert` on a JSON path. |
| `serializer(JsonSerializer)` | Uses specified serializer for values | Not equivalent to Spring Data custom conversions. |

Example combining CAS, TTL policy, and timeout:

```java
MutateInOptions options = MutateInOptions.mutateInOptions()
    .cas(observedCas)
    .preserveExpiry(true)
    .timeout(Duration.ofSeconds(2));

users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "preferences.locale", "en-US")
    ),
    options
);
```

This snippet illustrates taking `observedCas` from an earlier `lookupIn` when the business need is truly to **preserve the old expiry**. If an operation is meant to extend a session, actively set a new expiry policy instead of copying this option.

## 13. `storeSemantics`: Document-Level vs. Path-Level Upsert

By default, the outer document for `mutateIn` must exist (replace/update semantics). If you want a request to **create a new document** or **fail when the document already exists**, the SDK provides `StoreSemantics` in options:

```java
import com.couchbase.client.java.kv.StoreSemantics;

users.mutateIn(
    "user::new-42",
    List.of(
        MutateInSpec.upsert("profile.display_name", "Mai")
            .createPath()
    ),
    MutateInOptions.mutateInOptions()
        .storeSemantics(StoreSemantics.INSERT)
);
```

`StoreSemantics.INSERT`: creates the outer document, failing if the key already exists. `StoreSemantics.UPSERT`: creates or modifies the outer document. `StoreSemantics.REPLACE`: modifies only an existing document (default). These **do not** replace the meaning of `MutateInSpec.insert/upsert/replace` at the JSON path level.

**Design warning:** creating a new document with only `profile.display_name` may violate the `UserDocument` entity contract if the application requires `_class`, `status`, `schema_version`, email, or other mandatory fields. For workflows with aggregate invariants, create a complete valid entity via repository/template or a validated standard JSON payload.

## 14. Expiry/TTL: Use `expiry` or `preserveExpiry`?

Suppose a session document has a TTL. If you only want to change `preferences.locale` **without changing its expiration time**, consider:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "preferences.locale", "en-US")
    ),
    MutateInOptions.mutateInOptions()
        .preserveExpiry(true)
);
```

If the requirement is to keep the session alive for 30 more minutes, that is a **different policy**:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.upsert(
            "preferences.locale", "en-US")
    ),
    MutateInOptions.mutateInOptions()
        .expiry(Duration.ofMinutes(30))
);
```

Do not mix two conflicting policies without understanding precedence. Per the API, `preserveExpiry(true)` expresses intent to retain existing expiry; `expiry(Duration)` sets a new expiry. Default behavior and server/SDK compatibility details must be verified in integration tests, especially with buckets enforcing a max TTL.

TTL is **not** an `expires_at` field in JSON; subdoc `upsert("expires_at",...)` does not modify server expiry metadata.

## 15. Durability Does Not Mean Atomicity or Query Consistency

Every successful `mutateIn` on one document applies specs atomically, which is distinct from **durability**: how strongly the mutation is persisted/replicated before returning success.

Example with Couchbase Server supporting durable writes:

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "preferences.locale", "en-US")
    ),
    MutateInOptions.mutateInOptions()
        .durability(DurabilityLevel.MAJORITY)
);
```

Stronger durability levels can increase latency or fail if the cluster topology cannot satisfy them. Evaluate availability/latency against operational requirements.

Three concepts to keep separate:

1. **Atomicity:** specs in a single `mutateIn` succeed or fail together on one document.
2. **Durability:** the mutation is persisted/replicated to the requested level.
3. **SQL++ query consistency:** when secondary indexes/queries observe the mutation.

A KV `lookupIn` by key can observe the freshly updated value while SQL++ via GSI still misses it due to index visibility/scan consistency. Never conclude a converter or path is wrong just because a SQL++ `SELECT` right after mutation returns 0 rows.

## 16. Async API: `Collection.async().lookupIn/mutateIn`

The Couchbase Java SDK provides an asynchronous facade via `CompletableFuture`. Lookup example:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;

CompletableFuture<LookupInResult> future = users
    .async()
    .lookupIn(
        "user::42",
        List.of(
            LookupInSpec.get("profile.display_name")
        )
    );

CompletableFuture<String> nameFuture = future.thenApply(
    result -> result.contentAs(0, String.class)
);
```

Calling `thenApply` builds a result-processing pipeline; observe exceptions and completion with appropriate `CompletableFuture` APIs, avoiding calling `future.get()` and blocking on non-I/O executors.

### 16.1. Async Mutation

```java
import java.util.concurrent.CompletableFuture;
import com.couchbase.client.java.kv.MutateInResult;

CompletableFuture<MutateInResult> changed = users.async()
    .mutateIn(
        "user::42",
        List.of(
            MutateInSpec.increment("stats.views", 1)
        )
    );

CompletableFuture<Long> viewsFuture = changed.thenApply(
    result -> result.contentAs(0, Long.class)
);
```

Async does not automatically add transactions or validation. Unwrap `CompletionException`/causes according to the API when handling errors; distinguish timeouts, CAS mismatches, and path mismatches before retrying.

## 17. Reactive API: `Collection.reactive().lookupIn/mutateIn`

For WebFlux and reactive APIs, the SDK provides `ReactiveCollection` built on Project Reactor:

```java
import reactor.core.publisher.Mono;

Mono<String> nameMono = users.reactive().lookupIn(
    "user::42",
    List.of(
        LookupInSpec.get("profile.display_name")
    )
).map(result ->
    result.contentAs(0, String.class)
);
```

Mutation:

```java
Mono<Long> viewsMono = users.reactive().mutateIn(
    "user::42",
    List.of(
        MutateInSpec.increment("stats.views", 1)
    )
).map(result ->
    result.contentAs(0, Long.class)
);
```

`Mono` instances are publishers: they must be subscribed to or verified in tests for the operation to execute along the reactive lifecycle. Never call `block()` inside a production event loop just to extract a value.

### 17.1. Testing Reactive Flows Properly

When the project includes `reactor-test`:

```java
import reactor.test.StepVerifier;

StepVerifier.create(nameMono)
    .expectNext("Lan")
    .verifyComplete();
```

For negative tests, use `expectErrorMatches` or `expectErrorSatisfies` to verify **the error type and context**—do not treat instantiating a publisher without error as a passing test.

### 17.2. How to Choose an API

| API | Return Type | When Appropriate |
| --- | --- | --- |
| `users.lookupIn(...)` | `LookupInResult` | Blocking services, simple batches, imperative applications. |
| `users.async().lookupIn(...)` | `CompletableFuture<LookupInResult>` | Integrating async Java APIs or composing futures. |
| `users.reactive().lookupIn(...)` | `Mono<LookupInResult>` | Reactive services, WebFlux, Reactor composition. |

All three share **the same KV JSON path and CAS semantics**. Do not assume the reactive SDK automatically invokes Spring Data's `MappingCouchbaseConverter` or manages repository Spring transactions.

## 18. Sub-document Errors: Distinguishing Multiple Layers

Sub-document operations have specialized errors beyond standard KV errors. Common error classes in the Couchbase Java SDK include:

| Error Type | Typical Cause | Handling Guidance |
| --- | --- | --- |
| `DocumentDoesNotExistException` | Document key does not exist | Distinguish not found from valid retry/migration. |
| `PathNotFoundException` | JSON path missing; missing parent on insert | Inspect JSON, choose proper `insert/upsert/createPath`. |
| `PathExistsException` | `insert` on existing field, or duplicate in `arrayAddUnique` | Do not treat as success; review idempotency contract. |
| `PathMismatchException` | Path expects an object but actual JSON is array/scalar or incompatible type | Data quality / schema migration. |
| `PathInvalidException` | Path syntax invalid for spec, e.g. `arrayInsert` targeting wrong location | Fix path and add tests. |
| `DocumentNotJsonException` | Sub-document operation on a binary document | Do not attempt to parse non-JSON data as JSON. |
| `CasMismatchException` | CAS changed before mutation | Re-read, re-evaluate rules, bounded retry. |
| `MultiMutationException` or other wrapper error | One spec in a mutation request failed | Inspect context/cause and spec; do not report partial success. |
| Timeout / availability / durability exception | Infrastructure or SLA cannot be met | Distinguish uncertain outcome from validation errors. |

Exception names and wrapping behavior can vary across SDK versions, response types, and contexts; **test with your actual dependencies** before writing a rigid error classifier. SDK error context details are helpful for identifying the failed spec, path, and request ID when available.

### 18.1. Do Not Catch Broadly and Blindly Upsert

A dangerous pattern:

```java
// Anti-pattern: swallow every error and overwrite the path with upsert.
try {
    users.mutateIn(
        "user::42",
        List.of(
            MutateInSpec.replace("profile.city", "Ha Noi")
        )
    );
} catch (RuntimeException ignored) {
    users.mutateIn(
        "user::42",
        List.of(
            MutateInSpec.upsert("profile.city", "Ha Noi")
                .createPath()
        )
    );
}
```

If the true error is permissions, timeout, CAS conflict, or a corrupted schema, this fallback fails to address the cause and may even create unintended structure. Classify by exception/cause and data contract.

### 18.2. Timeouts May Leave Mutation Commit Status Unknown

When a client times out after sending a request, the server **may have already applied** the mutation while the client never received the response. Retrying an `arrayAppend("events",...)` without idempotency can duplicate the event; retrying an external payment action can be far worse.

Solution: re-read/reconcile state or use a business idempotency key / deterministic document key instead of blindly retrying non-idempotent mutations.

## 19. Handling JSON Paths Properly at the SDK Layer

Sub-document paths target **stored** fields:

```json
{
  "profile": {
    "display_name": "Lan"
  },
  "tags": ["member", "new"]
}
```

- `profile.display_name`: a nested field.
- `tags[0]`: first element of the array.
- `tags[-1]`: extended syntax for the last element per current path documentation.
- `profile`: returns the entire object.
- An empty path `""` in certain specs applies to the **root document**, not a single field.

Paths are sensitive to JSON structure, not Java getter names. For literal field names containing dots or brackets, Sub-document paths support quoting/escaping following SQL++-compatible rules.

Example JSON:

```json
{
  "settings": {
    "display.name": "Lan"
  }
}
```

You must quote the literal key `display.name` rather than letting it be parsed as two nested keys. In path text:

```text
settings.`display.name`
```

In Java:

```java
String literalKeyPath = "settings.`display.name`";
```

In both examples above, the special field name is enclosed in backticks. When keys contain quotes, backslashes, or backticks, apply proper escaping rules for both JSON strings and the Sub-document path grammar; never construct paths directly from HTTP requests.

### 19.1. Path and Spec Count Limits

Per current Sub-document documentation, paths have length and depth limits (for example, 1,024 characters and up to 32 levels), plus a limit of **16 operations per request**. These limits depend on server/protocol/SDK versions and should be tested against your running version.

Do not design domain documents with extreme nesting depth expecting the Sub-document API to handle arbitrary depths.

## 20. Inserting/Removing XATTRs and Metadata: Advanced Scope

Couchbase also supports **Extended Attributes (XATTRs)** via certain Sub-document specs with `xattr()`, intended for application/system metadata governed by dedicated policies. An XATTR **is not** a regular JSON field in the body, nor is it equivalent to server CAS/TTL.

Conceptual example:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.upsert(
            "app_meta.last_patch_by", "profile-service")
            .xattr()
            .createPath()
    )
);
```

When using XATTRs:

- Check access permissions and server/SDK version support.
- Do not use XATTRs to bypass validation or store unmanaged secrets.
- Do not confuse body paths with XATTR paths if schemas need to be read from SQL++, Search, or other SDKs.
- Do not assume Spring Data's `@TypeAlias`/`@Version` are automatically stored as XATTRs.

For this lesson, the focus remains `lookupIn`/`mutateIn` on the **JSON body**; XATTR is introduced only to recognize an SDK extension point.

## 21. Important Boundary with Spring Data Repositories and `CouchbaseTemplate`

A Spring Data entity might use:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class UserDocument {
    @Id
    private String id;

    @Field("profile")
    private Profile profile;

    @Field("stats")
    private UserStats stats;

    @Version
    private Long version;

    // Application constructors, getters, and validation.
}
```

Spring Data mapping may use `@Field("display_name")` on a field inside `Profile` or custom `CouchbaseCustomConversions` for value objects. Raw `users.mutateIn(...)` **does not automatically invoke** Spring Data converters, entity callbacks, auditing listeners, domain methods, or Bean Validation.

Example:

```java
users.mutateIn(
    "user::42",
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "Lan Nguyen")
    )
);
```

The path `profile.display_name` must match **the JSON name**. If the Java property is `displayName` with `@Field("display_name")`, the SDK does not know that alias unless the caller passes the exact JSON path.

### 21.1. When Should You Use Repository/Template?

Use entity mapping when you must:

- Materialize and validate the entire aggregate.
- Execute business methods or state machines.
- Rely on Spring Data entity callbacks or auditing.
- Ensure custom conversions apply consistently across multiple properties.
- Manage optimistic locking via entity `@Version`.

Use SDK Sub-document when the key is known, the operation is small, the JSON contract is stable, and business invariants can be enforced via a few paths and CAS.

### 21.2. Coordinating Both Paths Requires CAS Protection

If a Java entity is read by a repository at an older CAS, and raw SDK `mutateIn` subsequently updates `stats.views`, the document CAS changes. A later `repository.save` on that stale entity will be rejected by optimistic locking if `@Version` is properly configured. That is desirable lost-update protection.

If locking is omitted or full-document writes run without CAS, a later writer risks overwriting updates just applied via the Sub-document API. Test this conflict scenario whenever both access paths write to the same collection.

## 22. `lookupIn`/`mutateIn` Are Not SQL++ and Do Not Fix Indexes

SQL++ example finding users by city:

```sql
SELECT META(u).id AS userId,
       u.profile.city
FROM `shop`.`app`.`users` AS u
WHERE u.profile.city = "Ha Noi";
```

An index may be needed for this workload:

```sql
CREATE INDEX ix_users_profile_city
ON `shop`.`app`.`users`(
    profile.city
);
```

`users.lookupIn("user::42",...)` and `users.mutateIn("user::42",...)` do not use an index to locate the document because **the document key** is already known. Yet when a mutation updates `profile.city`, any related GSI still must be updated by Couchbase's indexing pipeline. A SQL++ query immediately after a KV mutation may not see the update if scan consistency does not require read-after-write.

When verifying:

1. Read via `lookupIn` by key to confirm the KV mutation.
2. Run SQL++ with appropriate query consistency if immediate visibility is required.
3. Use `EXPLAIN` if a query on the field does not use the expected index.

Never treat a SQL++ result missing a freshly mutated document as proof that SDK Sub-document wrote to the wrong path.

## 23. A Typed Persistence-Layer Adapter

Instead of letting controllers pass free-form path strings, encapsulate SDK operations inside an adapter. Example conditional locale update with CAS:

```java
import java.util.List;
import java.util.Objects;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;

public final class UserPreferencePatchStore {
    private final Collection users;

    public UserPreferencePatchStore(Collection users) {
        this.users = Objects.requireNonNull(users);
    }

    public void changeLocaleIfMatches(
            String id, String expectedLocale,
            String newLocale) {

        if (newLocale == null || newLocale.isBlank()) {
            throw new IllegalArgumentException("Invalid locale");
        }

        LookupInResult before = users.lookupIn(
            id,
            List.of(
                LookupInSpec.get("preferences.locale")
            )
        );

        String current =
            before.contentAs(0, String.class);

        if (!Objects.equals(current, expectedLocale)) {
            throw new IllegalStateException(
                "Locale was changed");
        }

        users.mutateIn(
            id,
            List.of(
                MutateInSpec.replace(
                    "preferences.locale", newLocale)
            ),
            MutateInOptions.mutateInOptions()
                .cas(before.cas())
                .preserveExpiry(true)
        );
    }
}
```

This pattern provides three layers of defense: **a fixed path whitelist**, **value validation**, and **snapshot-based CAS**. It does not yet include user-ID authorization, auditing, structured retries, or exception mapping; those must be added by the application before production.

**Never return raw exceptions or sensitive payloads directly over HTTP**. Service APIs should map them to clear business errors such as not found, conflicting update, invalid field, or service unavailable.

## 24. Testing Against Real Couchbase: Illustrative JUnit Examples

Unit tests can verify spec construction, yet cannot prove the server accepts the path, array mutation, or CAS behavior. Integration tests require an isolated test collection/key.

### 24.1. Creating the Test Document

```java
import java.util.List;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;

String id = "user::subdoc::test-003";

JsonObject original = JsonObject.create()
    .put("profile", JsonObject.create()
        .put("display_name", "Lan")
        .put("city", "Da Nang"))
    .put("stats", JsonObject.create()
        .put("views", 17))
    .put("tags", JsonArray.from("member", "new"))
    .put("preferences", JsonObject.create()
        .put("locale", "vi-VN"));

users.insert(id, original);
```

Use a dedicated test ID and clean up per your test lifecycle. `insert` fails if the key already exists, so test setup must ensure clean fixtures without touching production data.

### 24.2. Asserting Lookup Specs

```java
LookupInResult before = users.lookupIn(
    id,
    List.of(
        LookupInSpec.get("profile.display_name"),
        LookupInSpec.exists("profile.phone"),
        LookupInSpec.count("tags")
    )
);

assert "Lan".equals(
    before.contentAs(0, String.class));
assert !before.exists(1);
assert before.contentAs(2, Integer.class) == 2;
```

### 24.3. Asserting Atomic Mutation and Counter Result

```java
MutateInResult changed = users.mutateIn(
    id,
    List.of(
        MutateInSpec.replace(
            "profile.display_name", "Lan Nguyen"),
        MutateInSpec.increment(
            "stats.views", 1),
        MutateInSpec.arrayAppend(
            "tags", List.of("vip"))
    )
);

long viewsNow = changed.contentAs(1, Long.class);
assert viewsNow == 18L;

LookupInResult after = users.lookupIn(
    id,
    List.of(
        LookupInSpec.get("profile.display_name"),
        LookupInSpec.get("stats.views"),
        LookupInSpec.count("tags")
    )
);

assert "Lan Nguyen".equals(
    after.contentAs(0, String.class));
assert after.contentAs(1, Long.class) == 18L;
assert after.contentAs(2, Integer.class) == 3;
```

The counter here is the **second spec**, so `changed.contentAs(1,Long.class)` is the matching index. Also verify `profile.city` remains `Da Nang` and other fields were not overwritten.

### 24.4. Verifying Atomic Failure

Construct a `mutateIn` containing:

- `replace("profile.city","Ha Noi")` — valid.
- `insert("profile.display_name","Duplicate")` — fails because the field already exists.

After the exception, re-read `profile.city` to confirm it **was not changed to `Ha Noi`**, proving document-level atomicity for the request. Do not test this with two separate `mutateIn` calls; they share no atomicity.

### 24.5. Verifying CAS Conflict

1. Client A calls `lookupIn` and saves `casA`.
2. Client B calls `mutateIn` to increment `stats.views`.
3. Client A attempts `mutateIn` with `.cas(casA)`.
4. Expect a CAS conflict; re-read and re-evaluate rules before retrying.

Only assert specific exception classes after testing against your project's SDK dependency; error wrapping can differ for async/reactive calls.

## 25. Pre-Production Testing Matrix

| Group | Scenario | Expectation |
| --- | --- | --- |
| Collection/key | Correct key, correct collection | Never accidentally modifies a document in another scope. |
| Lookup | Single valid string path | `contentAs` returns the expected value. |
| Lookup | Multiple specs | Result index matches spec order. |
| Lookup | `exists` on missing path | Returns false without failing the entire request. |
| Lookup | `get` on missing path | Spec-level error on content read per SDK semantics. |
| Lookup | Object/array | `contentAsObject/Array` matches JSON shape. |
| Mutation | `insert` on absent field | Adds field cleanly. |
| Mutation | `insert` on existing field | Throws PathExists/mutation error; does not overwrite. |
| Mutation | `replace` on missing path | Fails without creating out-of-contract fields. |
| Mutation | `upsert(...).createPath()` | Creates parent objects when appropriate. |
| Mutation | Parent is wrong-type string/array | Detects PathMismatch without corrupting schema. |
| Array | Append/prepend with `List.of` | Correct order; duplicate policy clear. |
| Array | `arrayAddUnique` with duplicate primitive | Fails with duplicate error per SDK semantics. |
| Counter | Concurrent increments | No lost increments and no overflow beyond supported range. |
| Atomicity | Multi-spec with one failing spec | Body is not partially committed. |
| CAS | Stale snapshot | Conflict detected. |
| Expiry | `preserveExpiry(true)` | TTL preserved as tested. |
| Durability | `MAJORITY` when required | Behavior/latency verified against topology. |
| Async | `CompletableFuture` success/error | Does not swallow exceptions. |
| Reactive | `Mono` success/error | Publisher subscribed and signals verified. |
| Replica | Replica read `7.6+` | Not relied upon as guaranteed latest state. |
| Raw SDK vs Spring | SDK mutate then repository read | JSON contract and mapping stay consistent. |
| SQL++ | KV mutation then SELECT | Scan consistency and indexes verified. |
| Authorization | Client tries to modify sensitive path | Blocked in application service. |
| Idempotency | Timeout after append/increment | No blind retry causing duplicate/double effect. |

## 26. Performance Design: Small Payloads Alone Do Not Win Every Workload

Sub-document can shrink payloads compared to full `get/replace`, yet you must measure:

- JSON document size and fraction of fields actually needed.
- Number of specs in one `lookupIn`/`mutateIn` (max 16).
- Number of KV round trips: one `lookupIn` + one `mutateIn` can cost more than a single operation in small workloads.
- CAS conflict rate on hot documents, since every mutation changes the document-wide CAS.
- Index maintenance cost when fields are indexed.
- Durability, timeout, and retry costs.
- Event-loop capacity, blocking/async/reactive choices, and wait times.
- Auditing/validation skipped by Sub-document compared to repositories.
- Ratio of V1/V2 records, path errors, and off-contract data.

Benchmark using production-representative sizes and concurrency (p50/p95/p99). Never compare a single sample response and declare `mutateIn` always faster than `save`.

## 27. Practical Debugging Workflow

When the SDK returns an error or an update does not appear as expected:

1. **Verify bucket, scope, collection, and key**; distinguish not found from wrong path.
2. **Read the raw body by key** or `lookupIn` the parent object to see actual JSON types and names.
3. **Check specs and indexes**: which `LookupInSpec`, which `MutateInSpec`, and are array indexes/`List.of` correct?
4. **Check path grammar**: dots, brackets, literal key quoting, case sensitivity.
5. **Check MISSING/NULL/type mismatch** instead of guessing defaults.
6. **Inspect mutation error/cause**: PathNotFound, PathExists, PathMismatch, MultiMutation, CasMismatch, timeout.
7. **Re-read CAS and expiry**; under concurrency, re-check business intent.
8. **Compare with Spring Data mapping**: `@Field`, custom conversions, entity `@Version`, and callbacks do not run automatically.
9. **If SQL++ does not see the value yet**: compare KV lookup, scan consistency, and indexes.
10. **Add a regression test** covering the JSON fixture and error handling, not just a one-line path fix.

### Common Symptom Table

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `lookupIn` reads unexpected path | Wrong spec index or JSON path | Check `List.of` ordering and raw parent JSON. |
| `exists` false yet parent `get` works | Child field MISSING | Distinguish parent from child. |
| `mutateIn` insert fails | Field already exists | Pick replace/upsert per contract. |
| `createPath` does not help | Parent exists with wrong JSON type | Migration / schema validation. |
| Array append fails to compile | Passed String instead of `List<?>` | Use `List.of("value")`. |
| Counter overflow | Value exceeds signed integer range | Validate bounds and choose proper counter design. |
| Multi-spec fails | One bad spec aborted the whole mutation | Inspect failed spec/cause; never report partial success. |
| CAS mismatch after lookup | Another writer modified the document | Re-read and re-evaluate rules. |
| Wrong TTL | Expiry policy/defaults unverified | Test `expiry`/`preserveExpiry`. |
| Repository read fails after SDK mutate | Bypassed Spring converters/validation | Align JSON schema or use mapper. |
| Query misses update | GSI consistency or different index path | KV lookup, query consistency, `EXPLAIN`. |
| Reactive does not execute | Publisher not subscribed/verified | `StepVerifier` or appropriate consumer. |
| Timeout leads to duplicate event | Retried non-idempotent operation | State check / idempotency key. |

## 28. Hands-on Exercises

### Exercise 1 — Multi-Spec `lookupIn`

Prepare document `user::42` with profile, stats, and tags. Call `get` for two fields, `exists` for an optional path, and `count` for the array. Explain `LookupInResult` indexes and intentionally reorder specs to observe the impact.

### Exercise 2 — Insert, Replace, and Upsert

Try `insert` on a new field, `insert` again on the same field, `replace` on an existing field, `replace` on a missing field, and `upsert` on an optional field. Record the error types and before/after JSON. Never use `upsert` just to hide schema bugs.

### Exercise 3 — Multi-Spec Atomicity and Counter Results

In one `mutateIn`, update locale, increment views, and append a tag. Read `MutateInResult.contentAs(...)` to retrieve the new counter. Introduce a third spec with a bad path and confirm the entire request fails atomically without partial writes.

### Exercise 4 — CAS with Two Clients

Client A reads `preferences.locale` and CAS; Client B updates `stats.likes`; Client A tries to update locale with the stale CAS. Implement a retry that re-reads and re-validates the value. Explain why CAS conflicts occur even when two different fields are modified.

### Exercise 5 — Durability and Expiry

Create a document in a test collection with a short TTL. Run `preserveExpiry(true)` and `expiry(Duration.ofMinutes(...))` mutations in two separate tests. Inspect the server-recorded expiration time. If your environment supports it, try `DurabilityLevel.MAJORITY` and measure latency.

### Exercise 6 — Comparing Sync/Async/Reactive

Write the same lookup using `Collection.lookupIn`, `Collection.async().lookupIn`, and `Collection.reactive().lookupIn`. Verify values and errors match; do not block on reactive threads. For Reactor, use `StepVerifier`.

### Exercise 7 — Spring Data Interoperability

Save a `UserDocument` with `@Field("display_name")` via a repository, modify `profile.display_name` with raw SDK calls, then read the entity back. Check CAS/`@Version`, auditing, and custom conversions. Document what the SDK handles itself vs. what the application owns.

### Exercise 8 — Debugging Paths, Security, and Mixed Schemas

Create a V1 fixture storing `profile.displayName` and a V2 fixture storing `profile.display_name`. Write a typed adapter that reads both formats intentionally, migrates with CAS, and tests the key/path whitelist. Block client requests attempting to modify `_class`, `roles`, or `balance_minor`.

### Self-Check Questions

1. How do `Collection.lookupIn` and `Collection.mutateIn` differ in purpose?
2. Why does KV Sub-document require a document key rather than running a SQL++ predicate across the collection?
3. What different information do `LookupInSpec.get`, `exists`, and `count` return?
4. Which index does `result.contentAs(2, Long.class)` use: JSON array index or spec position?
5. Do lookup specs in the same request read from the same document snapshot?
6. If one `get` spec fails to find its path, must the other read specs also fail?
7. How do `MutateInSpec.insert` and `upsert` differ when a field already exists?
8. What does `createPath()` help with when a parent object is missing, and why does it not help when the parent is a string?
9. Can a `mutateIn` with three specs commit one spec if another fails?
10. What is the maximum number of specs per request according to current SDK documentation?
11. Which spec types benefit from `MutateInResult.contentAs`?
12. Why does `arrayAppend` in the Java SDK require `List.of("vip")`?
13. Does `arrayAddUnique` act as a unique constraint for arbitrary JSON objects?
14. What scope does CAS protect: a single path or the entire document?
15. When `CasMismatchException` occurs, why must you re-read state before retrying?
16. How does `storeSemantics(UPSERT)` differ from `MutateInSpec.upsert(path,value)`?
17. How do `preserveExpiry` and `expiry` express two different TTL policies?
18. Does durability guarantee that a SQL++ query immediately sees the mutation?
19. Does `async().lookupIn` return a `CompletableFuture` or a `Mono`?
20. In a reactive pipeline, why does constructing a publisher not mean the mutation has completed?
21. When can `lookupInAnyReplica` return older data than the active copy?
22. Why does raw SDK Sub-document not automatically apply Spring Data `@Field` or `CouchbaseCustomConversions`?
23. Why can saving a stale entity via a repository conflict after an SDK `mutateIn`?
24. Why must arbitrary JSON paths never be accepted from users?
25. What risk arises if you immediately retry an `arrayAppend` after a timeout?
26. What tools help distinguish query index visibility lag from a failed KV mutation?
27. How do XATTRs differ from JSON body paths and TTL metadata?
28. When should you use full entities/repositories instead of Sub-document?

## 29. References

- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, specs, atomicity, paths, errors, async/reactive, and replica reads.
- [Couchbase Java SDK — Collection API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/Collection.html): method signatures for `Collection.lookupIn/mutateIn`.
- [Couchbase Java SDK — LookupInSpec API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/LookupInSpec.html): `get`, `exists`, `count`.
- [Couchbase Java SDK — MutateInSpec API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInSpec.html): object, array, counter, and root-body specs.
- [Couchbase Java SDK — LookupInResult API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/LookupInResult.html): `contentAs`, `exists`, `cas`.
- [Couchbase Java SDK — MutateInResult API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInResult.html): counter results and mutation metadata.
- [Couchbase Java SDK — MutateInOptions API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInOptions.html): CAS, expiry, durability, and store semantics.
- [Couchbase Java SDK — StoreSemantics API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/StoreSemantics.html): outer document `INSERT`, `UPSERT`, `REPLACE`.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): key-value operations and concurrency.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity mapping and `@Version`.
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): Spring Data conversions, independent of raw SDK access.
- [Couchbase Server — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): indexes on JSON paths and querying.

> **Conclusion:** `lookupIn` performs **selective reads by JSON path**; `mutateIn` performs **multi-path modifications in a single atomic mutation on one document**. The Java SDK layer works directly with **keys, specs, results, CAS, and options**, without automatically invoking Spring Data mapping or domain validation. To apply it properly, distinguish individual lookup-spec errors from mutation failures, pick JSON-type-appropriate paths/specs, protect snapshots with CAS when needed, manage TTL/durability/idempotency, and test against real Couchbase data.
