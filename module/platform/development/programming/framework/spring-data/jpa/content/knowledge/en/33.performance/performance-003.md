# Reading execution plans and designing indexes for real queries

A slow repository query is not automatically fixed by adding an index on every column appearing in the method name. The database optimizes the actual SQL it receives, based on parameters, data distribution, statistics, and existing indexes.

An execution plan helps answer: how does the database read the data, are estimates close to reality, where does the heavy work sit, and will a new index change that work?

This lesson uses PostgreSQL 17 to illustrate concrete syntax and mechanisms. The principles apply to the Spring Data JPA persistence layer, though node names and tools must be adapted when using another DBMS.

## 1. Start from the SQL the application actually runs

With Spring Data JPA, the analysis input is not merely:

```java
findByTenantIdAndStatusAndCategory(...);
```

You must know:

- The SQL Hibernate emits.
- Bind parameter types and values.
- The list of selected columns.
- Joins generated from the query or fetch plan.
- Order by, limit, and offset.
- The count query if returning a Page.
- Lazy queries triggered during mapping or serialization.

For example, a catalog screen needing the 50 newest courses for an organization, published, and belonging to a chosen category:

```sql
select c.id, c.title, c.created_at
from courses c
where c.tenant_id = 42
  and c.status = 'PUBLISHED'
  and c.category = 'spring'
order by c.created_at desc, c.id desc
limit 50;
```

This is a concrete query for which an index can be designed. A "find all courses" query, a query without category, and a count query may require different evaluations.

Do not substitute a convenient value for a rare parameter and treat that plan as representative of the entire workload.

## 2. EXPLAIN and EXPLAIN ANALYZE differ

Viewing estimates only:

```sql
explain
select c.id, c.title, c.created_at
from courses c
where c.tenant_id = 42
  and c.status = 'PUBLISHED'
  and c.category = 'spring'
order by c.created_at desc, c.id desc
limit 50;
```

Viewing execution alongside buffer info:

```sql
explain (analyze, buffers)
select c.id, c.title, c.created_at
from courses c
where c.tenant_id = 42
  and c.status = 'PUBLISHED'
  and c.category = 'spring'
order by c.created_at desc, c.id desc
limit 50;
```

| Option | Key information |
| --- | --- |
| EXPLAIN | Planner's plan and estimates |
| ANALYZE | Runs the query, adding actual measurements |
| BUFFERS | Related buffer/I/O activity |
| FORMAT JSON | Structured data format for analysis tools |

ANALYZE here **actually executes the statement**. This is especially important when analyzing UPDATE/DELETE or SELECTs with side effects. Examples throughout this lesson are ordinary read SELECTs; for write operations, pick a suitable environment and transaction control.

Execution time at the database is not the entire endpoint time: connection wait, data transfer, entity construction, mapping, and serialization sit in other parts. [PostgreSQL EXPLAIN](https://www.postgresql.org/docs/17/sql-explain.html).

## 3. Reading the plan tree along data flow

A structure you might encounter before a matching index exists:

```text
Limit
  -> Sort
       Sort Key: created_at DESC, id DESC
       -> Seq Scan on courses
            Filter: tenant/status/category
```

This is an **abbreviated illustrative diagram**, not an actual benchmark output.

How to read it:

1. Scan produces matching rows.
2. Sort receives those rows to determine order.
3. Limit takes only the requested number of elements.

Limit 50 does not mean the scan reads only 50 rows. If it must filter and sort a large set first, the database can still do substantial work to figure out which 50 rows come first.

When an index supports the right order, another structure can be:

```text
Limit
  -> Index Scan using idx_courses_catalog
       Index Cond: tenant/status/category
```

This structure has an opportunity to fetch the first rows directly in index order. Yet you must inspect the actual plan, row counts, and buffers to know whether that benefit is achieved.

Do not add up the time/cost of all nodes as independent terms: a parent node normally already includes the work of its child nodes. With parallel plans or nodes executed multiple times, conversions must also account for workers and loops.

## 4. Metric fields to read first

A PostgreSQL plan node typically has an estimated section and an actual section.

| Field | How to read it |
| --- | --- |
| `cost=startup..total` | Estimated cost in planner units |
| `rows` in the cost section | Estimated output rows of the node |
| `width` | Estimated row width |
| `actual time` | Actual time at the node, in ms |
| `actual rows` | Actual output rows |
| `loops` | Number of times the node executed |
| `Rows Removed by Filter` | Rows discarded after the filter step |
| `Buffers` | Buffer access info by type |

Cost is not milliseconds. Do not compare `cost=1000` with actual time 10 ms and conclude the planner was "off by 100x."

For nodes executed multiple times, actual rows/time are typically reported as per-loop averages. For example, an inner scan returning an average of 3 rows across 10,000 loops can produce a total output of roughly 30,000 rows, not just 3.

Differences between estimated rows and actual rows must be read in context: a node beneath Limit may stop early, so not every discrepancy is an estimation error. [PostgreSQL: Using EXPLAIN](https://www.postgresql.org/docs/17/using-explain.html).

## 5. Recognizing common nodes

| Node | General meaning | What to ask |
| --- | --- | --- |
| Seq Scan | Reads table sequentially | Does it need most of the table or is it filtering out very few rows? |
| Index Scan | Uses index then reads table rows | Are there many heap accesses? |
| Index Only Scan | Can satisfy data from the index | Are Heap Fetches still high? |
| Bitmap Index/Heap Scan | Collects positions then reads heap | How much did it filter and is a sort still needed? |
| Sort | Sorts input | How large is the input, does it spill to disk? |
| Nested Loop | For each outer row, runs inner side | How many times does the inner node run? |
| Hash Join | Builds/probes a hash table | What are memory, batch count, and data volume? |
| Merge Join | Joins along matching order | Needs sorting both sides or supported by indexes? |

No single join type is always best. Nested Loop can be very efficient when the outer set is small and the inner lookup is cheap. That same node can be expensive if the outer set is many times larger than estimated.

Seq Scan can also be a sensible choice on small tables or queries needing most rows. The goal is reducing work appropriate to the query, not forcing every plan to say Index.

## 6. A practice schema sufficient for analysis

In a fresh test database:

```sql
create table courses (
    id bigint generated by default as identity primary key,
    tenant_id bigint not null,
    status varchar(20) not null,
    category varchar(50) not null,
    title varchar(200) not null,
    created_at timestamptz not null,
    description text
);
```

You can generate PostgreSQL sample data:

```sql
insert into courses (
    tenant_id,
    status,
    category,
    title,
    created_at,
    description
)
select
    1 + ((g - 1) % 100),
    case
        when (((g - 1) / 100) % 10) < 8
            then 'PUBLISHED'
        else 'DRAFT'
    end,
    case (((g - 1) / 1000) % 3)
        when 0 then 'spring'
        when 1 then 'java'
        else 'database'
    end,
    'Khóa học ' || g,
    timestamptz '2025-01-01 00:00:00+00'
        + g * interval '1 minute',
    repeat('Nội dung minh họa. ', 10)
from generate_series(1, 200000) as s(g);

analyze courses;
```

This data serves only for practice and does not fully represent production distributions. Real environments may have disproportionately large tenants, rare categories, recent time ranges accessed heavily, or highly skewed status distributions.

Before adding a new index, inspect existing indexes:

```sql
select indexname, indexdef
from pg_indexes
where schemaname = 'public'
  and tablename = 'courses';
```

The primary key already has its own index, yet the ID index does not automatically serve every tenant/status/category/order combination well.

## 7. Designing a composite index from a concrete query

For the catalog query in section 1, a B-tree candidate:

```sql
create index idx_courses_catalog
on courses (
    tenant_id,
    status,
    category,
    created_at desc,
    id desc
);
```

Reasoning:

| Query part | Role in the index candidate |
| --- | --- |
| `tenant_id = ...` | Fixes the tenant range |
| `status = ...` | Fixes the status |
| `category = ...` | Fixes the category |
| `order by created_at desc, id desc` | Ordering within the index slice with leading keys fixed |
| `limit 50` | Opportunity to stop early once enough results are found |

This is a candidate for that exact query, not a mandatory index for every application with a courses table.

In a multi-column B-tree, equality conditions on leading columns play an important role in narrowing the index slice scanned. Range conditions on the next column and trailing conditions have different impacts. [PostgreSQL Multicolumn Indexes](https://www.postgresql.org/docs/17/indexes-multicolumn.html).

Do not mechanically apply "most selective column always goes first." For a query fixing all three leading columns with equality, you must also consider which prefixes other queries use and what ordering is required.

## 8. Why single-column indexes are not necessarily equivalent

Three separate indexes on tenant_id, status, and category can be combined by the planner in some cases. Yet they do not automatically provide `created_at, id` ordering like the composite index serving this query.

A bitmap plan can filter well and still need to sort.

Conversely, creating very wide composite indexes for every combination is also unreasonable. Indexes consume space and write-maintenance work; a compact set of single/composite indexes may serve more queries overall.

Compare candidates against the workload and plans, rather than treating multi-column indexes as always better than single-column indexes or vice versa.

## 9. Equality, range, and ORDER BY must be evaluated together

Suppose the query includes category:

```sql
where tenant_id = 42
  and status = 'PUBLISHED'
  and category = 'spring'
order by created_at desc, id desc
```

The candidate in section 7 fits structurally.

Yet another query omits category:

```sql
where tenant_id = 42
  and status = 'PUBLISHED'
order by created_at desc, id desc
```

In the old index, category precedes created_at. Rows are still grouped by category; there is not automatically a single stream ordered by created_at across all categories.

Another candidate for the query without category could be:

```sql
create index idx_courses_tenant_status_latest
on courses (
    tenant_id,
    status,
    created_at desc,
    id desc
);
```

Do not create both just because you can. Know which query is critical, its frequency, and the extra write cost.

B-trees can scan forward or backward; ASC/DESC directions and null ordering must match ORDER BY, especially when multiple column directions are mixed. [Indexes and ORDER BY](https://www.postgresql.org/docs/17/indexes-ordering.html).

## 10. Range and deep pagination

Deep offset:

```sql
select id, title, created_at
from courses
where tenant_id = 42
  and status = 'PUBLISHED'
  and category = 'spring'
order by created_at desc, id desc
offset 10000
limit 50;
```

Even with an index supporting filtering/ordering, the database may still have to walk past many entries before the slice to return.

If the use case only needs "read next after the last item," keyset pagination is an option:

```sql
select id, title, created_at
from courses
where tenant_id = 42
  and status = 'PUBLISHED'
  and category = 'spring'
  and (created_at, id) < (:lastCreatedAt, :lastId)
order by created_at desc, id desc
limit 50;
```

This is PostgreSQL SQL row-value comparison; do not copy the syntax verbatim into JPQL without verifying support.

An index matching filters and order helps the query locate the next range. However, keyset pagination changes the navigation contract: it does not naturally support jumping to an arbitrary page number.

If data changes between requests, define list-consistency requirements. Having an index does not automatically create a snapshot across multiple transactions.

## 11. Covering indexes and Index Only Scan

The query needs only id, title, and created_at. The base index already has the filter/order keys yet does not contain title.

An alternative candidate could be:

```sql
create index idx_courses_catalog_cover
on courses (
    tenant_id,
    status,
    category,
    created_at desc,
    id desc
)
include (title);
```

`title` is payload, not a navigation or sort key. INCLUDE can create an opportunity to satisfy needed data from the index.

Yet Index Only Scan does not mean zero heap access ever. PostgreSQL still must check MVCC visibility; the visibility map determines in many cases whether heap fetches can be avoided. Look at `Heap Fetches` in the plan.

The wider the included columns, the larger the index and the higher the write cost. Never INCLUDE a long description just to force a covering index for a full-entity SELECT. [Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/17/indexes-index-only-scans.html).

Projections/DTOs in Spring Data JPA can help queries select only required columns. However, mapping an entity to a DTO after already loading the full entity does not make the initial SQL narrower.

## 12. Partial indexes for an important subset of data

If a group of queries always searches for published courses, you can evaluate:

```sql
create index idx_courses_published_catalog
on courses (
    tenant_id,
    category,
    created_at desc,
    id desc
)
where status = 'PUBLISHED';
```

Status becomes the index predicate and thus does not need to stay as a search key in this example.

Partial indexes help when the indexed subset and workload make it genuinely smaller/more useful than a full-table candidate. If most rows are already PUBLISHED, the size benefit may be smaller than expected.

The planner must prove the query condition implies the partial index predicate at planning time. How predicates are expressed and parameterized affects that ability. [PostgreSQL Partial Indexes](https://www.postgresql.org/docs/17/indexes-partial.html).

Do not conclude that a test query with literal PUBLISHED proves every prepared statement from the application will use the partial index.

## 13. Prepared statements can get different plans than literal queries

Hibernate normally uses bind parameters. PostgreSQL has custom plans for specific values and generic plans reusable across many values.

An illustrative prepared statement:

```sql
prepare catalog_query(bigint, text, text) as
select id, title, created_at
from courses
where tenant_id = $1
  and status = $2
  and category = $3
order by created_at desc, id desc
limit 50;
```

Inspect via:

```sql
explain (analyze, buffers)
execute catalog_query(42, 'PUBLISHED', 'spring');
```

A generic plan does not know a status parameter is always PUBLISHED on every call, so it cannot automatically rely on a partial index restricted to that status. A custom plan has information for one specific execution; inspect the actual plan.

This does not mean parameterized queries can never use partial indexes under any circumstances. Distinguish which part of the predicate is literal, which is bound, and which plan is chosen.

PostgreSQL describes generic/custom plan selection and how EXPLAIN EXECUTE observes it. [PostgreSQL PREPARE](https://www.postgresql.org/docs/17/sql-prepare.html).

Also check bind types: a different type or cast can prevent the query from matching the index expression as you assume.

## 14. Expression indexes when queries use functions

If the actual query is:

```sql
select id, title
from courses
where lower(title) = lower(:title);
```

an ordinary B-tree index on title is not automatically equivalent to an index on lower(title).

You can evaluate:

```sql
create index idx_courses_lower_title
on courses (lower(title));
```

The expression must match the query and database semantics. For tenant-specific workloads, you may also need to evaluate combinations of tenant and expression.

Expression indexes increase computation/maintenance work on writes. They are not free indexes just because the query looks short. [Indexes on Expressions](https://www.postgresql.org/docs/17/indexes-expressional.html).

Similarly, `LIKE '%spring%'` should not be expected to be solved by a standard B-tree on title. If full-text or substring search is needed, evaluate an appropriate search mechanism rather than adding an index incompatible with the operator.

## 15. Misestimates: check statistics before forcing the planner

Suppose a node estimates 20 rows yet actually returns 10,000 rows and sits on the outer side of a Nested Loop. That discrepancy can make a join choice that looked cheap become expensive.

Possible causes:

- Data was just loaded or heavily modified.
- Value distribution is skewed.
- A few tenants are disproportionately large.
- Filter columns are correlated.
- Statistics target does not capture the distribution adequately.
- A parameterized plan poorly represents a special value.

You can refresh statistics:

```sql
analyze courses;
```

If you prove columns are correlated and combined estimates are poor, PostgreSQL offers extended statistics:

```sql
create statistics st_courses_filters
    (dependencies, mcv)
on tenant_id, status, category
from courses;

analyze courses;
```

This is a candidate for addressing an observed statistics issue, not a mandatory command for every multi-column table. Extended statistics do not create indexes and do not alter access structures. [Statistics Used by the Planner](https://www.postgresql.org/docs/17/planner-stats.html).

Never disable Seq Scan or force a plan merely to make the output look the way you want. First understand why the planner priced that option cheaper.

## 16. Joins: indexes must serve the real lookup path

Example of a learner's enrollment list:

```sql
select e.id, e.created_at, c.title
from enrollments e
join courses c on c.id = e.course_id
where e.learner_id = :learnerId
order by e.created_at desc, e.id desc
limit 50;
```

Reasonable questions:

- Can enrollments be filtered/ordered by learner_id first?
- Is looking up courses by primary key per outer row cheap?
- How many inner scan loops occur?
- Does the join multiply row counts unexpectedly?

A candidate for the enrollments side could be:

```sql
create index idx_enrollments_learner_latest
on enrollments (
    learner_id,
    created_at desc,
    id desc
);
```

This is an isolated example assuming the enrollments table has matching columns. You do not need to create a new course_id index simply because you see a join: `courses.id` is already the primary key serving the lookup side in this query. Reverse-direction queries or other operations may have different needs.

If the ORM emits many queries due to N+1, every individual query having a good plan still cannot fix an excessive call count. Inspect fetch plans/projections and SQL count per request as well.

## 17. Data queries and count queries are two separate problems

A Spring Data Page may require:

```sql
-- Đọc dữ liệu có order/limit.
select id, title, created_at
from courses
where tenant_id = :tenantId
  and status = :status
  and category = :category
order by created_at desc, id desc
limit :pageSize;
```

and a total count query:

```sql
select count(*)
from courses
where tenant_id = :tenantId
  and status = :status
  and category = :category;
```

The first query can stop after 50 rows with a well-ordered index. The count query still needs to compute the entire matching set per database mechanics.

Measure each statement separately. A slow screen may be caused by count rather than the content-returning query.

If the UI only needs to know whether more data exists, Slice or a cursor design can reduce counting needs. That is a usage-contract change, not a new index.

With joins, count must count the right business object. A fast count that counts multiplied join rows is still a wrong result.

## 18. Indexes carry costs and must be managed as schema

Every new index can affect:

- Storage space.
- INSERT/UPDATE/DELETE speed.
- WAL and I/O.
- Cache footprint.
- Vacuum and maintenance.
- Migration deployment duration.

Wide indexes or many overlapping indexes can speed up one read query while slowing write workloads. Therefore, before creating a new candidate, inspect existing indexes and prefix reuse opportunities.

In PostgreSQL, regular index creation and CREATE INDEX CONCURRENTLY have different locking/execution characteristics. For tables serving active writes, choose an operational migration approach; never copy practice commands blindly into every environment. [PostgreSQL CREATE INDEX](https://www.postgresql.org/docs/17/sql-createindex.html).

`@Index` in JPA can describe metadata, yet index-specific features like partial predicates, INCLUDE, or concurrent creation must be managed with appropriate schema tooling. Never treat adding an annotation as proof an index exists on the operational database.

## 19. Before-and-after measurement workflow

A useful measurement record:

| Item | Details to record |
| --- | --- |
| SQL and parameters | Same structure, values, and data types |
| Data | Row count, distribution, representative tenant/category |
| Schema | Indexes and statistics before/after |
| Plan | Scan, join, sort, estimated rows, actual rows, loops |
| I/O | Buffers, heap fetches, temp I/O if any |
| Database time | Planning/execution within measurement scope |
| Endpoint time | Time the caller actually waits |
| Write cost | Impact on import/update under same workload |

Run multiple times with cache/warm-up noted. Never compare one cold baseline run against one post-index warm-cache run and attribute the entire difference to the index.

Test multiple parameter sets: large and small tenants, common and rare values, first page and deep ranges. A plan good for one case is not guaranteed good for all.

EXPLAIN ANALYZE also carries observation overhead. Use it to understand execution, then verify latency with appropriate application-level measurements.

Do not treat the illustrative numbers in this document as fixed benchmark targets.

## 20. Symptoms and investigation directions

| Symptom | Investigation direction |
| --- | --- |
| Scans many rows then discards nearly all | Filter may not yet form a useful index condition |
| Has index yet still performs a large sort | Index does not serve the right order or lacks equality prefix |
| Inner scan has very high loops | Nested Loop and outer cardinality |
| Estimates off significantly | Statistics, correlation, bind values |
| Index Only Scan still has many Heap Fetches | Visibility and table update frequency |
| Literal query fast, app slow | Prepared plan, bind types, different SQL, or non-DB work |
| Content query fast yet Page slow | Count query |
| Each SQL fast yet request runs many SQLs | N+1 or looping repository call logic |
| Adding index slows writes | Index count, width, and update frequency |
| Seq Scan on small table | May be sensible; measure instead of forcing an index |

## 21. Practice exercises

1. Create the test schema/data and capture the baseline plan for the catalog query.
2. Record scans, sorts, estimated/actual rows, and buffers.
3. Try a composite index serving tenant/status/category/order.
4. Drop category from the query and explain why the old index no longer necessarily preserves global order.
5. Compare covering and partial candidates in separate variants, checking Heap Fetches and predicates.
6. Observe prepared statements with different parameter sets.
7. Measure the count query separately from the content query.
8. Create skewed data by tenant, compare estimates, and examine statistics.
9. Compare deep offset against keyset pagination under the same ordering.
10. Document both read benefits and write costs of the chosen index.

The goal is the ability to connect a symptom to work inside the plan, propose an index reasoned from the query, and re-verify with real data.
