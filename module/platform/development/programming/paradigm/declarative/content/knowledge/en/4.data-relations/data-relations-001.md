# Sets, Bags, and Ordered Sequences

When describing data in a declarative program, it is necessary to determine not only **which elements appear**, but also **how many times each element appears** and **whether the elements have an order**. These three questions lead to three fundamental data models: sets, bags (or multisets), and ordered sequences.

The difference directly affects the meaning of SQL queries, transformations in Java Stream, join results, how data is compared in testing, and an engine's optimization capabilities. A query may return the right values with the wrong occurrence counts; a list may contain the right elements in the wrong order; or a program may inadvertently rely on an order that the specification has not guaranteed.

In declarative programming, the data model is part of the contract. Before choosing a filter, join, grouping, or sort operation, identify whether the data is being treated as a set, a bag, or a sequence.

## 1. Three Models for Representing Data

### Set

A set contains distinct elements. A value is either present or absent; inserting the same value multiple times does not change the set. A set carries no positional order.

For example, from the customer list `A, A, B, A`, the set of customer IDs is:

\[
\{A, B\}
\]

The notations `{A, B}` and `{B, A}` represent the same set. The number of times `A` appeared in the source data is no longer stored in this model.

A set \(S\) can be described by the membership relation:

\[
x \in S \quad \text{or} \quad x \notin S
\]

Because there are no duplicate elements, each value has only a single membership state. Common operations include union, intersection, difference, and subset checking.

A set is appropriate when the question only cares whether a value appears or not—for example, a list of granted permissions, the set of tags on a resource, or unique product codes.

### Bag / Multiset

A bag allows a value to appear multiple times, but assigns no meaning to the position of each occurrence. Rather than recording only presence or absence, a bag records the **multiplicity** of each value.

With the data `A, A, B, A`, the bag can be written as:

\[
\{A \times 3, B \times 1\}
\]

Swapping the positions of elements does not change the bag. `A, B, A, A` and `A, A, B, A` are the same bag because the multiplicity of each value is identical.

We can model a bag using a multiplicity function:

\[
m_M(x) = \text{the number of times value } x \text{ appears in } M
\]

Two bags are equal when the multiplicity of every value is equal:

\[
M_1 = M_2 \iff \forall x,\ m_{M_1}(x)=m_{M_2}(x)
\]

A bag is suitable for transaction data, query result rows, event occurrence counts, or any scenario where duplicate records still carry meaning. For example, two orders with identical column values can still be two separate transactions.

### Ordered Sequence

A sequence is a positional series of elements. A sequence can contain duplicate elements, and the position of each element is part of the data.

For example:

\[
[A, A, B, A]
\]

differs from:

\[
[A, B, A, A]
\]

Both sequences have the same count of each value, but different orders. A finite sequence of length \(n\) can be modeled as a mapping from position to element:

\[
q: \{1,2,\ldots,n\} \rightarrow U
\]

where \(U\) is the value domain. Sequences are suitable for event histories, results that must be displayed in order, operation chains, time-series data, and any situation where position is meaningful.

### Comparison Table

| Property | Set | Bag / Multiset | Sequence |
|---|---|---|---|
| Duplicate elements | No | Yes | Yes |
| Multiplicity | Only 0 or 1 | Stored | Expressed via number of positions |
| Order | No | No | Yes |
| `A, A, B` equivalent to `A, B, A` | Yes, after deduplication | Yes | No |
| Typical question | Which values are present? | How many records does each value have? | Which element is at which position? |
| Example | Permission sets, unique codes | Query rows, transactions | Histories, display lists |

A data structure may store elements in some physical order for implementation purposes, but that does not automatically turn the logical model into a sequence. Order is only part of the contract when consumers are permitted to rely on it.

## 2. A Running Example

Suppose the `orders` table has the following data:

| order_id | customer_id | status |
|---:|---|---|
| 101 | A | PAID |
| 102 | A | PAID |
| 103 | B | PAID |
| 104 | A | PENDING |

If we retrieve the customer IDs of paid orders, we obtain three rows with values `A, A, B`.

- Under the set model, the result is `{A, B}`.
- Under the bag model, the result is `{A × 2, B × 1}`.
- Under the sequence model, the result can be represented as `[A, A, B]` if the query specifies the corresponding order.

If the query has no `ORDER BY`, SQL does not guarantee row order. Therefore, the logical result of the query here is a bag, not a sequence `[A, A, B]` with a guaranteed order.

## 3. SQL: Bag Semantics as the Common Default

> An important point when working with SQL is that relational tables are often explained using the relational model, which uses sets, whereas typical SQL query results have bag semantics. SQL retains duplicate rows unless the query explicitly requests their removal.

For example:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID';
```

With the data above, the result contains `A` twice and `B` once. If only unique customer IDs are needed, request it explicitly:

```sql
SELECT DISTINCT customer_id
FROM orders
WHERE status = 'PAID';
```

`DISTINCT` removes duplicate rows across the entire list of selected expressions. When selecting multiple columns, two rows are considered duplicates only when the values in all selected columns are equal according to SQL's comparison semantics.

### UNION and UNION ALL

Two common combination operations clearly illustrate the difference between set and bag:

```sql
SELECT customer_id FROM current_orders
UNION
SELECT customer_id FROM archived_orders;
```

`UNION` removes duplicate rows in the combined result. Conversely:

```sql
SELECT customer_id FROM current_orders
UNION ALL
SELECT customer_id FROM archived_orders;
```

`UNION ALL` preserves the occurrence counts from both inputs. If `A` appears twice in the current table and three times in the archived table, the `UNION ALL` result has five rows of `A`; `UNION` has only one row of `A`.

For `INTERSECT` and `EXCEPT`, pay attention to the `ALL` variant when supported by the DBMS. Under bag semantics, the multiplicity of a value in an intersection is typically the smaller count between the two inputs; the multiplicity in a bag difference is the positive difference between the two counts. The deduplicating variants have set semantics. Check the syntax and support of the DBMS you are using.

### Joins Can Multiply Row Counts

Bag semantics is especially important when performing joins. If one row in the left table matches multiple rows in the right table, the result has multiple rows. If both sides have duplicate records on the join key, the resulting row count can grow by the product of the matching record counts.

For example, the `order_items` table has three rows for an order and the `orders` table has one corresponding row. The join produces three result rows, each carrying the order information together with one item. This is the correct behavior if the goal is to list each item.

If only the total amount per order is needed afterward, you can group and aggregate:

```sql
SELECT order_id, SUM(quantity * unit_price) AS total
FROM order_items
GROUP BY order_id;
```

Do not mechanically add `DISTINCT` to deal with a result that has many rows. Doing so can remove valid rows or mask an incorrect join bug. First, determine the multiplicity of the input data and the meaning of each result row.

## 4. ORDER BY: When Does a Result Become a Sequence?

In SQL, `ORDER BY` is the way to request the order of the returned result:

```sql
SELECT order_id, customer_id, status
FROM orders
WHERE status = 'PAID'
ORDER BY order_id ASC;
```

When `ORDER BY` is present, the application can rely on the order according to the stated keys. Without `ORDER BY` on the outermost query, row order must not be assumed. Physical table order, index order, or the incidental order of an execution plan is not a contract.

### Partial Ordering and Tie-Breaker Keys

An `ORDER BY` may not yet determine a unique order. For example:

```sql
SELECT order_id, amount
FROM orders
ORDER BY amount DESC;
```

If multiple orders have the same `amount`, the order among those orders is unspecified. To get a stable order, add a sufficiently unique tie-breaker key:

```sql
SELECT order_id, amount
FROM orders
ORDER BY amount DESC, order_id ASC;
```

`ORDER BY` now specifies ordering by descending amount, then by ascending order ID. If the final key is still not unique, some elements can still swap places with one another.

### ORDER BY and Pagination

Pagination using `LIMIT` and `OFFSET` generally requires a deterministic order:

```sql
SELECT order_id, amount
FROM orders
ORDER BY order_id
LIMIT 20 OFFSET 40;
```

Without a stable order, pages may duplicate or skip rows. When data changes between reads, even a total order does not guarantee that pages belong to the same data snapshot. For consistency requirements, consider transaction isolation, snapshots, or keyset pagination.

An `ORDER BY` inside a subquery also does not automatically guarantee that the outer query returns results in that order. If the caller needs an ordered sequence, place the sort specification at the query level that returns the result to the caller.

## 5. Java Collections and Java Stream

Java provides multiple data structures with different semantics:

- `Set` represents unique elements according to the elements' equality rules. `HashSet` does not guarantee iteration order; `LinkedHashSet` preserves insertion order; `TreeSet` maintains order according to a comparator or natural ordering.
- `List` represents a positional sequence, allowing duplicate elements and index-based access.
- Queue structures also represent processing order, though the specific order depends on the queue type and insertion/retrieval rules.

For example:

```java
List<String> sequence = List.of("A", "A", "B");
Set<String> unique = new HashSet<>(sequence);
Set<String> insertionOrdered = new LinkedHashSet<>(sequence);
```

`sequence` keeps three positions and two occurrences of `A`. `unique` retains only two distinct values and makes no guarantee about iteration order. `insertionOrdered` also keeps only two distinct values, while preserving first-insertion order: `A`, then `B`.

### distinct and sorted in Stream

`distinct()` removes duplicates according to `equals()`:

```java
List<String> uniqueNames = names.stream()
    .distinct()
    .toList();
```

For a stream with an encounter order, `distinct()` keeps the first occurrence in encounter order. For a stream without an encounter order, there is no guarantee which duplicate is retained if objects are considered equal yet have observably distinct representations.

`sorted()` establishes an order according to natural ordering or a comparator:

```java
List<Order> ordered = orders.stream()
    .sorted(Comparator.comparing(Order::createdAt)
        .thenComparing(Order::id))
    .toList();
```

The secondary comparator `thenComparing(Order::id)` breaks ties when multiple orders share the same creation timestamp. For ordered streams, sorting is stable; however, if the result order must be independent of input order, the comparator should fully define an order for distinguishable elements.

### Collecting Results: List or Set?

The terminal operation determines the result structure. `toList()` produces a list that preserves the stream's encounter order if the stream is ordered. `Collectors.toSet()` produces a set and guarantees no specific iteration order. If a set preserving insertion order is needed, you can specify the target collection:

```java
Set<String> namesInEncounterOrder = names.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

Converting from a List to a Set loses multiplicity. Converting from a Set to a List can produce a sequence in that set's iteration order, but this order is only meaningful if the Set type guarantees it. Do not convert data structures without considering what information will be lost.

### unordered() and Runtime Optimization Freedom

Java Stream can drop the encounter order constraint via `unordered()` when order is meaningless:

```java
long count = orders.parallelStream()
    .unordered()
    .filter(order -> order.status() == Status.PAID)
    .count();
```

This can give certain parallel operations such as `distinct` or `limit` greater freedom in how they coordinate. Order should only be dropped when the contract genuinely does not require it. If the final result is displayed, paginated, or processed in a business sequence, removing encounter order can alter observable behavior.

## 6. How Transformations Affect Sets, Bags, and Sequences

A transformation can preserve, alter, or discard multiplicity and ordering information.

| Transformation | Impact on multiplicity | Impact on order |
|---|---|---|
| Filter | Preserves multiplicity of retained elements | Usually preserves relative order of remaining elements if input is ordered |
| Map | Each input usually produces one output; multiple inputs may map to the same value | Usually preserves relative order in an ordered sequential pipeline |
| Distinct | Collapses equal values into a single occurrence | May preserve first encounter when encounter order exists |
| FlatMap | One input may produce 0, 1, or many outputs | Depends on input order and each sub-stream's order |
| Sort | Usually preserves multiplicity | Imposes order by key or comparator |
| Group/Aggregate | Combines multiple rows into groups or aggregated values | Group order depends on the contract and result structure |

Consider the sequence `[A, B, A]`:

- `filter(x -> x != B)` produces `[A, A]`.
- `map(toUpperCase)` still produces two `A` elements if both inputs map to `A`.
- `distinct()` produces `[A, B]` if the source has an encounter order.
- `flatMap(A -> [A, A])` can double each input element.
- `sorted()` can reorder elements, but does not automatically remove duplicates.

Do not infer that a transformation deduplicates merely because the output "looks like a list of unique values." You must know clearly which operators change multiplicity.

## 7. Why Does the Engine Need to Know the Data Model?

Set, bag, and sequence semantics affect optimization. If the result only needs to be a set, the engine can deduplicate using hash-based or sort-based distinct. If a bag is required, the engine must preserve multiplicity. If a sequence is required, the engine must preserve or produce the order specified by the contract.

Some consequences:

- **Deduplication is costly:** `DISTINCT` may require hashing, sorting, or structures storing seen values. The engine must weigh memory and data distribution.
- **Joins preserve multiplicity:** early deduplication can change results if duplicate records carry meaning.
- **Sorting requires resources:** `ORDER BY` may require sorting the entire input, spilling to disk, or using a suitable index.
- **Ordering limits parallelism:** a pipeline that must preserve encounter order may require synchronization or an ordered merge step.
- **Not needing order opens optimization opportunities:** if the contract only requires a count or a set, the engine can partition and combine results more flexibly.

A good specification requires only the necessary properties. If order is not needed, do not impose an arbitrary order; if occurrence counts are needed, do not deduplicate; if uniqueness is needed, state the uniqueness rule explicitly.

## 8. Testing Must Match Semantics

A common mistake is using a comparison style that does not match the result model. For example, comparing two Lists directly checks both order and multiplicity. Converting both Lists to Sets before comparing ignores multiplicity. Both approaches can be wrong if the contract requires a bag.

| Result Contract | Appropriate Comparison Method | Bug Missed If Chosen Wrongly |
|---|---|---|
| Set | Compare sets of distinct values | Iteration order is irrelevant |
| Bag | Compare multiplicity of each value | Dropped or duplicated rows |
| Sequence | Compare each position in order | Swapped elements or changed positions |

### Testing Bags with a Frequency Map

You can normalize a list into a map from value to occurrence count:

```java
Map<String, Long> frequencies = values.stream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));
```

Two results with the same frequency map are equivalent under bag semantics, regardless of order. To compare sequences, compare the lists directly by position. To compare sets, deduplicate according to the domain's exact equality rules.

### Edge Cases to Include

- Empty input.
- A value appearing multiple times.
- Two records having the same projected columns but different identity keys.
- Joins with multiple matching records on both sides.
- Elements sharing the same sort key.
- Paginated results when new data is inserted or deleted.
- Parallel streams or sources without an encounter order.

Tests need to verify not only a sample output, but also the rules on duplicates, ordering, and equality comparisons that the application relies on.

## 9. How to Decide Which Model Fits

Start from the business questions:

1. **Do occurrence counts matter?** If not, a set may be suitable. If each occurrence represents a separate transaction, event, or data row, bag semantics must be preserved.
2. **Does order matter?** If so, the sequence model and sorting rules must be stated explicitly. If not, avoid relying on physical or incidental order.
3. **Does the order need to be stable across runs?** If so, define a sort key sufficient to break ties.
4. **Can joins or transformations duplicate or collapse elements?** Examine multiplicity clearly before and after each step.
5. **Does the output structure retain enough information?** Converting a bag to a set loses counts; converting a sequence to a set loses both order and multiplicity.

Example choices:

- List of roles granted to a user: usually a set.
- Order line items needed to compute revenue: usually must remain a bag or retain transaction identifiers so records are not lost.
- Operation history that needs chronological replay: a sequence with timestamp order and a tie-breaker key.
- Search result list displayed by relevance: a sequence with clear sorting criteria and tie-breaking.
- Set of unique customer IDs for access-control checks: a set.

## Conclusion

A set represents unique membership, a bag represents occurrence counts, and a sequence represents both elements and positions. SQL typically returns results with bag semantics and guarantees order only when `ORDER BY` is present; Java Collections and Stream also make distinct choices between uniqueness, encounter order, and positional lists. Choosing the right model preserves data meaning, prevents unintended deduplication or sorting, and gives the engine enough freedom to optimize whatever the contract does not require.
