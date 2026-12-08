# Result Types in a Query DSL

A Domain-Specific Language for querying (Query DSL) enables describing what data to retrieve using syntax close to the domain model. When a query executes, the system needs to know more than just where the query reads from and how it filters; it must also determine **what type the result has, how many elements it contains, whether values can be absent, and how it is represented**.

**Result type** describes the shape and semantics of the value returned by a query. A query may return a number, a string, a record, a data row, a collection, a nested tree, a stream of elements, or a result that can succeed or fail. Defining result types lets the compiler validate downstream expressions, the editor suggest properties, the runtime allocate appropriate structures, and APIs serialize data consistently.

In a query DSL, result types are typically inferred from projections, data sources, joins, grouping, aggregate functions, and transformation operators. A query selecting one field can return a scalar; a query selecting multiple fields can return a record; an unbounded query can return a collection; a streaming query can return a lazily consumed sequence. These distinctions directly shape how programs consume the data.

## 1. What Is a Result Type?

### 1.1. Definition

A result type describes the kind of value produced by a query expression. It answers:

- Is the value a scalar or a multi-field structure?
- Does the query return one element or many?
- Can an element be absent?
- Can a field be null or missing?
- Is the result ordered?
- Is the result computed eagerly or read incrementally?
- Is metadata included, such as total row count, cursor, or pagination state?
- Can the query fail, and how are errors represented?

Example:

~~~text
query customerName:
    from Customer
    where id == input.customerId
    select name
~~~

If `name` has type `String` and the query finds at most one `Customer`, the result may be `Optional<String>`, `Nullable<String>`, or `Result<Option<String>, QueryError>`, depending on the type system and DSL policies.

### 1.2. Source Type vs. Result Type

Source type describes the query's input data. Result type describes data after projection and operators are applied.

Example:

~~~text
from Order
where status == PAID
select customer.name
~~~

The source is `Order`. The projection extracts `customer.name`, so the output element type may be `String` or `Optional<String>`. If the query returns multiple orders, the overall result type may be `List<String>` or an equivalent collection.

### 1.3. Result Type as a Contract

The result type is a contract between query producer and consumer:

- The query producer is the compiler, runtime, or query execution service.
- The consumer is subsequent DSL code, an application, an API, or a UI consuming the output.

If the result type changes, consumers may need to adapt. For example, changing from a single `Customer` to `List<Customer>` changes property access, iteration, and empty-data handling.

### 1.4. Static vs. Dynamic Typing

A DSL can determine result types prior to running or resolve them fully only at runtime:

- Static typing: the compiler infers or checks types from schemas and expressions.
- Dynamic typing: the runtime determines types from actual data.
- Hybrid typing: the compiler knows the general structure while the runtime checks details such as union tags or external source types.

Static types catch errors early and improve IDE tooling. Dynamic types offer flexibility for schemaless data but require runtime checks.

## 2. Dimensions of a Result Type

Do not view a result type merely as a single type name. It usually combines several dimensions:

| Dimension | Question | Example |
|---|---|---|
| Shape | What structure does the value have? | Scalar, record, tuple |
| Cardinality | How many elements? | Exactly one, zero-or-one, many |
| Nullability | Can values be null? | String, Nullable<String> |
| Ordering | Are elements ordered? | List, Set |
| Evaluation | Eager or incremental? | Materialized list, Stream |
| Error | How are failures represented? | Exception, Result |
| Metadata | What auxiliary info is attached? | Count, cursor, warnings |

Two queries may both return a `Record` yet differ in cardinality. A query returning a single `Record` differs from one returning `List<Record>`. Likewise, `List<String>` differs from `List<Nullable<String>>` because absence occurs at the element level rather than the collection level.

## 3. Scalar Results

### 3.1. What Is a Scalar?

A scalar result is a single value not treated as a multi-field record. Common scalar types include:

- `Boolean`.
- `Integer` and `Decimal`.
- `String`.
- `Date`, `Time`, and `Timestamp`.
- `UUID` or domain identifiers.
- `Money`, `Duration`, and other domain value types.

Example:

~~~text
query paidOrderCount:
    from Order
    where status == PAID
    select count()
~~~

The result type may be `Integer` or `Long` depending on value range and `count`'s contract.

### 3.2. Scalar Projection

A projection selects a single expression:

~~~text
from Customer
select email
~~~

The result element type is inferred from `email`. If `Customer.email` is `String`, the element type is `String`; if `email` can be absent, it may be `Optional<String>` or `Nullable<String>`.

### 3.3. Scalar Queries and Multiple Rows

Selecting a single field does not mean the query returns a single value. If the source contains many `Customer` records, the query returns multiple `String` values:

~~~text
List<String> names =
    from Customer
    select name
~~~

Distinguish the type of each element from the type of the overall result.

### 3.4. Scalar Aggregates

Functions like `count`, `sum`, `average`, `min`, and `max` can return scalars. The result type depends on input types and aggregate rules:

| Function | Input | Typical result type |
|---|---|---|
| count | Collection or group | Integer/Long |
| sum | Integer | Integer or Long |
| sum | Decimal | Decimal |
| average | Numeric | Decimal |
| min/max | Comparable<T> | T or Optional<T> |
| any/all | Boolean collection | Boolean |

These are common conventions; the DSL must explicitly specify empty-collection behavior, null handling, and overflow.

## 4. Record Results

### 4.1. What Is a Record?

A record is a structure with named fields. It fits queries selecting multiple properties:

~~~text
from Customer
select {
    id: id,
    displayName: name,
    email: email
}
~~~

The result type can be inferred as:

~~~text
Record<
    id: CustomerId,
    displayName: String,
    email: Optional<String>
>
~~~

Records let consumers access fields by name instead of remembering positions.

### 4.2. Anonymous vs. Named Records

Some DSLs construct anonymous records directly from projections. Others allow declaring named result types:

~~~text
type CustomerSummary = {
    id: CustomerId,
    name: String,
    orderCount: Long
}
~~~

Queries can declare:

~~~text
query customerSummaries: List<CustomerSummary>
~~~

Named types are easy to reuse across queries, APIs, and modules. Anonymous records are convenient for local projections.

### 4.3. Field Names and Aliases

Two sources can share field names. Projections need aliases to avoid collisions:

~~~text
from Order
join Customer on Order.customerId == Customer.id
select {
    orderId: Order.id,
    customerId: Customer.id,
    customerName: Customer.name
}
~~~

Without aliases, the compiler needs collision rules—such as requiring explicit aliases instead of unpredictable auto-renaming.

### 4.4. Field Types and Order

Records are normally accessed by name. Some serialization formats still preserve field order for output stability or compatibility. Record semantics must clarify whether field order affects equality.

### 4.5. Nested Records

Projections can create nested structures:

~~~text
select {
    orderId: id,
    customer: {
        name: customer.name,
        email: customer.email
    },
    totals: {
        subtotal: subtotal,
        tax: tax
    }
}
~~~

The result type mirrors the nested structure. Consumers can access `result.customer.name` when `customer` exists.

## 5. Tuple Results

### 5.1. What Is a Tuple?

A tuple is a fixed-arity structure accessed positionally or by name depending on the DSL. Example:

~~~text
select (customer.id, customer.name)
~~~

The type may be `Tuple<CustomerId, String>`.

### 5.2. Tuple vs. Record

Tuples fit small, usually local value groups. Records fit cases where each component has domain meaning and needs named access.

| Aspect | Tuple | Record |
|---|---|---|
| Access | Positional or named | By name |
| Contract | Element order matters if positional | Field names matter |
| Reuse | Usually local | Easy to name and reuse |
| Risk | Reordering elements changes meaning | Renaming fields breaks consumers |

### 5.3. Tuples in Joins

A query can return paired objects:

~~~text
from Order
join Customer on Order.customerId == Customer.id
select (Order, Customer)
~~~

The element type is `Tuple<Order, Customer>`. If the join might not find a `Customer`, the second component may be `Optional<Customer>`.

## 6. Row and Table Results

### 6.1. Row

A row typically represents one row in a relational result. It can be modeled as a record with a defined schema.

~~~text
Row<
    orderId: OrderId,
    amount: Money,
    status: OrderStatus
>
~~~

### 6.2. Table

A table result is a collection of rows sharing the same schema. Example:

~~~text
Table<OrderRow>
~~~

Tables can carry relational semantics: uniform row structure where projection and selection yield new tables.

### 6.3. Rows vs. Domain Entities

A row is not necessarily a full domain entity. A projection may select only a subset of fields, lacking the full invariants or behaviors of `Customer` or `Order`.

Do not assign a partial row to a full entity without explicit mapping rules.

### 6.4. Schema of a Table Result

The schema must specify:

- Column names.
- Data types.
- Nullability.
- Precision and scale.
- Units or semantic types.
- Column ordering if required by formats.
- Source metadata if needed.

### 6.5. Table vs. Collection

Tables typically have homogeneous schemas and support relational operators. General collections can hold arbitrary objects and may have different ordering and uniqueness semantics.

## 7. Collection Results and Cardinality

### 7.1. What Is a Collection?

A collection result contains multiple elements of the same element type:

~~~text
List<Customer>
Set<CustomerId>
Sequence<Money>
~~~

Element type and collection type are distinct layers. For instance, `List<Optional<Customer>>` represents multiple slots where individual slots may lack a `Customer`; `Optional<List<Customer>>` represents a collection that may be completely absent.

### 7.2. Cardinality

Cardinality describes how many elements may appear:

| Cardinality | Conceptual notation | Possible type |
|---|---|---|
| Exactly one | 1 | T |
| Zero or one | 0..1 | Optional<T> |
| One or more | 1..N | NonEmptyList<T> |
| Zero or more | 0..N | List<T> |
| At most N | 0..N | BoundedList<T> |

Type names and syntax depend on the DSL. Cardinality can be checked statically when queries and schemas permit inference, or validated at runtime.

### 7.3. Multi-Element Queries

~~~text
query activeCustomers:
    from Customer
    where active == true
    select Customer
~~~

Results are commonly `List<Customer>`, `Set<Customer>`, or `QueryResult<Customer>`. Choosing among them depends on ordering, uniqueness, and execution strategy.

### 7.4. At-Most-One Queries

When filtering on a unique key:

~~~text
query customerById(id: CustomerId):
    from Customer
    where id == input.id
    select Customer
    singleOrNone
~~~

The result can be `Optional<Customer>`. If the key is not actually unique, the query may violate cardinality on invalid data.

### 7.5. Exactly-One Queries

A query may require:

~~~text
single Customer where id == input.id
~~~

When zero rows or more than one row exist, the runtime must raise a cardinality error. Type `T` denotes a single guaranteed value, backed by schema constraints or runtime checks.

### 7.6. Non-Empty Collections

If a query guarantees at least one element, the type system can use `NonEmptyList<T>`. When that guarantee depends on runtime data, constructors or validators must check non-emptiness before creating the value.

## 8. List, Set, Bag, and Sequence

### 8.1. List

A `List` is an ordered collection that may contain duplicates:

~~~text
List<String>
~~~

Order can come from `ORDER BY` or source semantics. If a query omits ordering, do not assume stable output order.

### 8.2. Set

A `Set` represents unique elements. Element equality and hashing govern deduplication.

~~~text
Set<CustomerId>
~~~

If `CustomerId` lacks stable equality, `Set` semantics must be defined via a key selector or equality provider.

### 8.3. Bag or Multiset

A bag permits duplicate elements without guaranteeing order. In relational queries, results typically have bag semantics because identical rows can appear multiple times after joins.

### 8.4. Sequence

A `Sequence` is an ordered stream of elements that may be evaluated lazily. It suits transformation pipelines and large data sources.

### 8.5. Comparing Collection Types

| Type | Ordered | Allows duplicates | Can be lazy |
|---|---|---|---|
| List | Yes | Yes | Implementation-dependent |
| Set | Not necessarily | No | Possibly |
| Bag | Not necessarily | Yes | Possibly |
| Sequence | Yes | Yes | Typically yes |
| Table | Per query order if specified | Typically yes | Engine-dependent |

A DSL should pick clear semantics instead of using the generic term "collection" indiscriminately.

## 9. Optional, Null, and Absent Values

### 9.1. Nullability

A nullable field holds either a value or null. Example:

~~~text
Customer.email: Nullable<String>
~~~

Nullability belongs to the field or element type, not to whether the entire query found zero rows.

### 9.2. Optional

`Optional<T>` typically represents a value that may not exist:

~~~text
Optional<Customer>
~~~

It fits zero-or-one queries well. `Optional` does not necessarily allow a null inside; many type systems use `Optional` to avoid overlapping absence representations.

### 9.3. Distinguishing Missing Rows from Null Fields

Suppose a query searches for a customer whose `email` is null:

- No `Customer` found: no entity exists.
- `Customer` found, `email` is null: the entity exists, but the `email` field is absent.

These two cases are distinct:

~~~text
Optional<Customer>
Customer { email: Nullable<String> }
~~~

### 9.4. Optional Wrapping Nullable

A type like `Optional<Nullable<String>>` can represent three states:

1. No record.
2. Record present, field null.
3. Record present, field populated.

If the DSL allows this type, document how unwrapping and serialization work. Some systems introduce a dedicated type like `MissingOrNull<T>` to clarify all three states.

### 9.5. SQL NULL and Three-Valued Logic

In SQL, comparisons with `NULL` yield `UNKNOWN` rather than `TRUE` or `FALSE`. A query DSL mapping to SQL must decide whether to preserve this semantics or adopt two-valued Boolean logic with explicit `Optional` handling.

Example:

~~~text
email == null
~~~

Never assume all backends behave identically unless the DSL defines standard semantics.

### 9.6. Null Propagation

Some DSLs allow property navigation through nullable values with automatic null propagation. Others require safe-navigation syntax or explicit unwrapping. This choice impacts result types:

~~~text
customer?.address?.city
~~~

The result may be `Optional<String>` even when `city` itself is `String`.

## 10. Results of JOINs

### 10.1. Inner Join

An inner join keeps only matching key pairs:

~~~text
from Order
join Customer on Order.customerId == Customer.id
select {
    orderId: Order.id,
    customerName: Customer.name
}
~~~

Each output contains projected fields from both sides. The element type can be a record with `orderId` and `customerName`.

### 10.2. Left Outer Join

A left join retains left rows even when no right row matches. Fields taken from the right side can become `Optional` or `Nullable`:

~~~text
from Customer
leftJoin Order on Customer.id == Order.customerId
select {
    customer: Customer,
    order: Optional<Order>
}
~~~

The result type must reflect that `Order` may be absent.

### 10.3. One-to-Many Join

One `Customer` can have many `Order` records. The DSL can return one row per `Customer`-`Order` pair or nest `Order` records inside a collection:

~~~text
select {
    customer: Customer,
    orders: List<Order>
}
~~~

Both shapes carry different semantics and impact row counts and payload size.

### 10.4. Joins and Duplicates

Joins can multiply rows. If an `Order` matches multiple related rows, the query emits multiple results. Do not deduplicate automatically unless `DISTINCT` or equivalent semantics are requested.

### 10.5. Join Result Types

The compiler must infer:

- Types of both sides.
- Nullability introduced by outer joins.
- Relationship cardinality.
- Projection shape.
- Whether rows are grouped into nested collections.

Schema relationship metadata (`one-to-one`, `one-to-many`, `many-to-many`) aids cardinality inference.

## 11. Projections and Result Types

### 11.1. What Is Projection?

Projection specifies which values are extracted from each source element, determining the shape of output elements.

~~~text
from Order
select total
~~~

returns a `Money` scalar per `Order`.

~~~text
from Order
select {
    id: id,
    total: total
}
~~~

returns a record per `Order`.

### 11.2. Whole-Entity Projection

~~~text
from Customer
select Customer
~~~

The result can be a collection of full entities. Some engines return materialized objects; others return proxies or data records. Declared types must match the actual runtime contract.

### 11.3. Partial Projection

~~~text
from Customer
select {
    id: id,
    name: name
}
~~~

This is a partial projection. Do not treat the result as a full `Customer` when `email`, `tier`, or other invariants are missing.

### 11.4. Expression Projection

Projections can compute values:

~~~text
from Order
select {
    id: id,
    totalWithTax: total * 1.08
}
~~~

The type of `totalWithTax` is inferred from `Money` and `Decimal` according to operator rules.

### 11.5. Nested Projection

Nested projections construct trees of results, useful for APIs and reports:

~~~text
from Customer
select {
    id: id,
    profile: {
        name: name,
        contact: {
            email: email,
            phone: phone
        }
    }
}
~~~

### 11.6. Aliases and Field Types

Aliases define output field names. Each field's type is inferred from its expression, including nullability, precision, and semantic type.

## 12. Aggregates and Grouped Results

### 12.1. Aggregate Results

Aggregates collapse multiple elements into one value:

~~~text
from Order
where status == PAID
select sum(total)
~~~

The result type can be `Money`.

### 12.2. Grouped Aggregates

~~~text
from Order
groupBy customerId
select {
    customerId: key,
    orderCount: count(),
    revenue: sum(total)
}
~~~

The result is a collection of group records, each holding the key and aggregate values.

### 12.3. Group Objects

Some DSLs return `Group<K, T>` so consumers can access both the key and group elements. Others return only projections of keys and aggregates.

### 12.4. Aggregates on Empty Collections

`count` usually returns `0` on empty collections. `sum` may return `0` or `null` depending on specification. `average`, `min`, and `max` typically have no value when zero elements exist.

Never leave this behavior up to backend differences.

### 12.5. Numeric Types of Aggregates

`sum` over `Integer` may return `Long` to reduce overflow risk. `average` usually requires `Decimal` even on `Integer` inputs. Precision, scale, and rounding rules must be specified.

### 12.6. Group Cardinality

The number of groups does not necessarily equal the input element count. Each distinct key produces one group. Pre-`groupBy` filtering can eliminate groups entirely.

## 13. Ordering, Limit, and Pagination

### 13.1. ORDER BY

`orderBy` specifies result sequence:

~~~text
from Order
orderBy createdAt descending
select Order
~~~

Without `orderBy`, never assume stable ordering, even if a backend commonly returns rows in storage order.

### 13.2. LIMIT and OFFSET

~~~text
from Order
orderBy createdAt descending
limit 20
offset 40
select Order
~~~

Element type stays `Order`, while the collection holds only a slice. Metadata may be required to report offset and page size.

### 13.3. Page Results

A `Page<T>` type may contain:

~~~text
Page<T> {
    items: List<T>,
    pageNumber: Integer,
    pageSize: Integer,
    totalElements: Optional<Long>,
    totalPages: Optional<Integer>
}
~~~

Total element counts may be omitted when queries use cursors or backends lack cheap exact counts.

### 13.4. Cursor Results

Cursor pagination typically returns:

~~~text
CursorPage<T> {
    items: List<T>,
    nextCursor: Optional<String>,
    hasMore: Boolean
}
~~~

Cursors are opaque tokens; consumers should not parse them unless the contract explicitly publishes a format.

### 13.5. Pagination and Stable Ordering

If data mutates while a user pages through results, offset pagination can skip or repeat items. Cursors anchored to stable ordering mitigate this issue.

### 13.6. Page Cardinality

A page may contain fewer than `pageSize` items. A `Page` result still exists even when `items` is empty. This differs from `Optional<Page<T>>`, which represents the absence of any page object.

## 14. Streaming and Lazy Results

### 14.1. Streaming Results

For large datasets, loading every row into memory is unnecessary. Queries can return `Stream<T>`, `Iterator<T>`, or `AsyncSequence<T>`.

~~~text
stream from Event
where occurredAt >= input.start
select Event
~~~

Consumers pull elements on demand.

### 14.2. Eager vs. Lazy

Eager evaluation computes and materializes all results before returning. Lazy evaluation defers reading or computing elements until requested by the consumer.

| Aspect | Eager collection | Lazy stream |
|---|---|---|
| Read timing | Before returning result | During consumer iteration |
| Memory | Can be high | Typically lower |
| Errors | Surface at query execution | Can surface mid-iteration |
| Resource lifetime | Usually shorter | Can stay open longer |
| Retries | Re-run whole query | Require cursor or stream rules |

### 14.3. Resource Lifetime

Streams can hold open connections, cursors, or transactions. Consumers must close or exhaust streams per contract to avoid resource leaks.

### 14.4. Backpressure

In asynchronous streams, consumers may process slower than producers. Backpressure bounds queued items and prevents memory exhaustion.

### 14.5. Cancellation

When a consumer no longer needs results, the query must be cancelled or the cursor closed. Backends should support cancellation to halt reads and release resources.

### 14.6. Streaming Aggregates

Some aggregates compute incrementally, such as `count` or `sum`. Operations needing global state, such as full sorts, require buffering or external sorting.

### 14.7. Snapshot Consistency

Long-lived streams may traverse mutating data. The DSL must define whether results reflect a point-in-time snapshot, read committed, or another consistency model.

## 15. Nested Collections and Hierarchical Results

### 15.1. Nested Results

A query can return a data tree:

~~~text
CustomerResult {
    id: CustomerId,
    orders: List<OrderSummary>
}
~~~

This shape is common when building APIs or reports.

### 15.2. Flat Joins vs. Nested Projections

Flat joins emit one row per linked pair. Nested projections group child rows into a collection inside the parent record.

Both can convey the same information while differing in cardinality, serialization, and consumption patterns.

### 15.3. Multi-Level Nesting

~~~text
Customer
  -> Orders[]
       -> Lines[]
            -> Product
~~~

Result types must reflect nullability and cardinality at each level. For instance, a `Customer` may have zero `Order` records; an `Order` may have multiple `Line` items; `Product` may be optional if references can dangle.

### 15.4. Avoiding N+1 Queries

Nested results can be executed via a single join query, batch fetches, or nested queries. The result type does not dictate the physical execution plan. The query planner should choose a strategy avoiding excessive round trips.

### 15.5. Depth Limits

Deeply nested projections can bloat payloads and complicate control. A DSL can enforce depth bounds, field selection, or expansion options.

## 16. Unions and Polymorphic Results

### 16.1. Union Types

Union types allow results to belong to one of several types:

~~~text
PaymentResult =
    CardPayment
  | BankTransfer
  | CashPayment
~~~

Queries can return unions when sources hold subtypes or projections yield multiple shapes.

### 16.2. Discriminated Unions

A safer representation includes a discriminator:

~~~text
PaymentResult {
    kind: PaymentKind,
    value: CardPayment | BankTransfer | CashPayment
}
~~~

Serializers can inspect `kind` to decode values cleanly.

### 16.3. Polymorphic Queries

~~~text
from Payment
select Payment
~~~

If `Payment` has multiple subtypes, the result type may be `List<Payment>` with concrete runtime types or `List<PaymentVariant>`.

### 16.4. Exhaustive Handling

Consumers may need to handle every union branch. When a new subtype is added, the compiler can flag incomplete pattern matches.

### 16.5. Unions and Schema Evolution

Adding a union branch can break older consumers that assume a closed set of variants. APIs must define how unknown discriminators are handled.

## 17. Type Inference for Query Results

### 17.1. Inferring from Sources and Projections

The compiler infers element types from the `select` expression:

~~~text
from Customer
select name
~~~

If `name` is `String`, the element type is `String`.

### 17.2. Inferring from Cardinality

Operators such as `first`, `single`, `firstOrNone`, and `collect` transform result types:

| Operator | Conceptual result type |
|---|---|
| select | Query<T> or Collection<T> |
| first | T or error if empty |
| firstOrNone | Optional<T> |
| single | T, error if 0 or > 1 |
| singleOrNone | Optional<T>, error if > 1 |
| collect | List<T> |
| exists | Boolean |
| count | Long |

### 17.3. Inferring Across Expressions

When projections include expressions:

~~~text
select {
    amount: total,
    tax: total * taxRate,
    taxable: total > threshold
}
~~~

The compiler infers each field from operator and operand types.

### 17.4. Type Widening

Combining `Integer` and `Decimal` may widen the result type to `Decimal`. Combining branches of differing types may resolve to a common supertype or require explicit conversion.

### 17.5. Inference with Null

An expression with one branch returning `String` and another returning `null` can be inferred as `Nullable<String>` or `Optional<String>`. Rules must be consistent across compiler and runtime.

### 17.6. Inference Across Joins

Joins affect types because outer joins make the non-preserved side nullable, while relationship metadata guides cardinality inference. The compiler must combine schema metadata with expression typing.

### 17.7. Type Annotations

Users can declare expected types:

~~~text
query activeNames: List<String> =
    from Customer
    where active
    select name
~~~

The compiler checks the inferred type against the annotated type and reports mismatches.

### 17.8. When Inference Is Insufficient

With dynamic data sources or runtime-dependent projections, the DSL may require explicit annotations, schema declarations, or checked casts.

## 18. Result Types and Schema Stability

### 18.1. Query Schemas

The result schema specifies field names, types, nullability, cardinality, and metadata. It can be exported for client generation, payload validation, or API documentation.

### 18.2. Compatible Changes

Generally less disruptive changes include:

- Adding optional fields when consumers ignore unknown fields.
- Widening numeric types when serialization and consumers support it.
- Adding optional metadata.

However, actual compatibility depends on consumer contracts and interchange formats.

### 18.3. Potentially Breaking Changes

- Changing a scalar to a collection.
- Renaming record fields.
- Removing fields used by consumers.
- Changing nullable fields to required.
- Altering return types.
- Changing ordering or uniqueness semantics.
- Replacing eager results with resource-bound streams.

### 18.4. Versioning Result Schemas

When query results are exposed via APIs or shared across modules, result schemas may require explicit versioning. Consumers must know the version and how to handle unrecognized fields.

### 18.5. Contract Tests

Contract tests verify that queries still return expected shapes, types, cardinalities, and semantics. They catch breaking shifts when source schemas or the query DSL evolve.

## 19. Result Types in APIs and Serialization

### 19.1. Serialization

Internal results can serialize to JSON, XML, binary formats, or row sets. Result types must map cleanly onto interchange formats.

Record example:

~~~json
{
  "id": "C-102",
  "name": "An",
  "email": null
}
~~~

### 19.2. Optional and Null in Serialization

An optional field may:

- Be omitted from the payload when absent.
- Appear with a `null` value.
- Use a wrapper or discriminator.

These representations are not equivalent. Consumers must know how absent fields differ from explicit `null` values.

### 19.3. Decimals and Precision

`Decimal` can serialize as a JSON number or string depending on precision requirements and consumer support. For money, binary floating-point numbers introduce rounding errors; contracts must specify exact representations.

### 19.4. Dates, Times, and Timezones

Temporal types must specify timezone, offset, and precision. Timestamps lacking timezones risk misinterpretation across systems.

### 19.5. Binary and Large Objects

Binary or large object results can return references, streams, or temporary URLs instead of inline payloads. Access permissions and expiration of references must be controlled.

### 19.6. Schema Metadata

APIs can expose schemas or content types so consumers know result types reliably. Never infer schemas solely from sample field names or values.

## 20. Query Results and Errors

### 20.1. An Error Is Not an Empty Result

A query returning zero rows can still be a success. Failures from timeouts or permission denials represent an error state.

### 20.2. Result Types

A DSL can model:

~~~text
Result<QueryData<T>, QueryError>
~~~

`QueryData` holds data; `QueryError` holds error categories and diagnostics.

### 20.3. Exception-Based APIs

Some runtimes throw exceptions on query failure. In that case, the return type describes successful data while failures flow through the exception channel. Contracts must document possible exceptions.

### 20.4. Error Categories

Categories may include:

- Syntax or validation errors.
- Type mismatches.
- Unknown fields or sources.
- Permission denied.
- Connection failures.
- Timeouts.
- Cardinality violations.
- Serialization errors.
- Cancellation.

### 20.5. Partial Results

In streaming queries, errors can occur after part of the stream has already been consumed. The runtime must specify whether consumers can keep received items or must treat the whole operation as failed.

### 20.6. Warnings and Metadata

Queries can succeed with warnings—for example, when results are truncated or a source is skipped by policy. Warnings must never be conflated with errors.

## 21. Result Types and Query Execution Plans

### 21.1. Logical Result Types

Logical result types describe what a query commits to return regardless of whether it runs on a database, in-memory engine, or remote service.

### 21.2. Physical Representations

Backends can represent results using:

- Row cursors.
- JDBC `ResultSet`.
- In-memory records.
- Arrow-like columnar batches.
- Stream messages.
- Remote page responses.

Physical representations can vary while mapping to the exact same logical result contract.

### 21.3. Materialization

Materialization converts backend results into runtime objects or collections, consuming CPU and memory. The query planner can defer materialization or read only required fields.

### 21.4. Projection Pushdown

When a consumer requests only a few fields, the planner can push projection down to the database to reduce transfer volume. Result types must still accurately reflect the chosen fields.

### 21.5. Aggregate Pushdown

`count` or `sum` can be computed at the source. Backends must preserve null, overflow, and numeric type semantics defined by the DSL.

### 21.6. Columnar vs. Row-Oriented Results

Row-oriented results store fields per row. Columnar results store values per column, often accelerating analytics. Logical schemas should remain independent of physical layout.

### 21.7. Backend Equivalence

Two backends must return equivalent results in type, cardinality, ordering, nulls, and error semantics. Physical representation differences must never alter the logical contract.

## 22. Results of Query Composition

### 22.1. Query Objects

A DSL can distinguish an unevaluated query expression from materialized data:

~~~text
Query<T>
~~~

`Query<T>` is an executable specification; `List<T>` is materialized data. Separating them enables pipeline composition and deferred execution.

### 22.2. Filter

Filtering preserves element type while potentially changing cardinality:

~~~text
Query<Customer> -> Query<Customer>
~~~

The element count can drop to zero.

### 22.3. Map or Select

Projection changes element type:

~~~text
Query<Customer> -> Query<String>
~~~

### 22.4. FlatMap

`FlatMap` turns each element into a collection and flattens the result:

~~~text
Query<Customer> -> Query<Order>
~~~

Cardinality can grow, shrink, or become zero depending on each element.

### 22.5. Union

Union combines two queries of compatible types:

~~~text
Query<OnlineOrder> union Query<StoreOrder>
~~~

The result type can be `Query<Order>` if both branches share the common supertype `Order`.

### 22.6. Distinct

`Distinct` preserves element type while altering cardinality and uniqueness semantics.

### 22.7. Sort

`Sort` preserves element type and cardinality while adding ordering semantics. If the sort key does not establish a total order, ties remain unstable.

## 23. Comprehensive Example: Customer Reporting Queries

Assume the schema contains:

~~~text
Customer {
    id: CustomerId,
    name: String,
    email: Optional<String>
}

Order {
    id: OrderId,
    customerId: CustomerId,
    total: Money,
    status: OrderStatus
}
~~~

### 23.1. Fetching a Single Customer

~~~text
query customerById(id: CustomerId):
    from Customer
    where id == input.id
    select Customer
    singleOrNone
~~~

Result type:

~~~text
Optional<Customer>
~~~

### 23.2. Fetching a List of Names

~~~text
query customerNames:
    from Customer
    orderBy name ascending
    select name
~~~

Result type:

~~~text
List<String>
~~~

### 23.3. Fetching Summary Records

~~~text
query customerSummaries:
    from Customer
    select {
        id: id,
        name: name,
        email: email
    }
~~~

Result type:

~~~text
List<{
    id: CustomerId,
    name: String,
    email: Optional<String>
}>
~~~

### 23.4. Counting Paid Orders

~~~text
query paidOrderCount(customerId: CustomerId):
    from Order
    where customerId == input.customerId
      and status == PAID
    select count()
~~~

The result type is `Long` or `Integer` per DSL conventions. The query returns a single scalar even when the source holds many `Order` records.

### 23.5. Total Revenue

~~~text
query paidRevenue:
    from Order
    where status == PAID
    select sum(total)
~~~

The result type can be `Money`. Behavior when zero `Order` records exist must be defined, such as `Money.zero` or `Optional<Money>`.

### 23.6. Revenue Report Grouped by Customer

~~~text
query revenueByCustomer:
    from Order
    where status == PAID
    groupBy customerId
    select {
        customerId: key,
        orderCount: count(),
        revenue: sum(total)
    }
~~~

Result type:

~~~text
List<{
    customerId: CustomerId,
    orderCount: Long,
    revenue: Money
}>
~~~

### 23.7. Paginating the Report

If the query includes `limit` and a cursor, the result can be `CursorPage<RevenueByCustomer>`. Consumers receive `items` and `nextCursor` to fetch subsequent pages.

This example shows how result types are determined by projections, aggregates, grouping, and pagination—not solely by source table types.

## 24. Common Mistakes

### 24.1. Confusing Element Type with Overall Result Type

A query selecting `Customer.name` has element type `String`, yet the overall result may be `List<String>`. Keep both type levels distinct.

### 24.2. Confusing Absent Rows with Null Fields

`Optional<Customer>` and a `Customer` with a nullable `email` represent two distinct cases. Conflating them discards business meaning.

### 24.3. Assuming Queries Always Have Ordering

Without `orderBy`, result order must not be part of the contract. Using `List` does not magically create stable ordering from a database.

### 24.4. Treating Partial Records as Full Entities

Projections fetching only a few fields cannot satisfy full entity invariants. Use dedicated projection types.

### 24.5. Failing to Define Aggregates on Empty Sets

`sum`, `average`, `min`, and `max` can vary across backends on empty inputs. Rules must be uniform across backends.

### 24.6. Ignoring Outer Join Nullability

Left joins can miss right-side matches. Keeping result fields non-null causes runtime errors for consumers.

### 24.7. Confusing Empty Pages with Absent Pages

A `Page` with empty `items` is still a valid result. `Optional<Page<T>>` represents a different concept.

### 24.8. Neglecting Stream Lifetimes

Streams hold open cursors or connections. Failing to close streams leaks pool connections.

### 24.9. Ignoring Error Channels

An empty result does not signify query failure. Timeouts, permission denials, and cardinality violations need dedicated representation.

### 24.10. Letting Backends Decide Semantics

If one backend returns `null` for an empty `sum` while another returns `0`, identical DSL queries diverge. Semantics must live in the DSL contract and be tested across backends.

## 25. Process for Determining Result Types

When designing a query or query DSL, apply these steps:

1. Identify source types and schemas.
2. Analyze projections to determine element shapes.
3. Infer types for each field or expression.
4. Determine cardinality from operators and constraints.
5. Compute nullability from schemas, outer joins, and expressions.
6. Define collection semantics: list, set, bag, table, or stream.
7. Define ordering and pagination metadata.
8. Specify aggregates and empty-data behavior.
9. Define error channels and cancellation.
10. Map logical types to physical backend representations.
11. Specify serialization contracts and schema versions.
12. Write contract tests for shape, types, and semantics.

## 26. Self-Assessment Questions

1. How does a result type differ from a source type?
2. Distinguish scalar, record, tuple, row, and table results.
3. How can cardinalities `1`, `0..1`, and `0..N` be represented?
4. How does `Optional<T>` differ from `Nullable<T>`?
5. Why does a left join alter result type nullability?
6. How do `List`, `Set`, `Bag`, and `Sequence` differ semantically?
7. Should a partial projection be treated as a full domain entity?
8. How do aggregates handle empty collections?
9. How does a `Page` result differ from a `CursorPage` result?
10. How do eager results differ from lazy streams?
11. How does query composition transform result types?
12. Why should logical result types remain independent of physical backend representations?
13. Which changes can break a result schema contract?
14. How can equivalence across multiple backends be tested?

## Conclusion

Result types define the shape, data types, cardinality, nullability, ordering, evaluation strategy, and error semantics of a query. In a query DSL, result types emerge from data sources, projections, joins, aggregates, grouping, pagination, and transformations. Scalar, record, tuple, row, table, collection, stream, nested, and union types each serve distinct needs.

A reliable query DSL distinguishes element types from whole-result types, missing rows from null fields, empty pages from absent results, and empty data from execution errors. The compiler should infer types from schemas and expressions, while the runtime preserves cardinality, ordering, precision, resource lifetimes, and cross-backend semantics. When result types are treated as explicit contracts, queries compose cleanly, APIs integrate smoothly, and schema evolution can be managed safely.
