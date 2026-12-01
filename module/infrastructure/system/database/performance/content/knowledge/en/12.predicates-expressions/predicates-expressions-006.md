# OR, IN, and Splitting Queries When Evidence Shows a Better Plan

OR and IN predicates express queries with multiple matching possibilities. They are usually clear and semantically accurate, yet when branches have different selectivity or span separately indexed columns, the optimizer may select a suboptimal plan. In some cases, splitting the predicate into separate query branches helps each branch use a more suitable access path. In other cases, splitting increases reads, adds a deduplication step, introduces a Sort, or makes the query harder to optimize.

With the goal of optimizing database performance, do not assume OR is slower than UNION, or that IN is always faster than multiple comparisons. You must understand SQL logic semantics, how the optimizer handles disjunctions, index usability, duplicate-row risks, and actual metrics before rewriting.

## 1. Semantics of OR and IN

### 1.1. OR Combines Conditions

OR returns TRUE when at least one branch is TRUE. Example:

~~~sql
SELECT id, customer_id, status
FROM orders
WHERE status = 'OPEN'
   OR status = 'READY';
~~~

This query fetches orders with status OPEN or READY. Each row satisfying either condition appears once in the result, even if multiple branches evaluate to true for that row. OR is a per-row predicate; it does not multiply rows by the number of matching branches.

### 1.2. IN Is Shorthand for Multiple Equality Comparisons

For a fixed list of values, the expression:

~~~sql
WHERE status IN ('OPEN', 'READY', 'RUNNING')
~~~

is semantically equivalent to:

~~~sql
WHERE status = 'OPEN'
   OR status = 'READY'
   OR status = 'RUNNING'
~~~

The optimizer can usually normalize both forms into the same internal representation. Thus, replacing OR with IN merely hoping the query will run faster rarely makes a meaningful difference. Favor the more readable form, then verify the execution plan.

IN can also take results from a subquery:

~~~sql
SELECT o.id, o.customer_id
FROM orders AS o
WHERE o.customer_id IN (
    SELECT c.id
    FROM customers AS c
    WHERE c.region = 'NORTH'
);
~~~

In this case, the optimizer may transform the query into a semi join or an equivalent strategy. Do not assume IN always executes as a loop checking each value one by one.

### 1.3. SQL Uses Three-Valued Logic

A SQL condition can evaluate to TRUE, FALSE, or UNKNOWN. UNKNOWN commonly arises when comparing against NULL. In a WHERE clause, only rows where the condition evaluates to TRUE are retained.

Example:

~~~sql
SELECT id
FROM orders
WHERE status = 'OPEN'
   OR status = NULL;
~~~

The condition `status = NULL` does not properly test for NULL; that comparison yields UNKNOWN. The correct syntax is:

~~~sql
SELECT id
FROM orders
WHERE status = 'OPEN'
   OR status IS NULL;
~~~

Similarly, IN can contain NULL:

~~~sql
WHERE status IN ('OPEN', NULL)
~~~

Rows with `status = 'OPEN'` are retained. For values other than OPEN, the comparison may yield UNKNOWN rather than FALSE; those rows are still excluded by WHERE.

Be especially careful with NOT IN:

~~~sql
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM blocked_customers
)
~~~

If the subquery returns even a single NULL, the NOT IN result can evaluate to UNKNOWN for many rows and cause the query to return fewer rows—or no rows at all—unexpectedly. When testing non-existence, NOT EXISTS usually makes NULL semantics easier to control:

~~~sql
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = o.customer_id
)
~~~

NOT EXISTS and NOT IN are not always equivalent in the presence of NULL; clarify business rules before substituting one for the other.

## 2. Why Can OR Affect the Execution Plan?

When encountering OR, the optimizer must estimate the number of rows matching one or more branches and decide how to access data. Common situations include:

- OR branches filtering the same column can be turned into a value set or a range scan.
- OR branches filtering different columns may require combining multiple indexes.
- One branch being highly selective while another returns many rows may cause the optimizer to pick a scan to lower total cost.
- Correlated branches can distort row estimates if the optimizer assumes independence.
- OR across multiple tables or complex expressions can restrict predicate pushdown below joins.

Example:

~~~sql
SELECT id, email, phone
FROM customers
WHERE email = 'a@example.test'
   OR phone = '0900000000';
~~~

If separate indexes exist on email and phone, the DBMS may:

1. Use both indexes and merge row identifiers.
2. Use one index and evaluate the remaining branch as a residual predicate.
3. Scan the table if both branches return many rows or combining indexes is costly.

No single option is always best. If each branch returns very few rows, combining two lookup paths can be efficient. If one branch returns most of the table, a scan can be cheaper.

### 2.1. Selectivity and Overlap Between Branches

Suppose predicate A matches 1% of the table and predicate B matches 2%. You cannot automatically conclude the OR matches 3% because the two sets can overlap:

- If A and B are disjoint, the combined fraction is near 3%.
- If every row in A is also in B, the combined fraction is only near 2%.
- If the two conditions are independent, the union selectivity is typically estimated using combined selectivity formulas.

Overlap between branches matters greatly when rewriting OR as UNION or UNION ALL. OR returns each row once; UNION ALL concatenates branch results and can return a row multiple times if it satisfies multiple branches.

### 2.2. OR Does Not Necessarily Prevent Index Usage

Many DBMSs have mechanisms to combine access paths:

- Bitmap OR or bitmap combination.
- Index Merge or Index Union.
- Index Union, Concatenation, or OR expansion.
- Range scan across multiple values of the same column.

Therefore, seeing OR in SQL does not mean the optimizer will scan the entire table. Open the actual execution plan to see whether it uses indexes, merges row identifiers, or selects a scan because the cost is lower.

## 3. When Is IN Better Suited Than Multiple ORs?

IN is usually appropriate when multiple predicates are equality comparisons on the same column:

~~~sql
SELECT id, status
FROM orders
WHERE status = 'OPEN'
   OR status = 'READY'
   OR status = 'RUNNING';
~~~

This can be written concisely:

~~~sql
SELECT id, status
FROM orders
WHERE status IN ('OPEN', 'READY', 'RUNNING');
~~~

The main benefit is expressing intent clearly, reducing repeated predicates, and making the value list easier to maintain. The optimizer usually handles both equivalent forms similarly.

IN can also be useful when a key column needs to match a list of IDs:

~~~sql
SELECT id, customer_id, total_amount
FROM orders
WHERE customer_id IN (101, 205, 319, 480);
~~~

If the list is very long or varies per invocation, consider passing the list as a table, table-valued parameter, temporary table, or the DBMS's equivalent mechanism. This manages input data more cleanly, though you must watch statistics, list size, and join cost.

Do not convert OR across different columns into IN. Conditions on email and phone involve two distinct attributes and cannot be expressed with a single IN on one column.

## 4. When Should You Consider Splitting a Query?

Splitting a query may be worth trying when evidence shows the current OR plan processes data inefficiently. Some warning signs:

- One predicate has a selective index, yet OR leads the optimizer to choose a large scan.
- OR branches target different columns and each branch has a suitable index.
- Two branches have vastly different selectivities and benefit from separate plans.
- The current plan shows severe cardinality misestimation at the OR combination node.
- One branch could benefit from partition pruning or a specialized access path if planned independently.
- Timing, logical reads, or I/O in the current plan shows the branch-combining operator is a bottleneck.

For example, a `tickets` table has two indexes:

~~~sql
CREATE INDEX ix_tickets_assignee
ON tickets (assignee_id);

CREATE INDEX ix_tickets_reporter
ON tickets (reporter_id);
~~~

A query finding tickets where a user is either the assignee or the reporter:

~~~sql
SELECT id, title, assignee_id, reporter_id
FROM tickets
WHERE assignee_id = :user_id
   OR reporter_id = :user_id;
~~~

The optimizer may combine both indexes. If the actual plan shows it scanning too many pages or picking an inappropriate scan, you can test splitting the two branches so each uses its own index. However, you must preserve the uniqueness of each ticket in the result.

## 5. UNION ALL and UNION: The Difference That Governs Correctness

### 5.1. UNION ALL Preserves Duplicate Rows

UNION ALL concatenates branch results without removing duplicates:

~~~sql
SELECT id, title
FROM tickets
WHERE assignee_id = :user_id

UNION ALL

SELECT id, title
FROM tickets
WHERE reporter_id = :user_id;
~~~

If a ticket has the same person as both assignee and reporter, that ticket appears twice. This differs from the original OR query, which returns each row of `tickets` once.

UNION ALL is usually cheaper than UNION because it avoids deduplication. Use it only when branches are guaranteed disjoint or when duplicate rows are an intentional part of the output.

### 5.2. UNION Deduplicates Across the Selected Columns

UNION eliminates duplicate rows based on the entire SELECT column list:

~~~sql
SELECT id, title
FROM tickets
WHERE assignee_id = :user_id

UNION

SELECT id, title
FROM tickets
WHERE reporter_id = :user_id;
~~~

If `id` is a unique primary key and included in the projection, UNION eliminates the case where the same ticket appears in both branches. However, UNION may require a Sort or Hash Aggregate to deduplicate, increasing CPU, memory, and temporary I/O.

If the projection does not include a unique key, UNION can collapse two distinct table rows merely because the selected columns share the same values. When you need to keep every original record distinct, use the primary key to identify records before merging.

### 5.3. Merging Primary Keys First, Then Reading Records

A clean way to keep each ticket once is merging IDs first:

~~~sql
WITH matched_ticket_ids AS (
    SELECT id
    FROM tickets
    WHERE assignee_id = :user_id

    UNION

    SELECT id
    FROM tickets
    WHERE reporter_id = :user_id
)
SELECT t.id, t.title, t.assignee_id, t.reporter_id
FROM tickets AS t
JOIN matched_ticket_ids AS m
  ON m.id = t.id;
~~~

UNION deduplicates only on the primary key, after which the query fetches the required columns. This preserves one row per ticket when `id` is a non-NULL unique key. Depending on the DBMS, the optimizer may inline the CTE or pick a different execution strategy; inspect the actual plan.

## 6. Using UNION ALL When Branches Are Provably Disjoint

If you can write the branches so each row belongs to at most one branch, UNION ALL can avoid deduplication overhead while preserving OR semantics.

In the `tickets` example, suppose `assignee_id` can be NULL. You can partition the branches:

~~~sql
SELECT id, title, assignee_id, reporter_id
FROM tickets
WHERE assignee_id = :user_id

UNION ALL

SELECT id, title, assignee_id, reporter_id
FROM tickets
WHERE reporter_id = :user_id
  AND (assignee_id <> :user_id OR assignee_id IS NULL);
~~~

The first branch retrieves rows where assignee matches. The second branch retrieves rows where reporter matches while assignee does not match or is NULL. Thus, no row appears in both branches. The `IS NULL` condition is necessary to preserve rows where `assignee_id` is NULL while `reporter_id` matches.

If `assignee_id` is declared NOT NULL, the second branch can be simpler:

~~~sql
WHERE reporter_id = :user_id
  AND assignee_id <> :user_id
~~~

Do not use this simplification when `assignee_id` is nullable. With multiple complex predicates, constructing disjoint branches is error-prone due to three-valued logic. When disjointness is hard to prove, merging primary keys via UNION is usually easier to verify.

### 6.1. General Rule

For two conditions P and Q, you can partition the set of rows satisfying `P OR Q` into two disjoint sets:

1. The first branch takes rows where P is TRUE.
2. The second branch takes rows where Q is TRUE and P is not TRUE.

In SQL, the condition "P is not TRUE" must handle both FALSE and UNKNOWN. Not all DBMSs support `IS NOT TRUE` syntax uniformly for every expression, so write it explicitly according to each predicate and its NULL semantics. The `assignee_id` example above combines `<>` with `IS NULL` to cover both cases.

## 7. Comparison Example of Three Ways to Write It

Suppose the `tickets` table has 5 million rows. Each individual index matches about 0.2% of the table, and a ticket can match both roles.

**Approach A — OR:**

~~~sql
SELECT id, title
FROM tickets
WHERE assignee_id = :user_id
   OR reporter_id = :user_id;
~~~

The optimizer may use index union / bitmap OR or a scan. This is the baseline to measure.

**Approach B — UNION:**

~~~sql
SELECT id, title
FROM tickets
WHERE assignee_id = :user_id

UNION

SELECT id, title
FROM tickets
WHERE reporter_id = :user_id;
~~~

Each branch has an opportunity to use its own index; UNION deduplicates on `id` and `title`. This preserves unique-row semantics in the example when `id` is the primary key.

**Approach C — UNION ALL with Disjoint Branches:**

~~~sql
SELECT id, title
FROM tickets
WHERE assignee_id = :user_id

UNION ALL

SELECT id, title
FROM tickets
WHERE reporter_id = :user_id
  AND (assignee_id <> :user_id OR assignee_id IS NULL);
~~~

The two branches do not overlap, so no deduplication step is needed. However, the extra condition in the second branch may change its execution plan. Verify with the actual plan and NULL tests, while ensuring data types and collations in the comparisons match the original query.

Do not conclude in advance that C is fastest. If the optimizer already turns OR into two efficient index seeks with bitmap/index union, rewriting may yield no gain. If UNION must sort/hash a large set of IDs, deduplication cost may exceed the original OR plan.

## 8. Cases Requiring Extra Caution When Splitting

### 8.1. ORDER BY, LIMIT, and Pagination

ORDER BY applies to the final output of the entire query. When splitting into multiple branches, do not put a separate LIMIT on each branch assuming the combined result equals a global LIMIT.

Original query example:

~~~sql
SELECT id, created_at
FROM events
WHERE source = 'API'
   OR severity = 'HIGH'
ORDER BY created_at DESC
LIMIT 20;
~~~

If each branch takes 20 rows and then applies UNION ALL, after merging and deduplicating there may be fewer than 20 rows, or global top-20 rows may be missed. A correct rewrite must collect sufficient candidates from each branch, merge by key, and apply ORDER BY/LIMIT on the outside. If using Top-N per branch, you must prove the per-branch limit suffices to produce the global top N and handle duplicates correctly.

### 8.2. GROUP BY, COUNT, and SUM

If each branch computes COUNT or SUM and then runs UNION ALL, rows matching multiple branches can be counted twice. Applying UNION on aggregated rows also does not automatically combine groups accurately.

Merge record keys before aggregating, or build disjoint branches first and then apply GROUP BY. Always compare aggregated results against the original query, especially with NULLs and duplicates.

### 8.3. One-to-Many Joins

If each branch joins to a one-to-many child table before merging, a single parent record can generate multiple rows. Deduplicating after the join can drop or preserve the wrong row counts depending on the projection. When the goal is finding parent records matching an OR, consider merging parent primary keys first and then joining to the child table.

### 8.4. Outer Joins and Nullable Conditions

Moving predicates across ON/WHERE or splitting branches around a LEFT JOIN can alter whether unmatched rows are preserved. You must preserve the NULL-extension semantics of outer joins. Never split purely because two conditions look independent at a glance.

### 8.5. Partitioning and Temporal Predicates

OR combining a condition on the partition key with another condition can make partition pruning less effective in some plans. Splitting branches sometimes helps each branch identify partitions more clearly, yet can also read partitions repeatedly or increase access count. Inspect the actual plan to see how many partitions are actually scanned.

### 8.6. Many Branches and Very Long Lists

Splitting an OR into dozens or hundreds of branches makes the SQL long, increases compile/optimize time, and can generate complex plans. For large ID lists, consider passing the list as an input relation and using a join/semi join instead of generating dynamic SQL with hundreds of ORs.

## 9. Behavior in Popular DBMSs

Operator names and transformation capabilities vary by DBMS, version, statistics, and configuration.

| DBMS | Common Handling | What to Inspect |
|---|---|---|
| PostgreSQL | Can combine multiple index scans via BitmapOr; IN on the same column can become an array/range condition | Bitmap Index Scan, BitmapOr, Bitmap Heap Scan, Seq Scan, buffers, and actual rows |
| SQL Server | Can use multiple Index Seeks, Index Union/Concatenation, or scans by cost; optimizer may also rewrite OR | Actual Execution Plan, seek predicates, residual predicates, logical reads, and lookups |
| MySQL | Range optimizer handles multiple values; Index Merge can combine results from multiple indexes for OR | EXPLAIN/EXPLAIN ANALYZE, access type, Using union/Using sort_union, rows, and iterator time |
| Oracle | Optimizer can perform OR expansion, creating branches with CONCATENATION/UNION-ALL and anti-duplicate predicates | Actual plan, OR expansion, index range scan, cardinality, and buffer gets |

### 9.1. PostgreSQL

PostgreSQL can use BitmapOr to combine bitmaps from multiple indexes:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, email, phone
FROM customers
WHERE email = 'a@example.test'
   OR phone = '0900000000';
~~~

If suitable indexes exist on email and phone, the plan may show a Bitmap Index Scan for each branch, BitmapOr, and then a Bitmap Heap Scan. For large result sets or when sequential access is cheaper, the planner may choose a Seq Scan.

For IN on a single column, PostgreSQL may use an Index Scan or Bitmap Index Scan depending on value count and selectivity. Inspect actual rows, loops, buffers, and timing; do not rely on whether SQL was written with IN or OR.

### 9.2. SQL Server

SQL Server can perform separate Index Seeks for branches and merge row locators via Index Union or an equivalent operator. In some cases, the optimizer selects a scan because the estimated cost of multiple seeks and lookups is higher.

You can combine the Actual Execution Plan with:

~~~sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

-- Run the query to measure here.

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
~~~

Compare logical reads, CPU, elapsed time, and Key Lookup counts. If testing UNION, check the Sort/Hash deduplication operator and memory grant.

### 9.3. MySQL

MySQL can use Index Merge for OR across multiple indexes. EXPLAIN may show access type `index_merge` and `Using union` / `Using sort_union` in Extra. Not every OR query uses Index Merge; the range optimizer weighs row counts, cost, and index structure.

~~~sql
EXPLAIN ANALYZE
SELECT id, email, phone
FROM customers
WHERE email = 'a@example.test'
   OR phone = '0900000000';
~~~

Inspect iterators, actual rows, and timing. If rewriting with UNION, confirm the deduplication step does not inflate cost.

### 9.4. Oracle Database

Oracle can perform OR expansion to split a query into branches, typically shown as CONCATENATION or UNION-ALL with additional predicates to prevent duplicate rows. This is an optimizer transformation applied when deemed beneficial; there is no need to rewrite manually before checking the plan.

Use EXPLAIN PLAN to inspect estimates and DBMS_XPLAN.DISPLAY_CURSOR with execution statistics when permitted to inspect actual rows and buffer gets. Compare before/after plans and verify whether each branch uses an index range scan.

## 10. Verification Workflow Before Keeping a Rewrite

1. **Save the original query:** record SQL, parameters, data types, expected output, and execution plan.
2. **Measure the baseline:** duration, CPU, logical/physical reads, row counts, buffer gets, temp I/O, and concurrency level.
3. **Analyze each branch:** measure selectivity, actual rows, overlap ratio, and available indexes.
4. **Read the current OR/IN plan:** determine whether the optimizer uses a scan, index combination, bitmap, index merge, or another strategy.
5. **Create one rewrite candidate:** IN for multiple values on the same column; UNION to merge keys and deduplicate; UNION ALL only when branches are disjoint or duplicates are intentional.
6. **Verify semantics:** test NULLs, duplicates, boundary parameters, outer joins, ORDER BY/LIMIT, GROUP BY, and overlapping data cases.
7. **Measure under identical conditions:** use the same snapshot, parameters, cache state, concurrency, and load generator.
8. **Compare the entire plan:** check whether each branch uses the right index, whether there are repeated lookups, Sort/Hash deduplication, spills, or repeated reads.
9. **Evaluate stability:** test common and rare parameters, small and large datasets, warm cache, and representative load.
10. **Keep the version with evidence:** change application SQL only when measured gains are consistent and business results match the original query.

When measuring, do not compare only a single fastest run. Examine median and p95 if the workload runs repeatedly, alongside throughput and impact on other queries. A rewrite that is faster in isolation yet generates extra I/O or CPU under high concurrency can destabilize the system.

## 11. Common Mistakes

- **Assuming IN is always faster than OR:** both single-column forms are typically normalized similarly by the optimizer.
- **Assuming OR always disables indexes:** many engines have bitmap OR, index merge, or OR expansion.
- **Splitting every branch into UNION ALL:** overlapping branches duplicate rows compared to OR.
- **Using UNION without checking the projection:** UNION deduplicates across all SELECT columns, which can merge distinct records if no unique key is in the projection.
- **Splitting branches while forgetting NULLs:** exclusion predicates can drop rows where a predicate is UNKNOWN.
- **Splitting a query with per-branch LIMIT:** results may differ from the global top N.
- **Aggregating each branch and adding results:** overlapping rows can be counted or summed twice.
- **Pushing predicates across outer joins:** can alter which rows are preserved.
- **Ignoring deduplication cost:** UNION can introduce a large Sort or Hash Aggregate.
- **Not testing prepared statements:** parameter values and the plan cache can produce a different plan than literal queries.
- **Measuring only one parameter:** differing selectivities can invert the optimal plan choice.

## 12. Checklist for Deciding Whether to Split OR

- [ ] Determined whether OR targets a single column or multiple columns.
- [ ] Checked whether IN can express the same semantics more clearly.
- [ ] Measured selectivity and actual row counts for each branch.
- [ ] Checked whether branches overlap and what the duplicate ratio is.
- [ ] Checked NULL handling and three-valued logic.
- [ ] Checked whether the optimizer already combines indexes or performs OR expansion.
- [ ] Determined whether UNION or UNION ALL preserves exact result semantics.
- [ ] If using UNION ALL, proved that branches are mutually disjoint.
- [ ] If using UNION, confirmed the projection contains a unique key when preserving distinct records.
- [ ] Verified ORDER BY, LIMIT, pagination, aggregates, and outer joins.
- [ ] Compared actual plans, reads, CPU, duration, and temp I/O.
- [ ] Tested representative parameter values and concurrency levels.
- [ ] Reconciled business results between the original query and the rewritten query.

OR and IN are valid ways to express predicates; splitting a query is worthwhile only when execution plans and measurements demonstrate concrete benefits. Preserve three-valued logic, control duplicates using unique keys or disjoint branches, and measure both lookup cost and result-merging cost. Correct results and a better plan under representative workload are the sole basis for keeping a rewrite.
