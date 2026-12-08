# Combining Data Sources in a Query DSL

A Domain-Specific Language (DSL) for querying data often needs to read information from multiple places: database tables, files, APIs, event streams, catalogs, or application-provided data sources. A query might need to match orders with customers, combine current data with historical records, or merge results across multiple systems.

**Combining data sources** is the process of bringing data from two or more sources into the same query operation, and then relating, merging, or transforming them according to deterministic rules. In a query DSL, this is commonly expressed through join, union, subquery, lookup, append, or specialized combination operators.

For example, a reporting query might take orders from `orders` and customer names from `customers`:

```text
from orders as o
join customers as c
    on o.customerId == c.id
select {
    orderId: o.id,
    customerName: c.name,
    total: o.total
}
```

The combined result contains information from both sources. For the result to be accurate, the DSL must define source identification, join conditions, join types, unmatched record handling, duplicate handling, and the data type of each field.

Combining data sources is more than writing join syntax. It involves query semantics, schemas, access permissions, multi-backend execution capabilities, and processing costs.

## 1. Why Combine Data Sources?

Business information is often distributed across functions or systems. One source may store transactions, another customer profiles, and another shipping statuses. A report or decision frequently needs to synthesize these parts.

Common scenarios:

- Joining orders with customers to display buyer details.
- Joining products with inventory to identify sellable items.
- Matching events with user directories to analyze behavior.
- Combining current data with change history.
- Merging results from multiple files sharing the same structure.
- Combining database data with external APIs or catalogs.
- Reconciling data across systems to detect discrepancies.

A good DSL clearly describes relationships between sources and keeps queries readable. It also allows the compiler or query engine to choose a suitable execution strategy instead of forcing users to write low-level integration code.

## 2. Data Sources and Source Identification

Before combining, a query must declare which sources will be used. A source can be a table, view, collection, file, stream, API endpoint, or subquery.

For example:

```text
from database.sales.orders as o
from database.crm.customers as c
```

Identifiers can be fully qualified by namespace or shortened using aliases.

### Aliases

An alias is a short name representing a source within the query scope.

```text
from orders as o
join customers as c
    on o.customerId == c.id
```

Aliases avoid repeating long names and disambiguate sources with colliding field names. If both sources have an `id` field, `o.id` and `c.id` remain unambiguous.

### Alias Scope

An alias is typically valid only within the query block where it is declared. Subqueries may have their own scopes. The DSL must specify whether inner aliases can see outer aliases and whether shadowing is permitted.

An alias must not silently change meaning in other parts of the query. Name resolution must remain consistent with the language's scoping rules.

## 3. Schema of Each Source

The query engine needs each source's data structure to validate field names, data types, and combination conditions.

For example:

```text
schema Order {
    id: String
    customerId: String
    total: Decimal
    createdAt: DateTime
}

schema Customer {
    id: String
    name: String
    region: String
}
```

When combining two sources, the compiler can verify that both `o.customerId` and `c.id` are `String`. If one side is `String` and the other is `Integer`, the DSL must define whether a valid conversion exists or a type error must be raised.

Schemas can come from:

- Declarations inside the DSL.
- Database catalogs.
- Metadata registries.
- Versioned schema files.
- API contracts.
- Event stream schema registries.
- Application-registered adapters.

Schemas should carry versions or revisions. If source structure changes, previously compiled queries or cached plans may become invalid.

## 4. What Is a Join?

A **join** combines records from two sources based on a relational condition. Typically, this condition compares one or more keys across both sources.

For example:

```text
from orders as o
join customers as c
    on o.customerId == c.id
select o.id, c.name, o.total
```

For each order, the engine locates the customer whose `id` equals `customerId`. When found, the result contains fields from both records.

### Equi-Join

An equi-join uses equality comparisons in the join condition:

```text
on o.customerId == c.id
```

This is the most common form when relating two tables by key.

### Non-Equi Join

A non-equi join uses other conditions such as less-than, greater-than, or value intervals:

```text
join pricing as p
    on o.createdAt >= p.validFrom
   and o.createdAt < p.validUntil
```

This example finds the price effective at the time the order was created. Non-equi joins can be more expensive and require deterministic rules if multiple intervals match simultaneously.

## 5. Basic Join Types

Join types differ in how they handle records with no matching partner.

### Inner Join

Retains only record pairs satisfying the join condition. Unmatched records from either source are excluded.

```text
from orders as o
inner join customers as c
    on o.customerId == c.id
```

Inner join fits cases where only orders with a matching customer are relevant.

### Left Outer Join

Retains all records from the left source. If no matching record exists on the right, right-side fields become null or missing according to DSL semantics.

```text
from orders as o
left join shipments as s
    on o.id == s.orderId
```

This query retains orders that do not yet have a shipment.

### Right Outer Join

Retains all records from the right source and populates left-side data when matched. Some DSLs or query backends do not support this directly; it can be expressed by swapping source order and using a left join.

### Full Outer Join

Retains all records from both sides. Unmatched records have missing fields filled on the opposite side.

### Cross Join

Produces the Cartesian product of two sources: every left record combines with every right record. If source A has $m$ records and source B has $n$ records, the result can contain $m \times n$ records.

Cross joins are useful when intentionally generating all combinations, but they can expand row counts rapidly. A query engine should warn or enforce limits when output size risks growing too large.

## 6. Illustrating Join Results

Suppose `orders` has keys `O1, O2, O3` and `shipments` has `O1, O3, O4`.

| Join | Keys present in result |
|---|---|
| Inner | O1, O3 |
| Left | O1, O2, O3 |
| Right | O1, O3, O4 |
| Full outer | O1, O2, O3, O4 |

In this example, `O2` has no shipment and `O4` has no matching order.

Importantly, joins do not automatically repair missing data. They merely apply rules to keep or discard records. The query author must decide whether unmatched records should be retained.

## 7. Join Keys and Data Quality

Join conditions typically rely on a shared key. Keys can be:

- Primary keys and foreign keys.
- Business keys such as customer code.
- Composite keys across multiple fields.
- Temporal keys or effective intervals.
- Keys normalized from multiple attributes.

Composite key example:

```text
join inventory as i
    on o.productId == i.productId
   and o.warehouseId == i.warehouseId
```

Joining only on `productId` while omitting `warehouseId` could pull inventory from the wrong warehouse.

### Non-Unique Keys

If the right side has multiple records sharing a key, one left-side record can produce multiple result rows. This can be intended behavior (e.g., a customer with multiple addresses) or a data error if the key was expected to be unique.

A DSL can support constraints or annotations describing cardinality, such as one-to-one, one-to-many, or many-to-one. The engine can use this information for data validation or plan optimization.

### Key Normalization

Some systems require normalization before comparison, such as trimming whitespace, normalizing casing, or mapping codes. Normalization must be explicit in the query or schema; never apply it silently, as doing so can conflate distinct values into the same key.

## 8. Cardinality and Result Row Counts

Cardinality describes how many records can relate across two sources.

| Relationship | Meaning |
|---|---|
| One-to-one | Each left record matches at most one right record |
| One-to-many | One left record can match multiple right records |
| Many-to-one | Multiple left records can match the same right record |
| Many-to-many | Both sides can have multiple matching records |

For example, one customer having many orders is a one-to-many relationship from `customers` to `orders`.

Cardinality directly governs result row count. If a table has 100 customers and each averages 20 orders, joining them yields roughly 2,000 rows.

If the query engine knows cardinality beforehand from schemas or statistics, it can pick better join algorithms and estimate costs more accurately.

## 9. Nulls and Join Conditions

Null handling must be explicit because many query languages use three-valued logic: `true`, `false`, and `unknown`.

In SQL, `null == null` does not return `true`; it evaluates to `unknown`. A DSL may adopt similar semantics or define null-safe equality.

For example:

```text
on o.customerId == c.id
```

If either key is null, the condition may fail to match. If matching two null values is desired, the DSL needs explicit null-safe comparison syntax or functions.

### Nulls in Outer Joins

With a left join, right-source fields can become null when no partner record is found. Consequently, result types must reflect potential absence.

If `c.name` is normally `String`, after a left join it may become `Optional<String>` or `Nullable<String>` depending on the type system.

### Distinguishing Data Nulls from Join Nulls

A field may already be null in the source record, or it may be null because no matching partner record existed. If distinguishing the two cases is necessary, the query can check the key or a presence marker on the right source.

## 10. Duplicate Rows and Distinct

Joins can produce duplicate records when keys are non-unique or inputs already contain duplicates.

For example, `orders` has one order `O1`, while `customers` has two rows with id `C1`. Joining on `customerId` causes `O1` to appear twice.

Do not automatically deduplicate every join. Duplicates may accurately reflect many-to-many data. When deduplication is needed, apply `distinct` or aggregation explicitly.

```text
from orders as o
join customers as c
    on o.customerId == c.id
select distinct o.id, c.name
```

`Distinct` carries a cost because the engine must compare or track seen values. Whenever possible, fix the join condition or ensure source uniqueness if unintended duplication is the root cause.

## 11. Union and Merging Result Sets

**Union** combines rows from two queries into a single combined result set. Unlike a join, union stacks rows sharing the same structure rather than combining columns side-by-side.

For example, two sources holding orders by region:

```text
from northOrders
select id, total, "north" as region

union all

from southOrders
select id, total, "south" as region
```

### Union Distinct

Union can eliminate duplicate rows according to DSL semantics.

### Union All

`Union all` keeps all rows, including duplicates. It is usually faster because it skips deduplication.

### Schema Compatibility

Both union branches must have compatible column counts and unifiable data types. If one branch returns `Integer` and the other returns `Decimal`, the type system may apply widening conversion if defined.

Column names, column order, and nullability must also be handled consistently. Use explicit named projections to avoid accidentally matching unrelated fields purely by position.

## 12. Append, Merge, and Lookup

Beyond join and union, some DSLs offer specialized combination operators.

### Append

`Append` attaches records from one source onto another dataset, typically preserving order or partitioning per defined semantics.

### Merge

`Merge` updates or reconciles records by key. For example, syncing customer profiles from two sources and keeping the newer timestamped record.

```text
merge customerProfiles using incomingProfiles
    key by customerId
    when matched update
    when not matched insert
```

`Merge` can mutate target data, so it requires transactions, write permissions, and conflict resolution rules.

### Lookup

`Lookup` retrieves a value or record from a reference source—for example, looking up region names from `regionCodes`. Lookups can be optimized with indexes or caches.

These operators have distinct semantics; avoid using a generic verb like "combine" without clarifying whether columns are joined, rows are concatenated, target data is updated, or references are looked up.

## 13. Subqueries and Derived Data Sources

A source can be the output of another query. This is a *derived source*.

For example:

```text
from (
    from orders
    where status == "paid"
    group by customerId
    select customerId, sum(total) as lifetimeValue
) as totals
join customers as c
    on totals.customerId == c.id
select c.name, totals.lifetimeValue
```

Subqueries split complex queries into meaningful steps. The subquery alias acts as the derived source's schema.

### CTEs or Named Queries

Some DSLs support declaring named intermediate sources:

```text
with paidTotals as (
    from orders
    where status == "paid"
    group by customerId
    select customerId, sum(total) as amount
)
from paidTotals as p
join customers as c
    on p.customerId == c.id
select c.name, p.amount
```

Named queries promote reuse and clarify structure. The query engine can inline or materialize them depending on the execution plan.

## 14. Combining Heterogeneous Sources

Not every source is a relational table. A DSL can combine a database with files, APIs, or streams.

For example:

- A database stores orders.
- A CSV holds updated exchange rates.
- An API supplies delivery statuses.
- An event stream records payment events.

Each source's adapter must convert its data into a model the query engine understands.

### Source Adapters

Adapters can be responsible for:

- Connecting and authenticating.
- Reading schemas or metadata.
- Converting data types.
- Paginating or streaming.
- Mapping source errors to diagnostics or runtime errors.
- Executing pushed-down filters or projections when supported.

### Pushdown

If a data source supports querying, the engine can push filters, projections, or aggregations down to the source instead of pulling all data over.

For instance, reading only current-month orders saves far more resources than downloading the entire history and filtering in memory.

### Consistency Boundaries

Different sources update on independent schedules. A query joining a database snapshot with a live API may not reflect a single point in time. The DSL must specify the consistency model or acknowledge approximate alignment per business needs.

## 15. Combining Streams and Static Data

Some query DSLs process continuous event streams. When joining a stream with a reference table or another stream, time becomes part of the semantics.

For example, joining transaction events with an account table:

```text
from paymentEvents as p
join accounts as a
    on p.accountId == a.id
within 5 minutes
select p.amount, a.segment
```

In streaming systems, define:

- Event time: when the event actually occurred.
- Processing time: when the system processed the event.
- Window: time span used for grouping or joining.
- Watermark: threshold estimating late-arriving data.
- Late events: events arriving past their expected window.
- State retention: how long join state is kept.

Joining two unbounded streams without time bounds can require unbounded state. Windows or temporal conditions bound state size.

## 16. Temporal Joins and Time-Effective Data

A source may store multiple versions of an entity with validity intervals.

For example, a pricing table:

```text
productId | price | validFrom | validUntil
P1        | 100   | 2025-01  | 2025-06
P1        | 120   | 2025-06  | 2026-01
```

When querying an order, we need the price effective when the order was created.

```text
join productPrices as p
    on o.productId == p.productId
   and o.createdAt >= p.validFrom
   and o.createdAt < p.validUntil
```

If intervals overlap, an order may match multiple prices. Schemas or validators can enforce non-overlapping intervals if the domain requires it.

## 17. Projection After Combination

After a join or union, results may contain multiple fields with colliding names. Projection selects the required fields and names the output.

For example:

```text
select {
    orderId: o.id,
    customerId: c.id,
    customerName: c.name,
    orderTotal: o.total
}
```

Projection helps:

- Avoid field name ambiguity.
- Reduce data transferred between steps.
- Define a clear output schema.
- Hide unnecessary fields.
- Produce a stable result type for downstream steps.

Avoid wildcards in long-lived queries if source schemas can evolve uncontrollably. Adding a new column to a source could unintentionally alter the output shape.

## 18. Grouping and Aggregation After Combination

After combining sources, queries often aggregate by group.

For example, computing total order value per customer region:

```text
from orders as o
join customers as c
    on o.customerId == c.id
group by c.region
select {
    region: c.region,
    orderCount: count(o.id),
    revenue: sum(o.total)
}
```

Specify whether aggregation runs before or after the join. If a join multiplies rows, `sum` can be inflated incorrectly.

For example, an order joined with multiple shipments appears multiple times. Summing `o.total` after the join multiplies revenue by the number of shipments. Either aggregate `orders` first, use distinct by key, or shape the join to pick only the relevant shipment.

This is a common logic bug: the query succeeds, yet aggregate totals are wrong due to cardinality.

## 19. Query Planning and Execution Order

A query engine turns a DSL query into a logical plan and then a physical plan.

The logical plan captures intent: source scans, filters, joins, projections, aggregates. The physical plan picks concrete execution algorithms: hash join, nested loop, sort-merge join, index lookup, or pushdown.

```mermaid
flowchart TD
    A["Query DSL"] --> B["Parse and semantic analysis"]
    B --> C["Logical plan"]
    C --> D["Rewrite and optimization"]
    D --> E["Physical plan"]
    E --> F["Source adapters"]
    F --> G["Join / union / aggregate"]
    G --> H["Result"]
```

### Join Order

With multiple sources, join order strongly impacts cost. The engine may filter a large source first or join smaller sources early to shrink intermediate row counts.

### Join Algorithms

- **Nested loop join:** for each left row, find matching right rows; useful when one side is small or indexed.
- **Hash join:** build a hash table on one side's key and probe with the other; suited for equi-joins.
- **Sort-merge join:** sort both sides by key and merge sequentially; useful when data is already sorted or very large.
- **Index lookup:** use a source index to locate matching records.

The DSL defines semantics, while the optimizer selects the algorithm based on statistics and backend capabilities.

## 20. Filter Pushdown and Reducing Intermediate Data

If filters can apply before a join, the engine can usually shrink the number of records processed.

For example:

```text
from orders as o
where o.createdAt >= "2026-01-01"
join customers as c
    on o.customerId == c.id
select o.id, c.name
```

Some DSLs enforce fixed syntactic clause order; the optimizer can still transform the logical plan as long as semantics are preserved.

Projection pushdown also reduces read columns. Fetch only `customerId` from `orders` and `id`/`name` from `customers` if those are all that the join and output need.

Not every filter can be pushed down. Filters spanning both sources or invoking side-effecting functions cannot always move safely.

## 21. Distributed Joins and Large Data

When data sources reside across nodes or partitions, joins may require network data exchange.

Common strategies:

- **Broadcast join:** send the smaller source to every worker processing the larger source.
- **Shuffle join:** partition both sources by join key so matching keys land on the same partition.
- **Co-located join:** exploit data already co-partitioned or stored together.
- **Federated join:** combine data across systems through a coordinator.

Distributed joins consume network, memory, and disk spill resources. The query engine must track data sizes, key skew, and partition layout.

### Data Skew

If one key appears disproportionately often, a single partition can receive far more data than others. A few workers become bottlenecks even when overall load looks balanced.

The engine can detect skew and apply salting or specialized partitioning strategies when semantics allow.

## 22. Combining Data Sources and Transaction Consistency

When sources reside in the same database, a transaction can provide a consistent snapshot. When querying independent sources, there is no guarantee that all are read at the exact same instant.

For instance, `orders` might be read at 10:00:00 while `customer profile` comes from an API at 10:00:05. If the profile changed in between, the output mixes two different snapshots.

Possible consistency models include:

- Consistent snapshot from a single database.
- Shared read timestamp or version if sources support it.
- Eventual consistency.
- Best-effort read with per-source timestamps.
- Periodically synchronized materialized views.

The DSL or runtime should indicate the guaranteed consistency level. For financial reports or sensitive decisions, unsynchronized reads may be unacceptable.

## 23. Access Permissions and Data Source Security

Combining multiple sources expands the data scope visible to a query. Permissions must be checked for every source and operation.

Key principles:

- Authenticate the principal before opening any source.
- Check read permissions on each dataset/table/resource.
- Restrict sensitive columns if needed.
- Enforce row-level security by tenant or user.
- Prevent aliases or dynamic source names from bypassing allowlists.
- Never concatenate user input directly into source names or backend queries.
- Cap the amount of data read and returned.
- Audit which sources were accessed and by which execution.

### Least Privilege

A query that only needs to read `orders` and `customers` must not receive credentials with write or admin rights over the entire database.

Use per-source capabilities or a gateway that validates permissions prior to execution.

### Data Exfiltration

A query that combines sensitive data and writes it to an unauthorized output sink can leak information. Read permissions and write permissions must be checked independently; permission to read a source does not automatically grant permission to export it anywhere.

## 24. Dynamic Sources and User-Selected Sources

Some DSLs permit selecting sources via variables or parameters:

```text
from source(parameter("datasetName"))
```

This is flexible, but the source name must be validated before access. Arbitrary user input must never become a table name, file path, or URL.

A resolver can map logical source names to registered resources and verify the caller's permissions. Missing or unauthorized sources must return clear diagnostics or authorization errors.

Dynamic sources also impact schema inference and query planning. If the schema is unknown upfront, the engine may require runtime validation or declared schema contracts.

## 25. Debugging and Explaining Combined Results

When join results are wrong, users need visibility into:

- Which sources were read.
- Which resources aliases resolved to.
- The actual join condition.
- Row counts per source.
- How many records matched vs. did not match.
- Whether duplicates or nulls arose after the join.
- At which step filters and aggregations ran.

A tool can provide an explain plan:

```text
SourceScan orders
  Filter createdAt >= 2026-01-01
HashJoin on orders.customerId = customers.id
  SourceScan customers
Project orderId, customerName, total
```

An `analyze` mode can show estimated and actual row counts after each step. This helps surface unexpected join cardinality or unpushed filters.

When displaying sample data, enforce the same authorization and masking policies as normal execution.

## 26. End-to-End Example: Regional Order Report

Suppose we have three sources:

- `orders`: `id`, `customerId`, `total`, `createdAt`.
- `customers`: `id`, `name`, `region`.
- `refunds`: `orderId`, `amount`, `status`.

Goal: calculate net monthly revenue by region, counting only paid orders and completed refunds.

```text
from orders as o
join customers as c
    on o.customerId == c.id
left join refunds as r
    on o.id == r.orderId
where o.status == "paid"
  and o.createdAt >= "2026-10-01"
  and o.createdAt < "2026-11-01"
group by c.region
select {
    region: c.region,
    gross: sum(o.total),
    refunded: sum(coalesce(r.amount, 0)),
    net: sum(o.total) - sum(coalesce(r.amount, 0))
}
```

This query illustrates syntax, but cardinality must be examined. If an order has multiple refund rows, joining duplicates `o.total` per refund. A safer approach aggregates refunds by `orderId` first:

```text
with refundTotals as (
    from refunds
    where status == "completed"
    group by orderId
    select orderId, sum(amount) as refunded
)
from orders as o
join customers as c
    on o.customerId == c.id
left join refundTotals as r
    on o.id == r.orderId
where o.status == "paid"
  and o.createdAt >= "2026-10-01"
  and o.createdAt < "2026-11-01"
group by c.region
select {
    region: c.region,
    gross: sum(o.total),
    refunded: sum(coalesce(r.refunded, 0)),
    net: sum(o.total) - sum(coalesce(r.refunded, 0))
}
```

Here, `refundTotals` ensures each `orderId` has at most one aggregated row, preventing `order.total` from being duplicated on join.

## 27. Testing Multi-Source Queries

Tests must cover semantics rather than merely verifying that a query parses.

Key cases:

- Two sources with matching keys.
- One source containing unmatched records.
- Null keys.
- Duplicate keys on one or both sides.
- Composite keys.
- Incompatible data types.
- Left/full joins producing nullable fields.
- Unions with incompatible schemas.
- Subqueries and alias scoping.
- Temporal joins with overlapping validity intervals.
- Unavailable external sources.
- Denied access permissions.
- Large sources and high cardinality.
- Post-join aggregation not inflated by row multiplication.

### Golden Results and Fixtures

Small datasets with expected results can verify join semantics. Fixtures must include duplicates, nulls, and unmatched records, because simple unique-key datasets rarely uncover join bugs.

### Plan Verification

When changing the optimizer, verify key properties in the plan—such as pushed filters or broadcast joins chosen for small sources—rather than locking down exact plan text when multiple equivalent plans are valid.

## 28. Common Pitfalls

**Joining without a condition.** Can produce a cross join and explode row counts unexpectedly. Require explicit conditions or explicit cross-join syntax.

**Joining on incomplete keys.** Omitting part of a composite key can match records across tenants, warehouses, or time periods.

**Assuming keys are unique.** Source duplicates can multiply results. Enforce schema constraints or validate cardinality.

**Using inner join when unmatched records must be preserved.** Unmatched records are dropped. Choose left or full join per requirements.

**Misunderstanding null semantics.** Nulls in join conditions may not match as expected. Define null-safe comparisons when needed.

**Using distinct to mask join errors.** Stripping duplicates after a join can hide a many-to-many relationship or drop valid data.

**Aggregating after a many-to-many join.** Values can be multiplied. Aggregate beforehand or control cardinality.

**Unioning columns positionally without schema checks.** Branches can misalign fields. Use named projections and type-compatibility validation.

**Combining sources with different snapshots without stating it.** Results may be temporally inconsistent. Document the consistency model.

**Reading excessive data from sources.** Failing to push down filters or projections increases cost. Leverage source capabilities and query plans.

**Not checking permissions per source.** A query might read data beyond the caller's privileges. Enforce authorization on every source and output.

## 29. Process for Designing Multi-Source Queries

When building or authoring a multi-source query, follow this sequence:

1. List required sources and identify the real resource behind each source name.
2. Load the schema and version of each source.
3. Declare clear aliases within each query scope.
4. Identify business relationships and join keys.
5. Check key uniqueness, nullability, and cardinality.
6. Choose inner, left, right, full, or cross join based on record retention rules.
7. Specify semantics for nulls and duplicates.
8. For unions, ensure branches have compatible schemas and types.
9. Use subqueries or pre-join aggregation when needed to avoid row multiplication.
10. Define the consistency model if sources update independently.
11. Apply filters and projections early when semantics permit.
12. Verify read access on each source and write access on output sinks.
13. Inspect explain plans and cost estimates.
14. Test unmatched rows, duplicates, nulls, and large datasets.
15. Record provenance and metadata so results remain explainable.

## 30. Self-Check Questions

1. What is combining data sources and why must a query DSL support it?
2. What problem do source aliases solve when multiple sources share field names?
3. How do source schemas support the parser, type checker, and query planner?
4. Distinguish inner, left, right, full outer, and cross joins.
5. How do equi-joins and non-equi joins differ?
6. In what situations is a composite key required?
7. How do one-to-one, one-to-many, and many-to-many cardinalities affect result row counts?
8. How are nulls handled in join conditions and outer joins?
9. Why should duplicates not be removed automatically after every join?
10. How does union differ from join in combining rows and columns?
11. When should a subquery or CTE be used as a derived source?
12. How do source adapters and pushdown support combining databases with APIs or files?
13. What temporal factors must temporal joins and stream joins control?
14. Why can aggregating after a join produce wrong results in a one-to-many relationship?
15. Which scenarios suit hash join, nested loop, and sort-merge join?
16. How does filter pushdown reduce costs?
17. How can distributed joins encounter data skew and network shuffles?
18. How do you enforce read permissions per source and export permissions separately?
19. Design a reporting query using `orders`, `customers`, and `refunds`, explaining join types, cardinality, and how to prevent revenue duplication.

Combining data sources enables a query DSL to express business questions spanning multiple systems. When source identity, schemas, join semantics, cardinality, nulls, duplicates, consistency, query planning, and authorization are clearly defined, query results become understandable, reliable, and optimizable across diverse backends.
