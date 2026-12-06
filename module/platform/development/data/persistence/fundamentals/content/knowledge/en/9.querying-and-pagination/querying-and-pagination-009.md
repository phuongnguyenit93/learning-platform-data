# Consistency of Pages Under Concurrent Writes

A pagination API may work properly when data is static yet produce confusing results when other users concurrently insert, update, or delete records. Users browsing a list can encounter **an item appearing twice**, **an item being skipped**, or **total counts disagreeing with the displayed rows**.

This is the problem of **query and pagination consistency under concurrent updates**. The design must clarify whether users are browsing a continuously changing dataset or a point-in-time snapshot, then choose the appropriate ordering, pagination mechanism, isolation level, and API contract.

This lesson belongs to the **Querying and Pagination** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. It connects query and index design, transactions and MVCC, concurrency control, Java persistence boundaries, connection error handling, performance, security, and consistency across data sources.

## 1. "Pagination Consistency" Has Multiple Meanings

Before picking `OFFSET` or cursors, determine what guarantees users actually need. There are at least four dimensions:

1. **Deterministic ordering:** a given data state must have an unambiguous order, independent of incidental physical row placement.
2. **Traversing without duplicates or omissions from page shifts:** when advancing from the previous page, already-seen rows do not unexpectedly reappear and boundary rows are not skipped merely because other records were added or deleted ahead of them.
3. **Snapshot consistency:** every page reflects the exact same point-in-time state of the data, even as the underlying store keeps updating.
4. **Consistency between data and totals:** row counts, summary totals, and pages are computed from the same scope or the same snapshot as specified by the contract.

These guarantees are **not synonymous**:

- Deterministic sorting does not automatically create a snapshot.
- Keyset pagination reduces offset-shift bugs, yet does not freeze data.
- A snapshot transaction keeps data stable, yet does not make queries cheaper.
- Exact counts can be expensive and may be unnecessary for every UI.

Consider an articles table with thousands of rows. A user opens page 1; then an author publishes a new article and an administrator deletes an old one. How should page 2 reflect the data? There is no single right answer for every product. **The pagination contract must state clearly whether the list is live or a snapshot.**

## 2. Why Does OFFSET Pagination Duplicate or Skip Rows?

The familiar pagination query:

~~~sql
SELECT id, title, created_at
FROM articles
ORDER BY created_at DESC
LIMIT 3 OFFSET 0;
~~~

Next page:

~~~sql
SELECT id, title, created_at
FROM articles
ORDER BY created_at DESC
LIMIT 3 OFFSET 3;
~~~

Suppose the initial ordering is:

~~~text
A, B, C, D, E, F, G, H, ...
~~~

Page 1 fetches `A, B, C`. Before the user loads page 2, a new record `X` is inserted at the top of the list:

~~~text
X, A, B, C, D, E, F, G, H, ...
~~~

Page 2 still uses `OFFSET 3`, so it returns:

~~~text
C, D, E
~~~

Record `C` is duplicated because the positions of trailing rows shifted down.

The opposite happens when an earlier row is deleted. Initially the user saw `A, B, C`; then `A` is deleted:

~~~text
B, C, D, E, F, G, H, ...
~~~

Page 2 with `OFFSET 3` starts at `E`, so `D` is skipped without ever appearing on page 1.

| Change ahead of page boundary | Consequence with fixed OFFSET |
| --- | --- |
| Row inserted ahead | Rows shift down; previously seen row may repeat |
| Row deleted ahead | Rows shift up; unseen row may be skipped |
| Sort column updated | Row may jump from one page to another |
| Rows inserted or deleted past boundary | Alters later page contents and total counts |

**OFFSET has no syntax error.** It returns the rows at a relative position in the query result at the moment the statement runs. Problems arise when an application expects multiple independent requests to represent one immutable list while data is mutating.

### OFFSET Also Has Performance Issues

To return `LIMIT 20 OFFSET 100000`, the database normally must identify and discard a huge number of rows before returning the final 20; the exact cost depends on the query plan, indexes, filters, and engine. Deeper offsets tend to get more expensive.

OFFSET remains appropriate when:

- The dataset is small or rarely mutates.
- Users need to jump to specific page numbers.
- Admin UIs accept a live list without snapshot guarantees.
- Pagination depth is bounded and performance is measured.

When deep traversal over frequently changing streams is required, evaluate keyset/cursor or snapshots.

## 3. First, Establish a Total Sort Order

A paginated query requires a **total order**. Sorting solely by a field that can repeat is insufficient to fix every row's position uniquely.

For example:

~~~sql
SELECT id, title, created_at
FROM articles
ORDER BY created_at DESC
LIMIT 20;
~~~

If multiple articles share the same `created_at`, the database is not required to place them in a fixed order. A row can land on different sides of a page boundary across runs, depending on execution plans and internal storage changes.

Add a unique key as a tie-breaker:

~~~sql
SELECT id, title, created_at
FROM articles
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Here `id` is unique, so `(created_at, id)` defines an unambiguous order. When `created_at` ties, `id` decides which row precedes which.

### Principles for Pagination ORDER BY Clauses

- Ordering must include a **unique tie-breaker**, usually the primary key.
- Explicitly specify `ASC` or `DESC` for every column.
- If a sort column can be `NULL`, specify `NULLS FIRST`/`NULLS LAST` and matching cursor rules; the simplest approach is picking `NOT NULL` sort columns.
- Keys used for cursor continuation should be stable. If users can edit `created_at` or `priority` and move rows around, keyset can still duplicate or skip.
- Filters and ordering must stay identical throughout a pagination sequence; if the user changes filters, the old cursor becomes invalid.

**Without `ORDER BY`, no order is guaranteed.** Having a primary key does not mean results automatically come back in primary-key order.

## 4. Keyset Pagination: Resuming from the Last Row's Key

**Keyset pagination** (also called seek pagination) uses the sort values of the previous page's last row as the continuation point. Instead of saying "skip 20 rows," the application says "fetch rows after this key in the chosen order."

Suppose the sort order is:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

First page:

~~~sql
SELECT id, title, created_at
FROM articles
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Suppose the last row on the page has:

~~~text
created_at = 2026-11-21T10:00:00Z
id         = 501
~~~

The next page filters for keys smaller than that pair:

~~~sql
SELECT id, title, created_at
FROM articles
WHERE tenant_id = :tenant_id
  AND (
      created_at < :last_created_at
      OR (
          created_at = :last_created_at
          AND id < :last_id
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

The `(created_at, id)` pair is compared in proper descending order. A shorter PostgreSQL syntax, when both columns are `NOT NULL` and share the same sort direction, is:

~~~sql
AND (created_at, id) < (:last_created_at, :last_id)
~~~

For ascending order, the continuation operator flips to `>`. When mixing ASC/DESC, handling NULLs, or sorting across many columns, write out the component-wise comparison matching the exact order; never apply tuple comparison mechanically.

### Why Does Keyset Avoid Offset Shifts?

If a new record lands ahead of the current page's last row, the "less than last key" condition does not shift the starting position. The next page continues from **the saved key value**, independent of how many rows sit ahead of it.

However, keyset **does not automatically create a snapshot**:

- A new record with a sort key falling behind the cursor can appear on a later page.
- An already-seen row that gets deleted simply stops existing on subsequent reads.
- An unseen row whose sort key updates to jump ahead of the cursor can be skipped.
- A previously seen row whose sort key updates to drop behind the cursor can appear again.
- Changing filtered attributes can move rows into or out of the result set.

Consequently, keyset typically provides **more stable live-stream traversal** with immutable sort keys, yet does not guarantee all pages come from an immutable snapshot.

## 5. A Cursor Is a Continuation Contract, Not a Page Number

An API can return:

~~~json
{
  "items": [
    { "id": 510, "title": "Article A" },
    { "id": 509, "title": "Article B" }
  ],
  "nextCursor": "eyJjcmVhdGVkQXQiOi..."
}
~~~

The cursor represents a continuation point, typically encoding:

- Sort field values of the last returned row.
- Cursor format version.
- Filters or a query fingerprint.
- Traversal direction and potentially page size.
- Snapshot/high-water mark metadata if supported by the design.

Cursors are often serialized to JSON and URL-safe Base64 for convenient HTTP transport. **Base64 is neither secure encryption nor tamper protection.** If clients could modify cursors, the server must verify an HMAC signature or use a random token mapped to server-side state. Never put secrets inside a cursor merely because it looks unreadable.

Example internal payload:

~~~json
{
  "v": 1,
  "sort": "createdAtDescIdDesc",
  "lastCreatedAt": "2026-11-21T10:00:00Z",
  "lastId": 501,
  "filterHash": "..."
}
~~~

### Cursors Do Not Replace Authentication and Authorization

Even when a cursor holds `tenant_id` or a filter hash, the server must still resolve the tenant from authenticated identity and check permissions on every request. Never trust an unsigned client-editable tenant ID inside a token. When a cursor is signed, the signature detects tampering yet **does not hide contents**; use an opaque token when cursor contents should not be exposed.

When a cursor is bound to filters, if a subsequent request changes `status`, search keywords, or sort order, the server should reject the incompatible cursor or require starting a new sequence. This prevents applying a continuation marker from a different result set.

## 6. Comparing OFFSET, Keyset, and Snapshot

| Criterion | OFFSET/LIMIT | Keyset/cursor | Snapshot pagination |
| --- | --- | --- | --- |
| Page continuation | Row position number | Last row's key values | Position within a captured dataset |
| Jump straight to page N | Convenient | Difficult; typically sequential | Possible if snapshot has positional indexes |
| Inserts/deletes ahead | Can duplicate/skip | Rarely shifts boundary | Does not alter the captured snapshot |
| Sort-field updates | Can change position | Can cross cursor, causing duplicates/skips | Snapshot keeps capture-time values if data/versions retained |
| New records | Can shift offsets | Can appear if placed behind cursor | Excluded from older snapshot |
| Deep pages | Can become expensive | Usually efficient with matching index | Depends on snapshot creation/storage cost |
| Complexity | Low | Medium; composite cursors and predicates | High; snapshot lifecycle, retention, and cleanup |
| Best suited for | Small tables, admin UIs, numbered pages | Feeds, histories, large lists | Reports, exports, point-in-time traversals |

No single option fits every API. Choose based on user requirements: **a live list that can evolve** vs. **a fixed result set throughout traversal**.

## 7. MVCC and Transaction Snapshots

Many modern databases use **Multi-Version Concurrency Control (MVCC)** so transactions read a consistent version of data while other transactions update concurrently. PostgreSQL is a concrete example:

- At the default **READ COMMITTED** level, each SQL statement typically sees a snapshot as of when that statement begins.
- At **REPEATABLE READ**, statements within the same transaction read from the same transaction-level snapshot per PostgreSQL MVCC rules.
- **SERIALIZABLE** adds checks so transaction outcomes match some valid serial execution; transactions can abort with serialization failures and require full-transaction retries per policy.

Hence, two `SELECT` statements executed across two separate HTTP requests, each running its own READ COMMITTED transaction, can observe two different states even with identical filters and `ORDER BY`.

### Snapshot Within a Short Transaction

For a report needing to read multiple slices against one consistent snapshot, pages can execute inside the same `REPEATABLE READ` transaction:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT id, created_at, title
FROM articles
WHERE tenant_id = 7
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;

-- Next page query inside the same transaction:
SELECT id, created_at, title
FROM articles
WHERE tenant_id = 7
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 20;

COMMIT;
~~~

Both `SELECT`s inside the same PostgreSQL `REPEATABLE READ` transaction share the same snapshot, so changes committed after the snapshot was established do not alter the rows visible in that transaction.

**Critical condition:** both statements must run inside the **same transaction and the same connection/session**. If each page is an HTTP request opening a fresh connection and transaction, there is no automatic reuse of the earlier snapshot.

### JDBC Example Reading Multiple Pages in the Same Snapshot

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ArticleSnapshotReader {
    private final DataSource dataSource;

    public ArticleSnapshotReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void readAllPages(long tenantId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setReadOnly(true);
            connection.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ
            );
            connection.setAutoCommit(false);

            try {
                int offset = 0;
                int pageSize = 100;

                while (true) {
                    String sql = """
                        SELECT id, created_at, title
                        FROM articles
                        WHERE tenant_id = ?
                        ORDER BY created_at DESC, id DESC
                        LIMIT ? OFFSET ?
                        """;

                    int rowsRead = 0;
                    try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {
                        statement.setLong(1, tenantId);
                        statement.setInt(2, pageSize);
                        statement.setInt(3, offset);

                        try (ResultSet rows = statement.executeQuery()) {
                            while (rows.next()) {
                                rowsRead++;
                                // Process/write current page results.
                            }
                        }
                    }

                    if (rowsRead < pageSize) {
                        break;
                    }
                    offset += pageSize;
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

This example reads sequentially in **a single execution**, not as a pattern for keeping a transaction open while a user clicks pages. It demonstrates that the snapshot must span all statements. With PostgreSQL, configure the driver and transaction manager appropriately; avoid API patterns that auto-commit between pages.

### Why Avoid Holding Transactions Across User Page Clicks?

A long-lived `REPEATABLE READ` transaction carries real costs:

- Pins a pool connection for the entire browsing duration.
- Retains an old snapshot, which can block vacuum from reclaiming dead row versions.
- Increases timeout risks, disconnect errors, and leaked resources if the user closes the tab.
- Complicates load balancing across instances or resuming after minutes of inactivity.
- Fails the "always fresh" expectation of live feeds.

Therefore, **short snapshot transactions** suit time-bounded reports or exports better than holding a transaction open across multi-minute HTTP browsing sessions.

## 8. Ways to Preserve a Snapshot Across Multiple HTTP Requests

If the requirement genuinely states "all pages must reflect exact data as of start time," you need a snapshot mechanism whose lifecycle is independent of a single SQL session.

### Approach A — Materialize the ID List or Results

When the user triggers an export:

1. Generate a `snapshot_id`.
2. Run the query in a consistent transaction and write ordered IDs into a snapshot table.
3. Subsequent requests read IDs from the snapshot table by ordinal position.
4. If content values must also stay immutable, capture those values or version IDs at snapshot time; saving only IDs does not freeze row contents.
5. Expire and clean up snapshot rows according to TTL.

Illustrative table:

~~~sql
CREATE TABLE export_snapshot_items (
    snapshot_id UUID NOT NULL,
    ordinal     BIGINT NOT NULL,
    article_id  BIGINT NOT NULL,
    PRIMARY KEY (snapshot_id, ordinal),
    UNIQUE (snapshot_id, article_id)
);
~~~

Page 2 can query:

~~~sql
SELECT ordinal, article_id
FROM export_snapshot_items
WHERE snapshot_id = :snapshot_id
  AND ordinal > :last_ordinal
ORDER BY ordinal
LIMIT 100;
~~~

This fixes **the ID set and ordering**, yet if article contents change after snapshot creation, re-reading the `articles` table can still see new content. For consistent content, snapshot the exported values, store and read specific version IDs, or use a versioned read model capable of point-in-time reads.

### Approach B — Versioned Data or Temporal History

If the system stores row versions with effective timestamps, queries can read state as of a specific version or timestamp. Each cursor carries the contracted snapshot version or timestamp. This requires historical storage models, retention policies, and version-aware queries; merely adding `updated_at` does not provide historical query capability.

### Approach C — Asynchronous Data Export

For very large exports:

- Client submits an export request.
- Worker executes the snapshot query in a transaction or uses an appropriate consistency mechanism.
- Worker writes results to a file in storage.
- Client paginates/downloads the generated file or polls job status.
- Export files have expiration, access control, and checksums.

This is usually far easier to operate than holding a database transaction open while a client slowly downloads millions of rows.

### Caution with Exported Database Snapshots

Some databases, including PostgreSQL, offer snapshot export/import across transactions under strict conditions. This mechanism requires keeping the exporting transaction alive while other transactions import it and imposes lifecycle constraints; it **does not turn database snapshots into free durable HTTP tokens**. Evaluate transaction retention, connection pinning, and vacuum impact carefully before adopting it.

## 9. Total Result Counts Can Also Be Inconsistent

APIs often return:

~~~json
{
  "items": [],
  "total": 12540,
  "page": 1,
  "pageSize": 20
}
~~~

If `COUNT(*)` and the data query run in separate READ COMMITTED statements or transactions at different moments, the total count can disagree with the returned items.

For example:

1. `COUNT` returns `100`.
2. Another transaction commits 2 new rows.
3. The page query returns items drawn from a `102`-row set.

This is not necessarily a database bug; each statement simply saw a different snapshot. If the API promises total and items reflect the exact same snapshot, compute them inside the same snapshot transaction or a suitably structured single query.

### Do You Really Need an Exact Total?

Many UIs only need to know **whether a next page exists**. Querying `LIMIT pageSize + 1` detects `hasNext` without running a full COUNT:

~~~sql
SELECT id, title, created_at
FROM articles
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 21;
~~~

If page size is 20:

- Return at most 20 rows.
- If 21 rows come back, set `hasNext = true` and drop the 21st row from the response.
- Build the next cursor from **the 20th returned row**, not the extra 21st row.

When an exact total is required, disclose which snapshot it belongs to. When estimates or lagged counts are acceptable, state the semantics clearly so clients do not treat them as strictly synchronous counts.

## 10. Keyset and Mutable Data

Keyset works best when sort fields are **immutable and strictly ordered**, such as server-assigned `created_at` paired with a unique `id`. Yet many feeds sort by mutable fields:

~~~sql
ORDER BY priority DESC, updated_at DESC, id DESC
~~~

An unseen record can increase in `priority` and jump ahead of the cursor. An already-seen record can drop in priority and move behind the cursor. Loading the next page can encounter skips or duplicates.

Options:

- Use immutable keys like `created_at, id` if the business accepts it.
- Define a live feed contract: allow new or updated records to appear per documented rules.
- If a snapshot is needed, use a transaction snapshot or materialized/versioned results.
- If sorting by `updated_at`, accept that updated items may resurface as new versions or design an event-based feed.
- For stateful items, decide whether a row leaving the filter mid-traversal drops from later pages or remains inside a snapshot.

### Does a High-Water Mark Solve All Mutations?

One feed-bounding trick captures the highest ID on page 1 and appends:

~~~sql
AND id <= :initial_max_id
~~~

This blocks some newer records with larger IDs from entering. Yet it is **not a general-purpose snapshot**:

- Sequences/identities typically allocate IDs before transaction commit; a transaction with a smaller ID may commit after the watermark was read.
- IDs do not guarantee commit order or business timestamps.
- Older rows can still be updated or deleted.
- A row with a smaller ID might be inserted later if IDs are application-supplied.
- Other filter columns can still change.

A high-water mark is useful as a **scope bound** on certain feeds, not a replacement for snapshots when strict point-in-time consistency is needed.

## 11. Index Design for Keyset Pagination

Suppose queries always filter by tenant and sort newest articles first:

~~~sql
SELECT id, title, created_at
FROM articles
WHERE tenant_id = :tenant_id
  AND (
      created_at < :last_created_at
      OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

A candidate PostgreSQL index:

~~~sql
CREATE INDEX idx_articles_tenant_created_id
ON articles (tenant_id, created_at DESC, id DESC);
~~~

Because `tenant_id` is an equality predicate, the trailing columns support both the seek predicate and sort order. With a common status filter:

~~~sql
WHERE tenant_id = ?
  AND status = 'PUBLISHED'
ORDER BY created_at DESC, id DESC
~~~

evaluate an index such as:

~~~sql
CREATE INDEX idx_articles_tenant_status_created_id
ON articles (tenant_id, status, created_at DESC, id DESC);
~~~

Do not create every conceivable index. Every index adds storage and write costs; choose based on workload, selectivity, query frequency, and execution plans. Verify with `EXPLAIN (ANALYZE, BUFFERS)` in a suitable environment.

### Index Column Order Must Match the Access Path

An index `(created_at, id, tenant_id)` is not a clean drop-in substitute for `(tenant_id, created_at, id)` when filtering by tenant and seeking by timestamp. Leftmost prefix rules and index scan behavior depend on the engine; always inspect the actual plan.

Supporting many sort modes may demand separate indexes or trading off index count against API flexibility. Limit clients from picking dozens of arbitrary sort columns, which makes performance and cursor semantics hard to guarantee.

## 12. Keyset Implementation in Java JDBC

The example below fetches the next page in PostgreSQL, sorted descending by `created_at` and `id`. Assumptions:

- `created_at` is `TIMESTAMPTZ NOT NULL`.
- `id` is unique and immutable.
- `tenant_id` comes from the authenticated context.
- Cursor was already verified and decoded before calling the repository.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import javax.sql.DataSource;

public final class ArticlePageRepository {
    public record Article(long id, OffsetDateTime createdAt, String title) {}

    public record Cursor(OffsetDateTime createdAt, long id) {}

    public record Page(List<Article> items, Optional<Cursor> nextCursor,
                       boolean hasNext) {}

    private final DataSource dataSource;

    public ArticlePageRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Page nextPage(long tenantId, Cursor cursor, int pageSize)
            throws SQLException {
        if (tenantId <= 0 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid pagination parameters");
        }

        String sql = """
            SELECT id, created_at, title
            FROM articles
            WHERE tenant_id = ?
              AND (
                  created_at < ?
                  OR (created_at = ? AND id < ?)
              )
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        List<Article> rows = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, tenantId);
            statement.setObject(2, cursor.createdAt());
            statement.setObject(3, cursor.createdAt());
            statement.setLong(4, cursor.id());
            statement.setInt(5, pageSize + 1);

            try (ResultSet result = statement.executeQuery()) {
                while (result.next()) {
                    rows.add(new Article(
                        result.getLong("id"),
                        result.getObject("created_at", OffsetDateTime.class),
                        result.getString("title")
                    ));
                }
            }
        }

        boolean hasNext = rows.size() > pageSize;
        if (hasNext) {
            rows.remove(rows.size() - 1);
        }

        Optional<Cursor> next = rows.isEmpty()
            ? Optional.empty()
            : Optional.of(new Cursor(
                rows.get(rows.size() - 1).createdAt(),
                rows.get(rows.size() - 1).id()
            ));

        return new Page(List.copyOf(rows), next, hasNext);
    }
}
~~~

This method illustrates **subsequent pages**, not the first page: the first page needs a separate query without the cursor condition, likewise fetching `pageSize + 1` rows. When `rows` is empty, no next cursor is generated. The cursor comes from the last row **actually returned to the client**.

In a production implementation, add:

- Cursor checks for matching version, sort order, and filters.
- Signatures or opaque tokens to prevent cursor tampering.
- Timeouts, metrics, cancellation, and connection error handling.
- Server-side page-size caps.
- Consistent null rules and timezone/precision handling.
- Returning an empty cursor when no more pages remain per the API contract.
- Ensuring connections are not held open while clients slowly consume responses.

The code uses `OffsetDateTime` for `TIMESTAMPTZ` with a compatible PostgreSQL JDBC driver. Verify temporal type mapping against your actual driver version and schema.

### First Page and Next Page

First page:

~~~sql
SELECT id, created_at, title
FROM articles
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

Next page:

~~~sql
SELECT id, created_at, title
FROM articles
WHERE tenant_id = :tenant_id
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

Both queries must share the exact same filters, sort order, and data definition. If tenant, status, or search keywords change, issue a fresh cursor.

## 13. Backward Pagination and UI Navigation

Keyset is usually described in the "next" direction. If the UI needs a "previous" button, store a cursor for the start of the current page and reverse the query direction.

For descending display order `created_at DESC, id DESC`, to fetch rows **newer** than the current page's first row, use `>` and flip ORDER BY:

~~~sql
SELECT id, title, created_at
FROM articles
WHERE tenant_id = :tenant_id
  AND (created_at, id) > (:first_created_at, :first_id)
ORDER BY created_at ASC, id ASC
LIMIT :page_size_plus_one;
~~~

Results are read backward to grab the rows nearest the boundary, and the application reverses the list before returning in descending order. Edge behavior for start/end cursors and reaching page 1 must be specified cleanly.

If the UI needs to jump directly from page 2 to page 17, keyset does not provide page-number positions for free. Consider bounded OFFSET for small datasets, checkpointed anchor cursors, or materialized rankings. Do not add arbitrary page jumping without accounting for deep-access costs.

## 14. Reading from Replicas and Read-After-Write Consistency

Another source of surprises is **read replicas**. The application writes to the primary and then reads the next page from a lagging replica. Users may fail to see newly created records or observe stale state.

Define the contract:

- **Eventual consistency:** tolerate replica lag within measured/monitored bounds.
- **Read-your-writes:** after a successful write, the user must see their own change; route reads to the primary temporarily, stick by session/LSN, or use another DBMS-supported mechanism.
- **Monotonic reads:** a user should not see state jump backward when routed between replicas at different lags; apply sticky routing or session consistency.
- **Snapshot across pages:** pages share one data version; pinning one replica alone does not share snapshots across separate transactions.

A cursor can carry a version/LSN marker if the system can wait for or route to a replica caught up to that marker. Yet **simply stuffing a timestamp into a cursor does not make a replica consistent**; the server must actually enforce waiting or routing per system capabilities.

For critical workflows, never assume reading a replica immediately equals reading the primary post-commit. Measure replication lag and define behavior when replicas fall behind.

## 15. Cursor Security and Durability

Cursors come back as client input on follow-up requests. Essential controls:

1. **Sign or look up tokens:** HMAC protects integrity; random server-side lookup tokens hide contents.
2. **Bind filters:** cursors apply only to the tenant, permissions, filters, and sort order they were created for.
3. **Never replace authorization:** a cursor is not an access token and grants no permission to read rows.
4. **Cap token size:** reject oversized tokens or invalid payloads before querying the database.
5. **Versioning:** when sort orders or cursor schemas change, handle old tokens with clear rules.
6. **Expiry:** cursors can expire when tied to snapshots or server-side state; even pure keyset cursors benefit from an expiration policy.
7. **Avoid leaking sensitive info:** HMAC does not encrypt; avoid embedding emails, PII, or internal details unnecessarily.

A valid cursor only proves the token fits the pagination contract; the repository must still enforce tenant and permission filters in the SQL query.

## 16. Testing Consistency Under Concurrent Writes

Testing pagination solely on a static dataset misses drift bugs. Build concurrent test scenarios:

### Scenario A — Insert Ahead of Boundary

1. Seed 100 deterministically ordered rows.
2. Fetch page 1 with page size 20.
3. Insert a new row sorting ahead of all existing rows.
4. Fetch page 2 via OFFSET.
5. Check whether the last row of page 1 repeats.
6. Repeat the same scenario using keyset.

Expected: OFFSET can duplicate rows; keyset avoids shifting the boundary on pre-cursor inserts when existing sort keys do not change.

### Scenario B — Delete Ahead of Boundary

1. Fetch page 1.
2. Delete a row ahead of page 2.
3. Continue with OFFSET.
4. Compare with keyset.

Expected: OFFSET can skip the next row; keyset resumes from the last key, unless the target row itself was deleted or changed its key/filter match.

### Scenario C — Updating Sort Fields

An unseen row updates `priority` or `created_at` to jump across the cursor. Verify duplicates/omissions and clarify whether that matches acceptable live-feed behavior or violates a snapshot contract.

### Scenario D — Snapshot Transaction

1. Open a `REPEATABLE READ` transaction.
2. Read page 1.
3. Another transaction inserts/updates/deletes and commits.
4. Read page 2 inside the first transaction.
5. Verify visible rows remain at the initial snapshot.
6. Try reading page 2 on a fresh connection/transaction and observe the difference.

### Scenario E — COUNT and Data Pages

Run COUNT and page queries in separate transactions while inserting/deleting records. Verify the API can return total and items from different snapshots. Then test inside a single snapshot transaction if exact alignment is required.

### Scenario F — Tenant and Tampered Cursors

Modify filter, sort, or tenant inside a cursor, flip bytes, send oversized tokens, and send expired tokens. The server must reject them per contract and never return unauthorized data.

Tests should assert **actual returned row IDs, ordering, uniqueness, counts, snapshot/versions, and access rights**. Merely asserting HTTP 200 proves nothing about pagination correctness.

## 17. Operational Metrics to Monitor

| Category | Metric |
| --- | --- |
| Experience | p50/p95/p99 latency by page size and query type |
| Throughput | Pages/sec, rows returned/sec |
| Database | Rows scanned/returned, buffer hit/read, CPU, and I/O |
| Queries | Query plans, index usage, sort counts, offset depth |
| Concurrency | Lock waits, deadlocks, transaction duration |
| Snapshots | Oldest transaction age, long-held snapshots, vacuum impact |
| Cursors | Invalid/expired token rate, filter/sort mismatches |
| Replicas | Replication lag, read-after-write misses |
| Correctness | Duplicate IDs, skipped key ranges, snapshot total vs. items mismatches |

Break down metrics by **query type and page depth**. A fast page 1 does not prove page 5,000 is fast; an overall p99 can mask deep queries or rare filters.

Never attach cursor tokens, sensitive tenant IDs, emails, or free-form filter values as high-cardinality metric labels. Use controlled tracing and logging to investigate without leaking user data.

## 18. Choosing a Pagination Contract per Use Case

| Use case | Typically suitable approach | What must be disclosed |
| --- | --- | --- |
| Small admin table with page jumps | OFFSET/LIMIT + total ORDER BY | Live list; may shift across pages |
| New-articles feed | Keyset by `created_at` + ID | New items may appear depending on key position; not a snapshot |
| Immutable transaction history | Keyset by stable timestamp/ID | Retention rules and ordering |
| Report needing exact totals | Short snapshot transaction or materialized snapshot | Capture timestamp and data scope |
| Multi-million-row export | Asynchronous export job from snapshot | Job status, file, expiry, checksum |
| Lists read from replicas | Keyset or offset + consistency policy | Replica lag, read-your-writes, and routing |
| Async-synced search index | Cursor on index sort key | Sync lag and handling of mutating docs |

Do not force one pagination style across every API just because a framework ships a `Pageable` interface. Good abstractions let products choose matching semantics and bounds.

## 19. Common Misconceptions

**"`ORDER BY created_at` guarantees stable pagination."** Not when timestamps tie. Append a unique key as a tie-breaker.

**"OFFSET always returns the exact next page."** It returns a relative slice of the current result; inserts/deletes ahead can cause duplicates or skips.

**"Keyset guarantees all pages share a snapshot."** No. It resumes by key, while rows behind the cursor can still be inserted, updated, or deleted.

**"Sticking to one replica suffices for a snapshot."** No. Two separate transactions on the same replica can still observe different snapshots.

**"`REPEATABLE READ` can be held open until the user finishes browsing."** Technically possible in some setups, yet usually pins connections and snapshots far too long; weigh vacuum, pools, timeouts, and session lifecycles.

**"Base64 cursors cannot be edited."** False. Base64 is plain encoding; use HMAC or opaque tokens to protect integrity.

**"Having an exact total always gives better UX."** Not always. COUNT can be expensive and snapshot-skewed; many UIs only need `hasNext`.

**"A high-water mark ID is a snapshot."** No. IDs do not guarantee commit order, and older rows can still mutate or be deleted.

**"Keyset eliminates the need for indexes."** False. Keyset relies on suitable indexes to seek and sort efficiently.

**"All concurrent anomalies are pagination bugs."** No. If an API documents a live feed, newly arriving rows on later pages can be valid behavior. The bug is failing to specify or uphold the promised semantics.

## 20. Self-Check Questions and Exercises

**Question 1.** Page 1 uses `ORDER BY created_at DESC LIMIT 20` without a secondary key. Why can boundary rows appear inconsistently?

**Answer:** Multiple rows can share `created_at`, leaving their relative order indeterminate. Append a unique key such as `ORDER BY created_at DESC, id DESC`.

**Question 2.** A new row is inserted at the head after a user views page 1. Why can OFFSET page 2 repeat page 1's last item?

**Answer:** Existing rows shifted down one slot, yet offset still skips the same number of leading positions; thus an already-seen item lands inside the returned slice.

**Question 3.** Does keyset on `(created_at, id)` guarantee page 2 data matches the exact state when browsing started?

**Answer:** No. It avoids offset shifts when new rows appear ahead of the cursor, yet rows behind it can still be inserted, edited, or deleted. Use snapshots if point-in-time consistency is required.

**Question 4.** Under PostgreSQL `READ COMMITTED`, do two SELECT statements in the same transaction necessarily read the same snapshot?

**Answer:** No. Under READ COMMITTED, each statement gets its own snapshot. Only `REPEATABLE READ` inside the same transaction maintains a consistent snapshot per PostgreSQL semantics.

**Question 5.** Why avoid keeping a `REPEATABLE READ` transaction open for minutes while a client clicks page by page?

**Answer:** It pins a connection and snapshot, straining the connection pool and hindering vacuum cleanup of old row versions. Consider live cursors, materialized snapshots, or export jobs.

**Question 6.** An API needs exact total counts and page items from the same snapshot. Can it run COUNT and SELECT page in separate requests using default transactions?

**Answer:** Not guaranteed. Both must run within one snapshot transaction or a managed snapshot/materialization.

**Exercise A — Simulate OFFSET:** Seed 60 articles, page size 10. Fetch page 1, insert an article with the largest sort key, then fetch page 2 via OFFSET. Record the duplicated ID. Repeat by deleting an article ahead of the boundary and identify the skipped ID.

**Exercise B — Build Keyset:** Create a PostgreSQL query with `tenant_id`, `status`, and `created_at DESC, id DESC`. Design a cursor carrying `lastCreatedAt`, `lastId`, sort version, and filter fingerprint. Add a matching composite index and inspect the plan on sufficiently large data.

**Exercise C — Snapshot Export:** Design an export job for 1 million orders where every row and total reflect one point in time. Compare keeping a read-only transaction in the worker against materializing IDs/values, noting costs and cleanup.

**Exercise D — Concurrency Test:** Use two independent JDBC connections. Connection A reads page 1; Connection B inserts, deletes, or updates sort keys; Connection A reads page 2. Run variations across `READ COMMITTED`, `REPEATABLE READ`, OFFSET, and keyset; record differences and explain them against the API contract.

**Exercise E — Replica Reads:** Simulate replica lag after creating an article. Design a read-your-writes guarantee or explain acceptable lag tolerances. Do not rely on a timestamp cursor as a fake synchronization mechanism.

When designing pagination, first answer **whether users are browsing a live stream or a fixed snapshot**. Then choose total ordering, OFFSET or keyset, snapshot level, cursors, indexes, and replica read policies accordingly. Consistency comes not from adding `LIMIT` to SQL, but from a clearly defined data contract upheld across the entire query lifecycle.
