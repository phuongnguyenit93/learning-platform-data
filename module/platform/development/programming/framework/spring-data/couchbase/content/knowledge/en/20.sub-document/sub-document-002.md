# Field Paths, Nested Objects, and Array Elements

## 1. Why Understanding Sub-document Paths Matters

In **SPRING_DATA_COUCHBASE**, JSON documents are typically mapped to Java entities through Spring Data Couchbase and accessed via repositories, `CouchbaseTemplate`, SQL++, or the Couchbase Java SDK. When you only need to read or modify part of a document, Couchbase's Sub-document API lets you specify a **path** into the JSON body instead of transferring the entire JSON over the network.

Path syntax is a very specific contract:

- `profile.address.city` points to the `city` field inside the `address` object of the `profile` object.
- `items[0].sku` points to the `sku` field of the **first element** in the `items` array.
- `tags[1]` points to the **second element** of the `tags` array.
- `stats.views` points to the `views` counter inside the `stats` object.

If a single dot, square bracket, field name, or array index is wrong, the operation may fail or update the wrong location without reflecting business intent. Using `@Field` in Spring Data or custom conversions can also make the JSON field names/types differ from the Java names/types.

This lesson focuses on **field paths, nested objects, and array elements**, progressing from syntax and SDK operations to correctness, concurrency, schema evolution, SQL++, and testing.

### After This Lesson, You Will Be Able To

1. Analyze a JSON body into valid paths for `lookupIn` and `mutateIn`.
2. Distinguish **object keys**, **array indexes**, special field names, and document keys.
3. Choose `get`, `exists`, `count`, `insert`, `replace`, `upsert`, `remove`, `arrayAppend`, `arrayInsert`, and `arrayAddUnique` in the right context.
4. Understand when `createPath()` is needed and why it cannot fix every broken schema.
5. Avoid lost updates when multiple clients modify nested objects/arrays; use CAS when an operation depends on a snapshot.
6. Coordinate SDK paths with Spring Data entity mapping, SQL++, indexes, TTL, reactive APIs, and migrations.
7. Write tests covering boundaries, missing/null values, shifting indexes, concurrency, and multi-version data.

## 2. Sample JSON Used Throughout

Suppose an order-management application operates on bucket `shop`, scope `sales`, collection `orders`. The out-of-body document key is `order::1001`; the JSON body is:

```json
{
  "_class": "order-document",
  "schema_version": 2,
  "customer": {
    "id": "customer::42",
    "profile": {
      "display_name": "Lan",
      "contact": {
        "city": "Da Nang",
        "email": "lan@example.test"
      }
    }
  },
  "shipping": {
    "address": {
      "city": "Da Nang",
      "postal_code": "550000"
    },
    "status": "PREPARING"
  },
  "items": [
    {
      "line_id": "L1",
      "sku": "BOOK-01",
      "qty": 2,
      "price_minor": 150000
    },
    {
      "line_id": "L2",
      "sku": "PEN-02",
      "qty": 3,
      "price_minor": 10000
    }
  ],
  "tags": ["online", "priority"],
  "stats": {
    "views": 12
  },
  "note": null
}
```

The corresponding paths:

| Path | Value in Sample Document | JSON Type |
| --- | --- | --- |
| `customer.id` | `"customer::42"` | string |
| `customer.profile.display_name` | `"Lan"` | string |
| `customer.profile.contact.city` | `"Da Nang"` | string |
| `shipping.address.postal_code` | `"550000"` | string |
| `shipping.status` | `"PREPARING"` | string |
| `items` | Two line items | array |
| `items[0]` | Object with `line_id="L1"` | object |
| `items[0].qty` | `2` | number |
| `items[1].sku` | `"PEN-02"` | string |
| `tags[0]` | `"online"` | string |
| `stats.views` | `12` | number |
| `note` | `null` | null |

Field names and paths are **case-sensitive**: `shipping.address.city` does not match `shipping.Address.City`. Strings like `postal_code` and `display_name` are stored according to JSON naming conventions, not necessarily Java property names.

## 3. Diagram of the Three Location Types in a Document

```mermaid
flowchart TD
    A["Document key: order::1001"] --> B["JSON body"]
    B --> C["customer: object"]
    B --> D["items: array"]
    B --> E["tags: array"]
    C --> F["profile: object"]
    F --> G["contact: object"]
    G --> H["city: string"]
    D --> I["[0]: object"]
    I --> J["qty: number"]
    E --> K["[0]: string"]
```

There are three levels to distinguish:

1. **Document key** `order::1001`: identifies the document in the collection. It is not a JSON path. Changing a key requires designing a conditional migration/copy/delete and checking references, not calling `upsert("id", ...)`.
2. **Object field** such as `customer.profile.contact.city`: uses a dot `.` to traverse into child objects.
3. **Array element** such as `items[0].qty`: uses square brackets `[index]` to select an element by its current **position** and then continue traversing into the object.

A Sub-document request targets **only one document key**, even when it includes multiple paths inside. It is not a query searching for documents by a `WHERE` condition.

## 4. Basic Path Syntax: Dots and Square Brackets

### 4.1. Object Fields

The path `shipping.address.city` corresponds to these levels:

```text
shipping (object)
  └── address (object)
        └── city (string)
```

Example using the Couchbase Java SDK:

```java
import java.util.List;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.LookupInResult;

// orders is a Collection configured for shop.sales.orders.
LookupInResult result = orders.lookupIn(
    "order::1001",
    List.of(LookupInSpec.get("shipping.address.city"))
);

String city = result.contentAs(0, String.class);
```

In this snippet, `"order::1001"` is the key, and `"shipping.address.city"` is the path inside the body. `contentAs(0, String.class)` reads the **result of the first spec**, not the first array element of the JSON.

### 4.2. Array Indexes

The path `items[0].sku` consists of:

1. Selecting the `items` array field.
2. Retrieving the element at index `0` (the first element).
3. Retrieving the `sku` property of that object.

```java
LookupInResult result = orders.lookupIn(
    "order::1001",
    List.of(
        LookupInSpec.get("items[0].sku"),
        LookupInSpec.get("items[1].qty")
    )
);

String firstSku = result.contentAs(0, String.class);
long secondQty = result.contentAs(1, Long.class);
```

**Array indexes are 0-based**, not 1-based. `items[1]` is the second order line. Notations like `items.0.sku` and `items[1]` are not interchangeable; array elements must use the square-bracket syntax required by the SDK.

### 4.3. Selecting an Entire Object or Entire Array

You do not have to drill down to a scalar leaf:

```java
LookupInResult result = orders.lookupIn(
    "order::1001",
    List.of(
        LookupInSpec.get("shipping.address"),
        LookupInSpec.get("tags")
    )
);

// The JSON value can be decoded into JsonObject/JsonArray or
// classes compatible with the serializer and SDK in use.
```

If you fetch all of `items` containing thousands of elements, the response will still be large even when calling `lookupIn`. Sub-document only saves payload when you **select a significantly smaller scope** than the full body.

### 4.4. The Path Must Point to Real Data

For example:

- `shipping.address.city`: valid in the sample document.
- `shipping.city`: does not exist, because `city` is nested under `address`.
- `items[2].sku`: out of bounds when the array only has 2 elements.
- `items[0].price_minor.amount`: invalid because `price_minor` is a number.
- `tags[0].name`: invalid because `tags[0]` is a string.

A **syntactically valid** path can still be **invalid against the actual JSON**.

## 5. Distinguishing Literal Dots in Field Names from Nested Paths

JSON allows object keys to contain dots. The two bodies below are different:

```json
{
  "settings": {
    "display.name": "Lan"
  }
}
```

```json
{
  "settings": {
    "display": {
      "name": "Lan"
    }
  }
}
```

In the first body, `display.name` is **a single literal field name**. In the second body, it is **two object levels**. If you send `settings.display.name`, the SDK interprets the dot as a path separator and does not automatically know the body has a field literally named `display.name`.

Couchbase Sub-document paths support **wrapping field names in backticks** when they contain dots or special characters. In the text snippet below, two backticks enclose the field name `display.name`:

```text
settings.`display.name`
`billing.info`.region
```

In Java, the corresponding path is a string containing literal backtick characters:

```java
String path = "settings.`display.name`";

LookupInResult result = orders.lookupIn(
    "order::1001",
    List.of(LookupInSpec.get(path))
);
```

When a field name also contains backticks or complex special characters, you must apply the escaping rules of the **Sub-document path grammar** for your SDK version; never concatenate raw field names directly from user data.

**Schema design recommendation:** prefer simple JSON names such as `display_name`. Use nested objects when a structural relationship genuinely exists, and avoid dots in literal keys unless a unified contract and tooling handle them consistently.

### 5.1. Path Injection Is a Real Risk

An endpoint accepting a free-form `path` parameter from the request could allow modifying `roles`, `_class`, `schema_version`, or `amount_minor` if not whitelisted. This is not merely a syntax bug—it is a **field-level authorization vulnerability**.

Choose typed operations:

```java
public void updateShippingCity(
        String orderId, String newCity) {
    // Allow only the fixed shipping.address.city path,
    // check authorization, and validate newCity before calling the SDK.
}
```

Never turn HTTP input into a raw client-controlled Sub-document path without validation.

## 6. Reading Multiple Paths in One `lookupIn`

A single request can include multiple lookup specs to reduce KV round trips:

```java
import java.util.List;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.LookupInResult;

List<LookupInSpec> specs = List.of(
    LookupInSpec.get("customer.id"),
    LookupInSpec.get("shipping.status"),
    LookupInSpec.get("items[0].qty"),
    LookupInSpec.count("items"),
    LookupInSpec.exists("shipping.tracking_code")
);

LookupInResult result = orders.lookupIn(
    "order::1001", specs
);

String customerId = result.contentAs(0, String.class);
String status = result.contentAs(1, String.class);
long firstQty = result.contentAs(2, Long.class);
int numberOfLines = result.contentAs(3, Integer.class);
boolean hasTrackingCode = result.exists(4);
```

**Two different indexing systems:**

- `items[0]` is an index inside the JSON array.
- `contentAs(2, Long.class)` is the position of the third spec in the request.

Reordering specs without updating result indexes is a common bug. To reduce errors, declare constants for positions, name reader methods clearly, and test result structure.

### 6.1. Is Reading Multiple Paths a Consistent Snapshot?

Lookup specs in the same request are processed against **one document** under Couchbase Sub-document semantics, avoiding the case where each path is read in a separate network round trip with another update interleaved in between. However, after `lookupIn` returns, another writer can still update the document before the application performs `mutateIn`. When a write decision depends on values just read, capture and pass CAS.

### 6.2. Do Not Blindly Use `get` for Optional Paths

When `shipping.tracking_code` does not exist yet:

- `LookupInSpec.exists(...)` is useful when you only need to know whether the path is present.
- `LookupInSpec.get(...)` may return a path-not-found status or throw when decoding content depending on the API/spec.
- `LookupInSpec.count(...)` does not substitute for an existence check if the path is currently a scalar or missing.

Never assume a MISSING path will automatically turn into Java `null` via `contentAs`.

## 7. Differences Between MISSING, NULL, Type Mismatch, and Out-of-Bounds Indexes

Four states must be tested separately.

### 7.1. MISSING Field

```json
{
  "shipping": {
    "address": {
      "city": "Da Nang"
    }
  }
}
```

The path `shipping.address.postal_code` does not exist. It could be an optional field, a V1 schema, or a producer bug. If business rules require it, return an error or flag for migration; do not invent ambiguous defaults.

### 7.2. Field Exists but Is NULL

```json
{
  "shipping": {
    "address": {
      "city": null
    }
  }
}
```

The path `shipping.address.city` exists, but the JSON value is `null`. This differs from MISSING; `exists` and `get` must be interpreted according to spec/result semantics and tested on your specific SDK version.

### 7.3. Parent Is a Scalar Instead of an Object

```json
{
  "shipping": "Da Nang"
}
```

`shipping.address.city` cannot traverse `shipping` as an object. `createPath()` must not be treated as a tool to overwrite a string into an object and discard old data: this is a **schema conflict** requiring migration/validation.

### 7.4. Array Index Out of Bounds

```json
{
  "items": [
    {"line_id": "L1", "qty": 2}
  ]
}
```

`items[0].qty` exists; `items[1].qty` does not exist because the array has one element. `items[100].qty` will not automatically pad 100 empty elements just because a subdoc spec wants to modify it. Array insertion has its own positional semantics; check range and target before choosing a spec.

### 7.5. Comparison with SQL++

SQL++ has syntax for querying the same JSON shape:

```sql
SELECT META(o).id AS orderId,
       o.shipping.address.city AS city
FROM `shop`.`sales`.`orders` AS o
WHERE o.shipping.address.city IS MISSING
   OR o.shipping.address.city IS NULL;
```

Note: the Sub-document API performs KV access **by a single document key**, whereas SQL++ can search **multiple documents** by predicate and requires appropriate query planning, indexes, and consistency.

## 8. Replacing a Leaf Field: `replace` and `upsert`

When the path already exists and business logic does not want to create a new field:

```java
import java.util.List;
import com.couchbase.client.java.kv.MutateInSpec;

orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.replace(
            "shipping.address.city", "Ha Noi")
    )
);
```

`replace` requires the target path to exist; this is advantageous when the new schema already expects `shipping.address.city`. If the path is missing, the error can catch schema-invalid documents.

If an optional field may not exist yet:

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.upsert(
            "shipping.tracking_code", "TRACK-1001")
    )
);
```

`upsert` is a **path-level** operation: it creates the field if absent or replaces the existing value. It does **not** mean creating a whole new document key if key `order::1001` does not exist.

### 8.1. Why Not Use `upsert` Everywhere?

If the schema requires every V2 order to have `shipping.status`, yet a real document is missing that field, using `upsert` makes the update appear to succeed even though the prior record was invalid. For critical invariants, `replace` helps fail fast when the structure deviates from expectations.

Choose specs by intent:

| Intent | Choice |
| --- | --- |
| Modify an existing field and detect schema mismatch | `replace` |
| Add a new field while detecting duplicate writes | `insert` |
| Create or update an optional field | `upsert` |
| Remove an unused field | `remove` |
| Intentionally replace an entire object | `replace` on the object path, guarding against losing child fields |

### 8.2. Updating Two Leaf Fields in One Request

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.replace(
            "shipping.address.city", "Ha Noi"),
        MutateInSpec.replace(
            "shipping.status", "IN_TRANSIT")
    )
);
```

Specs within **the same `mutateIn`** apply atomically at the document level if the request succeeds; if one spec fails, the request should not leave a partially updated state. That does not create a transaction across multiple document keys.

## 9. Creating Missing Nested Objects with `createPath()`

Suppose a V1 document only has:

```json
{
  "shipping": {
    "status": "PREPARING"
  }
}
```

You want to add `shipping.address.city`:

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.upsert(
            "shipping.address.city", "Ha Noi")
            .createPath()
    )
);
```

When missing parent objects can validly be created, `createPath()` allows creating the necessary intermediate objects. However, distinguish these cases:

- **Missing parent:** can be created when supported by the spec/SDK.
- **Parent is already an object:** updates the child field normally.
- **Parent is a string/number/array of the wrong structure:** do not assume `createPath()` can fix it.
- **Need to create an empty array or multiple elements:** do not treat `createPath()` as a mechanism for arbitrarily expanding arrays; choose the right array operation or initialize a valid structure first.
- **Parent holds V1 data needing migration:** do not simply create a new field while leaving conflicting old data behind.

Using `createPath()` is a schema decision, not merely a way to silence `PathNotFound` errors.

### 9.1. Initializing an Object Deliberately

If logic needs to create the entire `shipping.address` structure, you can build an explicit JSON object:

```java
import com.couchbase.client.java.json.JsonObject;

JsonObject address = JsonObject.create()
    .put("city", "Ha Noi")
    .put("postal_code", "100000");

orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.upsert("shipping.address", address)
    )
);
```

**Warning:** `upsert("shipping.address", address)` replaces **the value of the entire `address` object**, not just adding `postal_code`. If `address` previously had `street`, `district`, or fields from another producer, those fields will be lost. When only one leaf needs changing, prefer the leaf path.

## 10. Deleting Fields and Array Elements with `remove`

Deleting an object field:

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.remove("shipping.tracking_code")
    )
);
```

After removal, `shipping.tracking_code` becomes MISSING, not JSON null.

Deleting an element in an array:

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.remove("tags[0]")
    )
);
```

With `tags=["online","priority"]`, removing index 0 shifts `"priority"` to index 0. If other code held index 1 from earlier, it could read or modify the wrong element after the array changes. This is why **an array index is not a stable business identifier**.

### 10.1. When Should You Avoid Deleting by Index?

For `items` in an order, each element has a `line_id`. If you want to delete line `L2`, `remove("items[1]")` is only right if you are certain line `L2` is still at position 1. In a multi-writer environment, you should:

1. Read the array / line IDs.
2. Determine the current position.
3. Capture the document CAS from the same read.
4. Remove using that CAS.
5. On conflict, re-read and locate the item again by `line_id`.

If each line item requires an independent lifecycle or frequent updates, consider splitting into separate documents or a keyed-object structure instead of a long array.

## 11. Adding to Arrays: Append, Prepend, Insert

Suppose `tags` is:

```json
{
  "tags": ["online", "priority"]
}
```

### 11.1. Appending to the End — `arrayAppend`

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.arrayAppend("tags", "fragile")
    )
);
```

After a successful mutation, the resulting array looks like:

```json
{
  "tags": ["online", "priority", "fragile"]
}
```

Appending to the end does not require knowing the length/index beforehand, making it safer than reading the array and computing `tags[2]`.

### 11.2. Prepending to the Start — `arrayPrepend`

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.arrayPrepend("tags", "new")
    )
);
```

After prepending, every previous index shifts by one. If clients treat index 0 as the "primary tag," ordering and position-shift semantics must be clearly defined.

### 11.3. Inserting at a Position — `arrayInsert`

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.arrayInsert(
            "tags[1]", "gift")
    )
);
```

`tags[1]` here is **the insertion position**, not a child field path. After insertion, elements from that index onward shift right. Use positional insertion only when element order truly matters and you have an appropriate concurrency strategy.

### 11.4. Adding an Object to an Array

```java
import com.couchbase.client.java.json.JsonObject;

JsonObject newLine = JsonObject.create()
    .put("line_id", "L3")
    .put("sku", "ERASER-03")
    .put("qty", 1)
    .put("price_minor", 5000);

orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.arrayAppend("items", newLine)
    )
);
```

Note: the SDK handling `JsonObject` here **does not run custom conversions** on Java domain classes, nor does it check order totals or `SHIPPED` status. For aggregates with invariants across lines, amounts, and stock, use a controlled service, transaction, or mapper.

## 12. Element Uniqueness with `arrayAddUnique`

If `tags` is a primitive array and duplicates must be prevented:

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.arrayAddUnique("tags", "fragile")
    )
);
```

When the value is already in the array, the operation reports a "path/value exists" error per SDK semantics rather than silently adding a duplicate. Do not treat this method as a general solution for objects, nested arrays, or complex business uniqueness rules.

**Example of a flawed expectation:** two line-item objects sharing the same `line_id` but with different `qty`. `arrayAddUnique` does not understand that `line_id` is a business key, nor does it enforce uniqueness of `line_id` inside an array of objects.

To enforce uniqueness by business ID:

- Use a keyed object: `lines_by_id.L1` (escaping if the ID contains special characters).
- Or model each line item as its own document with a deterministic key.
- Or read/validate the entire aggregate and write with CAS/transactions.
- Or enforce constraints at the persistence/application layer according to the data model.

Do not treat an array like a relational table with an automatic unique index on a child field.

## 13. Modifying a Field Inside an Array Element

To change the quantity of the first line:

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.replace("items[0].qty", 4)
    )
);
```

Implicit assumptions of this example:

- `items` exists and is an array.
- `items[0]` exists and is an object.
- `qty` exists and is a JSON number per contract.
- The first line is actually the line business logic intends to edit.
- Changing `qty` does not violate totals, stock, discounts, or order status.

If you need to update the line with `line_id="L2"`, a Sub-document path **is not a SQL++ predicate**: it does not offer syntax equivalent to `items[?line_id="L2"].qty` by inferring the index. Read the line IDs, resolve the index, and use CAS; or choose a keyed-object/document-per-line model for ID-based update workloads.

### 13.1. Why Do Array Indexes Easily Become Stale?

An execution sequence can happen like this:

1. Request A reads `items`; sees `L2` at index 1.
2. Request B inserts a new line at index 0.
3. Request A sends `replace("items[1].qty", 10)`.
4. Index 1 is now `L1`; Request A may update **the wrong line item** if CAS is not used.

This is a **semantic race**. Even though the `replace` mutation itself is atomic on the document, it can execute atomically **at the wrong position** relative to the original intent. CAS catches documents modified since A's read.

### 13.2. Read-and-Write Pattern with CAS

```java
import java.util.List;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;

LookupInResult snapshot = orders.lookupIn(
    "order::1001",
    List.of(
        LookupInSpec.get("items")
    )
);

long cas = snapshot.cas();
// Parse items here, find line_id="L2", and determine currentIndex.
// currentIndex must be resolved from this exact snapshot.

// Example after confirming L2 is currently at index 1:
int currentIndex = 1;
String qtyPath = "items[" + currentIndex + "].qty";

orders.mutateIn(
    "order::1001",
    List.of(MutateInSpec.replace(qtyPath, 5)),
    MutateInOptions.mutateInOptions().cas(cas)
);
```

The snippet above illustrates passing CAS without providing the full `line_id` parsing/lookup helper; in production code, **never hard-code index 1** without checking the snapshot. On a CAS conflict, re-read and re-resolve the index—never blindly retry the same stale path.

## 14. Operation Selection Table by Path Type

| Goal | Path / Example | Suggested Spec | Risk |
| --- | --- | --- | --- |
| Read nested scalar | `shipping.status` | `LookupInSpec.get` | Missing path / wrong type |
| Check optional field | `shipping.tracking_code` | `LookupInSpec.exists` | MISSING differs from NULL |
| Count line items | `items` | `LookupInSpec.count` | Path must be an appropriate array/object |
| Change existing leaf | `shipping.address.city` | `MutateInSpec.replace` | V1 schema has a different path |
| Create optional leaf | `shipping.tracking_code` | `MutateInSpec.upsert` | May hide a missing required field |
| Create nested object | `shipping.address.city` | `upsert(...).createPath()` | Does not fix wrong-type parent |
| Delete optional field | `shipping.tracking_code` | `remove` | Becomes MISSING, not null |
| Replace array element | `tags[0]` | `replace` | Index may shift |
| Remove array element | `tags[1]` | `remove` | Subsequent elements shift indexes |
| Append to array | `tags` | `arrayAppend` | Can create duplicates |
| Prepend to array | `tags` | `arrayPrepend` | Old indexes shift |
| Insert into middle of array | `tags[1]` | `arrayInsert` | Positional race |
| Add unique primitive | `tags` | `arrayAddUnique` | Does not understand object business uniqueness |
| Increment counter | `stats.views` | `increment` | Does not enforce domain invariants |

Specific APIs and fluent methods such as `createPath()` must be verified against your **SDK version**. This table conveys intent, not a promise that every spec is valid on every JSON shape.

## 15. Multi-Spec Requests and Atomicity Limits

A single `mutateIn` can send multiple specs on the same document:

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.replace(
            "shipping.status", "IN_TRANSIT"),
        MutateInSpec.upsert(
            "shipping.tracking_code", "TRACK-42"),
        MutateInSpec.increment(
            "stats.views", 1)
    )
);
```

When the request succeeds, the changes belong to **one atomic mutation on document key `order::1001`**. If one spec fails, do not assume other specs were committed independently. One request is not three separate network calls.

Conversely, three separate `mutateIn` calls share no joint atomicity: the first request may succeed, the second fail, and the third never run.

### 15.1. What Limits Exist?

The Sub-document API has limits on the number of specs, path length, and request size per server/SDK version, and documents still have size limits. Do not pack hundreds of operations into one request expecting the SDK to split them while preserving transaction semantics. When exceeding limits, split the business workflow or use another mechanism matching consistency requirements.

### 15.2. Dependent Specs

If a second operation depends on structure created by the first spec, test the exact **ordering and outcome semantics** on your running SDK/server version. Do not use a single multi-spec mutation for complex JSON restructuring without integration tests, especially when the same request deletes a parent and modifies a child path.

## 16. Array Indexes vs. Data Modeling: When to Switch to a Keyed Object?

Suppose an order has 500 line items updated frequently by `line_id`.

**Array model:**

```json
{
  "items": [
    {"line_id":"L1","qty":2},
    {"line_id":"L2","qty":3}
  ]
}
```

Pros: preserves natural order, easy to serialize as a list, fits workloads that read items together. Cons: updating by ID requires finding the current index; inserts/removes shift positions.

**Keyed-object model:**

```json
{
  "items_by_id": {
    "L1": {"qty":2},
    "L2": {"qty":3}
  },
  "item_order": ["L1", "L2"]
}
```

Pros: can target `items_by_id.L2.qty` directly when IDs are path-safe keys. Cons: must manage ordering separately, escaping rules for IDs, schema handling, and consistency between `items_by_id` and `item_order`.

**Document-per-line model:**

- `order::1001` holds the header.
- `order::1001::line::L1` holds line L1.
- `order::1001::line::L2` holds line L2.

Pros: independent updates by key. Cons: multiple documents, requires queries/indexes, and may need transactions or reconciliation for order-total invariants.

No single model fits every workload. Weigh independent update frequency, document size, line-level queries, hot-key contention, and atomicity requirements.

## 17. Boundary with Spring Data Couchbase Mapping

In Spring Data, an entity might look like:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class OrderDocument {
    @Id
    private String id;

    @Field("shipping")
    private Shipping shipping;

    @Field("items")
    private List<OrderLine> items;

    @Version
    private Long version;

    // Application constructors, validation, and accessors.
}
```

`Shipping` may declare Java property `postalCode` while storing JSON `postal_code` via `@Field`. SDK Sub-document **does not read those annotations**. Paths must follow the **actual JSON field names**: `shipping.address.postal_code`.

### 17.1. Custom Conversions Do Not Run Automatically on Raw SDK Calls

Suppose the Java domain has `SkuCode`, `Money`, or `Instant`. `CouchbaseCustomConversions` may serialize these types to strings, objects, or numbers when an entity flows through `MappingCouchbaseConverter`. However, `orders.mutateIn(...)` only accepts paths and JSON-compatible values; it does not ask Spring Data how to convert a Java object.

Mistake:

```java
// Do not assume an arbitrary domain object is always serialized
// by the SDK identically to a Spring Data @WritingConverter.
MutateInSpec.upsert("items[0].price", domainMoney);
```

Better: convert `domainMoney` into the published JSON representation, such as numeric `price_minor` and string `currency`, and send those specific paths—or let the repository/mapper handle updates when business invariants are complex.

### 17.2. Spring Data `save` After an SDK Mutation

Suppose request A reads an entity via a repository, and request B uses SDK `mutateIn` to update `shipping.status`. If A later calls `save` on the stale entity without proper optimistic locking, B's data can be overwritten.

`@Version`/CAS helps detect concurrent updates. Before deploying two access paths against the same document, test:

- Entity CAS/version before and after `mutateIn`.
- Whether saving a stale entity raises a conflict.
- Whether retries re-read fields and re-evaluate business rules.
- Whether TTL/expiry is preserved per policy.
- Whether Spring Data auditing/callbacks are skipped during direct SDK updates.

## 18. When Is CAS Needed for Nested Paths and Arrays?

An independent `mutateIn` such as `increment("stats.views",1)` can perform an integer update server-side without Java reading the value first. But when a decision depends on a snapshot (for example, "if status is still PREPARING, change it to IN_TRANSIT," or "if L2 is at index 1, update qty"), concurrency checks are required.

```java
LookupInResult before = orders.lookupIn(
    "order::1001",
    List.of(
        LookupInSpec.get("shipping.status")
    )
);

String status = before.contentAs(0, String.class);

if ("PREPARING".equals(status)) {
    orders.mutateIn(
        "order::1001",
        List.of(
            MutateInSpec.replace(
                "shipping.status", "IN_TRANSIT")
        ),
        MutateInOptions.mutateInOptions()
            .cas(before.cas())
    );
}
```

CAS applies to the **entire document**, not just the `shipping.status` field. If another writer increments `stats.views` between the two calls, CAS changes and the request above is rejected. This is a trade-off: it guarantees snapshot correctness at the cost of higher contention on hot documents.

### 18.1. Meaningful Retries

On CAS mismatch:

1. Re-read the needed information.
2. Re-check statuses, line IDs, or rules.
3. Re-resolve array indexes if the array could have changed.
4. Write with the new CAS if still valid.
5. Stop after a bounded retry/backoff limit and return a conflict if user resolution is needed.

Do not merely refresh the `cas` variable and retry **the same old array path** without inspecting the contents; that can turn a caught conflict into updating the wrong line.

### 18.2. Atomicity Does Not Mean Multi-Document Transactions

Multiple paths in `order::1001` can be atomic via one `mutateIn`. Updating both `order::1001` and `inventory::BOOK-01` requires consistency across **two documents** (Couchbase transactions or an idempotent/outbox/reconciliation design). Sub-document paths cannot "cross over" into another key.

## 19. TTL/Expiry, Durability, and Query Consistency

When updating nested fields via KV, expiry/TTL is metadata managed by Couchbase, not a JSON path under `shipping`. If you need to preserve expiry during a mutation, use the corresponding SDK option when supported:

```java
orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.replace(
            "shipping.address.city", "Ha Noi")
    ),
    MutateInOptions.mutateInOptions()
        .preserveExpiry(true)
);
```

Verify actual behavior on your SDK/server version; do not assume every mutation always preserves or always resets TTL. For payment/reconciliation records, TTL must follow explicit retention policies.

Durability specifies the guarantee that a mutation is persisted/replicated, which is **different** from multi-spec atomicity. SQL++ query consistency specifies how fresh indexed data must be after a KV mutation, which is **different** from both concepts above.

A `lookupIn` by key can observe the freshly mutated KV data while a SQL++ query through GSI does not see it yet due to index visibility. Never conclude a path is wrong solely because an eventually consistent query has not caught up.

## 20. How Similar Are Paths in SQL++ and Sub-document?

Both target JSON structure, yet **their syntax and expressiveness differ**:

| Need | KV Sub-document | SQL++ |
| --- | --- | --- |
| Read `shipping.address.city` by ID | `lookupIn(key, get(path))` | `SELECT o.shipping.address.city ... WHERE META(o).id=...` |
| Read first line | `get("items[0]")` | `SELECT o.items[0] ...` |
| Read every item matching `sku="BOOK-01"` | No predicate search inside array paths | `ANY item IN o.items SATISFIES ... END` or `UNNEST` |
| Modify a line when index is known | `replace("items[1].qty", ...)` | SQL++ UPDATE with appropriate syntax/condition |
| Find all orders by city | Requires knowing keys ahead of time | `WHERE shipping.address.city = ...` + index |
| Modify one document by key | KV is very direct | Query service has its own overhead/planning |
| Aggregate across many orders | Not KV subdoc's job | SQL++ `COUNT`, `SUM`, `GROUP BY` |

SQL++ example retrieving orders containing `BOOK-01`:

```sql
SELECT META(o).id AS orderId
FROM `shop`.`sales`.`orders` AS o
WHERE ANY item IN o.items
      SATISFIES item.sku = "BOOK-01"
      END;
```

Do not try to write `items[?sku="BOOK-01"]` inside a Sub-document path. When you need find-by-property, use SQL++ or a key-oriented data model.

### 20.1. Indexes Based on JSON Paths

An index for city:

```sql
CREATE INDEX ix_orders_city
ON `shop`.`sales`.`orders`(
    shipping.address.city
);
```

An array index for line-item SKUs:

```sql
CREATE INDEX ix_orders_item_sku
ON `shop`.`sales`.`orders`(
    DISTINCT ARRAY item.sku FOR item IN items END
);
```

If changing `@Field` or custom mapping alters JSON field names/paths, update **Sub-document paths, SQL++ predicates, and index expressions** together. SDK mutations do not redesign indexes; Couchbase only maintains declared indexes against actual data.

### 20.2. Using `EXPLAIN` and Evaluating Performance

```sql
EXPLAIN
SELECT META(o).id AS orderId
FROM `shop`.`sales`.`orders` AS o
WHERE o.shipping.address.city = "Ha Noi";
```

Inspect the chosen index, spans, and any required fetch/filter/sort steps. Do not assume that having `ix_orders_city` guarantees every query will use it; the optimizer depends on statistics, predicates, selectivity, and index definitions.

## 21. Schema Evolution: From an Old Nested Field to a New Path

Suppose V1 is:

```json
{
  "shipping": {
    "city": "Da Nang"
  }
}
```

V2 is:

```json
{
  "shipping": {
    "address": {
      "city": "Da Nang"
    }
  },
  "schema_version": 2
}
```

A `MutateInSpec.upsert("shipping.address.city", ...)` on V1 creates the new field, yet **does not automatically delete** `shipping.city`. Two sources of truth will coexist unless you migrate properly.

Workflow:

1. Inventory documents having `shipping.city` vs. `shipping.address.city` using SQL++.
2. Define target fields and schema version.
3. Deploy readers/adapters that understand V1/V2 when needed.
4. For each V1 document, read the old value and CAS.
5. Use an appropriate mutation to create the new path, remove the old field, and update `schema_version`, guarded by CAS to prevent overwrites.
6. Verify JSON readback and repository entity mapping.
7. Update SQL++ queries/indexes and SDK code; monitor remaining V1 documents.
8. Retire the V1 read path only after every producer/consumer is on V2.

Do not assume `createPath()` is a migration engine. It does not understand that two fields both represent city, resolve conflicting values, or validate postal codes.

### 21.1. SQL++ Audit for Mixed Schemas

```sql
SELECT META(o).id AS orderId,
       o.shipping.city AS oldCity,
       o.shipping.address.city AS newCity,
       o.schema_version AS schemaVersion
FROM `shop`.`sales`.`orders` AS o
WHERE o.shipping.city IS NOT MISSING
   OR o.shipping.address.city IS MISSING;
```

An audit query may need an appropriate primary/secondary index and can be resource-intensive on large collections. Do not fire a bucket-wide DML backfill just because some V1 documents exist; use batching, CAS, monitoring, and a rollback plan.

### 21.2. Never Delete Unreconciled Data

If both `shipping.city="Da Nang"` and `shipping.address.city="Ha Noi"` coexist, do not pick one arbitrarily without knowing the update order and authoritative source. Establish conflict resolution/auditing to prevent data loss.

## 22. Reactive Sub-document Operations

The Couchbase Java SDK provides a reactive interface for KV/subdoc operations, suitable when the application uses WebFlux or Spring Data reactive repositories.

```java
import reactor.core.publisher.Mono;
import java.util.List;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;

// orders is the synchronous SDK Collection.
Mono<LookupInResult> response = orders.reactive().lookupIn(
    "order::1001",
    List.of(
        LookupInSpec.get("shipping.address.city"),
        LookupInSpec.get("items[0].qty")
    )
);

Mono<String> cityMono = response.map(
    r -> r.contentAs(0, String.class)
);
```

A publisher must be subscribed to/verified for I/O to occur. In tests, use `StepVerifier` when `reactor-test` is available; never call blocking `orders.lookupIn(...)` on an event-loop thread just to read a scalar.

Reactive SDK subdoc still operates on **JSON paths**, bypassing `MappingCouchbaseConverter` and without auto-creating indexes. CAS, missing/null, array index, and schema rules remain identical to the synchronous KV path.

## 23. Security, Validation, and Observability

Do not expose an endpoint like `PATCH /orders/{id}?path=...` letting clients pass arbitrary paths. Dangerous paths include:

- `_class` or `schema_version`: alters type/schema metadata in the body.
- `customer.id`: changes order ownership.
- `shipping.status`: bypasses the state machine.
- `items[0].price_minor`: alters finalized monetary amounts.
- `roles` or authorization fields if present.
- `audit.createdBy` or audit-trail fields.

Design typed APIs like `updateAddressCity(orderId,newCity)` and `appendAllowedTag(orderId,tag)`. Whitelist paths, verify caller permissions on the document key, validate types/values, and use CAS when state matters.

Error logs should record the document key/correlation ID, **whitelisted path**, error category, and schema version. Do not log unnecessary emails, addresses, PII, or secrets. Track metrics for:

- Path not found / type mismatch / invalid array index.
- CAS conflicts and retry counts.
- V1/V2 ratios and schema errors.
- `lookupIn`/`mutateIn` latency and spec counts.
- Query latency/consistency when checking read-after-write.
- Field updates rejected due to authorization or validation.

## 24. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| `get("shipping.city")` fails | City lives at `shipping.address.city` | Inspect raw JSON and verify path. |
| `get("items[1].sku")` fails | Array has only one element | `count("items")` and check 0-based indexing. |
| `replace` fails when optional field is absent | Target path must exist | Use `upsert` if the contract allows. |
| `upsert` on nested field fails | Parent object does not exist yet | Check `createPath()` and parent type. |
| `createPath()` does not help | Parent is a wrong-type scalar/array | Migrate; do not force type replacement. |
| Field name with dot treated as nesting | Literal key not escaped | Backtick-quote the field name. |
| Wrong line item updated | Array index shifted by another writer | Re-read line ID and use CAS. |
| `arrayAppend` creates duplicate tag | Append does not check uniqueness | Use `arrayAddUnique` for primitives or custom logic. |
| `arrayAddUnique` does not enforce `line_id` uniqueness | No object business-key uniqueness | Use keyed objects or separate document keys. |
| Replacing `shipping.address` loses `street` | Replaced whole object instead of leaf | Update the leaf path when only one value changes. |
| SDK mutation succeeds but repository read fails | Skipped Spring Data mapping; schema/validation drift | Inspect JSON, `@Field`, and converters. |
| `@Version` conflict after SDK mutation | Document CAS changed | Refresh entity and retry conditionally. |
| SQL++ does not see new field after mutate | GSI/query consistency | Compare KV `lookupIn` and appropriate scan consistency. |
| Document expires unexpectedly | Mutation expiry policy unclear | Test TTL with appropriate options. |
| User-supplied path edits sensitive fields | Missing whitelist and authorization | Typed APIs, path/value validation. |

## 25. Testing Strategy for Nested Objects and Arrays

### 25.1. Seeding Test Data via the SDK

In an isolated test collection:

```java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.json.JsonArray;

JsonObject initial = JsonObject.create()
    .put("shipping", JsonObject.create()
        .put("address", JsonObject.create()
            .put("city", "Da Nang"))
        .put("status", "PREPARING"))
    .put("items", JsonArray.from(
        JsonObject.create().put("line_id","L1").put("qty",2),
        JsonObject.create().put("line_id","L2").put("qty",3)
    ))
    .put("tags", JsonArray.from("online","priority"))
    .put("stats", JsonObject.create().put("views",12));

orders.insert("order::subdoc::test-2", initial);
```

This example uses a dedicated test key. In real applications, ensure the key does not exist before `insert` and clean up after tests; never run tests against a production collection.

### 25.2. Testing Nested and Array Lookups

```java
String testId = "order::subdoc::test-2";

LookupInResult before = orders.lookupIn(
    testId,
    List.of(
        LookupInSpec.get("shipping.address.city"),
        LookupInSpec.get("items[0].qty"),
        LookupInSpec.count("items")
    )
);

assert "Da Nang".equals(
    before.contentAs(0, String.class));
assert before.contentAs(1, Integer.class) == 2;
assert before.contentAs(2, Integer.class) == 2;
```

The assertion at `contentAs(1)` reads the second spec, matching path `items[0].qty`. For tests running against a specific SDK/JSON codec, pick numeric target classes matching the actual deserialized type.

### 25.3. Testing Multi-Path Mutations

```java
orders.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "shipping.address.city", "Ha Noi"),
        MutateInSpec.replace(
            "items[0].qty", 4),
        MutateInSpec.arrayAppend(
            "tags", "gift")
    )
);

LookupInResult after = orders.lookupIn(
    testId,
    List.of(
        LookupInSpec.get("shipping.address.city"),
        LookupInSpec.get("items[0].qty"),
        LookupInSpec.count("tags")
    )
);

assert "Ha Noi".equals(
    after.contentAs(0, String.class));
assert after.contentAs(1, Integer.class) == 4;
assert after.contentAs(2, Integer.class) == 3;
```

Also verify that `items[1]` remains intact without losing `line_id` or other fields. If updating `items[0].qty` affects the order total, verify the domain invariant at the service layer rather than checking only `qty`.

### 25.4. Error and Concurrency Test Matrix

| Test Case | Expectation |
| --- | --- |
| Read `items[0]` and `items[1]` | Exact two elements; spec order independent of array index. |
| Read `items[2]` when array has 2 elements | Clear missing-path error/status. |
| Read MISSING field | Not silently treated as a valid value. |
| Read JSON null | Distinguished from missing field. |
| `replace` on missing field | Fails per contract. |
| `upsert(...).createPath()` with missing parent object | Creates intermediate objects when supported. |
| `createPath()` with string parent | Does not break schema by replacing with an object. |
| Remove `tags[0]` | Subsequent elements shift indexes. |
| Insert `tags[1]` | Correct new ordering. |
| Append same tag twice | Confirms duplicate policy. |
| `arrayAddUnique` with duplicate primitive | Detects duplicate per SDK semantics. |
| Two clients modify array; one holds old index | CAS conflict or index re-resolution. |
| Multi-spec with one invalid path | No partial commit violating atomicity. |
| Stale `@Version` entity after `mutateIn` | Optimistic locking detects conflict if configured. |
| Query right after KV mutation | Distinguishes consistency from query path. |
| Raw SDK write then repository read | `@Field`/type mapping/validation compatible. |
| Reactive lookup/mutation | Publisher subscribed and completion/error verified. |
| Arbitrary client path editing sensitive field | Rejected at the application boundary. |

### 25.5. Why Are Integration Tests Necessary?

Unit testing a function that builds `"items[0].qty"` does not prove the server accepts the path, the array has the right types, or CAS works. Integration tests against real Couchbase are required for:

- Path syntax and escaping.
- JSON type mismatches, nested objects, and index bounds.
- Multi-spec atomicity.
- CAS/version and TTL behavior.
- SQL++/GSI visibility and indexes.
- Spring Data mapping when SDK subdoc modifies the body directly.

A full build or production deployment is not needed to validate an authored Markdown lesson; the tests here are **templates for learners to implement** in an appropriate project.

## 26. Hands-on Exercises

### Exercise 1 — Reading a JSON Tree by Path

Create the sample document `order::1001`. Call `lookupIn` for `customer.profile.contact.city`, `items[0].sku`, `items[1].price_minor`, and `tags[0]`. Diagram the JSON tree and note each path's value type. Try `items[2].sku` and explain why it does not exist.

### Exercise 2 — Special Field Names

Create an object having a literal `"display.name"` key alongside a nested `display.name` object. Write paths with backtick quoting and without quoting, and compare the results. Never use raw user input as a path.

### Exercise 3 — Adding a Nested Address

Create V1 with only `shipping.status`, missing `shipping.address`. Try `upsert("shipping.address.city",...)` without creating the parent, then try the `createPath()` version. Next, change `shipping` to a scalar in a test and observe why `createPath()` is not a safe migration.

### Exercise 4 — Modifying Arrays and Observing Index Shifts

Starting with `tags=["online","priority"]`, perform append, prepend, insert, and remove. After each operation, use `lookupIn` to read the elements and `count`. Explain why array indexes must not be cached as business IDs.

### Exercise 5 — Concurrent Writers and CAS

Request A reads an array containing line `L2` at index 1; Request B inserts a new line at index 0. Require A to update `L2.qty` accurately. Demonstrate the outcome when A writes without CAS vs. with CAS; implement a retry loop that re-reads the array and resolves the new index.

### Exercise 6 — SQL++ and Indexes

Write a query finding orders containing `sku="BOOK-01"` using `ANY`, create a matching array index, and inspect `EXPLAIN`. Compare with `lookupIn("items[0].sku")` when the key is already known. Clarify how querying by array content differs from positional paths.

### Exercise 7 — Spring Data and SDK Interoperability

Define an entity with `@Field("postal_code")` on a nested address. Save the entity via repository, modify `shipping.address.postal_code` using SDK `mutateIn`, then read the entity back. Check `@Version`/CAS and validation; confirm the SDK does not invoke the entity's custom converters.

### Self-Check Questions

1. Which JSON levels does `shipping.address.city` traverse?
2. Do `items[0].sku` and `contentAs(0, String.class)` refer to the same kind of index?
3. Why is `items[1]` the second element?
4. What path is used for a literal field named `"display.name"`?
5. Why must raw client-supplied field names never be concatenated into paths?
6. What three different questions do `get`, `exists`, and `count` answer?
7. How do a MISSING field, a JSON null, and a wrong-type parent differ?
8. How do `replace` and `upsert` differ when a field does not exist yet?
9. When does `createPath()` help, and when is a migration required?
10. Why can `upsert("shipping.address", object)` lose child fields?
11. How does removing `tags[0]` affect the former `tags[1]`?
12. How does `arrayAppend` differ from `arrayInsert`?
13. Does `arrayAddUnique` enforce business uniqueness on `line_id`?
14. Why is `items[?line_id="L2"]` not a valid path for KV Sub-document?
15. When multiple writers modify an array, what race does CAS help detect?
16. Is a multi-spec `mutateIn` atomic across two document keys?
17. Does changing Java `@Field` automatically update SDK paths?
18. Why do Spring Data custom converters not apply when the SDK sends a `JsonObject`?
19. Why must SQL++ indexes follow actual JSON paths?
20. Why does a successful KV mutation not prove a GSI query will see the data immediately?
21. How does `schema_version` differ from CAS?
22. When should a long array be replaced with a keyed object or document-per-line model?
23. Which tests require a real Couchbase server rather than only unit tests?
24. Why can a small sub-document operation still break domain invariants?

## References

- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): path syntax, lookup/mutation specs, nested structures, and array operations.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): document-key access, CAS, and mutation lifecycle.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): optimistic concurrency with CAS.
- [Couchbase Server — Sub-Document API](https://docs.couchbase.com/server/current/learn/data/sub-document-operations.html): path model, operation atomicity, and limits.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, `@Version`, and entity mapping.
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): boundary of mapping converters vs. raw SDK values.
- [Couchbase Server — SQL++ Array Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-arrays.html): `ANY`, `UNNEST`, and array indexes.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): GSI on JSON paths.
- [Couchbase Server — SQL++ Data Types](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datatypes.html): array, object, number, string, `NULL`, and `MISSING`.

> **Conclusion:** With Couchbase Sub-document, **dots select object fields**, **square brackets select array elements by position**, and **the document key selects the out-of-body document**. Path syntax is only the first step: to update accurately, you must understand the real JSON schema, optional/missing paths, shifting array positions, CAS, the Spring Data mapping boundary, and business preconditions. When operating by business ID or enforcing invariants across multiple documents, choose an appropriate data model and concurrency mechanism rather than treating array indexes as stable IDs.
