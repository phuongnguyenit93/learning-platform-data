# Goals of a Query DSL

## 1. What is a Query DSL?

A query DSL (query Domain-Specific Language) is a language designed to describe searching, filtering, combining, grouping, sorting, and transforming data within a specific domain. Instead of expressing every operation with a general-purpose API or the statements of a database management system, users can use constructs close to how they understand the data and business questions.

For example, a DSL for sales data might be written as:

~~~text
from Orders
where status == APPROVED
  and total > money(1000000, VND)
select orderId, customerId, total
order by total descending
limit 20
~~~

The query describes the set of approved orders whose total exceeds a threshold, selecting only certain fields and sorting by total. A query engine can translate this expression into SQL, a document database query, a service query, or another execution plan.

A query DSL does not necessarily have to be a complete language like SQL. It may provide only a limited set of operations for one kind of data or one use case, such as filtering logs, searching products, querying a graph, analyzing events, or reading data from an API.

## 2. Core Goals of a Query DSL

The central goal is to allow users to express **the data they need and how they want to transform it** using a clear, verifiable, and efficiently executable model.

A well-designed query DSL typically aims for the following goals:

1. Expressing data questions in domain terms.
2. Separating query intent from storage or backend details.
3. Providing consistent syntax for filtering, projection, joining, grouping, and ordering.
4. Detecting errors in field names, data types, and operations before execution when possible.
5. Allowing the engine to optimize the execution plan.
6. Controlling access permissions, sensitive data, and query cost.
7. Composing small queries into readable and reusable pipelines.
8. Supporting tooling such as editors, completion, diagnostics, and documentation.
9. Maintaining stable semantics when backends or schemas change.
10. Producing results that can be explained, traced, and tested.

These goals can conflict. A very concise syntax can be hard to extend; a DSL supporting too many backends may have to restrict features; a flexible query can be difficult to cost-control. The design needs to establish priorities based on the target domain.

## 3. Expressing Questions in the Domain Language

Users typically think in business concepts rather than tables, columns, indexes, or collection names. A query DSL can bring those concepts directly into its syntax.

For example, in a commerce domain:

~~~text
from Orders
where customer.isActive
  and orderDate during currentMonth()
select customer, total
~~~

The author focuses on Orders, customer, orderDate, and total. The schema or mapping layer is responsible for determining which tables, columns, relationships, or APIs they correspond to.

In an observability domain, a query DSL might use:

~~~text
from Logs
where severity >= WARN
  and service == "payment"
group by service
count
~~~

Operators describe the type of logs they want to inspect and how to aggregate them without needing to know which partition stores the data.

### 3.1. Business-Meaningful Terminology

Names in a DSL should reflect the vocabulary that domain users understand. If users talk about an "overdue order", the query DSL can provide an `overdue` property or predicate instead of forcing them to write complex conditions across multiple timestamp columns.

However, this abstraction must have a precise definition. `overdue` needs to define the reference timestamp, timezone, order statuses, and how missing data is handled. A business-friendly name without clear semantics feels easy to use while producing unpredictable results.

### 3.2. One Domain Can Have Multiple Views

Data analysts, developers, and operators may use the same underlying data while asking different questions. A DSL can provide role-based views or entities:

- Analysts query metrics and dimensions.
- Developers query entities and relationships.
- Operators filter logs, events, and workflow states.

These views can share the same query engine while exposing different vocabularies and access permissions.

## 4. Separating Query Intent from Storage Implementation

An important goal is avoiding forcing users to know every backend detail. A query DSL can define a logical data model and map that model to physical data sources.

For example:

~~~text
from CustomerOrders
where customerId == "C-1024"
select orderId, total, status
~~~

In a relational backend, `CustomerOrders` might be implemented as a JOIN between the `customer` and `orders` tables. In a document backend, it might be a collection or an aggregation pipeline. In a service API, the engine might call an endpoint and filter the permitted subset of data.

This separation provides:

- The same query can run across multiple backends if they support the same semantics.
- Physical schemas can change without changing query sources.
- Users focus on data logic rather than storage layout.
- The engine can choose an execution strategy suited to the backend.

However, backend independence is not free. Some backends do not support the same operations, data types, or transactions. A DSL must declare capabilities and limitations rather than pretending every query runs identically everywhere.

## 5. Declaring What to Retrieve Instead of Step-by-Step Instructions

Many query DSLs use a declarative style. The author describes the desired result, while the engine decides how to execute it.

For example:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'APPROVED'
GROUP BY customer_id;
~~~

The query states that it wants the total amount per customer for approved orders. It does not specify which file to read first, which index to use, how to partition data, or on which node to run the aggregation.

A dedicated query DSL can express the same intent:

~~~text
from Orders
where status == APPROVED
group by customerId
aggregate totalAmount = sum(total)
select customerId, totalAmount
~~~

The query optimizer can reorder filters, select indexes, or push operations down to the database as long as the observable result conforms to the DSL's semantics.

### 5.1. Declarative vs. Imperative

| Aspect | Declarative query | Imperative procedure |
|---|---|---|
| Author describes | Desired result or relationship | Steps to execute |
| Optimization freedom | Engine has broad freedom to choose an execution plan | Sequence is usually specified by the author |
| Readability | Usually closer to the data question | Can be more verbose |
| Step-by-step control | Lower at the syntax level | Higher |
| Example | Filter orders by status | Open a cursor, read row by row, check condition, append to list |

A query DSL can combine both styles. Some use cases require step-by-step pipelines or streaming processing; in those cases, logical transformation steps should be distinguished from runtime control directives.

## 6. Expressing Fundamental Query Operations

A query DSL needs to choose a core set of operations suited to its domain. For relational or collection-oriented data, common operations include:

### 6.1. Source or FROM

Specifies the input dataset:

~~~text
from Orders
~~~

A source can be a table, collection, view, event stream, file, API endpoint, or subquery.

### 6.2. Filter or WHERE

Selects elements satisfying a condition:

~~~text
where status == APPROVED and total > threshold
~~~

Predicates should have clear type and null rules. Missing values should not silently evaluate to false or true without documented semantics.

### 6.3. Projection or SELECT

Selects only the required fields:

~~~text
select orderId, customerId, total
~~~

Projection reduces the data that must be transferred and clarifies the query output. It can also restrict sensitive data if the schema and policies support it.

### 6.4. Ordering

Sorts the results:

~~~text
order by createdAt descending, orderId ascending
~~~

If multiple elements have the same sort key value, results may be unstable unless there is a tie-breaker. A DSL should allow specifying secondary ordering when determinism matters.

### 6.5. Limit and Pagination

Limits the number of results:

~~~text
limit 50
~~~

Pagination can use offset or cursor. Cursor pagination is generally more stable on large, changing datasets, but requires stable ordering rules and a cursor that cannot be arbitrarily tampered with.

### 6.6. Grouping and Aggregation

Groups data and computes values per group:

~~~text
from Orders
where status == APPROVED
group by customerId
aggregate orderCount = count(),
          totalValue = sum(total)
~~~

Common aggregate functions include `count`, `sum`, `average`, `min`, and `max`. A DSL needs to define return types, null behavior, and handling of empty collections.

## 7. Combining Data from Multiple Sources

A query DSL may need to express relationships across datasets:

~~~text
from Orders as o
join Customers as c on o.customerId == c.id
where c.region == "NORTH"
select o.orderId, c.name, o.total
~~~

Joins allow combining information from multiple sources. However, joins can multiply row counts, introduce duplicates, or consume substantial resources. A DSL should distinguish inner join, left join, semi-join, or equivalent combination operations if the domain requires them.

### 7.1. Relationships and Cardinality

If one customer has multiple orders, joining Customer with Orders produces multiple rows for the same customer. DSL documentation should explain one-to-one, one-to-many, and many-to-many relationships.

### 7.2. Cross-Source Queries

A query may combine a database, a search index, and a service API. The query engine needs to determine which operations can be pushed down to each source, which must execute in an intermediate layer, and how to limit data transferred between sources.

Not every backend supports transactions or consistent snapshots. A query DSL needs to describe consistency semantics when a query reads multiple independently changing sources.

## 8. Type Safety and Pre-Execution Checks

A query DSL should detect errors derivable from the schema early:

- Non-existent source name.
- Field missing from a type.
- Comparing two incompatible types.
- Calling a non-existent function.
- Using aggregation on an inappropriate type.
- Projection output not matching the output schema.
- Using an operation unsupported by the backend.

For example:

~~~text
from Orders
where total > "one million"
~~~

If `total` has type `Money` and a string cannot be compared with `Money`, the compiler or validator should report an error before sending the query to the backend.

### 8.1. Type Inference

A DSL can infer expression types from the schema:

~~~text
from Orders
select total * 0.1 as estimatedTax
~~~

If `total` is `Money`, the system needs to know what type multiplying by a scalar produces, as well as scale and rounding rules. Type inference should not rely solely on generic numeric types if the domain defines specialized types.

### 8.2. Nullability

Fields may be nullable or optional. For example:

~~~text
where shippingAddress.city == "Hanoi"
~~~

If `shippingAddress` can be null, the DSL must specify whether member access returns null, produces an unknown predicate, or raises an error. Another option is requiring optional access syntax or explicit existence checks.

## 9. Domain Data Types and Semantics

Query DSLs often need to support domain-meaningful data types:

- `Money` and `Currency`.
- `Date`, `Time`, `Instant`, and `Duration`.
- Identifiers such as `CustomerId` or `OrderId`.
- `GeoPoint` and `Distance`.
- `Percentage` and unit-aware `Quantity`.
- Enums and business states.

For example:

~~~text
where total > money(500, USD)
  and distance(customer.location, store.location) < kilometers(10)
~~~

Domain types prevent unit mismatches or misinterpreting raw values. The DSL needs to define:

- Comparison rules.
- Addition, subtraction, multiplication, and division.
- Unit conversions.
- Precision and rounding.
- Timezone and calendar semantics.
- Literal serialization.

A query DSL for financial data should not silently compare money values in two different currencies. It may require explicit conversion or use an established currency context.

## 10. Composability and Query Reuse

Composability is the ability to combine smaller queries or transformations into larger queries while maintaining an understandable structure.

For example:

~~~text
let activeOrders =
    from Orders
    where status == APPROVED;

let highValueOrders =
    activeOrders
    where total > threshold;

highValueOrders
    select orderId, customerId, total
    order by total descending
~~~

Splitting a query into parts helps:

- Reuse filter logic.
- Name intermediate datasets.
- Test step by step.
- Reduce expression duplication.
- Organize large queries into modules.

### 10.1. Query Pipelines

A DSL can express transformations as a pipeline:

~~~text
Orders
    |> filter(status == APPROVED)
    |> filter(total > threshold)
    |> groupBy(customerId)
    |> aggregate(totalValue = sum(total))
    |> sortBy(totalValue descending)
~~~

A pipeline shows data flowing through transformations in order. However, if the DSL is declarative, the written order may not be the physical execution order. The engine can still optimize while preserving semantics.

### 10.2. Named Queries and Modules

Commonly used queries can be named and exported:

~~~text
query approvedOrders(minimum: Money) {
    from Orders
    where status == APPROVED and total >= minimum
}
~~~

Named queries can be invoked in multiple places, documented, and type-checked like functions. Parameter binding and mechanisms to prevent string concatenation into queries must be defined.

## 11. Abstraction and Reusing Domain Logic

A goal of a query DSL is encapsulating repeated logic into named abstractions with clear contracts.

For example:

~~~text
predicate isOverdue(invoice: Invoice, at: Instant) {
    invoice.dueDate < at and invoice.status != PAID
}

from Invoices
where isOverdue(invoice, now())
select invoice.id, invoice.dueDate
~~~

The `isOverdue` predicate centralizes the business rule in one place. When the definition of overdue changes, queries using the predicate can be updated consistently.

Abstractions can include:

- Named queries.
- Reusable predicates.
- Views or derived datasets.
- Typed functions.
- Bounded macros or templates.
- Role-based schema views.

Each abstraction must define parameters, scope, visibility, dependencies, and semantics. Avoid overly generic abstractions that are hard for users to understand or impossible for the optimizer to analyze.

## 12. Query Optimization as a Goal of Declarative Languages

A structured query DSL enables the engine to optimize queries based on intent rather than executing the exact steps written by the user.

Common optimizations include:

- Predicate pushdown: pushing filters closer to the data source.
- Projection pushdown: reading only required fields.
- Join reordering: changing the order of joins.
- Index selection: choosing suitable indexes.
- Constant folding: precomputing constant expressions.
- Common subexpression elimination: reusing identical expressions when safe.
- Partition pruning: skipping irrelevant partitions.
- Aggregation pushdown: performing aggregation at the backend.
- Limit pushdown: limiting data early when semantics allow.

For example:

~~~text
from Orders
where region == "NORTH"
  and status == APPROVED
select orderId, total
~~~

The engine can select an index on `region`/`status` and read only `orderId` and `total`. The query author does not need to know the specific index.

### 12.1. Preserving Semantics During Optimization

Not every operation can be reordered. For example, limit before sort usually differs from sort before limit:

~~~text
sortBy(total descending)
limit 10
~~~

is not equivalent to taking `limit 10` first and then sorting if the source has more than 10 elements.

Functions with side effects, randomness, current time, or non-deterministic results also restrict optimization. A query DSL should favor pure expressions and explicitly declare impure operations.

### 12.2. Explain Plans

A useful query DSL can provide an `explain` command or API to inspect the execution plan:

~~~text
explain {
    from Orders
    where status == APPROVED
      and total > threshold
    select orderId, total
}
~~~

The plan can report sources, indexes, filters, projections, joins, and estimated costs. This helps developers understand why a query is slow and how the engine intends to run it.

## 13. Performance and Cost Predictability

A query DSL should help users understand or bound query cost. Even a short statement can scan billions of records or produce a massive join.

Mechanisms that can be provided include:

- Default or maximum limits.
- Query timeouts.
- Scan budgets or cost budgets.
- Limits on join count or subquery nesting depth.
- Result size limits.
- Concurrency limits.
- Explain plans and estimated costs.
- Warnings for full scans or missing filters.

For example:

~~~text
from Events
where timestamp >= startOfDay()
  and service == "checkout"
limit 1000
options {
    timeout: 5s
    maxScan: 100000
}
~~~

Illustrative options must be enforced by the runtime. Configuration limits should not be exposed if the engine does not actually apply them.

### 13.1. Pagination

Offset pagination is simple:

~~~text
limit 50
offset 100
~~~

However, when data changes between pages, records can be duplicated or skipped. Cursor pagination uses an ordering key to continue after the last element:

~~~text
pageSize 50
after cursor
~~~

Cursors should be generated and validated by the engine; clients should not be allowed to arbitrarily modify them to arbitrary positions if they encode internal state.

## 14. Security and Data Access Control

A query DSL is often the boundary between users and data. A sound design needs to control:

- Which sources a user may query.
- Which fields may be read.
- Which records are visible.
- Which functions or operators may be called.
- Whether a query may access sensitive data.
- How many resources a query may consume.

### 14.1. Authorization

Permissions must be checked on the server or a trusted data service. Having a field appear in the DSL schema does not mean every user is allowed to read it.

Controls can include:

- Row-level security.
- Column-level security.
- Tenant isolation.
- Role-based access control.
- Attribute-based access control.
- Per-data-source capabilities.

For example, two users running the same query may receive different sets of records due to tenant policies. This must be backend-enforced semantics, not dependent on clients adding their own filters.

### 14.2. Parameter Binding and Injection

Queries should never be built by concatenating user data strings:

~~~text
query = "from Users where name == '" + input + "'"
~~~

Instead, use parameters:

~~~text
from Users
where name == :name
~~~

The runtime passes the `name` value via parameter binding. This separates query structure from input data and enables backends to use prepared statements or equivalent mechanisms.

### 14.3. Allowlists and Capabilities

If the DSL allows function calls, the registry should expose only approved functions. Queries should not be able to call arbitrary host application APIs or internal methods.

## 15. Protecting Sensitive Data and Privacy

A query DSL may access emails, phone numbers, addresses, financial records, or health data. The design must determine:

- Which sensitive fields may be queried.
- Who has access rights.
- Which data must be masked or tokenized.
- Whether results may be exported.
- Whether query logs record literals or sensitive parameters.
- Whether results require auditing.

A query log should be able to record the query template, identity, source, duration, and returned row count without necessarily logging all parameters or sensitive results.

Masking should be applied at a trusted data boundary. Fields should not merely be hidden in the UI while all sensitive data is still returned to the client.

## 16. Portability and Backend Portability

A query DSL may target multiple backends, but portability needs a defined scope.

Differences between backends include:

- Data types and operations.
- Null semantics.
- Collation and string comparison.
- Timezone and date arithmetic.
- Joins and nested data.
- Transactions and consistency.
- Full-text search.
- Geospatial operations.
- Window functions and aggregations.
- Query limits or API rate limits.

Capabilities can be categorized:

~~~text
Core query features:
  filter, projection, sort, limit

Optional capabilities:
  fullTextSearch
  geoDistance
  windowFunctions
  recursiveQuery
~~~

The query validator can verify that the target backend supports the required capabilities before execution.

### 16.1. Portable Subset

A DSL can define a core set of features with consistent semantics across all supported backends. Extended features are attached to specific capabilities or dialects.

This is better than silently translating an operation into a roughly similar but non-equivalent behavior.

### 16.2. Dialects

Dialects allow a backend to expose specific syntax or features:

~~~text
using backend "warehouse"
  supports windowFunctions
~~~

Dialects must be versioned and documented. If a query depends on backend-specific features, portability across backends is restricted and should be made explicit.

## 17. Determinism and Consistency

A query can return different results across two runs if data changes, ordering is unspecified, or the query uses current-time functions.

A DSL should clarify:

- Whether snapshot consistency is provided.
- Whether ordering is guaranteed without `order by`.
- Whether `now()` is fixed at query start time or re-evaluated per call.
- How null and missing values are handled.
- Whether multi-source queries share the same snapshot.
- How long results can be cached.

For example:

~~~text
let evaluationTime = now();

from Invoices
where dueDate < evaluationTime
~~~

Capturing the timestamp once ensures all parts of the query use the same point in time if DSL semantics define this binding as immutable within execution.

Never assume a database always returns rows in the same order without explicit ordering.

## 18. Streaming Queries and Real-Time Data Querying

Some query DSLs operate not on static datasets, but on event streams:

~~~text
from PaymentEvents
window tumbling 5 minutes
group by merchantId
aggregate failedPayments = count(where status == FAILED)
where failedPayments > 20
emit alert
~~~

Streaming queries require concepts such as:

- Event time and processing time.
- Windows: tumbling, sliding, or session.
- Watermarks and late events.
- State retention.
- Delivery guarantees.
- Checkpointing and recovery.
- Ordering and partitioning.

These are specialized semantics that cannot be derived from queries over static tables. The DSL must clearly define when windows close and how late-arriving events are handled.

## 19. Query DSLs for Different Data Models

Not every query is table-and-row relational.

### 19.1. Document Queries

Document databases typically contain nested objects:

~~~text
from Customers
where address.city == "Da Nang"
select id, name, address.postalCode
~~~

The DSL needs to define nested field access, array predicates, and missing fields.

### 19.2. Graph Queries

Graph queries find paths or relationships:

~~~text
from Person
match (person)-[:PURCHASED]->(product)
where product.category == "BOOK"
return person, product
~~~

A graph DSL needs to define nodes, edges, direction, path length, and traversal bounds.

### 19.3. Search Queries

Search DSLs may prioritize full-text search, relevance, and filtering:

~~~text
search Products
text "wireless headphones"
filter available == true
sort by relevance
limit 20
~~~

Relevance scores can depend on analyzers, ranking models, and index versions. It should be clear which parts are reproducible and which depend on the backend.

### 19.4. Event Queries

Event queries may filter by time, correlation ID, and sequence. Ordering, windows, and event lateness must be defined.

## 20. Extensibility and Integration

A query DSL may be embedded in many environments:

- IDEs or workbenches.
- Backend APIs.
- Dashboards and reporting tools.
- Rule engines.
- Data pipelines.
- CLIs.
- Notebooks or analytics environments.

To support these environments, a DSL should provide:

- Parse and validate APIs.
- An inspectable query model or AST.
- Parameter binding.
- Execution APIs.
- Explain plans.
- Structured diagnostics.
- Cancellation and timeouts.
- Serialization if queries are stored or transmitted.

Every client should not be forced to write its own parser. A shared compiler or service helps maintain consistent semantics.

## 21. Developer Experience and Explainability

A query DSL must not only produce accurate results; users also need to understand what the query did and why.

Supporting tools include:

- Syntax highlighting.
- Completion for sources, fields, and functions.
- Hover tooltips describing types.
- Diagnostics for invalid names and types.
- Query formatting.
- Explain plans.
- Query profiles.
- Sample result previews.
- Links to schemas and documentation.

A helpful diagnostic:

~~~text
QUERY-012: Unknown field 'totla' on type Order.
  Did you mean 'total'?
  at sales/report.query:8:14
~~~

Explain output can show which filters were pushed down, which indexes were selected, and which steps took the most time. This saves users from guessing performance from syntax alone.

## 22. Testability and Reproducibility

A query DSL should be straightforward to test at multiple layers:

### 22.1. Parse Tests

Verify that valid source produces the right AST and invalid source produces appropriate diagnostics.

### 22.2. Type-Check Tests

Verify that fields, operators, functions, and aggregates have valid types.

### 22.3. Semantic Tests

Against fixed data fixtures, execute queries and compare against expected results.

### 22.4. Backend Conformance Tests

Run the same query suite against backends declared compatible and compare semantics against the contract.

### 22.5. Optimization Equivalence Tests

Compare results before and after optimization to ensure the optimizer does not alter semantics.

### 22.6. Security Tests

Verify parameter binding, authorization, tenant isolation, field masking, and resource limits.

### 22.7. Performance Tests

Measure latency, throughput, scan size, memory, and query cost on representative data.

For queries depending on time or external data, inject clocks or fixtures so tests remain reproducible.

## 23. Criteria for Evaluating a Query DSL

When choosing or designing a query DSL, it can be evaluated across these dimensions:

| Criterion | Questions to answer |
|---|---|
| Domain fit | Does the syntax accurately reflect the domain's vocabulary and questions? |
| Expressiveness | Can it express the required queries? |
| Simplicity | Can users learn and read queries easily? |
| Type safety | Are field, type, and operator errors caught early? |
| Composability | Can queries be reused and composed? |
| Optimization | Can the engine optimize while preserving semantics? |
| Portability | Which backends are supported and what are the capability boundaries? |
| Security | Are access permissions and query costs controlled? |
| Observability | Are explain, profiling, and diagnostics adequate? |
| Evolvability | Can grammar and schemas evolve while preserving compatibility? |
| Tooling | Are editors, completion, formatters, and documentation available? |
| Testability | Are queries easy to test and reproduce? |

No single query DSL is optimal for every domain. A DSL for dashboards may prioritize exploration and aggregation; a DSL for a policy engine may prioritize type safety, side-effect restrictions, and explainability; a DSL for streaming needs event-time and windowing semantics.

## 24. Common Design Pitfalls

### Merely Putting Pretty Syntax on SQL

If a DSL only renames SQL keywords without providing domain-specific abstractions, validation, or tooling, the cost of maintaining a custom language may not be worthwhile. It must provide clear value such as a type model, policies, portability, or domain vocabulary.

### Hiding Backend Semantics

Identical syntax where each backend handles null, timezones, or string comparisons differently can yield divergent results. Define core semantics and expose capabilities explicitly.

### Allowing Unbounded Queries

A simple query can trigger a full scan or a massive join. Enforce timeouts, cost budgets, result limits, and explain plans.

### Building Queries by String Concatenation

Interpolating input into query source creates injection risks and escaping bugs. Use parameter binding and AST construction.

### Leaving Null and Missing Undefined

Filters can return different results across backends. Define truth semantics and optional access explicitly.

### Mixing Queries with Arbitrary Side Effects

The optimizer may reorder evaluation, causing actions to fire multiple times or out of order. Keep query expressions pure and separate actions from queries when needed.

### Overly Broad Abstractions

A DSL trying to support every backend and every data model can become complex and hard to verify. Choose a portable core and capability-gated extensions.

### Lacking Explain or Diagnostics

Users have no visibility into how a query is interpreted and executed. Provide AST views, explain plans, type information, and errors with source locations.

### Ignoring Schema Evolution

Renamed or retyped fields can break existing queries. Combine schema versioning, migrations, and diagnostics.

## 25. Process for Defining Goals of a Query DSL

Before designing a grammar, the development team should determine:

1. **Primary users.** Developers, analysts, operators, or business users?
2. **Data questions.** Search, filtering, joins, aggregation, graph traversal, or stream processing?
3. **Data model.** Relational, document, graph, event, or hybrid?
4. **Domain vocabulary.** Which entities, fields, and predicates should be expressed in business terms?
5. **Abstraction scope.** What hides the backend, and what should users control?
6. **Type system.** Which types are supported and how are they checked?
7. **Execution semantics.** How do null, ordering, consistency, time, and side effects behave?
8. **Optimization.** How far is the engine permitted to transform queries?
9. **Security and cost.** Where are permissions, tenants, limits, and auditing enforced?
10. **Portability.** What are the core features and backend capabilities?
11. **Tooling.** What editor support, validation, explain, formatting, and documentation are needed?
12. **Evolution.** How are language versions, schema versions, and migrations managed?

The output of this step should be a representative set of use cases, documented semantics, and evaluation criteria. Only then should syntax be chosen and the parser, compiler, or query engine implemented.

## 26. End-to-End Example: Querying High-Value Orders

Suppose a user wants to find the 20 approved orders with the highest total amount in the current month.

Query DSL:

~~~text
from Orders
where status == APPROVED
  and createdAt during currentMonth()
  and total >= money(10000000, VND)
select orderId, customerId, createdAt, total
order by total descending, orderId ascending
limit 20
~~~

A query engine may process this as follows:

1. Parse the source into a query AST.
2. Resolve `Orders` and its fields against the schema.
3. Type-check `status`, `createdAt`, and `total`.
4. Resolve `currentMonth` and the `Money` literal.
5. Verify the caller has permission to read the fields.
6. Build a logical plan comprising filter, projection, sort, and limit.
7. Select a backend and physical plan.
8. Push filter/projection down to the backend if possible.
9. Execute with timeout and resource budget.
10. Return results along with metadata or query profile if requested.

A SQL backend might receive the equivalent query:

~~~sql
SELECT order_id, customer_id, created_at, total
FROM orders
WHERE status = 'APPROVED'
  AND created_at >= :month_start
  AND created_at < :next_month_start
  AND total >= :minimum_total
ORDER BY total DESC, order_id ASC
LIMIT 20;
~~~

Parameters are bound separately rather than concatenated as strings. Another backend might use document aggregation or an API, while preserving the defined semantics for time ranges, currency, ordering, and limit.

## 27. Conclusion

The goal of a query DSL is to provide a clear, safe, and domain-meaningful way to retrieve and transform data. A good DSL lets users focus on the questions to answer, while the query engine handles parsing, type checking, optimization, and execution on an appropriate backend.

Key goals include domain-close vocabulary, consistent semantics, composability, type safety, clearly scoped portability, effective optimization, security and cost controls, and tooling for explainability and testing. Readable syntax is only one part; a DSL's value comes from the semantic contract and execution system behind it.

When designing, start from real use cases and data models, clarify null, ordering, time, consistency, and access permissions, and only then choose a grammar. A query DSL with a focused scope, transparent semantics, and controlled evolution is far more useful than a language trying to express every kind of query without clear boundaries.
