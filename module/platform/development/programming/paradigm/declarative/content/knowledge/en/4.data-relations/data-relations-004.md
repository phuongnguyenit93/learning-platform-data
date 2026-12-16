# Selection, Projection, and Value Transformation

In **Declarative Programming**, data is typically processed by describing the set of elements to keep, the attributes to observe, and the new values to compute. Three foundational operations are **selection**, **projection**, and **transformation**. They appear in relational algebra, SQL, Java Stream, logic languages, query DSLs, and even resource-control configurations.

Imagine an `orders` table with many columns: order ID, customer, status, creation date, quantity, unit price, and discount rate. If we only care about paid orders this year, we select the rows matching the condition. If a report only needs customer ID and amount, we project those columns. If the amount is not precomputed and must be calculated from quantity, unit price, and discount rate, we transform the values to derive a new attribute.

```mermaid
flowchart LR
    A[Input relation / record set] --> B[Selection<br/>Keep rows matching condition]
    B --> C[Projection<br/>Keep needed attributes]
    C --> D[Value Transformation<br/>Compute new attributes]
    D --> E[Result for next step]
```

These three operations answer three distinct questions: **which records to keep, which information to keep, and how to compute that information**. Separating them clearly makes specifications easier to read and test, and gives the engine opportunities to optimize data reading.

## 1. Selection: Keeping Records That Satisfy a Condition

**Selection** filters a set of records according to a logical condition. In relational algebra, selection is typically denoted by `σ` (sigma). If `R` is a relation and `p` is a predicate condition, we write:

\[
\sigma_{p}(R) = \{r \in R \mid p(r) = true\}
\]

The result contains the rows of `R` satisfying condition `p`. Selection does not aim to drop columns; it decides which rows are retained.

For example, with the `Orders` relation, we keep only paid orders:

\[
\sigma_{status = 'PAID'}(Orders)
\]

Selection conditions can combine multiple expressions:

\[
\sigma_{status = 'PAID' \land totalAmount > 1000000}(Orders)
\]

In SQL, selection is typically expressed with `WHERE`:

```sql
SELECT *
FROM orders
WHERE status = 'PAID'
  AND total_amount > 1000000;
```

Common conditions include comparisons (`=`, `>`, `<=`), ranges (`BETWEEN`), value sets (`IN`), string patterns (`LIKE`), null checks (`IS NULL`), and logical combinations (`AND`, `OR`, `NOT`). The clearer the condition, the easier it is to evaluate which data is retained.

### Selection Differs from Group Filtering

`WHERE` filters individual rows before grouping and aggregation. `HAVING` filters groups after `GROUP BY` has formed them. Both clauses may appear together, addressing two different data levels:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'                 -- Select individual orders
GROUP BY customer_id
HAVING SUM(total_amount) > 5000000;   -- Select customer groups
```

Putting the total revenue condition into `WHERE` makes the query invalid because per-customer totals have not yet been computed at row-filtering time. Determine whether a condition applies to individual records or aggregated results.

## 2. Projection: Keeping Only Necessary Attributes

**Projection** extracts a subset of attributes from each row. In relational algebra, projection is typically denoted by `π` (pi):

\[
\pi_{customerId, status}(Orders)
\]

This projection keeps only the two attributes `customerId` and `status`. It does not require keeping other fields such as shipping address, notes, or payment details if they are not needed in the result.

In SQL, the list of expressions after `SELECT` specifies the returned columns:

```sql
SELECT customer_id, status
FROM orders;
```

Projection is useful because it:

- Reduces the amount of data transferred between components.
- Reduces memory needed to construct result objects or tables.
- Helps readers see clearly which information subsequent steps depend on.
- May allow the engine to use a covering index or avoid reading unnecessary large columns.
- Limits accidentally exposing sensitive data in logs, reports, or the application layer.

### Projection Is Not Equivalent to Row Deduplication in SQL

In classical relational algebra, relations are sets, so a projection result contains no duplicate tuples. SQL typically uses bag (multiset) semantics: `SELECT` retains duplicate rows by default. To remove duplicates, specify `DISTINCT` explicitly:

```sql
SELECT status
FROM orders;

SELECT DISTINCT status
FROM orders;
```

The two queries above may return different row counts. `DISTINCT` may incur extra sorting or hashing cost to identify duplicate values. Do not add `DISTINCT` merely to "clean up" results if business requirements do not call for deduplication.

Projection also does not guarantee row order. If sorting is needed, describe it with `ORDER BY`:

```sql
SELECT customer_id, total_amount
FROM orders
ORDER BY total_amount DESC, customer_id ASC;
```

## 3. Value Transformation: Deriving Attributes from Existing Data

**Value transformation** applies an expression or function to data to produce new values. Transformations can change types, standardize formats, perform calculations, combine multiple fields, or assign classification labels.

For example, the net amount after discount can be computed from quantity, unit price, and discount rate:

\[
netAmount = quantity \times unitPrice \times (1 - discountRate)
\]

In SQL, expressions can be placed in the `SELECT` list and aliased with `AS`:

```sql
SELECT
    order_id,
    customer_id,
    ROUND(quantity * unit_price * (1 - discount_rate), 2) AS net_amount
FROM orders
WHERE status = 'PAID';
```

The result has the three requested columns; `net_amount` is a value computed from the input columns. The new column does not need to exist physically in the table.

Common kinds of transformations:

- **Arithmetic:** addition, subtraction, multiplication, division, rounding, tax calculation, or unit conversion.
- **Strings:** case normalization, whitespace trimming, concatenation, substring extraction.
- **Date/time:** timezone conversion, extracting date/month, calculating durations, or bucketing by period.
- **Data types:** parsing strings to numbers, converting numbers to types with appropriate precision.
- **Classification:** mapping values to labels such as `LOW`, `MEDIUM`, `HIGH` by thresholds.
- **Field combination:** building a full name from first and last names, or creating a composite key from multiple attributes.

Transformations should clarify how missing values, invalid types, overflow, precision, and rounding rules are handled. For instance, if `discount_rate` can be `NULL`, multiplication may produce `NULL`; if `unit_price` is a floating-point number, monetary results may suffer representation error. For financial data, choose an appropriate decimal type and state clearly when rounding occurs.

### Transformations Can Cause Errors or Side Effects

Expressions dividing by zero, parsing malformed strings, or accessing invalid fields can cause evaluation errors. Functions that call external services, write logs, or mutate state also introduce side effects. When you want the engine to optimize or parallelize, pure functions are easier to handle because identical inputs yield identical outputs without altering external state.

## 4. Combining Selection, Projection, and Transformation

A real-world requirement often combines all three operations. For example: "Retrieve paid orders in 2026, returning only customer ID and net amount after discount, ordered by descending net amount."

```sql
SELECT
    customer_id,
    ROUND(quantity * unit_price * (1 - discount_rate), 2) AS net_amount
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01'
  AND created_at < DATE '2027-01-01'
ORDER BY net_amount DESC, customer_id ASC;
```

We can analyze the query as follows:

| Component | Role in Query |
|---|---|
| `FROM orders` | Identifies the source relation |
| `WHERE ...` | Selects rows matching the status and time range |
| `SELECT customer_id, ...` | Projects customer ID and the expression to return |
| `ROUND(...) AS net_amount` | Transforms input columns into a new value |
| `ORDER BY ...` | Specifies the observable order of the result |

Conceptually, we can describe the processing flow as selecting matching rows, keeping needed attributes, computing new values, and sorting the output. The written order of SQL clauses is not always the physical execution order used by the engine. The optimizer may alter the plan so long as semantics are preserved.

## 5. Relational Algebra and Equivalent Transformations

Relational algebra provides a mathematical notation for many data operations. Beyond selection (`σ`) and projection (`π`), there are join (`⋈`), union (`∪`), difference (`−`), Cartesian product (`×`), and attribute rename (`ρ`). A query can be represented as an operator tree, which the engine transforms to reduce cost.

For example, if only customer names from paid orders are needed:

\[
\pi_{customerName}(Customers \bowtie_{Customers.id = Orders.customerId}
  \sigma_{status = 'PAID'}(Orders))
\]

This expression filters paid orders, joins them with customers on the key, and then keeps only customer names. In a DBMS, the corresponding query can be written:

```sql
SELECT c.name
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id
WHERE o.status = 'PAID';
```

The optimizer can apply equivalence rules to reduce intermediate data volume. Common rules include:

- **Pushing selection below join:** if a condition depends only on one side of the join and the transformation preserves semantics, filtering early can reduce the number of rows entering the join.
- **Pushing projection toward the source:** reading only columns needed for the output, filter conditions, join keys, and downstream expressions.
- **Combining selections:** `σ_p(σ_q(R))` can be merged into `σ_(p AND q)(R)` when the expressions share semantics.
- **Reordering selections:** two independent filter predicates can be reordered if there is no difference in observable errors or side effects.

Algebraic transformations form the basis of query optimization, yet they must account for SQL's actual semantics, including `NULL`, duplicate rows, type casting, collation, and impure functions.

## 6. Optimization: Predicate Pushdown and Projection Pushdown

**Predicate pushdown** moves selection predicates as close to where data is read as possible. If the source is a database, the engine can let the database filter before sending results over the network. If the source is columnar files or a distributed system, the reader can skip partitions, row groups, or blocks that fail the condition whenever metadata allows.

**Projection pushdown** requests only the columns that are needed. With columnar storage formats, this avoids reading irrelevant columns. In distributed queries, it also reduces data transferred between nodes.

For example, the query:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01';
```

needs only `customer_id`, `status`, and `created_at` to produce the result. The engine does not need to read `shipping_address`, `note`, or other columns unless hidden dependencies require them.

Pushdown effectiveness also depends on **selectivity**: the fraction of records retained after filtering. A condition retaining 1% of data generally reduces processing far more than one retaining 95%, though predicate evaluation cost and storage layout also affect results. An appropriate index can speed up filtering, though not every index helps; the optimizer weighs access cost against expected row counts.

### When Can Filtering or Projection Not Be Pushed Arbitrarily?

- Conditions depending on values computed after aggregation must be placed at the appropriate level—for instance, using `HAVING` instead of `WHERE`.
- Functions with side effects, nondeterminism, or potential errors may cause evaluation reordering to change behavior.
- Type casting, collation, or `NULL` rules can make two seemingly similar expressions non-equivalent.
- A column may not appear in the final output yet still be needed for `WHERE`, `JOIN`, `GROUP BY`, `ORDER BY`, or computed expressions.
- With external data sources, a connector may support only a subset of operations; the remainder must run in the upper engine.

## 7. The Same Idea in Java Stream

Java Stream expresses similar operations using `filter` and `map`:

```java
record Order(
    String customerId,
    String status,
    int quantity,
    BigDecimal unitPrice,
    BigDecimal discountRate
) {}

record RevenueLine(String customerId, BigDecimal netAmount) {}

List<RevenueLine> report = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .map(order -> {
        BigDecimal gross = order.unitPrice()
            .multiply(BigDecimal.valueOf(order.quantity()));
        BigDecimal net = gross.multiply(
            BigDecimal.ONE.subtract(order.discountRate())
        ).setScale(2, RoundingMode.HALF_UP);
        return new RevenueLine(order.customerId(), net);
    })
    .toList();
```

In this example:

- `filter(...)` selects orders whose status is `PAID`.
- `map(...)` transforms each order into a `RevenueLine`, carrying only the customer ID and net amount after discount.
- `toList()` triggers the pipeline and materializes the result.

`map` can be viewed as a transformation that simultaneously performs a structural projection: the output object contains only the needed attributes. If sorting by amount is required, `sorted(Comparator.comparing(RevenueLine::netAmount).reversed())` can be added before `toList()`.

Unlike SQL, Java Stream does not automatically understand relational schemas or push predicates down to a database. If `orders` is loaded entirely into memory beforehand, `filter` only filters within that collection. If the source is an API or query provider that supports pipeline translation, pushdown mechanisms may exist, but you must rely on the specific library's contract.

Keep functions inside `map` and `filter` pure whenever possible. If `map` makes network calls or mutates state, parallel execution, short-circuiting, or changes in traversal can cause unexpected side effects.

## 8. The Same Idea in Logic and Constraints

In logic programming, **selection** corresponds closely to querying facts that satisfy conditions. For example, given the facts:

```prolog
order(o1, alice, paid, 1200000).
order(o2, bob, pending, 900000).
order(o3, alice, paid, 700000).
```

We can define the relation of paid orders valued over one million:

```prolog
qualified_order(Id, Customer, Amount) :-
    order(Id, Customer, paid, Amount),
    Amount > 1000000.
```

Querying `qualified_order(Id, Customer, Amount)` asks the engine to deduce tuples satisfying the rule. Requesting only the `Customer` and `Amount` variables is analogous to projection, though in logic it is expressed by choosing query variables and derived rules.

With constraints, conditions such as `quantity > 0`, `price >= 0`, or `x + y = 10` narrow valid domains. The solver can propagate constraints before searching for solutions. This expresses conditions on data and variables, though it is not always equivalent to filtering a relational table.

## 9. DSLs and Desired-State Configuration

A query DSL often lets you describe selection, projection, and transformation via a typed API:

```java
Query query = query("orders")
    .where(eq("status", "PAID"))
    .select("customer_id")
    .derive("net_amount", multiply("quantity", "unit_price"));
```

Calls to `where`, `select`, and `derive` may construct an AST or query plan. The DSL engine decides which parts can be pushed to the source and which must be evaluated after data is loaded. Verify the DSL's data types and nullability rules, because SQL-like syntax does not guarantee SQL-identical semantics.

In desired-state systems, selection can appear at the resource level. For example, a controller uses a label selector to identify which Pods belong to a group, then applies a policy or desired state to that group. Configuration fields may be transformed or normalized before the controller acts. However, selecting resources by labels is not relational column projection; it is a way to define the scope of entities managed by the controller.

## 10. NULL Values, Data Types, and Transformation Rules

A filtering or transformation specification must clarify incomplete-data cases:

- In SQL, `NULL` represents an unknown or absent value; `column = NULL` is not the right check—use `IS NULL` or `IS NOT NULL`.
- A `WHERE` predicate retains only rows evaluating to `TRUE`; `FALSE` and `UNKNOWN` are both discarded.
- Arithmetic operations with `NULL` usually yield `NULL`; `COALESCE` can be used when business rules permit substituting a missing value.
- Type casts can lose precision or raise errors if a string is invalid.
- String comparisons can depend on collation, case sensitivity, and accent rules.
- Dates and times can depend on timezone and timestamp interpretation.

For example, if the business confirms that a missing discount rate is treated as 0, you can write:

```sql
SELECT
    order_id,
    quantity * unit_price * (1 - COALESCE(discount_rate, 0)) AS net_amount
FROM orders;
```

Do not automatically replace every `NULL` with 0. A missing value can mean something different from zero; substitution rules must come from business requirements and be tested.

## 11. Preserving Semantics and Protecting Data

Selection and projection are data-processing operations, not substitutes for authorization mechanisms. For instance, a query `WHERE owner_id = current_user_id` can limit results per user, yet if a user can modify the query or call another endpoint that omits that condition, data can still leak. Access control must be enforced at a trusted layer such as database row-level security, service authorization, or a policy engine.

Projection reduces data transferred and curbs unnecessary exposure, yet you must ensure sensitive fields do not appear in logs, errors, caches, or intermediate objects. Likewise, anonymization or masking transformations must be evaluated by re-identification risk, not merely by whether a string looks altered.

Every optimization must preserve semantics. A valid predicate pushdown must yield the same set of rows under the source's rules; projection pushdown must retain every column still needed for conditions, joins, and expressions; value transformations must preserve types, precision, null rules, and meaningful operation order.

## 12. Testing Selection, Projection, and Transformation

A data pipeline can be verified across the following layers:

1. **Selection testing:** include matching rows, non-matching rows, exact thresholds, `NULL`, malformed values, and empty input sets.
2. **Column set testing:** verify the output contains only requested attributes, column names/aliases are right, and columns needed downstream were not accidentally dropped.
3. **Transformation testing:** use known values to test formulas, data types, precision, rounding, timezones, and edge cases.
4. **Multiplicity and duplicate testing:** confirm whether multiplicity should be preserved or deduplicated using `DISTINCT`/`distinct()`.
5. **Equivalence testing:** compare results before and after predicate or projection pushdown on data containing edge cases.
6. **Side-effect testing:** verify transformation functions do not write data, make network calls, or mutate unexpected state.
7. **Performance measurement:** inspect execution plans, data read/transferred, post-filter row counts, memory, and timing on representative data.

In SQL, `EXPLAIN` or equivalent tools let you inspect the plan and confirm whether predicates are pushed down to the source. In Java Stream, unit tests verify outputs and profilers observe allocations, while avoiding tests coupled to internal call counts if the API does not guarantee them. In distributed systems, measure inter-node data transfer and verify post-optimization results remain accurate.

## 13. Common Confusions

| Confusion | Accurate Understanding |
|---|---|
| Selection and projection are the same thing | Selection decides which records to keep; projection decides which attributes to keep. |
| `SELECT` always removes duplicate rows | SQL retains duplicates by default; `DISTINCT` is required to deduplicate. |
| Columns only need to be projected at the final step | Early projection reduces I/O and transfer, but columns needed for filtering, joining, and transformation must be kept. |
| Any condition can be pushed down to the source | Push down only when the source supports it and semantics, types, NULLs, errors, and side effects are preserved. |
| `WHERE` and `HAVING` are interchangeable | `WHERE` filters rows; `HAVING` filters groups after aggregation. |
| `NULL` equals 0 or empty string | `NULL` represents missing/unknown values and follows distinct comparison and calculation rules. |
| Filtering in a query is enough for authorization | Authorization must be enforced at a trusted layer; query filters are only one part of data-protection design. |

## 14. Self-Check Questions

Suppose the `orders` table has columns `order_id`, `customer_id`, `status`, `quantity`, `unit_price`, `discount_rate`, and `created_at`. Write a query to:

- Keep only paid orders in the first quarter of 2026.
- Return only `customer_id` and the net amount after discount.
- Round the amount to two decimal places.
- Order by descending net amount.

Then explain to yourself:

- Which condition is selection? Which column list is projection?
- Which expression is value transformation?
- If `discount_rate` is `NULL`, which business rule should the result follow?
- Under what circumstances can the engine push conditions and projections down to the source?
- If translated into Java Stream, what do `filter` and `map` correspond to? If the source lives in a database, how do you avoid loading all data into memory before filtering?

Separating selection, projection, and value transformation cleanly enables more precise data specifications, reveals optimization opportunities, and verifies that results preserve their original meaning. This is shared ground across SQL, Java Stream, logic/constraints, DSLs, and declarative state systems.
