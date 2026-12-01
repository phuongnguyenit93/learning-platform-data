# Querying by Fields, Nested Paths, and Array Conditions

Document databases typically store related information inside a single JSON/BSON document: scalar fields, nested objects, and arrays of values or objects. This storage layout makes reading business data in a natural structure easy, yet it raises a critical question: **when querying a nested path, which document, object, or array element does the condition apply to?**

For example, a product has two variants: red and blue. The red variant is in stock in Hanoi, while the blue variant is in stock in Ho Chi Minh City. If you want to find **products that have a red variant in stock in Ho Chi Minh City**, you cannot merely check that the document "has red," "has warehouse HCM," and "has quantity greater than 0" without verifying that all three belong to the same variant and the same warehouse entry.

This lesson uses **MongoDB and mongosh** for illustration. Concepts such as field queries, nested path access, and "same-element" predicates appear across many NoSQL systems, but **the exact syntax and execution guarantees belong to MongoDB**, not a universal standard for every document database.

## 1. Sample Documents and Dataset Used Throughout

Consider a `products` collection for a multi-store e-commerce platform. Each product contains shared fields alongside arrays describing tags, variants, inventory, and reviews.

~~~javascript
db.products.insertMany([
  {
    _id: "prod-101",
    tenantId: "shop-17",
    name: "Mechanical Keyboard",
    status: "ACTIVE",
    category: {
      code: "KEYBOARD",
      department: "ACCESSORIES"
    },
    price: {
      amount: NumberLong("1250000"),
      currency: "VND"
    },
    tags: ["mechanical", "wireless"],
    variants: [
      {
        sku: "KB-RED",
        color: "red",
        priceAmount: NumberLong("1250000"),
        stock: [
          { warehouse: "HN", available: 12 },
          { warehouse: "HCM", available: 0 }
        ]
      },
      {
        sku: "KB-BLUE",
        color: "blue",
        priceAmount: NumberLong("1320000"),
        stock: [
          { warehouse: "HN", available: 0 },
          { warehouse: "HCM", available: 7 }
        ]
      }
    ],
    reviews: [
      { userId: "u-1", score: 5, verified: true },
      { userId: "u-2", score: 2, verified: false }
    ],
    ratings: [2, 9],
    createdAt: ISODate("2026-11-01T10:00:00Z")
  },
  {
    _id: "prod-102",
    tenantId: "shop-17",
    name: "Wireless Mouse",
    status: "ACTIVE",
    category: {
      code: "MOUSE",
      department: "ACCESSORIES"
    },
    price: {
      amount: NumberLong("490000"),
      currency: "VND"
    },
    tags: ["wireless", "compact"],
    variants: [
      {
        sku: "MOUSE-BLACK",
        color: "black",
        priceAmount: NumberLong("490000"),
        stock: [
          { warehouse: "HN", available: 0 },
          { warehouse: "HCM", available: 15 }
        ]
      }
    ],
    reviews: [
      { userId: "u-3", score: 5, verified: false },
      { userId: "u-4", score: 2, verified: true }
    ],
    ratings: [4, 5],
    createdAt: ISODate("2026-11-03T08:30:00Z")
  },
  {
    _id: "prod-103",
    tenantId: "shop-42",
    name: "Office Keyboard",
    status: "ARCHIVED",
    category: {
      code: "KEYBOARD",
      department: "OFFICE"
    },
    price: {
      amount: NumberLong("350000"),
      currency: "VND"
    },
    tags: ["office"],
    variants: [],
    reviews: [],
    ratings: [],
    createdAt: ISODate("2026-10-20T14:00:00Z")
  }
]);
~~~

This is synthetic study data designed to highlight differences across predicate types. Production applications need policies for BSON types, validation, indexes, and document size limits. The example commands can be run in a MongoDB test environment with permissions to create collections and insert data.

Document structure diagram:

~~~text
Product
├── _id: string
├── tenantId: string
├── name: string
├── status: string
├── category: object
│   ├── code: string
│   └── department: string
├── price: object
│   ├── amount: int64
│   └── currency: string
├── tags: string[]
├── variants: object[]
│   ├── sku: string
│   ├── color: string
│   ├── priceAmount: int64
│   └── stock: object[]
│       ├── warehouse: string
│       └── available: number
├── reviews: object[]
│   ├── userId: string
│   ├── score: number
│   └── verified: boolean
├── ratings: number[]
└── createdAt: date
~~~

The queries below fall into four groups: **by top-level fields**, **by paths inside nested objects**, **by values in arrays**, and **by compound conditions that must hold on the same array element**.

## 2. Querying by Top-Level Fields

In MongoDB, `find(filter, projection)` uses a filter object to select documents.

~~~javascript
db.products.find({
  tenantId: "shop-17",
  status: "ACTIVE"
});
~~~

Two conditions at the same level in a filter combine with logical **AND**: only documents having the matching `tenantId` **and** `status` equal to `ACTIVE` match. On the sample data, those are `prod-101` and `prod-102`.

### Equality and Comparison Operators

~~~javascript
// Product price must be greater than or equal to 500,000 VND.
db.products.find({
  "price.amount": { $gte: NumberLong("500000") }
});

// Status belongs to one of the allowed values.
db.products.find({
  status: { $in: ["ACTIVE", "ARCHIVED"] }
});

// Filter by multiple simple conditions.
db.products.find({
  tenantId: "shop-17",
  status: "ACTIVE",
  "price.amount": { $gte: NumberLong("300000") }
});
~~~

Common operators:

| Operator | Meaning | Example |
|---|---|---|
| `$eq` | Equals | `{ status: { $eq: "ACTIVE" } }` |
| `$ne` | Not equal | `{ status: { $ne: "ARCHIVED" } }` |
| `$gt` / `$gte` | Greater than / greater than or equal | `{ "price.amount": { $gte: 500000 } }` |
| `$lt` / `$lte` | Less than / less than or equal | `{ "price.amount": { $lt: 2000000 } }` |
| `$in` | Matches any value in a list | `{ status: { $in: ["ACTIVE", "DRAFT"] } }` |
| `$nin` | Matches none of the values in a list | `{ status: { $nin: ["ARCHIVED"] } }` |
| `$and` | All conditions hold | `{ $and: [condition1, condition2] }` |
| `$or` | At least one condition holds | `{ $or: [condition1, condition2] }` |
| `$exists` | Field presence or absence along a path | `{ "category.code": { $exists: true } }` |
| `$type` | Checks BSON type | `{ "price.amount": { $type: "long" } }` |

Pay special attention to `$ne` and `$nin`: they can also match documents **missing the target field**. If business logic requires "the field must exist and not equal X," add an explicit existence or type condition per contract.

### AND and OR Are Not Interchangeable

~~~javascript
// Products belonging to shop-17 that are either
// KEYBOARD or priced under 500,000.
db.products.find({
  tenantId: "shop-17",
  $or: [
    { "category.code": "KEYBOARD" },
    { "price.amount": { $lt: NumberLong("500000") } }
  ]
});
~~~

This filter means:

\[
tenantId = shop17 \land
(category.code = KEYBOARD \lor price.amount < 500000)
\]

It **differs** from placing `tenantId` inside one branch of `$or`, which could leak products from other tenants.

## 3. Nested Paths with Dot Notation

MongoDB lets you access fields inside nested objects using **dot notation**: joining levels with dots and writing the path as a string.

~~~javascript
db.products.find({
  "category.code": "KEYBOARD"
});
~~~

The predicate above matches documents whose `category` object contains `code` equal to `KEYBOARD`; it matches `prod-101` and `prod-103`.

~~~javascript
db.products.find({
  tenantId: "shop-17",
  "category.department": "ACCESSORIES",
  "price.currency": "VND"
});
~~~

**Paths carry structural meaning**: `"category.code"` refers to field `code` inside object `category`. Do not write `category.code` unquoted as a bare JavaScript key.

### Comparing the Whole Object Differs from Comparing Inner Fields

The following two queries are not equivalent:

~~~javascript
// Compares the embedded object by full BSON value.
// For object equality, exact field structure and field order matter.
db.products.find({
  category: {
    code: "KEYBOARD",
    department: "ACCESSORIES"
  }
});

// Checks only the two sub-fields without requiring the object
// to have only those two fields or the exact declaration order.
db.products.find({
  "category.code": "KEYBOARD",
  "category.department": "ACCESSORIES"
});
~~~

The first form performs **embedded document equality**: field order and exact field set affect matching, which can yield unexpected misses. When filtering by business attributes, the second form is usually clearer and safer.

### Paths May Be Missing

A document might lack `category` altogether, or have `category` without `code`.

~~~javascript
db.products.find({
  "category.code": { $exists: true }
});
~~~

`$exists: true` means the path is present, **even if its value is `null`**. `$exists: false` matches documents where the path does not exist per MongoDB rules.

Never assume every document in a NoSQL collection shares an identical schema, especially when data comes from imports, legacy systems, or multiple producer versions.

## 4. Projection: Returning Selected Fields Instead of the Entire Document

The second argument to `find(filter, projection)` specifies which fields to return.

~~~javascript
db.products.find(
  { tenantId: "shop-17", status: "ACTIVE" },
  {
    _id: 0,
    name: 1,
    "category.code": 1,
    "price.amount": 1
  }
);
~~~

Only the selected fields are returned, with parent objects reconstructed to match the hierarchy. `_id` is included by default unless explicitly excluded with `_id: 0`.

Key principles:

- Projections reduce network transfer, deserialization, and rendering overhead.
- Projections do not replace access control: never grant read permission on sensitive documents just because the UI plans to omit fields.
- Most projections follow either **inclusion (`1`)** or **exclusion (`0`)**, with special exceptions such as `_id`; do not mix inclusion and exclusion arbitrarily.
- Projecting a field inside an array of objects, such as `"variants.sku": 1`, **does not filter array elements to only those matching the filter**. It projects that field across elements per projection semantics; filtering array elements requires `$elemMatch` projection or aggregation `$filter`.

### Why Selecting Fields Helps Yet Is Not Sufficient Optimization

If a query lacks an appropriate index, the database may still scan many documents even when the response is tiny. Distinguish **documents examined to find results** from **final bytes returned to the API**.

## 5. Querying Arrays of Scalar Values

The `tags` field is an array of strings:

~~~json
{
  "tags": ["mechanical", "wireless"]
}
~~~

### 5.1. Checking Whether an Array Contains a Value

~~~javascript
db.products.find({
  tags: "wireless"
});
~~~

This query matches documents if the `tags` array has an element equal to `"wireless"`. On the sample data, both `prod-101` and `prod-102` match.

Distinguish carefully:

~~~javascript
// Array contains at least one element equal to "wireless".
db.products.find({ tags: "wireless" });

// Array equals the exact list specified, in order and values.
db.products.find({ tags: ["mechanical", "wireless"] });
~~~

Comparing `tags` to **a single string** vs. **a full array** has different semantics. Full-array equality checks exact element sequence and length.

### 5.2. At Least One Value from a Set: `$in`

~~~javascript
db.products.find({
  tags: { $in: ["mechanical", "compact"] }
});
~~~

A document matches when `tags` has at least one element equal to any value in `$in`. On the sample data, `prod-101` matches via `mechanical`, and `prod-102` matches via `compact`.

### 5.3. Must Contain All Values: `$all`

~~~javascript
db.products.find({
  tags: { $all: ["mechanical", "wireless"] }
});
~~~

`prod-101` satisfies this condition because its array contains both tags. `$all` **does not require values to appear in the order** listed in the query.

### 5.4. Checking Array Length: `$size`

~~~javascript
db.products.find({
  tags: { $size: 2 }
});
~~~

This query requires the array to have exactly two elements. In standard MongoDB filter queries, `$size` checks exact length; you cannot write `{ $size: { $gte: 2 } }` for a range check.

If the system frequently queries by element count, consider maintaining a counter field with clear sync rules, or using aggregation expressions where suitable. Storing an extra counter field brings responsibility for keeping it consistent.

### 5.5. Accessing a Specific Array Position

~~~javascript
db.products.find({
  "tags.0": "mechanical"
});
~~~

The path `tags.0` refers to the first element of the array. Use this only when element position carries **stable business meaning**. If the array is simply an unordered set of tags, positional queries break easily when data changes.

## 6. Querying Arrays of Objects with Dot Notation

The `reviews` array holds embedded documents:

~~~javascript
reviews: [
  { userId: "u-1", score: 5, verified: true },
  { userId: "u-2", score: 2, verified: false }
]
~~~

To find products with **at least one 5-star review**:

~~~javascript
db.products.find({
  "reviews.score": 5
});
~~~

MongoDB searches the `score` field across **embedded object elements inside the array** via the `reviews.score` path.

Similarly:

~~~javascript
db.products.find({
  "variants.sku": "KB-RED"
});
~~~

This selects products having an element in `variants` with `sku = "KB-RED"`.

### Critical Trap: Multiple Conditions on the Same Array

Consider this filter:

~~~javascript
db.products.find({
  "reviews.score": { $gte: 4 },
  "reviews.verified": true
});
~~~

Many developers read this as "there is a review that both scored at least 4 and is verified." That is **not what the query guarantees**.

Look at `prod-102`:

~~~javascript
reviews: [
  { userId: "u-3", score: 5, verified: false },
  { userId: "u-4", score: 2, verified: true }
]
~~~

- `reviews.score >= 4` is satisfied by the first element.
- `reviews.verified = true` is satisfied by the second element.
- **No single element** satisfies both conditions simultaneously.
- Yet the filter using two independent dot paths matches the document anyway.

This is the single most important distinction when writing queries over arrays of objects.

## 7. `$elemMatch`: Requiring Multiple Conditions on the Same Element

`$elemMatch` requires **at least one element in the array** to satisfy **all conditions** inside it.

~~~javascript
db.products.find({
  reviews: {
    $elemMatch: {
      score: { $gte: 4 },
      verified: true
    }
  }
});
~~~

On the sample data:

- `prod-101` matches because of `{ score: 5, verified: true }`.
- `prod-102` does not match because one review scored 5 but is unverified, while the verified review scored only 2.
- `prod-103` does not match because `reviews` is empty.

Formally:

\[
\exists r \in product.reviews :
(r.score \ge 4)\ \land\ (r.verified = true)
\]

Compare that to two independent dot-path conditions:

\[
(\exists r_1 : r_1.score \ge 4)
\ \land\
(\exists r_2 : r_2.verified = true)
\]

In the second expression, `r_1` and `r_2` **can be two completely different elements**.

### How to Read an `$elemMatch` Query

~~~javascript
db.products.find({
  variants: {
    $elemMatch: {
      color: "red",
      priceAmount: { $lte: NumberLong("1300000") }
    }
  }
});
~~~

Read it accurately as: "Find documents with **at least one** `variants` element where **that very element** has `color = red` and `priceAmount <= 1,300,000`."

Do not read it as: "Any product that is red somewhere and has some variant at an eligible price."

### What If There Is Only One Condition?

For a single simple predicate such as `"reviews.score": 5`, dot notation is usually sufficient. `$elemMatch` matters most when requiring **multiple conditions to hold simultaneously on a single element** or when explicitly scoping a predicate to an array element.

Also, `$elemMatch` applies to **arrays**. A standalone embedded object that happens to look like an element will not automatically behave like a single-item array under `$elemMatch`. Schemas should keep fields consistently typed as objects or arrays.

## 8. `$elemMatch` on Numeric Arrays: Range Conditions on the Same Value

The "two different elements" trap does not happen only with arrays of objects.

In the sample data:

~~~javascript
// prod-101
ratings: [2, 9]

// prod-102
ratings: [4, 5]
~~~

Suppose you need products with **a rating value between 4 and 6**.

The following query **does not enforce same-element matching**:

~~~javascript
db.products.find({
  ratings: { $gte: 4, $lte: 6 }
});
~~~

Under how MongoDB evaluates multiple comparison operators on an array field, a document can match if **one element satisfies the lower bound** and **another element satisfies the upper bound**. The array `[2, 9]` is a classic example to watch out for.

To require a single element to fall within the range, use:

~~~javascript
db.products.find({
  ratings: {
    $elemMatch: {
      $gte: 4,
      $lte: 6
    }
  }
});
~~~

This query matches `prod-102` (via `4` or `5`) and does not match `prod-101` because both `2` and `9` lie outside 4–6.

For a **scalar numeric field**, `{ score: { $gte: 4, $lte: 6 } }` naturally constrains the same single value. The semantic divergence arises when the field holds an **array**.

## 9. Arrays Nested Inside Arrays: Matching the Right Variant and Warehouse

Returning to the business requirement: "Find products with a **red variant in stock at the HCM warehouse**."

Data in `prod-101`:

~~~javascript
variants: [
  {
    sku: "KB-RED",
    color: "red",
    stock: [
      { warehouse: "HN", available: 12 },
      { warehouse: "HCM", available: 0 }
    ]
  },
  {
    sku: "KB-BLUE",
    color: "blue",
    stock: [
      { warehouse: "HN", available: 0 },
      { warehouse: "HCM", available: 7 }
    ]
  }
]
~~~

### Query That Produces Wrong Results

~~~javascript
db.products.find({
  "variants.color": "red",
  "variants.stock.warehouse": "HCM",
  "variants.stock.available": { $gt: 0 }
});
~~~

These three conditions can be satisfied across different branches inside the nested arrays. `prod-101` **has no red variant in stock in HCM**, yet the document still contains:

- A red variant.
- An HCM warehouse entry.
- A stock entry with `available > 0`.

Relying solely on dot notation does not bind the fields to the same variant and the same stock entry.

### Correct Query with Nested `$elemMatch`

~~~javascript
db.products.find({
  variants: {
    $elemMatch: {
      color: "red",
      stock: {
        $elemMatch: {
          warehouse: "HCM",
          available: { $gt: 0 }
        }
      }
    }
  }
});
~~~

Read level by level:

1. There must exist a `variants` element whose color is red.
2. **Inside that same variant**, there must exist a `stock` element.
3. **Inside that same stock element**, both `warehouse = HCM` and `available > 0` hold.

On the sample data, `prod-101` does not match because the red variant has 0 available stock in HCM.

If we replace red with blue:

~~~javascript
db.products.find({
  variants: {
    $elemMatch: {
      color: "blue",
      stock: {
        $elemMatch: {
          warehouse: "HCM",
          available: { $gt: 0 }
        }
      }
    }
  }
});
~~~

Now `prod-101` matches because the blue variant has 7 units in HCM.

### Predicate Scope Diagram

~~~mermaid
flowchart TD
    P["Product document"] --> V["There exists a variants element"]
    V --> C{"color = blue?"}
    C -->|No| N["Check next variants element"]
    C -->|Yes| S["Within this variant, inspect stock[]"]
    S --> W{"A stock element has warehouse = HCM and available > 0?"}
    W -->|Yes| Y["Document matches"]
    W -->|No| N
~~~

This diagram illustrates the **condition logic**, not a physical scan algorithm or forced array traversal order of the query engine.

## 10. What If Two Different Elements Must Fulfill Two Different Roles?

`$elemMatch` looks for **a single element** satisfying all its nested conditions. Another requirement might be:

> The product has at least one red variant **and** at least one blue variant.

Do not force two mutually exclusive colors onto the same element:

~~~javascript
// Requires both conditions to hold somewhere in the array.
// They can be satisfied by two different variants.
db.products.find({
  "variants.color": "red",
  $and: [
    { "variants.color": "blue" }
  ]
});
~~~

A more explicit way is using `$all` with `$elemMatch` expressions:

~~~javascript
db.products.find({
  variants: {
    $all: [
      { $elemMatch: { color: "red" } },
      { $elemMatch: { color: "blue" } }
    ]
  }
});
~~~

"Has a red variant and has a blue variant" is **different** from "has one variant that is simultaneously red and blue." Choose the query structure matching the exact business constraint.

For more complex requirements, combine separate `$and` branches, each containing an `$elemMatch` on the same array field. Each branch asserts the existence of an element matching **that branch's group of conditions**.

## 11. Filters Select Documents; They Do Not Trim Returned Array Elements

Consider the query:

~~~javascript
db.products.find({
  "reviews.score": { $gte: 4 }
});
~~~

A document is returned if it has at least one review scoring 4 or higher. **By default, the returned document still includes the entire `reviews` array**, including low scores.

This often causes bugs when an API intends to return only positive reviews.

### 11.1. Standard Projection Does Not Filter Array Elements

~~~javascript
db.products.find(
  { "reviews.score": { $gte: 4 } },
  {
    _id: 0,
    name: 1,
    "reviews.userId": 1,
    "reviews.score": 1
  }
);
~~~

This projection picks which fields to include in the array objects; it does not restrict `reviews` to items with `score >= 4`.

### 11.2. `$elemMatch` in Projection: Returning One Matching Element

~~~javascript
db.products.find(
  { tenantId: "shop-17" },
  {
    name: 1,
    reviews: {
      $elemMatch: {
        score: { $gte: 4 },
        verified: true
      }
    }
  }
);
~~~

Distinguish the two uses of the same operator name:

- **`$elemMatch` in a filter:** selects documents where the array contains at least one matching element.
- **`$elemMatch` in a projection:** returns **the first matching element** of the array per projection semantics; it does not return all matching elements.

If the API needs **all** qualifying reviews, use aggregation with `$filter`.

### 11.3. `$filter` in Aggregation: Keeping Every Matching Element

~~~javascript
db.products.aggregate([
  {
    $match: {
      tenantId: "shop-17",
      status: "ACTIVE"
    }
  },
  {
    $project: {
      _id: 0,
      name: 1,
      positiveVerifiedReviews: {
        $filter: {
          input: "$reviews",
          as: "review",
          cond: {
            $and: [
              { $gte: ["$$review.score", 4] },
              { $eq: ["$$review.verified", true] }
            ]
          }
        }
      }
    }
  }
]);
~~~

Here:

- `$match` selects **which product documents** to process.
- `$project` shapes the output document.
- `$filter` iterates over the `reviews` array.
- `$$review.score` and `$$review.verified` access fields of the `review` loop variable inside the expression context.
- The resulting `positiveVerifiedReviews` array contains **all elements** satisfying `cond`, preserving their relative array order.

The `$` prefix in aggregation expressions has a different role from `$` operators in query filters. For example, `"$reviews"` references a document field in an expression, while `"$$review.score"` references the variable declared with `as`.

## 12. `$unwind` When Each Element Must Become a Separate Pipeline Record

Another requirement is reporting: total reviews scoring 4 or higher per product, or total stock per warehouse.

`$unwind` expands each array element into a separate document at that pipeline stage:

~~~javascript
db.products.aggregate([
  { $match: { tenantId: "shop-17" } },
  { $unwind: "$reviews" },
  { $match: { "reviews.score": { $gte: 4 } } },
  {
    $group: {
      _id: "$_id",
      name: { $first: "$name" },
      positiveReviewCount: { $sum: 1 }
    }
  }
]);
~~~

Step by step:

1. Restrict to products belonging to the target tenant.
2. Turn each review into an intermediate record.
3. Keep reviews scoring at least 4.
4. Group back by product ID and count.

**Note:** After `$unwind`, intermediate document counts can multiply compared to input product documents. A product with 10,000 reviews generates 10,000 intermediate documents; evaluate pipeline performance carefully. By default, `$unwind` drops documents with empty or missing arrays unless `preserveNullAndEmptyArrays` is enabled when appropriate.

If the goal is simply returning matching reviews while keeping one document per product, `$filter` is cleaner and more suitable.

## 13. Missing Fields, `null`, and Empty Arrays

In a flexible document database, these four states differ:

~~~javascript
// No reviews field.
{ _id: "a", name: "A" }

// reviews exists with value null.
{ _id: "b", name: "B", reviews: null }

// reviews is an empty array.
{ _id: "c", name: "C", reviews: [] }

// reviews has one element.
{ _id: "d", name: "D", reviews: [{ score: 5 }] }
~~~

### 13.1. Comparing Against `null`

~~~javascript
db.products.find({
  reviews: null
});
~~~

In MongoDB, querying equality against `null` matches documents where `reviews` is `null` **or where the field is missing**. It is not equivalent to "empty array."

To find documents where the field exists and has BSON type `null`:

~~~javascript
db.products.find({
  reviews: { $type: "null" }
});
~~~

To find documents missing the field completely:

~~~javascript
db.products.find({
  reviews: { $exists: false }
});
~~~

To find arrays with exactly 0 elements:

~~~javascript
db.products.find({
  reviews: { $size: 0 }
});
~~~

### 13.2. Do Not Treat "No Element Found" as Proof of a Valid Field

~~~javascript
db.products.find({
  "reviews.score": { $ne: 5 }
});
~~~

This is **not** guaranteed to mean "every review has a score other than 5" across all data shapes. With array fields and negation operators, inspect MongoDB's exact semantics, including documents missing the path. If the business requirement is "no review has a score of 5," explicitly negate element existence:

~~~javascript
db.products.find({
  reviews: {
    $not: {
      $elemMatch: { score: 5 }
    }
  }
});
~~~

Still, this also matches documents missing `reviews`, because **having no matching element** differs from **having a valid existing array**. If business rules require the field to be an array, combine schema validation or add an explicit type/existence check.

## 14. Multi-Level Boolean Logic in Filters

You can combine `$and`, `$or`, and `$elemMatch` to model realistic queries.

For example: a store wants ACTIVE products in the accessories department that simultaneously **have a variant in stock in HN** and **have a verified review scoring at least 4**:

~~~javascript
db.products.find({
  tenantId: "shop-17",
  status: "ACTIVE",
  "category.department": "ACCESSORIES",
  variants: {
    $elemMatch: {
      stock: {
        $elemMatch: {
          warehouse: "HN",
          available: { $gt: 0 }
        }
      }
    }
  },
  reviews: {
    $elemMatch: {
      verified: true,
      score: { $gte: 4 }
    }
  }
});
~~~

Conditions on **different arrays** (`variants` and `reviews`) do not share elements; each array simply needs an element matching its own predicate group.

Adding "has tag `wireless` or `mechanical`":

~~~javascript
db.products.find({
  tenantId: "shop-17",
  status: "ACTIVE",
  tags: { $in: ["wireless", "mechanical"] },
  reviews: {
    $elemMatch: { verified: true, score: { $gte: 4 } }
  }
});
~~~

Good query construction places **each group of conditions inside the exact entity scope where it applies**, then combines those scopes with logical AND/OR.

## 15. Dates, Numbers, and Data Type Consistency

Nested paths do not remove the need for **type consistency**.

### Dates

~~~javascript
db.products.find({
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
});
~~~

This expresses a half-open interval: from the start of November 2026 (inclusive) up to the start of December 2026 (exclusive), in UTC for this example.

If some documents store `createdAt` as an ISO string instead of a BSON Date, date comparison operators will not treat those strings as Dates. Filtering, sorting, and indexing can behave unexpectedly. Standardize on a single storage type and migrate legacy records carefully.

### Prices

~~~javascript
db.products.find({
  "price.amount": {
    $gte: NumberLong("500000"),
    $lt: NumberLong("1500000")
  },
  "price.currency": "VND"
});
~~~

When storing prices in the currency's minor unit per policy, use an appropriate integer type or exact decimal type. Never mix formatted strings like `"1.250.000"` with integers and expect range queries to work consistently.

When a model allows multiple currencies, monetary predicates must also constrain currency or apply conversion rules. Comparing `100 USD` and `100 VND` on a single `amount` field makes no business sense.

## 16. From Business Question to the Right Query Shape

Examine requirements that look similar yet differ semantically:

| Business Question | Appropriate Condition Shape |
|---|---|
| Has at least one red variant | `{ "variants.color": "red" }` |
| Has one variant that is both red and priced at most 1.3M | `{ variants: { $elemMatch: { color: "red", priceAmount: { $lte: 1300000 } } } }` |
| Has a red variant and (possibly another) blue variant | Two independent existence checks or `$all` with two `$elemMatch` clauses |
| Has at least one rating between 4 and 6 | `{ ratings: { $elemMatch: { $gte: 4, $lte: 6 } } }` |
| Has tag `wireless` | `{ tags: "wireless" }` |
| Has both `wireless` and `mechanical` tags | `{ tags: { $all: ["wireless", "mechanical"] } }` |
| Empty `reviews` array | `{ reviews: { $size: 0 } }` |
| No review with score 5 | `{ reviews: { $not: { $elemMatch: { score: 5 } } } }`, plus field contract checks |
| Return only verified reviews | Aggregation `$filter` |
| Count reviews matching a condition | `$unwind` + `$match` + `$group`, or suitable aggregation expression |

Rewriting requirements as "there exists one element where..." vs. "there exist two distinct elements..." prevents queries that look plausible yet return wrong results.

## 17. Multikey Indexes: Why Arrays Affect Queries and Indexes

Getting query logic right is step one; performance depends on data, array sizes, and indexing strategy.

MongoDB provides **multikey indexes** for fields containing arrays. An index on a path inside an array creates index entries for the array's values as managed by the engine. This accelerates many array queries, while also increasing index entry count and maintenance overhead as documents accumulate more elements.

Example index serving tenant and tag filters:

~~~javascript
db.products.createIndex({
  tenantId: 1,
  tags: 1
});
~~~

Similarly, an index can cover nested object paths:

~~~javascript
db.products.createIndex({
  tenantId: 1,
  "category.code": 1
});
~~~

For variant filters:

~~~javascript
db.products.createIndex({
  tenantId: 1,
  "variants.color": 1,
  "variants.priceAmount": 1
});
~~~

These are **candidate index shapes to evaluate**, not guarantees that every query will use them or run fast. Measure with `explain` and check index restrictions for your MongoDB version and sharding topology.

### 17.1. `$elemMatch` Explicitly Scopes Same-Element Bounds

For an array of embedded documents, expressing same-element constraints via `$elemMatch` matters not only for **correctness**, but also helps the query planner intersect index bounds on multikey indexes.

~~~javascript
db.products.find({
  tenantId: "shop-17",
  variants: {
    $elemMatch: {
      color: "red",
      priceAmount: { $lte: NumberLong("1300000") }
    }
  }
});
~~~

With two separate dot paths, the database cannot assume both conditions must hold on the same element. Never assume shared element scope just because two paths both start with `variants.`.

### 17.2. Compound Multikey Indexes Have Restrictions

MongoDB restricts compound multikey indexes when a document has multiple indexed array fields in parallel. For example, you cannot create a compound index over `tags` and `ratings` and expect it to accept documents containing **two independent arrays**.

Index design must inspect paths within **the same embedded-document array**, independent arrays, write patterns, and the multikey limitations of your target version. An index that worked on legacy fixtures can fail or reject writes later when documents populate multiple arrays.

### 17.3. Unique Multikey Indexes Do Not Block Duplicates Within the Same Document

An easily missed detail: a unique multikey index in MongoDB primarily enforces uniqueness **across documents** per index entry. Duplicate values inside the same array of a single document are not always rejected as a uniqueness violation the way designers expect.

If business rules state `variants[].sku` **must not repeat within one product**, enforce that invariant in validation/service logic or change the storage model instead of assuming "a unique array index blocks intra-document duplicates."

## 18. Using `explain` to Inspect How Queries Execute

Once data and indexes are in place, inspect the execution plan:

~~~javascript
db.products.find({
  tenantId: "shop-17",
  "category.code": "KEYBOARD"
}).explain("executionStats");
~~~

Key fields to inspect:

- `winningPlan`: the plan selected by the query planner in your DB version's format.
- `nReturned`: number of documents actually returned.
- `totalDocsExamined`: number of documents examined.
- `totalKeysExamined`: number of index entries examined.
- Stages such as `IXSCAN`, `FETCH`, or `COLLSCAN` depending on version and engine.

Returning 10 documents while scanning millions indicates problems with indexes, selectivity, or query shape. Still, never judge an index solely by one examined count: evaluate dataset size, query frequency, write amplification from indexes, and real latency.

### Why Indexes Do Not Always Win

- Tiny test datasets make collection scans cheaper.
- Low-selectivity predicates match most documents anyway.
- Sorting or aggregation steps cannot leverage the index effectively.
- Large documents or arrays inflate index entries and bytes read.
- Dynamic optional filters change query shapes constantly.
- Data skew: one tenant or tag is overwhelmingly common, making the index far less selective than expected.

Indexes serve **measured access patterns**. Do not index every field simply because documents have many attributes.

## 19. Sorting and Pagination on Nested Fields

You can sort on embedded fields:

~~~javascript
db.products.find({
  tenantId: "shop-17",
  status: "ACTIVE"
}).sort({
  "price.amount": 1,
  _id: 1
});
~~~

`1` means ascending, `-1` means descending.

Adding `_id` as a secondary tie-breaker stabilizes ordering when prices match. An index combining filter predicates and sort keys can improve performance depending on the query planner.

For large datasets, `skip` over many documents becomes expensive. Use **keyset pagination** when sorting by a deterministic key tuple. Example sorting by `createdAt` descending, then `_id` descending:

~~~javascript
const cursorDate = ISODate("2026-11-03T08:30:00Z");
const cursorId = "prod-102";

db.products.find({
  tenantId: "shop-17",
  $or: [
    { createdAt: { $lt: cursorDate } },
    {
      createdAt: cursorDate,
      _id: { $lt: cursorId }
    }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

The cursor must come from the last document of the previous page under the exact sort order and consistent types. Keep base filters (such as `status`) identical across pages. With continuously changing data, define pagination consistency expectations and tolerance for items inserted/deleted during traversal.

### Be Careful Sorting on Array Fields

When a sort key is an array, how MongoDB picks the value used for sorting depends on sort direction and array sort semantics; it **does not necessarily pick only the element that matched the filter**. If business logic needs "sort by the lowest price of red variants," compute an explicit scalar field or use aggregation to select matching elements and derive the sort value, rather than sorting directly on `variants.priceAmount` and guessing.

## 20. Building Dynamic Queries Safely in Java Applications

An API often receives search parameters such as:

~~~http
GET /products?category=KEYBOARD&tag=wireless&minPrice=500000
~~~

The application must translate these parameters into a **filter restricted to allowlisted fields and operators**. Never accept an arbitrary JSON object from a client and pass it straight into `find`. Doing so lets clients inject unexpected operators or paths, triggering expensive queries, exposing internal fields, or enabling query selector injection.

Example with Spring Data MongoDB:

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

public Query buildProductSearch(
        String tenantId,
        String categoryCode,
        String tag,
        Long minPriceMinor) {

    Query query = new Query();
    query.addCriteria(Criteria.where("tenantId").is(tenantId));
    query.addCriteria(Criteria.where("status").is("ACTIVE"));

    if (categoryCode != null && !categoryCode.isBlank()) {
        query.addCriteria(
            Criteria.where("category.code").is(categoryCode)
        );
    }

    if (tag != null && !tag.isBlank()) {
        query.addCriteria(Criteria.where("tags").is(tag));
    }

    if (minPriceMinor != null) {
        if (minPriceMinor < 0) {
            throw new IllegalArgumentException("Minimum price must be nonnegative");
        }
        query.addCriteria(
            Criteria.where("price.amount").gte(minPriceMinor)
        );
    }

    return query;
}
~~~

This example illustrates filter construction only. In production applications:

- `tenantId` must come from an authenticated or authorized security context, never trusted blindly from unvalidated input.
- Validate parameter formats and length limits.
- Enforce `limit` bounds, execution timeouts, projections, and sort policies.
- Map Java `Long` cleanly to the stored BSON numeric type.
- When filtering across nested arrays, use `elemMatch` matching business semantics.

### Example Using `elemMatch` in Spring Data MongoDB

~~~java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = new Query();

query.addCriteria(Criteria.where("tenantId").is("shop-17"));

Criteria reviewCondition = Criteria.where("score").gte(4)
    .and("verified").is(true);

query.addCriteria(
    Criteria.where("reviews").elemMatch(reviewCondition)
);
~~~

This expresses the MongoDB query requiring a single review with `score >= 4` and `verified = true`. When nesting multiple levels or combining Criteria in a library, inspect the generated filter document during development to verify predicates are grouped under the intended array scope.

### Never Interpolate Raw Field Paths from Requests

For example, a client sends `sortField=variants.stock.available` or `filterField=internal.secret`. If the server uses field names verbatim, clients can probe unindexed paths or internal fields. Instead, map an explicit allowlist of public names—such as `name`, `price`, `createdAt`—to approved internal field paths.

## 21. Designing Documents Around Query Patterns

Array querying cannot be separated from data modeling. If the application frequently asks "within a product, is there a variant matching multiple criteria?", embedding `variants[]` may fit well. However, if each variant has an independent lifecycle, element counts grow very large, stock updates furiously across warehouses, and each variant needs its own indexes/permissions, packing everything into one product document becomes a bottleneck.

Decision criteria:

| Scenario | Design Suggestion |
|---|---|
| A product has a few variants always read with general info | Embedding `variants[]` can be simple and effective |
| A product accumulates hundreds of thousands of events or reviews | Consider a separate collection for events/reviews instead of an unbounded array |
| Inventory changes rapidly with concurrent updates | Consider separating stock state into independently updated entities, preserving invariants appropriately |
| System-wide search across reviews by user/date/rating | A separate reviews collection supports better indexing and pagination |
| API needs a fast summary | Maintain summary fields / materialized views with explicit sync rules |
| Queries routinely filter, sort, and paginate directly over variants | Variants may work better as independent documents |

MongoDB provides single-document atomicity, yet that does not mean stuffing everything into one document is always superior. Balance document size, contention, update counts, size limits, and actual query patterns.

## 22. Common Mistakes When Querying Nested Fields and Arrays

**"Combining multiple dot paths checks the same element."** False. On arrays of embedded documents, conditions can match across different elements. Use `$elemMatch` when the same element must match.

**"`$elemMatch` in a filter trims the returned array elements."** Filters only select documents. Use `$elemMatch` in projection for the first matching element, or aggregation `$filter` to keep all matching elements.

**"`tags: ["a", "b"]` and `$all: ["a", "b"]` are equivalent."** Full-array equality checks exact values and order; `$all` requires all values regardless of order.

**"`$in` requires the array to contain every listed value."** `$in` requires at least one matching value, whereas `$all` requires all listed values.

**"A field equal to `null` means null was explicitly stored."** In MongoDB, equality to `null` also matches missing fields. Distinguish with `$exists`, `$type`, and schema contracts.

**"`$size` accepts `$gte` inside to match arrays longer than 10."** `$size` in query filters matches only exact lengths. Use an alternative design with proper semantics and performance for range checks.

**"Filtering documents by good reviews returns only good reviews."** Returned arrays are not automatically filtered. Use aggregation when reshaping output arrays.

**"A unique index on an array prevents duplicate elements inside one document."** Unique multikey indexes cannot be relied upon as an intra-document element uniqueness validator.

**"Indexes on nested fields are always optimal."** Performance depends on query shape, cardinality and value distribution, array sizes, compound key ordering, and `$elemMatch` usage.

**"NoSQL converts all data types automatically during comparisons."** Strings, numbers, and BSON Dates are not business-equivalent; maintain a consistent schema.

**"Having hard-to-guess `_id` values removes the need to filter by tenant."** Every query in a multi-tenant model must still enforce the authorized tenant scope.

## 23. Scenario-Based Practice Exercises

### Exercise A — Having Both Tags

Requirement: find `shop-17` products that have both the `wireless` tag and the `mechanical` tag.

**Hint:**

~~~javascript
db.products.find({
  tenantId: "shop-17",
  tags: { $all: ["wireless", "mechanical"] }
});
~~~

On the sample data, `prod-101` matches.

### Exercise B — High-Scoring Verified Review

Requirement: find products with **the same review** having both `score >= 4` and `verified = true`.

**Hint:**

~~~javascript
db.products.find({
  reviews: {
    $elemMatch: {
      score: { $gte: 4 },
      verified: true
    }
  }
});
~~~

On the sample data, `prod-101` matches; `prod-102` does not.

### Exercise C — Variant In Stock in HCM

Requirement: find products that have a blue variant, and within that very variant, an HCM warehouse entry with stock available.

**Hint:**

~~~javascript
db.products.find({
  variants: {
    $elemMatch: {
      color: "blue",
      stock: {
        $elemMatch: {
          warehouse: "HCM",
          available: { $gt: 0 }
        }
      }
    }
  }
});
~~~

On the sample data, `prod-101` matches because `KB-BLUE` has 7 units in HCM.

### Exercise D — Distinguishing Missing Array vs. Empty Array

Requirement: write two separate queries for "documents missing the `reviews` field" and "documents with an empty `reviews` array."

**Hint:**

~~~javascript
// Field missing.
db.products.find({ reviews: { $exists: false } });

// Array exists with exactly 0 elements.
db.products.find({ reviews: { $size: 0 } });
~~~

These two result sets are not identical under a flexible schema.

### Exercise E — Why Can This Query Be Wrong?

~~~javascript
db.products.find({
  "variants.color": "red",
  "variants.stock.warehouse": "HCM",
  "variants.stock.available": { $gt: 0 }
});
~~~

**Question:** Does this query guarantee a red variant is in stock at the HCM warehouse?

**Hint:** No. The conditions can be satisfied across different variants and different stock entries. Use nested `$elemMatch` as in Section 9 to express the exact scope.

### Exercise F — Returning Every Good Review

Requirement: for each ACTIVE product of `shop-17`, return only the product name and the list of reviews with `score >= 4` and `verified = true`.

**Hint:**

~~~javascript
db.products.aggregate([
  { $match: { tenantId: "shop-17", status: "ACTIVE" } },
  {
    $project: {
      _id: 0,
      name: 1,
      reviews: {
        $filter: {
          input: "$reviews",
          as: "r",
          cond: {
            $and: [
              { $gte: ["$$r.score", 4] },
              { $eq: ["$$r.verified", true] }
            ]
          }
        }
      }
    }
  }
]);
~~~

Unlike a document filter, `$filter` builds an output array excluding reviews that fail the condition.

## 24. Thinking Process Before Writing a NoSQL Query

When reading a nested filtering requirement, proceed in order:

1. **Identify the unit to return:** product document, variant, stock entry, or review? `find` returns whole documents unless paired with projection/aggregation.
2. **Map the field structure:** which paths are single objects, which are arrays, and how many levels of arrays exist?
3. **Phrase the predicate in plain language:** "does there exist one element where..." or "are there two different elements..."?
4. **Scope conditions accurately:** use dot notation for path access, and `$elemMatch` when multiple conditions must hold on one element.
5. **Separate document filtering from array output filtering:** `find` filters, projection `$elemMatch`, aggregation `$filter`, and `$unwind` serve distinct purposes.
6. **Account for null, missing, empty, and BSON types:** predicates must reflect real schemas rather than assuming complete data.
7. **Apply authorization and data scope:** especially `tenantId`, record status, and access permissions.
8. **Evaluate performance:** inspect query shape, indexes, multikey behavior, array sizes, `explain`, and skewed distributions.
9. **Test with a counterexample:** construct two elements where each satisfies half the criteria; a correct query must reject the document when "same element" is required.
10. **Define the API output contract:** whether to return all elements or only matching ones, plus sorting, pagination, and size caps.

A quick cheat sheet:

~~~text
Document-level filter:
  "Does any document contain this value at path?" → dot notation

Array element scope:
  "Does ONE element satisfy multiple conditions together?" → $elemMatch

Array membership:
  "Contains at least one of these values?" → $in
  "Contains all of these values?" → $all

Array output:
  "Return only the first matching element?" → projection $elemMatch
  "Return all matching elements?" → aggregation $filter
  "Turn each element into a row for aggregation?" → aggregation $unwind
~~~

The core takeaway is that **paths tell you where data lives, while predicate scopes tell you which conditions must hold on the same object**. With documents containing nested arrays, those two do not automatically coincide. Once you read requirements carefully, place `$elemMatch` accurately, and deliberately decide how output arrays are shaped, NoSQL queries become more accurate, easier to test, and easier to tune against the real data model.
