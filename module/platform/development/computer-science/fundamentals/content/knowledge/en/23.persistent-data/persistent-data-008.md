# Indexes, Query Plans, and Read/Write Costs

A query looking up a single record in a table with millions of rows sometimes takes only a few milliseconds, yet another query can be slow even when it returns only a handful of results. The difference does not come solely from CPU or disk speed. **Index structures**, **query execution plans**, **cache reuse**, filter types, sorting, and the number of rows actually read all directly affect cost.

In return, every index is not a "free speedup": it occupies storage space, consumes cache memory, and usually must be updated when records change. A table with too many indexes may serve some read queries quickly while **writing slowly, consuming resources, and becoming hard to maintain**. To optimize properly, you must ask simultaneously: **how is the data organized, what is the user asking, how does the database intend to execute it, and how much did it actually read/write?**

This lesson belongs to the **Persistent Data** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. The module's goal is to build a computer science foundation through computational thinking, information representation, logic, algorithms, data structures, and complexity, and then connect them to how programs operate on operating systems, networks, databases, and real-world problems. The SQL examples primarily use **PostgreSQL** for a consistent frame of reference; the characteristics of SQLite, MySQL, SQL Server, NoSQL databases, or specific versions may differ.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data tables, rows, keys, storage pages, indexes, and caches**.
2. Explain why a query might choose a **sequential scan**, **index scan**, or **bitmap scan**.
3. Understand index types such as **B-tree, hash, GIN, GiST, and BRIN** and their typical scopes of application.
4. Distinguish **primary key, unique constraint, foreign key, and index**.
5. Analyze **selectivity, cardinality, and data distribution** instead of merely counting rows in a table.
6. Design composite indexes according to **filter conditions, ordering, and the queries to be supported**.
7. State the impact of **LIKE, operators, functions on columns, NULL, and data types** on index usability.
8. Explain **covering/index-only scans** and why table reads are sometimes still necessary.
9. Read the main components of an **EXPLAIN** plan and the difference between estimated cost and actual measured time.
10. Understand **join** strategies such as nested loop, hash join, and merge join.
11. Analyze the costs of **sort, group, aggregate, pagination, and N+1 queries**.
12. Distinguish **logical I/O, physical I/O, page cache, shared buffers, and data on storage drives**.
13. Understand **read amplification, write amplification, index maintenance, WAL, and MVCC** at a foundational level.
14. Explain why adding an index can make **INSERT, UPDATE, DELETE**, and maintenance work more expensive.
15. Use **EXPLAIN (ANALYZE, BUFFERS)** in a controlled way to test performance hypotheses.
16. Apply a **measure before – change – measure after** strategy with realistic data and conditions.
17. Analyze the data costs and query paths of a learning platform.
18. Propose ways to reduce load on **CPU, RAM, storage, and network** while preserving correctness and data durability.
19. Recognize cases where an index brings no benefit or where statistics cause the planner to mispredict.
20. Explain choices and trade-offs with evidence rather than a rule of thumb like "just add an index to make it fast."

## 2. Persistent Data Differs from Data in RAM

**Persistent data** is typically stored on a storage system capable of surviving program stops and restarts, such as files on SSD/HDD managed by a database management system (DBMS).

Process RAM and operating system caches may hold **active working copies** of the data, but they do not replace the full durability mechanism.

~~~mermaid
flowchart LR
    APP["Application / API"] --> DB["Database engine"]
    DB <--> CACHE["Buffer pool / shared buffers"]
    CACHE <--> DISK["Data and index files on SSD/HDD"]
    DB --> WAL["Transaction log / WAL"]
    WAL --> DISK
~~~

This is a conceptual diagram. A DBMS may also interact with the OS **page cache**, direct I/O, checkpoints, distributed storage systems, or its own mechanisms.

### 2.1. A Table Is Not Equivalent to a Python Array in RAM

A large table may consist of many pages stored on a device. The database brings the required pages into buffers when querying or updating.

### 2.2. An Index Is Also Persistent Data

An index is not merely a dictionary in RAM: it typically has its **own storage structure**, updated, logged, and recovered by the DBMS according to its corresponding mechanism.

### 2.3. An Important Difference

A lookup in a Python dictionary already in RAM generally has a very different cost context from traversing a B-tree and fetching data from an SSD across multiple buffer layers and transactions.

## 3. Table, Row, and Key Model

Example of a learning platform storing course information:

~~~sql
CREATE TABLE courses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Components:

| Component | Meaning |
| --- | --- |
| Table `courses` | Collection of course records |
| Row | A single course |
| Column `id` | Internal identifier |
| Column `slug` | Human-readable identifier, must not duplicate |
| Primary key | Uniquely identifies a row per the schema |
| Unique | Prevents certain kinds of duplicate data per DBMS rules |
| `created_at` | Creation timestamp using a timezone-aware temporal data type |

### 3.1. Primary Key Relates to Indexes

In PostgreSQL, declaring a **PRIMARY KEY** or **UNIQUE** typically creates a corresponding unique B-tree index to enforce the constraint.

This **does not mean every DBMS stores the table ordered by the primary key**. For example, PostgreSQL normally does not physically organize heap tables in primary key order.

### 3.2. A Foreign Key Does Not Imply Automatic Index Creation on the Referencing Side

PostgreSQL does not automatically create an index on a **foreign key column in the referencing table** merely because an FK constraint exists. For queries or delete/update operations on the parent table, an appropriate index on the FK can be very important.

### 3.3. Constraints Are About Correctness; Indexes Are Access Structures

A unique constraint requires **no violation of uniqueness**; an index is used by the engine to enforce or accelerate access according to its architecture. Do not treat adding a non-unique index as a replacement for a unique constraint.

## 4. How Is an SQL Query Processed?

Consider the statement:

~~~sql
SELECT id, title
FROM courses
WHERE status = 'published'
ORDER BY created_at DESC
LIMIT 20;
~~~

Conceptual stages:

1. **Parse:** parse the SQL syntax.
2. **Validate/bind:** resolve tables, columns, types, and permissions.
3. **Rewrite/transform:** apply appropriate semantic transformations.
4. **Optimize/plan:** generate or compare execution plans.
5. **Execute:** read data, filter, join, sort, and produce results.
6. **Return:** serialize output data over the database connection protocol.

~~~mermaid
flowchart TD
    SQL["SQL statement"] --> PARSE["Parser / analyzer"]
    PARSE --> OPT["Query planner / optimizer"]
    OPT --> PLAN["Execution plan"]
    PLAN --> EXEC["Executor"]
    EXEC --> IO["Buffer/cache and storage"]
    EXEC --> OUT["Result rows"]
~~~

### 4.1. SQL Describes the Result, Not Necessarily the Path

The SQL statement states **which rows are needed**, while the engine typically decides whether to scan the table, use an index, sort, or how to perform a join.

### 4.2. A Plan Is a Conditional Choice

The same SQL statement may be executed with different plans as row counts, statistics, parameters, indexes, configuration, or system state change.

### 4.3. Cost Has Multiple Components

- CPU evaluating predicates, comparing keys, hashing, and serializing.
- RAM for buffers, hash tables, and sorts.
- I/O reading uncached pages, writing logs, and temporary files.
- Transmitting results over the network.
- Waiting on locks/transactions or connection pools.

Execution time should not be treated solely as "CPU time running SQL."

## 5. Data Pages and I/O Count

DBMSs typically organize data into **pages/blocks**. PostgreSQL commonly uses 8 KiB blocks in standard builds, though the size may depend on build configuration and the DBMS.

For example, reading a single row that is not already in cache may require reading the entire **data page** containing that row.

~~~text
Page 1: [row A][row B][row C] ...
Page 2: [row D][row E] ...
Page 3: [row F][row G] ...
~~~

### 5.1. Reading One Column Does Not Necessarily Read Only That Column's Bytes

When accessing row-oriented data, the engine typically must fetch the relevant pages; accessing individual fields may include tuple overhead, metadata, and large-value storage mechanisms.

### 5.2. Page Cache Matters

If the page is already in the database buffer or the operating system cache, subsequent accesses may avoid a physical SSD read.

### 5.3. Physical I/O Differs from Logical I/O

A query may "read" many pages logically while most are served from RAM. Therefore, you must measure both **buffer hits/reads** and time, rather than directly inferring "1000 page accesses = 1000 SSD reads."

## 6. Sequential Scan: Scanning the Table

A **sequential scan** scans the table's pages/rows sequentially along the engine's access path and evaluates the predicate.

~~~sql
SELECT COUNT(*)
FROM courses
WHERE status = 'published';
~~~

If most of the table has status `published`, scanning sequentially may be reasonable.

### 6.1. Advantages of Sequential Scan

- Reads large amounts of data sequentially.
- Avoids numerous random lookups through an index and heap.
- Can be suitable when the predicate has low selectivity.
- Does not depend on having an index for every field.

### 6.2. Disadvantages

If a table has 50 million rows and only one row is needed by identifier, scanning the whole table may read far too many pages.

### 6.3. Do Not Call Seq Scan an Absolute Sign of Error

A **Seq Scan** on a table of a few dozen rows or when nearly the whole table is needed can be cheaper than going through an index. The planner is entitled to choose Seq Scan even when an index exists.

### 6.4. A Simple Big-O Model

With $N$ rows and constant evaluation cost in a simplified model, the number of rows examined may be $O(N)$. However, **actual runtime** depends on page count, cache, row width, vectorization, I/O, and parallelism.

## 7. What Is an Index?

An index is an auxiliary data structure that helps the engine **locate or access relevant rows without necessarily scanning the entire table**.

One way to visualize it:

~~~text
Table:
[id=7, slug="cs-basic", ...]
[id=8, slug="networks", ...]
[id=9, slug="os-intro", ...]

Index on slug (illustrative):
"cs-basic" -> relevant row location
"networks" -> relevant row location
"os-intro" -> relevant row location
~~~

### 7.1. An Index Is an Access Path, Not Always a Sufficient Copy of the Whole Table

An index can store keys, pointers to row locations, and additional data. If a query needs columns not present in the index, the engine may have to fetch additional data from the heap/table.

### 7.2. Fundamental Trade-offs

- **Reads:** faster lookup for certain queries.
- **Writes:** must maintain the structure when data changes.
- **Storage:** adds extra data and metadata.
- **Buffers:** the index competes for RAM with other data pages.
- **Operations:** rebuild/reindex, statistics, monitoring, and backups may be affected.

### 7.3. There Is No Index "for Every Query"

An index on `slug` does not automatically optimize filtering by `category`, `ORDER BY created_at`, or full-text search queries.

## 8. B-tree: A Common Index Structure

A **B-tree** is a family of balanced search trees using nodes that hold multiple keys and branches, well suited to page-based storage.

~~~text
                    [M]
                 /        \
            [C, G]        [T, X]
          /   |   \      /   |   \
        ...  ...  ...  ...  ...  ...
~~~

This is a conceptual diagram, not a representation of PostgreSQL's page format.

### 8.1. Why Do Nodes Have Many Keys?

A single page can hold many keys and references, so only a small number of tree levels is needed to locate data in a very large collection. This reduces the number of page accesses along the tree height.

### 8.2. Commonly Supported Operations

B-trees suit many types of conditions:

- Equality: **id = 42**.
- Range comparisons: **created_at >= timestamp**.
- Prefix lookup on a composite key.
- Supporting certain `ORDER BY` clauses aligned with index order.
- Finding min/max or limiting the top few rows depending on design.

### 8.3. Big-O Cost Is Only a Model

With $N$ keys and height $h$, searching in a B-tree typically has tree depth $O(\log N)$. Actual time, however, also depends on pages touched, cache, matching row count, and whether table access is required.

### 8.4. An Index Does More Than Just Locate Keys

A query returning 500,000 rows still has to transfer or process many rows even if the starting point is located quickly via a B-tree.

## 9. Index Scan and Heap Fetch

Example:

~~~sql
CREATE INDEX courses_created_at_idx
ON courses (created_at);
~~~

Query:

~~~sql
SELECT id, title
FROM courses
WHERE created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00';
~~~

The planner may consider an **Index Scan** if only a small fraction of the table matches.

~~~text
B-tree index
  -> find matching created_at range
  -> obtain row reference info
  -> visit heap pages if id, title, or visibility checks are needed
  -> return results
~~~

### 9.1. Why Might an Index Scan Read Many Places?

If matching rows are scattered across many heap pages, the engine may have to perform many page accesses with poor locality.

### 9.2. High or Low Selectivity?

If a predicate retrieves only **10 rows out of 10 million**, an index is usually beneficial. If it retrieves **9 million out of 10 million**, a sequential scan can be cheaper.

This is a **qualitative principle**, not a fixed threshold such as "use an index only below 10%."

### 9.3. Heap Tuples and MVCC

PostgreSQL often needs to determine whether a row version is **visible** to the query's snapshot. Some access paths may need to inspect heap pages for visibility even when the index already found the key.

## 10. Bitmap Index Scan and Bitmap Heap Scan

For moderate result sizes or multiple conditions, PostgreSQL may choose a **Bitmap Index Scan → Bitmap Heap Scan** path.

Example:

~~~sql
SELECT id, title
FROM courses
WHERE category = 'development'
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00';
~~~

A plan might:

1. Use indexes to locate matching row positions.
2. Build a bitmap of relevant pages/positions.
3. Read heap pages in a better-grouped order.
4. Check predicates and visibility to return rows.

### 10.1. What Does a Bitmap Help With?

Instead of visiting the heap in the order of scattered index entries, the engine can **group the pages to read** and reduce some random I/O.

### 10.2. BitmapAnd and BitmapOr

PostgreSQL can combine results from multiple indexes via bitmap operations for suitable `AND`/`OR` conditions.

### 10.3. Do Not Assume Bitmap Is Always Faster

Bitmaps incur bitmap construction cost, memory usage, and heap reads; a direct index scan or seq scan can be better depending on row counts and conditions.

## 11. Selectivity and Cardinality

**Cardinality** typically refers to the number of elements/rows or the number of distinct values in a dataset, depending on context.

**Selectivity** describes the proportion of rows satisfying a condition. One model:

\[
s=\frac{\text{number of rows matching the condition}}{\text{total number of rows}}.
\]

For a table with 1,000,000 rows:

- `id = 42` returns one row → \(s \approx 10^{-6}\).
- `status = 'published'` returns 850,000 rows → \(s = 0.85\).

### 11.1. Why Does This Affect the Planner?

The optimizer needs to estimate **output row counts** to compare the costs of index scans, seq scans, joins, or sorts.

### 11.2. Skewed Distributions

Suppose 95% of records have status `published` and 5% `draft`. Assuming "two values so 50% each" would be severely wrong.

### 11.3. NULLs and Distinct Values

The number of `NULL`s, number of distinct values, and frequencies of common values affect the planner's ability to estimate.

### 11.4. Selectivity Does Not Decide Everything

A query retrieving 1% of rows that must fetch large scattered columns can still be more expensive than expected. Conversely, a query scanning many index entries without needing the heap can be cheap.

## 12. Optimizer Statistics

The planner typically uses statistical information about the data to predict row counts and costs.

In PostgreSQL:

~~~sql
ANALYZE courses;
~~~

This command updates planner statistics via the appropriate mechanism. In practice, PostgreSQL also has **autovacuum/analyze** and automatic statistics mechanisms.

### 12.1. What Might Statistics Contain?

Depending on DBMS and column type:

- Estimated row count.
- Number of distinct values.
- Fraction of `NULL`s.
- Frequencies of most common values.
- Distribution/histogram of values.
- Correlation between column order and physical storage order.

### 12.2. Why Can the Planner Choose Poorly?

- The table grew rapidly and statistics have not been updated yet.
- Data distribution is skewed.
- Two columns are strongly correlated, yet the planner assumes independence.
- Query parameters change selectivity.
- Some predicates/functions are hard to estimate.

### 12.3. Extended Statistics

PostgreSQL supports **extended statistics** across groups of columns in certain cases, helping the planner estimate better when columns are related.

Example:

~~~sql
CREATE STATISTICS courses_category_status_stats
ON category, status
FROM courses;

ANALYZE courses;
~~~

This illustrates the capability. Benefits depend on queries, statistic types, and PostgreSQL version.

### 12.4. Do Not Just Create an Index and Forget It

If row estimates are far off, inspect statistics and query shape before adding indexes.

## 13. Single-Column Indexes

A simple index:

~~~sql
CREATE INDEX courses_status_idx
ON courses (status);
~~~

Query:

~~~sql
SELECT id, title
FROM courses
WHERE status = 'draft';
~~~

If `draft` is rare, the index may help.

### 13.1. When Is It of Little Benefit?

If **status='published'** accounts for nearly the entire table, the planner may not use the index on `status` because heap lookups cost more than a sequential scan.

### 13.2. Low-Cardinality Columns

A boolean or two-value status column can have low selectivity on common values. That does not mean **every index on a boolean is useless**; a partial index or specific query can still be valuable.

### 13.3. Avoid Adding Indexes by Intuition

If the application has no queries filtering by `status` or the table is tiny, the index may increase write cost without meaningful performance gains.

## 14. Composite (Multicolumn) Indexes

Suppose learners commonly browse published courses by category, newest first:

~~~sql
SELECT id, title, created_at
FROM courses
WHERE category = 'development'
  AND status = 'published'
ORDER BY created_at DESC
LIMIT 20;
~~~

A candidate index:

~~~sql
CREATE INDEX courses_feed_idx
ON courses (category, status, created_at DESC);
~~~

### 14.1. Column Order Matters

A B-tree index on **(category, status, created_at)** orders keys by `category` first, then `status`, then `created_at`.

Equality conditions on the leading columns and a range/order on the next column can typically enable an efficient index scan.

### 14.2. The Leftmost Prefix Rule Is a Basic Model

For `(A, B, C)`, conditions on **A** usually leverage the leading part of the index well; conditions only on `C` generally have a harder time exploiting a similar direct lookup path.

However, planner capabilities, **skip scan**, bitmaps, and PostgreSQL versions can complicate situations. Do not turn "leftmost prefix" into an absolute law claiming no query missing `A` can ever use the index.

### 14.3. Equality First, Range Later: A Heuristic

Typically place equality conditions first, followed by suitable range/order columns. Still, the final optimal structure depends on **query predicates, ORDER BY, data distribution, and existing indexes**.

### 14.4. There Is No Rigid Rule That "Most Selective Column Always Goes First"

If queries always have equality on both `A` and `B`, ordering also depends on other queries, `ORDER BY`, and prefix reuse. Compare actual plans.

## 15. Indexes Supporting ORDER BY and LIMIT

Query:

~~~sql
SELECT id, title, created_at
FROM courses
WHERE category = 'development'
ORDER BY created_at DESC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX courses_category_created_idx
ON courses (category, created_at DESC);
~~~

For a fixed `category`, the index can yield the top rows in descending time order without sorting all matching results.

### 15.1. LIMIT Changes the Problem

If only the top 20 rows are needed, the engine can **stop early** when an index path supplies the right order and filter condition.

### 15.2. Multi-Column ORDER BY

For deterministic results among rows with identical `created_at`, add a tie-breaker:

~~~sql
SELECT id, title, created_at
FROM courses
WHERE category = 'development'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

A candidate index:

~~~sql
CREATE INDEX courses_category_page_idx
ON courses (category, created_at DESC, id DESC);
~~~

### 15.3. An Index Does Not Eliminate Every Sort Cost

If a query uses `ORDER BY` on a different expression, lacks suitable prefix predicates, or the planner estimates scanning too many rows, a sort may still be necessary.

### 15.4. Also Watch Row Width

`LIMIT 20` where each row contains a huge JSON blob can still be expensive to read and transfer. Select only needed columns.

## 16. Indexes with Range Conditions

Example:

~~~sql
SELECT id, created_at
FROM courses
WHERE created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND created_at < TIMESTAMPTZ '2027-01-01 00:00:00+00';
~~~

A B-tree index on `created_at` can help narrow the key range to read.

### 16.1. Avoid Filtering by Unnecessarily Transforming the Column

Example:

~~~sql
SELECT id
FROM courses
WHERE EXTRACT(YEAR FROM created_at) = 2026;
~~~

This expression can prevent an ordinary index on `created_at` from being **exploited for simple range narrowing**, unless a suitable expression index exists or the planner applies an equivalent transformation.

### 16.2. Use Half-Open Intervals

Filtering as:

~~~sql
WHERE created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND created_at < TIMESTAMPTZ '2027-01-01 00:00:00+00'
~~~

represents contiguous time intervals without assuming the "last instant" of a day or second. Timestamps and timezones must match the data contract.

### 16.3. One Index Can Serve Multiple Range Bounds

Conditions with `>`, `>=`, `<`, `<=`, and `BETWEEN` generally have suitable B-tree access paths, though interval width determines the benefit.

## 17. Multicolumn Indexes with Both Equality and Range Conditions

Suppose we have an `enrollments` table:

~~~sql
CREATE TABLE enrollments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL REFERENCES courses(id),
    state TEXT NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (student_id, course_id)
);
~~~

Query:

~~~sql
SELECT course_id, enrolled_at
FROM enrollments
WHERE student_id = 123
  AND state = 'active'
  AND enrolled_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
ORDER BY enrolled_at DESC;
~~~

Candidate index:

~~~sql
CREATE INDEX enrollments_student_state_time_idx
ON enrollments (student_id, state, enrolled_at DESC);
~~~

### 17.1. Why Not Add Separate Indexes on Every Column?

Three single-column indexes might support some bitmap plans, but a composite index ordered along the exact prefix can reduce filtering/sorting work for the **target query pattern**.

### 17.2. Account for Existing Unique Indexes Too

The `UNIQUE(student_id, course_id)` constraint already creates a corresponding index. Adding another composite index must prove enough benefit to offset storage/write overhead.

### 17.3. An Index Serves a Workload, Not a Single Statement

Group frequent queries to find the fewest indexes that achieve the goal, instead of mechanically adding a new index for every individual query.

## 18. Covering Indexes, INCLUDE, and Index-Only Scans

A query:

~~~sql
SELECT id, title
FROM courses
WHERE slug = 'cs-basic';
~~~

If the index only contains `slug`, the engine may need to visit the heap to retrieve `title`.

PostgreSQL supports **INCLUDE** to store non-key columns in the index:

~~~sql
CREATE INDEX courses_slug_covering_idx
ON courses (slug) INCLUDE (id, title);
~~~

### 18.1. Key Columns vs. Included Columns

- **slug** is the B-tree lookup/ordering key.
- **id, title** are payload values available to satisfy the output projection.

### 18.2. Index-Only Scan Is Not Guaranteed on Every Run

PostgreSQL uses MVCC. Even when all required columns are in the index, the engine may still need to access the heap to verify **visibility** if page state does not yet permit skipping that step. The visibility map is an important factor.

### 18.3. INCLUDE Has Costs

Included columns enlarge the index, affecting storage, cache, and write operations. A very large text column may be unsuitable due to index tuple/page size limits and storage efficiency.

### 18.4. Avoid Useless Duplicate Indexes

In the sample schema, `slug` is already `UNIQUE` and typically has an index. Adding another index with an overlapping prefix requires consideration: you might replace or redesign the index/constraint if appropriate, **never blindly dropping a constraint-owned unique index** without handling the constraint.

## 19. Partial Indexes: Indexing Only the Necessary Subset of Data

If most enrollment records are finished, yet the application frequently searches for **currently active** enrollments, consider a **partial index**:

~~~sql
CREATE INDEX enrollments_active_student_time_idx
ON enrollments (student_id, enrolled_at DESC)
WHERE state = 'active';
~~~

This index contains only rows satisfying **state = 'active'** per DBMS mechanics.

### 19.1. Benefits

- Can be smaller than a full-table index.
- The hot key set for target queries fits more easily in RAM.
- Reduces some maintenance cost for rows outside the predicate.

### 19.2. Queries Must Match the Predicate

~~~sql
SELECT id, course_id
FROM enrollments
WHERE student_id = 123
  AND state = 'active'
ORDER BY enrolled_at DESC;
~~~

The planner can use the partial index if it deduces that the query satisfies the index condition. A query omitting `state = 'active'` may not be fully served by this index.

### 19.3. Parameterization and Inference

With a prepared statement containing **state = $1**, the planner may be unable to prove the partial index predicate holds in some **generic plans**. Measure with actual planning behavior and parameters.

### 19.4. State Transition Risks

When a record changes from `active` to `completed`, index entries may need updating. Partial indexes are not free for `UPDATE`s that move rows into or out of the predicate.

## 20. Expression Indexes and Function-Based Predicates

A case-insensitive user lookup might use:

~~~sql
SELECT id
FROM users
WHERE lower(email) = lower('Student@Example.com');
~~~

For a `users` table with an `email` column, a suitable **expression index** in PostgreSQL might be:

~~~sql
CREATE INDEX users_lower_email_idx
ON users (lower(email));
~~~

### 20.1. Why Might a Regular Index Not Suffice?

A regular index on **email** is ordered by the original email value. A query predicate on **lower(email)** uses a different expression; the optimizer does not automatically treat it as equivalent to a simple range on `email`.

### 20.2. Expression Indexes Store the Expression Result

The engine maintains the expression result in the index per DBMS rules; when source column data changes, evaluation and maintenance costs can also rise.

### 20.3. Requirements on Expressions

PostgreSQL imposes requirements on functions used in index expressions/predicates, such as being **immutable** where applicable. You cannot arbitrarily place functions that depend on current time or external state into an index.

### 20.4. Consider Data Normalization

For emails, usernames, or identifiers, define exact case-folding/collation semantics and uniqueness policies. **`lower()` does not by itself solve every Unicode, internationalization, or email validation rule**.

## 21. LIKE, Prefixes, and Full-Text Search

Not every string search shares the same access structure.

~~~sql
-- Prefix query:
SELECT id FROM courses WHERE title LIKE 'Data%';

-- Substring query at any position:
SELECT id FROM courses WHERE title LIKE '%Data%';
~~~

### 21.1. Prefixes Can Leverage B-trees Under Suitable Conditions

With appropriate collation and operator class configuration, a query like **'Data%'** can use a suitable range/index.

In PostgreSQL, depending on collation and requirements, you might consider an operator class such as **text_pattern_ops**:

~~~sql
CREATE INDEX courses_title_pattern_idx
ON courses (title text_pattern_ops);
~~~

### 21.2. Leading Wildcards Usually Cannot Use B-trees as Ranges

A query **`LIKE '%Data%'`** specifies no fixed prefix for a standard B-tree range search.

### 21.3. Substring or Fuzzy Search

PostgreSQL has the **pg_trgm** extension, commonly used with GIN/GiST for pattern matching or string similarity under appropriate conditions.

Illustrative example (will not run automatically unless permitted by an administrator):

~~~sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX courses_title_trgm_idx
ON courses USING GIN (title gin_trgm_ops);
~~~

### 21.4. Full-Text Search Has Its Own Semantics

Word matching, stemming, and language rules may require **tsvector/tsquery** or a dedicated search engine. B-tree, trigram, and full-text indexes **do not perform the same kind of matching**, so they are not mechanical drop-in replacements for one another.

## 22. Other Index Types and Access Goals

PostgreSQL supports multiple **index access methods**, each with distinct strengths and limitations.

| Type | Strengths / Concept | Common Examples |
| --- | --- | --- |
| **B-tree** | Equality, range, ordering comparisons | IDs, timestamps, codes |
| **Hash** | Hash-based equality lookup | Certain specialized equality workloads |
| **GIN** | Inverted index for multiple keys per item | Arrays, `jsonb`, full-text |
| **GiST** | Index framework for specialized predicates | Spatial, ranges, similarity |
| **SP-GiST** | Space-partitioned / trie structures per operator class | Certain suited data distributions |
| **BRIN** | Summarizes physical page ranges | Large time-correlated tables |
| **Bloom extension** | Probabilistic extension index | Certain multi-column combinations, with false positives |

### 22.1. Do Not Look Only at the Index Type Name

Whether an index type supports a given operator depends on the **operator class**, data type, and system version.

### 22.2. GIN for JSON/Arrays

~~~sql
CREATE TABLE lesson_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload JSONB NOT NULL
);

CREATE INDEX lesson_events_payload_gin_idx
ON lesson_events USING GIN (payload);
~~~

This index can help queries using appropriate **`jsonb` operators**. Do not assume every JSON comparison or every nested key access uses the index in the same way.

### 22.3. Hash Indexes Are Not Automatically Superior to B-trees for Equality

B-trees also support equality efficiently and are generally more versatile for ranges/ordering. Benchmark before choosing a hash index merely because a query uses `=`.

## 23. BRIN: Small Indexes for Large Position-Correlated Data

Suppose an append-only event table stores records over time, so older rows sit near rows with similar timestamps.

~~~sql
CREATE TABLE access_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL
);
~~~

A candidate index:

~~~sql
CREATE INDEX access_events_time_brin_idx
ON access_events USING BRIN (occurred_at);
~~~

### 23.1. How to Think About BRIN

Instead of storing a detailed entry per row like a typical B-tree, BRIN stores **summary metadata for ranges of blocks**, such as min/max according to the operator class.

### 23.2. When Is It Useful?

- Very large tables.
- Physical storage order correlates well with the filter column.
- Queries search sufficiently narrow time intervals.
- You want a small index and relatively low update overhead per BRIN's characteristics.

### 23.3. Why Might Many Pages Still Be Read?

BRIN is **lossy** in the sense that selected block ranges may still contain rows failing the predicate; the executor must read and recheck data.

### 23.4. When Data Is Randomly Scattered

If timestamps are nearly random across all blocks, min/max summaries can be very wide, so BRIN eliminates few pages. A B-tree may be more suitable.

## 24. Hash, B-tree, and LSM-tree at the Storage Design Level

Not all databases use the same structures for all read/write operations.

### 24.1. B-tree

Balanced tree storing ordered keys, supporting range queries and ordered access.

### 24.2. Hash-Based Access

Equality key lookup via hashing, useful in specific contexts but does not natively support **ordered range scans** like a B-tree.

### 24.3. LSM-tree

**Log-Structured Merge-tree (LSM-tree)** is a design family commonly used in some key-value/NoSQL systems. New writes may be absorbed into an in-memory structure/log and later **flushed and compacted** into runs on storage.

~~~text
Write -> Memtable / write log
            |
            v
        Flush to disk
            |
            v
        SSTable runs
            |
            v
         Compaction
~~~

### 24.4. LSM Trade-offs

- Can absorb sequential writes well for certain workloads.
- Reads may need to check multiple levels/runs or filters.
- **Compaction** causes write amplification and consumes background I/O.
- Deletes typically require tombstones and affect space reclamation.

### 24.5. Do Not Assume Every DBMS Uses LSM

Traditional PostgreSQL uses heap tables and index types like B-tree. RocksDB is a well-known LSM engine example. Do not describe LSM compaction as how PostgreSQL automatically maintains every B-tree index.

## 25. Query Plan: A Tree of Operators

An execution plan is typically a **tree or graph of operators**, including scans, filters, joins, sorts, aggregates, and limits.

Example query:

~~~sql
SELECT id, title
FROM courses
WHERE category = 'development'
ORDER BY created_at DESC
LIMIT 20;
~~~

A conceptual plan might be:

~~~text
Limit (20)
  -> Index Scan using courses_category_created_idx
       Index Cond: category = 'development'
       Output: id, title
~~~

Or:

~~~text
Limit (20)
  -> Sort (created_at DESC)
       -> Seq Scan on courses
            Filter: category = 'development'
~~~

### 25.1. A Plan Is Not SQL Executed Line by Line in Text Order

The executor can **push filters down**, combine operators, and use other physical algorithms chosen by optimization.

### 25.2. A Plan Can Require Large Memory

Sorts or hash joins can consume significant memory; if limits are exceeded, temporary disk files may be created.

### 25.3. A Good Plan Depends on the True Objective

A plan optimizing **time-to-first-row** may differ from one optimizing **total runtime** for the entire result. `LIMIT` and how clients consume rows affect the choice.

## 26. EXPLAIN: Viewing What the Planner Intends to Do

In PostgreSQL:

~~~sql
EXPLAIN
SELECT id, title
FROM courses
WHERE slug = 'cs-basic';
~~~

Output might include:

~~~text
Index Scan using courses_slug_key on courses
  Index Cond: (slug = 'cs-basic'::text)
~~~

This is an **illustrative output format**, not a guaranteed result for a specific database. The planner may choose differently if the table is tiny, costs differ, or data differs.

### 26.1. EXPLAIN Usually Does Not Execute the Query to Measure Results

Plain **EXPLAIN** shows the **projected plan along with costs/estimates**; it does not run the query itself like **EXPLAIN ANALYZE**.

### 26.2. Estimated Cost Is Not Milliseconds

The numbers **cost=startup..total** in `EXPLAIN` are relative planner cost units based on parameter models and statistics, **not wall-clock milliseconds**.

### 26.3. Estimated Rows

**rows=N** in a plan is typically the output row count estimated by the planner for that node. If badly wrong, downstream operators may be poorly chosen.

### 26.4. Estimated Width

**width** is the predicted average output row size in bytes in the planner model. It affects sort, hash, and inter-node data transfer costs.

## 27. EXPLAIN ANALYZE: Measuring Execution

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, title
FROM courses
WHERE slug = 'cs-basic';
~~~

When `ANALYZE` is enabled, PostgreSQL **actually executes the statement** to gather measurements.

Common fields:

- **actual time:** observed time at the node per plan format.
- **actual rows:** actual rows per execution of the node.
- **loops:** number of times the node was executed.
- **Buffers: shared hit/read/dirtied/written:** block/cache access statistics as defined by PostgreSQL.
- **Planning Time** and **Execution Time**: planning and execution durations reported by the measurement facility.

### 27.1. Crucial Warning for Write Statements

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
DELETE FROM enrollments WHERE state = 'cancelled';
~~~

The command above **can actually DELETE data**. Never run `EXPLAIN ANALYZE` on write statements in production without knowing the effects.

If controlled analysis is needed, you can wrap suitable experiments in a transaction and `ROLLBACK`, though **external side effects, sequence increments, triggers calling external services, locks, and I/O costs** are not necessarily rolled back completely.

### 27.2. Why Must `actual rows` Be Considered Alongside `loops`?

An inner node of a nested loop may execute hundreds of times. **actual rows** is typically presented as the average rows **per iteration of the node** in PostgreSQL's format; you must factor in **loops** before inferring total rows.

### 27.3. Measurement Itself Has Overhead

`EXPLAIN ANALYZE` adds instrumentation, so execution time can differ from normal application timing. Combine it with end-to-end benchmarks when making decisions.

## 28. Reading an EXPLAIN Plan: Estimated vs. Actual

Simulated example:

~~~text
Nested Loop  (cost=0.50..250.00 rows=20 width=32)
             (actual time=0.030..35.000 rows=2000 loops=1)
  -> Seq Scan on courses (cost=0.00..20.00 rows=20)
                           (actual rows=2000 loops=1)
  -> Index Scan on enrollments (...)
                           (actual rows=1 loops=2000)
~~~

### 28.1. Discrepancies to Watch

The first node estimated 20 rows but actually returned 2000 rows—an error of nearly **100x**. A join algorithm chosen assuming a small output may perform poorly when row counts are larger than expected.

### 28.2. Find the Earliest Source of Misestimation

Look at where **estimated rows** and **actual rows** begin diverging sharply in the lower nodes of the plan. You may need to:

- Run `ANALYZE`.
- Check predicates and data distributions.
- Check correlation between columns.
- Check parameter types and generic plans.
- Inspect statistics targets or extended statistics where warranted.

### 28.3. Do Not Focus Only on the Node with the Largest `actual time`

A node may be called **many times**; cumulative cost across many small iterations can be a major factor. Also, parent and child node timings are nested, so you cannot arbitrarily add all timings together.

### 28.4. Buffer Metrics Also Need Context

**shared hit** means a hit in PostgreSQL's shared buffers, not a CPU cache hit. **shared read** may be served from the OS page cache rather than confirming a physical SSD read.

## 29. Nested Loop Join

Example:

~~~sql
SELECT e.student_id, c.title
FROM enrollments AS e
JOIN courses AS c ON c.id = e.course_id
WHERE e.student_id = 123;
~~~

**Nested Loop Join** iterates over rows from one side and looks up matching rows from the other side.

~~~text
for each enrollment of student 123:
    find course by course_id
    emit joined row
~~~

### 29.1. When Is It Good?

If the outer side has few rows and the inner side has an index on the join key, each lookup can be fast.

### 29.2. When Is It Expensive?

If the outer side has hundreds of thousands of rows and the inner side requires a large scan per iteration, total cost can be very high.

### 29.3. Assumed Complexity

In a simple model without indexes, nested loop can reach $O(NM)$ comparisons for two sets of size $N$ and $M$. With an index lookup of $O(\log M)$ in the model, cost may be closer to $O(N \log M)$ plus actual read/write costs.

### 29.4. Do Not Infer the Join Algorithm from the SQL `JOIN` Keyword Alone

The same `JOIN` syntax can be executed via nested loop, hash join, or merge join depending on the optimizer.

## 30. Hash Join

**Hash Join** typically builds a hash table from one side of the join and uses keys from the other side to probe it.

~~~text
Build:  rows A -> hash table keyed by join_key
Probe:  rows B -> look up matching join_key
Output: matched rows
~~~

### 30.1. When Is It Suitable?

Equality joins on sufficiently large row sets can benefit because they avoid traversing a B-tree for every outer row.

### 30.2. Resource Costs

- RAM for the hash table.
- CPU for hashing and comparisons.
- May spill to temporary files if data exceeds memory budget.
- Depends on key distribution and actual row counts.

### 30.3. Not Every Join Condition Uses Hash Join

Hash join suits conditions with appropriate equality/hashable operators. Predicates like **a.value < b.value** do not naturally use the same hash join mechanism.

### 30.4. The Build Side Matters

The planner tries to choose the appropriate side for building the hash table based on estimated cost/rows. Misestimates can cause memory exceedance or extra temporary I/O.

## 31. Merge Join and Ordering

**Merge Join** can be executed when two inputs are sorted on a compatible join key:

~~~text
Source A sorted by course_id
Source B sorted by course_id

Advance pointers over sorted keys
Emit matching groups
~~~

### 31.1. Advantages

When inputs are already suitably ordered, the join can proceed in a streaming fashion at reasonable cost.

### 31.2. When Is Sorting Needed?

If inputs are not already sorted, the planner may need a **Sort** before the merge join. Sort cost can outweigh the benefit.

### 31.3. Do Not Look Only at Index Names

Having an index on the join key does not automatically make Merge Join optimal; the planner must balance row counts, ordered index scan efficiency, selectivity, and other operators.

### 31.4. General Comparison

| Algorithm | Common Advantage | What to Watch Out For |
| --- | --- | --- |
| Nested Loop | Small outer side, fast inner lookup | Many iterations under misestimation |
| Hash Join | Equality join on large sets | RAM and disk spill |
| Merge Join | Inputs already/naturally sorted on key | Sort cost and duplicate-key group size |

## 32. Sort, LIMIT, and `work_mem`

If a query must `ORDER BY` without an index supplying the needed order, the engine may create a **Sort** node.

~~~sql
SELECT id, title
FROM courses
ORDER BY created_at DESC
LIMIT 20;
~~~

### 32.1. Full Sort vs. Top-N

With a small `LIMIT`, the planner/executor may use a **top-N heapsort** strategy or similar technique so it does not have to fully sort all rows.

### 32.2. Complexity Model

- General comparison sort typically costs $O(N \log N)$.
- Keeping the top $k$ in a heap can be $O(N \log k)$ under an appropriate model.
- An already-ordered index scan can reduce sorting work.

Still, **actual results depend on data reads, predicates, row width, and buffers**.

### 32.3. `work_mem` in PostgreSQL

**work_mem** is typically a base budget per sort/hash operation, not the maximum total RAM for an entire connection session. One query can have **multiple nodes** allocating memory, and many queries can run concurrently.

Raising `work_mem` carelessly on a server with many connections can cause **RAM pressure / OOM**.

### 32.4. External Sort

When data exceeds allocated memory, sorting may use temporary disk files; `EXPLAIN` can show the sort method and disk usage.

## 33. GROUP BY and Aggregates

Example counting enrollments per course:

~~~sql
SELECT course_id, COUNT(*)
FROM enrollments
WHERE state = 'active'
GROUP BY course_id;
~~~

A DBMS may use:

- **HashAggregate** to maintain groups via a hash table.
- **GroupAggregate** on suitably pre-sorted input.
- Partial/final aggregate steps when parallel execution applies.

### 33.1. Cost Depends on Group Count

If there are very few distinct `course_id` values, the group hash table can be small. If almost every row belongs to a different group, required memory can be large.

### 33.2. Indexes Do Not Replace Every Count

An index on `(state, course_id)` can help in some situations, yet it does not automatically turn `COUNT(*)` over massive datasets into $O(1)$ across arbitrary transaction snapshots.

### 33.3. Materialized Summaries

For dashboards repeatedly requesting the same aggregates, consider:

- Controlled summary tables.
- Materialized views and refresh policies.
- Caching with suitable TTL and invalidation.

The trade-offs are **metric freshness, write cost, and synchronization complexity**.

## 34. Pagination: OFFSET vs. Keyset

List APIs often use:

~~~sql
SELECT id, title, created_at
FROM courses
WHERE status = 'published'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 100000;
~~~

### 34.1. Why Can Large OFFSET Be Slow?

To return a deep page, the engine typically must inspect/discard many preceding rows before taking 20 rows, even when an index supplies the ordering.

### 34.2. Keyset Pagination

If the client holds the last key of the previous page \((t, id)\):

~~~sql
SELECT id, title, created_at
FROM courses
WHERE status = 'published'
  AND (created_at, id) < (
      TIMESTAMPTZ '2026-10-01 12:00:00+00',
      3000
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

A candidate index:

~~~sql
CREATE INDEX courses_published_keyset_idx
ON courses (created_at DESC, id DESC)
WHERE status = 'published';
~~~

### 34.3. Correctness Conditions

- The order must be **stable and deterministic**; `id` acts as a tie-breaker.
- The cursor must store the same set of fields defining the sort order.
- Queries must keep filters and collations consistent.
- Concurrent data changes can still affect subsequent pages; keyset pagination does not by itself create a multi-request snapshot.

### 34.4. Do Not Trust Unvalidated Client-Modified Cursors

A cursor is user input. Validate types, versions, permissions, and signatures if it carries tamper-sensitive state.

## 35. N+1 Queries: Application-Layer Costs

An endpoint fetches 100 courses and then queries enrollment counts separately for each course:

~~~text
1 query: fetch 100 courses
100 queries: fetch enrollment count for each course
= 101 database requests
~~~

### 35.1. Why Is It Expensive?

Even if every query has a good index, **round-trips**, parse/plan overhead, and connection pool pressure accumulate.

### 35.2. Batching with GROUP BY

An SQL form:

~~~sql
SELECT course_id, COUNT(*) AS active_count
FROM enrollments
WHERE state = 'active'
  AND course_id = ANY($1::bigint[])
GROUP BY course_id;
~~~

In PostgreSQL, **$1** is an array parameter passed via the driver API; prepare typed parameters properly rather than concatenating SQL strings.

### 35.3. Combining in the Application

Fetch the list of course IDs, run one aggregate query, and merge results using a dictionary. This connects **hash map data structures** directly to reducing network/DB overhead.

### 35.4. One Giant Query Is Not Always Better

A huge SQL query joining many relations can create large Cartesian intermediates or many duplicate rows. Compare **actual rows transferred, plans, latency, and complexity**.

## 36. Read Amplification: Reading More Data Than Needed

**Read amplification** occurs when a system must read or process far more data than the useful information ultimately requested by the query, under a specific measurement.

For example, wanting 20 course IDs yet forcing the query to:

- Scan millions of rows.
- Read entire large description columns.
- Sort a wide intermediate set.
- Return 20 rows.

### 36.1. Common Causes

- Missing suitable indexes.
- Low-selectivity indexes.
- `SELECT *` fetching unnecessary columns.
- Joins multiplying intermediate row counts.
- Deep `OFFSET`.
- Non-sargable predicates.
- Fragmented data or insufficient cache.

### 36.2. Reducing Read Amplification

- Filter early with appropriate predicates.
- Project only needed columns.
- Choose indexes for frequent access paths.
- Bounded pagination and streaming.
- Avoid N+1 queries.
- Review schema or summary structures.

### 36.3. Do Not Measure Only Result Bytes

A 2 KiB response can cost gigabytes of internal reads; measure **blocks accessed, rows examined, temp I/O, and time**.

## 37. Write Amplification: Writing More Than One Record

When modifying one row, the engine may have to alter multiple structures:

~~~text
UPDATE enrollment
  -> Create/update row version / data page
  -> Update several index entries
  -> Write WAL or transaction log
  -> Mark pages dirty
  -> Checkpoint / flush later
  -> Vacuum / compaction / maintenance
~~~

### 37.1. Why Can't You Count Just One Write?

One SQL `UPDATE` can generate multiple **logical writes** and storage writes under durability/MVCC policies. Final layout on SSD may look completely different from one contiguous row.

### 37.2. Indexes Increase Write Amplification

`INSERT` typically adds entries to the table and relevant indexes; `UPDATE` on indexed columns may require updating index entries; `DELETE` can leave old versions/states requiring MVCC cleanup.

### 37.3. LSM Also Has Compaction

In LSM engines, data may be rewritten across levels by compaction, adding further write amplification. This **differs from PostgreSQL's primary heap + B-tree mechanism**.

### 37.4. Do Not Assume "One UPDATE Statement = One SSD Write"

WAL, buffers, filesystems, storage devices, and transaction scheduling determine physical I/O; measure according to your DBMS and workload.

## 38. INSERT, UPDATE, DELETE, and Index Maintenance Costs

A table with 8 indexes can accelerate many read queries, but whenever data changes, the engine must determine which indexes need maintenance.

| Operation | Table Data | Indexes | Notes |
| --- | --- | --- | --- |
| **INSERT** | Add row version/page | Insert relevant entries | Check unique/constraints |
| **UPDATE indexed column** | Create/modify version per DBMS mechanics | Usually update affected indexes | Increases log/potential bloat |
| **UPDATE non-indexed column** | Update table data | May skip some index updates | Depends on HOT and engine |
| **DELETE** | Mark/expire row visibility per MVCC | Entries may require later cleanup | Related to vacuum/maintenance |
| **UPSERT** | May insert or update | Check conflicts and update matching branch | Lock/unique contention |

### 38.1. How Do Indexes Slow Down INSERT?

Each index maintains its structure and may modify pages, split nodes, emit WAL, or wait on locks/latches depending on implementation. Cost is not strictly linear in index count, but **adding indexes generally increases write work**.

### 38.2. Cost When Unindexed Columns Are Updated

In PostgreSQL, an `UPDATE` under MVCC typically creates a new row version. Even if indexed columns do not change, avoiding index updates depends on **Heap-Only Tuple (HOT)** mechanics and involved indexes.

### 38.3. Even Small Writes Can Contend

If many requests update the same row or unique key concurrently, lock contention can dominate latency. Adding indexes will not necessarily solve it.

### 38.4. Indexing Policy for Write-Heavy Tables

Prioritize **indexes supporting high-value queries/constraints**, audit duplicate indexes, and consider partial indexes, partitioning, or summary tables where justified; never drop indexes enforcing business constraints solely to speed up `INSERT`.

## 39. MVCC: Multiple Versions and Snapshots

**Multiversion Concurrency Control (MVCC)** is a family of mechanisms allowing concurrent transactions to observe data versions consistent with their snapshots and isolation levels.

In PostgreSQL, an `UPDATE` typically does not overwrite a tuple in place and immediately erase visibility of the old version. Row versions and metadata allow the engine to decide which version is **visible** to a given transaction.

~~~text
Logical row enrollment #123
  ├── Prior version: state='pending'
  └── New version:   state='active'

Transaction T1 with an older snapshot may still see the prior version.
Newer transaction T2 may see the new version.
~~~

This diagram does not imply versions remain on disk forever; the engine must reclaim versions no longer needed.

### 39.1. What Does MVCC Help With?

- Supports high concurrency for readers and writers.
- Provides snapshot semantics according to isolation level.
- Reduces writer-blocking-reader stalls compared to coarse table-wide locking.

### 39.2. MVCC Does Not Eliminate All Locks

Concurrent writes to the same row, unique constraints, DDL, and transaction operations can still block on locks or raise conflicts.

### 39.3. Old Versions Have a Cost

No-longer-needed row versions occupy space and increase scanning/reclamation work depending on the DBMS.

### 39.4. Choosing Isolation Levels

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` have different rules in PostgreSQL. **A well-indexed query does not by itself prevent lost updates or write skew**; you must use proper transactions, constraints, and isolation levels.

## 40. HOT Updates and Index Modification Costs in PostgreSQL

**HOT (Heap-Only Tuple)** is a PostgreSQL optimization allowing certain `UPDATE`s to avoid inserting new index entries when relevant conditions are met.

### 40.1. Conceptual Conditions

- Index-relevant columns do not change according to HOT rules.
- Sufficient free space exists on the heap page to store the new version.
- Other engine conditions are satisfied.

### 40.2. Why Think About HOT?

If a table has many indexes and one frequently updated column, `UPDATE` cost can differ greatly between cases where HOT applies and cases forcing index entry updates.

### 40.3. `INCLUDE` Indexes Also Affect This

An **INCLUDE** column is stored inside the index; updating it can prevent skipping index maintenance unlike a column completely outside all indexes.

### 40.4. Fillfactor

PostgreSQL supports **fillfactor** on tables/indexes via appropriate settings. Leaving free space on heap pages can improve HOT chances in some workloads, trading off storage density and layout.

### 40.5. Do Not Optimize for HOT Without Measuring

Tuning `fillfactor` affects disk footprint and read locality; observe actual HOT update rates, update frequency, index sizes, and real workloads rather than applying one setting everywhere.

## 41. VACUUM, Dead Tuples, and Bloat

In PostgreSQL, **VACUUM** handles row versions no longer needed under MVCC, making storage space reusable and updating related metadata.

### 41.1. Autovacuum

PostgreSQL runs **autovacuum** to automatically maintain tables and statistics per settings/thresholds. Do not disable autovacuum by default merely because background maintenance consumes I/O.

### 41.2. Indexes Also Need Maintenance

Heavy data churn can create index bloat or entries needing cleanup. Impact varies by index type, churn rate, and vacuum behavior.

### 41.3. A Long Transaction Can Pin Old Versions

If an open snapshot/transaction still needs to see older data, the system may be unable to reclaim associated row versions; long-running transactions can worsen bloat and operational risk.

### 41.4. VACUUM and ANALYZE Have Different Goals

- **VACUUM:** handles space reclamation/storage maintenance and related tasks.
- **ANALYZE:** updates statistics for the planner.
- **VACUUM ANALYZE:** combines both tasks in one command per rules.

### 41.5. Do Not Run `VACUUM FULL` Arbitrarily During Peak Traffic

**VACUUM FULL** rewrites tables with stronger locks and different resource requirements from normal `VACUUM`. Plan maintenance windows carefully rather than treating it as "harmless" in production.

## 42. WAL and Durability of Writes

**Write-Ahead Logging (WAL)** writes necessary recovery information to a log before corresponding data page changes per DBMS design.

~~~mermaid
flowchart TD
    TX["Transaction modifies data"] --> LOG["Generate WAL records"]
    LOG --> COMMIT["Commit / durability condition"]
    TX --> BUF["Data/index pages in RAM"]
    BUF --> FLUSH["Checkpoint / flush to storage"]
    COMMIT --> ACK["Acknowledge client per contract"]
~~~

This diagram illustrates conceptual relationships only. Exact flush order, group commit, WAL writer, checkpoints, and ACK guarantees depend on configuration and DBMS.

### 42.1. Why Does WAL Aid Recovery?

When some data pages have not yet been written to their final locations before a crash, the log can supply information to **recover committed transaction state** per the durability contract.

### 42.2. Commit Does Not Mean All Data Pages Were Flushed Immediately

A DBMS can rely on **WAL flush / group commit**, while dirty data pages are written later. This is part of performance/durability design.

### 42.3. Do Not Equate `fsync` with Backups

Even systems with WAL and `fsync` can lose data due to accidental deletion, business logic bugs, storage corruption, malware, or disasters. **Backups and restore tests** address different risks.

### 42.4. Durability Settings Involve Trade-offs

Options such as synchronous commit, replication, and storage hardware alter latency/recoverability under specific guarantees. You cannot claim **every COMMIT survives all failures** without examining configuration.

## 43. Atomicity and Transaction Cost

An enrollment business transaction might need to:

1. Check that the course still has seats.
2. Create a non-duplicate enrollment.
3. Update seat count used.
4. Write an outbox event.
5. Commit atomically.

### 43.1. Indexes Help Locate; Constraints Enforce Correctness

Indexes on relevant keys reduce rows scanned to locate a course/enrollment. However, **unique constraints** and **transactions with suitable isolation** uphold invariants across concurrent requests.

### 43.2. Do Not Check-Then-Write Outside a Transaction

~~~text
A: checks 1 seat left
B: checks 1 seat left
A: enrolls
B: enrolls
~~~

Even with a blazing-fast index scan on the check step, race conditions can oversubscribe capacity without authoritative constraints and atomic updates.

### 43.3. Long Transactions Incur Cost

Holding a transaction open while waiting on networks or user input extends locks/snapshots, blocks vacuum, and increases contention. Keep transaction boundaries **short yet wide enough to encompass changes that must be atomic**.

### 43.4. Avoid Calling HTTP APIs Inside an SQL Transaction Without Strong Justification

Calling a slow external service while holding row locks increases timeout risk. For side effects like sending emails, consider a **transactional outbox** and a separate worker with retries and idempotency.

## 44. Random vs. Sequential Cost on Storage Devices

Mechanical HDDs incur head seek and rotational latency, making many small random reads much slower than scanning a long sequential run.

SSDs eliminate mechanical seeks and handle random I/O better, yet still have constraints regarding:

- Read/write latency.
- IOPS.
- Bandwidth.
- Queue depth.
- Controller, thermals, and sustained write rates.
- Write amplification and wear management.

### 44.1. A Simplified Cost Model

Suppose:

- Sequentially scanning 50,000 pages at unit cost \(c_s\).
- Index lookup retrieving 200 scattered pages at random unit cost \(c_r\).
- Ignoring CPU and cache for illustration.

Compare:

\[
C_{\text{scan}}\approx 50{,}000 c_s,
\]

\[
C_{\text{index}}\approx h\,c_r + 200 c_r,
\]

where $h$ is the index levels/reads required in the model.

If \(c_r\) is much larger than \(c_s\), an index becomes less attractive as matching heap pages grow. If data is already in RAM, these costs change.

### 44.2. Do Not Assign Fixed Millisecond Numbers to Every Page

Cache hits may require no physical I/O; SSDs differ from HDDs; multi-page reads can coalesce; CPU can overlap I/O. The formulas simply show **why the planner weighs page counts and access patterns**.

### 44.3. Do Not Optimize Around Advertised Sequential Drive Specs

An SSD boasting high sequential throughput does not guarantee a database workload with **4 KiB random reads, `fsync`, and high concurrency** scales proportionally.

## 45. Cost Model in the Query Planner

The planner estimates cost using a **relative model** rather than benchmarking every candidate plan before choosing.

PostgreSQL exposes parameters such as:

- **seq_page_cost**.
- **random_page_cost**.
- **cpu_tuple_cost**.
- **cpu_index_tuple_cost**.
- **cpu_operator_cost**.
- Parameters covering concurrency, parallelism, and memory.

### 45.1. Meaning

If the model assumes random page access is more expensive than sequential access, the planner leans toward sequential scan when a predicate returns many rows.

### 45.2. Do Not Arbitrarily Tweak Global Cost Parameters

Setting `random_page_cost` excessively low just to force an index can make the planner choose poorly on many other queries. Back any change with evidence about **hardware, cache, workload, and benchmarks**.

### 45.3. Costs Cannot Be Compared Arbitrarily Across Different Queries

Cost figures primarily compare alternative plans for **a single query under the same model**. Never conclude "query A costs 200 so it takes half as long as query B costing 400."

### 45.4. Configuration Does Not Fix Bad SQL Logic

If a query pulls 1 million rows across the network only to filter them in application code, tuning planner costs will not fix over-fetching.

## 46. Buffer Cache, OS Page Cache, and Warm/Cold Benchmarks

A query that just ran can bring many data/index pages into RAM. Subsequent runs may be faster because the **cache is warmed**.

~~~text
First run:  cache miss -> storage -> buffer -> executor
Next runs:  buffer hit -> executor
~~~

### 46.1. Multiple Cache Layers

- Hardware **CPU cache**.
- **Database buffer pool / shared buffers**.
- **OS page cache** when the I/O path uses it.
- **Application cache** and CDN if present.

### 46.2. Do Not Equate `hit/read` in EXPLAIN with SSD I/O

In PostgreSQL, `shared hit/read` reflects buffer manager activity. A `shared read` can come from the OS page cache rather than a physical disk read.

### 46.3. Benchmarks Must Record State

- Dataset size and row width.
- Warm/cold cache state.
- Concurrency level.
- Iteration count and latency distribution.
- Concurrent write workload.
- Storage class and I/O limits.
- Database version and configuration.

### 46.4. Never Drop System Caches in Production to "Measure Cleanly"

Doing so can be severely disruptive and distort real workload characteristics. Use a dedicated benchmark environment or controlled experiment design.

## 47. When Tables, Indexes, or Statistics Bloat

Over time in production, data and indexes change:

- Row counts grow.
- Status/key distributions skew.
- Index entries become fragmented from churn.
- Unreclaimed MVCC versions accumulate.
- Planner statistics go stale.
- Duplicate indexes pile up after piecemeal tuning.

### 47.1. Bloat

**Bloat** refers to wasted space or reduced storage efficiency within a table or index by some metric. Seeing a large file size alone does not prove bloat: data may simply have grown legitimately.

### 47.2. Maintenance Operations Have a Cost

`REINDEX` or rebuilding indexes can consume CPU/I/O, temporary disk space, and hold locks depending on the method.

### 47.3. `CREATE INDEX CONCURRENTLY`

PostgreSQL provides:

~~~sql
CREATE INDEX CONCURRENTLY courses_category_time_idx
ON courses (category, created_at DESC);
~~~

This reduces certain forms of write blocking while building the index, but introduces its own overhead and restrictions; **it cannot run inside a regular transaction block** per PostgreSQL's contract.

### 47.4. Failed Index Builds Need Cleanup

A failed concurrent index build can leave behind an **invalid** index that requires handling; check index state after migrations rather than trusting partial script execution.

### 47.5. Do Not Blindly Drop Indexes in Production

An index that appears unused today may serve rare but critical queries, constraint checks, or monthly batch jobs. Observe a full workload cycle before dropping.

## 48. Parameterized Queries, Prepared Statements, and Generic Plans

Applications typically parameterize queries:

~~~sql
SELECT id, title
FROM courses
WHERE category = $1
  AND status = $2;
~~~

### 48.1. Why Parameterize?

- Helps prevent SQL injection when bound properly.
- Lets drivers pass typed values separate from SQL syntax.
- Can support parse/plan reuse depending on DBMS mechanisms.

### 48.2. Parameter Values Affect Selectivity

With `category = 'common'` matching 90% of rows versus `category = 'rare'` matching 0.1%, the best plan can differ greatly.

### 48.3. Generic vs. Custom Plans

PostgreSQL supports choosing **generic/custom plans** for certain prepared statements. A generic plan does not specialize on specific parameter values the way a custom plan does, so it can underperform on skewed distributions.

### 48.4. Diagnose Before Tuning

If the same SQL statement exhibits wildly different latencies across parameter values, inspect:

- Corresponding plans.
- Actual row counts.
- Distribution statistics.
- Prepared plan type.
- Cache variations and data skew.

Do not blame parameterization by default; **maintaining SQL injection safety** is mandatory.

## 49. Partitioning: Splitting Data Ranges When Justified

A huge event table can be **partitioned** by time, such as monthly or yearly.

### 49.1. Idea

~~~text
access_events
  ├── events_2025
  ├── events_2026
  └── events_2027
~~~

The planner can **prune** irrelevant partitions when predicates and settings allow.

### 49.2. Partitioning Does Not Replace Indexes

Inside a selected partition, queries may still need indexes, sorts, or joins. Partitioning narrows the scan scope for certain queries rather than turning every lookup into $O(1)$.

### 49.3. Operational Overhead

- More physical tables/indexes.
- Constraint and primary/unique key rules involving the partition key.
- Migrations and retention management.
- Planner statistics across partitions.
- Too many partitions increase planning/management overhead.

### 49.4. When Is It Helpful?

- Very large tables growing over time.
- Frequent queries/deletions over well-defined ranges.
- Partition-based retention dropping old slices cleanly.
- Predicates allowing the planner to prune many partitions.

Small tables or queries not filtering on the partition key generally do not benefit from this complexity.

## 50. Selecting Indexes by Workload Rather Than Isolated Queries

A practical workflow:

1. **Collect** real queries, frequencies, and latencies.
2. **Group** by predicate patterns, joins, `ORDER BY`, and returned row counts.
3. **Check** existing unique/primary/foreign-key indexes.
4. **Read EXPLAIN** to spot expensive scans/sorts/joins.
5. **Measure** actual rows, buffer usage, latency, and call rates.
6. **Propose** an index valuable across multiple high-priority queries.
7. **Estimate write cost** and extra index storage.
8. **Test** on realistic data volumes and load.
9. **Compare before/after** for both reads and writes, fast and slow queries.
10. **Roll out carefully**, monitor, and keep a safe rollback migration path.

### 50.1. A Mental Prioritization Formula

One way to prioritize work:

\[
\text{Total impact}\approx
\text{frequency}\times\text{cost per execution}.
\]

A 20 ms query called 1,000 times/sec can matter more than a 5-second query run once a month, unless the latter governs a critical SLA/business rule.

### 50.2. Selectivity Is Not the Only Metric

Consider:

- Matching row count.
- Output ordering requirements.
- Number of columns read.
- Row width.
- Write frequency.
- Index size.
- Cache and hardware profile.
- Data skew.
- Concurrency and transaction isolation.

### 50.3. Changing the SQL Can Beat Adding an Index

Fetching fewer rows/columns, eliminating N+1 queries, replacing deep `OFFSET` with keyset pagination, separating reporting workloads, and fixing predicates can yield greater gains than adding indexes.

## 51. Hands-On Example Using SQLite and Standard Python

To observe **indexed vs. unindexed** plans without installing PostgreSQL, you can use Python's built-in SQLite. The example creates a **temporary file** database and compares query plans.

**Note:** This is an SQLite exercise, not a simulation of PostgreSQL's `EXPLAIN ANALYZE/BUFFERS` or MVCC.

~~~python
import sqlite3
import tempfile
from pathlib import Path
from time import perf_counter

with tempfile.TemporaryDirectory() as tmp:
    db_path = Path(tmp) / "demo.sqlite3"
    connection = sqlite3.connect(db_path)

    connection.execute("""
        CREATE TABLE events (
            id INTEGER PRIMARY KEY,
            category TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            title TEXT NOT NULL
        )
    """)

    rows = [
        (i, f"group-{i % 100}", i, f"Event {i}")
        for i in range(1, 20_001)
    ]

    connection.executemany(
        "INSERT INTO events (id, category, created_at, title) VALUES (?, ?, ?, ?)",
        rows,
    )
    connection.commit()

    query = """
        SELECT id, title
        FROM events
        WHERE category = ?
        ORDER BY created_at DESC
        LIMIT 20
    """

    def inspect(label):
        plan = connection.execute(
            "EXPLAIN QUERY PLAN " + query,
            ("group-42",),
        ).fetchall()

        start = perf_counter()
        result = connection.execute(
            query,
            ("group-42",),
        ).fetchall()
        elapsed_ms = (perf_counter() - start) * 1000

        print(label)
        for step in plan:
            print("  plan:", step)
        print("  rows:", len(result))
        print("  ms:", round(elapsed_ms, 3))

    inspect("without index")

    connection.execute("""
        CREATE INDEX events_category_time_idx
        ON events (category, created_at DESC)
    """)
    connection.commit()
    connection.execute("ANALYZE")

    inspect("with index")
    connection.close()
~~~

### 51.1. Why Use `tempfile`?

The example still uses a **file-backed database**, yet cleans up automatically after the experiment. It modifies none of the learner's real databases.

### 51.2. What to Observe

- The earlier plan may show a **SCAN** and temporary sorting step.
- After index creation, it may show **SEARCH ... USING INDEX ...**.
- Both runs must return identical results if data did not change.
- Latency varies by machine and cache state; no specific speedup factor is guaranteed.

### 51.3. Why Is This Not a Rigorous Benchmark?

A single run is insufficient. You need warm-ups, repeated trials, multiple dataset scales, varied category distributions, write load, and contention. SQLite also differs from PostgreSQL in **planner, caching, and storage**.

### 51.4. Connection to Data Structures

The index on **(category, created_at DESC)** organizes keys by category and then timestamp, uniting equality filtering and `ORDER BY`/`LIMIT` into a single coherent access path.

## 52. Controlled Experimentation When Changing Indexes

Suppose a query has a p95 latency of 180 ms and writes are slowing down. You suspect a missing index on `(student_id, enrolled_at)`.

### 52.1. Measure Baseline

Record:

- Table row count and `student_id` distribution.
- Query rate and rows returned.
- `EXPLAIN (ANALYZE, BUFFERS)` in a safe environment.
- p50/p95/p99 latency.
- `INSERT`/`UPDATE` throughput, WAL volume, and lock waits.
- Table/index sizes.
- Warm/cold cache state and query concurrency.

### 52.2. Create the Trial Index

~~~sql
CREATE INDEX enrollments_student_time_idx
ON enrollments (student_id, enrolled_at DESC);
~~~

Ensure no equivalent index already exists from prior constraints or migrations.

### 52.3. Inspect After the Change

- Does the plan use the index?
- Did page hits/reads change?
- Is a Sort node still required?
- Did real latency improve under both low and high load?
- How did `INSERT`/`UPDATE` costs change?
- Did the new index increase cache pressure on other queries?

### 52.4. Decide Using Measurements

If reads speed up but write throughput drops too sharply, consider changing column order/index type, using a partial index, rewriting SQL, or accepting a trade-off aligned with SLOs.

### 52.5. Do Not Compare Runs Taken Under Different Conditions

If baseline ran on a cold cache and post-change ran on a warm cache, the observed improvement cannot be credited solely to the index.

## 53. Case Study: Learning Platform Dashboard

An API returns the 20 newest courses in a category along with active enrollment counts.

Naive version:

~~~text
1. Query courses with SELECT * and filter status in application code
2. Sort hundreds of thousands of rows in Python
3. Take 20 rows
4. For each row: run SELECT COUNT(*) on enrollments
5. Serialize JSON to return to client
~~~

### 53.1. Potential Bottlenecks

| Step | Risk | Improvement Direction |
| --- | --- | --- |
| Querying many courses | Reading too many rows/pages | Filter in SQL, suitable index |
| `SELECT *` | Reading/sending unused columns | Project only needed columns |
| Sorting in Python | Wasted RAM/CPU and transfer | `ORDER BY` + `LIMIT` in DB |
| 20 count queries | N+1 and round-trips | Batch aggregate |
| Counting large enrollments | Massive scans | Suitable index, summary if needed |
| Large response | Network / time-to-first-byte | Bound fields and payload size |
| Read replicas/cache | Data may be stale | Freshness contract and invalidation |

### 53.2. Query to Fetch Courses

~~~sql
SELECT id, title, created_at
FROM courses
WHERE category = $1
  AND status = 'published'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX courses_published_feed_idx
ON courses (category, created_at DESC, id DESC)
WHERE status = 'published';
~~~

### 53.3. Batch Count Query

After fetching the 20 course IDs, the application issues an SQL query such as:

~~~sql
SELECT course_id, COUNT(*) AS active_count
FROM enrollments
WHERE course_id = ANY($1::bigint[])
  AND state = 'active'
GROUP BY course_id;
~~~

Candidate index:

~~~sql
CREATE INDEX enrollments_active_course_idx
ON enrollments (course_id)
WHERE state = 'active';
~~~

### 53.4. Why Is a Single Query Not Necessarily Better?

You could combine everything using `JOIN`/`LATERAL`/subqueries, but plans must be measured. Two batched queries are sometimes simpler and faster than one query generating large intermediate rows; conversely, a well-designed join can save a round-trip.

### 53.5. Snapshot Between Two Queries

If enrollments change between fetching courses and counting, the two results can reflect slightly different moments. If the dashboard tolerates approximate counts, that may be fine; if strict consistency is required, use an appropriate transaction/snapshot or a consistent summary mechanism.

### 53.6. Continuous Writes

The platform sees frequent enrollment updates. Every new index on `enrollments` adds write overhead, MVCC maintenance, and WAL; measure the enrollment `POST` path too, not just dashboard `GET`.

### 53.7. Acceptance Metrics

- List API p95 latency.
- Execution time and rows/blocks in query plans.
- DB query count per request.
- Enrollment `INSERT`/`UPDATE` TPS.
- Index sizes and buffer hit ratios.
- Lock waits / transaction errors.
- Freshness of counts if cached.

## 54. Common Misconceptions

| Misconception | Why It Is Wrong | Reasonable Understanding |
| --- | --- | --- |
| "If an index exists, the DB will use it" | Planner may find seq scan cheaper | Inspect plans and data |
| "Seq Scan is always bad" | Small tables or high match fractions | Compare actual costs |
| "B-tree lookup is $O(\log N)$ so queries are always fast" | May still fetch massive row sets | Account for I/O and output size |
| "An index on A always supports ORDER BY B" | Requires matching key order | Design for `WHERE` + `ORDER BY` |
| "Most selective column must lead every composite index" | Prefixes, ordering, and workloads vary | Measure full workload |
| "Partial indexes work for every parameter value" | Predicate satisfaction must be provable | Check generic/custom plans |
| "Index-only scans never read the heap" | PostgreSQL checks MVCC visibility | Check visibility map / heap fetches |
| "INCLUDE adds zero write cost" | Still enlarges index and needs maintenance | Include columns selectively |
| "`LIKE '%x%'` always uses B-trees efficiently" | No fixed leading prefix | Consider trigram / full-text |
| "Every foreign key automatically gets an index" | Depends on DBMS; PostgreSQL does not auto-index referencing FK | Inspect workload and schema |
| "EXPLAIN cost is in milliseconds" | Cost uses relative planner units | Check `ANALYZE`/real timings |
| "EXPLAIN ANALYZE is safe on DELETE" | It actually executes the statement | Measure only in controlled settings |
| "`Buffers read` definitely means SSD reads" | Could hit OS cache | Distinguish measurement layers |
| "`Actual rows` is always the total across all loops" | Nodes can execute multiple times | Multiply/interpret alongside `loops` |
| "Nested Loop is always worse than Hash Join" | Fast with small outer and inner index | Choose by row counts and cost |
| "`OFFSET` only skips 20 rows per page" | Must traverse/skip deep prefixes | Use keyset when appropriate |
| "N+1 is harmless because each query is indexed" | Round-trips and pool waits add up | Batch / aggregate |
| "Adding indexes never hurts INSERT" | Index entries, WAL, and contention | Measure read/write trade-offs |
| "`VACUUM` = `ANALYZE`" | Different maintenance goals | Understand each tool |
| "WAL means backups aren't needed" | WAL does not prevent accidental deletes/loss | Backups + restore testing |
| "DB cache hit = CPU cache hit" | Two completely different layers | Read metrics accurately |
| "LSM and B-tree share the same write path" | Compaction differs from B-tree maintenance | Distinguish storage engines |
| "Indexes always build cleanly everywhere" | Locks, disk, and migration limits exist | Plan rollout/rollback |
| "Fast indexed transactions guarantee concurrency safety" | Indexes do not replace constraints or isolation | Use transactions/constraints |
| "One quick benchmark proves it's always fast" | Caches, load, and distributions vary | Test across varied conditions |

## 55. Applied Exercises

### Exercise 1 — Why Do Indexes Exist?

A table has one million courses. `GET /courses/42` needs one row by `id`. Why can a B-tree index reduce work compared to a sequential scan?

### Exercise 2 — Selectivity

A table has 2,000,000 rows, of which 1,900,000 have `status = 'published'`. Compute selectivity and explain why an index on `status` may not help that predicate.

### Exercise 3 — Data Pages

A query returns 20 rows yet reads 1,000 heap pages. Why can't we assume it only needed 20 tiny I/O operations?

### Exercise 4 — Composite Index

A query has `WHERE category = 'development' AND status = 'published' ORDER BY created_at DESC LIMIT 20`. Propose a candidate index and explain column order.

### Exercise 5 — Choosing Another Index

A query only has `WHERE created_at >= t`, without filtering `category`/`status`. Is an index `(category, status, created_at)` necessarily the best solution?

### Exercise 6 — Partial Index

The `enrollments` table is 90% `state = 'completed'` and 10% `state = 'active'`. Queries always look up active rows by `student_id`. Propose a partial index and note one limitation.

### Exercise 7 — Expression Index

Why might `WHERE lower(email) = 'a@example.com'` fail to leverage an ordinary index on `email`? What options exist?

### Exercise 8 — LIKE

Compare B-tree usability for `LIKE 'Data%'` versus `LIKE '%Data%'`. What tools can be used for substring matching?

### Exercise 9 — Index-Only Scan

Why might PostgreSQL still read heap pages even when an index contains all columns in `SELECT`?

### Exercise 10 — EXPLAIN

Distinguish `EXPLAIN` and `EXPLAIN (ANALYZE, BUFFERS)`. Should you run `ANALYZE` on a production `DELETE` just to check the plan?

### Exercise 11 — Misestimation

The planner predicts 50 rows, yet the node actually returns 50,000 rows. Name three causes and two diagnostic steps.

### Exercise 12 — Joins

When the outer side has 5 rows and the inner side has an index on the join key, which join algorithm might fit? For two large inputs with an equality join, which algorithm is worth considering?

### Exercise 13 — Sort Spill

A query sorts millions of rows with `ORDER BY` and triggers temporary disk I/O. Where can this come from? Name two ways to reduce the cost.

### Exercise 14 — OFFSET and Keyset

Why can `LIMIT 20 OFFSET 500000` be slow? With `ORDER BY created_at DESC, id DESC`, what information must keyset pagination track?

### Exercise 15 — N+1

An application fetches 200 courses and then runs one `COUNT` enrollment query per course. How many queries run? Propose a way to reduce this.

### Exercise 16 — Read/Write Trade-off

Why can adding five indexes speed up `GET` while slowing down `INSERT`/`UPDATE`? Besides latency, what other resources increase?

### Exercise 17 — WAL and MVCC

Explain the distinct roles of WAL, MVCC row versions, and `VACUUM` in PostgreSQL.

### Exercise 18 — Cache Benchmarking

A query takes 200 ms on the first run and 20 ms on the second. Why can't you conclude a new index made it 10x faster without knowing measurement conditions?

### Exercise 19 — BRIN and LSM

When can BRIN suit an event table? What read/write trade-offs does an LSM-tree have compared to a B-tree?

### Exercise 20 — Case Study

A dashboard retrieves the 20 newest `published` courses in a category along with each course's active enrollment count. Propose SQL/indexes, how to avoid N+1, acceptance metrics, and one consistency risk.

## 56. Solution Hints

**Exercise 1.** A B-tree supports key lookup along tree height, typically $O(\log N)$ in a simplified model, whereas sequential scan can inspect $O(N)$ rows. Actual time still depends on caches, page count, and heap accesses; not every query speeds up by the same ratio.

**Exercise 2.** Selectivity is 1,900,000 / 2,000,000 = **0.95** or 95%. Because most of the table matches, fetching rows via the index can cause heavy heap lookups; a sequential scan may be more efficient.

**Exercise 3.** Data resides in pages; an index may point to scattered heap pages, and each page holds many unneeded rows. You must also distinguish logical page accesses from physical SSD I/O or OS cache hits.

**Exercise 4.** For example, a B-tree on **(category, status, created_at DESC)**. The first two columns handle the equality prefix, and the last supports descending time order. Measure against actual distributions and check other queries.

**Exercise 5.** Not necessarily. Without prefix filters, the composite index may be less effective than an index on **created_at** or another scan strategy. Check `EXPLAIN`, planner/version behavior, and selectivity.

**Exercise 6.** Example: **CREATE INDEX ... ON enrollments (student_id) WHERE state = 'active';**. Queries must match the predicate; a prepared generic plan with `state = $1` may fail to prove the predicate; the index still incurs maintenance costs.

**Exercise 7.** An ordinary index orders by raw `email`, whereas the query evaluates `lower(email)`. You can create an **expression index ON users(lower(email))**, or design a normalized column/type ensuring consistent case-insensitive semantics.

**Exercise 8.** Fixed prefix `'Data%'` can use a B-tree under matching collation/operator class; `'%Data%'` does not define a standard B-tree prefix range. Consider **pg_trgm/GIN/GiST** or full-text search depending on matching semantics.

**Exercise 9.** PostgreSQL must verify tuple visibility under MVCC. When pages are not marked all-visible, an index-only scan may still require heap fetches; inspect `EXPLAIN` and the visibility map.

**Exercise 10.** `EXPLAIN` generates a plan, while **ANALYZE actually executes the query and collects measurements**; `BUFFERS` adds buffer statistics. Do not run `DELETE` under `EXPLAIN ANALYZE` on production data you cannot modify; test in a safe environment and understand side effects.

**Exercise 11.** Possible causes: stale statistics, heavily skewed data, correlated columns, generic plan parameters, or hard-to-estimate predicates. Check **`ANALYZE`/statistics**, compare estimated vs. actual rows, and inspect distributions/correlations or extended stats.

**Exercise 12.** With 5 outer rows and an indexed inner lookup → **Nested Loop** can work well. For two large inputs with an equality join → **Hash Join** is worth considering depending on RAM and row counts. If inputs are already suitably sorted, Merge Join may also work well.

**Exercise 13.** A sort or hash operation exceeding its memory budget can spill to temporary disk files. Filter rows/columns earlier before sorting, support `ORDER BY` with a suitable index, or tune memory carefully where RAM allows under concurrency measurements.

**Exercise 14.** The engine may have to scan/skip huge numbers of rows before taking 20. Keyset pagination needs to store **`created_at` and `id` of the last record**, along with consistent filters and sort order.

**Exercise 15.** That executes **201 queries** (1 for courses + 200 `COUNT`s). Use a batched **`GROUP BY course_id WHERE course_id IN/ANY(...)`** aggregate or a well-designed join, measuring returned rows.

**Exercise 16.** Every `INSERT`/`UPDATE` may need to maintain multiple index entries, WAL, and pages. Disk footprint, buffer pressure, CPU, I/O, transaction latency, and `VACUUM`/maintenance work can all rise.

**Exercise 17.** **WAL** supports durability and recovery of changes; **MVCC** retains multiple versions to provide snapshot visibility across transactions; **VACUUM** reclaims/maintains unneeded versions and related metadata. They serve different roles that work together.

**Exercise 18.** The second run may benefit from database buffers or OS page cache; scheduling, network, and hot/cold data may also differ. Keep conditions comparable, repeat trials, and inspect plans and buffer metrics before attributing gains to an index.

**Exercise 19.** BRIN suits large tables where a timestamp column correlates closely with physical row location and queries filter ranges. LSM engines can optimize write ingestion via memtables/flushes at the cost of **compaction / write amplification**, while reads may check multiple levels/runs; B-trees make different structural trade-offs.

**Exercise 20.** Courses query: `WHERE category = $1 AND status = 'published' ORDER BY created_at DESC, id DESC LIMIT 20`; candidate index **(category, created_at DESC, id DESC) WHERE status = 'published'**. Fetch 20 IDs, then run **one `GROUP BY`** on active enrollments with index **(course_id) WHERE state = 'active'** or a suitable join; avoid N+1. Measure API p95, `EXPLAIN` rows/`BUFFERS`, DB query count, `INSERT`/`UPDATE` cost, and index size. Running two queries can observe different snapshots during concurrent enrollment changes; if strict consistency is required, use an appropriate transaction/snapshot.

## 57. Practice Checklist

### Reading and Data Layout

- [ ] Can distinguish data pages, buffer cache, and SSD I/O?
- [ ] Understand how B-tree differs from hash/GIN/GiST/BRIN/LSM?
- [ ] Can tell whether a query needs key lookup, range scan, or aggregation?
- [ ] Know which queries need ordered results and `LIMIT`?
- [ ] Understand cardinality, selectivity, and data skew?
- [ ] Checked existing indexes created by primary/unique constraints?

### Index Design

- [ ] Designed indexes around `WHERE`, `JOIN`, and `ORDER BY` of real workloads?
- [ ] Verified composite index prefix and column ordering?
- [ ] Considered partial/expression indexes when justified?
- [ ] Avoided duplicate indexes and including huge columns?
- [ ] Considered index-only scans and MVCC visibility?
- [ ] Remembered that foreign keys do not auto-create indexes on referencing tables in PostgreSQL?
- [ ] Measured `INSERT`/`UPDATE`/`DELETE` cost and storage footprint after adding indexes?

### Query Plans

- [ ] Can read `Seq Scan`, `Index Scan`, and `Bitmap Heap Scan`?
- [ ] Understand `Nested Loop`, `Hash Join`, and `Merge Join`?
- [ ] Distinguished estimated cost from actual time?
- [ ] Checked actual rows, loops, width, and `BUFFERS`?
- [ ] Remembered that `EXPLAIN ANALYZE` can **execute `DELETE`/`UPDATE`**?
- [ ] Checked statistics and distributions when plans go wrong?
- [ ] Checked sort spills, temp I/O, and `work_mem`?

### Application Optimization

- [ ] Avoided `SELECT *` when unnecessary?
- [ ] Avoided N+1 DB requests?
- [ ] Bounded pagination and considered keyset pagination for deep pages?
- [ ] Checked transactions/concurrency rather than raw speed alone?
- [ ] Defined cache freshness and acceptable staleness?
- [ ] Used parameter binding to prevent SQL injection?
- [ ] Never confused indexes with constraints enforcing correctness?

### Durability and Operations

- [ ] Distinguished WAL, MVCC, and `VACUUM`?
- [ ] Understood index bloat and index migration costs?
- [ ] Monitored long-running transactions and lock waits?
- [ ] Avoided disabling autovacuum or raising `work_mem` blindly?
- [ ] Maintained backups and restore tests rather than treating WAL as backup?
- [ ] Measured with production-like data sizes, cache states, and concurrency?
- [ ] Planned post-rollout monitoring and safe rollback paths?

## 58. Summary

An **index** is an auxiliary data structure that helps a database locate and access needed rows more efficiently for suited query patterns. **B-trees** generally serve equality, range, and some `ORDER BY` paths; **GIN, GiST, BRIN, expression, and partial indexes** serve distinct structures or predicates. No single index is optimal for every workload.

A **query plan** turns declarative SQL describing results into execution operators such as Seq Scan, Index Scan, Bitmap Scan, Nested Loop, Hash Join, Sort, or Aggregate. The planner relies on **statistics, row estimates, and a cost model**; `EXPLAIN` reveals intent, while **`EXPLAIN ANALYZE` and `BUFFERS`** provide real execution observations when used safely. Cost is a relative unit, not a millisecond clock.

**Read cost** is more than returned row count: it encompasses data pages, cache misses, heap fetches, sorts, joins, network transfer, and wasted work. **Write cost** is more than modifying one cell in a table: it involves index maintenance, MVCC row versions, WAL, flushes, lock contention, and vacuum or compaction depending on the engine. Therefore, an index that speeds up `GET` can make `INSERT`/`UPDATE` more expensive.

When optimizing real systems, start with high-impact queries, measure a baseline, analyze `WHERE`/`JOIN`/`ORDER BY`, choose targeted indexes or SQL fixes, and re-measure **both read latency and write throughput** under realistic load. Remember that **an index does not replace unique constraints, transactions, or data-protection policies**.

The core question is: **"Which pages must the database read, why did the planner choose that path, can we reduce total work, and what extra resources will a new index cost on every write?"** Answering with plans and measurements connects algorithms, data structures, and complexity directly to a reliable persistent data system.
