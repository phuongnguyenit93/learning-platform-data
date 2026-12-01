# Keyset Pagination with Continuation Predicates

## 1. The Problem: Fetching the Next Page in an Ordered List

Suppose an application displays a list of published articles, newest first. Users view three articles at a time and click **“Load more”** to fetch the next batch. In SQL, the query must answer two questions:

1. **What ordering determines each row's position?**
2. **Immediately after which row does the next page start?**

The familiar approach uses `LIMIT` paired with `OFFSET`:

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
ORDER BY published_at DESC, article_id DESC
LIMIT 3 OFFSET 3;
~~~

The statement above skips the first three rows and takes the next three. Yet as data grows or rows are inserted/deleted between API calls, `OFFSET` can end up scanning/skipping many rows, and numeric row positions shift easily.

**Keyset pagination**, also known as **seek pagination** or **cursor-based pagination** in some APIs, uses **the sort key values of the last row from the previous page** to locate subsequent rows:

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (
      published_at < :last_published_at
      OR (
          published_at = :last_published_at
          AND article_id < :last_article_id
      )
  )
ORDER BY published_at DESC, article_id DESC
LIMIT :page_size;
~~~

Here:

- `:last_published_at` and `:last_article_id` are **query parameters** representing the sort keys of the last returned row.
- `WHERE` holds the **continuation predicate**: selecting rows that come *after* the last seen position in display order.
- `ORDER BY` keeps using the **exact same sort keys and directions** as the previous page.
- `LIMIT` caps how many rows to return for the next call.

In PostgreSQL, MySQL, and SQLite, `LIMIT` is standard; SQL Server typically uses `OFFSET ... FETCH` or `TOP`, while modern standard SQL provides `FETCH FIRST n ROWS ONLY`. **The continuation predicate principle stays identical**, even when row-limiting syntax varies across DBMSs.

> Most important takeaway: keyset pagination relies on **position within the data's sort order**, rather than a count of preceding rows.

## 2. Sample Data: Rows Sharing the Same Publication Timestamp

The primary examples below use PostgreSQL-compatible syntax. For easy comparison, all timestamps in the data share the same time representation; timezone conversions are outside this lesson's scope.

~~~sql
CREATE TABLE articles (
    article_id   BIGINT PRIMARY KEY,
    title        VARCHAR(100) NOT NULL,
    category     VARCHAR(30) NOT NULL,
    status       VARCHAR(20) NOT NULL,
    published_at TIMESTAMP NOT NULL
);

INSERT INTO articles (
    article_id, title, category, status, published_at
)
VALUES
    (101, 'SQL A',     'SQL',  'PUBLISHED', TIMESTAMP '2026-11-14 09:30:00'),
    (102, 'SQL B',     'SQL',  'PUBLISHED', TIMESTAMP '2026-11-14 09:30:00'),
    (103, 'SQL C',     'SQL',  'PUBLISHED', TIMESTAMP '2026-11-14 09:25:00'),
    (104, 'SQL D',     'SQL',  'PUBLISHED', TIMESTAMP '2026-11-14 09:25:00'),
    (105, 'Java A',    'JAVA', 'PUBLISHED', TIMESTAMP '2026-11-14 09:20:00'),
    (106, 'SQL E',     'SQL',  'PUBLISHED', TIMESTAMP '2026-11-14 09:15:00'),
    (107, 'SQL Draft', 'SQL',  'DRAFT',     TIMESTAMP '2026-11-14 09:10:00'),
    (108, 'SQL F',     'SQL',  'PUBLISHED', TIMESTAMP '2026-11-14 09:05:00'),
    (109, 'SQL G',     'SQL',  'PUBLISHED', TIMESTAMP '2026-11-14 09:00:00'),
    (110, 'SQL H',     'SQL',  'PUBLISHED', TIMESTAMP '2026-11-14 08:55:00');
~~~

Business requirements:

- Return only articles with `status = 'PUBLISHED'` and `category = 'SQL'`.
- Newer articles first; if two articles share `published_at`, larger `article_id` first.
- Each page contains **at most three articles**.

All eight matching rows sorted properly are:

| Position | article_id | title | published_at |
| ---: | ---: | --- | --- |
| 1 | 102 | SQL B | 09:30:00 |
| 2 | 101 | SQL A | 09:30:00 |
| 3 | 104 | SQL D | 09:25:00 |
| 4 | 103 | SQL C | 09:25:00 |
| 5 | 106 | SQL E | 09:15:00 |
| 6 | 108 | SQL F | 09:05:00 |
| 7 | 109 | SQL G | 09:00:00 |
| 8 | 110 | SQL H | 08:55:00 |

Every timestamp in the table above falls on `2026-11-14`. The Java article and the SQL draft are excluded because they do not satisfy the filter.

Notably, there are **two tied-timestamp pairs**: IDs 102/101 and IDs 104/103. This shows precisely why **sorting solely by `published_at` is insufficient**.

## 3. Prerequisite: A Completely Deterministic Order

### 3.1. ORDER BY Without a Tie-Breaker Risks Skipping or Duplicating Rows

If you sort only by:

~~~sql
ORDER BY published_at DESC
~~~

then the two rows at `09:25:00` have no guaranteed relative order. The DBMS can return ID 104 before ID 103 or vice versa depending on the execution plan.

If you fetch page 1, save only `last_published_at = '2026-11-14 09:25:00'`, and run:

~~~sql
WHERE published_at < TIMESTAMP '2026-11-14 09:25:00'
~~~

then any row at `09:25:00` that did not appear on the previous page **gets skipped**.

Changing `<` to `<=` causes rows at that exact timestamp that were already shown to be returned again on the next page, **causing duplicates**.

The solution is to establish a **total order** by adding a unique key:

~~~sql
ORDER BY published_at DESC, article_id DESC
~~~

Because `article_id` is the primary key, no two rows can share an identical `(published_at, article_id)` pair. When two articles share the same timestamp, the ID establishes a stable order.

**Design rule:** every column affecting `ORDER BY` must be reflected accurately in the continuation predicate; the sort key set should distinguish every row. If the business key is not unique, append a unique identifier as the final criterion.

### 3.2. A Single Unique Key Sometimes Suffices

If a list sorts by ascending ID and the ID is unique:

~~~sql
-- First page:
SELECT article_id, title
FROM articles
ORDER BY article_id ASC
LIMIT 3;

-- Next page after last row with article_id = 103:
SELECT article_id, title
FROM articles
WHERE article_id > 103
ORDER BY article_id ASC
LIMIT 3;
~~~

Here `article_id` alone acts as both sort key and continuation key. Yet not every product can use ID to represent “newest”: IDs do not always increase strictly with event time; backfills, historical imports, or distributed ID generators can make ID order diverge from publication time. Choose keys according to **the order users require**, not mere convenience.

## 4. Fetching Three Pages Sequentially by Keyset

### 4.1. First Page: No Cursor Yet

The first query has no continuation predicate—only filters and `ORDER BY`:

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
ORDER BY published_at DESC, article_id DESC
LIMIT 3;
~~~

Result:

| article_id | title | published_at |
| ---: | --- | --- |
| 102 | SQL B | 2026-11-14 09:30:00 |
| 101 | SQL A | 2026-11-14 09:30:00 |
| 104 | SQL D | 2026-11-14 09:25:00 |

**Last row on page:** `(published_at, article_id) = ('2026-11-14 09:25:00', 104)`. This is the continuation boundary.

Model:

~~~text
DESC order of all published SQL articles:

[102] [101] [104]  |  [103] [106] [108]  |  [109] [110]
      Page 1        ^       Page 2         ^    Page 3
                    |                      |
              cursor after 104       cursor after 108
~~~

### 4.2. Page Two: Continuing After Row 104

Following row `(09:25, 104)` in descending order are:

1. Rows with timestamp **less than 09:25**.
2. Or rows with timestamp **equal to 09:25**, but ID **less than 104**.

Query:

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (
      published_at < TIMESTAMP '2026-11-14 09:25:00'
      OR (
          published_at = TIMESTAMP '2026-11-14 09:25:00'
          AND article_id < 104
      )
  )
ORDER BY published_at DESC, article_id DESC
LIMIT 3;
~~~

Result:

| article_id | title | published_at |
| ---: | --- | --- |
| 103 | SQL C | 2026-11-14 09:25:00 |
| 106 | SQL E | 2026-11-14 09:15:00 |
| 108 | SQL F | 2026-11-14 09:05:00 |

Row `103` shares the same timestamp as the previous page's last row yet has a smaller ID, so it is included. Row `104` is excluded thanks to **strict** comparison.

**New cursor:** `('2026-11-14 09:05:00', 108)`.

### 4.3. Page Three: Continuing After Row 108

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (
      published_at < TIMESTAMP '2026-11-14 09:05:00'
      OR (
          published_at = TIMESTAMP '2026-11-14 09:05:00'
          AND article_id < 108
      )
  )
ORDER BY published_at DESC, article_id DESC
LIMIT 3;
~~~

Result:

| article_id | title | published_at |
| ---: | --- | --- |
| 109 | SQL G | 2026-11-14 09:00:00 |
| 110 | SQL H | 2026-11-14 08:55:00 |

Only two rows remain on this page, so the current dataset has reached the end of the list.

### 4.4. Tuple Comparison Syntax When Both Directions Match

PostgreSQL supports row-value comparison, allowing a concise form:

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (published_at, article_id)
      < (TIMESTAMP '2026-11-14 09:25:00', 104)
ORDER BY published_at DESC, article_id DESC
LIMIT 3;
~~~

When both columns **sort DESC**, `<` on the key pair behaves identically to the `OR` predicate above: it compares the first field first, and on equality compares the second field.

This form is concise, yet you must check **tuple comparison** support and optimizer behavior per DBMS and driver; do not assume identical syntax is always valid or produces the same plan across every SQL engine. The expanded `OR` pattern is generally easier to port and makes each direction explicit.

## 5. Why Is This Called a “Continuation Predicate”?

A cursor does not have to be a stateful “server cursor” or database SQL cursor object. In pagination APIs, a cursor is usually a **token received and echoed back by the client**, encoding or referencing the last seen sort keys.

Example API flow:

~~~text
GET /articles?category=SQL&status=PUBLISHED&limit=3
          |
          v
   Returns 3 articles: 102, 101, 104
   nextCursor = key of article 104
          |
          v
GET /articles?category=SQL&status=PUBLISHED&limit=3&after=<cursor>
          |
          v
   Returns 3 articles: 103, 106, 108
   nextCursor = key of article 108
~~~

Inside the cursor, it might carry:

~~~json
{
  "v": 1,
  "sort": "published_at_desc_article_id_desc",
  "publishedAt": "2026-11-14T09:25:00",
  "articleId": 104,
  "category": "SQL",
  "status": "PUBLISHED"
}
~~~

This is **illustrative logical content**, not a mandate to expose raw JSON. An API can encode the token in Base64URL with an integrity signature, or store state server-side and hand out an opaque handle.

Cursors should be bound to the query's **filters and sort order**. If a user switches `category` from `SQL` to `JAVA` or changes sort mode while reusing an old cursor's keys, results may skip rows or make no sense. The clean rule is to **restart from page 1** or reject cursors whose parameters mismatch.

### Distinguishing Three Concepts

| Concept | Meaning |
| --- | --- |
| `OFFSET` | Skip *N rows* before returning results |
| **Keyset/seek condition** | Select rows whose sort keys lie **after a known key** |
| **API cursor** | Token carrying or referencing continuation metadata; may use keyset, though the word “cursor” alone does not guarantee a keyset implementation |

An API that calls its token a cursor while internally storing `offset=100000` does not magically gain keyset performance characteristics.

## 6. Constructing Predicates by Sort Direction

### 6.1. Single Ascending Column

~~~sql
ORDER BY article_id ASC
~~~

Continue after ID `104`:

~~~sql
WHERE article_id > 104
ORDER BY article_id ASC
~~~

Because sorting is **ascending**, “after” means **greater** values.

### 6.2. Single Descending Column

~~~sql
ORDER BY article_id DESC
~~~

Continue after ID `104`:

~~~sql
WHERE article_id < 104
ORDER BY article_id DESC
~~~

Because sorting is **descending**, “after” means **smaller** values.

### 6.3. Two Descending Columns

~~~sql
ORDER BY published_at DESC, article_id DESC
~~~

After `(:ts, :id)`:

~~~sql
WHERE published_at < :ts
   OR (published_at = :ts AND article_id < :id)
~~~

Equivalent row-comparison form where supported:

~~~sql
WHERE (published_at, article_id) < (:ts, :id)
~~~

### 6.4. Two Ascending Columns

~~~sql
ORDER BY published_at ASC, article_id ASC
~~~

After `(:ts, :id)`:

~~~sql
WHERE published_at > :ts
   OR (published_at = :ts AND article_id > :id)
~~~

Tuple comparison form:

~~~sql
WHERE (published_at, article_id) > (:ts, :id)
~~~

### 6.5. Two Columns with Opposite Directions

Suppose you want **newer articles first**, but for equal timestamps **smaller ID first**:

~~~sql
ORDER BY published_at DESC, article_id ASC
~~~

Continuing after `(:ts, :id)` must be written:

~~~sql
WHERE published_at < :ts
   OR (published_at = :ts AND article_id > :id)
~~~

Notice: on `article_id`, the operator flips to `>` because that column sorts **ASC**.

**Do not** apply `(published_at, article_id) < (:ts, :id)` directly in this mixed-direction case: tuple comparison applies the same comparison direction across components, unaware that the second column in `ORDER BY` is ASC. For more keys with mixed directions, expand the condition left to right:

~~~text
After key (k1, k2, k3) under ORDER BY k1 DESC, k2 ASC, k3 DESC:

k1 < :v1
OR (k1 = :v1 AND k2 > :v2)
OR (k1 = :v1 AND k2 = :v2 AND k3 < :v3)
~~~

This assumes keys are **non-NULL** and comparisons share the same ordering semantics as `ORDER BY`. When `NULL`s, collations, or custom rankings are involved, extend the rules intentionally.

### 6.6. Comparisons Must Be Strict

Continuation predicates normally use `<` or `>`, never `<=` or `>=` at the final boundary. Using inclusive comparison can return the previous page's last row again on the next page.

The **equality** part only appears on leading key components within compound branches, such as `published_at = :ts AND article_id < :id`. Its purpose is to advance **within the same-timestamp group**, never to re-fetch the row whose full key matches the cursor.

## 7. Previous Page, Next Page, and Reversing Order

Forward pagination is straightforward: use the current page's **last row** as the “after” cursor. To go to the **previous page**, use the current page's **first row**, flip the predicate, and invert the sort direction so you grab the rows closest to that boundary.

Suppose the current page is page 2, containing `103, 106, 108`. The first row is ID `103` at `09:25`. To fetch the three rows immediately **before** ID 103 in descending order:

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (
      published_at > TIMESTAMP '2026-11-14 09:25:00'
      OR (
          published_at = TIMESTAMP '2026-11-14 09:25:00'
          AND article_id > 103
      )
  )
ORDER BY published_at ASC, article_id ASC
LIMIT 3;
~~~

The query selects the rows closest to the cursor, returning them in reversed order: `104, 101, 102`. The application **reverses the array** to display them in standard order: `102, 101, 104`.

In PostgreSQL, the shorthand expression:

~~~sql
WHERE (published_at, article_id)
    > (TIMESTAMP '2026-11-14 09:25:00', 103)
ORDER BY published_at ASC, article_id ASC
LIMIT 3;
~~~

**Do not merely flip the comparison operator while keeping `ORDER BY published_at DESC`:** doing so grabs the farthest rows at the very top of the list instead of the adjacent previous page.

A bidirectional pagination API can return:

- `nextCursor` built from the **last row** in display order.
- `previousCursor` built from the **first row** in display order.
- A direction indicator (`before/after`) or signed direction flag inside the token so cursors are not misused.

If users need to jump straight to “page 27”, keyset does not natively jump there without a known boundary key. It fits best for “continue”, “load more”, infinite scroll, or continuous feeds, whereas numbered pages and page totals call for another design.

## 8. Fetching One Extra Row to Detect a Next Page

A common way to report `hasNextPage` is to request **`pageSize + 1` rows**, then return at most `pageSize` rows to the client.

For example, page 1 with `pageSize = 3`:

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
ORDER BY published_at DESC, article_id DESC
LIMIT 4;
~~~

The DBMS returns `102, 101, 104, 103`. The API handles it as follows:

1. Receive four rows.
2. Send only the first three rows `102, 101, 104`.
3. Observe a fourth row exists, so set `hasNextPage = true`.
4. Build `nextCursor` from **the last row sent**, ID `104`, not from the fourth row ID `103`.

If you fetch 4 rows and mistakenly use row 4 to generate the cursor, article `103` will be skipped on the next call.

On page 3, requesting `pageSize + 1 = 4` returns only two rows `109, 110`, so `hasNextPage = false` on the current data.

Some APIs simplify by returning `nextCursor = null` when no further rows exist. Under concurrent writes, that conclusion holds **as of the query execution time**, without guaranteeing that no matching record will arrive later.

`COUNT(*)` can supply total row counts, though it can be costly and reflects a separate moment from the page query unless coordinated. For infinite scroll, total page counts are usually unnecessary.

## 9. Comparing OFFSET and Keyset Under Changing Data

### 9.1. When a New Row Is Inserted at the Top of the List

Initially, page 1 under `LIMIT 3` is:

~~~text
102, 101, 104
~~~

After the user receives page 1, the system publishes a new article:

~~~sql
INSERT INTO articles (
    article_id, title, category, status, published_at
)
VALUES (
    111, 'New SQL', 'SQL', 'PUBLISHED',
    TIMESTAMP '2026-11-14 09:45:00'
);
~~~

The new overall order starts `111, 102, 101, 104, 103, 106, 108, ...`.

If you use `OFFSET 3` for page 2:

~~~sql
SELECT article_id, title
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
ORDER BY published_at DESC, article_id DESC
LIMIT 3 OFFSET 3;
~~~

the result is `104, 103, 106`. **ID 104 is duplicated**: the user already saw it at the bottom of page 1.

If you use keyset pagination anchored on ID 104 / timestamp 09:25:

~~~sql
SELECT article_id, title
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (published_at, article_id)
      < (TIMESTAMP '2026-11-14 09:25:00', 104)
ORDER BY published_at DESC, article_id DESC
LIMIT 3;
~~~

then page 2 remains `103, 106, 108`. The new article ID 111 sits **ahead of** the cursor boundary, so previously read articles are not shifted downward. The user simply refreshes from the top if they want to see ID 111.

This demonstrates keyset's advantage when rows are **inserted ahead of the cursor**. It does not automatically produce an immutable snapshot across all pages.

### 9.2. Deletions and Updates

With `OFFSET`, deleting a row ahead of the current page shifts positions upward and causes users to skip the next unseen row.

With keyset, because the condition uses **key values**, deleting a row ahead of the boundary does not shift the continuation point. Naturally, if an unread row is deleted, it will no longer appear on subsequent reads.

More subtle is **updating a sort column**:

- If an already-viewed article has its `published_at` updated to an older timestamp, it can move **behind the cursor** and reappear, causing a duplicate.
- If an unread article is updated to a timestamp newer than the cursor, it can jump **ahead of the cursor** and be skipped in the continuation stream.
- If `status` or `category` changes, a row can enter or leave the filtered set between requests.

Thus, keyset **eliminates OFFSET's positional drift**, yet does not by itself guarantee exactly-once delivery or a frozen snapshot across multiple requests.

### 9.3. Handle Strict Snapshot Requirements Separately

If business rules mandate reading **the exact same set of rows as of a point in time**, such as reconciliation exports, design a mechanism to preserve a logical snapshot:

- A long-enough consistent-snapshot transaction, if infrastructure and DBMS permit and cost is acceptable.
- Materialize the key list or result set into a temporary snapshot table or job table with a session ID.
- Apply a data watermark (such as `published_at <= :cutoff`) **when the sort key is suitable and immutable**, paired with rules for late arrivals/backfills; a cutoff alone cannot stop late-written rows carrying older timestamps from appearing.
- Use data versioning or source-assigned watermarks matching the domain model.

In HTTP APIs, avoid keeping database transactions open across multiple scroll requests. A cursor carrying keys and a cutoff can achieve targeted consistency, provided you clearly document **which kinds of changes are guarded against and which are not**.

## 10. Indexes and Performance

### 10.1. Why Is Keyset Usually Better on Deep Pages?

`OFFSET 100000` instructs the DBMS to order rows and discard a huge leading block before returning a page. Depending on the plan, the DBMS may have to read and sort many rows just to return a few records.

Keyset gives a **seekable condition on the sort keys**. With a suitable index, the DBMS can jump directly to the region past the cursor and read roughly `LIMIT` rows, instead of counting and skipping everything ahead of it.

However, **keyset does not guarantee O(1) runtime**: cost still depends on index choices, filters, data distribution, selectivity, and execution plan. A continuation predicate with complex `OR` branches or unusual expressions can push the optimizer away from the ideal index seek.

### 10.2. Indexes Matching Filters and Ordering

For the query:

~~~sql
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (published_at, article_id) < (:ts, :id)
ORDER BY published_at DESC, article_id DESC
LIMIT 3
~~~

in PostgreSQL you might consider:

~~~sql
CREATE INDEX idx_articles_feed
ON articles (
    status,
    category,
    published_at DESC,
    article_id DESC
);
~~~

Meaning:

- The first two columns `status` and `category` serve the equality predicates.
- The next two columns match the feed's `ORDER BY` and continuation predicate.
- The index can bound the scanned rows and avoid an expensive full sort in many plans.

Another option when feed queries exclusively read published SQL articles is a **partial index** (PostgreSQL-specific):

~~~sql
CREATE INDEX idx_articles_sql_published
ON articles (published_at DESC, article_id DESC)
WHERE status = 'PUBLISHED'
  AND category = 'SQL';
~~~

A pre-filtered index can be smaller, though it will not help queries with different filter values. In production, weigh write amplification, index size, and concurrent workload. Never create many indexes just for experimental query variants without measuring.

### 10.3. Inspecting Plans and Measuring

Use `EXPLAIN` in PostgreSQL to inspect the estimated plan:

~~~sql
EXPLAIN
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (published_at, article_id)
      < (TIMESTAMP '2026-11-14 09:25:00', 104)
ORDER BY published_at DESC, article_id DESC
LIMIT 3;
~~~

With only a handful of sample rows, PostgreSQL may pick a sequential scan and sort instead of an index scan; that does not mean the index is useless at large scale.

`EXPLAIN (ANALYZE, BUFFERS)` gives actual measurements, though `ANALYZE` **executes the statement**; for `SELECT` that means a real read, whereas write statements require impact control. When comparing `OFFSET` against keyset, use representative datasets, real filters, varied page depths, and up-to-date statistics.

## 11. NULLs, Collation, and Sort Key Precision

### 11.1. Keyset Sort Columns Should Be Well-Defined and Non-NULL

The example uses:

~~~sql
published_at TIMESTAMP NOT NULL,
article_id BIGINT PRIMARY KEY
~~~

This keeps `<`, `>`, and `=` operating under standard two-valued logic. If `published_at` were nullable:

~~~sql
WHERE published_at < :ts
~~~

would never match `NULL` rows, because the comparison evaluates to `UNKNOWN`. Meanwhile, `ORDER BY` still places `NULL` rows somewhere, per `NULLS FIRST/LAST` or DBMS defaults.

If `NULL` must be supported in a sort key, define **`NULL` ordering** explicitly and build a matching continuation predicate. You can normalize the sort key to a well-defined expression—for instance grouping `NULL` after non-null values—as long as the predicate and index **use the exact same expression**. Avoid casually writing `COALESCE(timestamp, some_dummy_date)` if the dummy date could collide with real data or distort meaning.

### 11.2. Collation and Text

When sorting by title:

~~~sql
ORDER BY title ASC, article_id ASC
~~~

the ordering of accented characters, letter case, and Unicode variants depends on the DBMS **collation**. A cursor created under one collation and compared under another may resume at the wrong spot.

When building APIs that sort by text, keep collation and normalization rules consistent, or use a stored normalized sort key. Append `article_id` as a tie-breaker so titles treated as equal by the collation still have a deterministic order.

### 11.3. Timestamps and Precision

An application might serialize `published_at` at millisecond precision while the database stores microseconds or another resolution. If the token rounds `published_at`, the continuation predicate shifts to a different boundary and drops or duplicates rows.

When encoding a cursor, **preserve the full precision and time semantics of the comparison key**; for zoned instants, pick a standard format carrying full offset/instant data that round-trips cleanly back to the DB type. Never use a human display string such as `"Nov 14, 2026 09:25"` as a continuation key if it drops seconds or fractional seconds.

## 12. Designing a Cursor-Based Pagination API

An API might accept:

~~~text
GET /articles?category=SQL&status=PUBLISHED&limit=3
GET /articles?category=SQL&status=PUBLISHED&limit=3&after=eyJ2IjoxLC4uLn0
~~~

and return:

~~~json
{
  "items": [
    {
      "articleId": 102,
      "title": "SQL B",
      "publishedAt": "2026-11-14T09:30:00"
    },
    {
      "articleId": 101,
      "title": "SQL A",
      "publishedAt": "2026-11-14T09:30:00"
    },
    {
      "articleId": 104,
      "title": "SQL D",
      "publishedAt": "2026-11-14T09:25:00"
    }
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "<opaque-token-for-last-item-104>"
  }
}
~~~

`<opaque-token-for-last-item-104>` here is a descriptive placeholder, not a valid ready-to-use token.

Design these components explicitly:

- **Filters:** pagination must stay scoped to the exact `status`, `category`, `tenant_id`, and business filters.
- **Ordering:** bind the cursor to the same `ORDER BY`; if the API supports multiple sort modes, encode the sort mode ID in the token.
- **Keys:** store every sort key component at full precision, not just the ID when primary order is a timestamp.
- **Token version:** include `v` so you can evolve token formats while gracefully handling or rejecting legacy tokens.
- **Page size limits:** validate positive `limit` with an upper cap to prevent abusive large requests.
- **Token validation:** Base64URL is merely reversible encoding, **not tamper protection**. If tokens carry scopes or security-sensitive context, verify HMAC/signatures, current authorization, and server-side filters; never trust client-altered fields.
- **Error semantics:** invalid, expired, filter-mismatched, or unsupported-version cursors should return clear error responses. Changing filters should generally restart from page 1.
- **Boundary item:** build `nextCursor` from **the last row in returned `items`**, even when the query fetched one extra row to compute `hasNextPage`.

Tokens should remain **opaque** to clients so servers can evolve encoding and internals, though you should still document semantics clearly: token lifetime, how new items behave, and whether backward paging is supported.

## 13. Example with Parameterized Queries in Java/JDBC

In production APIs, never concatenate `last_published_at` or `article_id` from user input into SQL strings. Use a prepared statement:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Timestamp;
import java.time.LocalDateTime;

// cursor holds the exact keys of the previous page's last row.
LocalDateTime lastPublishedAt = cursor.publishedAt();
long lastArticleId = cursor.articleId();

int pageSize = 3;
// Validate positive pageSize and upper cap at the API layer.
int fetchSize = pageSize + 1;

String sql = """
    SELECT article_id, title, published_at
    FROM articles
    WHERE status = ?
      AND category = ?
      AND (
          published_at < ?
          OR (published_at = ? AND article_id < ?)
      )
    ORDER BY published_at DESC, article_id DESC
    LIMIT ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "PUBLISHED");
    ps.setString(2, "SQL");
    ps.setTimestamp(3, Timestamp.valueOf(lastPublishedAt));
    ps.setTimestamp(4, Timestamp.valueOf(lastPublishedAt));
    ps.setLong(5, lastArticleId);
    ps.setInt(6, fetchSize);

    try (ResultSet rs = ps.executeQuery()) {
        // Read up to fetchSize rows and map to DTOs in SQL result order.
        // hasNextPage = rows.size() > pageSize.
        // items = up to the first pageSize rows.
        // nextCursor = key of items.get(items.size() - 1), when more pages exist.
    }
}
~~~

The example uses `LocalDateTime` because the sample column is timezone-naive `TIMESTAMP`. If your system stores instants such as PostgreSQL `TIMESTAMPTZ`, choose matching Java/driver time types to preserve the exact instant without shifting through the server's local timezone and corrupting cursors.

The application still needs to handle the first page **without a cursor** using a query without the continuation predicate, as well as empty results. Avoid mechanically writing a single combined query like:

~~~sql
WHERE (:cursor_is_null OR published_at < :ts OR ...)
~~~

when doing so complicates parameter typing or hinders query plan optimization; using two explicit SQL queries—one for the first page and one for subsequent pages—is usually cleaner.

## 14. When to Choose Keyset vs. When OFFSET Still Fits

| Requirement | Keyset/seek | OFFSET |
| --- | --- | --- |
| Infinite scroll / “Load more” | Ideal: continues after last row | Easy initially, yet prone to page drift |
| Feed with frequent inserts at top | Minimizes duplicates from position shift | Prone to duplicates/skips on live changes |
| Very deep pages | Leverages indexes and seek start point | Usually costly skipping many rows |
| Jump directly to page 50 | Not natively supported without boundary keys | Supported naturally via numeric position |
| Display total page count | Requires extra query/design | Also requires counting total rows |
| Multi-column sorting | Requires matching continuation predicate for all keys | Only needs consistent ORDER BY at a given time |
| Frequent updates to sort keys | Can still duplicate/skip if keys change | Also prone to page drift |
| Immutable snapshot output | Needs separate snapshot mechanism | Needs separate snapshot mechanism |

**Keyset is generally preferred** for long lists, sequential traversal, and sort keys backed by indexes. `OFFSET` remains appropriate for small tables, admin tools needing numbered page jumps, low-churn data, or screens where OFFSET cost has been measured and found acceptable.

Do not replace `OFFSET` blindly out of dogma. Evaluate user requirements, data model, key immutability, filters, and operational behavior.

## 15. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Using only `ORDER BY published_at` when timestamps collide | No unique position; prone to skips/duplicates | Add unique `article_id` to sort and cursor |
| Using `published_at < :ts` while omitting `article_id` | Drops remaining rows sharing the same timestamp | Compare left to right across all keys |
| Using `<=`/`>=` at the final boundary | Last row of old page may reappear | Use strict inequalities |
| Using tuple `<` for mixed DESC/ASC sort | Wrong continuation condition | Expand `OR` branches per column direction |
| Changing `WHERE category` across pages | Cursor points into a different dataset | Restart or reject filter-mismatched tokens |
| Fetching one extra row and building cursor from the extra row | Skips the unreturned extra row | Build cursor from the last row **actually sent** |
| Treating Base64 as tamper-proof | Client can forge token contents | Sign and validate tokens as needed |
| Rounding timestamps inside cursors | Wrong boundary; causes duplicates/skips | Preserve full sort-key precision |
| Leaving `NULL` ordering undefined | `<`/`>` skips `NULL`s against display order | Use `NOT NULL` keys or explicit `NULL` handling |
| Keeping `ORDER BY DESC` when querying “previous page” | Returns rows from the far top instead of near cursor | Flip predicate and sort order, then reverse array |
| Claiming keyset creates an immutable snapshot | Updates/late inserts still alter list | Design dedicated snapshot/watermark if needed |
| Lacking a matching index | Poor performance at scale | Design index for filter + sort, verify with `EXPLAIN` |

## 16. Practice Exercises

Use the initial dataset from Section 2, **without inserting article 111**, unless an exercise states otherwise.

### Exercise 1 — Write the SQL for Page Two

Page 1 returned `102, 101, 104`. Write the query to fetch up to three subsequent rows, restricted to published SQL articles.

**Answer:**

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (
      published_at < TIMESTAMP '2026-11-14 09:25:00'
      OR (
          published_at = TIMESTAMP '2026-11-14 09:25:00'
          AND article_id < 104
      )
  )
ORDER BY published_at DESC, article_id DESC
LIMIT 3;
~~~

Result: `103, 106, 108`.

### Exercise 2 — Why Must ID Serve as Secondary Key?

If page 1 ended at ID 104 at `09:25:00`, why is `WHERE published_at < '2026-11-14 09:25:00'` wrong?

**Answer:** because ID 103 was also published at `09:25:00`, coming after ID 104 under `article_id DESC`. Filtering solely on `published_at` drops ID 103. You need the equal-timestamp, smaller-ID branch to continue within the tied timestamp group.

### Exercise 3 — Flipping ID Sort Direction

Requirement: `ORDER BY published_at DESC, article_id ASC`. Write the condition to fetch rows after cursor `(:ts, :id)`.

**Answer:**

~~~sql
WHERE published_at < :ts
   OR (published_at = :ts AND article_id > :id)
~~~

The DESC timestamp column advances with `<`, while the ASC ID column advances with `>`.

### Exercise 4 — Fetching the Previous Page

The current page contains `103, 106, 108`. Write the condition and `ORDER BY` to fetch the three rows immediately before it, and state the final display order.

**Answer:** use the cursor of **first row 103**, condition `(published_at, article_id) > ('2026-11-14 09:25:00', 103)` with `ORDER BY published_at ASC, article_id ASC LIMIT 3`. SQL returns `104, 101, 102`, then reverse the array to `102, 101, 104` for standard display order.

### Exercise 5 — Spotting a Bug in nextCursor Selection

An API sets `pageSize = 3` and queries `LIMIT 4`, receiving `102, 101, 104, 103`. The API returns only the first three rows yet builds the cursor from ID 103. What happens?

**Answer:** the next call fetches rows after ID 103, omitting ID 103 from the client's list even though it was never displayed. The cursor must be created from ID **104**, the last row actually returned.

### Exercise 6 — Data Churn

After the user views `102, 101, 104`, the system inserts new article ID 111 at `09:45`. Predict page 2 for:

- `LIMIT 3 OFFSET 3`.
- Keyset after cursor `(09:25, 104)`.

**Answer:** OFFSET returns `104, 103, 106` and duplicates 104. Keyset returns `103, 106, 108`. New article ID 111 does not sit after the cursor; the user must refresh from the top to see it.

### Exercise 7 — Index Design

Given the query:

~~~sql
SELECT article_id, title, published_at
FROM articles
WHERE status = 'PUBLISHED'
  AND category = 'SQL'
  AND (published_at, article_id) < (:ts, :id)
ORDER BY published_at DESC, article_id DESC
LIMIT 10;
~~~

Propose a composite index for PostgreSQL and explain the column order.

**Suggested answer:**

~~~sql
CREATE INDEX idx_articles_feed
ON articles (
    status,
    category,
    published_at DESC,
    article_id DESC
);
~~~

`status` and `category` serve the equality filters; `published_at` and `article_id` align with the seek keys and descending order. Actual usefulness should be verified via the execution plan on sufficiently large data.

### Exercise 8 — Identifying Consistency Limits

True or false: “Using keyset with a cursor guarantees the user sees every article existing at page 1 load time exactly once, even if `published_at` is updated during pagination.”

**Answer:** **false**. Keyset avoids positional drift when inserts/deletes happen ahead of the cursor, yet if sort key values change, already-seen articles can move past the cursor and reappear, or unseen articles can move ahead of the cursor and be skipped. An immutable snapshot requires additional mechanisms and change-handling rules.

## 17. Takeaways

**Keyset pagination** uses **the sort keys of the last returned row** and a `WHERE` condition to fetch rows following those keys. It is cleanest and most effective when:

1. The query has a **completely deterministic order**, typically business keys plus a unique ID.
2. **The continuation predicate matches every component and sort direction** of `ORDER BY`.
3. Filters, collations, data-type precision, and access permissions remain consistent across pages.
4. Cursors are generated from the **last actually sent row** and used strictly within their valid context.
5. Indexes are designed appropriately, while snapshots and mutable sort keys are handled separately.

When implementing a “Load more” button, start with one question: **“Which key does the next row follow under the exact display order?”** From that answer, build `WHERE` with strict comparisons, then verify ties, new arrivals, and the final page.
