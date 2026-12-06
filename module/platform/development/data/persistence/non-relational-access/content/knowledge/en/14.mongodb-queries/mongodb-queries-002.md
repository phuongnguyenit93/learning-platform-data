# Querying Nested Fields and Array Elements

## 1. Goal: Finding the Right Data in Structured Documents

MongoDB stores data as BSON documents. An order can contain a nested document for the shipping address, an `items` list for individual product lines, and a `tags` array for attributes. In Java, finding orders by `tenantId` or `status` is straightforward; the error-prone part is **querying a field inside a nested document or specifying conditions that must hold on the same array element**.

Business example: "Find orders for store `shop-vn` that have at least **one order line** with SKU `BOOK-02` and quantity 3 or more." If you write two conditions with dot notation without understanding how MongoDB handles arrays, the query can return **wrong orders**, because the SKU and the quantity reside in two different line items.

This lesson belongs to the **MongoDB Queries** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module: practicing how Java applications access NoSQL stores through drivers and make design choices around queries, indexes, consistency, and error handling. The focus here is **dot notation, array query operators, `$elemMatch`, projections, aggregation, and multikey indexes** in MongoDB; Redis, Cassandra, and Neo4j serve only as comparative context, not as substitute syntax for MongoDB.

After this lesson, you will be able to:

1. Write queries against nested fields and explain accurately how matching behaves when arrays are encountered.
2. Distinguish **conditions across any elements** from **multiple conditions on the same element**.
3. Use `$elemMatch`, `$in`, `$all`, `$size`, `$exists`, and related operators without inadvertently altering business meaning.
4. Return needed fields via projections and return only matching array elements when genuinely required.
5. Write the corresponding queries using the MongoDB Java synchronous driver with BSON filters, projections, and indexes.
6. Design and inspect multikey indexes, analyze `explain("executionStats")`, paginate, and test edge-case documents.

## 2. Sample Data and Mapping Rules

An `orders` collection contains documents as follows (using MongoDB Shell; `ISODate` is a Date-typed value, not a plain string):

```javascript
db.orders.insertMany([
  {
    _id: "ORD-1001",
    tenantId: "shop-vn",
    status: "PAID",
    customer: {
      id: "CUS-01",
      profile: { tier: "gold" }
    },
    shipping: {
      address: { city: "Hồ Chí Minh", district: "Quận 1" }
    },
    tags: ["express", "gift"],
    items: [
      {
        sku: "BOOK-02", quantity: 1, unitPrice: 40000,
        attributes: { color: "red" }
      },
      {
        sku: "PEN-01", quantity: 5, unitPrice: 12000,
        attributes: { color: "blue" }
      }
    ],
    createdAt: ISODate("2026-11-20T08:00:00Z")
  },
  {
    _id: "ORD-1002",
    tenantId: "shop-vn",
    status: "PAID",
    customer: { id: "CUS-02", profile: { tier: "silver" } },
    shipping: {
      address: { city: "Hà Nội", district: "Ba Đình" }
    },
    tags: ["gift"],
    items: [
      {
        sku: "BOOK-02", quantity: 4, unitPrice: 40000,
        attributes: { color: "green" }
      }
    ],
    createdAt: ISODate("2026-11-20T09:00:00Z")
  },
  {
    _id: "ORD-1003",
    tenantId: "shop-vn",
    status: "CREATED",
    shipping: {
      address: { city: "Hồ Chí Minh" }
    },
    tags: [],
    items: [
      { sku: "BOOK-02", quantity: 2 },
      { sku: "BOOK-02", quantity: 2 }
    ],
    createdAt: ISODate("2026-11-20T10:00:00Z")
  },
  {
    _id: "ORD-1004",
    tenantId: "other-shop",
    status: "PAID",
    shipping: { address: { city: "Hà Nội" } },
    tags: ["express"],
    items: [
      { sku: "BOOK-02", quantity: 8 }
    ],
    createdAt: ISODate("2026-11-20T11:00:00Z")
  }
]);
```

Documents are not required to have the exact same fields. `ORD-1003` has no `customer`; `items` is an array of documents, and `tags` is an array of scalars. Missing fields are a case to test for, not something to assume is a driver bug.

To compare query results, you can run:

```javascript
db.orders.find(
  { tenantId: "shop-vn" },
  { _id: 1, "shipping.address.city": 1, "items.sku": 1 }
);
```

This projection only selects fields; it **does not require every element in `items` to satisfy a filter**. We will clearly distinguish **filtering documents** from **filtering returned array elements**.

### 2.1. Value Types in BSON

MongoDB distinguishes BSON types—for example, the string `"4"` differs from the number `4`, a `Date` value differs from an ISO string, and an `ObjectId` differs from the string representation of an ObjectId. Queries from Java should pass the exact BSON type of the stored data:

- `new Date(...)` or a configured codec if the field is a BSON Date.
- Quantities should be stored and compared using a consistent numeric type.
- IDs must use the exact chosen `String`, `ObjectId`, or UUID mapping.
- Date/timezone fields need a convention for converting from Java `Instant`.
- Do not assume a missing path and a `null` path are completely equivalent.

Inconsistent data types make query results and index usage unpredictable, even when the syntax looks right.

## 3. Dot Notation: Traversing Nested Documents by Path

When a document has the field:

```javascript
{
  shipping: {
    address: {
      city: "Hồ Chí Minh",
      district: "Quận 1"
    }
  }
}
```

the right query on the nested field is:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  "shipping.address.city": "Hồ Chí Minh"
});
```

On the sample dataset, this returns `ORD-1001` and `ORD-1003`. The dot `.` navigates into nested levels; field names containing dots must be quoted in JavaScript object literals.

### 3.1. Matching Subfields vs. Matching an Entire Embedded Document

The following asks for `shipping.address` to have a document matching the specified value:

```javascript
db.orders.find({
  "shipping.address": {
    city: "Hồ Chí Minh",
    district: "Quận 1"
  }
});
```

With direct equality on an embedded document, **shape and field order** of the document can affect matching; extra fields, missing fields, or different field ordering can prevent a match. Therefore, if business logic only requires conditions on two subfields, a clearer approach is:

```javascript
db.orders.find({
  "shipping.address.city": "Hồ Chí Minh",
  "shipping.address.district": "Quận 1"
});
```

The `shipping.address` object can still contain other fields like `postalCode` and the query will still match. However, if the values reside inside **an array of embedded documents** rather than a single document, multiple dot-notation conditions follow different rules; the next section covers this.

### 3.2. Combining Comparison and Logical Operators

Find paid orders shipping to Hà Nội created after a given timestamp:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  status: "PAID",
  "shipping.address.city": "Hà Nội",
  createdAt: { $gte: ISODate("2026-11-20T00:00:00Z") }
});
```

Top-level conditions in a query object imply AND by default. If you want an OR condition, use `$or` with individual branches:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  $or: [
    { "shipping.address.city": "Hà Nội" },
    { "shipping.address.city": "Hồ Chí Minh" }
  ]
});
```

Even with a good index, authorization conditions like `tenantId` or an owner key must be kept in **every executable query branch**. Never treat filters arriving from an HTTP request as trustworthy without verifying against the authenticated principal.

## 4. Dot Notation on Arrays: A Single Condition Can Match Any Element

`items` is not a single document but an **array of documents**:

```javascript
items: [
  { sku: "BOOK-02", quantity: 1 },
  { sku: "PEN-01", quantity: 5 }
]
```

MongoDB allows:

```javascript
db.orders.find({
  "items.sku": "BOOK-02"
});
```

This condition matches a document if **at least one qualifying element** in the `items` array has the subfield `sku = "BOOK-02"`. In the sample dataset, all four orders have a `BOOK-02` line; to restrict by tenant, add `tenantId: "shop-vn"`.

Similarly:

```javascript
db.orders.find({
  "items.quantity": { $gte: 3 }
});
```

An order matches if at least one array element has `quantity >= 3`. In the sample dataset, `ORD-1001`, `ORD-1002`, and `ORD-1004` match.

### 4.1. The Major Pitfall: Two Conditions Can Match Two Different Elements

Consider the query:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  "items.sku": "BOOK-02",
  "items.quantity": { $gte: 3 }
});
```

It looks like it is asking "which orders have BOOK-02 with quantity at least 3?" But that is **not the guaranteed meaning**. MongoDB can match:

- Any element with `sku = "BOOK-02"`.
- A **different** element with `quantity >= 3`.

In `ORD-1001`, `BOOK-02` has quantity 1, while `PEN-01` has quantity 5. The query above **still matches ORD-1001**. It also matches `ORD-1002` because BOOK-02 has quantity 4. Meanwhile, the business requirement only wants `ORD-1002`.

This is the fundamental difference between:

> "There exists an element satisfying A, and there exists an element satisfying B"  
> versus  
> "There exists **the same element** satisfying both A and B".

Mistakenly turning one per-element condition into two independent conditions can cause the application to make wrong decisions on inventory, discounts, shipping fees, or order audits.

## 5. `$elemMatch`: Binding Conditions to the Same Array Element

Use `$elemMatch` when at least one array element must satisfy **a set of conditions simultaneously**:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 }
    }
  }
});
```

On the sample data, only `ORD-1002` matches. MongoDB requires the existence of a single element in `items` where both `sku` and `quantity` hold.

### 5.1. Comparison Table on Sample Data

| Order | Relevant `items` contents | Independent dot notation | Same-element `$elemMatch` |
| --- | --- | --- | --- |
| `ORD-1001` | BOOK-02 ×1, PEN-01 ×5 | Matches | **Does not match** |
| `ORD-1002` | BOOK-02 ×4 | Matches | Matches |
| `ORD-1003` | BOOK-02 ×2, BOOK-02 ×2 | Does not match | Does not match |
| `ORD-1004` | BOOK-02 ×8 | Matches (different tenant) | Matches if tenant filter omitted |

The table uses the condition SKU BOOK-02, quantity 3 or more. `ORD-1003` has **two** BOOK-02 lines of 2 each; `elemMatch` does not **sum** them to 4. If business rules require total quantity per SKU, use aggregation or maintain a precomputed total field with proper update rules; do not use `$elemMatch` for summation.

### 5.2. One Condition or Multiple Conditions?

For a single condition:

```javascript
db.orders.find({ "items.sku": "BOOK-02" });
```

it may suffice to check whether an array element with that SKU exists. But when requiring **SKU, quantity, price, color, or other attributes on the same line** simultaneously, group them all into one `$elemMatch`:

```javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 },
      "attributes.color": "green"
    }
  }
});
```

`attributes.color` is a nested field **inside each element** of `items`. `ORD-1002` satisfies these conditions.

Using `$elemMatch` does not automatically cause the projection output to contain only the matching element; `$elemMatch` in the **filter** determines which documents are selected. To filter returned array contents as well, see the projection and aggregation sections below.

### 5.3. Two Separate `$elemMatch` Clauses Can Still Match Two Different Elements

```javascript
db.orders.find({
  $and: [
    { items: { $elemMatch: { sku: "BOOK-02" } } },
    { items: { $elemMatch: { quantity: { $gte: 5 } } } }
  ]
});
```

Here each `$elemMatch` can be satisfied by a **different element**. To require both SKU and quantity on the same order line, you must use **a single** `$elemMatch` containing both conditions.

### 5.4. Scalar Arrays Also Support `$elemMatch`

For example, a document stores `scores: [65, 82, 94]`. Business logic requires **a score** within `[80, 90)`:

```javascript
db.assessments.find({
  scores: {
    $elemMatch: { $gte: 80, $lt: 90 }
  }
});
```

If you write:

```javascript
db.assessments.find({
  scores: { $gte: 80, $lt: 90 }
});
```

the conditions on the array can be satisfied by different elements; an array like `[70, 95]` can satisfy both bounds overall without having any element inside the requested interval. `$elemMatch` expresses "the same score".

Note: `$elemMatch` requires the matched field to be an **array**. If the schema sometimes stores `scores` as a single scalar number, dot/range queries can behave differently from `$elemMatch` queries; type-inconsistent data should be audited or migrated first.

## 6. Common Array Operators

### 6.1. Matching a Value Inside an Array

```javascript
db.orders.find({
  tenantId: "shop-vn",
  tags: "express"
});
```

This matches documents if `tags` is an array containing the element `"express"`; in the sample, `ORD-1001`. For a scalar field with the same value, equality also matches. If you need to ensure the field is an array, add an appropriate schema/type check.

### 6.2. `$in`: Contains at Least One Value from an Allowed Set

```javascript
db.orders.find({
  tags: { $in: ["express", "fragile"] }
});
```

Matches if the field matches one of the specified values; when the field is an array, it matches if at least one element matches. `$in` does not require **all** values in the list to be present.

With hundreds or thousands of values in `$in`, query cost and index plans can change markedly. Bound inputs, use suitable indexes, and measure performance; never stuff unbounded SKUs from an HTTP request into a single query.

### 6.3. `$all`: Contains All Given Values

```javascript
db.orders.find({
  tags: { $all: ["express", "gift"] }
});
```

This requires the array to contain both tags, in any order; `ORD-1001` matches. `$all` does not mean the array contains *only* those two values; other tags may still be present.

For **arrays of embedded documents**, be careful: using `$all` with multiple `$elemMatch` conditions can express that there exist **elements** meeting each condition separately; it does not automatically prove all conditions sit on **one** element. Structure the query strictly according to the business requirement.

### 6.4. Exact Array Match vs. Membership

```javascript
db.orders.find({
  tags: ["express", "gift"]
});
```

Equality against an array value usually requires matching the full array structure, including element order. It is completely different from `tags: "express"` (membership test) and `tags: { $all: ["express", "gift"] }` (checks both tags are present without forbidding extras).

Do not use whole-array equality when the user only wants to filter by one tag.

### 6.5. `$size`: Exact Array Length

```javascript
db.orders.find({
  items: { $size: 2 }
});
```

In the sample data, `ORD-1001` and `ORD-1003` have 2 elements. This is the **number of order lines**, not the total product quantity. `$size` takes a specific integer value; it does not directly support range conditions like `$gte: 2` in the usual way.

MongoDB cannot use an index to optimize **the `$size` condition** the way it optimizes simple equality/range predicates on stored values. If business logic frequently filters "orders with at least 10 lines", you can maintain an `itemCount` field and index it, provided `itemCount` is updated together with `items` under an appropriate atomic boundary to avoid drift.

### 6.6. Element at a Specific Position

```javascript
db.orders.find({ "items.0.sku": "BOOK-02" });
```

The path `items.0.sku` only inspects the first element. `ORD-1001`, `ORD-1002`, `ORD-1003`, and `ORD-1004` all have BOOK-02 as their first element. However, position-based queries are only valid if **array order carries business meaning** and is preserved across inserts, deletes, and sorts. For typical order lines, look up by line SKU/ID, not by fixed array index.

## 7. Missing Fields, `null`, Empty Arrays, and Wrong Types

MongoDB documents can omit `shipping.address.city`, have `city: null`, or store the wrong type. These cases can produce very different results.

| Filter | Common meaning | Caveat |
| --- | --- | --- |
| `{ "shipping.address.city": { $exists: true } }` | Path exists | May exist with value `null` |
| `{ "shipping.address.city": { $exists: false } }` | Path does not exist | Not synonymous with value `null` |
| `{ "shipping.address.city": null }` | Matches `null` or missing path under MongoDB equality semantics | Insufficient to distinguish the two cases |
| `{ "shipping.address.city": { $ne: null } }` | Checks non-`null` value under MongoDB semantics | Does not replace concrete schema/type validation |
| `{ items: [] }` | Array equals empty array | Different from a missing `items` field |
| `{ items: { $size: 0 } }` | Field holds a length-0 array | Does not match a simply missing field |
| `{ items: { $type: "array" } }` | Checks property has array type under `$type` semantics | Does not guarantee inner elements follow schema |

Example finding documents where the city path is stored:

```javascript
db.orders.find({
  "shipping.address.city": { $exists: true }
});
```

To distinguish `null` from an absent path, design the appropriate condition or normalize the schema, and test against sample data containing **missing fields, null fields, empty arrays, null elements, and mixed types**.

Additional note on negation: `$ne` and `$nin` can also match documents **missing the field** according to the semantics of these operators. A query for "does not have tag express" may include documents without `tags`; if business logic requires `tags` to be present, check that condition separately. For filters critical to access control or money, test edge cases before shipping to production.

## 8. Projection: Filtering Documents Does Not Mean Filtering Returned Array Elements

Suppose a filter selects documents containing at least one BOOK-02 with quantity at least 3:

```javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 }
    }
  }
});
```

The result consists of matching **documents**. Without a projection, `items` may be returned with **all order lines**, not just the line that met the condition. This is the difference between **filtering the document set** and **transforming document contents in the response**.

### 8.1. Selecting Only Needed Fields

```javascript
db.orders.find(
  { tenantId: "shop-vn" },
  {
    _id: 1,
    status: 1,
    "shipping.address.city": 1,
    "items.sku": 1,
    "items.quantity": 1
  }
);
```

Projection shrinks payloads for large documents, but `"items.sku": 1` and `"items.quantity": 1` **are not a command to remove non-matching array elements**. They select those fields from every element in the array per projection rules.

If documents contain many order lines, ordinary projections can still transfer more data than needed. When an API specifically wants to return one or all matching lines, use an appropriate projection or aggregation.

### 8.2. `$elemMatch` in Projection: One Matching Element

```javascript
db.orders.find(
  {
    tenantId: "shop-vn",
    items: { $elemMatch: { sku: "BOOK-02", quantity: { $gte: 3 } } }
  },
  {
    _id: 1,
    items: { $elemMatch: { sku: "BOOK-02", quantity: { $gte: 3 } } }
  }
);
```

`$elemMatch` used in the **projection position** returns only **the first matching element** of the array field, per projection operator behavior. If multiple lines share the same SKU and satisfy the condition, the query above does **not** return all of them.

Also distinguish this from the positional `"$"` operator in projections or updates: its notation and applicability rules have specific limitations. Do not casually use the positional operator with complex multi-array conditions without verifying actual output.

### 8.3. `$slice` in Projection: Position, Not Condition

```javascript
db.orders.find(
  { tenantId: "shop-vn" },
  { items: { $slice: 2 }, status: 1 }
);
```

`$slice` projection returns a number of elements by leading/trailing position or window; it does not pick "every element with SKU BOOK-02". It fits UI previews of a few initial lines, not value-filtering queries.

## 9. Aggregation: Picking All Matching Elements, Summing, and Grouping

When the requirement is "return all BOOK-02 lines meeting the condition" or "total BOOK-02 quantity in the order", an aggregation pipeline can be used.

### 9.1. `$filter` Retains Multiple Array Elements

```javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "shop-vn",
      items: {
        $elemMatch: { sku: "BOOK-02", quantity: { $gte: 2 } }
      }
    }
  },
  {
    $project: {
      _id: 1,
      matchingItems: {
        $filter: {
          input: "$items",
          as: "line",
          cond: {
            $and: [
              { $eq: ["$$line.sku", "BOOK-02"] },
              { $gte: ["$$line.quantity", 2] }
            ]
          }
        }
      }
    }
  }
]);
```

The output will include only the matching lines in `matchingItems` for each selected document. For `ORD-1003`, **both** BOOK-02 lines of quantity 2 appear; for `ORD-1002`, one line of quantity 4. `ORD-1001` does not pass `$match` because its BOOK-02 line has quantity 1.

In this example, `$match` before `$project` limits how many documents need processing and can use an index depending on design. `$filter` inside an aggregation projection is an array transformation expression evaluated **after fetching the document**, not a new automatic index. If the schema contains documents where `items` is not an array, `$filter` can error; validate types or establish a fallback policy. When `items` is missing/null, `$filter` behaves differently from a valid empty array.

### 9.2. `$unwind` to Turn Each Element into a Pipeline Record

```javascript
db.orders.aggregate([
  { $match: { tenantId: "shop-vn" } },
  { $unwind: "$items" },
  {
    $match: {
      "items.sku": "BOOK-02",
      "items.quantity": { $gte: 2 }
    }
  },
  {
    $project: {
      _id: 1,
      sku: "$items.sku",
      quantity: "$items.quantity"
    }
  }
]);
```

After `$unwind`, each pipeline document represents **one `items` element**. The two dot-notation conditions on `items.sku` and `items.quantity` now apply to the same **unwound line**. One order can appear **multiple times** if multiple elements match.

By default, `$unwind` drops documents with empty arrays, missing fields, or null according to its configured handling; `preserveNullAndEmptyArrays` controls retaining such documents if needed. Clearly define whether the API's result unit is an **order** or an **order line**.

### 9.3. Summing Quantities with `$group`

```javascript
db.orders.aggregate([
  { $match: { tenantId: "shop-vn" } },
  { $unwind: "$items" },
  { $match: { "items.sku": "BOOK-02" } },
  {
    $group: {
      _id: "$_id",
      bookQuantity: { $sum: "$items.quantity" }
    }
  },
  { $match: { bookQuantity: { $gte: 3 } } }
]);
```

Now `ORD-1003` **is selected** because it has two BOOK-02 lines of quantity 2, summing to 4. This is a **different business rule** from an `$elemMatch` requiring a single line to reach 3.

Ensure `quantity` is a valid positive number with a consistent numeric type; if data has defects like the string `"2"` or missing quantities, summed results may deviate from expectations. Enforcing validation at the write boundary makes aggregation queries more reliable.

### 9.4. Choosing `$filter` or `$unwind`?

| Need | Recommendation |
| --- | --- |
| Filter **documents** that have at least one matching line | `$elemMatch` in filter |
| Return only the first matching element | `$elemMatch` in projection |
| Return **all** matching elements within each document | `$filter` in aggregation |
| Process each element as a pipeline row | `$unwind` |
| Sum / group by SKU or order | `$unwind` + `$group`, or equivalent aggregation expression |
| View only the first few elements | `$slice` projection |
| Check only that an array has all tags | `$all` |
| Check whether a scalar/single value is in an array | Equality or `$in` |

Do not pick aggregation merely because the query "looks more modern". First determine the **desired result unit** and the **cost suited to the query**.


## 10. Writing Queries with the MongoDB Java Driver

Java applications should build filters using the MongoDB driver's **BSON builder API** instead of concatenating JSON strings from user input. This passes proper data types, reduces quoting errors, and clarifies query semantics.

The following examples use the **MongoDB synchronous Java driver** API in packages `com.mongodb.client` and `com.mongodb.client.model`. Assume `tenantId` comes from the authenticated user context, rather than trusting an arbitrary client-supplied parameter.

### 10.1. Querying Nested Fields and Document Arrays

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.ArrayList;
import java.util.List;

final class OrderQueryAdapter {
    private final MongoCollection<Document> orders;

    OrderQueryAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> findOrdersShippingToCity(
        String tenantId, String city, int size
    ) {
        int limit = pageSize(size);

        Bson filter = Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("shipping.address.city", city)
        );

        return orders.find(filter)
            .projection(Projections.fields(
                Projections.include(
                    "_id", "status", "shipping.address.city", "createdAt"
                )
            ))
            .sort(Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.descending("_id")
            ))
            .limit(limit)
            .into(new ArrayList<>());
    }

    List<Document> findWithMatchingLine(
        String tenantId, String sku, int minQuantity, int size
    ) {
        int limit = pageSize(size);

        Bson sameLine = Filters.elemMatch(
            "items",
            Filters.and(
                Filters.eq("sku", sku),
                Filters.gte("quantity", minQuantity)
            )
        );

        Bson filter = Filters.and(
            Filters.eq("tenantId", tenantId),
            sameLine
        );

        return orders.find(filter)
            .projection(Projections.fields(
                Projections.include(
                    "_id", "status", "items.sku",
                    "items.quantity", "createdAt"
                )
            ))
            .sort(Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.descending("_id")
            ))
            .limit(limit)
            .into(new ArrayList<>());
    }

    private static int pageSize(int requested) {
        if (requested < 1 || requested > 100) {
            throw new IllegalArgumentException(
                "page size must be from 1 to 100"
            );
        }
        return requested;
    }
}
```

Key points to note:

- `Filters.eq("shipping.address.city", city)` uses dot notation rather than constructing an embedded document for whole-object equality.
- `Filters.elemMatch("items", ...)` specifies that **the same element** must meet both the SKU and quantity criteria.
- The outer `Filters.and(...)` ensures both tenant and array-element conditions match.
- `Projections.include("items.sku", "items.quantity")` **does not remove non-matching order lines**; it only selects fields on every returned element.
- `limit` is applied at the database, avoiding loading thousands of documents and slicing the list in Java.
- The sort includes `createdAt` and `_id` to provide deterministic tie-breaking when timestamps collide, assuming schema-consistent types and values.
- The example omits cursors, timeouts, error mapping, specific authorization checks, and `null`/bad-type handling. Those must be added for a production adapter.

### 10.2. Java Using `$in`, `$all`, `$size`, and `$exists`

Corresponding builders:

```java
import static com.mongodb.client.model.Filters.*;

Bson anyAllowedTag =
    in("tags", "express", "fragile");

Bson bothTags =
    all("tags", "express", "gift");

Bson exactlyTwoLines =
    size("items", 2);

Bson hasShippingCity =
    exists("shipping.address.city", true);

Bson query = and(
    eq("tenantId", "shop-vn"),
    bothTags,
    hasShippingCity
);
```

The filter above illustrates how to build a `Bson` object; to execute the query, pass `query` to `orders.find(query)`. Using builder methods makes code easier to test and less risky than manually assembling JSON strings, though it **does not replace business and access-control checks**.

### 10.3. Creating Clients and Resources with Proper Lifecycle

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

final class OrderQueryBootstrap {
    static void runExample(String uri) {
        // uri comes from trusted configuration/secret management.
        try (MongoClient client = MongoClients.create(uri)) {
            MongoCollection<Document> collection =
                client.getDatabase("commerce")
                    .getCollection("orders");

            OrderQueryAdapter adapter =
                new OrderQueryAdapter(collection);

            var matches = adapter.findWithMatchingLine(
                "shop-vn", "BOOK-02", 3, 20
            );

            matches.forEach(doc ->
                System.out.println(doc.getString("_id")));
        }
    }
}
```

This example demonstrates a short-lived program. In a long-running web service, `MongoClient` should typically be managed at the application level and **reused** across requests rather than opening and closing a client per HTTP call. The driver manages the connection pool and monitors topology; creating new clients too frequently wastes resources and adds latency.

In integration tests, use dedicated test URIs and data. Never embed passwords or connection strings with secrets into committed code or configuration.

### 10.4. Distinguishing Document-Returning Queries from Line-Returning Queries

When an API truly needs **individual matching order lines**, the Java port should express that explicitly:

```java
record MatchingOrderLine(
    String orderId,
    String sku,
    int quantity
) {}

interface OrderLineSearch {
    List<MatchingOrderLine> findMatchingLines(
        String authenticatedTenantId,
        String sku,
        int minimumQuantity,
        int limit
    );
}
```

The adapter can use a `$match` + `$unwind` + `$match` + `$project` pipeline via `Aggregates` or `Document`. Do not pretend `findWithMatchingLine()` returns a single line item just because its filter uses `$elemMatch`; it still returns **order documents**.

## 11. Multikey Indexes: Indexing Paths That Traverse Arrays

MongoDB uses a **multikey index** when an index covers a field holding array values in documents. The index helps the system locate documents containing matching elements instead of scanning the entire collection.

For example, an application frequently asks: "orders in tenant X that have at least one line with SKU Y":

```javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1
});
```

`items.sku` traverses an array of embedded documents. MongoDB can create index entries representing the relevant values along that path and use the index for filtering. However, array element counts increase index entry volume, write cost, storage footprint, and maintenance work.

### 11.1. Choosing Field Order Based on Workload

Example query:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  "items.sku": "BOOK-02"
});
```

An index containing `tenantId` and `items.sku` is a candidate to test. If the application needs descending sort by `createdAt`, a compound index can be evaluated:

```javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1,
  createdAt: -1,
  _id: -1
});
```

Do not assume every query with an array filter and a sort is completely satisfied by an index. Multikey indexes have special rules for sorting, array field limits, and index bounds. The query planner may still need a `FETCH` or `SORT` stage; only `explain` on representative data reveals the real plan.

Likewise, do not create a new index for every rare query: each index must be updated on writes and consumes resources. Prioritize frequent workloads and actual query designs.

### 11.2. Indexes on Multiple Fields of the Same Array and `$elemMatch`

For the question "SKU is BOOK-02 **and quantity ≥ 3 on the same line**", candidate index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1,
  "items.quantity": 1
});
```

Both `items.sku` and `items.quantity` originate from the **`items` array**, so compound multikey rules apply here. The query should express the same-element constraint accurately:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 }
    }
  }
});
```

`$elemMatch` is not just semantically accurate for business logic; under suitable indexing conditions, it also gives MongoDB the basis to **combine (intersect/compound) index bounds across fields of the same array element**. Actual optimization still depends on the index and query plan; never guarantee an index-only scan solely because `$elemMatch` is present.

### 11.3. Compound Multikey Limits with Parallel Arrays

MongoDB prohibits a **compound multikey index** where a single document causes multiple indexed fields to be **independent/parallel arrays** in violation of compound multikey rules. For example, consider an index containing both:

```javascript
{
  tags: 1,
  "items.sku": 1
}
```

If documents have `tags` as an array and `items` also as an array as in the sample data, creating the index or inserting subsequent documents can be rejected due to **parallel arrays**. This is not something adding more RAM can solve; the index and data model must be reconsidered.

If filtering on both tags and items is truly required, evaluate separate indexes, actual intersection plans, changing query patterns, or building a read model for the hot read path. Never alter the schema merely to "fit an index" while breaking business meaning.

### 11.4. Multikey Indexes Do Not Turn Summation into a Simple Query

An index on `items.quantity` helps certain conditions find **elements satisfying quantity**, but does not automatically store the total BOOK-02 quantity across the whole array. If per-SKU totals are needed frequently and must stay accurate on updates:

- Consider per-document or grouped aggregation.
- Or maintain a per-SKU summary field inside the document as a read model with update constraints.
- Or design a separate per-order-line detail collection with its own indexes if element counts are high or lines need independent lookup/editing.

Consider atomicity across updating `items` and totals, complexity when adding/canceling lines, reindexing costs, and multi-tenant query requirements.

## 12. `explain()`: Measuring Performance Instead of Guessing

An index existing does not mean the database uses it. Inspect the query plan with real or representative datasets:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: {
      sku: "BOOK-02",
      quantity: { $gte: 3 }
    }
  }
}).explain("executionStats");
```

Observe fields and stages depending on the MongoDB version:

| Metric / Component | Diagnostic question |
| --- | --- |
| `winningPlan` | Which strategy did the query planner choose? |
| `IXSCAN` | Is it scanning an appropriate index? |
| `COLLSCAN` | Is it doing a collection scan? |
| `FETCH` | Does it have to read full documents to check remaining conditions? |
| `SORT` | Does it perform an intermediate sort because the index does not satisfy order? |
| `totalKeysExamined` | How many index keys were examined? |
| `totalDocsExamined` | How many documents needed inspection? |
| `nReturned` | How many actual results were returned? |
| `executionTimeMillis` | Execution timing of the plan in this measurement run |

A high `totalDocsExamined / nReturned` ratio can indicate inefficient filtering, though you cannot conclude from a single ratio alone: a highly selective query, warm/cold caches, and complex pipelines behave differently. With large arrays, `totalKeysExamined` can be substantially higher than the number of returned documents.

### 12.1. Benchmarking Difficult Data Conditions

Test data should include:

- One very large tenant and many small tenants.
- Orders with 1, 10, 100, and more order lines.
- Common SKUs and rare SKUs.
- Multiple lines in the same order sharing the same SKU with different quantities.
- Documents missing fields or having inconsistent types if real data allows them.
- Queries with and without `$elemMatch` to compare both **correctness** and performance.
- Queries with sort/limit/cursor vs. filter-only queries, plus concurrent queries.

Never run `explain` on one document and extrapolate performance at 10 million orders. Good index selection depends on workload, selectivity, p95/p99 latency, read/write ratio, and resources.

## 13. Paginating Nested/Array Query Results

After finding the right documents, the API usually needs pagination. Never load the entire collection to filter orders and call `subList()` in Java.

### 13.1. Deterministic Ordering and Limiting Results

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: { sku: "BOOK-02", quantity: { $gte: 3 } }
  }
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
```

`_id` breaks ties when multiple orders share `createdAt` (within the designed sort and data types). With offset pagination, MongoDB can use `skip`, but large offsets still walk past many preceding items; measure deep-page costs.

With keyset pagination, the cursor can hold `(lastCreatedAt, lastId)` and apply the boundary for descending sort:

```javascript
db.orders.find({
  tenantId: "shop-vn",
  items: {
    $elemMatch: { sku: "BOOK-02", quantity: { $gte: 3 } }
  },
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T09:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T09:00:00Z"),
      _id: { $lt: "ORD-1002" }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(20);
```

This example uses string `_id` matching the sample data. If storing `ObjectId`, construct the filter with the exact BSON type rather than substituting a string. The cursor must bind **tenant, items filter, sort, format version, and expiration**, and have integrity protection so users cannot tamper with boundaries or access other data.

### 13.2. Document Pagination vs. Order-Line Pagination

An order can contain 300 `items` lines. A query with `limit(20)` fetches **20 documents**, not 20 order lines. After `$unwind`, a limit of 20 limits **20 pipeline elements**; a single order can appear multiple times.

If the UI wants to paginate **order lines**, you need a deterministic order and unique identifier per line, such as `orderId` + `lineId`; with embedded arrays, deep pagination over individual elements can require heavy pipelines. That is a signal to revisit the storage model if line-level pagination is the primary read path.

### 13.3. Data Changing Between Pages

If new orders arrive before the boundary or sort fields change, offset pagination can duplicate or skip items; keyset reduces some risks when keys are immutable, yet **does not create a snapshot**. When reports strictly require zero duplicates or omissions, design a snapshot or checkpointed export mechanism based on store capabilities.

## 14. When to Keep Embedded Arrays vs. Split into a Separate Collection

Not every one-to-many relationship belongs embedded as an unbounded array in a single document. MongoDB imposes a BSON document size limit (typically 16 MiB as a product limit), and operation/index costs grow with element count.

| Model | Makes sense when | Risks or limits |
| --- | --- | --- |
| Embedded `items` inside `orders` | Bounded line count, usually read together with the order, atomic updates within the document | Large documents, more index entries, difficult to query individual lines over huge datasets |
| Separate `order_lines` collection | Line count can be large, frequent per-line query/search/update | Requires managing links, extra queries, and transaction boundaries for cross-document invariants |
| Summary fields + detail array | Read path needs quick stats with infrequent updates | Summary easily drifts if updates fail or happen out-of-band |
| SKU-focused read model/projection | Queries by product across many orders are very hot | Sync lag, rebuilds, and clear source of truth needed |

Choose embedding or splitting based on **access patterns and invariant boundaries**, not a dogma that "a document database must embed everything". For instance, if you only view lines inside a single order, an embedded array is natural. But when querying all lines of a SKU across millions of orders, a separate collection/read model and index can fit better.

### 14.1. Document Atomicity Is Not a Multi-Document Transaction

A MongoDB update on **a single document** is atomic within that operation's scope, whereas two updates across two documents do not automatically form a transaction. If modifying `items`, totals, and inventory status elsewhere at the same time, evaluate transactions or an outbox/consistency pattern.

For nested arrays, updating a specific line by unique line key avoids overwriting changes when concurrent requests edit the same order. Never rely on array position `items.0` when users can insert/remove lines and shift indices.

## 15. From Query to Update: Modifying the Right Array Element

This lesson focuses on querying, yet after locating an element, applications often need to update it. Distinguish the condition selecting the **document** from the elements **being modified**.

### 15.1. Array Filters with `$[identifier]`

Example updating color for **every line** with SKU BOOK-02 in an order:

```javascript
db.orders.updateOne(
  { _id: "ORD-1003", tenantId: "shop-vn" },
  {
    $set: {
      "items.$[line].attributes.color": "blue"
    }
  },
  {
    arrayFilters: [
      { "line.sku": "BOOK-02" }
    ]
  }
);
```

Because `ORD-1003` has **two** BOOK-02 lines, the statement modifies both. If business logic targets a specific line, store a unique `lineId` in the array and filter by that ID. A single SKU can appear multiple times due to promotions, lots, or split shipments; never assume SKU uniqueness inside an order unless enforced by schema.

### 15.2. Version Checks Under Concurrent Writes

```javascript
db.orders.updateOne(
  { _id: "ORD-1002", tenantId: "shop-vn", version: 7 },
  {
    $set: { "shipping.address.city": "Đà Nẵng" },
    $inc: { version: 1 }
  }
);
```

Check `matchedCount`; if 0, the order may not exist, permission may fail, or another update won. Classify per contract rather than blindly retrying with a guessed new `version`.

If a timeout occurs after sending the update, whether it completed is **unknown**. With `$inc`, uncontrolled retries can increment `version` again. You need a request ID, conditional writes/idempotency, or reconciliation against the authoritative source.

### 15.3. Verifying Array Filters Do Not Alter Query Intent

Using `$elemMatch` in a filter determines whether an order has at least one qualifying line. However, an update path `items.$[]` modifies **every** element, whereas `items.$[line]` modifies only elements matching `arrayFilters`. The two mechanisms serve different roles.

For business-critical writes, test documents containing **multiple elements with the same SKU** to verify the whole array is not modified by mistake.

## 16. Query Safety, Validation, and Error Handling

Filters such as `tenantId`, SKU, city, and quantity often take API inputs. The driver's query builder binds parameters with BSON types instead of string concatenation, yet does not protect against all business-logic flaws on its own.

### 16.1. Do Not Accept Arbitrary "Query Objects" from Clients

An endpoint that lets clients send arbitrary JSON filters directly into `collection.find(...)` opens the door to cross-tenant queries, huge scans, or unwanted operators. Instead:

1. Define a specific input DTO: `city`, `sku`, `minQuantity`, `pageSize`.
2. Validate lengths, types, allowed values, `pageSize` bounds, and filter element counts.
3. Build queries with `Filters` using **fixed/allowlisted field names**.
4. Add the tenant filter from the server-side identity context.
5. Set max time / deadlines per policy and monitor slow queries.
6. Never use `$where` or evaluate user-supplied code.
7. Review projections to avoid accidentally leaking PII or internal fields.

If supporting dynamic sorting, allowlist sortable fields—never pass an arbitrary path from the request directly to inspect any field in the document.

### 16.2. Regex, Collation, and String Matching

String equality queries depend on comparison rules/collation. If business logic requires case-insensitive or locale-aware matching, evaluate **collation** and build matching indexes. Using regex for every city/SKU lookup can cause unnecessary scans and semantic discrepancies.

For user input, never turn a string straight into a **regex pattern** without escaping metacharacters and bounding cost. If full-text search is required, that is a separate problem needing proper search indexing rather than arbitrary regex over large arrays.

### 16.3. Empty Query Results vs. Errors

Do not turn every MongoDB exception into an empty list:

```java
// Avoid:
try {
    return orders.find(filter).into(new ArrayList<>());
} catch (Exception error) {
    return List.of(); // Hides timeouts, auth, network, and schema errors.
}
```

A valid empty list means **the query succeeded with zero matching documents**. For server selection failures, timeouts, authorization errors, BSON decoding failures, or cancellations, the adapter must classify and propagate the error to the application layer per policy. Never treat a `network timeout` as "no orders".

For retryable reads, still enforce deadlines and bounded retry counts; during primary failovers, uncontrolled retries add load. For array mutations, timeouts can leave write outcomes ambiguous as discussed earlier.

## 17. Test Suite for Nested-Field and Array Queries

To catch query semantic bugs, do not merely test "does the query return something". Construct counterexamples where dot notation **looks right** yet returns wrong documents.

### 17.1. Expected Results Matrix on Sample Data

| ID | Query | Expected result | Why? |
| --- | --- | --- | --- |
| Q1 | Tenant `shop-vn`, city `Hồ Chí Minh` | `ORD-1001`, `ORD-1003` | Nested field path |
| Q2 | `"items.sku": "BOOK-02"` across collection | All four orders | Every order has at least one BOOK-02 |
| Q3 | Tenant `shop-vn`, independent dot SKU BOOK-02 + quantity ≥3 | `ORD-1001`, `ORD-1002` | `ORD-1001` matches across two different lines |
| Q4 | Tenant `shop-vn`, single `$elemMatch` SKU BOOK-02 + quantity ≥3 | Only `ORD-1002` | Same element |
| Q5 | Tenant `shop-vn`, `tags: "express"` | `ORD-1001` | Membership in tag array |
| Q6 | `tags: { $all: ["express", "gift"] }` | `ORD-1001` | Both tags |
| Q7 | Tenant `shop-vn`, `$size: 2` on `items` | `ORD-1001`, `ORD-1003` | Exactly two order lines |
| Q8 | Total BOOK-02 per order ≥3 | `ORD-1002`, `ORD-1003` | `ORD-1003` has 2 + 2 |
| Q9 | `$elemMatch` BOOK-02 quantity≥2 + matching `$filter` | `ORD-1002` one line, `ORD-1003` two lines | Distinguishes order filtering from element filtering |
| Q10 | Different tenant with same SKU `BOOK-02` | Never returned in `shop-vn` query | Tenant authorization/scoping |
| Q11 | City present without `district` field | City filter still matches if district is not required | Avoid overly strict embedded equality |
| Q12 | Empty array, missing array, array containing `null` | Accurate behavior per type/schema | Do not conflate the three cases |

**Core testing point:** Q3 and Q4 must yield **different** results. If both return only `ORD-1002`, your test dataset probably lacks a case where two conditions hold on two separate elements; the test suite is insufficient to catch the bug.

### 17.2. Testing the Java Adapter Against a Real Collection

Use a test MongoDB environment to insert sample documents and invoke `OrderQueryAdapter`. At the integration test level, verify:

1. SKU, quantity, and city are bound with the proper types.
2. `findWithMatchingLine("shop-vn", "BOOK-02", 3, 20)` returns only `ORD-1002`.
3. When adding a document with two BOOK-02 lines of differing quantities, `$elemMatch` still selects accurately.
4. When projecting `items.sku` and `items.quantity`, non-matching elements may still appear—that is expected projection behavior, not an adapter bug.
5. Verify `$filter` returns all matching elements while `$elemMatch` projection returns only the first match.
6. Test documents missing `items`, `items=[]`, `items=null`, and string-typed `quantity` to verify validation and query response.
7. Verify tenant isolation and page size limits; never let users swap tenant via cursor.
8. Compare `explain` with and without indexes at representative scale rather than drawing conclusions from a single request's timing.

### 17.3. Property-Based and Edge-Case Testing

A strong testing strategy generates small random `items` arrays and compares query outputs against a **pure Java oracle**:

```java
import java.util.List;

record OrderLine(String sku, int quantity) {}

final class OrderQueryOracle {
    static boolean containsQualifiedLine(
        List<OrderLine> lines, String sku, int minQuantity
    ) {
        return lines.stream().anyMatch(line ->
            sku.equals(line.sku())
                && line.quantity() >= minQuantity
        );
    }
}
```

The semantics of `anyMatch(line -> A && B)` match a single `$elemMatch` on the same element. If a Java implementation mistakenly wrote `anyMatch(A) && anyMatch(B)`, it would reproduce the exact independent dot-notation bug.

Generate data where two lines each satisfy one condition separately while neither satisfies both. Furthermore, if the schema permits malformed types, tests must define the read/exclude/error policy; an oracle over typed Java records does not fully simulate BSON mixed-type data.

## 18. Practice Exercise: Designing an Order Search API by Line Conditions

An e-commerce Java service manages MongoDB `orders`. The API needs to find orders for the logged-in tenant that have:

- `shipping.address.city` in an allowed list of cities.
- **An order line** with SKU `BOOK-02` and quantity 3 or higher.
- Both tags `express` and `gift` when the user enables the "express gift order" toggle.
- Results sorted descending by `createdAt` with ID tie-breaker, returning at most 20 orders.
- A detail view that may want **only the qualifying `items` lines** rather than the whole array.

Tasks:

1. Write the MongoDB Shell query using dot notation for city and **one** `$elemMatch` for SKU/quantity.
2. Prove why two independent `"items.sku"` and `"items.quantity"` conditions are wrong using a counterexample document.
3. Add the `$all` condition for tags, explaining how it differs from `$in`.
4. Write a Java method using `Filters.and`, `Filters.in`, `Filters.elemMatch`, plus size and tenant bounds.
5. Choose among `find` projection, `$elemMatch` projection, or `$filter` depending on the response; explain why each returns a different number of `items` lines.
6. Propose two multikey index candidates, state compound index constraints across array paths, and measure with `explain("executionStats")`.
7. Design 8 test cases covering multiple lines with the same SKU, quantity on a different SKU, missing fields, empty arrays, wrong types, another tenant, and pagination.
8. If line counts can reach tens of thousands per order or the UI routinely queries individual SKUs across orders, evaluate the embedded document boundary vs. a separate `order_lines` collection.
9. State how the API should classify outcomes when MongoDB times out during a read vs. during an element update.

**Evaluation criteria:** A sound solution clearly states the unit being filtered (order document vs. order line), same-element semantics, BSON types, real indexes, tenant authorization, and behavior under concurrent data changes.

## 19. Checklist Before Shipping Nested/Array Queries

1. **Clear schema:** Is each field scalar, embedded document, or array? Can it be missing/null/mixed-type?
2. **Accurate semantics:** Do conditions apply across arbitrary elements or **the same element**?
3. **`$elemMatch` where required:** Group conditions that must hold simultaneously on one item inside the same operator.
4. **Do not confuse document filtering with response array filtering:** `find`, projection, and aggregation perform distinct jobs.
5. **Choose the right operators:** Membership, `$in`, `$all`, `$size`, `$exists`, `$filter`, `$unwind`, and `$group`.
6. **Enforce scope:** Tenant/user access checks always come from the authenticated context.
7. **Maintain BSON types:** Dates, IDs, quantities, and nested fields are written and read consistently.
8. **Query-driven indexes:** Multikey indexes have write costs and parallel-array restrictions.
9. **Verified with `explain`:** Never create an index without checking the plan.
10. **Bounded payloads:** Limits, projections, timeouts, page depths/sizes, and preventing unbounded document arrays.
11. **Do not swallow errors:** Empty query results differ from timeouts, auth errors, or driver failures.
12. **Counterexample tests:** Data with A/B on two different elements, duplicate SKUs, and multiple documents in the same tenant.
13. **Independent writes:** Array filters, line IDs, and optimistic concurrency when updating nested data.
14. **Evaluated data model:** Embedded arrays fit data read together with the document; never cram unbounded relationships into one document.

**Conclusion:** MongoDB nested fields are queried via **dot notation**, yet when a path crosses an **array of documents**, independent conditions can be satisfied by **different elements**. Use `$elemMatch` for "same element" requirements, use projections or aggregation when reshaping returned arrays, and verify multikey indexes and query plans on representative data. For Java applications, filter correctness always matters more than running fast while returning the wrong orders.
