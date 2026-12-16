# Avoiding Tests That Depend on Unenforced Record Ordering

A database query can return the exact same set of records in different orders across two runs. This is not necessarily a database bug. When a `SELECT` statement lacks an `ORDER BY` clause at the outermost query level, SQL makes no guarantee about row ordering. The database may choose an index scan, sequential scan, parallel plan, or another execution plan depending on data, statistics, engine version, and system load.

Tests relying on implicit ordering often pass in development and then fail in CI, after adding an index, changing data, or upgrading the database. For example, a test may expect the newest record always to appear first simply because it was inserted last. When the optimizer switches plans, the output order can flip even though the data is completely accurate.

To keep tests stable, first determine whether ordering is part of the contract. If business rules require a specific order, the query needs a sufficiently deterministic `ORDER BY`. If order does not matter, assertions should compare content without relying on element position while still catching missing or duplicate records.

## Learning Outcomes

After this lesson, learners will be able to:

- Explain why databases do not guarantee row order without `ORDER BY`.
- Identify unstable ordering caused by indexes, execution plans, joins, `GROUP BY`, `DISTINCT`, and pagination.
- Write `ORDER BY` clauses with unique tie-breakers when deterministic ordering is required.
- Design stable pagination using complete ordering and understand `OFFSET` limitations.
- Distinguish business ordering requirements from display-only ordering.
- Choose appropriate assertions: list, set, multiset, or comparison after sorting.
- Test queries and APIs without inadvertently depending on unpromised ordering.
- Investigate flaky tests caused by record ordering shifting across runs.

## 1. Why Row Order Is Not Guaranteed

In the relational model, data is defined as relations rather than ordered sequences. SQL query results have multiset (bag) semantics, meaning they can contain duplicate rows; whether viewed as a set or multiset, results inherently have no natural order. Only when a query specifies ordering via `ORDER BY` at the outermost result level can callers rely on the requested order.

Example:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42;
~~~

This query does not specify which record must appear first. One run might return `O-10`, `O-12`, `O-11`; another might return `O-11`, `O-10`, `O-12`. Both outputs are valid as long as they contain the exact matching rows.

Databases are free to choose efficient read strategies. Observed ordering can change when:

- The optimizer selects a different index or switches between index scan and sequential scan.
- Table statistics change, prompting a new execution plan.
- Indexes are added or dropped.
- Rows are inserted, updated, deleted, or tables are vacuumed/reorganized.
- Queries execute in parallel and workers return rows at varying times.
- The database is upgraded or resource configurations change.
- Joins or subqueries produce a different plan.

An order observed today in one environment is not a contract from the database. Never depend on observed ordering without an explicit `ORDER BY`.

### 1.1. Primary Keys Do Not Guarantee Result Ordering

A primary key enforces uniqueness and non-nullability as a table constraint. It does not force `SELECT` queries to return rows in ascending primary-key order.

Even when IDs are allocated sequentially, the database can still return ID 105 before ID 102. ID allocation order also does not necessarily reflect commit time, business ordering, or update order.

To sort by ascending ID, state it explicitly:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY order_id ASC;
~~~

### 1.2. Physical Order Is Not a Contract

Never assume rows stored near each other on disk will return together in results. Databases reorganize data pages, read via indexes, or combine multiple sources. Physical layout can change without changing logical data.

Concepts such as insertion order, ID order, dump-file order, or the order seen in one test run are no substitute for `ORDER BY`.

## 2. ORDER BY Defines Result Order

`ORDER BY` specifies the expressions used to sort result rows, ascending (`ASC`) or descending (`DESC`).

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC;
~~~

This query requests orders with newer `created_at` values first. However, if multiple rows share the exact same timestamp, their relative order remains undefined.

### 2.1. Ordering Needs a Tie-Breaker

`ORDER BY` does not automatically establish a total order if sort expressions can tie. For deterministic results, append a unique tie-breaker—typically the primary key.

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC;
~~~

`created_at` establishes the primary business sort; `order_id` breaks ties when orders share the same timestamp. When `order_id` is unique, every row occupies a deterministic position.

A complete ordering must satisfy:

- Sort expressions reflect business rules.
- Ties are resolved by additional criteria.
- The final criterion establishes a unique ordering across the result set.
- Null rules and collation are specified if they affect results.

Sorting by primary key is not always mandatory. Choose a unique tie-breaker matching the row's unique key or the unique key combination within the result.

### 2.2. Multiple ORDER BY Expressions

Expressions are evaluated left to right. The database compares the first expression; only when two rows tie on that expression does it inspect the next expression.

~~~sql
SELECT ticket_id, priority, created_at
FROM support_tickets
ORDER BY priority DESC, created_at ASC, ticket_id ASC;
~~~

This example places highest priority first, older tickets first within the same priority, and breaks remaining ties by `ticket_id`. Since `ticket_id` is unique, ordering is fully deterministic.

### 2.3. ORDER BY Must Sit on the Outermost Query

An `ORDER BY` inside a subquery, CTE, or view does not necessarily guarantee the order of the outermost query's output. If the outer query lacks `ORDER BY`, callers still must not depend on returned ordering.

~~~sql
WITH recent_orders AS (
    SELECT order_id, created_at
    FROM orders
    WHERE customer_id = 42
    ORDER BY created_at DESC
)
SELECT order_id, created_at
FROM recent_orders;
~~~

To guarantee final result order, place `ORDER BY` on the outermost query:

~~~sql
WITH recent_orders AS (
    SELECT order_id, created_at
    FROM orders
    WHERE customer_id = 42
)
SELECT order_id, created_at
FROM recent_orders
ORDER BY created_at DESC, order_id DESC;
~~~

### 2.4. ORDER BY Inside Window Functions

`ORDER BY` inside a window function's `OVER` clause defines row ordering for calculating the window—such as `ROW_NUMBER`, `RANK`, or `LAG`. It does not sort the final returned rows.

~~~sql
SELECT
    order_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY created_at DESC, order_id DESC
    ) AS position
FROM orders;
~~~

If the application expects results sorted by customer and then position, the query still needs an outer `ORDER BY`:

~~~sql
SELECT
    order_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY created_at DESC, order_id DESC
    ) AS position
FROM orders
ORDER BY customer_id ASC, position ASC;
~~~

## 3. Clauses That Do Not Guarantee Ordering

Several SQL constructs mislead test authors into assuming rows are sorted.

| Construct | What Is Guaranteed | What Is Not Guaranteed |
|---|---|---|
| `WHERE` | Selects rows matching condition | Row order |
| `GROUP BY` | Aggregates rows into groups | Group order |
| `DISTINCT` | Removes duplicate rows per select list | Order of remaining rows |
| `JOIN` | Combines rows per join condition | Order from left/right tables |
| `UNION` | Combines and deduplicates per `UNION` semantics | Result order |
| `UNION ALL` | Concatenates results keeping duplicates | Final order unless outer `ORDER BY` exists |
| `LIMIT` / `FETCH FIRST` | Bounds returned row count | Which rows are selected without deterministic sort |
| Window `ORDER BY` | Defines order within window calculation | Final result order |

### 3.1. GROUP BY Is Not Sorting

~~~sql
SELECT status, COUNT(*) AS total
FROM orders
GROUP BY status;
~~~

Output may list `pending` before `paid` or vice versa. If a report requires statuses sorted alphabetically:

~~~sql
SELECT status, COUNT(*) AS total
FROM orders
GROUP BY status
ORDER BY status ASC;
~~~

If business rules define a custom order, express it explicitly via `CASE` or a sort-order table rather than relying on alphabetical sorting.

### 3.2. JOIN Can Multiply Rows

~~~sql
SELECT o.order_id, i.item_id
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
WHERE o.customer_id = 42;
~~~

This query can return multiple items per order, with no default ordering across orders or items. To group by order and item position:

~~~sql
SELECT o.order_id, i.item_id, i.position
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
WHERE o.customer_id = 42
ORDER BY o.order_id ASC, i.position ASC, i.item_id ASC;
~~~

If `position` can tie, `item_id` serves as tie-breaker. If a test only verifies order-item associations, compare key pairs without enforcing display order.

### 3.3. LIMIT Does Not Automatically Pick the Newest Records

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
LIMIT 10;
~~~

This query returns up to 10 rows without specifying whether they are the newest, oldest, or any particular subset. To fetch the 10 newest orders:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 10;
~~~

Without `ORDER BY`, which rows `LIMIT` selects can change whenever execution plans or data change.

## 4. NULLs, Collation, and Sort Expressions

Even with `ORDER BY`, subtle details can vary results across database engines or configurations.

### 4.1. NULL Values

Where `NULL` sits in sort order can depend on the DBMS and syntax. Some DBMSs support `NULLS FIRST` or `NULLS LAST`:

~~~sql
SELECT task_id, due_at
FROM tasks
ORDER BY due_at ASC NULLS LAST, task_id ASC;
~~~

For cross-DBMS portability, express null rules using `CASE`:

~~~sql
SELECT task_id, due_at
FROM tasks
ORDER BY
    CASE WHEN due_at IS NULL THEN 1 ELSE 0 END ASC,
    due_at ASC,
    task_id ASC;
~~~

In this example, non-null values sort first and null values sort last, with `task_id` breaking ties. Match null ordering to the application's actual contract.

### 4.2. Collation and String Comparison

String ordering depends on collation, locale, case sensitivity, and diacritic rules. For example, accented Vietnamese strings or mixed-case strings may sort differently across collations.

If tests verify display-name sorting, use the same collation as production or specify collation explicitly if supported by the database. Never expect every DBMS to sort strings identically when collations differ.

### 4.3. Timestamps and Timezones

When sorting by timestamp, verify whether the column stores absolute instants or timezone-naive local times. Normalize time values and add a unique tie-breaker when rows can share timestamps.

Never use creation timestamps as the sole sort key if clock resolution cannot separate nearly simultaneous inserts.

## 5. Avoiding Dependency on Insert Order or IDs

A classic test mistake is inserting multiple records and expecting the database to return them in creation order:

~~~java
repository.save(orderA);
repository.save(orderB);
repository.save(orderC);

List<Order> actual = repository.findAll();

assertEquals(
    List.of(orderA, orderB, orderC),
    actual
);
~~~

If `findAll` specifies no sort, this assertion tests an ordering neither the repository nor the database guarantees. The test can fail even though all three orders exist.

Two fixes apply depending on the contract.

If order does not matter, compare content independent of position:

~~~java
assertThat(actual)
    .extracting(Order::getId)
    .containsExactlyInAnyOrder(
        orderA.getId(),
        orderB.getId(),
        orderC.getId()
    );
~~~

If business rules require ordering, specify the sort in the query and assert that exact sequence:

~~~java
List<Order> actual =
    repository.findAllByCustomerIdOrderByCreatedAtDescIdDesc(customerId);

assertEquals(
    List.of(orderC.getId(), orderB.getId(), orderA.getId()),
    actual.stream().map(Order::getId).toList()
);
~~~

The second example assumes `createdAt` and IDs are prepared to establish the expected order. In real tests, set fixed timestamps explicitly instead of relying on system clock progression or execution speed.

### 5.1. Increasing IDs Do Not Equal Business Order

IDs primarily serve for identification. An earlier-allocated ID may commit later; transactions can roll back leaving gaps; multiple nodes may generate IDs differently. Thus, do not treat IDs as proxies for business creation order unless the system explicitly defines that contract.

When "newest first" is required, sort by an appropriate timestamp or business field plus a unique tie-breaker. When priority order is required, sort by an explicitly persisted priority or rank.

## 6. Choosing Assertions Matching the Contract

Not every test should assert position-by-position `List` equality. Pick assertion structures matching what truly needs verification.

| Comparison Approach | Suitable When | Catches Duplicates? |
|---|---|---|
| Positional `List` comparison | Order is part of the contract | Yes |
| `Set` comparison | Only unique element presence matters | Does not preserve occurrence counts |
| Multiset / frequency map comparison | Order does not matter, yet multiplicity matters | Yes |
| Sort both sides then compare `List` | Order does not matter and a stable comparator exists | Yes |
| `containsExactlyInAnyOrder` | Exact elements and multiplicities matter, order does not | Yes |

### 6.1. When Ordering Is Not Part of the Contract

If an API guarantees returning all matching products without guaranteeing order, assert membership and cardinality:

~~~java
assertThat(actual)
    .extracting(Product::getSku)
    .containsExactlyInAnyOrder("SKU-A", "SKU-B", "SKU-C");
~~~

This assertion catches missing or extra SKUs without depending on position. When lists can contain duplicates, `containsExactlyInAnyOrder` still checks occurrence counts.

Avoid converting every result into a `Set` when duplicates are bugs you want to catch. Sets deduplicate silently and can hide join bugs that multiply rows.

### 6.2. When Comparing After Sorting

You can sort both expected and actual lists with the same deterministic comparator:

~~~java
Comparator<OrderView> byId =
    Comparator.comparing(OrderView::id);

List<OrderView> expectedSorted =
    expected.stream().sorted(byId).toList();

List<OrderView> actualSorted =
    actual.stream().sorted(byId).toList();

assertEquals(expectedSorted, actualSorted);
~~~

The comparator must define a deterministic total order. If the comparator's key is not unique, add a tie-breaker. Sorting inside tests is appropriate only when ordering is outside the contract; never let test-side sorting mask a sorting bug the product is responsible for.

### 6.3. When Ordering Is the Behavior Under Test

If the product promises newest orders first, relevance-ranked search results, or severity-ordered alerts, tests must assert order. In those cases:

- The query or application layer must define the sorting rule.
- Tests must construct data distinguishing positions.
- Ties on primary criteria must include tie-breaker test cases.
- Assertions must verify the actual sequence.

Never make a test order-independent by switching to unordered assertions when ordering is the exact feature being verified.

## 7. Pagination Requires Deterministic Ordering

Pagination is where missing `ORDER BY` clauses cause bugs most frequently. If a query uses `LIMIT`/`OFFSET` or `Pageable` without complete ordering, the same record can appear on multiple pages or be skipped entirely.

Unsafe query example:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
LIMIT 20 OFFSET 20;
~~~

The database has no rule deciding which 20 rows belong to page two. Ordering can shift between queries.

Add complete ordering:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20;
~~~

### 7.1. Why Tie-Breakers Matter for Pagination

Suppose several orders share the same `created_at`. With only `ORDER BY created_at DESC`, the database may reorder tied rows between queries. When page 1 and page 2 are fetched in separate requests, an order can appear twice or vanish across the page boundary.

Adding a unique `order_id` makes ordering stable:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

### 7.2. OFFSET Can Still Shift When Data Changes

Even with complete ordering, `OFFSET` pagination shifts positions if rows are inserted or deleted between page fetches. For instance, after page 1 is fetched, a new order enters at the top of the list; fetching `OFFSET 20` then repeats a row at the boundary.

When traversing large datasets under concurrent changes, consider:

- Snapshots or transactions with appropriate isolation if traversing a consistent point-in-time view.
- Keyset pagination based on the sort keys of the previous page's last row.
- Continuation tokens carrying sort criteria and cursor values.

### 7.3. Keyset Pagination

With ascending sort on `created_at` and `order_id`, the next page uses a cursor from the last row of the previous page:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = :customerId
  AND (
      created_at > :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND order_id > :lastOrderId
      )
  )
ORDER BY created_at ASC, order_id ASC
LIMIT 20;
~~~

Cursor predicates must match sort direction and null rules exactly. This example assumes `created_at` is non-null and `order_id` is unique. For `DESC`, reverse comparison operators accordingly. When sorting across more fields or nullable columns, expand the lexicographical cursor condition properly.

Keyset pagination avoids scanning and discarding large offsets and prevents shift issues from inserts ahead of the cursor. It does not automatically provide a consistent snapshot if sort keys are updated or rows deleted; define API semantics explicitly.

## 8. ORMs and Collection Ordering

ORMs map query results into `List`, `Set`, or entity collections. The Java collection type alone creates no guarantee about database ordering.

### 8.1. findAll Does Not Imply ORDER BY

A repository method named `findAll` normally means fetching all matching rows. Without a `Sort` or `OrderBy` in the query, never rely on the returned `List` order.

Spring Data JPA example:

~~~java
List<Order> findAllByCustomerId(Long customerId);
~~~

This method specifies no sort rule. When ordering is required:

~~~java
List<Order> findAllByCustomerIdOrderByCreatedAtDescIdDesc(
    Long customerId
);
~~~

Or pass `Sort` explicitly:

~~~java
repository.findAllByCustomerId(
    customerId,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
~~~

Property names and declarations must match your entity fields and Spring Data version.

### 8.2. Collection Associations

A one-to-many or many-to-many association mapped to a `List` does not guarantee order unless mapping explicitly defines ordering. If order is business data, store a `position`/`rank` column and use proper mapping/querying.

In JPA, `@OrderBy` specifies query-time ordering of a collection by property, whereas `@OrderColumn` persists list element positions in a dedicated column and triggers position updates when the collection mutates. These two annotations have distinct semantics; choose based on whether order is derived from properties or stored as explicit data.

### 8.3. Maps, Sets, and Lists

- `Set` represents an unordered set of elements and should not be used to prove ordering.
- `HashMap` makes no iteration-order guarantee.
- `LinkedHashMap` preserves in-memory insertion order, yet guarantees nothing about database order if loaded from an unordered query.
- `TreeMap` sorts by key comparator rather than database return order.
- `List` preserves element addition order, though initial database return order may be arbitrary.

Collection types govern in-memory structure after retrieval; they do not replace sorting contracts at the data source.

## 9. Ordering in APIs and Application Layers

An API has one of two contracts:

1. Results have no guaranteed order; callers should rely only on the set/bag of elements.
2. Results are sorted per a documented rule; the server must preserve that order.

Contracts should appear in API documentation, sort query parameters, or endpoint semantics. If an API supports dynamic sorting, specify:

- Allowed sort fields.
- `ASC`/`DESC` direction.
- Default order when callers omit sort parameters.
- Tie-breakers ensuring deterministic ordering.
- Null handling and collation rules if relevant.
- Behavior when an invalid sort field is supplied.

When sorting in the application layer after querying, ensure the entire dataset requiring sorting has been loaded. Never fetch an arbitrary 20 rows from the database and sort them in memory claiming they represent the global top 20.

Conceptual anti-pattern:

1. Fetch any 20 orders from the database.
2. Sort those 20 orders by `createdAt`.
3. Return them as if they were the 20 newest orders.

To find the true 20 newest orders, sorting and limiting must happen in the query or in a layer with access to the full dataset.

## 10. Designing Fixtures for Reproducible Ordering Tests

Tests need data that exercises concrete sorting scenarios:

- Multiple rows sharing identical values in the primary sort field.
- Null values if sorting supports nulls.
- Strings differing in casing or accents when collation matters.
- Identical timestamps to exercise tie-breakers.
- Rows with equal priority yet distinct IDs.
- Datasets large enough to span page boundaries.

Never use sleeps to space out record timestamps. Sleeps slow tests down and still fail to guarantee clock resolution. Set fixed timestamps directly in fixtures or inject a mock clock.

Example:

~~~sql
INSERT INTO orders(order_id, customer_id, created_at, status)
VALUES
    (101, 42, TIMESTAMP '2026-03-01 10:00:00', 'pending'),
    (102, 42, TIMESTAMP '2026-03-01 10:00:00', 'paid'),
    (103, 42, TIMESTAMP '2026-02-28 09:00:00', 'cancelled');
~~~

The first two rows share `created_at`, so sorting by `created_at` forces verification of the `order_id` tie-breaker. Creating only distinct timestamps would let missing tie-breakers go undetected.

### 10.1. Isolating Test Data

Each test should use its own customer ID or namespace so queries do not pick up records from other tests. Cleanup must remove test-owned data cleanly. Under parallel execution, avoid fixed IDs that collide across workers.

When testing ordering, never assume the table is empty or contains only a handful of rows. Explicitly create the dataset under test and filter queries by test-scoped keys.

### 10.2. Using a Fixed Clock

If application code populates `createdAt` from the system clock, tests can receive identical or varying timestamps depending on execution speed. Injecting a `Clock` or supplying fixed timestamps stabilizes tie-breaker and time-boundary checks.

## 11. Example: Verifying Order-Independent Results

Suppose a test verifies a customer has exactly three active products and the API does not promise order. Assert the SKU collection and multiplicity:

~~~java
List<ProductView> actual = service.findActiveProducts(customerId);

assertThat(actual)
    .extracting(ProductView::sku)
    .containsExactlyInAnyOrder("SKU-A", "SKU-B", "SKU-C");
~~~

If the API guarantees sorting by ascending name with ascending ID as tie-breaker:

~~~java
List<ProductView> actual = service.findActiveProductsSorted(customerId);

assertThat(actual)
    .extracting(ProductView::name, ProductView::id)
    .containsExactly(
        tuple("Alpha", 101L),
        tuple("Alpha", 102L),
        tuple("Beta", 103L)
    );
~~~

The second test verifies both primary sort and tie-breaker. If the API only promises sorting by name without specifying relative order among identical names, asserting exact full-sequence tuples may be over-specified. Clarify the contract: either add ID as a tie-breaker or assert group ordering without constraining order inside tied groups.

## 12. Example: Testing Pagination for Zero Duplicates and Zero Skips

Suppose 45 records exist with page size 20. Using `ORDER BY created_at DESC, id DESC`, a test can iterate through all three pages and verify:

- Each page has the expected row count.
- IDs within each page follow the sort order.
- Zero IDs repeat across pages.
- The union across pages matches all 45 created IDs.
- Boundaries between consecutive pages honor the comparator.

Do not inspect only page 0 and page 1 in isolation; traverse the full page sequence to catch boundary bugs.

Example verification logic in Java:

~~~java
List<Long> allIds = new ArrayList<>();

for (int page = 0; page < 3; page++) {
    Page<OrderView> result =
        service.findOrders(customerId, PageRequest.of(
            page,
            20,
            Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")
            )
        ));

    allIds.addAll(
        result.getContent().stream()
            .map(OrderView::id)
            .toList()
    );
}

assertEquals(45, allIds.size());
assertEquals(45, new HashSet<>(allIds).size());
assertThat(allIds).containsExactlyElementsOf(expectedIdsInSortOrder);
~~~

This example assumes the dataset stays static during pagination and `expectedIdsInSortOrder` follows the identical sort rule. If concurrent inserts/deletes occur, define whether the API guarantees snapshot consistency or best-effort pagination, and make tests match those semantics.

## 13. Investigating Order-Related Flaky Tests

When a test fails intermittently or only in CI, consider result ordering as a likely suspect.

Symptoms:

- Assertions compare two `List`s positionally despite the query lacking `ORDER BY`.
- Tests pass individually yet fail across the full suite.
- Adding an index or modifying data breaks an existing test.
- Tests depend on sequential IDs or insert order.
- Results differ across database engines or versions.
- Failures appear only under parallel execution or larger datasets.
- Consecutive pages occasionally duplicate or omit records.

Investigation steps:

1. Capture actual executed SQL and query parameters.
2. Check whether `ORDER BY` exists on the outermost query.
3. Check whether sort fields produce a unique total order.
4. Check whether `LIMIT`, `OFFSET`, or pagination share the exact same sort.
5. Compare actual ID sets rather than merely looking at positions in logs.
6. Inspect fixture data, timestamps, nulls, and collations.
7. Examine execution plans when needed to see why observed order shifted.
8. Re-run tests repeatedly against fixed datasets and relevant configurations.

Never "fix" flaky tests by retrying until green. Retries mask missing ordering contracts. Fix either the query or the assertion to reflect real business semantics.

## 14. Common Mistakes

- **Assuming `SELECT` returns rows in insert order:** databases make no such guarantee.
- **Assuming primary keys automatically sort results:** unique constraints do not imply query sort order.
- **`ORDER BY` on non-unique fields:** tied rows can swap freely.
- **Using `LIMIT` without `ORDER BY`:** selected rows are indeterminate.
- **Having `ORDER BY` in a subquery without one on the outer query:** final order remains unguaranteed.
- **Assuming `GROUP BY` or `DISTINCT` sorts output:** neither replaces `ORDER BY`.
- **Converting a `List` to a `Set` to make tests pass:** hides duplicate-row defects.
- **Sorting in memory after `LIMIT`:** fails to compute a global top-N.
- **Using current timestamps as a unique sort key:** clock resolution creates ties.
- **Ignoring `NULL` and collation rules:** results diverge across databases or settings.
- **Paginating without a tie-breaker:** pages can repeat or skip rows.
- **Sorting data in tests when ordering is the feature under test:** assertions stop verifying the contract.

## Checklist to Avoid Depending on Unenforced Ordering

- [ ] Determined whether ordering is part of the business/API contract.
- [ ] Every query requiring order has an `ORDER BY` at the outermost level.
- [ ] `ORDER BY` includes a unique tie-breaker whenever primary sort fields can tie.
- [ ] `ASC`/`DESC`, `NULL`, and collation rules are defined where relevant.
- [ ] `LIMIT`, `OFFSET`, and pagination use complete, deterministic ordering.
- [ ] Subqueries, CTEs, and window functions are not mistaken for final result sorting.
- [ ] ORM repository methods declare `Sort`/`OrderBy` when order is required.
- [ ] Collection associations map ordering when order is business data.
- [ ] Assertions compare `List` order only when sequence is part of the contract.
- [ ] Assertions use order-independent comparison when position is outside the contract.
- [ ] `Set` is avoided whenever detecting duplicate occurrences matters.
- [ ] Fixtures include ties on primary sort fields to exercise tie-breakers.
- [ ] Timestamps and time data are controlled without relying on sleeps.
- [ ] Pagination tests check duplicates, omissions, and page boundaries.
- [ ] Datasets are isolated per test/worker.
- [ ] Reports record SQL, parameters, and ID sets to aid flaky-test investigation.

## Conclusion

Databases do not guarantee row order unless queries specify `ORDER BY` at the final result level. Even then, sorting on non-unique fields leaves tied rows unordered, requiring unique tie-breakers whenever applications depend on stable output. For tests where order is irrelevant, compare elements as bags/multisets so missing or duplicate records are still caught. For APIs promising sorting or pagination, define complete query ordering and assert sequences per contract. When fixtures, queries, and assertions align on ordering semantics, tests stop flaking and become straightforward to trace.
