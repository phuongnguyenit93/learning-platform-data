# Detecting N+1 Queries and Choosing Set-Based Queries

An endpoint can return the right data, use safe prepared statements, and still be terribly slow because the application fires too many tiny SQL statements. A classic example: the application fetches 100 authors in one query, then loops over each author and runs an extra query to fetch that author's books. The result is **1 + 100 = 101 queries** just to build one response.

This pattern is called the **N+1 query problem**. It usually occurs when an application loads a parent set and then accesses a child relationship element by element—especially when an ORM uses lazy loading. The cost is not only the query count; every query adds a network round trip, parse/bind/execute overhead, permission checks, connection/cursor usage, and total latency.

The fix usually moves work to **set-based queries**: passing a list of keys once, using `JOIN`s, aggregates, subqueries, window functions, or suitable batch/select-in fetching. However, one giant `JOIN` is not always the answer. Joining multiple collections can multiply rows via a Cartesian product, return bloated payloads, and force ORMs to hydrate too many objects. The right choice balances **query count, intermediate rows, row width, consistency, pagination, and application processing cost**.

> **Principle:** detect N+1 using query traces and execution counts, clarify what data is actually required, then pick one of `JOIN`, `IN`/`ANY`, aggregates, subqueries, `LATERAL`/windows, or batch fetching. Measure both query count and rows/bytes and execution plans; never optimize blindly by cramming everything into a single SQL query.

This lesson belongs to **Database SQL → SQL in Applications**. Practical examples use PostgreSQL with tables for authors, books, and reviews, illustrating raw SQL, JDBC, ORMs, and DataLoader. Topics include detecting N+1, rewriting set-based, `JOIN` multiplication pitfalls, parent/child pagination, top-N per group, multi-query consistency, indexes, `EXPLAIN`, query-count tests, and 30 exercises.

## 1. What Is the N+1 Query Problem?

Suppose an API needs to return a list of authors and each author's book titles.

Naive implementation:

1. Query the list of authors.
2. For each author, query that author's books.
3. Assemble the response.

Given $N$ authors, total queries equal:

\[
Q(N) = 1 + N
\]

Examples:

| Authors N | Author query | Per-author book queries | Total |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 2 |
| 10 | 1 | 10 | 11 |
| 50 | 1 | 50 | 51 |
| 100 | 1 | 100 | 101 |
| 500 | 1 | 500 | 501 |

With one author, this pattern goes unnoticed. When an endpoint returns 100 or 500 authors, round trips scale linearly with parent row count.

### 1.1. Row-by-Row SQL Example

First query:

```sql
SELECT author_id, display_name
FROM authors
WHERE tenant_id = $1
ORDER BY author_id
LIMIT $2;
```

Then the application loops:

```sql
SELECT book_id, title
FROM books
WHERE tenant_id = $1
  AND author_id = $2
ORDER BY book_id;
```

The second query executes once per `author_id`. If the initial list has 100 authors, the database receives one parent query and 100 child queries.

### 1.2. Why Can Many Small Queries Be Slow?

Each database call can include:

- Network round-trip latency.
- Driver/protocol handling for query and parameters.
- Parsing/planning/executing or looking up a cached plan.
- Validating transaction/session state.
- Database row lookup and result serialization.
- Driver result decoding.
- Application object mapping and assembly.

With an average 4 ms round trip and 101 sequential queries, network round trips alone can add hundreds of milliseconds before counting execution and mapping. Even if each child query takes 2 ms, 100 child queries create significant cumulative delay.

These numbers are illustrative only. In production, network latency, pool wait times, DB load, caches, row counts, and query plans determine actual cost.

### 1.3. N+1 Is Not Only "a Query Inside a for Loop"

Other manifestations:

- Loading 100 orders, then fetching the customer separately per order.
- Loading 50 users, then querying each user's roles/permissions.
- Loading 100 posts, then querying comment count per post.
- Loading 20 categories, then querying products per category.
- GraphQL resolvers loading one parent object, then field resolvers querying a relation per item.
- ORM lazy-loading a relation when a serializer reads a property.
- One query for a parent page, plus one query per parent for child counts or statuses.

The telltale sign is **the exact same SQL shape executing repeatedly with different parameters inside a single request/job**.

### 1.4. N+1 Differs from a Single Slow Query

A complex query can be slow due to missing indexes, huge sorts, locks, or wide scans. N+1 is **query count scaling with item count**. Both problems can happen together: 100 repeated child queries that are also missing an index.

### 1.5. N+1 Differs from SQL Injection

N+1 is a performance and data-access pattern issue. SQL injection is a code/data boundary issue. A safely parameterized query can still fire 501 times. Likewise, a set-based query must still use proper parameter binding, validation, and authorization.

## 2. Creating the PostgreSQL Practice Dataset

Run in a single PostgreSQL lab session. `TEMP` tables exist only in the session that created them. If executing from JDBC/ORM on another connection, recreate the data on that connection or use a dedicated lab schema.

```sql
CREATE TEMP TABLE demo_authors (
    tenant_id INTEGER NOT NULL,
    author_id INTEGER NOT NULL,
    display_name TEXT NOT NULL,
    country_code TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, author_id)
);

CREATE TEMP TABLE demo_books (
    tenant_id INTEGER NOT NULL,
    book_id BIGINT NOT NULL,
    author_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PUBLISHED', 'DRAFT', 'ARCHIVED')
    ),
    published_at TIMESTAMPTZ,
    price NUMERIC(10,2) NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, book_id),
    FOREIGN KEY (tenant_id, author_id)
        REFERENCES demo_authors (tenant_id, author_id)
);

CREATE TEMP TABLE demo_reviews (
    tenant_id INTEGER NOT NULL,
    review_id BIGINT NOT NULL,
    book_id BIGINT NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_text TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, review_id),
    FOREIGN KEY (tenant_id, book_id)
        REFERENCES demo_books (tenant_id, book_id)
);

INSERT INTO demo_authors
    (tenant_id, author_id, display_name, country_code, created_at)
VALUES
    (10, 1, 'An', 'VN', '2026-10-01 08:00:00+07'),
    (10, 2, 'Bình', 'VN', '2026-10-02 08:00:00+07'),
    (10, 3, 'Chi', 'SG', '2026-10-03 08:00:00+07'),
    (10, 4, 'Dũng', 'VN', '2026-10-04 08:00:00+07'),
    (10, 5, 'Hà', 'US', '2026-10-05 08:00:00+07'),
    (20, 1, 'An tenant 20', 'US', '2026-10-01 08:00:00+07');

INSERT INTO demo_books
    (tenant_id, book_id, author_id, title, status, published_at, price)
VALUES
    (10, 101, 1, 'Intro to SQL', 'PUBLISHED', '2026-01-01 08:00:00+07', 20.00),
    (10, 102, 1, 'Practical SQL', 'PUBLISHED', '2026-02-01 08:00:00+07', 30.00),
    (10, 103, 1, 'SQL Draft', 'DRAFT', NULL, 0.00),
    (10, 104, 2, 'Core Java', 'PUBLISHED', '2026-03-01 08:00:00+07', 25.00),
    (10, 105, 2, 'Advanced Java', 'PUBLISHED', '2026-04-01 08:00:00+07', 40.00),
    (10, 106, 3, 'Data Design', 'PUBLISHED', '2026-05-01 08:00:00+07', 35.00),
    (10, 107, 4, 'Private Manuscript', 'DRAFT', NULL, 0.00),
    (10, 108, 4, 'Archived Book', 'ARCHIVED', '2025-01-01 08:00:00+07', 10.00),
    (20, 201, 1, 'Tenant 20 Book', 'PUBLISHED', '2026-06-01 08:00:00+07', 99.00);

INSERT INTO demo_reviews
    (tenant_id, review_id, book_id, rating, review_text, created_at)
VALUES
    (10, 1001, 101, 5, 'Very good', '2026-06-01 08:00:00+07'),
    (10, 1002, 101, 4, 'Easy to follow', '2026-06-02 08:00:00+07'),
    (10, 1003, 102, 5, 'Great examples', '2026-06-03 08:00:00+07'),
    (10, 1004, 104, 3, 'Decent', '2026-06-04 08:00:00+07'),
    (10, 1005, 105, 5, 'Good', '2026-06-05 08:00:00+07'),
    (10, 1006, 106, 4, 'Helpful', '2026-06-06 08:00:00+07'),
    (20, 2001, 201, 5, 'Separate tenant', '2026-06-07 08:00:00+07');
```

Author 5 has no books. Author 4 has only draft/archived books, no published books. Tenant 20 also has `author_id = 1`, illustrating why keys and tenant predicates must be applied consistently.

Verify:

```sql
SELECT tenant_id, COUNT(*) AS author_count
FROM demo_authors
GROUP BY tenant_id
ORDER BY tenant_id;

SELECT tenant_id, author_id, COUNT(*) AS book_count
FROM demo_books
GROUP BY tenant_id, author_id
ORDER BY tenant_id, author_id;
```

## 3. Reproducing N+1 in an Application

### 3.1. Raw SQL Pattern

Parent query:

```sql
SELECT author_id, display_name
FROM demo_authors
WHERE tenant_id = 10
ORDER BY author_id;
```

Result has 5 authors. The application then issues 5 child queries:

```sql
SELECT book_id, title, status
FROM demo_books
WHERE tenant_id = 10
  AND author_id = 1
ORDER BY book_id;

SELECT book_id, title, status
FROM demo_books
WHERE tenant_id = 10
  AND author_id = 2
ORDER BY book_id;

SELECT book_id, title, status
FROM demo_books
WHERE tenant_id = 10
  AND author_id = 3
ORDER BY book_id;

SELECT book_id, title, status
FROM demo_books
WHERE tenant_id = 10
  AND author_id = 4
ORDER BY book_id;

SELECT book_id, title, status
FROM demo_books
WHERE tenant_id = 10
  AND author_id = 5
ORDER BY book_id;
```

With $N=5$, total is 6 queries. If the list grows to 100 authors, the same code runs 1 parent query and 100 child queries.

### 3.2. JDBC Example

```java
String authorSql = """
    SELECT author_id, display_name
    FROM demo_authors
    WHERE tenant_id = ?
    ORDER BY author_id
    """;

String bookSql = """
    SELECT book_id, title, status
    FROM demo_books
    WHERE tenant_id = ?
      AND author_id = ?
    ORDER BY book_id
    """;

List<AuthorDto> authors = new ArrayList<>();

try (PreparedStatement authorPs = conn.prepareStatement(authorSql);
     PreparedStatement bookPs = conn.prepareStatement(bookSql)) {

    authorPs.setInt(1, tenantId);

    try (ResultSet authorRs = authorPs.executeQuery()) {
        while (authorRs.next()) {
            int authorId = authorRs.getInt("author_id");
            String name = authorRs.getString("display_name");

            List<BookDto> books = new ArrayList<>();
            bookPs.setInt(1, tenantId);
            bookPs.setInt(2, authorId);

            try (ResultSet bookRs = bookPs.executeQuery()) {
                while (bookRs.next()) {
                    books.add(new BookDto(
                        bookRs.getLong("book_id"),
                        bookRs.getString("title"),
                        bookRs.getString("status")
                    ));
                }
            }

            authors.add(new AuthorDto(authorId, name, books));
        }
    }
}
```

The `PreparedStatement` is reused, yet `executeQuery()` for books still runs once per author. **Reusing a statement does not eliminate N+1.** Database executions remain $1 + N$.

### 3.3. Hidden N+1 in ORM Lazy Loading

JPA entity example:

```java
@Entity
class Author {
    @Id
    private Long id;

    private String displayName;

    @OneToMany(mappedBy = "author", fetch = FetchType.LAZY)
    private List<Book> books;
}
```

Service:

```java
List<Author> authors = authorRepository.findByTenantId(tenantId);

for (Author author : authors) {
    // Accessing the lazy collection can trigger a separate SELECT.
    int bookCount = author.getBooks().size();
    render(author, bookCount);
}
```

The author list query runs once. Calling `getBooks()` for each author causes the ORM to issue $N$ queries. A serializer can also trigger lazy loading if it traverses relations after the service returns entities.

**Not every `LAZY` relation is a bug.** Lazy loading avoids loading unneeded relations. N+1 occurs when the application touches a lazy relation per parent inside a loop or during serialization.

### 3.4. EAGER Does Not Guarantee Zero N+1 Either

Marking a relation `EAGER` does not always force the ORM to use a single `JOIN`. The ORM may still run the parent query followed by secondary queries to populate relations, depending on ORM, query shape, and relation type. Always inspect emitted SQL rather than guessing from annotations.

## 4. Detecting N+1 with Evidence

### 4.1. Query Count per Request

Counting SQL statements per request is the first signal. A request fetching 20 authors that executes:
- 1 author query.
- 20 book queries.
- 20 review-count queries.

totals 41 queries. Identify the repeated query fingerprints and varying parameters.

### 4.2. SQL Logs and Query Fingerprints

A typical log signature:

```text
SELECT ... FROM demo_authors WHERE tenant_id = $1
SELECT ... FROM demo_books WHERE tenant_id = $1 AND author_id = $2
SELECT ... FROM demo_books WHERE tenant_id = $1 AND author_id = $2
SELECT ... FROM demo_books WHERE tenant_id = $1 AND author_id = $2
...
```

When the same query template repeats within one trace with different `$2` values, it is likely N+1. Query fingerprints group structurally identical SQL regardless of bound parameter values.

Never log full PII or payloads just to spot N+1. Log:
- Request/trace ID.
- Query fingerprint or normalized SQL.
- Execution count.
- Per-query duration and total DB time.
- Rows returned.
- Pool wait time.
- ORM entity/collection fetch statistics if available.

### 4.3. Query Counts Must Tie to One Request or Operation

Counting total queries across the whole server per minute cannot tell which endpoint causes N+1. You need request/job-scoped traces or spans to link queries to operations.

### 4.4. Repeated Queries Are Not Always N+1

A job might intentionally process items individually due to external API calls or sequential logic, or one query might be invoked by distinct concurrent requests. N+1 is clearer when:
- One query fetches a parent set.
- A repeated query shape executes per parent.
- Child query count scales proportionally with parent count.
- Child data could be fetched as a set or batch.
- Repeated calls share the same goal and can be consolidated.

### 4.5. Nested N+1 (Depth-Wise)

Example:
- 1 authors query.
- $N$ book queries.
- $M$ review queries per book.

With $M$ total books, total queries reach $1 + N + M$. This is nested or multi-level N+1.

## 5. Rewriting with LEFT JOIN

If the response needs authors alongside their books, fetch them in one `JOIN`:

```sql
SELECT
    a.author_id,
    a.display_name,
    b.book_id,
    b.title,
    b.status
FROM demo_authors AS a
LEFT JOIN demo_books AS b
    ON b.tenant_id = a.tenant_id
   AND b.author_id = a.author_id
WHERE a.tenant_id = $1
ORDER BY a.author_id, b.book_id;
```

`LEFT JOIN` preserves authors with no books. For tenant 10:
- Author 1 has three rows.
- Author 2 has two rows.
- Author 3 has one row.
- Author 4 has two rows.
- Author 5 has one row with `b.*` columns as SQL `NULL`.

With `INNER JOIN`, author 5 disappears—a semantic change if the API must include authors without books.

### 5.1. Grouping JOIN Rows Into Parent/Child Objects

A `JOIN` returns flat rows, repeating parent columns for each child. The application must group by parent key:

```text
Map<AuthorId, AuthorDto>

for each row:
    author = map.getOrCreate(author_id, display_name)

    if book_id is not NULL:
        author.books.add(book_id, title, status)
```

Never instantiate a new `AuthorDto` per `JOIN` row; otherwise an author with three books appears three times.

### 5.2. Check a Non-Null Key to Distinguish Childless Parents

With `LEFT JOIN`, if `book_id` is a `NOT NULL` child key:
- `book_id IS NULL`: no matching book row.
- `book_id IS NOT NULL`: book row exists.

Never test `title IS NULL` if `title` is nullable or not a guaranteed existence key.

### 5.3. Child Filter in ON vs. WHERE?

To fetch all authors and only their published books:

```sql
SELECT
    a.author_id,
    a.display_name,
    b.book_id,
    b.title
FROM demo_authors AS a
LEFT JOIN demo_books AS b
    ON b.tenant_id = a.tenant_id
   AND b.author_id = a.author_id
   AND b.status = 'PUBLISHED'
WHERE a.tenant_id = $1
ORDER BY a.author_id, b.book_id;
```

Putting `b.status` in `ON` preserves authors who have no published books.

If you instead write:

```sql
WHERE a.tenant_id = $1
  AND b.status = 'PUBLISHED'
```

rows where `b.*` is `NULL` are filtered out; the `LEFT JOIN` behaves like an `INNER JOIN` for that predicate. Place predicates according to contract.

### 5.4. Tenant Must Be in the JOIN Condition

Because `author_id` is unique only within a tenant, writing:

```sql
ON b.author_id = a.author_id
```

is insufficient in multi-tenant tables. Include both tenant and author keys:

```sql
ON b.tenant_id = a.tenant_id
AND b.author_id = a.author_id
```

Enforce tenant scoping on the parent query and every batch/child query.

## 6. Fetching Children as a Set with IN

An alternative uses two fixed queries instead of $N$ queries:

Query 1 fetches parents:

```sql
SELECT author_id, display_name
FROM demo_authors
WHERE tenant_id = $1
ORDER BY author_id;
```

The application collects `author_id` values, then Query 2 fetches all books for those authors:

```sql
SELECT author_id, book_id, title, status
FROM demo_books
WHERE tenant_id = $1
  AND author_id = ANY($2::integer[])
ORDER BY author_id, book_id;
```

In PostgreSQL, `ANY(integer[])` takes a bound array. The application groups books by `author_id` in memory and attaches them to parents.

### 6.1. Set-Based Result Example

Parent query:

| author_id | display_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dũng |
| 5 | Hà |

Set-based child query:

| author_id | book_id | title |
| ---: | ---: | --- |
| 1 | 101 | Intro to SQL |
| 1 | 102 | Practical SQL |
| 1 | 103 | SQL Draft |
| 2 | 104 | Core Java |
| 2 | 105 | Advanced Java |
| 3 | 106 | Data Design |
| 4 | 107 | Private Manuscript |
| 4 | 108 | Archived Book |

Author 5 has no child rows, yet stays in the parent list because the application initializes its map/list from the first query.

### 6.2. Why Does IN/ANY Often Fit Well?

- The child query runs once for the whole parent set.
- Child rows do not duplicate parent columns on every row.
- Easy to project only required columns.
- Easy to group in application code.
- Easy to paginate parents independently before fetching children.

### 6.3. Empty Lists

If the parent query returns zero rows, skip the child query and return an empty list immediately. In PostgreSQL, `ANY(ARRAY[]::integer[])` matches zero rows, yet handling the empty branch explicitly in the application avoids depending on DBMS array syntax.

### 6.4. Very Large Lists

An `IN` clause with tens or hundreds of thousands of keys inflates query text/parameters, burdens the planner, and can hit driver limits. For huge sets:
- Split into bounded batches.
- Use array or table-valued parameters per DBMS.
- Use temporary/staging tables.
- `JOIN` against a populated key table.
- Or query directly against the parent predicate instead of round-tripping IDs.

Batching slashes query count compared to N+1 while still potentially using multiple batches—an intentional trade-off.

## 7. JOIN vs. IN/select-in: Choose by Result Shape

| Scenario | JOIN | IN/select-in |
| --- | --- | --- |
| One parent, one child (many-to-one/one-to-one) | Usually ideal | Works, though adds an extra query |
| Parent with small collection | Good, single round trip | Good, two queries and easy grouping |
| Parent with large collection | Repeats parent columns across many rows | Controls child rows more cleanly |
| Multiple collections at once | Prone to Cartesian explosion | Avoids cross-multiplication |
| Needs parent pagination | Must be careful not to limit joined rows | Easy to page parents then batch children |
| Needs single-statement snapshot | One JOIN is one statement | Multiple statements; check isolation |
| Needs summary DTO | JOIN/aggregate can be efficient | Can assemble in app |

There is no rule that "a JOIN is always better than two queries." The goal is reducing round trips **without generating bloated intermediate rows or duplicated payloads**.

## 8. N+1 When Fetching Counts or Aggregates per Parent

Suppose an endpoint displays how many published books each author has.

N+1:

```sql
SELECT author_id, display_name
FROM demo_authors
WHERE tenant_id = $1;
```

Then for each author:

```sql
SELECT COUNT(*)
FROM demo_books
WHERE tenant_id = $1
  AND author_id = $2
  AND status = 'PUBLISHED';
```

Replace with one aggregate:

```sql
SELECT
    a.author_id,
    a.display_name,
    COUNT(b.book_id) AS published_book_count
FROM demo_authors AS a
LEFT JOIN demo_books AS b
    ON b.tenant_id = a.tenant_id
   AND b.author_id = a.author_id
   AND b.status = 'PUBLISHED'
WHERE a.tenant_id = $1
GROUP BY a.tenant_id, a.author_id, a.display_name
ORDER BY a.author_id;
```

### 8.1. COUNT(*) vs. COUNT(child_key) in LEFT JOIN

For an author with no published books:
- `LEFT JOIN` still emits one parent row with `NULL` child columns.
- `COUNT(*)` counts that joined row as `1`.
- `COUNT(b.book_id)` ignores `NULL`, returning `0`.

Therefore, when counting children across a `LEFT JOIN`, use `COUNT(child.primary_key)` or a guaranteed `NOT NULL` child column.

### 8.2. Aggregate Independently Before Joining

When counting/summing across multiple child tables, pre-aggregate each child first:

```sql
SELECT
    a.author_id,
    a.display_name,
    COALESCE(x.published_book_count, 0) AS published_book_count,
    COALESCE(x.total_published_price, 0) AS total_published_price
FROM demo_authors AS a
LEFT JOIN (
    SELECT
        tenant_id,
        author_id,
        COUNT(*) AS published_book_count,
        SUM(price) AS total_published_price
    FROM demo_books
    WHERE status = 'PUBLISHED'
    GROUP BY tenant_id, author_id
) AS x
    ON x.tenant_id = a.tenant_id
   AND x.author_id = a.author_id
WHERE a.tenant_id = $1
ORDER BY a.author_id;
```

This prevents joining multiple detail tables directly and inflating counts before aggregation.

## 9. Correlated Subqueries and LATERAL

Not every parent/child query needs to pull child rows into the application.

### 9.1. Scalar Correlated Subquery

```sql
SELECT
    a.author_id,
    a.display_name,
    (
        SELECT COUNT(*)
        FROM demo_books AS b
        WHERE b.tenant_id = a.tenant_id
          AND b.author_id = a.author_id
          AND b.status = 'PUBLISHED'
    ) AS published_book_count
FROM demo_authors AS a
WHERE a.tenant_id = $1
ORDER BY a.author_id;
```

This is a single SQL statement. The optimizer can rewrite or execute the subquery in multiple ways; do not assume it executes like an application-level N+1 loop. Inspect the execution plan.

### 9.2. LATERAL for Top-N Children per Parent

Suppose an API needs the three newest books for each author:

```sql
SELECT
    a.author_id,
    a.display_name,
    b.book_id,
    b.title,
    b.published_at
FROM demo_authors AS a
LEFT JOIN LATERAL (
    SELECT book_id, title, published_at
    FROM demo_books AS b
    WHERE b.tenant_id = a.tenant_id
      AND b.author_id = a.author_id
      AND b.status = 'PUBLISHED'
    ORDER BY b.published_at DESC, b.book_id DESC
    LIMIT 3
) AS b ON TRUE
WHERE a.tenant_id = $1
ORDER BY a.author_id, b.published_at DESC, b.book_id DESC;
```

`LATERAL` lets the subquery reference the current row of `a`. It remains **one SQL statement**, though its plan may use nested loops/index scans under the hood. Efficiency depends on parent count, indexes, and the top-N limit.

### 9.3. LATERAL Is Not Magic

If the parent has millions of rows or each lateral subquery scans/sorts many children, the query stays expensive. Support it with an index like `(tenant_id, author_id, status, published_at DESC, book_id DESC)` and inspect `EXPLAIN`.

## 10. Window Functions for Top-N per Group

Another way is numbering children per author and filtering:

```sql
WITH ranked_books AS (
    SELECT
        b.tenant_id,
        b.author_id,
        b.book_id,
        b.title,
        b.published_at,
        ROW_NUMBER() OVER (
            PARTITION BY b.tenant_id, b.author_id
            ORDER BY b.published_at DESC, b.book_id DESC
        ) AS rn
    FROM demo_books AS b
    WHERE b.tenant_id = $1
      AND b.status = 'PUBLISHED'
)
SELECT
    a.author_id,
    a.display_name,
    rb.book_id,
    rb.title,
    rb.published_at
FROM demo_authors AS a
LEFT JOIN ranked_books AS rb
    ON rb.tenant_id = a.tenant_id
   AND rb.author_id = a.author_id
   AND rb.rn <= 3
WHERE a.tenant_id = $1
ORDER BY a.author_id, rb.rn;
```

`ROW_NUMBER()` resets per author partition. Place `rn <= 3` inside the `JOIN` condition to keep childless authors; placing it in `WHERE` drops them.

### 10.1. ROW_NUMBER, RANK, and DENSE_RANK

- `ROW_NUMBER`: assigns unique sequential numbers to every row, even on ties.
- `RANK`: tied rows share the same rank, leaving gaps afterward.
- `DENSE_RANK`: tied rows share the same rank with no gaps.

If the contract says **at most 3 rows per author**, `ROW_NUMBER() <= 3` fits. If it says "all rows in the top 3 distinct tiers, allowing more than 3 on ties," consider `RANK`/`DENSE_RANK`.

### 10.2. Top-N per Group: LATERAL vs. Window

| Approach | Advantage | Trade-off |
| --- | --- | --- |
| `LATERAL + LIMIT` | Easy to express per-parent top-N; can use per-parent index | Plan may repeat index scans per parent |
| Window + `ROW_NUMBER` | Single set-based pass; handy for multi-ranking | May process/sort the entire qualifying child set |
| `IN`/select-in then filter in app | Easy to code for small data | Overfetches children; app sorts/filters |
| $N$ queries per parent | Easy to write | Round trips grow linearly with $N$ |

Choose based on cardinality and actual query plans.

## 11. JSON Aggregation for Nested Structures

PostgreSQL can build JSON per author with their book list:

```sql
SELECT
    a.author_id,
    a.display_name,
    COALESCE(
        jsonb_agg(
            jsonb_build_object(
                'bookId', b.book_id,
                'title', b.title,
                'status', b.status
            )
            ORDER BY b.book_id
        ) FILTER (WHERE b.book_id IS NOT NULL),
        '[]'::jsonb
    ) AS books
FROM demo_authors AS a
LEFT JOIN demo_books AS b
    ON b.tenant_id = a.tenant_id
   AND b.author_id = a.author_id
WHERE a.tenant_id = $1
GROUP BY a.tenant_id, a.author_id, a.display_name
ORDER BY a.author_id;
```

Each author returns one row whose `books` field is a JSON array. Childless authors receive `[]`.

### 11.1. FILTER Avoids All-NULL Objects

Without filtering out childless `LEFT JOIN` rows, `jsonb_agg(jsonb_build_object(...))` creates an object with `null` fields. `FILTER (WHERE b.book_id IS NOT NULL)` excludes the `LEFT JOIN` placeholder row.

### 11.2. JSON Aggregation Shrinks Row Count but Can Inflate Row Width

One row holding a giant JSON array still consumes heavy RAM and network bandwidth. If one author has a million books, packing them into one `JSONB` value costs substantial resources. Fewer rows **does not mean a small payload**.

Use JSON aggregation when collections are bounded or APIs genuinely want nested JSON documents. For large exports, row streaming or batching fits better.

## 12. Joining Multiple Collections and Cartesian Explosion

This is a primary reason not to convert every N+1 into one `JOIN`.

Suppose each author has:
- 10 books.
- 8 awards.

Joining both collections simultaneously:

```sql
SELECT
    a.author_id,
    b.book_id,
    aw.award_id
FROM demo_authors AS a
LEFT JOIN demo_books AS b
    ON b.tenant_id = a.tenant_id
   AND b.author_id = a.author_id
LEFT JOIN demo_author_awards AS aw
    ON aw.tenant_id = a.tenant_id
   AND aw.author_id = a.author_id
WHERE a.tenant_id = $1;
```

One author with 10 books and 8 awards produces **10 × 8 = 80 rows**. Each book repeats 8 times; each award repeats 10 times. With several collections, intermediate rows explode by the product of cardinalities.

### 12.1. Effects of Cartesian Multiplication

- Parent/child data repeats many times.
- Network payload balloons.
- ORMs must deduplicate objects.
- Aggregates become wrong if counting/summing directly after the `JOIN`.
- Database sort/hash and memory usage spike.
- Response mapping gets complicated.

### 12.2. Solution: Aggregate Each Collection Separately

```sql
WITH book_summary AS (
    SELECT
        tenant_id,
        author_id,
        COUNT(*) AS book_count
    FROM demo_books
    GROUP BY tenant_id, author_id
),
award_summary AS (
    SELECT
        tenant_id,
        author_id,
        COUNT(*) AS award_count
    FROM demo_author_awards
    GROUP BY tenant_id, author_id
)
SELECT
    a.author_id,
    a.display_name,
    COALESCE(bs.book_count, 0) AS book_count,
    COALESCE(aw.award_count, 0) AS award_count
FROM demo_authors AS a
LEFT JOIN book_summary AS bs
    ON bs.tenant_id = a.tenant_id
   AND bs.author_id = a.author_id
LEFT JOIN award_summary AS aw
    ON aw.tenant_id = a.tenant_id
   AND aw.author_id = a.author_id
WHERE a.tenant_id = $1
ORDER BY a.author_id;
```

Each collection is aggregated before joining, avoiding cross-multiplication of detail rows.

### 12.3. Solution: Select-In per Collection

One query for authors, one query for books by author IDs, and one query for awards by author IDs. That is a fixed 3 batched queries rather than `1 + N + N`. The application groups each set cleanly.

This is often the clearest choice when a response needs multiple independent collections.

### 12.4. ORMs May Call This Multiple-Bag Fetch

Some ORMs restrict fetch-joining multiple collections at once or suffer Cartesian explosion. Instead of forcing an ORM to join everything, use projections, batch fetching, or split/select-in queries per framework.

## 13. Batch Fetching: Reducing N+1 to 1 + Batch Count

With 1,000 parents and batch size 100:
- Parent query: 1.
- Child queries: 10 batches.
- Total: 11 instead of 1,001.

Batch fetching is not necessarily a single query, yet bounds query count by batch count instead of parent count.

### 13.1. PostgreSQL with ANY Array

```sql
SELECT author_id, book_id, title
FROM demo_books
WHERE tenant_id = $1
  AND author_id = ANY($2::integer[])
ORDER BY author_id, book_id;
```

The application slices author IDs into groups of up to 500 or 1,000 depending on workload. Each group runs one query. Batch size must account for parameter limits, row counts, and payload size.

### 13.2. ORM Batch Fetching

Hibernate offers `@BatchSize` or `hibernate.default_batch_fetch_size` to batch lazy loads depending on mapping/query. When accessing one entity's relation, the ORM fetches a batch of keys instead of issuing one query per entity.

Conceptual example:

```java
@OneToMany(mappedBy = "author", fetch = FetchType.LAZY)
@BatchSize(size = 50)
private List<Book> books;
```

Exact syntax and effectiveness depend on Hibernate version and mappings. Batch fetching reduces N+1 without necessarily becoming one single query. Inspect emitted SQL and batch counts.

### 13.3. Subselect Fetching

Some ORMs support fetching a collection for all loaded parents in a single subselect query based on the original parent query. This can reduce queries, though it depends on the initial query, session state, and framework. Measure on your exact use case.

### 13.4. Oversized Batches Also Carry Cost

A huge batch can:
- Create giant `IN` lists/arrays.
- Return too many child rows.
- Spike heap and mapping time.
- Degrade query plans.
- Produce a single overly heavy DB request.

Size batches based on children-per-parent distribution, not just parent count.

## 14. Choosing Fetch Strategies in ORMs

### 14.1. JPA/Hibernate: JOIN FETCH

When an endpoint always needs authors and books:

```java
@Query("""
    select distinct a
    from Author a
    left join fetch a.books
    where a.tenantId = :tenantId
    order by a.id
    """)
List<Author> findAuthorsWithBooks(@Param("tenantId") int tenantId);
```

`JOIN FETCH` instructs the ORM to load the relation in the query. `distinct` helps deduplicate parent entities in some handlers, though SQL still returns multiple rows per collection. Exact behavior and syntax depend on the JPA provider/version.

**Never carelessly combine collection fetch joins with pagination.** The ORM may have to fetch all rows and paginate in memory, log warnings, or produce unexpected results depending on the provider. Paginate parents first, then batch-fetch collections.

### 14.2. EntityGraph

JPA `EntityGraph` declares which relations to load for a use case without marking relations globally `EAGER`. Still, providers may execute it via `JOIN`s or extra queries. An `EntityGraph` specifies a fetch plan, not a guaranteed SQL count.

### 14.3. DTO Projections

If an endpoint only needs `author_id`, `display_name`, and `book_count`, query a DTO projection instead of hydrating full entity graphs:

```java
public record AuthorSummary(
    Integer authorId,
    String displayName,
    Long publishedBookCount
) {}
```

The SQL aggregate in Section 8 maps directly into this DTO, avoiding loading collections when only counts are needed.

### 14.4. Hibernate Statistics and SQL Logging

Enable statistics in appropriate environments to inspect:
- Query executions.
- Entity fetches/loads.
- Collection fetches/loads.
- Second-level cache hits/misses.
- Session metrics.

SQL logging reveals repeated patterns, yet sensitive bind logging must be controlled. Never enable verbose parameter logging in production without PII/secret safeguards.

### 14.5. Django: select_related and prefetch_related

Django ORM:
- `select_related()` generally uses a `JOIN` for `ForeignKey`/`OneToOne` relations.
- `prefetch_related()` runs a separate query for related sets and joins in Python, suited for multi-row collections.

Example:

```python
authors = (
    Author.objects
    .filter(tenant_id=tenant_id)
    .prefetch_related("books")
)
```

This normally executes one query for authors and one query for books across those authors, rather than one book query per author. `select_related("profile")` fits single-valued relations. Inspect SQL and query counts for your exact version/query.

### 14.6. SQLAlchemy: joinedload and selectinload

SQLAlchemy provides:
- `joinedload()` to eager-load via `JOIN`.
- `selectinload()` to load relations via one or more batched `IN` queries by parent keys.

Example:

```python
stmt = (
    select(Author)
    .where(Author.tenant_id == tenant_id)
    .options(selectinload(Author.books))
)
authors = session.scalars(stmt).all()
```

`selectinload` is often ideal for collections because it avoids duplicating parent rows in the primary result. For many parents or bind parameter limits, the ORM chunks into batches. Inspect the generated SQL.

### 14.7. Entity Framework Core: Include and Split Queries

EF Core uses `Include` for navigation properties. Across multiple collections, a single `JOIN` can trigger Cartesian explosion; `AsSplitQuery()` splits into multiple queries per framework mechanics. Split queries prevent cross-multiplication at the cost of extra round trips and potential data drift between statements unless wrapped in suitable isolation.

### 14.8. Never Default Every Relation to EAGER

A relation needed only on a few screens should be loaded per use case. Global `EAGER` forces unrelated endpoints to pull unnecessary rows. Pick fetch plans per use case.

## 15. GraphQL DataLoader and Batch Resolvers

N+1 frequently hits GraphQL when per-parent resolvers call repositories individually:

```text
Query.authors
  -> returns N authors
  -> Author.books resolver runs N times
  -> each queries books WHERE author_id = ?
```

One solution is **DataLoader**: collect requested keys within a tick/batch, query once via `IN`/`ANY`, and return results matching the original key order.

Model:

```text
Resolver author 1 -> loader.load(1)
Resolver author 2 -> loader.load(2)
Resolver author 3 -> loader.load(3)
                 |
                 v
          DataLoader collects [1,2,3]
                 |
                 v
     SELECT ... WHERE author_id = ANY(...)
                 |
                 v
       Map results by author_id
                 |
                 v
        Resolve each Promise by key
```

### 15.1. DataLoader Must Preserve Input Key Order

The batch function receives a key list and must return one entry **for each key in the exact same order**, even for childless keys. SQL `IN` does not guarantee output matches input order. Group/map results and construct the output array by iterating the input keys.

### 15.2. DataLoader Caches Must Be Scoped

DataLoader caches should normally be request-scoped so permissions/data never leak across users/tenants or linger stale. If using a global cache, design keys, tenants, authorization, and invalidation explicitly.

### 15.3. Batch Limits

If a GraphQL query requests tens of thousands of parents, DataLoader must cap batch or page sizes. Querying 100,000 keys at once is not automatically optimal.

## 16. Paginate Parents First, Then Load Children as a Set

A common mistake is joining parent/child and applying `LIMIT 20` to the flattened rows:

```sql
SELECT a.author_id, a.display_name, b.book_id, b.title
FROM demo_authors AS a
LEFT JOIN demo_books AS b
    ON b.tenant_id = a.tenant_id
   AND b.author_id = a.author_id
WHERE a.tenant_id = $1
ORDER BY a.author_id, b.book_id
LIMIT 20;
```

Here `LIMIT` caps **20 joined rows**, not 20 authors. If the first author has many books, the page may contain only a handful of authors.

### 16.1. Slice the Parent Page First

```sql
WITH author_page AS (
    SELECT tenant_id, author_id, display_name
    FROM demo_authors
    WHERE tenant_id = $1
    ORDER BY author_id
    LIMIT $2 OFFSET $3
)
SELECT
    p.author_id,
    p.display_name,
    b.book_id,
    b.title
FROM author_page AS p
LEFT JOIN demo_books AS b
    ON b.tenant_id = p.tenant_id
   AND b.author_id = p.author_id
ORDER BY p.author_id, b.book_id;
```

Here `LIMIT` applies first to `demo_authors`. The joined output can still exceed page size because authors have multiple books, yet the **parent count per page** stays exact.

### 16.2. Two Select-In Queries After Paging

Alternative:
1. Query the author page.
2. If empty, return immediately.
3. Query books for all author IDs on that page via `ANY`/`IN`.
4. Group books by `author_id`.

This gives cleaner DTO control and avoids duplicate parent rows. Consider snapshot consistency between the two queries.

### 16.3. Parent/Child Keyset Pagination

When paging authors with keyset:
- Fetch the next author IDs by `(created_at, author_id)` or a stable sort key.
- Query books for that page's author IDs.
- Return the cursor from the last parent on the page, not the last child.

The page cursor must represent **the paginated entity**. Deriving an author cursor from a book row breaks pagination semantics.

## 17. Consistency Between Parent and Child Queries

A single-statement `JOIN` sees data from one statement snapshot per DBMS isolation semantics. Select-in uses multiple statements:

1. Query authors.
2. Query books by author IDs.

If data mutates between the two queries, the response may combine an older parent state with a newer child state.

### 17.1. Read Committed and Multiple Statements

In default PostgreSQL `READ COMMITTED`, each statement takes a fresh snapshot. A book inserted after the authors query and before the books query can appear in the response; a book deleted between them can vanish.

This is often acceptable for "near-real-time" list views, yet violates contracts requiring a single consistent point-in-time snapshot.

### 17.2. Repeatable Read or Snapshot Transactions

When batch queries must agree on one snapshot, use appropriate isolation. PostgreSQL `REPEATABLE READ` holds one snapshot across statements in the transaction, though long transactions hold connections/snapshots longer and carry operational cost.

Never hold transactions open across user interactions or slow HTTP flows without clear design.

### 17.3. Alternatives: Single Statement or Materialized Results

Use a single `JOIN`/CTE/aggregate statement for statement-level snapshot consistency. For large reports/exports, a materialized/snapshot job dataset may fit better.

### 17.4. Not Every Endpoint Needs Strict Snapshots

A standard list page can tolerate fresh updates between requests. What matters is stating the contract clearly:
- Can new data appear while paging?
- Can rows duplicate or skip if sort keys mutate?
- Must exports reflect an exact point in time?
- Which watermark governs incremental sync?

## 18. Indexes for Set-Based Queries

Set-based queries still require proper indexes.

For the lab:
```sql
CREATE INDEX idx_demo_books_tenant_author
ON demo_books (tenant_id, author_id);

CREATE INDEX idx_demo_books_tenant_author_status
ON demo_books (tenant_id, author_id, status);

CREATE INDEX idx_demo_books_top_published
ON demo_books (
    tenant_id,
    author_id,
    published_at DESC,
    book_id DESC
)
WHERE status = 'PUBLISHED';

CREATE INDEX idx_demo_reviews_tenant_book
ON demo_reviews (tenant_id, book_id);
```

### 18.1. Foreign Key / Filter Indexes

If queries typically filter:

```sql
WHERE tenant_id = ?
  AND author_id = ?
```

an index starting with `(tenant_id, author_id)` usually fits well. For status filters, consider adding `status` depending on workload.

### 18.2. Top-N Indexes

Per-author top-N queries sort by `published_at DESC, book_id DESC`. A partial index with `WHERE status = 'PUBLISHED'` can reduce scanned rows when suited to the workload and planner.

### 18.3. Never Create an Index per Query Fingerprint

Indexes:
- Consume disk space.
- Slow down `INSERT`/`UPDATE`/`DELETE`.
- Consume buffer cache.
- Give the planner extra choices without necessarily helping.
- Incur maintenance and vacuum overhead.

Measure frequent queries, selectivity, write rates, and index usage before adding indexes.

## 19. Using EXPLAIN to Evaluate Set-Based Choices

Compare `JOIN`:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    a.author_id,
    a.display_name,
    b.book_id,
    b.title
FROM demo_authors AS a
LEFT JOIN demo_books AS b
    ON b.tenant_id = a.tenant_id
   AND b.author_id = a.author_id
WHERE a.tenant_id = 10
ORDER BY a.author_id, b.book_id;
```

and select-in child query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT author_id, book_id, title
FROM demo_books
WHERE tenant_id = 10
  AND author_id = ANY(ARRAY[1,2,3,4,5]::integer[])
ORDER BY author_id, book_id;
```

### 19.1. Metrics to Inspect

- Actual rows per node.
- Estimated vs. actual rows.
- Loops (especially on nested loops).
- Shared/local/temp buffers.
- Sort method and disk spills.
- Planning time / execution time.
- Rows removed by filter.
- Index scan / bitmap / seq scan.
- Total query count and duration across the whole request.

### 19.2. One Statement Does Not Mean One Physical Lookup

A `JOIN` may use a Nested Loop executing an inner index scan multiple times. That is an internal database plan, not N+1 network round trips from the application. A nested loop can be very fast when the outer set is small and the inner index is selective. Never confuse `loops=N` in `EXPLAIN` with N+1 application queries.

### 19.3. Many Fast Queries Still Add Up

If each child query takes 1 ms yet runs 300 times, total database and network time is still substantial. Measure total request query count and DB time, not only single-statement slow-query logs.

### 19.4. One Big Query Can Have a Bad Plan

A set-based rewrite can trigger a huge hash join, sort spill, or Cartesian multiplication. Compare:
- Are results correct?
- Did total rows/bytes shrink?
- How much did query count drop?
- Did DB CPU/buffers go up or down?
- How did app heap/CPU change?
- How did tail latency and concurrency behave?

## 20. Automated Tests to Prevent N+1 Regressions

A test checking only JSON response correctness will miss 101 queries running instead of 2.

### 20.1. Asserting Query Counts

In integration tests, tools include:
- Hibernate Statistics.
- DataSource proxies/interceptors.
- JDBC instrumentation.
- SQLAlchemy event listeners.
- Django `assertNumQueries`.
- EF Core command logging/interceptors.
- Query tracing or test database metrics.

Django example:

```python
with self.assertNumQueries(2):
    response = self.client.get("/authors")
```

The count `2` applies to a specific implementation: querying authors and prefetching books. If middleware/auth/setup runs extra queries, scope the assertion to the target operation or use dedicated query counters.

### 20.2. Test with Varying Parent Counts

A great test runs with 1 author and then 20 authors:
- If query count jumps from 2 to 21, N+1 has crept in.
- If query count stays 2 (or scales by defined batch size), the fetch strategy holds.

Avoid brittle hardcoded counts if a valid implementation uses 2 or 3 queries. Protect the core invariant: **query count must not grow linearly with parent count**.

### 20.3. Test Childless Parents

Verify `LEFT JOIN`/select-in still returns parents with empty collections. Test author 5 (no books) and author 4 (no published books).

### 20.4. Test Duplicates and Multiple Collections

Create an author with:
- 3 books.
- 4 awards.
- 2 tags.

Verify:
- Books/awards/tags are never duplicated.
- Counts are not multiplied.
- DTO contains each child exactly once.
- Response size stays bounded.

### 20.5. Test Tenant Isolation

Data has `author_id=1` in both tenant 10 and tenant 20. Child queries must bind both `tenant_id` and `author_id`; verify tenant 20's book never leaks into tenant 10's author.

### 20.6. Query Count Tests Are Not Load Performance Tests

Two queries returning millions of rows can be slower than 100 tiny queries on tiny data. Query count is necessary, not sufficient. Benchmark cardinality, row width, bytes, and execution plans.

## 21. An N+1 Diagnosis Workflow

### Step 1 — Pick a Slow Request Showing Repetition

Use tracing/APM or logs to find endpoints with:
- Many SQL spans.
- Repeated identical query fingerprints.
- Many repository calls for the same relation.
- High DB time percentage.

### Step 2 — Link Queries to Code Paths

Locate:
- Loops calling repositories/DAOs.
- Serializers touching lazy properties.
- GraphQL resolvers.
- DTO mappers reading relations.
- Templates/rendering code calling getters.
- Callbacks/event handlers issuing queries.

### Step 3 — Clarify Data Shape

Ask:
- Which parents are needed?
- Which children?
- Counts only, or full child rows?
- Multiple collections?
- Top-N per parent?
- Parent pagination?
- Snapshot requirements?

### Step 4 — Choose the Strategy

- `JOIN` for single relations or small collections.
- Select-in/`IN`/`ANY` for collections over a parent set.
- Aggregates when only counts/sums are needed.
- `LATERAL`/windows for top-N per parent.
- Batch fetching when supported by ORM/driver for large sets.
- Jobs/streams for high-volume reads.

### Step 5 — Rewrite and Verify Semantics

Check:
- Childless parents.
- Status-filtered children.
- Tenant/authorization boundaries.
- `NULL`s.
- Duplicates.
- Ordering.
- Pagination.
- Snapshots/concurrency.

### Step 6 — Re-Measure the Full Request

Measure query count, total DB time, rows/bytes, app mapping, heap/GC, p95/p99, and pool usage. A single query is not an end in itself.

## 22. Quick Selection by Scenario

| Need | Usually suitable choice | Watch out for |
| --- | --- | --- |
| Parent + one child | `JOIN` | `NULL` / `LEFT` vs `INNER` |
| Parent + small collection | `JOIN` or select-in | Duplicate parent rows |
| Parent + multiple collections | Select-in or separate aggregates | Cartesian explosion |
| Only child count needed | `GROUP BY`/aggregate/subquery | `COUNT(*)` with `LEFT JOIN` |
| Top 3 children per parent | `LATERAL` or `ROW_NUMBER` | Index/sort cardinality |
| Paged parents and collections | Page parents first, select-in children | Never `LIMIT` joined rows directly |
| GraphQL nested resolvers | DataLoader / batch resolver | Batch ordering / cache scope |
| ORM lazy collections | `EntityGraph`/join fetch/batch/select-in | `EAGER` does not guarantee 1 query |
| Large export | Cursor/stream/batch | Connection/transaction lifetime |
| Large ID set | Array/table-valued/staging/chunk | Parameter limits, giant `IN` |
| Summary report | Aggregate/materialized summary | Query may still scan heavily |

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only server-wide query totals | Cannot spot which request has N+1 | Trace per request/job |
| Reusing `PreparedStatement` and thinking N+1 is fixed | Still executes $N$ times | Batch/set-based queries |
| Enabling `EAGER` on every relation | Unneeded queries on other endpoints | Fetch plans per use case |
| Using `JOIN` for all collections | Cartesian explosion | Select-in or separate aggregates |
| `INNER JOIN` when childless parents needed | Drops childless parents | `LEFT JOIN` |
| Child filter in `WHERE` after `LEFT JOIN` | Accidentally drops parents | Put in `ON` when appropriate |
| `COUNT(*)` on `LEFT JOIN` | Counts placeholder rows | `COUNT(child PK)` |
| Joining two collections then `COUNT` | Multiplied counts | Pre-aggregate or separate queries |
| Using `DISTINCT` to hide duplicates | Costly sort/hash, masks join bug | Fix cardinality/mapping |
| `LIMIT` after collection `JOIN` | Fewer parents on page than requested | Page parents first |
| Joining only on `author_id` | Cross-tenant data leak | Join on tenant key too |
| Fetching all children for top-3 | Overfetching | `LATERAL`/window |
| Oversized batches | Giant `IN`/query/payload | Measure and chunk |
| Undersized batches | Still too many round trips | Tune batch size |
| Global DataLoader cache | Leaks tenants / stale data | Request-scoped cache |
| Testing only response correctness | N+1 silently returns | Query count tests |
| Testing only query counts | One huge query is still expensive | Test rows/bytes/plans/load |
| Long transaction to snapshot all pages | Holds connections/snapshots long | Designed snapshots/jobs |
| Ignoring consistency across select-in queries | Response mixes timestamps | Isolation/contract |
| Assuming correlated subquery is N+1 | Misunderstands optimizer | Inspect `EXPLAIN` |
| Seeing `Nested Loop loops=N` and calling it N+1 | Confuses DB plan with round trips | Distinguish SQL executions from plan loops |
| ORM fetch-join with collection pagination | Wrong paging / in-memory paging | Page parents then batch children |
| Running serializer after session closes | Lazy-loading failure or stray queries | DTO projections / fetch plans |
| Missing tenant filter in child query | Exposes another tenant's data | Scope every query |
| Chasing query count as sole goal | Produces monster queries | Optimize total cost |

## 24. Practice Exercises

Exercises use `demo_authors`, `demo_books`, and `demo_reviews` in the same PostgreSQL session that created them. For ORM/JDBC runs, recreate the dataset on the appropriate connection/schema.

### Exercise 1 — Counting N+1

An endpoint loads 80 authors, then loads each author's books separately. Calculate total queries. If each author also loads review count separately, how does the total change?

### Exercise 2 — Spotting in Logs

A trace shows one `SELECT` on authors and 50 `SELECT`s on books with identical fingerprints and varying `author_id`s. Explain why this signals N+1.

### Exercise 3 — PreparedStatement Reuse

A JDBC `PreparedStatement` is created once and executed 100 times in a loop. Why is this still N+1 even though 100 statement objects were not created?

### Exercise 4 — LEFT JOIN

Write a query returning all tenant 10 authors and their books. Prove author 5 still appears with `book_id` `NULL`.

### Exercise 5 — INNER vs. LEFT

Replace `LEFT JOIN` with `INNER JOIN`. Which author disappears? When is that behavior right?

### Exercise 6 — Child Filter in ON

Fetch all authors and only `PUBLISHED` books. Place the predicate in `ON`. Then move it to `WHERE` and explain the difference.

### Exercise 7 — Mapping JOIN Rows to DTOs

Write pseudocode using a `Map` keyed by `author_id` to group multiple rows into one `AuthorDto` with a `books` list. Avoid creating duplicate parents.

### Exercise 8 — Select-In

Fetch authors first, then use `author_id = ANY($2::integer[])` to fetch books. Group children by `author_id`. How many queries run in total?

### Exercise 9 — Empty Lists

If the authors query returns zero rows, how should select-in handle it? Why avoid constructing `IN ()`?

### Exercise 10 — Many IDs

Suppose there are 50,000 author IDs. Compare one array, chunked `IN`, temporary tables, and joining a staging table. Which limits should be measured?

### Exercise 11 — Count per Parent

Write one query returning each author and their `PUBLISHED` book count. Why use `COUNT(b.book_id)` instead of `COUNT(*)`?

### Exercise 12 — Aggregate Before JOIN

An author has books and awards. Write CTEs aggregating each collection separately before joining. Why does this prevent cross-multiplication?

### Exercise 13 — Correlated Subquery

Write a scalar subquery counting each author's books. Why is this one SQL statement even though the subquery references the outer row? Which plan details should you check?

### Exercise 14 — LATERAL Top-N

Fetch the three newest published books per author using `LEFT JOIN LATERAL`. Keep authors with zero published books.

### Exercise 15 — Window Top-N

Write `ROW_NUMBER` partitioned by `tenant_id, author_id`, filtering `rn <= 3`. Compare with `LATERAL`.

### Exercise 16 — Rank Ties

If two books share the exact same `published_at`, what tie-breaker does `ROW_NUMBER` need for deterministic order? When does `RANK` fit better?

### Exercise 17 — JSON Aggregate

Build a JSON array of books per author. Use `FILTER` to exclude `NULL` child rows from `LEFT JOIN`. What value does a childless author receive?

### Exercise 18 — Large JSON Payloads

An author has 100,000 books. Why can a single SQL row containing a huge JSON array still cause memory/network trouble?

### Exercise 19 — Cartesian Explosion

An author has 10 books and 8 awards. How many rows does joining both collections generate? With 5 more tags, how many theoretical rows can arise?

### Exercise 20 — Parent Pagination

Write a CTE fetching page 2 of authors, then `LEFT JOIN` books. Why must `LIMIT` sit inside the parent CTE?

### Exercise 21 — ORM Lazy Loading

Find a `LAZY` relation in a sample entity. Write a service loop accessing the relation and explain the emitted queries. Propose a fetch plan for the endpoint.

### Exercise 22 — JPA Fetch Join

Write a `LEFT JOIN FETCH` query for authors/books. Why can collection fetch joins plus pagination cause problems?

### Exercise 23 — Batch Fetch

Configure batch size in your ORM. Measure query counts with 1, 20, and 100 parents. Why does query count scale by batch count instead of parent count?

### Exercise 24 — DataLoader

Write a batch function accepting a list of author IDs, querying books as a set, and returning results in exact input key order. Handle childless authors.

### Exercise 25 — Snapshot Consistency

Simulate inserting a book between the authors query and books query under `READ COMMITTED`. Compare with a `REPEATABLE READ` transaction. What is the cost of long transactions?

### Exercise 26 — EXPLAIN

Run `EXPLAIN ANALYZE` for `JOIN` and select-in. Compare actual rows, loops, buffers, and execution time. Why does `Nested Loop loops=N` not mean the application sent $N$ queries?

### Exercise 27 — Query Count Test

Write an integration test ensuring an endpoint returning 20 authors does not fire 21 queries. Keep the test flexible enough for valid 2–3 query implementations.

### Exercise 28 — Tenant Isolation

Data has `author_id=1` in tenants 10 and 20. Write `JOIN` and select-in queries ensuring tenant 20's book never appears in tenant 10's response.

### Exercise 29 — Data Skew

Create one author with thousands of books while all other authors have one book. Compare `JOIN`, select-in, and JSON aggregation. Which metrics guide strategy selection?

### Exercise 30 — Complete Endpoint Design

Design an `/authors` API returning:
1. Author page scoped to authenticated tenant.
2. Display name and published book count.
3. Up to 3 newest books per author.
4. Deterministic pagination.
5. Zero N+1 queries.
6. No Cartesian explosion when adding awards.
7. Query-count tests and load tests.
8. Proper indexes.
9. Documented snapshot semantics.
10. Projection capping columns/bytes.
11. DTO mapping without duplicate parents.
12. `EXPLAIN` and per-request metrics.

## 25. Deployment Checklist

### Detection
- [ ] Are traces/query counts tracked per request or job?
- [ ] Do repeated query fingerprints fire per parent?
- [ ] Is lazy loading triggered inside loops or serializers?
- [ ] Do resolvers/repositories query key by key?
- [ ] Have total DB time, rows, and bytes been measured?

### Strategy Selection
- [ ] Is only a single relation or a collection needed?
- [ ] Does `JOIN` duplicate parent rows?
- [ ] Do multiple collections cross-multiply?
- [ ] Are only counts/sums needed rather than all children?
- [ ] Can per-parent top-N use `LATERAL`/windows?
- [ ] Does select-in/batch fit cardinality?
- [ ] Is parent pagination applied before loading collections?

### Correctness
- [ ] Does `LEFT` vs `INNER JOIN` match contract?
- [ ] Are child predicates placed properly in `ON`/`WHERE`?
- [ ] Is the tenant key included in `JOIN`s and child queries?
- [ ] Does `COUNT` target a `NOT NULL` child column?
- [ ] Does ordering include a unique tie-breaker?
- [ ] Are duplicate/empty collections handled?
- [ ] Is snapshot consistency across multiple statements understood?

### Operations
- [ ] Do query-count tests guard against N+1?
- [ ] Was `EXPLAIN` checked on representative data?
- [ ] Do indexes support filters and sort order?
- [ ] Are batch sizes and ID lists capped?
- [ ] Is ORM persistence context bloat prevented?
- [ ] Does logging avoid exposing PII?
- [ ] Are p95/p99, rows/bytes, pool wait, and memory measured?

## 26. Strategy Selection Diagram

```text
             NEED TO LOAD PARENT + RELATED DATA
                             |
                             v
                   Need only scalar/count?
                      /             \
                    Yes              No
                    |                 |
                    v                 v
             Aggregate/subquery   Need collection?
                                  /             \
                                Yes              No
                                |                 |
                                v                 v
                      Multiple collections?   JOIN single relation
                          /          \
                        Yes           No
                        |              |
                        v              v
                 Select-in/separate  JOIN or select-in?
                 aggregates          by cardinality/plan
                        |              |
                        +------+-------+
                               |
                               v
                  Paginating parents?
                               |
                               v
                   Page parents before children
                               |
                               v
                  Need top-N per parent?
                         /          \
                       Yes           No
                       |              |
                       v              v
                 LATERAL/window   JOIN/select-in
                               |
                               v
             Query count + rows/bytes + EXPLAIN + tests
```

## 27. Summary

N+1 arises when one query fetches a parent set and the application issues additional queries per parent for relations or extra attributes. It is frequently hidden behind lazy loading, ORM mappings, serializers, or GraphQL resolvers. The clearest signal is a repeated query fingerprint within one request whose execution count scales with parent count. Reusing a `PreparedStatement` does not solve N+1 if the statement still executes $N$ times.

Set-based queries come in several forms. **`JOIN`** fits controlled single relations and small collections; **`IN`/`ANY`/select-in** fetches collections across a parent set without duplicating parent rows; **aggregates** work when only counts/sums are needed; **correlated subqueries** express scalar lookups in one statement; **`LATERAL`/window functions** solve per-group top-N; **batch fetching/DataLoader** groups relation lookups into batched queries. ORMs provide fetch joins, entity graphs, select-in, prefetch, and split queries, yet you must inspect the generated SQL.

Never chase "one query at all costs." Joining multiple collections triggers Cartesian explosion; `LIMIT` after `JOIN` mis-paginates parents; aggregating after multiplying joins corrupts counts; multiple select-in queries can observe different snapshots; an oversized batch can overload both database and application. Weigh **cardinality, row width, query count, intermediate rows, bytes, indexes, transactions, and consistency** together.

When spotting a slow endpoint, correlate SQL to the request, identify repeated queries, determine the exact data needed, and select a fetch strategy matching the use case. After rewriting, verify childless parents, duplicates, tenant isolation, pagination, snapshots, and query counts; inspect `EXPLAIN` alongside end-to-end request metrics. Sound design cuts round trips while keeping result sets compact, accurate, and predictable as data scales.
