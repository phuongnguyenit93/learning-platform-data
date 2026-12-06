# Field, Array, and Conditional Update Operators

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn how to read and write MongoDB, Redis, Cassandra, and Neo4j according to each store's data model. In the **MongoDB Foundations** chapter, a key point is that MongoDB stores data in **BSON documents** and allows partial document modifications using **update operators**, rather than always fetching the full object, mutating it in Java memory, and overwriting it.

An order document might contain status, version number, total amount, and a list of items:

~~~javascript
{
  _id: "order-91",
  tenantId: "shop-a",
  customerId: "customer-12",
  status: "NEW",
  version: NumberLong(7),
  currency: "VND",
  total: NumberDecimal("125000.00"),
  shipping: {
    city: "Hồ Chí Minh",
    addressLine: "12 Nguyễn Huệ"
  },
  tags: ["mobile"],
  items: [
    { sku: "SKU-01", quantity: 2, unitPrice: NumberDecimal("50000.00") },
    { sku: "SKU-02", quantity: 1, unitPrice: NumberDecimal("25000.00") }
  ],
  updatedAt: ISODate("2026-11-29T09:30:00Z")
}
~~~

Common requirements include changing `status`, editing `shipping.city`, incrementing `version`, adding a tag, removing an item, incrementing the quantity of the **exact matching element** in `items`, and allowing updates only when status and version still match. Choosing the wrong update operator can **accidentally wipe nested fields, duplicate array elements, lose updates from concurrent requests, or report success even when no record changed**.

The goal of this lesson is to design *conditional and verifiable* updates using the MongoDB Java Sync Driver, identify when transactions or idempotency are needed, and write tests proving correctness under concurrency.

## 1. Distinguishing Partial Updates from Document Replacement

MongoDB has two distinct operation styles that must be kept separate:

- **Update**: modifies selected fields using an operator document such as `$set`, `$inc`, or `$push`. Unmentioned fields are generally preserved.
- **Replacement**: replaces the entire document with new content (subject to `_id` identity rules). If the Java object omits existing fields, replacement removes those fields.

For example, changing only the shipping city while keeping `addressLine`:

~~~javascript
db.orders.updateOne(
  { _id: "order-91", tenantId: "shop-a" },
  { $set: { "shipping.city": "Đà Nẵng" } }
);
~~~

Contrast that with:

~~~javascript
db.orders.updateOne(
  { _id: "order-91", tenantId: "shop-a" },
  { $set: { shipping: { city: "Đà Nẵng" } } }
);
~~~

In the second case, **the entire `shipping` object is replaced with a new object**, causing `shipping.addressLine` to disappear. The dot in the field path makes a major difference in business semantics.

Actual replacement uses APIs such as `replaceOne(filter, replacement)`. Never pass a DTO containing only client-submitted fields to `replaceOne` unless the contract explicitly permits replacing the entire aggregate and enforces version control.

### 1.1. Single-Document Atomicity

A write operation updating **one document** in MongoDB is atomic at the document level, even when modifying multiple fields on that document. For example:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 },
    $currentDate: { updatedAt: true }
  }
);
~~~

The three changes in this single command cannot be observed as three separate partial states on that document. However, **single-document atomicity** does not mean a workflow combining a MongoDB update, a Redis write, and an email is atomic. `updateMany` applies an atomic update to **each matching document individually**, yet the multi-document set as a whole does not automatically execute inside a multi-document transaction.

### 1.2. Never Confuse Read–Modify–Write in Java with an Atomic Update

~~~text
Client A: reads quantity = 2
Client B: reads quantity = 2
Client A: sets Java object to 3 and calls replaceOne
Client B: sets Java object to 3 and calls replaceOne

Outcome: quantity = 3 instead of 4 -> lost update
~~~

When business logic only needs to increment a quantity, using `$inc` directly in MongoDB avoids a read–modify–write race on that field within a single document. When updates depend on multiple business predicates, place those predicates in the **update filter** and handle non-matching conditions explicitly.

## 2. MongoDB Update Methods and Return Values

| Method | Scope / Behavior | When to Use |
|---|---|---|
| `updateOne(filter, update)` | At most one matching document is updated | Updating a single aggregate by key |
| `updateMany(filter, update)` | Updates all matching documents; each document individually atomic | Backfilling fields/defaults, planned administrative tasks |
| `replaceOne(filter, replacement)` | Replaces a document's contents with `replacement` | Full aggregate replacement with version/contract |
| `findOneAndUpdate(filter, update, options)` | Returns the document before or after the update per options | When you need the post-update state of one atomic update |
| `bulkWrite(models, options)` | Sends multiple write models in one batch | Reducing round trips; not a multi-document transaction |
| **Aggregation pipeline update** | Computes new field values from existing fields using supported pipeline stages | Updating fields via expressions over the same document |

For `updateOne`/`updateMany`, the Java Sync Driver returns an **`UpdateResult`**. Important accessors:

- `getMatchedCount()`: number of documents matching the filter.
- `getModifiedCount()`: number of documents actually modified, when acknowledged and metrics are available.
- `getUpsertedId()`: identifier of the newly inserted document if `upsert` was enabled and created a document.
- `wasAcknowledged()`: whether the operation received acknowledgement per write concern; never read counts as acknowledged if using unacknowledged writes.

Example:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

// orders is initialized at application scope.
MongoCollection<Document> orders = database.getCollection("orders");

UpdateResult result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", "order-91"),
        Filters.eq("tenantId", "shop-a")),
    Updates.set("status", "NEW")
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Write was not acknowledged");
}
System.out.println("matched=" + result.getMatchedCount());
System.out.println("modified=" + result.getModifiedCount());
~~~

If `status` was already `NEW`, the result may be `matchedCount=1`, `modifiedCount=0`: **the document exists, but the update made no change**. If `matchedCount=0`, either no document matched the ID/tenant or a business predicate failed; do not assume the request succeeded.

When you need the document after the update:

~~~java
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;

Document updated = orders.findOneAndUpdate(
    Filters.eq("_id", "order-91"),
    Updates.set("status", "PAID"),
    new FindOneAndUpdateOptions()
        .returnDocument(ReturnDocument.AFTER)
);

if (updated == null) {
    // No document matched the filter.
} else {
    // Use the post-update state.
}
~~~

This differs from `findOneAndUpdate`'s default, which returns the document **before the update**. If you do not need the full document returned afterward, `updateOne` with `UpdateResult` is simpler.

## 3. Common Field Update Operators

| Operator | Meaning | Example | Notes |
|---|---|---|---|
| `$set` | Sets a field to a new value, creating it if absent | `{$set: {status: "PAID"}}` | Setting a parent object replaces the whole nested object |
| `$unset` | Removes a field from the document | `{$unset: {couponCode: ""}}` | Not equivalent to setting `null` |
| `$inc` | Adds a numeric delta to a numeric field | `{$inc: {version: 1}}` | Fails on null/non-numeric fields; creates missing fields |
| `$mul` | Multiplies a numeric value | `{$mul: {score: 1.2}}` | Unsuitable directly for money requiring exact decimal math |
| `$min` | Updates only if the new value is smaller under BSON comparison | `{$min: {lowestPrice: 20}}` | Watch numeric types and comparison order |
| `$max` | Updates only if the new value is larger | `{$max: {highestPrice: 50}}` | Not a cross-document maximum |
| `$rename` | Renames a field | `{$rename: {oldName: "newName"}}` | Check whether the target field exists and matches schema |
| `$currentDate` | Sets a field to server time as Date or Timestamp | `{$currentDate: {updatedAt: true}}` | Timezone/resolution depends on BSON type and server |
| `$setOnInsert` | Sets fields **only when an upsert inserts a new document** | `{$setOnInsert: {createdAt: ...}}` | Does not run on matched existing documents |

### 3.1. `$set` vs. `$unset`: Three Distinct States

Suppose:

~~~javascript
{ _id: "order-91", couponCode: "SALE10" }
~~~

These two commands **do not produce the same document**:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $set: { couponCode: null } }
);
// Document remains with couponCode: null.

db.orders.updateOne(
  { _id: "order-91" },
  { $unset: { couponCode: "" } }
);
// Field couponCode no longer exists.
~~~

MongoDB distinguishes **absent field**, **BSON null**, and **empty string**. If a PATCH API lets callers "omit couponCode" or "request deleting couponCode," Java DTOs must represent those two intents separately rather than collapsing both into one nullable getter.

### 3.2. `$inc` and BSON Numeric Types

MongoDB supports BSON Int32, Int64, Double, and Decimal128. Java `int`/`long` map to corresponding integer types, while monetary amounts should generally use `Decimal128` or integer minor units per scale policy.

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $inc: { version: NumberLong(1) } }
);
~~~

`$inc` updates the field **within the same atomic command**, yet:

- If the field is absent, MongoDB creates it with the increment value; this can mask data bugs when `version` is supposed to be mandatory.
- If the field holds `null` or a non-numeric String, the update fails.
- For money, never convert `BigDecimal` to `double` just to use `$inc`; track domain bounds and decimal representations.
- Once `$inc` runs on the server and the client loses the ACK, **never blindly replay it** if replaying multiplies the effect; use idempotency or conditional protocols.

To ensure you increment only when `version` exists, include `$type` or an explicit expected version in the filter (e.g., CAS).

### 3.3. `$min`/`$max` Are Not Business Validation

`$max` keeps the highest observed value and `$min` keeps the lowest, yet neither validates business constraints nor ensures system-wide ordering. If a field mixes String and Number across records, BSON type comparison order may diverge from business intent. Enforce schemas/validators and verify types first.

### 3.4. Updating Multiple Fields Together

~~~java
import com.mongodb.client.model.Updates;
import java.util.Date;

var update = Updates.combine(
    Updates.set("status", "PAID"),
    Updates.inc("version", 1L),
    Updates.set("paidAt", new Date()),
    Updates.unset("checkoutDraft")
);

orders.updateOne(Filters.eq("_id", "order-91"), update);
~~~

All fields are modified in one document update. `new Date()` uses the **application clock**, which can drift from server clocks; if you need server-assigned time, use `Updates.currentDate("paidAt")` or an explicit time policy. Never use last-modified timestamps alone to resolve concurrent conflicts.

## 4. Updating Nested Fields with Dotted Paths

In a BSON document, a field can be a nested object:

~~~javascript
{
  _id: "order-91",
  shipping: {
    city: "Hồ Chí Minh",
    addressLine: "12 Nguyễn Huệ",
    postalCode: "700000"
  }
}
~~~

Modifying a nested field:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $set: { "shipping.city": "Cần Thơ" } }
);
~~~

Java:

~~~java
orders.updateOne(
    Filters.eq("_id", "order-91"),
    Updates.set("shipping.city", "Cần Thơ")
);
~~~

Setting `shipping` to a new object containing only `city` wipes out every sibling subfield. When a client sends only a partial address, never map that DTO to `Updates.set("shipping", addressDto)` without first deciding **PATCH vs. PUT** semantics.

### 4.1. Dynamic Field Keys from Users

Never concatenate untrusted keys into field paths:

~~~java
// Dangerous if the client controls fieldName.
Updates.set("metadata." + fieldName, rawValue);
~~~

A key containing `.` or starting with `$` can alter path traversal semantics, cause errors, or create unqueryable fields depending on operation and server version. Use a field **allowlist**, enforce length limits, or use an alternative structure for arbitrary metadata. Never let clients update `tenantId`, `_id`, `version`, or audit fields simply by sending a syntactically valid key.

**`_id`** is immutable once inserted; never attempt `$set` or `$rename` to change `_id`. If a business ID must change, implement a business-level migration/transaction rather than treating it as a field rename.

## 5. Conditional Updates: Filters Are Part of Invariant Protection

A major strength of `updateOne` is that **the filter predicate and mutations are evaluated atomically on the single document**. For example, permitting `NEW → PAID` only:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    tenantId: "shop-a",
    status: "NEW"
  },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong(1) },
    $currentDate: { updatedAt: true }
  }
);
~~~

If another request already moved the order to `CANCELLED`, the `status: "NEW"` filter no longer matches, so the update makes no change. This prevents the classic bug:

~~~text
1. SELECT/read status = NEW
2. perform slow work in Java
3. update status = PAID unconditionally
=> overwrites CANCELLED set by a concurrent request.
~~~

### 5.1. Optimistic Concurrency Control with `version`

A common strategy:

1. Read the document along with `version`.
2. Compute changes and validate business rules.
3. Write with a filter containing `_id`, `tenantId`, and `version == expected`.
4. In the same command, update fields and increment `version`.
5. If the filter fails to match, re-read to distinguish **NotFound**, **business precondition no longer met**, and **VersionConflict**.

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;

UpdateResult result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", orderId),
        Filters.eq("tenantId", tenantId),
        Filters.eq("version", expectedVersion),
        Filters.eq("status", "NEW")
    ),
    Updates.combine(
        Updates.set("status", "PAID"),
        Updates.inc("version", 1L),
        Updates.currentDate("updatedAt")
    )
);

if (result.getMatchedCount() == 1L) {
    // Updated one document satisfying every condition.
} else {
    // Re-read if needed to distinguish NotFound, changed-version,
    // non-NEW status, or an already-completed request.
}
~~~

`orderId`, `tenantId`, and `expectedVersion` are validated/authenticated inputs. **Never auto-retry simply by fetching the new `expectedVersion` and skipping business checks**: for example, an order already paid may not be eligible for cancellation.

### 5.2. Conditional Inventory Deduction to Prevent Negative Stock

Suppose an inventory document looks like:

~~~javascript
{ _id: "SKU-01", tenantId: "shop-a", available: NumberLong(5) }
~~~

To reserve `quantity = 3`, check remaining stock and deduct in one write:

~~~java
long quantity = 3L;  // Validate quantity > 0 and range bounds first.

UpdateResult reserved = inventory.updateOne(
    Filters.and(
        Filters.eq("_id", "SKU-01"),
        Filters.eq("tenantId", "shop-a"),
        Filters.gte("available", quantity)
    ),
    Updates.inc("available", -quantity)
);

if (reserved.getMatchedCount() == 1L) {
    // Conditional deduction applied.
} else {
    // Missing SKU, wrong tenant, or insufficient stock.
}
~~~

When two requests race for the last unit, **only the request whose condition holds at execution time** deducts stock under single-document atomicity. Still, if a client times out after the server already deducted stock, **never replay the same unconditional deduction**: it could deduct twice. When business rules require "reserve at most once per order," enforce a deduplicated operation ID within an appropriate atomic boundary.

Single-document guards protect one SKU in this example; multi-SKU carts or order creation in a separate collection may require multi-document transactions or dedicated allocation/reconciliation workflows.

### 5.3. Using `$expr` or Pipelines When Logic Depends on Multiple Fields

When conditions compare **two fields in the same document** or computed values, MongoDB supports `$expr` in filters and **aggregation pipeline updates** for computed assignments. Avoid complex formulas when a simple `$inc` suffices; test expressions thoroughly against numeric types, `null`/missing fields, overflow, and server versions.

For instance, enforcing `reserved + requested <= capacity` can live inside `$expr` instead of checking in Java and issuing an unguarded update. Verify `Decimal128`/`Long` types and database invariants rather than assuming a prior read gives an immutable snapshot.

## 6. Updating Arrays: Choose Operators by Collection Semantics

Suppose a document has:

~~~javascript
{
  _id: "order-91",
  tags: ["mobile", "vip"],
  items: [
    { sku: "SKU-01", quantity: 2 },
    { sku: "SKU-02", quantity: 1 }
  ]
}
~~~

MongoDB provides specialized array operators. Avoid `$set` on the entire array when merely adding or removing one element, as doing so can **overwrite elements concurrently added by another request** between read and write.

| Operator | Behavior | Use Case |
|---|---|---|
| `$push` | Appends an element, allowing duplicates | Logs or ordered lists |
| `$push` + `$each` | Appends multiple elements in one update | Small batch additions |
| `$push` + `$position`/`$sort`/`$slice` | Inserts, sorts, and caps array length | Top-N or bounded arrays |
| `$addToSet` | Appends only if no equal value exists per BSON equality | Tags or deduplicated value sets |
| `$pull` | Removes **every element** matching a condition | Removing a tag or all items matching a predicate |
| `$pullAll` | Removes all elements matching any value in a given list | Removing multiple specific tags |
| `$pop` | Removes first or last element | Small queue/stack structures |
| `$set: {"array.$": ...}` | Updates the **first element matching the query** via positional operator | Editing one item matched by filter |
| `$[]` | Applies update to **all elements** of an array | Bulk-updating elements inside one document |
| `$[identifier]` + `arrayFilters` | Updates only elements matching a specific filter | Editing items meeting subfield criteria |

### 6.1. `$push` and `$addToSet` Are Not Equivalent

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $push: { tags: "vip" } }
);
// "vip" can now appear twice.

db.orders.updateOne(
  { _id: "order-91" },
  { $addToSet: { tags: "vip" } }
);
// Does not add "vip" if an equal BSON value is already present.
~~~

`$addToSet` **does not clean up pre-existing duplicates**; it only checks upon insertion. For arrays of documents, equality compares the full BSON document (including structure and field order); it does not treat "two `OrderItem` objects with the same `sku`" as equal. When items are keyed by `sku`, model or guard accordingly instead of calling `$addToSet` on whole objects expecting SKU uniqueness.

### 6.2. `$push` with `$each`, `$sort`, and `$slice`

Keeping at most the 5 latest events ordered by `at` in a small array:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  {
    $push: {
      recentEvents: {
        $each: [
          { type: "PACKED", at: ISODate("2026-11-29T10:00:00Z") },
          { type: "SHIPPED", at: ISODate("2026-11-29T10:05:00Z") }
        ],
        $sort: { at: -1 },
        $slice: 5
      }
    }
  }
);
~~~

`$sort: {at: -1}` sorts descending and `$slice: 5` retains at most 5 elements after sorting. This is a **small sliding window**, not a durable full audit log: events beyond the top 5 are evicted from the document. Store authoritative audit events in a dedicated collection/log rather than letting top-N replace complete history.

In Java, basic array builders include:

~~~java
import com.mongodb.client.model.Updates;
import java.util.List;

orders.updateOne(
    Filters.eq("_id", "order-91"),
    Updates.push("tags", "mobile")
);
orders.updateOne(
    Filters.eq("_id", "order-91"),
    Updates.addEachToSet("tags", List.of("new", "vip"))
);
~~~

These two Java statements illustrate the API; calling them back-to-back issues **two separate operations**. To update multiple fields of one document atomically, combine them with `Updates.combine(...)` inside **one** `updateOne`.

### 6.3. `$pull`, `$pullAll`, and `$pop`

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $pull: { tags: "vip" } }
);

db.orders.updateOne(
  { _id: "order-91" },
  { $pullAll: { tags: ["legacy", "test"] } }
);

db.orders.updateOne(
  { _id: "order-91" },
  { $pull: { items: { sku: "SKU-02" } } }
);
~~~

`$pull` removes **all matching elements**, not just the first match. If multiple items share `sku` with different variants or prices, the command above removes all of them; use a unique item key or sufficiently specific predicates.

`$pop: {tags: 1}` removes the last element; `$pop: {tags: -1}` removes the first. To remove a tag by value, use `$pull` rather than `$pop`.

### 6.4. `$unset` on an Array Element Does Not Shrink the Array

Using `$unset` with a positional path like `"items.$"` replaces that element with `null` to preserve array positions rather than shortening the array. Always use **`$pull` to remove array elements by condition**; never expect `$unset` to behave like Java's `List.remove()`.

## 7. Positional Operator `$`: Updating the First Matching Element

Suppose you want to increment the quantity of `SKU-01` **without replacing the entire `items` array**. The positional `$` operator refers to the **first array element matched by the query condition**:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    "items.sku": "SKU-01"
  },
  {
    $inc: {
      "items.$.quantity": 1,
      version: NumberLong(1)
    }
  }
);
~~~

Meaning: increments `quantity` only on the first `items` element with `sku = "SKU-01"`, while incrementing the document's `version`. Even if `items` accidentally contains two entries with the same `sku` (an invariant violation), this updates only the **first match**—it does not enforce "at most one item per SKU."

### 7.1. When Multiple Predicates Apply to the Same Element, Use `$elemMatch`

Suppose you want to decrement quantity by 1 **only if the matching SKU still has at least 1 unit**:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    tenantId: "shop-a",
    items: {
      $elemMatch: {
        sku: "SKU-01",
        quantity: { $gte: 1 }
      }
    }
  },
  {
    $inc: {
      "items.$.quantity": -1,
      version: NumberLong(1)
    }
  }
);
~~~

`$elemMatch` binds `sku` and `quantity` to **the same array element**. Writing `"items.sku": "SKU-01"` and `"items.quantity": {$gte: 1}` without `$elemMatch` allows **two different elements** in `items` to satisfy the two conditions independently, updating the wrong element.

Java Sync Driver:

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;

var filter = Filters.and(
    Filters.eq("_id", "order-91"),
    Filters.eq("tenantId", "shop-a"),
    Filters.elemMatch("items", Filters.and(
        Filters.eq("sku", "SKU-01"),
        Filters.gte("quantity", 1)
    ))
);

var update = Updates.combine(
    Updates.inc("items.$.quantity", -1),
    Updates.inc("version", 1L)
);

var result = orders.updateOne(filter, update);
if (result.getMatchedCount() == 0L) {
    // Missing document, or no item matched with sufficient quantity.
    // Do not assume the order itself is missing.
}
~~~

This provides a **single-document conditional guard**: if another request altered the item's quantity first, the condition is re-evaluated at write time. It does not, however, guard against duplicate SKUs in the array, deducting across multiple SKUs, or cross-document order workflows.

### 7.2. Limitations of Positional `$`

- **Only the first matching element** is updated. For multiple elements, see `$[]` and `$[identifier]`.
- The query must include a condition identifying the array element; never use `$` without a matching array query predicate.
- With nested arrays or queries matching multiple arrays, positional `$` limitations can yield unexpected behavior; use filtered positional operators or redesign the structure and test against real data.
- Do not expect `$` to work in an **upsert insert branch** when no array exists yet to match.
- Never pair positional `$` with `$unset` to delete an array element; use `$pull` for conditional removal.

## 8. `$[]` and `$[identifier]`: Updating Multiple Array Elements

When business logic needs to apply the same change to **every element in an array**, MongoDB provides the all-positional `$[]` operator:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $set: { "items.$[].reviewed": false } }
);
~~~

Every existing element in `items` receives `reviewed = false`. This remains **one atomic single-document update**, though on huge arrays it incurs significant write and contention costs.

### 8.1. `arrayFilters` Updates Only Qualifying Elements

Flagging all items whose SKU belongs to a given list:

~~~javascript
db.orders.updateOne(
  { _id: "order-91", tenantId: "shop-a" },
  { $set: { "items.$[item].flagged": true } },
  {
    arrayFilters: [
      { "item.sku": { $in: ["SKU-01", "SKU-02"] } }
    ]
  }
);
~~~

`item` is an arbitrary **identifier** naming the array element. `arrayFilters` selects which elements receive the update; it is not a stored field name in the document. Identifiers must follow MongoDB's naming rules (for example, starting with a lowercase letter and containing valid alphanumeric characters).

Java Sync Driver:

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import java.util.List;

String sku = "SKU-01";

var options = new UpdateOptions().arrayFilters(
    List.of(new Document("item.sku", sku))
);

var result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", "order-91"),
        Filters.eq("tenantId", "shop-a"),
        Filters.eq("items.sku", sku)
    ),
    Updates.set("items.$[item].flagged", true),
    options
);
~~~

Putting `"items.sku" = sku` in the **query filter** requires at least one matching item in the document. `arrayFilters` still determines which elements actually get updated. If you filter only by `_id` without checking the array, you may get `matchedCount = 1` while zero elements match, resulting in `modifiedCount = 0`. Also remember **`modifiedCount = 0`** occurs when the field already had the target value—it is not necessarily an error.

### 8.2. Combining Conditional Nested Array Levels

Suppose an order contains packages, and each package contains items. You can use filtered positional operators across multiple levels with distinct identifiers where supported:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  {
    $set: {
      "packages.$[pkg].items.$[line].checked": true
    }
  },
  {
    arrayFilters: [
      { "pkg.packageId": "PKG-A" },
      { "line.sku": "SKU-01" }
    ]
  }
);
~~~

When multiple elements satisfy the conditions, **all matching elements within the specified path** are updated. Never rely on examples alone instead of testing with nested arrays, empty arrays, missing fields, and mixed element types. Array filters also restrict **allowed operators**—for example, `$expr` is not directly allowed inside `arrayFilters`. For complex calculations, reconsider the data model or use an appropriate pipeline update.

### 8.3. When Should an Array Become a Separate Collection?

Embedded arrays work well when bounded and commonly read/written alongside the aggregate. When `items`, `events`, or `comments` grow without bound:

- MongoDB enforces the **16 MiB BSON document limit**.
- Updating elements creates write contention on **the same document** even when requests target unrelated items.
- Updating/sorting huge arrays increases I/O and index maintenance costs, especially with multikey indexes.
- Paginating individual items or updating items concurrently scales poorly.

When these symptoms appear, split items/events into a separate collection, store references, and design indexes/transactions for the access pattern. Never keep a giant array just because MongoDB allows nested documents.

## 9. Upsert and `$setOnInsert`: Create If Absent, Update If Present

`upsert` combines update + insert: if **a matching document exists**, the server applies the update; if **none exists**, the server may create a new document from the filter/update under supported rules. It works well for configuration data, projections, or entities keyed by business identity, yet risks **duplicate records when concurrent writers upsert** without proper unique constraints.

Example initializing a default inventory record keyed by `(tenantId, sku)`:

~~~javascript
db.inventory.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true, name: "inventory_identity" }
);

db.inventory.updateOne(
  { tenantId: "shop-a", sku: "SKU-01" },
  {
    $setOnInsert: {
      available: NumberLong(0),
      createdAt: new Date()
    },
    $currentDate: { updatedAt: true }
  },
  { upsert: true }
);
~~~

When the record already exists, `$setOnInsert` **does not overwrite** `available` or `createdAt`. When absent, the database creates the record and populates the insert-only fields. Fields from simple equality filters may be included in the newly created document per MongoDB's upsert rules; always test complex filter operators instead of assuming how fields will be materialized.

Java:

~~~java
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.Updates;
import com.mongodb.client.model.Filters;
import java.util.Date;

var result = inventory.updateOne(
    Filters.and(
        Filters.eq("tenantId", "shop-a"),
        Filters.eq("sku", "SKU-01")
    ),
    Updates.combine(
        Updates.setOnInsert("available", 0L),
        Updates.setOnInsert("createdAt", new Date()),
        Updates.currentDate("updatedAt")
    ),
    new UpdateOptions().upsert(true)
);

if (result.getUpsertedId() != null) {
    // Command inserted a new document.
} else if (result.getMatchedCount() == 1L) {
    // Command matched an existing document.
}
~~~

**Never target the same field path with both `$set` and `$setOnInsert` in a single update**, as conflicting update paths fail. Decide clearly which fields are insert-only and which update on both branches.

### 9.1. Upsert Does Not Eliminate Uniqueness Races by Itself

If two requests concurrently observe "no record yet" and both upsert on a logical key, concurrency can trigger a **duplicate key error** or follow MongoDB's retry/conflict rules. A proper unique index is essential to prevent duplicate logical records, and the service must still **catch `DuplicateKeyException`**, re-read by key, and compare intent.

Never write `catch duplicateKey -> return success` indiscriminately. Another client may have created the record with **different data or a different operation ID**. Return a conflict or run reconciliation rather than claiming success for an unexecuted command.

Upserting on filters without stable identity fields or indexes is both expensive and unsafe for uniqueness. Target documents via verified equality/unique keys.

### 9.2. Beware of Unintentional Increments with Upsert

Suppose a service tries to increment a SKU count if present or initialize it if absent. If retried after a timeout or raced by another writer, `$inc` can increment a second time after the document was already inserted. An initial upsert whose ACK was lost is not proof nothing was created. For critical business counters, use **operation IDs and decision records** or idempotent command designs instead of unbounded update retries.

## 10. Aggregation Pipeline Updates: Computing New Values from Existing Fields

MongoDB supports **update pipelines** in supported server versions, letting you use aggregation expressions to compute field values from existing fields on the same document. Unlike classic operator updates:

~~~javascript
// Operator-style update: increment by a fixed amount.
{ $inc: { quantity: 2 } }
~~~

Inside a pipeline, `$set` is a **stage** whose expressions can reference fields via `$`-prefixed strings:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    tenantId: "shop-a",
    version: NumberLong(7)
  },
  [
    {
      $set: {
        total: {
          $add: ["$total", NumberDecimal("5000.00")]
        },
        version: {
          $add: ["$version", NumberLong(1)]
        }
      }
    }
  ]
);
~~~

`total` and `version` are calculated from the document's current values at update time. The `version: 7` filter still guards against lost updates from stale reads. Verify **BSON types** (`total` as Decimal128, `version` as Int64), missing/null handling, and numeric bounds; never let a pipeline silently convert money into `Double`.

Java Sync Driver provides `updateOne(filter, List<? extends Bson> updatePipeline)`:

~~~java
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.Decimal128;
import java.math.BigDecimal;
import java.util.List;

List<Bson> pipeline = List.of(
    new Document("$set", new Document()
        .append("total", new Document("$add", List.of(
            "$total",
            new Decimal128(new BigDecimal("5000.00"))
        )))
        .append("version", new Document("$add",
            List.of("$version", 1L))))
);

orders.updateOne(
    Filters.and(
        Filters.eq("_id", "order-91"),
        Filters.eq("version", 7L)
    ),
    pipeline
);
~~~

Update pipelines permit only a **MongoDB-supported subset of update pipeline stages** (not every aggregation stage). Check your server/driver documentation. To assign a literal string starting with `$` inside a pipeline, wrap it with `$literal` where appropriate so MongoDB does not treat it as a field path.

### 10.1. When Not to Use an Update Pipeline

When a simple `$set` or fixed `$inc` suffices, traditional update operators are simpler, less prone to expression errors, easier to read, and potentially better optimized. Pipelines shine when new values are **expressions of existing fields**—recomputing a derived field on the same document, normalizing values, or updating conditionally across multiple fields.

Never treat a pipeline as a cross-document "transaction." If totals depend on data in another collection or in Redis/Cassandra, establish appropriate decision and consistency boundaries.

## 11. Combining Field and Array Updates Under One Business Condition

A frequent pattern is transitioning an order from `NEW` to `PACKING` while incrementing `version`, refreshing `updatedAt`, and marking all items as requiring packing:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    tenantId: "shop-a",
    status: "NEW",
    version: NumberLong(7)
  },
  {
    $set: {
      status: "PACKING",
      "items.$[].packingRequired": true
    },
    $inc: { version: NumberLong(1) },
    $currentDate: { updatedAt: true }
  }
);
~~~

If the filter fails, **none of the updates apply**. If it matches, status, array items, and version update atomically **within that document**. If `items` is not a valid array or a field has the wrong type, MongoDB can error; validation and schema migrations must keep data consistent beforehand.

Combining multiple operators in one command does not replace **business state-transition rules**. Never allow `CANCELLED -> PACKING` by weakening the filter to `_id` alone.

### 11.1. Branching on `matchedCount`

~~~java
var result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", orderId),
        Filters.eq("tenantId", tenantId),
        Filters.eq("status", "NEW"),
        Filters.eq("version", expectedVersion)
    ),
    Updates.combine(
        Updates.set("status", "PACKING"),
        Updates.set("items.$[].packingRequired", true),
        Updates.inc("version", 1L),
        Updates.currentDate("updatedAt")
    )
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Write was not acknowledged");
}
if (result.getMatchedCount() == 1L) {
    // Transition confirmed per write policy.
} else {
    // Re-read from authoritative source; classify NotFound/Conflict/Idempotent.
}
~~~

Prefer **a single conditional write** over `findOne` followed by `updateOne` keyed only on `_id`. Both can start from the same read, yet only guarding the write itself prevents concurrent races.

## 12. Java Repository: Mapping Results into Meaningful Outcomes

A clean repository exposes preconditions explicitly. Example command and outcome types:

~~~java
record ChangeStatus(
    String tenantId,
    String orderId,
    long expectedVersion,
    String nextStatus
) {}

enum WriteOutcome {
    UPDATED,
    NOT_APPLIED
}
~~~

Adapter implementation:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import java.util.Objects;

final class MongoOrderWriter {
    private final MongoCollection<Document> orders;

    MongoOrderWriter(MongoCollection<Document> orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    WriteOutcome changeStatus(ChangeStatus command) {
        Objects.requireNonNull(command);
        var filter = Filters.and(
            Filters.eq("_id", command.orderId()),
            Filters.eq("tenantId", command.tenantId()),
            Filters.eq("version", command.expectedVersion()),
            Filters.eq("status", "NEW")
        );
        var update = Updates.combine(
            Updates.set("status", command.nextStatus()),
            Updates.inc("version", 1L),
            Updates.currentDate("updatedAt")
        );

        var result = orders.updateOne(filter, update);
        if (!result.wasAcknowledged()) {
            throw new IllegalStateException("Unacknowledged update");
        }
        return result.getMatchedCount() == 1L
            ? WriteOutcome.UPDATED
            : WriteOutcome.NOT_APPLIED;
    }
}
~~~

`NOT_APPLIED` reflects **the write preconditions**, not necessarily "order missing." The service can re-read when distinguishing:

- `NotFound`: no order exists in that tenant.
- `VersionConflict`: order exists, but version moved.
- `BusinessConflict`: order status no longer permits the transition.
- `AlreadyDone`: evidence shows a command with the **same `operationId`** already committed.

Notice the adapter does not catch all MongoDB exceptions and convert them into `NOT_APPLIED`. Timeouts, connection errors, authentication errors, codec failures, and duplicate keys belong on **separate error paths**. If callers require idempotent updates, add an `operationId`/decision ledger; this snippet demonstrates OCC only.

### 12.1. Choosing the Right Method for the Return Requirement

When you only need to know whether the filter matched, use `updateOne` and check `UpdateResult`. When you need the post-update DTO directly from **the same atomic operation**, use `findOneAndUpdate(... ReturnDocument.AFTER)`. Never run a separate `findOne` afterward assuming it reflects the exact post-update state—another writer could modify the document in between.

If multiple documents must update **all-or-nothing**, evaluate MongoDB multi-document transactions (scope, limits, sessions, read/write concerns, latency, and retry rules). Neither `updateMany` nor `bulkWrite` replaces transactions.

## 13. Retries, Idempotency, and Indeterminate Write Outcomes

In distributed systems, write outcomes are not strictly "updated" or "not updated." If a client times out **after the server already applied the update**, the write may have committed; the client cannot infer non-execution just from a missing ACK.

~~~text
Java                  MongoDB
 |  $inc quantity +1      |
 | ---------------------> |
 |                        | incremented successfully
 |       ACK              |
 | <----- X network lost -|
 |
 | Timeout, resend same $inc?
 |                        | risks incrementing a second time
~~~

Separate three cases:

| Outcome | Evidence | How to Handle |
|---|---|---|
| **Confirmed update** | Acknowledged `UpdateResult`, filter matched | Return success per write policy |
| **Precondition not met** | `matchedCount=0` in a valid response | Re-read; classify NotFound/Conflict/AlreadyDone |
| **Unknown outcome** | Network timeout, lost response when server may have written | Never translate to NotFound or Rejected; reconcile by operation ID |

### 13.1. Retryable Writes Have a Bounded Scope

The MongoDB Java Driver supports **retryable writes** for eligible operations and topologies. It handles transient driver-layer failures, not every update or multi-step workflow. Specifically, a business workflow spanning:

~~~text
1. update MongoDB
2. write Redis
3. publish event
4. call payment provider
~~~

does not become idempotent merely because MongoDB driver retries are enabled. If a service generates a fresh `orderId` and retries after a timeout, the driver has no way to know both requests express the same business intent.

**Rule:** for cumulative updates like `$inc`, `$push`, or payment records, carry an immutable **`operationId`/idempotency key** across retries and persist the decision inside a uniqueness/atomicity boundary.

### 13.2. Re-Reading `version` Does Not Replace `operationId`

If `$inc` increments `version` from 7 to 8 and the client times out, a subsequent read shows version 8. That could mean:

1. Your own request succeeded.
2. Another request incremented `version`.
3. Multiple other updates moved `version` past 7.

Thus **a newer `version` does not prove your prior command committed**. Order/payment commands should record `operationId` alongside the decision record so it can be queried cleanly. Once decided, retries carrying the same `operationId` replay the stored decision instead of executing anew.

### 13.3. Never Retry Conflicts Indefinitely

An application can be designed so that:

- On `version` mismatch: **re-read**, re-check business rules, and retry at most a bounded number of times if invariants still allow.
- When `status` is already `PAID`: do not retry moving to `CANCELLED` if forbidden; return business conflict.
- When the command is confirmed via `operationId`: return the existing outcome **without writing again**.
- When MongoDB is unavailable: retry within a deadline/budget to avoid retry storms; never turn network failures into 404.
- When commit status is ambiguous: return `INDETERMINATE`/status-lookup guidance rather than falsely claiming failure.

Because the driver itself also performs retries, total latency budgets at the service and gateway layers must account for underlying attempts. Never wrap every `updateOne` in three nested retry loops.

## 14. Indexes, Performance, and Limits of the Update Model

No matter how sound the update conditions are logically, they still need an **efficient lookup path**. For example:

~~~javascript
db.orders.updateOne(
  {
    tenantId: "shop-a",
    customerId: "customer-12",
    status: "NEW"
  },
  { $set: { status: "PACKING" } }
);
~~~

If millions of documents match, `updateOne` modifies **only one matching document**—not necessarily "the specific order the user intended." To update a specific aggregate, target a **unique key** (such as `_id` or unique `(tenantId, orderId)`) alongside business predicates.

### 14.1. Indexes Aid Lookup, Not Correctness

| Case | Suitable Design | Risk If Ignored |
|---|---|---|
| Updating one order by `_id` | Default `_id` index + `tenantId` in filter for access control | Missing `tenantId` filter can modify another tenant's data |
| Lookup by `(tenantId, orderId)` | Unique compound index if logical key | Concurrent upserts can create duplicates |
| Bulk-updating orders by status/date | Index matching filter; check `explain` and matched volume | `updateMany` scans or mutates too many documents |
| Updating array items by `items.sku` | Multikey index can locate documents containing SKU | Does not make mutating **huge arrays** free |
| Updating a hot key | Optimize aggregate boundaries, cut contention, or remodel | Many requests contending on one document spike latency |
| Sharded collection | Filter supports shard-key routing for targeted writes | Queries fan out or violate topology write/upsert constraints |

Do not create indexes indiscriminately for every update field; indexes consume storage and **write-maintenance overhead**. Measure combined read/write workloads. Indexing an array creates a **multikey index**; large arrays bloat index size and cause array updates to rewrite many index entries.

In a MongoDB sharded cluster, shard targeting, unique index rules, and upsert constraints depend on server version and topology. Verify against your live setup rather than assuming an update by `_id` behaves identically across a single replica set and a sharded cluster.

### 14.2. Huge Arrays and Overly Frequent Updates

If every request appends an event into `orders.events`, document size grows steadily while every request contends on **one document**. As event volume scales, consider:

1. Moving events into a separate collection keyed by `orderId` and sequence/event ID.
2. Keeping only frequently read **aggregate state** inside the Order document.
3. Using top-N arrays/summaries purely as display caches, **never replacing the authoritative event log**.
4. Enforcing element count, byte size, and update rate limits; alerting well before approaching BSON limits.
5. Monitoring p95/p99 write latency, write conflicts, index costs, and document size.

Just because `$push` is atomic does not mean "append infinitely to one array" scales linearly with traffic.

## 15. Validation, Security, and Update Scope

MongoDB update operators are **data-modification primitives**; they do not validate client business intent on their own. An API payload like:

~~~json
{
  "field": "status",
  "value": "PAID"
}
~~~

must never be blindly passed to `Updates.set(field, value)`. If clients choose arbitrary field names, they can attempt to modify `tenantId`, `version`, admin flags, or server-computed monetary totals.

### 15.1. Field Allowlists and PATCH Semantics

The service layer should:

- **Authenticate the actor and tenant**, taking tenant from trusted context.
- Allow updating only published fields; reject unknown fields.
- Separate **omitted fields** from **set to null** and **unset/remove**.
- Validate types, value ranges, string lengths, UUID formats, `Decimal128`, scale, enums, and array bounds.
- Enforce invariants in **atomic filter + update**, not solely on a prior read snapshot.
- Prevent clients from setting `version` directly; the server increments `version` per rules.
- Apply defined server/client policies for audit fields like `updatedAt` so users cannot spoof them.

### 15.2. Collection-Level Schema Validation

MongoDB supports collection validators, including `$jsonSchema` type and shape constraints within supported feature bounds. Validators reject malformed updates at storage time, yet **cannot replace** authorization checks or multi-document invariants.

Illustrative partial schema:

~~~javascript
db.runCommand({
  collMod: "orders",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tenantId", "status", "version"],
      properties: {
        tenantId: { bsonType: "string" },
        status: { enum: ["NEW", "PACKING", "PAID", "CANCELLED"] },
        version: { bsonType: "long" },
        items: { bsonType: "array" }
      }
    }
  }
});
~~~

This snippet is for **learning environments** and assumes the collection exists; never run it straight on production without auditing legacy data, validator impact, and schema-change permissions. Specifying `long` requires `version` to be BSON Int64; if older records store Int32, validation can surface incompatibilities needing migration.

Validators check shape—they do not enforce that `PAID -> CANCELLED` is illegal. State transitions must be enforced in service logic and/or conditional update filters.

## 16. Error Handling and API Outcomes

An `updateOne` call can end in several ways:

| Situation | Signal | Recommended Handling |
|---|---|---|
| Matched and modified | `matchedCount=1` and `modifiedCount=1` (acknowledged) | Return updated result |
| Matched with no content change | `matchedCount=1`, `modifiedCount=0` | Likely no-op/idempotent set; do not equate with NotFound |
| Filter did not match | `matchedCount=0` | Re-read to classify NotFound/VersionConflict/BusinessConflict |
| Upsert inserted | `upsertedId != null` | Return created status when contract permits |
| Unique index violated | Duplicate key exception | Reconcile by ID/`operationId`; do not treat all duplicates as success |
| Wrong type, bad array path, validator rejection | MongoDB exception | Return data/schema or bad-request error; never blindly retry |
| Timeout/disconnect after sending write | Exception/missing reliable ACK | Reconcile outcome via idempotency/operation ID |
| Write concern unmet | Write concern error/exception | Do not declare durable success; verify per contract |
| Insufficient privileges | AuthN/AuthZ error | Fail and fix permissions; never auto-retry |

HTTP responses depend on API design:

- `200 OK` or `204 No Content` when the update is confirmed and no body is required.
- `404 Not Found` when **verified** that the document does not exist or is outside the caller's tenant scope; never return 404 for MongoDB timeouts.
- `409 Conflict` for business conflicts; `412 Precondition Failed` fits HTTP `If-Match`/ETag OCC workflows.
- `400 Bad Request` or appropriate validation error for invalid types/ranges.
- `503 Service Unavailable` or 5xx for infrastructure errors; on ambiguous write outcomes, provide operation-ID lookup rather than guessing success or failure.

An `UpdateResult` reflects only the **database operation**; it does not mean emails were sent, Redis caches refreshed, or Cassandra/Neo4j projections updated. Those require outbox/event pipelines and idempotent consumers.

## 17. Testing Field, Array, and Concurrency Updates

A trustworthy test suite runs against a **real MongoDB server and configured Java driver**, not merely mocking `UpdateResult`. Essential scenarios:

| Test Case | Data / Conditions | Correct Outcome |
|---|---|---|
| `$set` nested path | `shipping` has both city and addressLine | Only city changes; addressLine stays intact |
| `$set` whole object | Assign `shipping = {city}` | Sibling subfields outside new object vanish; test confirms intent |
| `$unset` vs. null | Coupon present/absent | `containsKey` distinguishes explicit `null` from missing |
| `$inc` on number | Int64 `version` | Increments once, preserves expected numeric type |
| `$inc` on null/String | Mistyped field | Fails or blocked by validation; never silently produces bad output |
| `$push` | Existing tag | Duplicate can appear |
| `$addToSet` | Existing tag | No duplicate added; existing historical duplicates untouched |
| `$pull` | Two elements with same SKU | Removes **all** matching elements if intended |
| `$elemMatch` + `$` | Multiple items with different quantities | Decrements only the item with matching SKU and enough quantity |
| `$[]` | Array with multiple items | Every element updated |
| `$[identifier]` | Items A and B in same document | Only elements matching `arrayFilters` modified |
| Unmatched `arrayFilters` | Document exists, no matching array element | `matchedCount` is not mistaken for updated element count |
| Concurrent `upsert` | Two writers create same logical key | Unique index blocks duplicates; exceptions classified properly |
| Concurrent OCC | Two writers both submit version 7 | Only one conditional update wins; loser does not overwrite |
| Unguarded read–modify–write | Two writers write from stale reads | Test demonstrates lost update hazard |
| Post-timeout write | Cut ACK after DB may have written | Idempotency prevents double `$inc`/`$push` |
| Validator and unknown keys | Invalid schema or non-allowlisted field name | Cleanly rejected |
| Secondary read | Read preference allows lag | Never assumes new updates are immediately visible |

### 17.1. Testing Two Threads Competing for One Version

Illustrative Java pseudocode launching two threads targeting `expectedVersion=7`:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

// Before test: seed order-91 with status=NEW, version=7L.
CountDownLatch start = new CountDownLatch(1);
ExecutorService executor = Executors.newFixedThreadPool(2);

Callable<Long> attempt = () -> {
    start.await();
    return orders.updateOne(
        Filters.and(
            Filters.eq("_id", "order-91"),
            Filters.eq("status", "NEW"),
            Filters.eq("version", 7L)),
        Updates.combine(
            Updates.set("status", "PAID"),
            Updates.inc("version", 1L))
    ).getMatchedCount();
};

try {
    Future<Long> first = executor.submit(attempt);
    Future<Long> second = executor.submit(attempt);
    start.countDown();

    long successfulUpdates = first.get() + second.get();
    if (successfulUpdates != 1L) {
        throw new AssertionError("Expected exactly one CAS winner");
    }
} finally {
    executor.shutdown();
}
~~~

With proper initial state, only one thread matches `version=7` and `status=NEW`; the other sees the changed state. This test **does not simulate** replica failovers, ambiguous commits, or external side effects. Verify those with integration/fault-injection tests on replica sets/sharded clusters, timeouts, and idempotency flows.

### 17.2. Assertions Should Verify Stored Data, Not Just Command Counts

After each test, re-read the document and assert:

- `status` moved only through legal transitions, `version` incremented properly, and valid updates were not lost.
- `items` has exact element counts and SKUs, with no `null` gaps from misused `$unset` and no unintended mass deletions.
- Totals remain `Decimal128`/integer minor units with exact scale—never downgraded to `Double`.
- Other tenants' records remain untouched, and audit fields were not overwritten by clients.
- Replaying the command under the idempotency contract creates no duplicate events, payments, or array elements.
- For upserts, the unique index actually exists on the collection and two concurrent writers produce no duplicates.

## 18. Practice Exercise: Order Management API

Design three Java endpoints backed by MongoDB as the order source of truth:

~~~text
PATCH  /orders/{id}/shipping
POST   /orders/{id}/items/{sku}/increase
POST   /orders/{id}/confirm
~~~

Business rules: within one `tenantId`, only one order exists per ID; only `NEW` orders can edit cart items; confirming to `PAID` requires valid totals and line items; all critical updates must prevent lost updates and avoid duplicating effects on retry.

**Requirements:**

1. Create a sample document with `version = 7L`, three `shipping` fields, `tags`, two `items`, and `Decimal128` `total`. Compare `$set: {"shipping.city": ...}` vs. `$set: {shipping: {...}}`.
2. Write `updateOne` filtering `_id`/`tenantId`/`status=NEW`/`version=7` to update the address and increment version in one call; explain `matchedCount=0` vs. `modifiedCount=0`.
3. Use `$push`, `$addToSet`, and `$pull` to add/remove tags; test with an array containing pre-existing duplicate tags and state what each operator does.
4. Use `$elemMatch` with `items.$.quantity` to decrement an item if enough quantity remains; test with two items of differing quantities to prove the guard binds to the right element.
5. Use `$[item]` and `arrayFilters` to flag items whose `sku` is in a target list. Test when zero items match and explain why `matchedCount` differs from `modifiedCount`.
6. Create inventory via `upsert` and `$setOnInsert` backed by a unique index on `(tenantId, sku)`; test two concurrent upserts and handle duplicate keys against stored records.
7. Write a pipeline update computing a new `total` from the previous total without passing through `double`. Verify BSON type and scale after round-trip.
8. Design the confirm API with `operationId`, comparing OCC versions, classifying `Committed`/`Conflict`/`Indeterminate` on lost ACKs, and keeping email sending out of retryable loops.
9. Run two concurrent threads updating version 7; verify exactly one winner and confirm other tenants remain unchanged.
10. Measure latency and examined keys/documents for conditional updates on a large collection; explain when `items` should move to a separate collection.

A strong solution does more than execute one update command—it proves **the right document**, **the right array element**, **the right conditions at write time**, and **safe behavior under conflicts and lost responses**.

## 19. Rules to Remember

To update safely in MongoDB, first identify the **data unit and business invariants**, then pick the **matching operator**: `$set`/`$unset` for fields, `$inc` for conditional numeric changes, `$push`/`$addToSet`/`$pull` for arrays, `$`/`$[]`/`$[identifier]` for array elements, and `$setOnInsert` for upsert creation.

For concurrent updates, **embed preconditions inside the write's filter**, typically combining identifier, tenant, status, and version. Re-read when filters fail to distinguish `NotFound` from `Conflict`; never turn timeouts into `NotFound`, and never replay non-idempotent updates without safety proof.

In Java applications pairing MongoDB with Redis, Cassandra, and Neo4j, an atomic single-document update confirms changes **only within that MongoDB document**. Cache, read-model, and graph synchronization require dedicated event/outbox and idempotency mechanisms; when updates span multiple documents or stores, evaluate transactions or recoverable workflows. **A well-designed update does more than change a value—it preserves data integrity under concurrency and distributed failures.**

### Official References for Version-Specific Syntax

- [MongoDB — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/): atomicity boundaries and concurrency behavior.
- [MongoDB — Update Operators](https://www.mongodb.com/docs/manual/reference/operator/update/): field/array operators and update behavior.
- [MongoDB — Positional Operator `$`](https://www.mongodb.com/docs/manual/reference/operator/update/positional/): first element matching the query.
- [MongoDB — Filtered Positional Operator `$[identifier]`](https://www.mongodb.com/docs/manual/reference/operator/update/positional-filtered/): `arrayFilters` and restrictions.
- [MongoDB Java Sync Driver — Updates Builders](https://www.mongodb.com/docs/drivers/java/sync/current/builders/updates/): `Filters`/`Updates` usage in Java.
