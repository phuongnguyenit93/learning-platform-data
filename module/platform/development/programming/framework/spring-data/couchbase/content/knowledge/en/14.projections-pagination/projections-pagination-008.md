# Keyset Pagination with Explicit SQL++ Conditions

In **Spring Data Couchbase**, the familiar way to paginate is passing `Pageable` with a page number and executing SQL++ containing `LIMIT` and `OFFSET`. When datasets grow large or lists frequently receive new records, "skipping the first N rows" can both consume extra resources and cause rows to repeat or be skipped as their positions shift.

**Keyset pagination (seek pagination)** solves part of that problem by storing **the sort key tuple of the last displayed row**. Instead of starting from a positional index, the next page uses an explicit `WHERE` condition to select rows **coming after those keys** under the exact same `ORDER BY`.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_COUCHBASE** module. We build the solution from SQL++ to the Java SDK, custom repositories, projections, indexes, scan consistency, and reactive APIs so that **ordering, cursors, and data scoping** remain accurate in production.

After this lesson, you will be able to:

1. Write keyset conditions for single keys and composite keys, including mixed `ASC`/`DESC` directions.
2. Pick a unique tiebreaker such as `META(c).id` and handle non-unique sort fields.
3. Use `LIMIT pageSize + 1` to compute `hasNext` without a total-count query.
4. Map SQL++ result rows to DTOs and construct cursors from the **last row actually returned to the client**.
5. Design safe cursors bound to filters/tenant/sort and resistant to misuse or token tampering.
6. Assess risks from `NULL`, `MISSING`, sort-key updates, TTL, and lagging index reads.
7. Read `EXPLAIN` to verify index usage, `Fetch`, `Order`, and the cost of keyset predicates.

> **Terminology note:** "Keyset pagination" here means *seek pagination* based on a **tuple of sort values**. It is **not the same** as Couchbase KV `collection.get(documentId)` or SQL++ `USE KEYS` fetching a single document by known ID.

## 1. Context: from page numbers to "Load more"

Suppose a document in bucket `shop`, scope `crm`, collection `customers` has the body:

~~~json
{
  "fullName": "Tran Minh",
  "email": "minh@example.test",
  "active": true,
  "tenantId": "tenant-01",
  "createdAt": "2026-11-20T08:15:00.000Z"
}
~~~

The document key is `customer::42`, stored in Couchbase metadata.

The API wants to return active customers, newest first, 20 rows at a time. With offset pagination:

~~~sql
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 20 OFFSET 20000;
~~~

To return a page starting after 20,000 rows, the Query Engine may need to process many index entries or intermediate rows before discarding the prefix. Indexes can help, yet `LIMIT 20` **does not prove the whole query processes only 20 rows**.

In keyset pagination, the client replaces the page number with a cursor:

~~~json
{
  "afterCreatedAt": "2026-11-20T08:15:00.000Z",
  "afterId": "customer::42"
}
~~~

The next-page query finds documents whose sort key tuple is **smaller** than this tuple under `DESC` order. No `OFFSET` is needed.

### When does it fit?

| UI requirement | Approach to consider | Why |
| --- | --- | --- |
| "Load more" feed, infinite scroll | Keyset/cursor | Advances past the last key without needing total pages |
| Batch sync, sequential large-set processing | Keyset with suitable checkpointing | Resumes from the last processed watermark |
| Jumping straight to "page 500" | Offset or another navigation design | Keyset requires the prior position's cursor |
| Report requiring an unchanging set for the session | Dedicated snapshot/export | Keyset **does not create a snapshot** over mutating data |
| Fetching one document by known ID | KV get or `USE KEYS` | Not a pagination problem |

Keyset is not automatically faster than offset in every case. Efficiency depends on predicates, sorting, indexes, and the Query Service plan.

## 2. First prerequisite: establish a total order

Suppose we sort by `createdAt DESC`. Two customers can share the exact same timestamp due to concurrent imports or millisecond precision. Using only:

~~~sql
ORDER BY c.createdAt DESC
~~~

leaves the order among tied rows **unspecified**. A cursor holding only `createdAt` cannot distinguish positions within that group.

Solution: append a unique key as the final tiebreaker:

~~~sql
ORDER BY c.createdAt DESC, META(c).id DESC
~~~

`META(c).id` retrieves the document key; it differs from `c.id`, which is merely a property in the JSON body if present.

Within a single-source collection, the document key is unique and typically stable. The pair (`createdAt`, `id`) therefore establishes a total order over filtered documents, assuming `createdAt` types and values are standardized.

### Illustrative data

With order `createdAt DESC, id DESC`:

| Order | `createdAt` | Document key |
| ---: | --- | --- |
| 1 | 2026-11-20T10:00:00.000Z | `customer::109` |
| 2 | 2026-11-20T10:00:00.000Z | `customer::108` |
| 3 | 2026-11-20T10:00:00.000Z | `customer::107` |
| 4 | 2026-11-20T09:00:00.000Z | `customer::106` |
| 5 | 2026-11-19T18:00:00.000Z | `customer::105` |

With page size 2, the first page returns `109` and `108`. The cursor must store (`2026-11-20T10:00:00.000Z`, `customer::108`), not just the timestamp.

**Scope note:** if `JOIN` or `UNNEST` generates multiple rows from a single document, `META(c).id` can repeat across rows; in that case include a unique key for the **result row**, not only the source document.

## 3. From `ORDER BY` to a `WHERE` expression

The core of keyset pagination is a **lexicographic comparison expression**.

With two ascending keys:

~~~sql
ORDER BY c.fullName ASC, META(c).id ASC
~~~

a row comes **after** cursor (`lastName`, `lastId`) when:

~~~sql
c.fullName > $lastName
OR (
    c.fullName = $lastName
    AND META(c).id > $lastId
)
~~~

Reading it: if the name is strictly greater, the row certainly comes after; if names tie, compare document keys.

With two descending keys:

~~~sql
ORDER BY c.createdAt DESC, META(c).id DESC
~~~

the post-cursor condition flips direction:

~~~sql
c.createdAt < $afterCreatedAt
OR (
    c.createdAt = $afterCreatedAt
    AND META(c).id < $afterId
)
~~~

This comparison does not depend on page numbers. It defines a **boundary in the data order**.

### General formula for two keys

Given `ORDER BY k1 direction1, k2 direction2`, after cursor (`v1`, `v2`):

~~~text
(k1 comes after v1 per direction1)
OR
(k1 = v1 AND k2 comes after v2 per direction2)
~~~

The "comes after" operator is:

- `>` when the key is sorted `ASC`;
- `<` when the key is sorted `DESC`.

This predicate must be combined **alongside** all business filters in `WHERE` from the first page, never replacing those filters.

## 4. Complete SQL++ for the first page

For `createdAt DESC, id DESC`, assume `createdAt` is stored in every document as an ISO-8601 UTC string with uniform length and precision.

~~~sql
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
  AND c.createdAt IS NOT MISSING
  AND c.createdAt IS NOT NULL
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT $limit;
~~~

With page size 20, pass `limit = 21`. Up to 21 rows are returned by the query, while the API exposes at most 20 to the client.

You must return `createdAt` and `id` (or keep them internally in the mapper) because the application needs them to construct the cursor. If the projection selects only `fullName`/`email` and drops both sort keys, the application lacks the data to build the next-page cursor.

### Why does the query filter `MISSING`/`NULL`?

This is an **intentional data policy** so the `<` range condition operates over comparable timestamps. The query does not automatically fix wrong JSON types; the application needs corresponding validation/migration.

If business rules require displaying documents missing `createdAt` as well, do not silently omit them. Design a normalized sort key with a fallback or a cursor expression and algorithm covering `MISSING`/`NULL` groups.

## 5. Complete SQL++ for the next page

After the client has seen a final row with:

~~~json
{
  "id": "customer::108",
  "createdAt": "2026-11-20T10:00:00.000Z"
}
~~~

The next page runs:

~~~sql
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
  AND c.createdAt IS NOT MISSING
  AND c.createdAt IS NOT NULL
  AND (
      c.createdAt < $afterCreatedAt
      OR (
          c.createdAt = $afterCreatedAt
          AND META(c).id < $afterId
      )
  )
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT $limit;
~~~

Named parameters:

~~~json
{
  "tenantId": "tenant-01",
  "afterCreatedAt": "2026-11-20T10:00:00.000Z",
  "afterId": "customer::108",
  "limit": 21
}
~~~

This page can return `customer::107` even though its `createdAt` equals the cursor's, because its ID key comes after in `DESC` order. If the condition were only `c.createdAt < $afterCreatedAt`, document `107` would be **skipped**.

Likewise, using `<=` on the timestamp without the secondary key can cause already-displayed rows to **repeat**.

### Invariants to preserve between first and subsequent pages

- `FROM` targets the same keyspace.
- `tenantId`, `active`, and all authorization/document-type predicates remain identical.
- `ORDER BY` keeps both the same key list and the same ASC/DESC directions.
- The cursor holds values for every key determining order.
- The keyset predicate sits in `WHERE` **before** `ORDER BY`/`LIMIT`, not filtered in Java after taking 20 rows.
- Set `LIMIT pageSize + 1` to detect whether more rows exist if the API returns `hasNext`.

## 6. Hand-traced example with duplicate keys

Suppose page size is 2 and the sorted result set is:

~~~text
1. createdAt=10:00, id=109
2. createdAt=10:00, id=108
3. createdAt=10:00, id=107
4. createdAt=09:00, id=106
5. createdAt=18:00 previous day, id=105
~~~

The first page queries `LIMIT 3` and receives rows `109`, `108`, `107`.

- Return to client: `109` and `108`.
- `hasNext = true` because a third row exists.
- Cursor: (`10:00`, `108`), **not** (`10:00`, `107`).

Page two starts after `108`. The query returns `107`, `106`, `105`:

- Return to client: `107` and `106`.
- `hasNext = true`.
- Cursor: (`09:00`, `106`).

Page three returns `105`, with no extra row; `hasNext = false` and `nextCursor = null` in the illustrative API contract.

If the cursor were built from the look-ahead row (`107` on the first page), row `107` would never be returned to the client. This is a common off-by-one bug.

| Case | Rows received by query when `pageSize = 2` | API content | `hasNext` |
| --- | ---: | --- | --- |
| No data left | 0 | Empty | false |
| One row left | 1 | One row | false |
| Exactly two rows left | 2 | Two rows | false |
| Three or more rows left | 3 (from `LIMIT 3`) | First two rows | true |

## 7. Two keys with mixed sort directions

Not all `ORDER BY` criteria share the same direction. For instance, sorting highest score first, with ascending ID on ties:

~~~sql
ORDER BY c.score DESC, META(c).id ASC
~~~

The predicate **after** cursor (`lastScore`, `lastId`):

~~~sql
AND (
    c.score < $lastScore
    OR (
        c.score = $lastScore
        AND META(c).id > $lastId
    )
)
~~~

The `<` for `score` and `>` for ID differ because their sort directions differ.

| `ORDER BY` | Key 1 comparison | Key 2 comparison when key 1 ties |
| --- | --- | --- |
| `k1 ASC, k2 ASC` | `k1 > v1` | `k2 > v2` |
| `k1 ASC, k2 DESC` | `k1 > v1` | `k2 < v2` |
| `k1 DESC, k2 ASC` | `k1 < v1` | `k2 > v2` |
| `k1 DESC, k2 DESC` | `k1 < v1` | `k2 < v2` |

When the UI switches sort direction, **the old cursor is no longer valid**. It must be reset for the new order; never swap `ORDER BY` while reusing an old predicate or keyset token.

### Scaling from two keys to three keys

Example:

~~~sql
ORDER BY c.tier ASC,
         c.createdAt DESC,
         META(c).id ASC
~~~

Corresponding condition:

~~~sql
AND (
    c.tier > $afterTier
    OR (
        c.tier = $afterTier
        AND c.createdAt < $afterCreatedAt
    )
    OR (
        c.tier = $afterTier
        AND c.createdAt = $afterCreatedAt
        AND META(c).id > $afterId
    )
)
~~~

This expresses "compare the first key differing from the cursor; if equal, move to the next key." With `n` keys, you build comparison branches from left to right. Every additional cursor field also complicates indexes and testing. Do not expose arbitrary multi-column sorting if the real API supports only a handful of sort orders.

## 8. Parenthesizing `WHERE` properly and keeping filters intact

First-page query filter:

~~~sql
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
  AND c.type = "customer"
~~~

Subsequent pages **must keep** all three conditions and **append** the cursor predicate:

~~~sql
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
  AND c.type = "customer"
  AND (
      c.createdAt < $afterCreatedAt
      OR (
          c.createdAt = $afterCreatedAt
          AND META(c).id < $afterId
      )
  )
~~~

Never omit parentheses like this:

~~~sql
-- WRONG: the OR branch can bypass tenant and active.
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
  AND c.createdAt < $afterCreatedAt
  OR META(c).id < $afterId;
~~~

Because of operator precedence, the branch after `OR` can match documents outside the tenant or inactive records. That is not just a pagination bug—it can cause **cross-tenant data leakage**.

If Spring Data stores multiple entity types in one collection, custom SQL++ also needs the corresponding discriminator condition. `#{#n1ql.filter}` used in some Spring Data Couchbase entity queries **does not mean** hand-written SDK queries automatically receive type filters. Add the predicate matching your actual data model.

## 9. `NULL`, `MISSING`, and data type differences

Couchbase is a document database; a field may hold a value, be `NULL`, or be absent from the document (`MISSING`). A sort query can place these states in an order, yet `>`/`<` comparisons in `WHERE` **do not automatically mirror every NULL/MISSING ordering rule**.

For example, do not assume:

~~~sql
WHERE c.createdAt < $afterCreatedAt
~~~

will include `NULL`/`MISSING` rows the exact way `ORDER BY` places them. For timestamps, enforce:

- `createdAt` is required at document creation.
- Store uniformly: numeric epoch timestamps or ISO-8601 UTC strings **normalized to consistent precision**.
- Avoid mixing strings, numbers, nulls, and missing fields in a single sort key without an explicit policy.
- For legacy documents missing the field, migrate them or define a suitable normalized sort expression.
- Use the exact same normalized expression in `ORDER BY`, the cursor predicate, and any supporting index.

For instance, `WHERE c.createdAt IS NOT MISSING AND c.createdAt IS NOT NULL` **excludes** documents without timestamps. Do that only if permitted by the business contract; never call it a "general solution" when the product must display every record.

### String sorting and language collation

For Vietnamese `fullName` values, SQL++ string order may differ from expectations regarding accents, casing, and Unicode normalization. If business rules demand natural linguistic order, create a normalized sort key or an explicitly designed collation strategy. Do not use raw display names as cursors when backend and client could disagree on order.

### Mutable sort fields

`createdAt` is generally better suited than `updatedAt` for feeds because it stays immutable after creation. If sorting by `updatedAt` or `score`, updates can move a document across the cursor boundary. Even a mathematically sound keyset predicate can **duplicate or skip** documents across a sequence of requests when the sort key mutates.

## 10. Java SDK: repository adapter with explicit cursors

In Spring Data Couchbase, `Pageable`/`PageRequest` works well for numbered pagination. However, keyset predicates can be intricate and require `META(c).id` control. In that situation, a **custom repository adapter** using the Couchbase Java SDK is a clean choice.

Define the read model and logical cursor token:

~~~java
import java.util.List;

public record CustomerCard(
        String id,
        String createdAt,
        String fullName,
        String email) {}

public record SeekCursor(
        String createdAt,
        String documentId) {}

public record SeekPage(
        List<CustomerCard> items,
        boolean hasNext,
        SeekCursor nextCursor) {}
~~~

Illustrative synchronous method:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// Method inside a custom repository/service receiving a configured Cluster.
public SeekPage findActiveCustomers(
        Cluster cluster,
        String tenantId,
        int pageSize,
        SeekCursor after) {

    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("pageSize must be 1..100");
    }
    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalArgumentException("tenantId is required");
    }
    if (after != null &&
            (after.createdAt() == null || after.createdAt().isBlank()
            || after.documentId() == null || after.documentId().isBlank())) {
        throw new IllegalArgumentException("Invalid cursor");
    }

    // Concatenate only fixed SQL++ fragments defined by the application.
    String seekPredicate = after == null ? "" : """
        AND (
            c.createdAt < $afterCreatedAt
            OR (
                c.createdAt = $afterCreatedAt
                AND META(c).id < $afterId
            )
        )
        """;

    String statement = """
        SELECT META(c).id AS id,
               c.createdAt AS createdAt,
               c.fullName AS fullName,
               c.email AS email
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.tenantId = $tenantId
          AND c.active = TRUE
          AND c.createdAt IS NOT MISSING
          AND c.createdAt IS NOT NULL
        """ + seekPredicate + """
        ORDER BY c.createdAt DESC, META(c).id DESC
        LIMIT $limit
        """;

    JsonObject parameters = JsonObject.create()
            .put("tenantId", tenantId)
            .put("limit", pageSize + 1);

    if (after != null) {
        parameters.put("afterCreatedAt", after.createdAt());
        parameters.put("afterId", after.documentId());
    }

    QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(parameters));

    List<CustomerCard> fetched = result.rowsAsObject()
            .stream()
            .map(row -> new CustomerCard(
                    row.getString("id"),
                    row.getString("createdAt"),
                    row.getString("fullName"),
                    row.getString("email")))
            .toList();

    boolean hasNext = fetched.size() > pageSize;
    List<CustomerCard> visible = hasNext
            ? fetched.subList(0, pageSize)
            : fetched;

    SeekCursor nextCursor = hasNext
            ? new SeekCursor(
                    visible.get(visible.size() - 1).createdAt(),
                    visible.get(visible.size() - 1).id())
            : null;

    return new SeekPage(visible, hasNext, nextCursor);
}
~~~

This code contains **example methods and records** to place into appropriate Java classes/files in your project. `Cluster` is managed by your Couchbase configuration—never create it per request.

Key design choices:

1. `pageSize` is capped at 1–100 per an **illustrative application policy**, not a Couchbase limit.
2. Both the first and subsequent pages share the **exact same filters, sort, and select list**.
3. `seekPredicate` has only two **developer-controlled fixed string branches**; cursor/tenant/limit values are passed as named parameters. Never concatenate user input into SQL++.
4. `META(c).id AS id` supplies the document key for mapping and acts as the tiebreaker.
5. `LIMIT pageSize + 1` performs look-ahead; the extra element is excluded from client output.
6. `nextCursor` comes from the last row in `visible`, **not** from the last element of `fetched`.
7. No `COUNT` runs just to determine `hasNext`.
8. If the SDK encounters wrongly typed values, query failures, or timeouts, the adapter must handle errors, log appropriately, and map to the API contract.

**Do not treat this code as snapshot pagination:** if documents change `createdAt`, get deleted, or are added between requests, the result set still shifts.

## 11. Boundary between `Pageable`, Spring Data repositories, and custom SQL++

Spring Data repositories can support:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    Page<Customer> findByActiveTrue(Pageable pageable);
}
~~~

This makes sense when the UI **jumps by page number** and the framework manages offset/count pagination on supported query paths.

However, a keyset cursor is not just another `PageRequest.of(page, size)`. It needs comparison predicates built from **the last row's values**. To implement it accurately when sorting by `META().id`, use a custom repository/SDK or a verified `CouchbaseTemplate`/query mechanism rather than forcing cursor semantics into standard `Pageable`.

### `@Query` and `Pageable`

For entity queries:

~~~java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND active = $1")
Page<Customer> findActiveByQuery(boolean active, Pageable pageable);
~~~

Spring Data Couchbase can append `ORDER BY`, `LIMIT`, and `OFFSET` based on `Pageable`. If you hardcode them in the inline query and also pass `Pageable`, SQL++ may end up with **duplicate clauses** or an unexpected ordering.

For keyset pagination, pick **one single place controlling both the cursor `WHERE` clause and `ORDER BY/LIMIT`**. When queries return custom DTOs/records, also test alias mapping and converters on your exact Spring Data Couchbase version.

### `CouchbaseTemplate` and reactive APIs

`CouchbaseTemplate` and `ReactiveCouchbaseTemplate` are useful for entity mapping and various queries. Still, custom query APIs, converters, and DTO support can vary by version. If using templates instead of the SDK directly, verify:

- Does the query place the keyset predicate before the limit step?
- Is `META(c).id` mapped properly?
- Does sorting by document ID use metadata or merely a body `id` field?
- Is the cursor built from values selected in the result row?
- Does the reactive path avoid blocking queries or `block()` on an event loop?

Reactive programming does not change key-comparison logic and does not fix a query lacking indexes.

## 12. Designing cursors for REST APIs

Instead of making clients pass three technical parameters directly, you can expose an **opaque** cursor.

First page:

~~~http
GET /customers/feed?limit=20
~~~

Abbreviated response:

~~~json
{
  "items": [
    {
      "id": "customer::109",
      "createdAt": "2026-11-20T10:00:00.000Z",
      "fullName": "An",
      "email": "an@example.test"
    }
  ],
  "hasNext": true,
  "nextCursor": "eyJ2IjoxLCJ..."
}
~~~

The token in the example is illustrative, not generated by an actual signing algorithm. When the client sends:

~~~http
GET /customers/feed?limit=20&cursor=eyJ2IjoxLCJ...
~~~

the backend decodes the cursor, verifies it, and binds the sort key values into the SQL++ query.

### Logical payload inside the token

~~~json
{
  "v": 1,
  "after": {
    "createdAt": "2026-11-20T10:00:00.000Z",
    "id": "customer::108"
  },
  "sort": "createdAt_desc__id_desc",
  "tenant": "tenant-01",
  "filterHash": "sha256-of-canonical-filter",
  "pageSize": 20,
  "expiresAt": "2026-11-20T11:00:00Z"
}
~~~

This is a **suggested design**, not a mandatory Couchbase schema. Applications can encode JSON with Base64URL and attach an HMAC signature to detect tampering. Base64URL **does not encrypt secrets**: anyone holding the token can decode its contents. If cursors contain sensitive data, minimize the payload or use encryption / opaque server-side references.

Token validation workflow:

1. Check maximum length and token format.
2. Verify the signature/HMAC with a backend-managed secret key using constant-time comparison where appropriate.
3. Verify token version `v` is supported and check expiration.
4. Confirm token `tenant` matches the authenticated tenant—never treat the token as the sole source of permissions.
5. Verify sort, filter hash, and page size per API policy; if filters changed, **the old cursor is invalid**.
6. Validate `createdAt` formatting and `id` validity; bind both into SQL++, never concatenate into query text.
7. If invalid or expired, return a clear validation error instructing the caller to restart from page 1.

Never accept `afterId` directly from a user while skipping tenant checks or filter bindings. Cursors are not an authorization mechanism.

## 13. Is a cursor a snapshot token?

**No.** A keyset cursor designates only a relative position along a sort key tuple. It does not lock or snapshot a set of documents at a point in time.

Scenarios:

| Change between two requests | Offset | Keyset |
| --- | --- | --- |
| New document inserted before current point | May repeat seen rows due to offset shift | Usually avoids index-shift repeats, though new items before cursor may be missed |
| Document deleted before current point | May skip rows due to offset shift | Does not rely on positional counting, though deleted doc naturally disappears |
| Sort field modified on a seen document | May repeat/skip | Can still repeat/skip if document crosses cursor boundary |
| Non-sort, non-filter field modified | Position usually unchanged | Position usually unchanged; read content may reflect update |
| TTL expires a document | Result set shifts | Expired document drops out of traversal |
| Index reflects changes with lag | Depends on consistency | Still depends on consistency |

`REQUEST_PLUS` can instruct a query to wait for indexes to catch up to mutations completed by request time under scan consistency rules, yet **it does not provide a shared snapshot** across multiple HTTP calls.

### What if you must process an immutable set?

If business rules require "process every document present in the set at 08:00," consider a dedicated design:

- Materialize the ID list or an on-demand snapshot/export.
- Attach a watermark and define clear set-membership rules.
- Use a transaction/snapshot mechanism suited to Server capabilities and job duration bounds.
- For long jobs, persist checkpoints and design idempotency for safe retries on failure.

Never promise snapshot correctness using only `ORDER BY` and keyset. CAS protects only **a single document's** version during conditional writes; it is not a collection-wide snapshot marker and is unsuitable as a cursor sort key.

## 14. Reading `EXPLAIN`: is keyset actually faster?

A typical keyset query:

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = "tenant-01"
  AND c.active = TRUE
  AND c.createdAt IS NOT MISSING
  AND c.createdAt IS NOT NULL
  AND (
      c.createdAt < "2026-11-20T10:00:00.000Z"
      OR (
          c.createdAt = "2026-11-20T10:00:00.000Z"
          AND META(c).id < "customer::108"
      )
  )
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 21;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_customers_tenant_active_created
ON `shop`.`crm`.`customers` (
    tenantId,
    active,
    createdAt DESC
);
~~~

**This is only an index to investigate.** Full optimization of `ORDER BY createdAt DESC, META(c).id DESC` also depends on how the optimizer handles document keys, ordering, and index structure; `fullName` and `email` are not in the declared index keys, so the Query Engine may need a `Fetch`. If the collection holds multiple document types, consider a discriminator filter and matching index.

When inspecting `EXPLAIN`/profiling, check:

- **IndexScan:** does it choose an index aligned with tenant, active, and the range on `createdAt`?
- **Span/range:** does the cursor predicate narrow the scan range, or does the server still scan many entries?
- **`Order`:** does the Query Service perform an extra sort because the index does not already supply the exact order?
- **`Fetch`:** must document bodies be read for projection or predicates?
- **`covers`:** does the index cover the fields needed for reading and sorting?
- **`Limit`:** is it applied early, or after expensive operators?
- **Scanned rows and latency:** actual metrics on page 1 and deep cursors, not just output row counts.

### Fair comparison against offset

Baseline:

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = "tenant-01"
  AND c.active = TRUE
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 21 OFFSET 200000;
~~~

Keep the same dataset, filters, sort, projection, indexes, and scan consistency. Compare scanned entries, `Fetch`, `Order`, and p95 latency. With keyset queries containing `OR`, the optimizer may not choose the ideal index as expected. Never conclude "removing OFFSET means the query is always O(pageSize)."

### Indexes and write overhead

Wide indexes serve reads well at the expense of storage, index update time, and write amplification. In multi-workload Couchbase deployments, choose indexes for genuinely common sorts rather than letting clients sort by dozens of arbitrary fields.

## 15. How can keyset pagination, `Page`, and `Slice` fit together?

`Page<T>` exposes `getTotalElements()` and `getTotalPages()`. This can force the application to run a `COUNT` query across the entire filter even when the data page fetches only 20 rows.

`Slice<T>` provides the current content and `hasNext()` without a total, typically via `pageSize + 1` look-ahead.

However:

- A `Slice` retrieved via `PageRequest.of(page, size)` can still use offset. `Slice` does not mean **keyset**.
- Keyset normally uses a **dedicated cursor token** instead of `pageNumber`, which is why a result DTO like `SeekPage` in the example is clearer.
- You can wrap keyset results in a `Slice`-like type, but avoid implying callers can call `nextPageable()` to locate the next page; standard `Pageable` carries no cursor.
- Unless the UI truly needs an exact total, never run `COUNT` just to compute `hasNext`.

| Approach | How next page is found | Total elements | Characteristics |
| --- | --- | --- | --- |
| `Page<T>` + `Pageable` | Page number / offset | Yes | Fits numbered-page UI; count can be costly |
| `Slice<T>` + `Pageable` | Page number / offset | No | Avoids count; still pays offset cost |
| Custom keyset/cursor | Last row's sort key tuple | Not by default | Great for sequential feeds; needs stable filter/sort/cursor |
| KV get by ID | Specific document key | Not pagination | Reads a single document by known key |

These are distinct contracts. Do not switch `Page` to `Slice` and claim you migrated to keyset pagination.

## 16. Cursors and query security

SQL++ parameter binding protects **values**, not access permissions.

Principles:

1. Derive tenant and permissions from the authenticated context, never from a client-supplied cursor.
2. Data-scoping predicates (`tenantId`, entity type, permissions) must be enforced on **every page**.
3. Parenthesize the entire keyset `OR` clause before combining it with `AND` conditions.
4. Use an allowlist of fixed sorts; never turn `sort=...` from a URL into arbitrary SQL++ text.
5. Never splice keyspace or field names from client input into a query unvalidated.
6. Cursor tokens can be guessed or tampered with: add signatures, expirations, and filter bindings where needed.
7. Return lean DTOs, not entities holding sensitive fields unrequested by the API.
8. If per-document authorization accuracy is required, validate predicates and authorization policies independently of the cursor.

One missing pair of parentheses around `OR` in `WHERE` can bypass a tenant filter—far more dangerous than duplicate rows.

## 17. Operating with Spring Data, TTL, CAS, and reactive APIs

### Projection

You can use interface projections or DTOs to limit Java-exposed fields. Yet declaring a small DTO **does not guarantee** SQL++ transmits fewer fields; inspect the actual query, aliases, and `META(c).id`. With keyset, retain every sort key needed to build the cursor.

### CAS

CAS serves **optimistic locking** when editing documents. Keyset cursors use ordering to continue reading. Never put CAS into a "comes after" predicate because CAS is neither a business order nor a global timestamp. If the UI supports inline editing per row, store CAS **separately** for the update flow.

### TTL

Documents expiring via TTL can vanish between page fetches. Keyset cannot resurrect expired documents, though it generally reduces offset shifts caused by deleting items ahead of the current position. Clearly define how much result-set drift the application tolerates.

### Reactive

Both the Couchbase Java SDK and Spring Data Couchbase provide reactive APIs, yet the keyset `WHERE` algorithm stays identical. In WebFlux, use the reactive query path and never call `block()` on an event loop. Bound page size even with backpressure; an unbounded SQL++ query can still exhaust server resources.

### Transactions

Couchbase transactions can be essential for multi-document invariants, not a default tool for holding an indefinite cursor across HTTP requests. Normal keyset feeds tolerate live changes; reports needing snapshots must be designed separately.

## 18. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Cursor holds only `createdAt` | Skips documents sharing a timestamp | Add `META(c).id` as tiebreaker |
| Using `>` for a `DESC` key | Repeats/skips or walks backward | Use `<` for descending keys |
| `ORDER BY score DESC, id ASC` but both use `<` | Wrong position inside tied-score groups | Compare score `<`, ID `>` |
| Building cursor from look-ahead row | Drops an undisplayed row | Take cursor from last **visible** row |
| Missing parentheses around `OR` | Broken filters, risk of cross-tenant leak | Wrap the entire keyset predicate in `(...)` |
| Changing sort or filter on next page | Cursor becomes meaningless | Reset to page 1 or reject token |
| Using `PageRequest` and calling it keyset | Still executes offset | Build predicate from last keys, no offset |
| Sort field is `NULL`/`MISSING` | Range check misaligned with sort order | Design normalized key / null policy |
| JOIN query duplicates document IDs | Tiebreaker is not unique per row | Add a unique key per output row |
| Sort field mutates while scrolling | Can repeat/skip even with valid predicate | Use snapshot/watermark design if needed |
| Keyset slow despite dropping offset | Index fails to support range/order; costly `Fetch`/`Order` | Inspect `EXPLAIN` and measurements |
| Tampered cursor | Altered filters or seek values | Validate token, tenant/sort/filter |
| Selecting few fields then saving as entity | Risks wiping fields on replace | Separate read DTOs from CAS-guarded mutations |
| Multiple docs share name, no ID tiebreaker | Non-total ordering | Add a unique tiebreaker key |

## 19. Layer-by-layer integration testing

### Query syntax and result tests

1. Seed a dataset with at least three documents sharing `createdAt` and differing in ID.
2. Query page 1 with `LIMIT 3` for page size 2; verify order.
3. Take the cursor from the second row, query the next page, and verify the third row appears.
4. Test multiple timestamp groups, group boundaries, and the final page.
5. Test sort pairs `ASC/ASC`, `ASC/DESC`, `DESC/ASC`, `DESC/DESC`.
6. Verify API row count never exceeds page size, excluding the look-ahead row.

### Data edge-case and security tests

7. Create documents with `createdAt = null`, missing field, and wrong type; confirm policy does not silently drop required records.
8. Create documents in another tenant with identical sort values; verify every page remains tenant-filtered.
9. Reuse an old cursor after changing sort/filter/tenant/page size; must be rejected or reset.
10. Test malformed, expired, oversized, tampered, and invalid-value tokens.
11. Test duplicate sort fields, special IDs, Unicode, and values near comparison boundaries.

### Dynamic data and operational tests

12. Insert a new document ahead of the cursor between two requests; note it may not appear in subsequent pages.
13. Delete a document ahead of the cursor and compare with offset; keyset does not depend on counting deleted positions.
14. Update `createdAt` on an already-returned document; demonstrate keyset is not a snapshot.
15. Test TTL expiration and querying right after mutations under the chosen scan consistency.
16. Use `EXPLAIN`/profiling to compare deep offset against keyset under identical indexes, filters, and sorts.
17. Measure p50/p95, index entries scanned, `Fetch`, `Order`, timeouts, and response bytes.
18. Verify the actual blocking/reactive code path and query count per "Load more" request.

### Minimal test case table

With `pageSize = 2`, sort `createdAt DESC, id DESC`:

| Dataset | Expected behavior |
| --- | --- |
| 0 rows | `items=[]`, `hasNext=false`, cursor null |
| 1 row | Returns one row, no next page |
| 2 rows | Returns both rows, no next page |
| 3 rows | Returns two rows, has next page; third row is not lost |
| 3 rows sharing timestamp | None skipped because cursor retains ID |
| 5 rows across timestamps | Visits every row exactly once **when data is stationary** |
| Query filter altered | Old cursor rejected or reset |
| Inserts/deletes/updates between requests | Reflects mutating-data policy, no snapshot promise |

## 20. Hands-on exercise

Build the `GET /customers/feed` endpoint with:

- `limit` between 1 and 100.
- Optional `cursor`; omitting cursor starts at the first page.
- Filters `tenantId` from the authenticated user and `active = TRUE`.
- Order `createdAt DESC, META(c).id DESC`.
- `LIMIT limit+1`; return at most `limit` rows.
- Opaque `nextCursor` present only when `hasNext = true`.
- No `COUNT` executed just for the "Load more" button.

Steps:

1. Seed 50 documents with several sharing `createdAt`, plus several documents belonging to a different tenant.
2. Write first-page and next-page SQL++ with bound parameters.
3. Define `CustomerCard`, `SeekCursor`, and `SeekPage` or equivalent types.
4. Add token encoding/validation, versioning, expiration, and tenant/filter/sort bindings.
5. Traverse the entire dataset: zero duplicates and zero omissions **while data is stationary**.
6. Switch sorting to `createdAt DESC, id ASC`; update comparison operators in the predicate accordingly.
7. Use `EXPLAIN` to compare cursor queries against `OFFSET` 10,000 and 100,000; draw conclusions only after measuring.
8. Insert/delete/edit a document between pages; describe consistency limitations clearly.
9. Write a test proving SQL++ `OR` parentheses cannot read another tenant's documents.
10. Outline changes required if a product manager asks to jump straight to page 200 or export a snapshot report.

### Self-check questions

1. How does keyset pagination differ from KV get by document ID?
2. Why is `ORDER BY createdAt DESC` insufficient for a reliable cursor?
3. For `ORDER BY score DESC, id ASC`, which comparison operators are used in the "after cursor" condition for each key?
4. Why is the cursor built from the last **displayed** row rather than the look-ahead row?
5. If `WHERE` contains an unparenthesized `OR`, what can happen to a tenant filter?
6. Why can `Pageable` still execute an offset query even when the method returns `Slice`?
7. What is snapshot pagination, and why does plain keyset pagination not satisfy it?
8. Which operators/metrics in `EXPLAIN` should you examine to evaluate index fit?
9. When do string timestamps sort in accurate chronological order?
10. Why must CAS not be used as a cursor instead of (`createdAt`, `id`)?

## 21. Official documentation

- [Couchbase SQL++ — ORDER BY clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html): ordering rules, ASC/DESC directions, `MISSING`/`NULL` values.
- [Couchbase SQL++ — WHERE clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/where.html): predicates and conditional expressions.
- [Couchbase SQL++ — LIMIT clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/limit.html): capping result row counts.
- [Couchbase SQL++ — OFFSET clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/offset.html): positional row-skipping behavior.
- [Couchbase Server — Index pushdowns](https://docs.couchbase.com/server/current/indexes/index_pushdowns.html): conditions for pushing scan/order/limit/offset down to the indexer.
- [Couchbase Server — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): reading query plans.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): named parameters, `QueryResult`, and consistency options.
- [Spring Data Couchbase — Couchbase repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): query methods, `@Query`, and `Pageable`.
- [Spring Data Couchbase — Projections](https://docs.spring.io/spring-data/couchbase/reference/repositories/projections.html): returning projections and version-dependent mapping limits.

When implementing in a project, cross-check against your locked **Couchbase Server, Couchbase Java SDK, and Spring Data Couchbase** versions. Index plans, converters, how repositories compose `Pageable`, and reactive APIs can vary across versions; integration tests and profiling remain the ultimate source of truth.

> **Remember:** Keyset pagination asks **"which rows come after the last seen sort-key tuple?"**. Write lexicographic predicates matching `ORDER BY` exactly, add a unique tiebreaker key, keep all filters intact, bind cursors safely, and build the cursor from the last displayed row. It avoids deep-offset skipping costs in many cases, yet **does not by itself guarantee snapshots or performance without suitable indexes**.
