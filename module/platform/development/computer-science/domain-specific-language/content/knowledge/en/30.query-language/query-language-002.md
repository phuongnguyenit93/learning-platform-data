# Data Selection and Projection

In a Domain-Specific Language (DSL) used for querying, users often need to retrieve a dataset from a source, determine which records meet a condition, and choose which pieces of information to return. Two core operations in this work are **selection** and **projection**.

Selection determines which elements or records are retained based on a condition. Projection determines which fields, expressions, or structures are included in the output. In many DSLs, selection is written with the keyword **where**, while projection is written with **select**. Specific syntax may vary, but the semantic distinction remains crucial.

For example, an order query might fetch paid orders whose total exceeds a threshold, and then return only the order ID, creation timestamp, and total:

~~~text
from Order as order
where order.status == PAID
  and order.total > minimumTotal
select {
  order.id,
  order.createdAt,
  order.total
}
~~~

`Where` filters the `Order` set by condition; `select` constructs a new result shape containing only the three requested fields. Mixing up these two responsibilities can make queries hard to read, return excess data, or distort meaning when composed with other operations.

This lesson covers selecting records, projecting fields and expressions, aliasing, constructing structured results, handling nulls and collections, understanding query operator ordering, distinguishing projection from filtering, optimizing queries, controlling sensitive data, and testing results.

## 1. What Are Selection and Projection?

Selection and projection are two fundamental transformations over data.

- **Selection:** retains records that satisfy a predicate.
- **Projection:** constructs an output from one or more fields or expressions of a record.

Suppose the data source has an `Order` table:

| id | status | customerId | total | createdAt |
| --- | --- | --- | ---: | --- |
| O-101 | PAID | C-1 | 250000 | 2026-01-10 |
| O-102 | PENDING | C-2 | 120000 | 2026-01-11 |
| O-103 | PAID | C-3 | 90000 | 2026-01-12 |
| O-104 | CANCELLED | C-1 | 400000 | 2026-01-13 |

Selection with the condition `status == PAID` retains `O-101` and `O-103`.

Projection choosing `id` and `total` keeps only those two fields from each record.

Combining both:

~~~text
from Order
where status == PAID
select { id, total }
~~~

Result:

| id | total |
| --- | ---: |
| O-101 | 250000 |
| O-103 | 90000 |

### 1.1. Selection Does Not Necessarily Change Record Structure

Selection typically preserves the source element type, reducing only the number of elements in the result set.

If the source is `List<Order>`, after selection it remains a collection of `Order`, potentially with fewer elements.

### 1.2. Projection Usually Changes the Result Type

Projection can transform an `Order` into a new record containing only `id` and `total`:

~~~text
Order -> OrderSummary
~~~

The result type can be a tuple, anonymous record, DTO, map, object, or a DSL-defined type.

### 1.3. The Two Operations Compose

A query typically takes the form:

~~~text
source
  -> selection
  -> projection
~~~

However, actual semantics also depend on grouping, ordering, distinct, pagination, joins, and how the runtime optimizes the pipeline.

## 2. Basic Query Syntax

A query DSL may provide a general structure:

~~~text
from Source
where Predicate
select Projection
~~~

Where:

- **from** identifies the data source and a variable name representing the current element.
- **where** contains a Boolean expression deciding whether to keep or discard an element.
- **select** describes the output constructed from each remaining element.

For example:

~~~text
from Customer as customer
where customer.active == true
select {
  customer.id,
  customer.name
}
~~~

If the DSL supports implicit/default aliases, it can be written more concisely:

~~~text
from Customer
where active == true
select { id, name }
~~~

Shorthand syntax is clear only when name scopes are unambiguous. For queries with joins or multiple sources, explicit aliases should be used.

### 2.1. Query Expressions and Query Statements

A query expression returns a value, typically a collection:

~~~text
let activeCustomers =
  from Customer
  where active == true
  select { id, name }
~~~

A query statement can be used as a standalone statement to generate a report, export data, or pass results to a workflow step.

Whether expression or statement, the result type and evaluation time must be specified.

### 2.2. Source Aliases

An alias names the element currently being examined:

~~~text
from Order as order
where order.total > 100000
select order.id
~~~

Aliases help distinguish sources and clarify the receiver when accessing properties.

### 2.3. Expressions in Projection

Projection can contain direct fields, literals, operations, pure function calls, or conditional expressions:

~~~text
select {
  order.id,
  totalWithTax: order.total * taxRate,
  isHighValue: order.total >= threshold
}
~~~

Every expression must be type-checked and evaluated according to the DSL's semantics.

## 3. Distinguishing Selection from Other Query Operations

A query pipeline may consist of multiple transformations. It is important to understand each operation's exact role.

| Operation | Purpose | Example |
| --- | --- | --- |
| Source | Choose the input source | from Order |
| Selection | Filter elements by condition | where total > 0 |
| Projection | Select or compute output fields | select { id, total } |
| Ordering | Sort results | order by createdAt desc |
| Distinct | Remove duplicate results | distinct |
| Grouping | Group elements by key | group by customerId |
| Pagination | Limit a slice of results | limit 20 offset 40 |
| Join | Combine multiple sources | join Customer |

Some DSLs merge or rename operators. What matters is keeping semantic boundaries intact: filtering records is not selecting fields, and sorting is not grouping.

### 3.1. Selection Is Not Projection

`Where` answers "which records are kept?". `Select` answers "how is each record represented in the result?".

For example:

~~~text
from Customer
where countryCode == "VN"
select { id, name }
~~~

This does not mean only selecting the `countryCode` field. The `countryCode` condition only decides which records are retained.

### 3.2. Projection Is Not Update

Projection creates a new result; it does not modify the source record.

~~~text
select {
  displayName: customer.firstName + " " + customer.lastName
}
~~~

`displayName` is a computed output field. It is not automatically written back to `Customer`.

### 3.3. Selection Is Not Authorization

A condition like `ownerId == currentUser.id` can filter data per user, but should not be treated as the sole security boundary. The system must enforce authorization at an authoritative data access layer or service.

## 4. Selection Predicates

A predicate is an expression evaluating to a Boolean or a conditional type according to DSL conventions. Each source element is evaluated against the predicate to decide whether to retain it.

For example:

~~~text
where order.total >= 500000
~~~

The predicate references the current record via the alias `order`.

### 4.1. Comparisons

Common comparison operators:

~~~text
price > minimum
quantity >= 1
status == PAID
region != "UNKNOWN"
createdAt < cutoff
~~~

Comparison rules must be defined per data type. Comparing `Decimal`, `Date`, `String`, and enums may have different semantics.

### 4.2. Boolean Logic

Conditions can be combined with AND, OR, and NOT:

~~~text
where status == PAID
  and total >= minimum
  and not archived
~~~

Precedence and short-circuiting must be defined. Parentheses clarify intent:

~~~text
where (status == PAID or status == CONFIRMED)
  and total >= minimum
~~~

### 4.3. Membership

Checks whether a value belongs to a set:

~~~text
where status in [PAID, CONFIRMED]
~~~

The right-hand set can be a literal, variable, or another query result. Handling of null and empty collections must be specified.

### 4.4. Range

Checks whether a value lies within a range:

~~~text
where total between 100000 and 500000
~~~

Whether the endpoints are inclusive must be defined. An equivalent form might be:

~~~text
where total >= 100000 and total <= 500000
~~~

### 4.5. String Predicates

Some DSLs support:

~~~text
where name startsWith "Nguyen"
where email contains "@example.org"
where code matches "[A-Z]{3}-[0-9]+"
~~~

String functions must specify case sensitivity, Unicode normalization, and pattern semantics. Behavior should not depend on the host machine's locale.

### 4.6. Reusable Predicates

Frequently used conditions can be given names:

~~~text
predicate isActiveCustomer(customer: Customer) {
  customer.active and customer.deletedAt == null
}

from Customer as customer
where isActiveCustomer(customer)
select { customer.id, customer.name }
~~~

Named predicates express domain rules and avoid duplicating conditions across queries. Predicates must have pure semantics if they are to participate in query optimization.

## 5. Combining Multiple Conditions and Short-Circuiting

A selection may contain multiple predicates:

~~~text
where order.status == PAID
  and order.total > minimumTotal
  and order.customer.active
~~~

### 5.1. Evaluation Order

If predicates are pure and free of side effects, the runtime can optimize evaluation order within semantic bounds. If a predicate can call a service or throw errors, reordering can alter behavior.

For example:

~~~text
where customer != null
  and customer.active
~~~

If AND short-circuits left-to-right, accessing `customer.active` occurs only when `customer` is non-null.

Reversing the order:

~~~text
where customer.active
  and customer != null
~~~

may trigger a null error before the second condition is checked.

### 5.2. Parentheses and Precedence

Do not rely on memory for precedence when an expression mixes AND and OR:

~~~text
where status == PAID
  or status == CONFIRMED
  and total > minimum
~~~

If AND has higher precedence than OR, this is equivalent to:

~~~text
where status == PAID
  or (status == CONFIRMED and total > minimum)
~~~

If the intent is that both statuses must satisfy `total`, write:

~~~text
where (status == PAID or status == CONFIRMED)
  and total > minimum
~~~

### 5.3. Predicates That Can Error

A predicate can raise errors when:
- Accessing a property on null.
- Type conversion fails.
- Calling an invalid function.
- Dividing by zero.
- Accessing unauthorized data.

The DSL must specify whether the query aborts completely, discards the record, returns a diagnostic, or propagates the error according to policy. Errors should not silently become false, as that can mask data corruption.

### 5.4. Null in Predicates

Some systems use three-valued logic: true, false, and unknown. For instance, comparing null with 5 may yield unknown rather than false.

If a DSL uses three-valued logic, `where` must specify whether only true retains a record or if another rule applies. If using two-valued Boolean logic, null semantics must be clearly documented.

## 6. Direct Field Projection

The simplest projection returns one or more existing fields.

~~~text
from Customer as customer
select {
  customer.id,
  customer.name,
  customer.email
}
~~~

The result can be a collection of `CustomerSummary` or anonymous records with three fields.

### 6.1. Selecting a Single Field

~~~text
from Customer as customer
select customer.email
~~~

The result is a collection of emails, no longer a collection of `Customer`.

### 6.2. Selecting Multiple Fields

~~~text
select {
  customer.id,
  customer.name
}
~~~

The result is typically a record or tuple with two components.

### 6.3. Field Order

If projection returns an ordered record, the field declaration order can affect serialization or tuple access. If the result is a named object, order may be purely presentational.

The DSL should specify whether projection field order is part of the contract.

### 6.4. Duplicate Field Names

If two sources both have an `id` field, projection needs aliases:

~~~text
select {
  customerId: customer.id,
  orderId: order.id
}
~~~

One field should not silently overwrite another simply because they share the same name.

### 6.5. Empty Projection

A projection with zero fields can be useful for queries that only count or check existence, though not every DSL allows it. If unsupported, the parser or validator should report a clear error.

## 7. Aliases in Projection

An alias names an output field. It is especially useful for computed expressions, colliding field names, or creating DTOs with stable schemas.

~~~text
select {
  orderId: order.id,
  totalWithTax: order.total * taxRate
}
~~~

### 7.1. Aliases for Expressions

Expressions usually lack natural field names:

~~~text
select {
  netAmount: order.total - order.discount,
  isLarge: order.total >= largeOrderThreshold
}
~~~

Aliases allow consumers to access results by stable names.

### 7.2. Alias Naming Rules

Aliases should:
- Be valid identifiers.
- Not collide with other fields in the same projection.
- Have contract-stable names.
- Not depend on how an expression is formatted.
- Match the target's serialization conventions.

### 7.3. Aliases and Source Field Names

When projecting a field directly, the DSL may default the output name to the field name. However, with multiple sources or expressions, explicit aliases avoid depending on name-inference heuristics.

### 7.4. Aliases Do Not Rename Source Data

`totalWithTax` in the result does not rename the `total` property on the `Order` entity. The alias exists only in the projection result.

## 8. Computed Projections

Projection can compute new values from source fields.

~~~text
from Order as order
select {
  order.id,
  subtotal: order.items.sum(item.price),
  tax: order.items.sum(item.price) * order.taxRate,
  grandTotal: order.total
}
~~~

### 8.1. Arithmetic Operations

Addition, subtraction, multiplication, division, and modulo can be used where supported by types:

~~~text
select {
  lineTotal: item.unitPrice * item.quantity,
  discounted: item.unitPrice * (1 - item.discountRate)
}
~~~

For `Decimal`, the runtime must preserve precision and scale per DSL semantics. Monetary arithmetic should not fall back to imprecise floating-point math.

### 8.2. Conditional Expressions

Projection can produce labels or classifications:

~~~text
select {
  order.id,
  priority: if order.total >= 1000000 then "HIGH" else "NORMAL"
}
~~~

The types of the `then` and `else` branches must be compatible. If one returns `String` and the other returns `Integer`, the DSL must apply a union/common-type rule or report a type error.

### 8.3. Function Calls

Pure functions can be used for normalization or computation:

~~~text
select {
  normalizedEmail: lower(trim(customer.email)),
  displayName: formatName(customer.firstName, customer.lastName)
}
~~~

If a function has side effects, the query engine must decide whether to permit calling it in projection. Generally, projections should avoid write actions or non-deterministic service calls so results stay predictable and optimizable.

### 8.4. Literals and Constants

Constant values can be added to every record:

~~~text
select {
  order.id,
  source: "PORTAL",
  schemaVersion: 2
}
~~~

Literals can be useful when shaping payloads to match a contract. However, static defaults across all records can often be handled at the serializer or schema layer if semantics allow.

### 8.5. Dates and Times

Projection can compute dates or durations:

~~~text
select {
  order.id,
  orderAgeDays: daysBetween(order.createdAt, currentTime())
}
~~~

`currentTime` makes the result depend on evaluation time. For reproducibility, pass a clock or cutoff timestamp into the query context.

## 9. Projecting into New Records or Objects

A query often builds a dedicated result type rather than returning the source entity.

~~~text
type OrderSummary {
  id: OrderId
  customerName: String
  total: Decimal
  status: OrderStatus
}

from Order as order
join Customer as customer on customer.id == order.customerId
select OrderSummary {
  id: order.id,
  customerName: customer.name,
  total: order.total,
  status: order.status
}
~~~

### 9.1. Anonymous Projection

Some DSLs permit anonymous records:

~~~text
select {
  id: order.id,
  total: order.total
}
~~~

The result type can be inferred from the field names and types.

### 9.2. Named Projection Types

A named type allows sharing results across multiple queries, APIs, and services:

~~~text
projection OrderSummary {
  id: OrderId
  total: Decimal
}
~~~

Named projections establish an explicit contract that is easy to check for compatibility.

### 9.3. Constructor Projection

A DSL may invoke a constructor or factory:

~~~text
select new OrderSummary(
  order.id,
  order.total
)
~~~

Parameter ordering and types must be verified. Object-style named assignment is generally less brittle when fields are added.

### 9.4. Immutable Results

Projection results typically fit immutable structures well. This prevents consumers from mutating results and inadvertently affecting source objects if references are shared.

### 9.5. Projection and Entity Identity

A projection does not necessarily preserve entity identity or lifecycle. An `OrderSummary` is merely data for presentation or transfer. It should not be passed to operations expecting a full entity with identity and behavior if the type system disallows it.

## 10. Nested Projections

Child objects can be constructed from related properties:

~~~text
from Order as order
select {
  id: order.id,
  customer: {
    id: order.customer.id,
    name: order.customer.name
  },
  totals: {
    subtotal: order.subtotal,
    tax: order.tax,
    grandTotal: order.total
  }
}
~~~

Structured output:

~~~json
{
  "id": "O-101",
  "customer": {
    "id": "C-1",
    "name": "An"
  },
  "totals": {
    "subtotal": 250000,
    "tax": 25000,
    "grandTotal": 275000
  }
}
~~~

### 10.1. Nested Objects and References

Projection can embed entire related objects or pick specific fields. Deep nesting can inflate payloads or introduce cycles.

Select only the required depth of data and enforce depth limits.

### 10.2. Nested Collections

For example, returning an order's line items:

~~~text
select {
  id: order.id,
  items: order.items select {
    productId,
    quantity,
    unitPrice
  }
}
~~~

Nested syntax varies by DSL. Semantics must clarify which collection the sub-projection iterates over and which alias scopes are active.

### 10.3. Empty Collections and Null

If an order has no items, `items` may be an empty collection. If `order.items` is null or unloaded, behavior may differ. The result schema should specify whether the collection is always non-null or nullable.

### 10.4. Multi-Level Projections

Multiple levels of objects and collections can create complex structures. Controls are needed for:
- Element counts.
- Nesting depth.
- Lazy loading.
- Reference cycles.
- Query cost.
- Field-level access permissions.

## 11. Selecting and Projecting from Multiple Sources

Queries can combine multiple sources via joins. Selection and projection must then unambiguously specify each source's alias.

~~~text
from Order as order
join Customer as customer
  on customer.id == order.customerId
where customer.active
select {
  orderId: order.id,
  customerName: customer.name,
  total: order.total
}
~~~

### 11.1. Inner Join

An inner join retains only record pairs matching the join condition. If an `Order` has no matching `Customer`, it does not appear in the result.

### 11.2. Left Join

A left join keeps all records on the left side even when no right-side record matches. Fields read from the right side may be null:

~~~text
from Customer as customer
left join Order as order
  on order.customerId == customer.id
select {
  customer.id,
  customer.name,
  orderId: order.id
}
~~~

If a customer has no orders, `orderId` may be null. Type inference must reflect this.

### 11.3. Filter Conditions After Left Join

Consider:

~~~text
from Customer as customer
left join Order as order
  on order.customerId == customer.id
where order.status == PAID
select { customer.id, order.id }
~~~

The predicate `order.status == PAID` eliminates rows where `order` is null. The result becomes effectively equivalent to an inner join in this case.

To retain customers without orders, the condition must handle null:

~~~text
where order == null or order.status == PAID
~~~

### 11.4. Colliding Field Names

When both `Order` and `Customer` have an `id`, projection requires separate aliases:

~~~text
select {
  customerId: customer.id,
  orderId: order.id
}
~~~

### 11.5. Joining Multiple Sources

With multiple sources, use consistent aliases and qualify fields where needed:

~~~text
from Order as order
join Customer as customer on customer.id == order.customerId
join Region as region on region.id == customer.regionId
select {
  order.id,
  customer.name,
  region.code
}
~~~

The query planner may pick different join orders, but results must preserve the semantics specified by the DSL.

## 12. Selection and Projection on Collections

A DSL can query in-memory collections instead of a database.

~~~text
let activeOrders =
  orders
    .where(order => order.status == PAID)
    .select(order => {
      id: order.id,
      total: order.total
    })
~~~

### 12.1. Eager Evaluation

Eager evaluation materializes the entire result as soon as the query runs. It is simple for small collections but can consume significant memory on large datasets.

### 12.2. Lazy Evaluation

Lazy queries compute elements only as the consumer requests them. This reduces memory usage and allows pipelines to fuse multiple operations.

However, errors or data reads occur later than when the query is declared.

### 12.3. Deferred Queries

A query can be constructed first and executed later. If the underlying data source or context changes before execution, the result may change. The DSL must define whether queries capture values at creation time or read them at execution time.

### 12.4. Streaming

For large streams, projection can run per record and emit results incrementally. Backpressure, cancellation, and mid-stream error handling must be specified.

### 12.5. Materialization

When results are materialized into a `List` or array, the runtime allocates corresponding memory. Users should know whether a query has lazy or eager semantics, especially on large datasets.

## 13. Projection and Result Types

The type system must infer or validate the projection's type.

~~~text
select {
  id: order.id,
  total: order.total,
  paid: order.status == PAID
}
~~~

The result type might be:

~~~text
Record {
  id: OrderId,
  total: Decimal,
  paid: Boolean
}
~~~

### 13.1. Per-Field Type Inference

Each output field derives its type from:
- Source field.
- Expression type.
- Literal type.
- Function return type.
- Nullable type introduced by a join or safe navigation.

### 13.2. Conditional Expression Types

~~~text
select {
  label: if order.total > 0 then "VALID" else "EMPTY"
}
~~~

Both branches are `String`, so output `label` has type `String`.

If the two branches have different types, the DSL needs common-type rules, union types, or explicit conversion requirements.

### 13.3. Numeric Promotion

For example, combining `Decimal` and `Integer`:

~~~text
select {
  gross: order.net + order.tax
}
~~~

The type checker must apply defined numeric promotion rules rather than delegating implicitly to the host language.

### 13.4. Nullability Propagation

If a field from the right side of a left join can be absent, the corresponding output can be nullable:

~~~text
select {
  customerName: customer.name,
  lastOrderId: lastOrder.id
}
~~~

If `lastOrder` does not exist, `lastOrderId` must have a nullable type or equivalent optional representation.

### 13.5. Generic and Collection Types

If projection produces a list, the result type can be `List<Decimal>` or `Sequence<Decimal>`, depending on execution semantics.

### 13.6. Named Projection Compatibility

When a projection is assigned to `OrderSummary`, the type checker must verify:
- Required fields are present.
- No extra fields if the schema forbids them.
- Compatible types.
- Nullability.
- Defaults.
- Visibility or access rules.

## 14. Projection, Duplicates, and Distinct

Projection can cause multiple source records to map to identical outputs.

For instance, multiple orders from the same customer:

~~~text
from Order as order
select order.customerId
~~~

The result can contain duplicate `customerId` values.

### 14.1. Preserving Duplicates by Default

Many queries preserve source multiplicity. If a customer has 5 orders, `customerId` can appear 5 times.

Do not assume projection automatically deduplicates.

### 14.2. Distinct

To obtain a unique list of `customerId` values:

~~~text
from Order
select customerId
distinct
~~~

Or with syntax:

~~~text
select distinct customerId
~~~

Operator placement and semantics depend on the DSL. It must be specified whether `distinct` applies before or after projection.

### 14.3. Distinct Before vs. After Projection

The two behave differently:

- `distinct` on entities before projection removes duplicate entities by identity.
- Projection followed by `distinct` removes outputs with identical projected field values.

For example, two different `Order` entities can share the same `customerId`. `distinct` on `Order` keeps both orders; `distinct` after projecting `customerId` retains only one value.

### 14.4. Equality Semantics

For `distinct` to work, the DSL must define equality for:
- Scalars.
- Decimals.
- Records.
- Collections.
- Entity identity.
- Null.

Do not rely on host-language object reference equality if the DSL defines its own semantics.

## 15. Projection with Grouping and Aggregation

Grouping partitions records by key; projection can return group keys and aggregate values.

~~~text
from Order as order
group by order.customerId
select {
  customerId: group.key,
  orderCount: group.count(),
  totalSpent: group.sum(order.total)
}
~~~

### 15.1. Selection Before Grouping

Orders can be filtered before grouping:

~~~text
from Order as order
where order.status == PAID
group by order.customerId
select {
  customerId: group.key,
  totalPaid: group.sum(order.total)
}
~~~

Only paid orders are included in the aggregation.

### 15.2. Filtering After Aggregation

Conditions on aggregates typically require a group-filtering step, similar to `HAVING`:

~~~text
group by customerId
having group.sum(total) > 1000000
select {
  customerId: group.key,
  totalSpent: group.sum(total)
}
~~~

`having` cannot always be replaced by `where`, because `where` runs per record before grouping whereas `having` evaluates each group.

### 15.3. Common Aggregates

- `count`.
- `sum`.
- `average`.
- `min`.
- `max`.
- `countDistinct`.
- `collect`.

Null handling and empty-group behavior must be defined. For instance, `sum` of an empty collection may be `0` or `null` depending on the DSL.

### 15.4. Group Keys and Output Types

After grouping, results are usually no longer source entities, but records comprising group keys and aggregate fields. The type checker must reflect this type.

### 15.5. Multiple Grouping Keys

Grouping can use multiple fields:

~~~text
group by {
  order.customerId,
  year(order.createdAt)
}
~~~

Projection should return all keys or a structured group-key representation.

## 16. Ordering and Pagination After Projection

Ordering specifies the sequence of results. Pagination limits the slice of results returned.

~~~text
from Order as order
where order.status == PAID
select {
  order.id,
  order.total,
  order.createdAt
}
order by createdAt desc
limit 20
~~~

### 16.1. Sort Keys

Sort keys can be source fields or projection aliases. The DSL must specify whether projection aliases can be referenced in `order by`.

If sorting on a field omitted from projection, the query engine can still use the source field internally, provided the target database or API supports it.

### 16.2. Multiple Sort Keys

~~~text
order by createdAt desc, total asc
~~~

If two records tie on the first sort key, subsequent sort keys break the tie.

### 16.3. Stable Ordering

If all sort keys match, order can be non-deterministic unless the DSL or source guarantees a stable order. Pagination requires deterministic ordering so records do not repeat or vanish across pages.

A unique tie-breaker such as `id` can be added:

~~~text
order by createdAt desc, id asc
~~~

### 16.4. Offset Pagination

~~~text
limit 20 offset 40
~~~

This is straightforward, but large offsets can be costly, and data mutations between pages can cause results to shift.

### 16.5. Keyset Pagination

Keyset pagination uses the sort key values from the end of the previous page to fetch the next page. For example, sorting by `createdAt` and `id`:

~~~text
where createdAt < lastCreatedAt
  or (createdAt == lastCreatedAt and id > lastId)
order by createdAt desc, id asc
limit 20
~~~

The exact comparison depends on sort directions. Keyset pagination requires stable sort keys and typically performs better on large datasets.

### 16.6. Pagination and Projection

If projection drops a sort key, the query engine still needs to retain it in the execution plan. Consumers should not be forced to accept extra fields purely for pagination if their contract does not need them.

## 17. Subqueries and Subquery Projections

A projection can contain a subquery or a collection derived from a related source.

~~~text
from Customer as customer
select {
  customer.id,
  customer.name,
  paidOrders: (
    from Order as order
    where order.customerId == customer.id
      and order.status == PAID
    select {
      order.id,
      order.total
    }
  )
}
~~~

### 17.1. Correlated Subqueries

The inner query references `customer` from the outer query. This is a correlated subquery. Its scope must bind to the outer environment according to lexical scoping rules.

### 17.2. Scalar-Returning Subqueries

A subquery can return a single value, such as total orders:

~~~text
select {
  customer.id,
  paidTotal: (
    from Order
    where customerId == customer.id and status == PAID
    select sum(total)
  )
}
~~~

It must be defined whether the subquery can return zero, one, or many values. If a scalar is expected and multiple rows are returned, the runtime must raise an error or apply explicit aggregation rules.

### 17.3. Exists

When only checking whether related records exist, `exists` is clearer than materializing an entire collection:

~~~text
where exists (
  from Order
  where customerId == customer.id and status == PAID
)
~~~

### 17.4. Avoiding N+1 Queries

If a projection subquery runs separately for each `Customer`, it can cause N+1 queries. The query planner can rewrite it into a join, batch fetch, or aggregation if semantics permit.

### 17.5. Limiting Nested Results

Nested projections can yield huge payloads. Support limiting child element counts, selecting only required fields, and paginating nested collections when necessary.

## 18. Projection for APIs, DTOs, and Serialization

Projection is often the boundary between internal models and data returned to clients.

### 18.1. DTO Projections

Instead of returning entities directly:

~~~text
from Customer as customer
select CustomerResponse {
  id: customer.id,
  displayName: customer.firstName + " " + customer.lastName,
  active: customer.active
}
~~~

The DTO contains only data needed for the response.

### 18.2. Request and Response Projections

Request projection describes data the client is permitted to send. Response projection describes data the server is permitted to return.

The two directions can differ:
- IDs may be server-generated and absent from requests.
- Internal statuses may be omitted from responses.
- Display fields may be computed on the server.
- Secrets or audit metadata must not be exposed.

### 18.3. Projection Does Not Replace Authorization

Omitting fields from projection reduces returned data, but the service still needs access-control checks. A user-modified query must not be able to select a restricted field simply by adding it to the projection.

### 18.4. Policy- or Role-Based Fields

A projection can depend on policy:

~~~text
select {
  customer.id,
  customer.name,
  email: if canViewEmail(currentUser, customer)
    then customer.email
    else null
}
~~~

If access control is a security requirement, enforce it in an authoritative service or query policy rather than relying on client-controlled UI expressions.

### 18.5. Serialization Naming

Output aliases can map to JSON fields, XML elements, or column names. Rules for camelCase, snake_case, case sensitivity, and escaping must be specified.

### 18.6. Schema Contracts

Projections can be checked against a named schema or DTO type. This helps catch missing required fields, type mismatches, and breaking changes before returning data.

## 19. Optimizing Selection and Projection

A query engine can optimize selection and projection to reduce data read and computation.

### 19.1. Predicate Pushdown

If the source is a database or remote service, the engine can push `where` conditions down to fetch only relevant records.

~~~text
from Order
where status == PAID and total > 100000
select { id, total }
~~~

Rather than loading all `Order` records and filtering in memory, the query provider can translate the predicate into a SQL `WHERE` clause.

### 19.2. Projection Pushdown

The engine can request only the needed columns:

~~~sql
SELECT id, total
FROM Orders
WHERE status = 'PAID' AND total > 100000;
~~~

This reduces I/O, bandwidth, and memory usage.

### 19.3. Predicate and Projection Dependencies

If projection computes an expression using `taxRate`, even though `taxRate` does not appear in the final output, the query engine must still read it to compute the output.

The optimizer must analyze expression dependencies so required columns are not pruned.

### 19.4. Reordering

For pure and equivalent operations, the optimizer can reorder filters or push filters past projections. However, it must preserve:
- Null semantics.
- Exception behavior.
- Side effects.
- Evaluation order when specified.
- Cardinality and duplicates.
- Collation and comparison semantics.

### 19.5. Projection Pruning

If a consumer uses only a subset of projected fields, the compiler or query planner can drop unused fields. This is safe only when the dropped fields have no observable side effects or error behavior.

### 19.6. Indexes

Selection is usually more efficient when predicates target indexed fields. A DSL can expose query plans or hints, but business queries should not require users to know every physical storage detail.

### 19.7. Query Plans

A workbench can display the execution plan:

~~~text
Scan Orders
  |
  v
Filter status = PAID
  |
  v
Filter total > 100000
  |
  v
Project id, total
~~~

Actual plans may use index scans, joins, or aggregates. Users can inspect estimates and statistics if supported by the provider.

## 20. Selection and Projection on Distributed Data

A DSL may query diverse sources: databases, APIs, files, or event streams.

### 20.1. Source Capabilities

Not every source supports the same operators. An API may support filtering on specific fields but not arbitrary expressions. A CSV file may require in-memory filtering.

Providers should declare capabilities so the query planner can choose an appropriate execution strategy.

### 20.2. Pushdown and Local Execution

Part of a query can be pushed down to the source while the rest runs locally:

~~~text
Remote Source
  -> pushed filter
  -> fetched columns
  -> local projection
  -> final result
~~~

Control the number of records fetched and avoid pulling massive datasets merely because a provider lacks capabilities.

### 20.3. Distributed Joins

Joining two sources may require transferring data over the network or executing in an intermediate engine. The query planner must weigh data sizes, source locations, and join capabilities.

### 20.4. Consistency

If two sources are read at different times, results may reflect inconsistent snapshots. The DSL or runtime must define consistency guarantees when required by the domain.

### 20.5. Partial Failure

A source may time out or become unavailable. Queries must specify whether to fail completely, return partial results, or use a fallback. Failing sources should not be silently skipped if doing so corrupts the result.

## 21. Security and Privacy in Projection

Projection determines which data leaves a query. It is a key control point for limiting data leakage.

### 21.1. Data Minimization

Select only the fields required for the purpose. If a screen needs only `id` and `displayName`, do not fetch the entire `Customer` record.

### 21.2. Field-Level Authorization

Certain fields may be readable only by specific roles. The query engine or data service must verify permissions before returning fields, even if users author their own projections.

### 21.3. Masking

Masking functions or policies can be provided:

~~~text
select {
  customer.id,
  maskedEmail: maskEmail(customer.email)
}
~~~

Masking should be enforced at an authoritative layer with clear semantics, not via optional helpers that users can bypass.

### 21.4. Sensitive Field Propagation

If a projection derives a field from sensitive data, the output may still be considered sensitive. For example, a hash or partial identifier can still leak information.

Data classification metadata should propagate through expressions and projections if the system enforces data lineage or policies.

### 21.5. Injection and Dynamic Queries

If predicates or projections are constructed by concatenating user input strings, injection vulnerabilities can arise. Use ASTs, parameter binding, and typed query builders rather than arbitrary string concatenation.

### 21.6. Data Limits

Enforce limits on:
- Record count.
- Payload size.
- Nested projection depth.
- Field count.
- Query execution time.
- Number of accessed sources.

Limits must be enforced by the runtime/provider, not merely checked in the editor.

## 22. Diagnostics and Errors in Selection and Projection

A query may have syntax, naming, type, or semantic errors.

### 22.1. Predicate Errors

For example:

~~~text
where order.total > "high"
~~~

If `total` is `Decimal` and `"high"` is `String`, the type checker should report an invalid comparison error.

### 22.2. Projection Errors

For example:

~~~text
select {
  id: order.id,
  total: order.unknownField
}
~~~

The name resolver must report that `unknownField` does not exist on type `Order`.

### 22.3. Duplicate Aliases

~~~text
select {
  value: order.total,
  value: order.tax
}
~~~

If the output record forbids duplicate fields, the validator must report a conflict.

### 22.4. Output Type Mismatches

If a projection is assigned to `OrderSummary` but omits a required field, the type checker must report the missing or mismatched field.

### 22.5. Nullability Mismatches

If the output expects a non-nullable `String` while the expression can evaluate to null, report an error or require explicit defaulting/coalescing.

### 22.6. Runtime Errors

Runtime errors such as timeouts, source disconnections, permission denied, or schema mismatches in data must be distinguished from syntax errors. Diagnostics should include the source location of the relevant operator or field.

## 23. Debugging and Query Observability

When a query returns incorrect results, inspect both record counts and intermediate values.

### 23.1. Per-Step Row Counts

A query pipeline can report:

~~~text
Source Order             10,000 rows
After status filter       4,200 rows
After amount filter       1,150 rows
After projection          1,150 records
After distinct            1,020 records
~~~

Illustrative figures. These help pinpoint which step eliminates most records or introduces duplicates.

### 23.2. Predicate Breakdown

For a specific record:

~~~text
status == PAID           true
total >= minimum         false
customer.active          true
overall predicate        false
~~~

This helps explain why a record was not selected.

### 23.3. Projection Previews

A workbench can display sample output records, field types, and nulls. Sensitive data must be masked and row counts bounded.

### 23.4. Query Explain

Explain can show the execution plan and pushdown operations. This helps users understand why a query is slow or scans excessive data.

### 23.5. Avoiding Side Effects During Debugging

Previews and watches should avoid calling side-effecting functions or reading sources differently than real queries. Use controlled snapshots or execution plans when exact reproduction is required.

## 24. Comprehensive Example: Customer Order Report

Suppose we have the following types:

~~~text
entity Customer {
  id: CustomerId
  name: String
  active: Boolean
}

entity Order {
  id: OrderId
  customerId: CustomerId
  status: OrderStatus
  total: Decimal
  createdAt: Instant
}
~~~

Requirement: retrieve active customers who have at least one paid order within a given period; return customer ID, name, order count, and total spending.

### 24.1. Illustrative Query

~~~text
from Customer as customer
where customer.active
select {
  customerId: customer.id,
  customerName: customer.name,
  paidOrders: (
    from Order as order
    where order.customerId == customer.id
      and order.status == PAID
      and order.createdAt >= periodStart
      and order.createdAt < periodEnd
    select {
      order.id,
      order.total
    }
  )
}
where paidOrders.count() > 0
select {
  customerId,
  customerName,
  orderCount: paidOrders.count(),
  totalSpent: paidOrders.sum(order => order.total)
}
~~~

This illustrative syntax demonstrates a two-stage projection. A concrete DSL may require `let`, subqueries, or grouping rather than referencing a projection alias in a subsequent filter step.

### 24.2. Step-by-Step Interpretation

1. The source is `Customer`.
2. The first selection retains active customers.
3. For each customer, the subquery finds paid `Order` records in the period.
4. The sub-projection keeps only `id` and `total`.
5. The next selection keeps customers with at least one order.
6. The final projection constructs the report with order count and total spending.

### 24.3. Grouping Variant

If the query engine supports joins and grouping, this can be expressed directly:

~~~text
from Customer as customer
join Order as order on order.customerId == customer.id
where customer.active
  and order.status == PAID
  and order.createdAt >= periodStart
  and order.createdAt < periodEnd
group by {
  customer.id,
  customer.name
}
select {
  customerId: group.key.id,
  customerName: group.key.name,
  orderCount: group.count(),
  totalSpent: group.sum(order.total)
}
~~~

### 24.4. Result Type

The final projection can produce:

~~~text
CustomerSpendingReport {
  customerId: CustomerId,
  customerName: String,
  orderCount: Integer,
  totalSpent: Decimal
}
~~~

### 24.5. Verification Points

- `periodStart` must be less than `periodEnd`.
- Time ranges use explicit timezone conventions.
- `Decimal` preserves precision.
- Customer `active` state is checked as of the relevant business point in time.
- Only orders with `PAID` status are included.
- Customers with zero orders are excluded as required.
- Queries have suitable indexes on `customerId`, `status`, and `createdAt`.
- Users can view only customers within their access scope.

This example demonstrates how selection, projection, joins, grouping, and aggregation work together to fulfill a business requirement.

## 25. Common Design Pitfalls

**Confusing where with select.** Filter conditions decide which records are kept; projection decides output shape. Separating the two keeps queries readable.

**Selecting entire entities when only a few fields are needed.** This increases I/O and can expose unwanted data. Project only the required fields.

**Omitting aliases for colliding field names.** Joining multiple sources can produce ambiguous output names. Use explicit aliases.

**Allowing projection to mutate source entities.** Projection should produce new results unless the DSL has a separate update operation. Avoid conflating read queries with write commands.

**Leaving null semantics undefined.** Nulls in predicates, left joins, and projections can cause unpredictable outcomes. Define Boolean logic and nullability rules.

**Ignoring evaluation order.** Reordering predicates can surface null errors or side effects differently. Define short-circuiting and purity.

**Assuming projection automatically deduplicates.** Multiple source records can produce identical outputs. Apply `distinct` only when semantics require it.

**Using unstable aliases.** Consumers may end up depending on inferred field names. Use explicit aliases or named projections for important contracts.

**Returning overly deep nested objects.** Payloads grow large, queries become expensive, and reference cycles may occur. Bound depth and select only needed fields.

**Evaluating subqueries per record.** This can cause N+1 queries. Inspect query plans and use joins or batching when semantics permit.

**Pushing predicates down in ways that alter semantics.** Database collation, nulls, timezones, and function behavior may differ from the DSL. Providers must push down only semantically equivalent expressions.

**Relying on selection for security.** User-controlled predicates do not replace authorization. Enforce permissions in the service or data provider.

**Failing to test output types.** Projections can miss fields, mismatch types, or introduce unexpected nullability. Type-check and validate against result schemas.

## 26. Process for Designing Selection and Projection in a DSL

When building query capabilities, follow these steps:

### Step 1: Define the Source Model

Specify whether `from` accepts entities, collections, streams, tables, or subqueries. Define aliases and field resolution.

### Step 2: Define Predicate Semantics

Specify Boolean types, null logic, precedence, short-circuiting, exceptions, and permitted functions.

### Step 3: Define Projection Grammar

Specify whether projection supports fields, aliases, literals, expressions, nested objects, collections, and named types.

### Step 4: Design Type Inference

Infer types for every output field, nullability, collections, and records. Check compatibility with target DTOs or schemas.

### Step 5: Define Duplicates and Ordering

Specify multiplicity, `distinct`, stable ordering, and how pagination interacts with projection.

### Step 6: Support Joins and Nested Queries

Define alias scoping, correlated references, nulls from outer joins, and subquery cardinality.

### Step 7: Build Query Plans

Separate logical operators from provider execution. Support pushdown when semantics are equivalent and providers have the capability.

### Step 8: Enforce Security

Apply field-level authorization, masking, data minimization, parameter binding, and resource limits.

### Step 9: Provide Diagnostics and Explain

Report syntax, name, type, and nullability errors along with query plans. Support bounded result previews.

### Step 10: Test Thoroughly

Test empty datasets, nulls, duplicates, joins, grouping, nested projections, pagination, multiple providers, security, and performance.

## 27. Conclusion

Selection and projection are two core transformations of a query DSL. Selection uses predicates to decide which records are retained; projection shapes the output by selecting fields, assigning aliases, computing expressions, or constructing nested records. Combined with joins, grouping, aggregation, distinct, ordering, and pagination, they provide flexible querying capabilities.

A well-designed DSL clearly specifies predicate semantics, null and short-circuit behavior, alias scopes, result types, duplicates, ordering, and subquery behavior. The query planner can optimize via predicate pushdown, projection pushdown, and projection pruning, provided every optimization preserves the language's semantics. Projection also serves as a crucial boundary for data minimization and field-level authorization.

Select only the records that need processing and project only the information that needs returning. When both operations have clear semantics understood by the type checker and query planner, DSL queries become easier to read, safer, more efficient, and easier to test.
