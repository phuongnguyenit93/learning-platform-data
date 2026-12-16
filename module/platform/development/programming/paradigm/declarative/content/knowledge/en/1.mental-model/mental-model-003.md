# Comparing the Same Requirement in Imperative and Declarative Styles

Imperative programming and declarative programming can solve the same problem, yet they place emphasis on two different questions. The imperative style describes the steps the program must execute and the state to mutate. The declarative style describes the conditions the result must satisfy, then delegates choosing an appropriate execution strategy to a library or engine.

To see the difference clearly, we keep the data and business requirements identical in the examples below. Only the mode of expression changes.

## 1. Locking Down a Single Requirement

An e-commerce system needs to produce a summary list of at most five orders satisfying all of the following conditions:

1. The order is paid.
2. The total amount is at least 1,000,000 VND.
3. Newer orders come first, based on creation timestamp descending.
4. If two orders share the same creation timestamp, the larger order ID comes first so the result has a deterministic order.
5. The result contains only the order ID and total amount.

The data can be represented using the following Java types. Assume `total` and `createdAt` are always present; if the system allows them to be null, rules for handling null values must be added explicitly.

```java
enum OrderStatus {
    PAID, PENDING, CANCELLED
}

record Order(
    String id,
    OrderStatus status,
    BigDecimal total,
    Instant createdAt
) {}

record OrderSummary(String id, BigDecimal total) {}
```

Importantly, the five conditions above define the correct result. They do not yet prescribe iterating through a list with a loop, creating intermediate lists, or using a database index.

## 2. Expressing It Imperatively

In the imperative style, the author specifies what the program must do first, what it must do next, and where intermediate data is stored:

```java
BigDecimal minTotal = new BigDecimal("1000000");

// Step 1: traverse and retain orders matching the condition.
List<Order> eligible = new ArrayList<>();
for (Order order : orders) {
    if (order.status() == OrderStatus.PAID
            && order.total().compareTo(minTotal) >= 0) {
        eligible.add(order);
    }
}

// Step 2: sort newest orders first; break timestamp ties by order ID.
eligible.sort(
    Comparator.comparing(Order::createdAt)
        .reversed()
        .thenComparing(Order::id, Comparator.reverseOrder())
);

// Step 3: take at most five orders and convert to summary records.
List<OrderSummary> result = new ArrayList<>();
for (int i = 0; i < Math.min(5, eligible.size()); i++) {
    Order order = eligible.get(i);
    result.add(new OrderSummary(order.id(), order.total()));
}
```

The code explicitly shows the procedure: create a target list, traverse each element, check conditions, sort the list, iterate over a slice of the list, and construct the result. A reader can trace each statement and observe state changing after every step.

This style is useful when individual steps require fine-grained control, such as logging each rejected order, updating counters, handling per-item errors, or stopping immediately upon a special condition. In return, the author is responsible for ensuring the assembled steps match the original requirement. Omitting the sort step or taking five elements before sorting will produce the wrong result even though each isolated block of code is valid.

## 3. Expressing It with a Declarative Pipeline in Java Stream

Still using Java and the same data, we can directly describe the conditions on the result:

```java
BigDecimal minTotal = new BigDecimal("1000000");

List<OrderSummary> result = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> order.total().compareTo(minTotal) >= 0)
    .sorted(
        Comparator.comparing(Order::createdAt)
            .reversed()
            .thenComparing(Order::id, Comparator.reverseOrder())
    )
    .limit(5)
    .map(order -> new OrderSummary(order.id(), order.total()))
    .toList();
```

The pipeline clearly states that an element is retained when it satisfies two filter conditions, the result is sorted by two keys, at most five elements are selected, and each element is transformed into an `OrderSummary`. The reader focuses on data transformation rules rather than managing target lists and loop indexes.

Java Stream is an example of a declarative style, though that does not mean every execution detail vanishes. The order of operations in the pipeline still carries meaning:

- `filter` must preserve the exact business conditions.
- `sorted` must precede `limit`, because the requirement is to take the five newest orders across the entire valid set.
- `map` only transforms already selected elements; it does not alter selection criteria.
- `toList()` is the terminal operation that ends the pipeline and triggers processing. Intermediate operations such as `filter`, `sorted`, and `map` are composed into the pipeline before a final result is produced.

For example, changing this to `.limit(5).sorted(...)` creates a different meaning: taking the first five orders in encounter order from the source and then sorting those five. It no longer guarantees retrieving the five newest orders across the entire dataset.

## 4. Expressing the Same Requirement in SQL

If the data resides in a relational database, SQL lets us state the conditions and result shape directly:

```sql
SELECT order_id, total
FROM orders
WHERE status = 'PAID'
  AND total >= 1000000
ORDER BY created_at DESC, order_id DESC
LIMIT 5;
```

`WHERE` describes the valid order set, `ORDER BY` specifies the order, `LIMIT` caps the number of rows, and `SELECT` defines the columns to return. Row-limiting syntax can vary across database management systems; some systems use `FETCH FIRST 5 ROWS ONLY` instead of `LIMIT 5`.

A relational table has no default row order. Therefore, if the result requires a deterministic order, the query must include `ORDER BY`. The secondary key `order_id DESC` handles cases where multiple orders share the same `created_at`; omitting this key could cause the order among concurrent orders to vary across runs.

SQL illustrates the declarative trait clearly: the query says which data must be returned and by what rules. It does not require the author to specify scanning the table from start to finish, which index to use, how to create temporary tables, or which specific sorting algorithm to apply.

## 5. What Is Similar and What Is Different?

All three snippets express the same result contract. The difference lies in the level of detail the author must specify and the share of work delegated to the execution environment.

| Aspect | Imperative | Java Stream and SQL |
|---|---|---|
| Focus | Sequence of operations and intermediate state | Conditions, ordering, and result shape |
| How data is selected | Writing loops and conditional branches | Using `filter` or `WHERE` |
| How sorting is done | Calling a sort operation on a list | Declaring `sorted` or `ORDER BY` |
| Limiting results | Computing indexes and stopping the loop | Using `limit` or `LIMIT` |
| Execution responsibility | Author describes many concrete steps | Runtime or database executes the declared rules |

Declarative does not mean the program runs no algorithms. An engine or library still reads the description, picks an execution strategy, and produces the result. The difference is that the author does not necessarily have to decide all those details in source code.

## 6. Where Does the Engine Execute and Optimize?

With Java Stream, the Stream library orchestrates the pipeline over the data source. Intermediate operations are generally executed when a terminal operation is invoked. However, not every operation can process elements independently: `filter` and `map` can process element by element, whereas `sorted` needs to inspect the dataset to determine global order. Therefore, placing `limit(5)` after `sorted` may still need to process many or all input elements.

With SQL, the database management system parses the query and builds an execution plan. Depending on table structure, indexes, statistics, and actual data, the engine may choose a table scan, an index scan, early filtering, sorting, or other combined strategies. If an index matches the query predicates and ordering, the engine may avoid part of the scanning or sorting work.

This is a key benefit of the declarative style: the engine has the opportunity to pick a strategy suited to the environment. However, declarative does not automatically mean faster. A query lacking a suitable index can still scan massive amounts of data; a Stream pipeline can still incur significant sorting and allocation costs. To draw conclusions about performance, one must inspect execution plans and measure on representative data.

The relationship between requirement and execution can be pictured as follows:

```text
Business requirement
       |
       v
Filter conditions + ordering + limit + result structure
       |
       v
Library or query planner reads description
       |
       v
Selects appropriate execution plan
       |
       v
Produces result satisfying requirement
```

In SQL, the query planner is a concrete component inside the database. In Java Stream, the Stream library orchestrates operations under the API contract. Logic, constraint, DSL, or desired-state environments follow this broader idea as well: the user states relations, constraints, or a desired state, while the engine or controller interprets them to find solutions or drive the system toward the target state. Because the execution mechanisms of different tools differ, they should not be treated as the same API.

## 7. Other Declarative Forms Sharing the Same Idea

SQL and Java Stream express data queries or transformations. Logic and constraint programming typically express relations, predicates, or conditions a solution must satisfy. For example, the condition portion of the order problem can be described in conceptual notation:

```text
eligible(order) when:
    paid(order)
    AND total(order) >= 1.000.000
```

This is illustrative notation, not the syntax of a specific language. A logic engine can find orders satisfying the `eligible` predicate. However, those two conditions do not yet express newest-first ordering or the five-order limit. To get the exact problem result, the model must add an ordering or ranking relation (`rank`) based on `createdAt` and `id`, then identify elements ranked one through five. A constraint solver can also find solutions satisfying constraints or optimize an objective, but the ordering and optimization objective must be stated in the model.

A DSL (domain-specific language) can provide syntax closer to the business domain. The hypothetical example below describes the same order requirement:

```text
orders
  .where(status == PAID AND total >= 1_000_000)
  .orderBy(createdAt DESC, id DESC)
  .take(5)
  .select(id, total)
```

This is pseudocode to illustrate intent; real APIs and syntax depend on the DSL used. Being a DSL does not by itself determine that a tool belongs to the declarative style: one must check whether the user describes results or issues step-by-step commands.

Desired-state configuration expresses a different kind of requirement: the state the system needs to reach. For instance, a deployment configuration may declare `replicas: 3`. A controller reads the desired state, compares it with the number of running instances, and creates or stops instances to bring the system to three replicas. An imperative equivalent might invoke an action to start three instances, yet that does not by itself describe what should happen if an instance fails afterward. The controller continuously reconciles actual state against target configuration and adjusts when needed.

| Form | Intent Described | Role of the Engine |
|---|---|---|
| SQL | Row set, conditions, ordering, and columns to return | Query planning and reading data |
| Java Stream | Chain of filtering, sorting, and transformations over a data source | Orchestrating the pipeline per Stream contract |
| Logic/constraint | Relations and conditions a solution must satisfy | Finding solutions or optimizing per model |
| DSL | Rules in the language of a specific domain | Interpreting syntax according to DSL semantics |
| Desired state | Target state of the system | Controller observing and adjusting actual state |

These forms share the idea of describing intent, yet their engines and execution lifecycles differ. SQL typically returns a query's result; a solver finds solutions; a controller can continuously compare and adjust a system. Hence, one must understand each tool's contract before inferring how it executes.

## 8. Checking Whether Two Implementations Are Truly Equivalent

Style comparisons are only meaningful when both programs preserve the same semantics. For this example, a shared test suite can be built for both the imperative and declarative versions:

| Scenario | Expected Outcome to Verify |
|---|---|
| Paid order, total exactly 1,000,000 VND | Retained because the threshold is greater than or equal to |
| Order total one unit below the threshold | Excluded |
| Unpaid order with high total | Excluded |
| No orders meet the condition | Returns an empty list |
| Fewer than five valid orders | Returns all valid orders |
| More than five valid orders | Returns only the top five in the specified order |
| Multiple orders with the same creation timestamp | Descending order ID determines ordering among them |

A direct check is to create the same input dataset, run both implementations, and compare the resulting lists in exact order. If the two results differ, check boundaries first such as `>=` versus `>`, placement of `limit`, tie-breaker sort keys, and null handling.

Data assumptions must also align. Java may throw an error if `compareTo` is called on a null `total`, whereas SQL generally does not treat comparisons with `NULL` as true. If data may be missing, define explicitly whether to exclude those records or apply a fallback value, and express the same rule in both implementations.

## 9. Do Not Let Side Effects Obscure Intent

Expressions inside `filter` and `map` should focus on checking or transforming data. If they write logs, update shared variables, or call external services, pipeline behavior becomes harder to reason about, especially when execution strategy changes or parallel processing is used.

For example, a `filter` that both checks status and writes records to an audit system mixes two responsibilities. Data selection should be separated from the audit action, or a deliberate step should be designed to handle and test that side effect separately. The declarative style helps clarify intent, yet it does not automatically eliminate side effects inside called functions.

Similarly, an SQL statement can invoke user-defined functions or trigger other mechanisms depending on the database system. When a query exhibits such behaviors, one must understand their contracts rather than looking only at the statement's declarative surface.

## 10. Choosing the Expression Based on the Nature of the Work

Prefer the declarative style when the job mainly involves describing datasets to select, constraints to satisfy, transformations, or target states. SQL, Java Stream, and DSLs often excel at this because business rules stand out clearly in code.

Prefer the imperative style when a workflow needs step-by-step control, has many branches depending on prior state, requires early exit, manages resources, or coordinates side effects in a strict order.

Both styles can be combined in the same program. An imperative block can coordinate transactions, call services, and handle errors; inside it, SQL queries or Stream pipelines still declare how data is selected and transformed. What must stay consistent is the boundary of responsibilities: result rules must be clear, while side effects and orchestration steps must be deliberate.

When reading a piece of code, try asking: "Is this snippet describing the result to achieve, or instructing each operation to construct the result?" The answer helps identify the dominant style, understand what the engine handles, and choose appropriate tests.
