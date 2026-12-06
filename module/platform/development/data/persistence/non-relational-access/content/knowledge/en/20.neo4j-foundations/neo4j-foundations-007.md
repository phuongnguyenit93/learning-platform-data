# Optional Relationships and Absent Data

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn to access MongoDB, Redis, Cassandra, and Neo4j while weighing data modeling, consistency, transactions, scaling, and failures. In the **Neo4j Foundations** chapter, an important distinction of graph databases is that **nodes, relationships, and properties do not always exist**. Reading a node can succeed even if that node has no relationships of interest; a relationship may exist while the target node lacks a display property.

For example, a `Customer` may never have placed an order, an `Order` may have no shipping address yet, and a profile may omit a phone number. Using `MATCH` across the entire chain causes Cypher to **drop the row completely** if any segment is missing. Using `OPTIONAL MATCH` lets Cypher **preserve the mandatory portion and fill `null` for the optional portion**. Yet placing `WHERE`, aggregations, or list transforms in the wrong spot can still make preserved rows vanish.

This lesson aims to distinguish accurately:

- **Missing root node** vs. **root node exists without relationships**.
- **Missing relationship** vs. **relationship exists while a property on the node or relationship is missing**.
- **Cypher `null`** vs. empty list `[]`, default values, and empty strings.
- **Conditions inside an `OPTIONAL MATCH` pattern** vs. **post-match filters dropping rows**.
- **Query result with zero records** vs. **a record containing a `null` field** in the Neo4j Java Driver.

This lesson uses common Cypher from Neo4j 5 and Java Driver 5.x for illustration; features in newer releases may differ. Data-creation and constraint examples are strictly for **isolated learning databases**—never run them against live data without a migration plan.

## 1. Graph Model: No Edge Does Not Mean No Node

An e-commerce graph:

~~~mermaid
flowchart LR
    A["Customer: Alice"] -->|PLACED| O1["Order: O-101 / PAID"]
    A -->|PLACED| O2["Order: O-102 / NEW"]
    O1 -->|SHIPS_TO| AD["Address: Da Nang"]
    B["Customer: Bob"]
    C["Customer: Chi"] -->|PLACED| O3["Order: O-103 / PAID"]
~~~

From this diagram:

- **Alice** exists and has two `PLACED` relationships to two orders.
- Order **O-101** has a `SHIPS_TO` relationship to an `Address`.
- Orders **O-102** and **O-103** do not yet have `SHIPS_TO` relationships.
- **Bob** exists yet has no `PLACED` relationships.
- Customer ID **missing-999** has no node at all.

**Bob having no orders does not mean Bob does not exist.** A profile API must return Bob with an empty order list. Conversely, querying `missing-999` must indicate the root node does not exist—never fabricate a blank profile and treat it as success.

### 1.1. Nodes, Relationships, and Properties Have Independent Presence

| Question | Element to Inspect | Example Outcome |
| --- | --- | --- |
| Does the customer exist? | `(:Customer)` node by valid key | Yes / no |
| Does the customer have any orders? | Pattern `(c)-[:PLACED]->(:Order)` | 0, 1, or many |
| Does an order have a shipping address? | Pattern `(o)-[:SHIPS_TO]->(:Address)` | Yes / no |
| Does `Order` have `trackingCode`? | Property `o.trackingCode` | Value or `null` when absent |
| Does `PLACED` have `channel`? | Relationship property `r.channel` | Value or `null` |
| Order exists in another tenant? | Node by identity plus authorization | Must not leak through API responses |

In Neo4j, nodes can carry multiple labels and nodes with the same label need not share identical properties unless schema constraints enforce them. Do not treat an optional relationship like a nullable foreign key without defining edge direction, uniqueness, and deletion policies.

### 1.2. A Sample Dataset for Running Queries Yourself

In an **empty database dedicated to this exercise**, run:

~~~cypher
CREATE
  (alice:Customer {
    tenantId: 'shop-a', customerId: 'cust-1', name: 'Alice'
  }),
  (bob:Customer {
    tenantId: 'shop-a', customerId: 'cust-2', name: 'Bob'
  }),
  (chi:Customer {
    tenantId: 'shop-a', customerId: 'cust-3', name: 'Chi'
  }),
  (o101:Order {
    tenantId: 'shop-a', orderId: 'O-101', status: 'PAID',
    trackingCode: 'TRACK-101'
  }),
  (o102:Order {
    tenantId: 'shop-a', orderId: 'O-102', status: 'NEW'
  }),
  (o103:Order {
    tenantId: 'shop-a', orderId: 'O-103', status: 'PAID'
  }),
  (address:Address {city: 'Da Nang'}),
  (alice)-[:PLACED {channel: 'WEB'}]->(o101),
  (alice)-[:PLACED]->(o102),
  (chi)-[:PLACED]->(o103),
  (o101)-[:SHIPS_TO]->(address);
~~~

These Customer and Order codes are **String examples**, not Neo4j internal `elementId`s. Production applications need stable business keys, uniqueness constraints, and tenant scoping. This dataset deliberately omits `trackingCode` on O-102/O-103 and `channel` on some edges so you can distinguish absent properties.

## 2. Cypher Processes Row Streams: Mandatory `MATCH`

Cypher evaluates a query as **a pipeline of clauses transforming row streams**. Each row binds variables like `c`, `o`, and `r` to nodes, relationships, or values. When a `MATCH` clause finds no match, that input row **drops out of the pipeline**.

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a',
  customerId: 'cust-2'
})
MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId AS customerId, o.orderId AS orderId;
~~~

For Bob, the first `MATCH` locates node `c`. The second `MATCH` **requires a `PLACED` relationship and an Order node at the far end**; since none exists, the query returns **0 records**.

Seeing 0 records alone, Java cannot tell "Bob does not exist" from "Bob exists with no orders". **The bug is not in Java mapping**—it lies in treating an optional pattern as mandatory in the query.

### 2.1. Chained MATCH Can Drop Valid Data

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})-[:PLACED]->(o:Order)-[:SHIPS_TO]->(a:Address)
RETURN c.customerId, o.orderId, a.city;
~~~

Alice has **two orders**, yet only O-101 has an address; this query returns **only O-101**. O-102 disappears not because the order is absent, but because the mandatory chain also required `SHIPS_TO`.

The same issue occurs in graphs like User–Profile–Avatar, Project–Member–Role, Product–Category–Review, or Account–Subscription–PaymentMethod: if the tail is optional, **never chain everything inside mandatory `MATCH`es**.

### 2.2. Mandatory vs. Optional Must Follow the Business Contract

Some links should be **mandatory**: e.g., an API "find Orders that have an owning Customer" may exclude orphan Order nodes if designed that way. Yet if the API is "show Customer along with Orders if any", `PLACED` is **optional** for reading.

Do not slap `OPTIONAL MATCH` on everything just to avoid empty results; that can hide **corrupted data** on links that ought to be mandatory. First decide: "must the root entity exist?" and "which edges may legitimately be absent?"

## 3. `OPTIONAL MATCH`: Keep Rows and Fill `null` for Unmatched Parts

Replace the second `MATCH` with `OPTIONAL MATCH`:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-2'
})
OPTIONAL MATCH (c)-[r:PLACED]->(o:Order)
RETURN c.customerId AS customerId,
       o.orderId AS orderId,
       type(r) AS relationshipType;
~~~

For Bob, this returns **one row**:

| customerId | orderId | relationshipType |
| --- | --- | --- |
| `cust-2` | `null` | `null` |

Explanation:

1. The root `MATCH` finds Bob.
2. `OPTIONAL MATCH` attempts to match `(c)-[r:PLACED]->(o)`.
3. Because none exists, Cypher **keeps Bob's row**; variables introduced only in the optional pattern (`r`, `o`) become `null`.
4. `o.orderId` and `type(r)` evaluate on `null`, returning `null`.

When querying Alice:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId AS customerId,
       o.orderId AS orderId
ORDER BY orderId;
~~~

This returns **two rows**, O-101 and O-102. `OPTIONAL MATCH` does not automatically collapse a one-to-many relation into a list: **one match produces one row**. With zero matches, it produces **one null-extended row** per input row; with multiple matches, multiple rows.

### 3.1. OPTIONAL MATCH Resembles an Outer Join, Not an ORM Collection

A helpful mental model:

~~~text
MATCH Customer -> zero or more root rows
OPTIONAL MATCH Order ->
    N related Orders: N output rows
    0 related Orders: 1 output row, Order = null
~~~

Remember Cypher processes **graph patterns and result rows**, rather than materializing a Java `Customer.orders` `List` automatically. Java must group rows or use Cypher `collect(...)` to build a list.

### 3.2. Missing Root Node Still Produces 0 Records

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'missing-999'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId, o.orderId;
~~~

Because the root Customer node is absent, the initial `MATCH` produces **0 rows**. The subsequent `OPTIONAL MATCH` **cannot resurrect a row that never entered it**. Hence:

| Customer Node | PLACED Relationship | Cypher Outcome |
| --- | --- | --- |
| Bob exists | None | 1 record with `o = null` |
| Alice exists | 2 Orders | 2 records with concrete `o` |
| `missing-999` absent | No input row | **0 records** |

This is the basis for APIs returning **404 when the root Customer is missing**, yet **200 with `orders=[]` when the Customer exists without orders**.

## 4. Staged OPTIONAL MATCH: Avoid Dropping Partial Matches

Suppose an API wants a Customer, each Order, and its Address if present. Two ways differ **semantically**:

~~~cypher
// Unsuitable if Orders without addresses must be kept:
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId AS orderId, a.city AS city;
~~~

The entire pattern inside one `OPTIONAL MATCH` must match together. Since O-102 lacks `SHIPS_TO`, that long pattern **fails to return O-102**. Only O-101 appears because it has both edges.

Staged form:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId AS orderId, a.city AS city
ORDER BY orderId;
~~~

| orderId | city |
| --- | --- |
| `O-101` | `Da Nang` |
| `O-102` | `null` |

In the second query, the first `OPTIONAL MATCH` binds `o` for each order, and the second looks up Address if present. Without an Address, `o` **is preserved** and `a` becomes null. This is essential for loading aggregates with multiple optional hops.

### 4.1. When the First Stage Has No Match

For Bob, `o = null` right after the first optional match. `(o)-[:SHIPS_TO]->(a)` finds no Address, yet Cypher preserves Bob's row with `a = null`. Never place a mandatory `MATCH (o)-[:SHIPS_TO]->(a)` after an optional match if you want to keep Bob.

### 4.2. OPTIONAL MATCH Does Not Enforce 1:1 Cardinality

If an Order has three Addresses or three `SHIPS_TO` edges (invalid by business rules, yet allowed by unconstrained graphs), the second optional match emits three rows for that Order. `OPTIONAL MATCH` **does not guarantee a single target node**. When a current shipping address must be unique, enforce a single relationship, validity timestamps, conditions, and proper constraints/transactions rather than hoping `single()` in Java handles duplicate data.

## 5. `WHERE` on `OPTIONAL MATCH` vs. `WITH` Yields Different Results

This is the most common source of bugs. In Cypher, a `WHERE` **immediately following `OPTIONAL MATCH`** is **part of the optional pattern's match condition**, not a global post-filter applied after null-extended rows are created.

Goal: list all Customers, even those with no `PAID` Order.

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.status = 'PAID' AND o.tenantId = c.tenantId
RETURN c.customerId AS customerId,
       o.orderId AS paidOrderId
ORDER BY customerId, paidOrderId;
~~~

With the sample dataset:

| customerId | paidOrderId |
| --- | --- |
| `cust-1` | `O-101` |
| `cust-2` | `null` |
| `cust-3` | `O-103` |

The status/tenant predicate narrows **which Orders `OPTIONAL MATCH` looks for**; Bob still receives a null row. A Customer who has only `NEW` orders also appears with `paidOrderId = null`.

### 5.1. Moving the Filter After WITH Drops Null Rows

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WITH c, o
WHERE o.status = 'PAID'
RETURN c.customerId AS customerId,
       o.orderId AS paidOrderId;
~~~

`WITH ... WHERE` **filters already-produced rows**. For Bob, `o=null`, so `o.status = 'PAID'` evaluates to `null` rather than `true`, dropping Bob's row. Bob **disappears** from the results—a business logic bug if the API expects all customers.

Rule to memorize:

~~~text
OPTIONAL MATCH pattern
WHERE predicate              -> predicate belongs to optional match;
                                root row stays if nothing matches

OPTIONAL MATCH pattern
WITH root, optionalValue
WHERE predicate              -> filters rows after optional match;
                                can drop root rows where optionalValue=null
~~~

### 5.2. Keep Each Predicate Attached to Its Own MATCH

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.status = 'PAID'
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
  WHERE a.city = 'Da Nang'
RETURN c.customerId, o.orderId, a.city;
~~~

`WHERE o.status='PAID'` belongs to the first optional match; `WHERE a.city='Da Nang'` belongs to the second. If you also enforce **same-tenant Orders** and authorized Address access, attach those predicates to their respective patterns/scopes.

Never add `WHERE` after `WITH` carelessly without considering `null`. Equally, never move filters into `OPTIONAL MATCH` just to keep rows when the use case genuinely **wants to exclude Customers lacking matching Orders**.

## 6. Cypher `null`: Unknown Value, Not `false` or an Empty List

Cypher uses `null` to represent an absent or unknown value. Reading a non-existent property or accessing a property on an unmatched `OPTIONAL MATCH` variable yields `null`. Still, `null` **is not** an empty string, zero, Boolean `false`, or an "empty" node.

~~~cypher
RETURN
  null = null            AS equalityResult,
  null IS NULL           AS nullCheck,
  null IS NOT NULL       AS presentCheck,
  coalesce(null, 'N/A')  AS fallback;
~~~

Conceptual results:

| Expression | Result |
| --- | --- |
| `null = null` | `null` |
| `null IS NULL` | `true` |
| `null IS NOT NULL` | `false` |
| `coalesce(null, 'N/A')` | `'N/A'` |
| `'x' <> null` | `null` |
| `1 + null` | `null` |

A frequent bug is checking `WHERE o.trackingCode = null`. In Cypher, comparing with `=`/`<>` against `null` does not yield Boolean `true`; always use **`IS NULL` and `IS NOT NULL`**.

### 6.1. Three-Valued Logic

Examples:

~~~cypher
RETURN
  (true AND null)   AS a,
  (false AND null)  AS b,
  (true OR null)    AS c,
  (false OR null)   AS d,
  (NOT null)        AS e;
~~~

| Expression | Result |
| --- | --- |
| `true AND null` | `null` |
| `false AND null` | `false` |
| `true OR null` | `true` |
| `false OR null` | `null` |
| `NOT null` | `null` |

In a `WHERE` filter, only rows evaluating to **`true`** pass; both `false` and `null` are discarded. That is why `WHERE o.status = 'PAID'` after `WITH` drops customers without orders.

### 6.2. Proper Filter Patterns for Nullable Properties

~~~cypher
// Only Orders with trackingCode:
MATCH (o:Order {tenantId: 'shop-a'})
WHERE o.trackingCode IS NOT NULL
RETURN o.orderId, o.trackingCode;
~~~

~~~cypher
// Orders missing trackingCode:
MATCH (o:Order {tenantId: 'shop-a'})
WHERE o.trackingCode IS NULL
RETURN o.orderId;
~~~

In the sample data, O-101 has `trackingCode`; O-102 and O-103 do not. When a property is absent, `o.trackingCode` evaluates to `null`. A supported **property existence constraint** can reject missing values at write time, though constraint features vary by Neo4j edition.

### 6.3. `NOT o.status = 'PAID'` Differs from "Status Is Not PAID"

If `o` or `o.status` is null:

~~~cypher
RETURN NOT (null = 'PAID') AS notPaid;
// null, not true
~~~

To accept missing statuses explicitly, state the contract clearly:

~~~cypher
MATCH (o:Order {tenantId: 'shop-a'})
WHERE o.status IS NULL OR o.status <> 'PAID'
RETURN o.orderId;
~~~

**Never silently treat a missing status as "unpaid".** When `status` is a mandatory business field, a missing property is a data error to detect, not a valid state for workflow transitions.

## 7. Missing Property, Missing Relationship, and Null Node Are Different

This query can produce identical `null` columns for entirely different reasons:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN o.orderId AS id,
       o.trackingCode AS trackingCode;
~~~

For Alice, O-101 has `trackingCode` while O-102 lacks it; both Orders exist. For Bob, `o` does not exist in the match, so both `id` and `trackingCode` are `null`. To distinguish them:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: $customerId
})
OPTIONAL MATCH (c)-[r:PLACED]->(o:Order)
RETURN c.customerId AS customerId,
       (o IS NOT NULL) AS hasOrder,
       (r IS NOT NULL) AS hasPlacedRelationship,
       (o.trackingCode IS NOT NULL) AS hasTrackingCode,
       o.orderId AS orderId,
       o.trackingCode AS trackingCode;
~~~

| Customer | hasOrder | hasPlacedRelationship | hasTrackingCode |
| --- | --- | --- | --- |
| Bob | `false` | `false` | `false` |
| Alice/O-101 | `true` | `true` | `true` |
| Alice/O-102 | `true` | `true` | `false` |

Returning only `trackingCode` without `hasOrder`/`orderId` leaves clients unable to tell "no Order" from "Order has no tracking code yet". APIs must expose enough fields to express presence cleanly.

### 7.1. Properties on Relationships Can Also Be Missing

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-1'
})
OPTIONAL MATCH (c)-[r:PLACED]->(o:Order)
RETURN o.orderId AS orderId,
       r.channel AS orderChannel,
       (r IS NOT NULL) AS relationshipExists,
       (r.channel IS NOT NULL) AS channelExists;
~~~

O-101 returns `channel='WEB'`, while O-102 has `r` present yet `r.channel` absent. Never conflate "channel was not recorded on the edge" with "the edge does not exist".

### 7.2. Neo4j Does Not Store Null Properties Like Document Fields

If an optional property exists and code runs:

~~~cypher
MATCH (o:Order {
  tenantId: 'shop-a', orderId: 'O-101'
})
SET o.trackingCode = null
RETURN o.trackingCode;
~~~

Neo4j treats setting a property to `null` as **deleting the property**. Unlike MongoDB documents—which can distinguish an **absent field** from a field holding BSON `null`—a graph does not store null properties. If the application needs three states ("not yet provided", "confirmed not applicable", "assigned"), do not pack all three into one nullable property.

Model an explicit **status** instead:

~~~text
trackingStatus = NOT_REQUESTED | NOT_APPLICABLE | ASSIGNED
trackingCode   = present only when ASSIGNED
~~~

Sometimes modeling a **status node/relationship** fits the graph better than many nullable properties, though adding nodes introduces traversal and management overhead; pick based on access patterns and invariants.

### 7.3. `properties(n)` and `keys(n)` for Data Inspection

~~~cypher
MATCH (o:Order {
  tenantId: 'shop-a', orderId: 'O-102'
})
RETURN keys(o) AS presentKeys,
       properties(o) AS presentProperties;
~~~

`keys(o)` lists property keys physically present; `properties(o)` returns the property map. Useful for analyzing legacy data and migrations, yet never expose `properties(o)` directly in public APIs where it could leak sensitive internal fields outside the DTO contract.

## 8. `coalesce` and Defaults: Display Values vs. Data Truth

`coalesce(a, b, c)` picks the first non-null argument. Display example:

~~~cypher
MATCH (o:Order {tenantId: 'shop-a'})
RETURN o.orderId AS orderId,
       coalesce(o.trackingCode, 'Not assigned') AS trackingDisplay
ORDER BY orderId;
~~~

O-102 and O-103 receive `'Not assigned'`. This is a **derived display string**, not a value stored by Neo4j on the node.

### 8.1. Coalesce Does Not Conjure an Optional Node

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-2'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN coalesce(o.orderId, 'NO_ORDER') AS orderIdView;
~~~

Bob receives `'NO_ORDER'`. Yet if an `Order` exists while missing `orderId`, the expression **also** returns `'NO_ORDER'`. Never use fallback strings to tell apart missing relationships, key-less nodes, and unassigned IDs.

Better:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-2'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN (o IS NOT NULL) AS hasOrder,
       o.orderId AS orderId;
~~~

Java can populate a DTO with `hasOrder` and a nullable `orderId`, or return an empty Orders list in the Customer DTO.

### 8.2. API Defaults Must Preserve Type and Meaning

Never return:

~~~json
{"orderCount": null}
~~~

merely because no orders exist when the contract defines `orderCount` as a count starting at `0`. Conversely, when `paidAt` does not exist yet, `0` or epoch time is not a valid payment timestamp. Guidelines:

- **Counts:** normally `0` when zero related items exist.
- **Lists:** normally `[]` when the root node exists with zero elements.
- **Timestamps or optional scalars:** JSON `null` when absent; never fabricate values.
- **Missing root node:** return NotFound, not a defaulted DTO.

## 9. Checking Presence or Absence of Relationships with `EXISTS` Subqueries

If you only need "does the customer have at least one PAID order?", you do not need to expand every Order into rows and count them:

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
RETURN c.customerId AS customerId,
       EXISTS {
         MATCH (c)-[:PLACED]->(o:Order)
         WHERE o.tenantId = c.tenantId
           AND o.status = 'PAID'
       } AS hasPaidOrder
ORDER BY customerId;
~~~

| customerId | hasPaidOrder |
| --- | --- |
| `cust-1` | `true` |
| `cust-2` | `false` |
| `cust-3` | `true` |

`EXISTS { ... }` is a Boolean expression checking whether the inner pattern matches **at least one row**; it is not an `OPTIONAL MATCH` returning optional nodes. Outer variables like `c` are visible inside to **correlate** per customer, while newly introduced variables stay scoped inside the subquery.

### 9.1. Finding Customers **Without Orders**

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
WHERE NOT EXISTS {
  MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.tenantId = c.tenantId
}
RETURN c.customerId AS customerWithoutOrder;
~~~

Returns only `cust-2` on the sample dataset.

Compare with:

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = c.tenantId
WITH c, o
WHERE o IS NULL
RETURN c.customerId;
~~~

Both return the same results on simple data, yet `NOT EXISTS` directly expresses **negating pattern existence**. When a node has many relationships, expanding all edges only to filter afterward can yield a heavier plan. Choose using `PROFILE` and workload benchmarks.

### 9.2. Avoid Confusing "Has No PAID Order" with "Has an Unpaid Order"

These are **two different requirements**:

~~~cypher
// A. Customers with ZERO PAID Orders:
MATCH (c:Customer {tenantId: 'shop-a'})
WHERE NOT EXISTS {
  MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.status = 'PAID' AND o.tenantId = c.tenantId
}
RETURN c.customerId;
~~~

~~~cypher
// B. Customers with AT LEAST ONE non-PAID Order:
MATCH (c:Customer {tenantId: 'shop-a'})
WHERE EXISTS {
  MATCH (c)-[:PLACED]->(o:Order)
  WHERE o.status <> 'PAID' AND o.tenantId = c.tenantId
}
RETURN c.customerId;
~~~

On our sample data, **A** returns Bob; **B** returns Alice (because Alice has `NEW` order O-102) even though Alice also has a `PAID` order. This is the difference between **`NOT EXISTS(PAID)`** and **`EXISTS(NOT PAID)`**—never rewrite one into the other casually in security or promotion rules.

### 9.3. Tenant Checks Inside EXISTS Remain a Security Boundary

When `EXISTS` links Customer and Order, enforce Order's tenant scope—e.g., `o.tenantId = c.tenantId` if both nodes carry tenant IDs. **Never assume that because Customer belongs to `shop-a`, every linked Order also belongs to `shop-a`**: legacy bugs or faulty writes can create cross-tenant edges. Guard read queries, write paths, and anomalous-data tests.

## 10. Counting and Collecting Lists: `count(*)` vs. `count(o)`

For Bob:

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: 'cust-2'
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId AS customerId,
       count(*) AS rowCount,
       count(o) AS orderCount,
       collect(o.orderId) AS orderIds;
~~~

Results:

| customerId | rowCount | orderCount | orderIds |
| --- | ---: | ---: | --- |
| `cust-2` | 1 | 0 | `[]` |

Explanation:

- `count(*)` counts **rows**, including the null-extended row `o = null` from `OPTIONAL MATCH`.
- `count(o)` counts **non-null `o` values**, yielding `0`.
- `collect(o.orderId)` collects non-null values; for Bob it yields an **empty list**.

Using `count(*)` for order count would falsely give Bob **1 phantom order**. Choose `count(o)` or `count(DISTINCT o)` depending on traversal paths and possible duplicate edges.

### 10.1. Collecting Each Customer's Orders into a List

~~~cypher
MATCH (c:Customer {
  tenantId: 'shop-a', customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = c.tenantId
WITH c, o
ORDER BY o.orderId
RETURN c.customerId AS customerId,
       collect(o {
         .orderId, .status, .trackingCode
       }) AS orders;
~~~

Conceptual output:

~~~json
{
  "customerId": "cust-2",
  "orders": []
}
~~~

For Alice, `orders` is a list of two maps (O-101 and O-102). `collect(null)` yields `[]`, so a customer with zero orders still receives a record containing an empty list. If the root Customer does not exist, **there is no `c` group to return**, so the query produces 0 records.

**Warning:** running `collect` on a customer with millions of Orders builds a massive in-memory list in both Neo4j and Java. For large lists, **paginate by order key/time** with limits rather than collecting everything and slicing in Java.

### 10.2. Two Independent OPTIONAL MATCHes Multiply Rows

Suppose a Customer has 2 Orders and 3 Contacts:

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
OPTIONAL MATCH (c)-[:HAS_CONTACT]->(contact:Contact)
RETURN c.customerId,
       count(o) AS orderCount,
       count(contact) AS contactCount;
~~~

For that customer, Cypher produces **2 × 3 = 6 rows**, inflating both `count(o)` and `count(contact)` to 6. This is **row multiplication** from combining two independent one-to-many branches in the same row stream.

Fix:

~~~cypher
MATCH (c:Customer {tenantId: 'shop-a'})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WITH c, count(DISTINCT o) AS orderCount
OPTIONAL MATCH (c)-[:HAS_CONTACT]->(contact:Contact)
RETURN c.customerId AS customerId,
       orderCount,
       count(DISTINCT contact) AS contactCount;
~~~

`DISTINCT` avoids double-counting nodes multiplied by traversal; `WITH` aggregates Orders before expanding Contacts. Note `DISTINCT` and aggregations carry overhead; for very large independent collections, consider **separate subqueries** or projections to keep cardinality controlled.

### 10.3. Distinguish Empty Lists from Missing Properties in JSON

`collect(...) = []` means **the list query ran and found zero matching items**. `null` on `shippingCity` means "no value exists for this scalar field". Never turn every missing field into `[]`, because scalar fields like customer name or payment timestamp are not lists.

## 11. Neo4j Java Driver: 0 Records vs. a Record Containing `null`

In the Neo4j Java Driver, queries return a `Result` of `Record`s. A `Record` can hold `Value`s that are null under Cypher semantics. Never collapse these two cases:

~~~text
MATCH Customer finds nothing
  -> Result has 0 Records

MATCH Customer finds node
OPTIONAL MATCH Order finds nothing
  -> Result has 1 Record, Value of o = NULL
~~~

Java Driver 5.x example:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

public final class Neo4jReadDemo {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");
        if (uri == null || user == null || password == null) {
            throw new IllegalArgumentException("Neo4j configuration required");
        }

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password));
             Session session = driver.session(
                 SessionConfig.forDatabase("neo4j"))) {

            var rows = session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
                    RETURN c.customerId AS customerId,
                           o.orderId AS orderId
                    ORDER BY orderId
                    """,
                    Map.of("tenantId", "shop-a", "customerId", "cust-2"))
                  .list()
            );

            // Bob: rows.size() == 1 and orderId is Neo4j NULL.
            // Missing Customer: rows.isEmpty() == true.
            System.out.println("rows: " + rows.size());
        }
    }
}
~~~

`Driver` should be created **once per application lifecycle** and shared across threads; `Session` is a short-lived unit of work, closed properly and **never shared concurrently across threads**. Opening and closing `Driver` inside `main` is just for standalone illustration, not for per-request connections.

### 11.1. Reading Nullable Values Safely

~~~java
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Value;
import java.util.Map;

Result result = tx.run("""
    MATCH (c:Customer {
      tenantId: $tenantId, customerId: $customerId
    })
    OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
    RETURN c.customerId AS customerId,
           o AS orderNode,
           o.orderId AS orderId
    """, Map.of("tenantId", tenantId, "customerId", customerId));

if (!result.hasNext()) {
    // No root Customer matched tenant + ID.
} else {
    Record record = result.next();
    Value orderNode = record.get("orderNode");
    if (orderNode.isNull()) {
        // Customer exists without an Order on this row.
    } else {
        // Order exists. Property itself may still be null.
        Value orderId = record.get("orderId");
        String id = orderId.isNull() ? null : orderId.asString();
    }
}
~~~

This snippet assumes execution **inside a transaction callback `tx`** and demonstrates inspecting one `Record`; if a Customer has multiple Orders, iterate the full `Result` or aggregate in Cypher rather than calling `next()` once and silently dropping remaining orders.

**Never call `record.get("orderNode").asNode()` when `isNull() == true`**: converting a Neo4j NULL to a Node or String throws an exception. Likewise, projecting only `orderId` leaves `null` ambiguous unless you also project a node/flag indicating whether the entity exists.

### 11.2. Mapping Results into Explicit DTO Contracts

APIs typically want:

~~~json
{
  "customerId": "cust-2",
  "orders": []
}
~~~

Instead of returning raw records with `orderId=null`, collect the list in Cypher and map to Java DTOs:

~~~java
import java.util.List;

record OrderSummary(String orderId, String status) {}
record CustomerOrders(String customerId, List<OrderSummary> orders) {}
~~~

Adapter example:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

final class CustomerGraphReader {
    private final Driver driver;

    CustomerGraphReader(Driver driver) {
        this.driver = driver;
    }

    Optional<CustomerOrders> findCustomerOrders(
            String tenantId, String customerId) {
        String cypher = """
            MATCH (c:Customer {
              tenantId: $tenantId, customerId: $customerId
            })
            OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
            WHERE o.tenantId = c.tenantId
            WITH c, o
            ORDER BY o.orderId
            RETURN c.customerId AS customerId,
                   collect(o{.orderId, .status}) AS orders
            """;

        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                Result result = tx.run(cypher,
                    Map.of("tenantId", tenantId,
                           "customerId", customerId));
                if (!result.hasNext()) {
                    return Optional.<CustomerOrders>empty();
                }

                // With unique business keys, query returns one aggregate
                // row per Customer. Duplicate nodes are a data error.
                Record record = result.single();
                List<OrderSummary> orders = new ArrayList<>();
                List<Map<String, Object>> rawOrders =
                    record.get("orders").asList(value -> value.asMap());

                for (Map<String, Object> raw : rawOrders) {
                    String id = (String) raw.get("orderId");
                    String status = (String) raw.get("status");
                    if (id == null) {
                        throw new IllegalStateException(
                            "Order missing business ID");
                    }
                    orders.add(new OrderSummary(id, status));
                }
                return Optional.of(new CustomerOrders(
                    record.get("customerId").asString(), orders));
            });
        }
    }
}
~~~

Explanation:

- The Customer `MATCH` determines **NotFound**. When absent in the tenant, return `Optional.empty()`.
- `OPTIONAL MATCH` keeps Customer without Orders; `collect(...)` yields an empty list.
- `WHERE o.tenantId = c.tenantId` stays inside the optional pattern to prevent returning another tenant's Order.
- If an Order exists without `status`, the adapter keeps `status = null` (or throws if domain-required), **never** pretending the Order doesn't exist.
- `Result.single()` is valid only when Customer keys are unique; if duplicates exist, throwing is far better than silently picking one.
- Results are **materialized and mapped inside the callback**; never return raw `Result` after closing the session.

This Java uses Java 17 `record`s and Java 17/Neo4j Driver 5.x syntax. Real projects should centralize type mappers, validation, and metrics rather than duplicating null-handling logic across controllers.

### 11.3. Never Turn All Driver Exceptions into Optional.empty

~~~java
try {
    return reader.findCustomerOrders(tenantId, customerId);
} catch (Exception ignored) {
    return Optional.empty(); // WRONG
}
~~~

If the connection drops, the cluster loses quorum, Cypher syntax is broken, or mapping fails, returning `Optional.empty()` makes the API **return a fake 404**. For authoritative reads, that is a severe bug. Classify `NotFound`, `BadInput`, `AccessDenied`, `DataIntegrityError`, `TransientFailure`, and uncertain outcomes separately.

## 12. Preserving Optional Data Across Multiple Levels in Java

Suppose an API needs an Order along with its Address if present. Put `MATCH` on `Order` since Order is the root entity:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId AS orderId,
       o.status AS status,
       a.city AS shippingCity,
       (a IS NOT NULL) AS hasShippingAddress;
~~~

If O-102 exists without an Address, the query returns:

~~~json
{
  "orderId": "O-102",
  "status": "NEW",
  "shippingCity": null,
  "hasShippingAddress": false
}
~~~

If `Order` does not exist for that tenant/key, the query returns **0 records**. In Java:

~~~java
record OrderDetails(
    String orderId,
    String status,
    String shippingCity,
    boolean hasShippingAddress
) {}

Optional<OrderDetails> loadOrder(
        org.neo4j.driver.TransactionContext tx,
        String tenantId, String orderId) {
    var result = tx.run("""
        MATCH (o:Order {
          tenantId: $tenantId, orderId: $orderId
        })
        OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
        RETURN o.orderId AS orderId,
               o.status AS status,
               a.city AS shippingCity,
               (a IS NOT NULL) AS hasAddress
        """, Map.of("tenantId", tenantId, "orderId", orderId));

    if (!result.hasNext()) return Optional.empty();
    var record = result.single();
    var city = record.get("shippingCity");
    return Optional.of(new OrderDetails(
        record.get("orderId").asString(),
        record.get("status").asString(),
        city.isNull() ? null : city.asString(),
        record.get("hasAddress").asBoolean()
    ));
}
~~~

This assumes **at most one Address per Order** and mandatory `status`. If two `SHIPS_TO` edges exist, `Result.single()` throws—signaling a data-integrity/modeling issue to repair, not something to mask with `LIMIT 1`. To select an active address, model `effectiveFrom`/`isCurrent` with supporting queries and constraints.

### 12.1. Avoiding Redundant Booleans When Modeling Nested DTOs

If the API contract models `shippingAddress` as a nullable object, it can return:

~~~json
{
  "orderId": "O-102",
  "shippingAddress": null
}
~~~

or:

~~~json
{
  "orderId": "O-101",
  "shippingAddress": {
    "city": "Da Nang"
  }
}
~~~

Returning only `shippingCity=null` cannot distinguish "Address exists without city" from "no Address yet". A nullable **`Address` entity DTO** expresses this distinction cleanly when callers care.

### 12.2. Do Not Leak an Open Result Outside Its Transaction

Neo4j Driver `Result` is cursor/stream-backed and must be consumed/mapped **while the session and transaction are still active**. Never return a raw `Result` to a controller after closing `Session` in the repository, as lazy records may fail to stream. For large bounded datasets, use explicit streaming scopes or pagination rather than `list()`.

## 13. Checking Missing Relationships Without Accidentally Creating Nodes

A business requirement:

> Create a `PLACED` relationship between Customer and Order when both valid nodes exist, without creating a new Customer or Order merely because the link was missing.

First **MATCH both root nodes**:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId, customerId: $customerId
})
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MERGE (c)-[r:PLACED]->(o)
RETURN c.customerId AS customerId,
       o.orderId AS orderId,
       type(r) AS relationshipType;
~~~

If either Customer or Order is absent, `MATCH` drops the row so `MERGE` never runs for that pair. This fits use cases prohibiting **implicit stub-node creation**.

**Never** write:

~~~cypher
OPTIONAL MATCH (c:Customer {
  tenantId: $tenantId, customerId: $customerId
})
OPTIONAL MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MERGE (c)-[:PLACED]->(o);
~~~

If `c` or `o` is null, `MERGE` cannot create a relationship involving null endpoints like an "optional link"; the statement fails. **Optional matching belongs to read logic**, never expecting `CREATE`/`MERGE` to accept null endpoints.

### 13.1. MERGE Differs from MATCH and OPTIONAL MATCH

| Cypher | When Pattern Is Not Found | Modifies Data? |
| --- | --- | --- |
| `MATCH` | Drops the row | No |
| `OPTIONAL MATCH` | Keeps row, fills `null` for unmatched variables | No |
| `MERGE` | Matches existing pattern or creates missing pattern per `MERGE` semantics | **Possibly** |

`MERGE` is not an enhanced `OPTIONAL MATCH`. Using `MERGE` on business keys lacking unique constraints allows concurrent requests to insert unwanted records. With MongoDB as the order source of truth, node and edge writes must follow event/operation IDs and domain transaction authority.

### 13.2. Deleting a Relationship Does Not Delete Nodes

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})-[r:SHIPS_TO]->(a:Address)
DELETE r;
~~~

This removes **the `SHIPS_TO` relationship** without deleting Order or Address. Afterward:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId, a.city;
~~~

Order remains with `a.city = null`. By contrast, `DETACH DELETE o` deletes the Order node and all of its attached edges—an **entirely different operation** requiring separate authorization, retention, and consistency policies.

## 14. Schema Constraints: Distinguishing Valid Optionality from Corrupt Data

Neo4j's property graph is flexible, yet critical identity fields should never be treated as optional. In multi-tenant models, declare **composite uniqueness constraints** on Customer and Order:

~~~cypher
CREATE CONSTRAINT customer_tenant_identity IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;

CREATE CONSTRAINT order_tenant_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

These protect **key uniqueness when values are present**, yet **do not force every Customer/Order node to carry all key properties** across all editions and constraint types. When both uniqueness and existence are required, evaluate **node key constraints** or property existence constraints for your **edition and version**; certain advanced constraints require Neo4j Enterprise.

### 14.1. Do Not Equate Uniqueness with Existence

Suppose a node `(:Customer {name:'NoId'})` lacks `customerId`. A plain uniqueness constraint may not block key-less records. If the Java adapter skips mandatory-ID validation, unqueryable nodes enter the graph.

If business rules dictate "every Customer must have `tenantId` and `customerId`", enforce it via **write validation plus supported schema constraints**. For genuinely optional fields like `phone`, `avatarUrl`, or `trackingCode`, allow absence and define clear presentation rules.

### 14.2. No Generic Relationship-Existence Constraint Replaces All Business Rules

A node uniqueness constraint does not mean:

- Every Customer must have an Order.
- Every Order has exactly one `SHIPS_TO`.
- Nobody can create a `PLACED` edge pointing across tenants.
- A Customer cannot have multiple `PLACED` edges to the same Order in all cases.

Relationship cardinality and cross-node invariants require **write transactions, authorization, command/event design, and tests**, never inferred from a single node index or constraint.

## 15. OPTIONAL MATCH Performance: Indexes, Row Counts, and Query Plans

`OPTIONAL MATCH` clarifies semantics, yet is not automatically cheap. Starting with an unconstrained `MATCH (c:Customer)` across the whole database and expanding multiple optional branches causes intermediate row counts to explode. Always **anchor the root node via keys/indexes**, traverse in the right direction, expand only required edges, and limit API responses.

### 15.1. Anchoring via Business Key

Good:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = c.tenantId
RETURN c.customerId, count(o) AS totalOrders;
~~~

With a composite index/unique constraint on `(tenantId,customerId)`, Neo4j locates **one specific Customer** and traverses only its `PLACED` edges instead of scanning all Customers.

Unsuitable for looking up a single customer:

~~~cypher
MATCH (c:Customer)
OPTIONAL MATCH (c)-[r]->(other)
WITH c, r, other
WHERE c.customerId = $customerId
RETURN c, r, other;
~~~

Expanding every relationship before filtering by ID inflates processed rows. The Cypher optimizer may reorder certain predicates, yet never rely on it rescuing poor query shapes; inspect the plan.

### 15.2. Using EXPLAIN and PROFILE

~~~cypher
EXPLAIN
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
RETURN c.customerId, o.orderId;
~~~

`EXPLAIN` prints the plan without executing the query body; `PROFILE` executes the query and reports per-operator rows and DB hits. For **write queries**, exercise extreme caution with `PROFILE` because it actually mutates data; the example above is read-only.

Inspect:

- Whether the plan uses `NodeIndexSeek` (or equivalent) to find Customer by identity.
- Whether it expands only `PLACED` rather than all relationship types.
- **Rows** before and after each `OPTIONAL MATCH`, checking for explosion across multiple one-to-many links.
- DB hits, memory, sorting/aggregation, traversal depth, and latency.
- Cost of `DISTINCT`, `collect`, and `ORDER BY` on high-degree sets.

### 15.3. Avoid Cramming an Entire Subgraph into One API Response

A customer with 100,000 Orders and 5 Addresses/Events per Order, even with a clean query, produces:

~~~text
1 Customer
 x 100000 Orders
 x 5 optional child records
 = 500000 intermediate rows (before aggregation)
~~~

A trailing `collect(DISTINCT ...)` buffers massive data in memory. In production:

1. Expose a dedicated endpoint/DTO for Customer summaries.
2. Paginate Orders by `createdAt/orderId` or a stable cursor backed by supporting indexes/ordering.
3. Expand only relationships the UI actually renders rather than the whole graph.
4. Use `EXISTS { ... }` for yes/no questions instead of expanding and counting every path.
5. For huge collections, consider subqueries or resilient read models/aggregations rather than pulling everything into Java in one Cypher call.

### 15.4. OPTIONAL MATCH Followed by Mandatory MATCH

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN c.customerId, o.orderId, a.city;
~~~

The final `MATCH` is mandatory, so Bob's `o=null` row is dropped anyway. Never write this when intending "return every Customer, with Order and Address if present". A single downstream `MATCH` changes semantics for the whole pipeline. Always read the entire query, not just the `OPTIONAL MATCH` line.

## 16. Tenant Isolation, Graph Integrity, and Authoritative Data Sources

In multi-tenant systems, filtering only the Customer by `tenantId` is insufficient if a write bug linked it to another tenant's Order. Read queries must **scope both source and target nodes**:

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN c.customerId AS customerId,
       collect(o{.orderId, .status}) AS orders;
~~~

`$tenantId` must come from a verified authorization context. A client supplying `tenantId` in a query parameter does not prove permission to read that tenant.

### 16.1. Do Not Use OPTIONAL MATCH to Hide Broken Mandatory Links

Suppose business rules state:

> Every `PAID` Order must belong to exactly one Customer in the same tenant.

If:

~~~cypher
MATCH (o:Order {status: 'PAID'})
OPTIONAL MATCH (c:Customer)-[:PLACED]->(o)
RETURN o.orderId, c.customerId;
~~~

returns `c.customerId=null`, that is a **data-integrity incident**, not "a customer wasn't specified". Read adapters must distinguish **legitimately optional** fields from **invariant-mandatory** fields, alerting or raising errors accordingly. Keeping a row with `OPTIONAL MATCH` does not validate data integrity.

### 16.2. Neo4j Projections Can Lag Behind Authoritative Data

In this module, MongoDB may hold authoritative Orders, Redis holds caches, Cassandra holds history, and Neo4j holds the Customer–Order graph. Once MongoDB commits a new order, updating Neo4j happens **asynchronously** via events/outbox:

~~~text
MongoDB Order committed
          |
          v
     Event / outbox
          |
          +--> Redis cache
          +--> Cassandra read model
          +--> Neo4j Customer-[:PLACED]->Order
                           |
                           v
                    Projection lag
~~~

If a Neo4j query misses an Order or relationship right after a MongoDB commit, that does not prove the source Order is absent. When APIs need high-freshness confirmation of order state, query **the authoritative source** or expose freshness/lag metadata per contract; never turn graph projection lag into HTTP 404 "Order not found" when Neo4j is not the source of truth.

### 16.3. Optional Relationships Do Not Create Distributed Transactions

Application service example:

~~~java
// PSEUDOCODE: four calls not sharing a single transaction.
mongoOrders.create(order);
redisCache.put(orderView);
cassandraHistory.append(orderCreatedEvent);
neo4jGraph.linkCustomerToOrder(customerId, orderId);
~~~

Suppose MongoDB and Redis succeed while Neo4j times out: Neo4j may have executed `MERGE` and lost the reply. Retrying the entire method risks re-creating the Order and repeating side effects. Use **operation IDs, idempotent consumers, unique business keys, and store-scoped reconciliation**; `OPTIONAL MATCH` is a read construct, not a cross-store durability protocol.

### 16.4. Distinguish "No Access" from "Not Found" Without Unscoped Queries

This query:

~~~cypher
MATCH (o:Order {orderId: $orderId})
RETURN o.tenantId;
~~~

can leak another tenant's existence if IDs are not globally unique or callers lack access. Multi-tenant APIs must query within scope:

~~~cypher
MATCH (o:Order {
  tenantId: $authorizedTenantId,
  orderId: $orderId
})
RETURN o.orderId;
~~~

and return NotFound/Forbidden per security policy to avoid existence disclosure. Absence inside the caller's authorized scope **does not** prove no node exists in another tenant—nor should queries probe other tenants just to report the difference.

## 17. Java Transactions, Retries, and Uncertain Read Results

The Neo4j Java Driver provides **managed transactions** via `session.executeRead(...)` and `session.executeWrite(...)`. The driver may **retry callbacks** upon transient retryable failures. Callbacks should therefore:

- Perform only database work belonging to that transaction.
- Avoid external calls like email/payment with non-idempotent side effects.
- Avoid mutating shared external state across callback invocations.
- Consume and map `Result` before exiting the callback.
- Apply transaction timeouts and retry deadlines suited to the workload.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import java.util.Optional;

Optional<String> findCustomerName(
        Driver driver, String tenantId, String customerId) {

    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        return session.executeRead(tx -> {
            var rows = tx.run("""
                MATCH (c:Customer {
                  tenantId: $tenantId, customerId: $customerId
                })
                RETURN c.name AS name
                """, Map.of("tenantId", tenantId,
                           "customerId", customerId));

            if (!rows.hasNext()) return Optional.<String>empty();
            var name = rows.single().get("name");
            if (name.isNull()) {
                throw new IllegalStateException(
                    "Customer exists but name is missing");
            }
            return Optional.of(name.asString());
        });
    }
}
~~~

If Customer is missing, return `Optional.empty()`. If Customer exists yet lacks `name` (defined as required), **raise a data-integrity error**. If the Neo4j connection/query fails, let the exception propagate so the application classifies it rather than returning `Optional.empty()`.

### 17.1. Failed Read Queries Differ from MATCH Returning 0 Records

| Scenario | Signal | Handling |
| --- | --- | --- |
| `MATCH` Customer not found | Result has zero records | NotFound within readable scope |
| Customer present, optional edge missing | Record present; `Value.isNull()==true` | Valid optional absence per DTO |
| Customer present, mandatory property missing | Record present, field null | Data integrity / schema error |
| Bad Cypher syntax or mistyped label/property | Driver/Neo4j exception | Fix query/mapper; do not retry infinitely |
| Neo4j unavailable / timeout | Transient/connection/timeout error | Bounded retry if appropriate; never return 404 |
| Transaction retried | Callback runs multiple times | Avoid external side effects and mutable state |
| Projection has not received event yet | Record/link absent | Report freshness or consult authoritative source |

Neo4j Graph/Driver error codes and exception hierarchies vary across versions, so classify **using structured error codes/classes** rather than parsing English server messages to decide 404.

### 17.2. What If a MERGE Outcome Is Uncertain?

When Java sends `MERGE` and the server commits while the reply drops, the callback/transaction can fail or retry. Rely on **business-identity constraints, explicit patterns, and operation IDs** to avoid duplicating data or side effects:

~~~text
Neo4j write committed
   |
   +-- ACK lost -> Java sees timeout
   |
   +-- retry must inspect node/relationship
       by business key/operation ID, never generating
       a fresh UUID or resending emails blindly
~~~

`MERGE` helps avoid duplicate relationships matching the pattern in normal cases, yet **does not guarantee idempotency across MongoDB, Redis, and external side effects**. Enforce proper transaction boundaries and unique constraints.

### 17.3. Avoid Result.single() When Multiple Rows Can Return

`Result.single()` fits queries **designed to yield exactly one record**. With `MATCH Customer OPTIONAL MATCH Order`, a Customer may have N Orders. If N > 1, `single()` throws; calling `next()` and discarding the rest silently drops data.

Choose appropriately:

- Return `Result.list()` when results **are tightly bounded** and mapped inside the transaction.
- Stream `Result` within a clear lifecycle for larger bounded sets.
- Use `collect(...)` when returning one small list per Customer record.
- Use keyset pagination when Order counts are large.

Never slap on `LIMIT 1` just to silence `single()` when business rules require detecting duplicate links or returning all items.

## 18. Testing Missing Data and Optional Relationships

Java unit tests mocking `Result` verify mapping logic, yet **cannot verify** how Neo4j executes `OPTIONAL MATCH`, `WHERE`/`WITH`, `EXISTS`, and aggregations. Write **integration tests against a real Neo4j server** in an isolated database, with fixtures covering connected, disconnected, and corrupt data.

### 18.1. Contract Test Matrix

| Test Case | Fixture Data | Expected Outcome |
| --- | --- | --- |
| Root Customer absent | `missing-999` | Root `MATCH` yields **0 records**; API handles NotFound |
| Customer exists, no Orders | Bob | `OPTIONAL MATCH` yields **1 record**, `o=null`; DTO `orders=[]` |
| Customer with two Orders | Alice | Two rows if unaggregated; list of 2 with `collect` |
| Order without Address | O-102 | Order still appears, `a=null` in staged optional matches |
| Long single optional pattern | Alice with Orders with/without Address | Long pattern returns only full matches; distinct from staged |
| Missing Order property | O-102 lacks `trackingCode` | `o` present with `o.trackingCode=null`, not treated as no Order |
| Missing relationship property | O-102 `PLACED` lacks `channel` | `r` present with `r.channel=null` |
| `WHERE` attached to optional | Bob lacks PAID Orders | Bob still appears with null Order |
| `WITH ... WHERE` | Bob and Customers lacking PAID Orders | Rows with `o=null` dropped |
| `IS NULL` check | O-102/O-103 | Finds missing properties without `= null` |
| `EXISTS` relation present | Alice/Chi | `hasPaidOrder = true` |
| `NOT EXISTS` relation absent | Bob | Returns Bob if he has no tenant Orders |
| `NOT EXISTS(PAID)` vs. `EXISTS(NOT PAID)` | Alice has both PAID and NEW | Two logically distinct results |
| `count(*)` vs. `count(o)` | Bob | `1` vs. `0` |
| Two independent optionals | 2 Orders × 3 Contacts | Catches 6 intermediate rows, avoids double-counting |
| Cross-tenant relationship | Edge from `shop-a` to `shop-b` Order | Tenant-scoped query leaks zero cross-tenant data |
| Duplicate business key | Corrupt fixture with two Customers sharing key | Constraint or adapter catches it, never picks randomly |
| Two `SHIPS_TO` edges | One Order with two Addresses | Never silenced via `LIMIT 1` if invariant requires one |
| Neo4j connection timeout | Query fails to complete | Never turns into 404 or fake empty list |
| Projection lag | Order exists in MongoDB, absent in Neo4j | API distinguishes authoritative source from read model |

### 18.2. Integration Test for Bob and Missing Customer

Assuming the fixture from Section 1 is seeded **once** in an isolated test database. With JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

class OptionalRelationshipIntegrationTest {
    private final Driver driver; // Test fixture injects configured Driver.

    OptionalRelationshipIntegrationTest(Driver driver) {
        this.driver = driver;
    }

    @Test
    void existingCustomerWithoutOrderHasNullOptionalValue() {
        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {
            var values = session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
                    RETURN c.customerId AS customerId,
                           o AS orderNode
                    """, Map.of("tenantId", "shop-a",
                                 "customerId", "cust-2"))
                  .list()
            );

            assertEquals(1, values.size());
            assertEquals("cust-2",
                values.get(0).get("customerId").asString());
            assertTrue(values.get(0).get("orderNode").isNull());
        }
    }

    @Test
    void missingCustomerHasNoRecords() {
        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {
            var values = session.executeRead(tx ->
                tx.run("""
                    MATCH (c:Customer {
                      tenantId: $tenantId,
                      customerId: $customerId
                    })
                    OPTIONAL MATCH (c)-[:PLACED]->(o:Order)
                    RETURN c.customerId
                    """, Map.of("tenantId", "shop-a",
                                 "customerId", "missing-999"))
                  .list()
            );
            assertTrue(values.isEmpty());
        }
    }
}
~~~

This shows **assertion structure**, not complete JUnit/Testcontainers wiring. A full test creates/closes `Driver` per test lifecycle, seeds an isolated database, and avoids constructor injection unless a JUnit extension supplies it. With Spring Boot or Testcontainers, configure lifecycle per your stack while keeping the assertion semantics identical.

### 18.3. Testing Relationship Uniqueness

If an Order may have at most one Address:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN count(a) AS addressCount;
~~~

Expected per rule: `0` when absent, `1` when present, and `addressCount > 1` indicates an invariant violation. Note that if the root `Order` is missing and no grouping key is returned, pure aggregation can still return a single row with count `0` over an empty stream depending on query shape. **A count of 0 alone does not prove the Order exists.** Keep `o.orderId` as a grouping key or verify the root `MATCH` first.

Example:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:SHIPS_TO]->(a:Address)
RETURN o.orderId AS orderId,
       count(a) AS addressCount;
~~~

If the root Order is absent, no `o` group exists and zero records return; if the Order exists without an Address, it returns `addressCount=0`. This cleanly separates NotFound from empty optional links.

### 18.4. Fault Testing Scenarios

In staging:

1. Run a multi-row query and drop the connection mid-stream before Java finishes consuming `Result`; verify exception handling and cleanup.
2. Inject a transient error triggering a managed transaction callback retry; verify no emails or external side effects fire twice.
3. Simulate controlled projection lag between MongoDB and Neo4j; confirm the API does not mistake a missing edge for a missing source Order.
4. Seed a cross-tenant edge in a fault fixture and verify tenant-scoped queries never return the foreign node.
5. Race multiple clients running `MERGE` on the same business key; inspect constraint behavior, duplicates, and final graph state.

Never run destructive fault tests against production data; keep them strictly in isolated test environments with appropriate permissions.

## 19. Hands-On Exercise: Customer–Order–Address API

Design a Java service backed by Neo4j exposing:

~~~text
GET /customers/{customerId}/orders
GET /orders/{orderId}/shipping
GET /customers?hasPaidOrder=false
POST /customers/{customerId}/orders/{orderId}/link
~~~

Model:

~~~text
(Customer)-[:PLACED]->(Order)
(Order)-[:SHIPS_TO]->(Address)
(Customer)-[:HAS_CONTACT]->(Contact)
~~~

**Requirements:**

1. Build a fixture with **Alice (2 Orders)**, **Bob (0 Orders)**, **Chi (1 Order)**, O-101 with Address, O-102 without Address. Omit `trackingCode` on one Order and `channel` on one `PLACED` edge.
2. Write mandatory `MATCH` for Customer and `OPTIONAL MATCH` for `PLACED`. Record row counts for Alice, Bob, and a missing customer.
3. Write a query fetching every Order with its Address **without dropping Orders missing an Address**; contrast one long optional pattern against two staged optional patterns.
4. Write two queries filtering `PAID` Orders: one with `WHERE` right after `OPTIONAL MATCH`, one after `WITH`. Explain which Customers vanish.
5. Use `IS NULL` and `IS NOT NULL` to find Orders lacking tracking codes. Explain why `o.trackingCode = null` is wrong.
6. Return a `CustomerOrders` DTO with `orders=[]` for Bob, contrasting it with 404 when the Customer ID is missing.
7. Write `EXISTS { MATCH ... WHERE ... }` for `hasPaidOrder` and `NOT EXISTS` for Customers with zero Orders; test the difference between "has no PAID Order" and "has a non-PAID Order".
8. Test `count(*)`, `count(o)`, and `collect(o.orderId)` for Bob; explain `1, 0, []`.
9. Add three `HAS_CONTACT` links for Alice and run two independent `OPTIONAL MATCH`es; identify row multiplication and fix it via `WITH`/`DISTINCT` or subqueries.
10. Implement a Java Driver adapter using `session.executeRead`, `Result.hasNext()`, `Record.get()`, and `Value.isNull()`; keep NotFound, empty links, and missing properties distinct.
11. Intentionally create two Addresses for one Order to show why `Result.single()` is not a complete cardinality solution. Propose a real write invariant.
12. Add composite uniqueness constraints for `tenantId/customerId` and `tenantId/orderId`; explain why uniqueness does not enforce property existence on all nodes.
13. Create a cross-tenant relationship in tests; write queries scoping both anchor and target nodes; prove foreign Orders do not leak.
14. Run `EXPLAIN` and `PROFILE` on a read query; inspect index seeks, expansions, intermediate rows, and aggregation costs before and after tuning.
15. Simulate MongoDB holding a newly created Order before Neo4j receives the event; design API responses/freshness so projection lag is not reported as Order NotFound.
16. Add unit and integration tests for zero records, null-extended records, null properties, duplicate relationships, transient errors, and driver retries.

A strong solution does more than return right lists on complete data—it **preserves root nodes when edges are absent**, distinguishes **missing nodes/edges/properties**, avoids count inflation from row multiplication, prevents tenant leaks, and never masks Neo4j failures as "not found".

## 20. Key Principles and References

**`MATCH`** enforces mandatory patterns: unmatched rows are dropped. **`OPTIONAL MATCH`** keeps input rows and binds `null` to unmatched optional variables. A multi-hop pattern inside one `OPTIONAL MATCH` normally matches **all or nothing**; when stages are independently optional, split them to preserve partial matches.

**`WHERE` directly on `OPTIONAL MATCH`** filters candidate optional patterns while preserving unmatched root rows; **`WITH ... WHERE`** filters produced rows and can drop null-extended rows. Under three-valued logic, `null = null` is not true; use `IS NULL`/`IS NOT NULL`, and use `EXISTS`/`NOT EXISTS` when testing pattern existence.

**`count(*)` counts null-extended rows while `count(o)` skips nulls**, and `collect(null)` returns an empty list. Two independent `OPTIONAL MATCH`es over one-to-many links multiply rows; apply `DISTINCT`, `WITH`, and plan inspection.

In the Neo4j Java Driver, **Result with 0 Records** differs from **a Record containing a null Value**. Return `Optional.empty()` when the root entity is truly absent in authorized scope, return DTOs with empty lists when only relationships are missing, and surface errors when the database or mapper fails. Never convert Neo4j projection lag behind MongoDB or uncertain transaction retries into NotFound.

### Official Version-Verification References

- [Neo4j Cypher Manual — OPTIONAL MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/optional-match/).
- [Neo4j Cypher Manual — WHERE and predicate scoping](https://neo4j.com/docs/cypher-manual/current/clauses/where/).
- [Neo4j Cypher Manual — Working with null](https://neo4j.com/docs/cypher-manual/current/values-and-types/working-with-null/).
- [Neo4j Cypher Manual — EXISTS subqueries](https://neo4j.com/docs/cypher-manual/current/subqueries/existential/).
- [Neo4j Cypher Manual — Aggregating functions](https://neo4j.com/docs/cypher-manual/current/functions/aggregating/).
- [Neo4j Cypher Manual — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/).
- [Neo4j Java Driver Manual — Managed transactions](https://neo4j.com/docs/java-manual/current/transactions/).
- [Neo4j Cypher Manual — Query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/query-tuning/).

**Conclusion:** When graph data is incomplete, the right query is not one that "never returns null", but one that returns **the exact meaning of presence and absence**. Identify mandatory root entities, place optional relationships and filters in their proper stages, and map those distinctions faithfully into Java results and API contracts.
