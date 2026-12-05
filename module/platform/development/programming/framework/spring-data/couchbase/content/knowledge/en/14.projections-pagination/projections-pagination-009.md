# Limitations of Pagination Over Mutating Data

In **Spring Data Couchbase**, pagination lets an application return small slices of data instead of loading an entire collection. Yet an important question is often overlooked: **is the list still the same list between two clicks of "Next page"?**

In Couchbase, documents can be inserted, updated, deleted, or expire via TTL while a user is browsing. SQL++ queries also run through the Query Service and indexes with their own scan consistency semantics. Thus, even when every page has an explicit `ORDER BY` and a small `LIMIT`, traversing multiple pages **does not automatically guarantee** reading an immutable snapshot of the dataset.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_COUCHBASE** module. We examine correctness limits across Spring Data repositories, `CouchbaseTemplate`, SQL++ queries, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs.

After this lesson, you will be able to:

1. Distinguish deterministic ordering within **a single query** from consistency across **multiple sequential queries**.
2. Model duplicate, skipped, shifted, total-changing, and displaced-row anomalies under inserts, deletes, and updates.
3. Explain why `Page`/`Slice`, `OFFSET`/`LIMIT`, keyset/cursor, and scan consistency solve **different problems**.
4. Identify when cursors can still duplicate or drop documents and when a timestamp cutoff is not enough.
5. Choose an appropriate API contract: "live" lists, nearly stable sequential browsing, or exports/reports needing a fixed dataset.
6. Build integration tests with mutations between pages and measure both correctness and performance.

## 1. Illustrative problem: a mutating customer list

Suppose bucket `shop`, scope `crm`, collection `customers` holds documents like:

~~~json
{
  "fullName": "Tran Minh",
  "email": "minh@example.test",
  "active": true,
  "tenantId": "tenant-01",
  "createdAt": "2026-11-20T08:15:00.000Z",
  "updatedAt": "2026-11-24T10:30:00.000Z"
}
~~~

The document key, e.g., `customer::42`, lives in Couchbase metadata and does not have to appear in the body.

The list API fetches 3 customers per page ordered by `createdAt DESC`, using the document key as tiebreaker when creation timestamps collide:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.createdAt AS createdAt
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 3 OFFSET 0;
~~~

A user opens page 1 at 09:00 and opens the next page at 09:02. During those two minutes:

- New customers are added.
- A customer is deleted or expires via TTL.
- A customer transitions from `active = true` to `false`.
- A document's `createdAt` or sort field is edited.
- Indexes may reflect mutations with lag depending on scan consistency.

The second page's result is **a brand-new query over a dataset that may have changed**, not a continuation held in memory from page 1's query.

### Three things often conflated

| Concern | Question to answer | Related mechanism |
| --- | --- | --- |
| Single-page order | How are rows within this query sorted? | `ORDER BY`, unique tiebreaker |
| Next-page position | How do we locate rows after the seen position? | `OFFSET` or keyset cursor |
| Cross-page consistency | Are we reading the same membership and versions? | Snapshot contracts, materialized sets, transactions/data models |

**A stably ordered SQL++ query does not by itself provide cross-request consistency.**

## 2. OFFSET drift when new documents arrive

Suppose at time T0, the dataset newest-first is:

~~~text
A  B  C  D  E  F  G
~~~

`pageSize = 3`. First page:

~~~sql
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 3 OFFSET 0
~~~

Returns:

~~~text
A  B  C
~~~

Immediately afterward, a new document `X` with a newer creation time than A is added:

~~~text
X  A  B  C  D  E  F  G
~~~

Page two runs:

~~~sql
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 3 OFFSET 3
~~~

Returns:

~~~text
C  D  E
~~~

**C repeats** even though `ORDER BY` is completely deterministic. Because `OFFSET 3` means "skip whichever 3 rows are currently at the top," not "continue after C which the user saw."

If the user keeps advancing pages while new documents arrive ahead of their cursor position, rows can repeat multiple times or traversal may struggle to terminate cleanly.

### Another scenario: insertion between already-read rows

Suppose X is inserted between A and B. After page 1 (A–B–C) loads, page 2 can still start with an already-seen row. The cause remains the shift in item count ahead of the page boundary.

**A unique tiebreaker resolves tied sort values; it does not prevent offset drift.**

## 3. OFFSET drift on document deletion or TTL expiration

Start with the same set:

~~~text
A  B  C  D  E  F  G
~~~

First page: `A, B, C`.

Next, B is deleted or expires via TTL:

~~~text
A  C  D  E  F  G
~~~

Page two fetches `OFFSET 3`, returning:

~~~text
E  F  G
~~~

Document **D was never displayed yet got skipped** because D's index shifted from 3 to 2.

Similarly, if B is not deleted but flipped from `active = TRUE` to `FALSE`, B leaves the result set of `WHERE c.active = TRUE`. For offset pagination, the effect matches a deletion.

| Change ahead of boundary | Effect on OFFSET | Does a SQL++ error happen? |
| --- | --- | --- |
| Insert a document | Seen rows may repeat | No |
| Delete a document | Unseen rows may be skipped | No |
| TTL expires a document | Deep pages may shift | No |
| Document stops matching filter | Remaining row positions shift | No |
| Document starts matching filter | New row pushes others down | No |

This is a **semantic limitation** of offsets on mutating sets, not a Spring Data Couchbase converter bug.

## 4. Updating the sort field: anomalies without inserts or deletes

Suppose the UI uses:

~~~sql
ORDER BY c.updatedAt DESC, META(c).id DESC
~~~

Customer D originally sat on a later page. When staff edits D, `updatedAt` updates and D jumps to the top of the list.

If page 1 (A–B–C) was already viewed earlier, D jumping to the top shifts the offset boundary. D may never appear in subsequent pages of that browsing session even though the document exists.

Conversely, an already-viewed document can be edited in a way that moves it from the front behind the boundary, making it appear **a second time** on later pages.

| Sort field | Frequently mutates after creation? | Risk |
| --- | --- | --- |
| Immutable `createdAt` by contract | Usually no | Reduces shifts from sort-field updates |
| `updatedAt` | Yes | Very prone to jumping after every edit |
| `score`, `ranking`, `balance` | Yes | Shifts as business metrics fluctuate |
| `fullName` | Possibly | Shifts when names are edited |
| `META(c).id` | Immutable for a given key | Stable tiebreaker, though docs can be deleted/recreated |

An immutable sort key helps keyset pagination, yet is **insufficient** to preserve a snapshot if documents can still be inserted, deleted, expired, or change filter eligibility.

## 5. Why `ORDER BY` with a tiebreaker is still essential

The mutations described above do not mean dropping `ORDER BY`. On the contrary, an unordered query cannot even produce deterministic pages when data is stationary.

For example, multiple customers sharing `createdAt`:

~~~sql
-- Insufficient for total ordering.
ORDER BY c.createdAt DESC
~~~

Add the document key:

~~~sql
ORDER BY c.createdAt DESC, META(c).id DESC
~~~

When timestamps match, the ID defines the subsequent order. In a single-source collection, the document key is unique. With `JOIN` or `UNNEST` producing multiple result rows per document, IDs can repeat across rows and need a distinct **result-row-level** tiebreaker.

Distinguish:

1. **Total order:** every row in a static set has an unambiguous position.
2. **Time-invariant order:** requires immutable sort values and membership, or a snapshot definition.
3. **Duplicate-free browsing:** can be improved with cursors, yet does not follow automatically from the first two while data mutates.

## 6. Page, Slice, and List do not provide automatic snapshots

In Spring Data, `Pageable` requests a page and sort:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id"))
);
~~~

Illustrative repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    Page<Customer> findByActiveTrue(Pageable pageable);

    Slice<Customer> findByActive(boolean active, Pageable pageable);
}
~~~

Result types:

| Type | What it carries | What it does not guarantee |
| --- | --- | --- |
| `List<T>` | Queried row content | No total/next-page info; no snapshot |
| `Slice<T>` | Content, `hasNext`, page metadata | No total; `hasNext` does not freeze data |
| `Page<T>` | Content, `totalElements`, `totalPages` | Total can change; no multi-request snapshot |
| Custom keyset result | Content and cursor from sort values | Does not preserve prior doc set or versions |

`Page<T>` may need a `COUNT` query beyond the data query. `Slice<T>` typically fetches one extra row to check for a next page without counting. **Both can rely on offsets** when invoked with `PageRequest.of(page, size)`. Switching `Page` to `Slice` avoids unneeded count overhead, yet does not eliminate offset drift.

### Note on `Sort.by("id")`

In Couchbase entities, `@Id` is usually the metadata document key, not a body field `c.id`. `Sort.by("id")` is a Spring Data property; verify how it translates to SQL++ on your actual version. When strict key binding is required, custom SQL++ uses `META(c).id` explicitly.

## 7. Page metadata can contradict page content

Suppose the UI expects:

~~~json
{
  "items": [
    {"id": "customer::42", "fullName": "Tran Minh"}
  ],
  "page": 0,
  "size": 20,
  "totalElements": 5000,
  "totalPages": 250
}
~~~

To populate `totalElements`, the app might run:

~~~sql
SELECT COUNT(1) AS total
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId;
~~~

While the data query is:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT $limit OFFSET $offset;
~~~

If a document is added, deleted, or changes status between the two queries, `totalElements` and `items` can reflect **two different instants**. Never treat the total as proof that both page and count came from one snapshot.

Another case: a user sits on the final page. Between viewing and clicking "Next," documents are deleted or expire via TTL, shrinking the total page count. The previously valid page can now return empty. This is not automatically a repository bug.

### Common total confusions

- `getNumberOfElements()`: items actually present in **this page**.
- `getTotalElements()`: total items per `Page` metadata / count mechanism.
- `getTotalPages()`: page count computed from total and page size, not permanently fixed.
- `Slice.hasNext()`: whether a next row existed at query time, not a promise it still exists when the user clicks.

If the UI only needs "Load more," avoid running `COUNT` repeatedly when unnecessary. If business rules strictly require totals consistent with page data, design an explicit consistency mechanism rather than merely choosing `Page`.

## 8. Keyset pagination reduces some risks, but is still not a snapshot

**Keyset pagination** (seek pagination) replaces `OFFSET` with a `WHERE` predicate based on the key tuple of the last returned row.

With order:

~~~sql
ORDER BY c.createdAt DESC, META(c).id DESC
~~~

First page:

~~~sql
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 21;
~~~

If 20 rows are displayed and row 21 arrives, `hasNext = true`. The cursor comes from the **last of the 20 displayed rows**, not row 21.

Suppose:

~~~json
{
  "afterCreatedAt": "2026-11-20T08:15:00.000Z",
  "afterId": "customer::42"
}
~~~

Next page:

~~~sql
SELECT META(c).id AS id,
       c.createdAt AS createdAt,
       c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.tenantId = $tenantId
  AND (
      c.createdAt < $afterCreatedAt
      OR (
          c.createdAt = $afterCreatedAt
          AND META(c).id < $afterId
      )
  )
ORDER BY c.createdAt DESC, META(c).id DESC
LIMIT 21;
~~~

**Why does it reduce drift?** The next page evaluates key values strictly after the cursor rather than skipping a positional count. If a new document is inserted **ahead of the cursor**, it will not push an already-viewed row back into the next page.

**Why is it still not a snapshot?**

- New documents added **after the cursor** can appear even though they did not exist when page 1 loaded.
- Old documents deleted or expired via TTL will no longer appear on later pages.
- A document whose `createdAt` changes from ahead of the cursor to behind it can reappear.
- An unseen document whose `createdAt` changes to ahead of the cursor can be skipped.
- A document changing `active` or tenant/filter attributes can enter or leave the result set.

For datasets with immutable sort keys and append-only inserts at the head (no backdating, no deletes, no filter changes), keyset **usually** produces more predictable traversal than offset; yet that is a **business invariant you must enforce**, not a general Couchbase guarantee.

## 9. Scenario where keyset can still duplicate

Suppose we sort by `updatedAt DESC, id DESC` and page 1 returns:

~~~text
A(updatedAt=10:00)
B(updatedAt=09:00)
C(updatedAt=08:00)  <- cursor
~~~

Page 2 selects rows with `updatedAt < 08:00` (or equal timestamp and smaller ID).

Suppose B was already seen, and then a job **backdates** B's timestamp to `07:00`:

~~~text
A(10:00)
C(08:00)
B(07:00)  <- already displayed, now sits after cursor
D(06:00)
~~~

When fetching page 2, B can appear **again**. This commonly occurs when systems permit editing sort keys, ingest late-arriving events, or backfill historical timestamps.

The inverse scenario: unseen D has timestamp `06:00` and gets updated to `11:00`. D moves **ahead of the cursor**, so subsequent seek pages may **never return D** in this traversal session.

**Conclusion:** keyset anchors the cursor position by comparison value, yet **does not pin other documents' positions**.

## 10. "Pinning a point in time" with a watermark: helpful yet limited

One feed design captures a **watermark** on the initial request and bounds subsequent pages:

~~~sql
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
  AND c.createdAt <= $cutoff
~~~

For example, `cutoff = 2026-11-25T02:00:00.000Z` with cursor ordered by `createdAt DESC, id DESC`. Data created with `createdAt` **after** the cutoff is excluded from the session, reducing churn from brand-new records.

However, `createdAt <= cutoff` **does not create a snapshot**. Analysis:

| Event after traversal starts | How `createdAt <= cutoff` behaves |
| --- | --- |
| New document timestamped after cutoff | Typically excluded |
| Backfilled new document timestamped before cutoff | **Can still slip in** |
| Old document deleted | Cannot be recovered by cutoff alone |
| Old document expires via TTL | Still vanishes |
| Old document flips `active` | Can enter or exit the filter |
| Old document updates `createdAt` | Can cross the cursor boundary |
| Body edited while `createdAt` stays unchanged | Cursor may hold steady, **content has changed** |

If the system needs "every document existing at exact time T0 with its exact values at T0," a watermark on a business field is insufficient. You must **persist the set and/or data versions** through a dedicated mechanism.

### When is a watermark worthwhile?

Append-only feeds with server-assigned creation timestamps, no backdating, and no strict snapshot requirement can use a watermark as a **product navigation rule**. Be transparent that records may still be deleted or reflect newer states than when browsing began.

Also watch clock skew across producers, timezones, ISO-8601 formatting, timestamp precision, and `NULL`/`MISSING` values. If `createdAt` is unnormalized, string comparison may diverge from chronological order.

## 11. SQL++ scan consistency solves a different problem

The Couchbase Query Service executes SQL++ queries over secondary indexes in many workloads. After a mutation succeeds in the Data Service, indexes may not immediately reflect it depending on timing and consistency settings.

Common options:

- **`NOT_BOUNDED`**: queries need not wait for indexes to catch up to the latest mutation; may read slightly stale index state.
- **`REQUEST_PLUS`**: queries wait for relevant indexes to catch up to mutations completed at request time per consistency semantics, potentially adding latency.
- **`AT_PLUS`**: when the SDK/query path supplies mutation state, queries can require consistency at least up to specific mutation tokens.

These modes primarily control **how fresh a single query's view is**. They do **not** create a shared snapshot reused across dozens of subsequent HTTP requests.

### SDK example with `REQUEST_PLUS`

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

String statement = """
    SELECT META(c).id AS id, c.fullName AS fullName
    FROM `shop`.`crm`.`customers` AS c
    WHERE c.active = TRUE
    ORDER BY c.createdAt DESC, META(c).id DESC
    LIMIT 20
    """;

QueryResult result = cluster.query(
    statement,
    queryOptions().scanConsistency(
        QueryScanConsistency.REQUEST_PLUS));
~~~

This illustrates a single-request query. It helps when a UI just created a customer and immediately reads the list expecting to see the update, but it does not mean `page=0` at 09:00 and `page=1` at 09:05 observe one frozen dataset state.

### KV get, CAS, and SQL++ consistency

KV APIs like `collection.get(id)` read one document directly by key and return the CAS for that read version. That fits **reading/updating a single document** with optimistic locking, not snapshotting a collection-wide list query.

A document's CAS is not a global timestamp, not a page cursor, and cannot "rewind all documents to time CAS_X." Spring Data's `@Version` likewise applies only to entity/document-level optimistic locking.

## 12. A Page's two queries do not automatically share one instant

For `Page<T>`, an implementation may need:

1. SQL++ fetching the page via `ORDER BY`/`LIMIT`/`OFFSET`.
2. SQL++ `COUNT(1)` computing total matching elements.

Not every `Page` runs exactly two queries: Spring Data may skip the count query in some cases where the total can be inferred, or custom repositories may use different strategies. Yet whenever two separate reads occur, data can mutate between them.

Even with `REQUEST_PLUS` on both, results are not forced to see **the exact same instant**. Define the product expectation:

- Admin tables: a "nearly current" total is often sufficient.
- Accounting/reconciliation: totals and listings may need **a single snapshot job/mode** with clear consistency guarantees.
- Real-time feeds: no total needed—only `hasNext` or "Load more."
- Searches with changing filters: when filters change, restart from page 1 or issue a new cursor.

Never present `totalPages` in the UI as an immutable constant when underlying data mutates continuously.

## 13. Which consistency contract should an API expose?

No single pagination style fits every workload. We can classify contracts into three groups:

| Contract | Meaning | Typical tools |
| --- | --- | --- |
| **Live list** | Each call reflects fresh state under chosen consistency; cross-page repeats/skips possible | `Pageable` + offset or cursor with caveats |
| **Continue after cursor** | Advances past the last row's key tuple; reduces shifts from upstream inserts/deletes | Keyset/seek over stable sort keys |
| **Fixed export/snapshot** | Traverses a fixed set and/or values as of a point in time, resumable/retryable | Materialized set, versioned data, dedicated snapshot pipeline |

### Live list contract

Example: an operations table with a "Refresh" button. Letting the list evolve is natural because users want current state. The UI can show a "loaded at" timestamp and offer refresh. With offset, accept potential repeats/skips across pages; with keyset, still accept shifts when sort keys mutate.

### Continue after cursor contract

A "Load more" feed fits when users read items following the last seen marker. The API returns an opaque cursor and `hasNext`. It skips totals and usually does not jump straight to page 200.

Specify what happens if an already-read document is edited, if filters change, or if a cursor expires.

### Fixed export/snapshot contract

If you must guarantee reading **the exact initial set**—such as inventory audits or financial reconciliation—consider a snapshot/export job:

1. Record the exact filter criteria, permissions, and business point-in-time/cutoff.
2. Persist a **materialized ID list** or immutable records/versions in durable storage per project policy.
3. Traverse the materialized set in checkpointed batches; never rely on offsets over a live collection.
4. If you need **field values as of snapshot time**, store those values or maintain versioned/history data; storing IDs alone is insufficient if bodies are edited or deleted.
5. Implement idempotent retries, snapshot expiration, authorization, quotas, and cleanup of temporary data.

Consistency of **snapshot creation itself** must also be designed and verified. Sequentially scanning a mutating collection to gather IDs **does not automatically create** a true snapshot. Evaluate Couchbase transactions within their capabilities and transaction scopes; never assume a transaction held open across multiple HTTP requests is a default solution for long-running jobs.

## 14. What does "exactly-once" traversal mean?

"No duplicates, no omissions" can carry at least three distinct meanings:

1. **No duplicate IDs within a browsing session's responses.**
2. **No document missing from a target set.**
3. **No event/record processed twice after retries or crashes.**

A cursor based on sort keys **does not automatically guarantee all three** over mutating data.

For instance, a billing job may time out after updating some documents. When retrying from a checkpoint, some documents might be revisited. Even with stable keyset pagination, writes need an **idempotency key**, processed-state tracking, appropriate transactions, or business reconciliation to avoid double-charging.

If "exactly-once" means against an initial-set snapshot, define:

- At what exact instant/watermark is the target set formed?
- Why are documents created afterward excluded?
- Are documents deleted or expired before processing still counted?
- Which version of an edited document's values should be used?
- On retry, how are duplicate side effects prevented?
- Are there timeouts, item caps, and checkpoint cleanup rules?

These questions matter more than choosing `Page` versus `Slice` on a repository.

## 15. When is client-side de-duplication needed?

A live-list UI may want to **avoid displaying duplicate IDs** within a scroll session. One option is tracking seen IDs on the client:

~~~text
seenIds = {}
for each received row:
    if id not in seenIds:
        append row to view
        add id to seenIds
~~~

This **prevents some duplicate renders in the UI**, yet cannot fix missing rows. If 20 rows from the next page contain 5 already-seen IDs, deduplication leaves only 15 new rows rendered. Never assume "received 20 rows" equals "received 20 **new** rows."

Memory for `seenIds` grows over the scroll session; set capacity limits or reset/eviction policies. For infinite lists or millions of documents, this memory footprint can become substantial.

**Important:** UI-side ID deduplication does not replace business-level idempotency. Hiding duplicates in the UI does not protect against duplicate payment calls or duplicate persistence.

## 16. Cursors must carry the right filter and order context

A cursor based on (`createdAt`, `id`) is meaningful only within a query sharing the exact same:

- Bucket/scope/collection or source scope.
- Tenant, type discriminator, permissions, and business filters.
- `ORDER BY` clause, both key list and ASC/DESC directions.
- `NULL`/`MISSING` rules, timestamp normalization, and collation.
- Page-size limits or session policies if enforced by the API.

An API can return an opaque token:

~~~json
{
  "items": [
    {
      "id": "customer::42",
      "fullName": "Tran Minh",
      "createdAt": "2026-11-20T08:15:00.000Z"
    }
  ],
  "hasNext": true,
  "nextCursor": "eyJ2IjoxLCJ..."
}
~~~

An HMAC-signed token or server-side reference can hold a logical payload:

~~~json
{
  "v": 1,
  "tenant": "tenant-01",
  "sort": "createdAt_desc__id_desc",
  "filterHash": "hash-of-canonical-filter",
  "after": {
    "createdAt": "2026-11-20T08:15:00.000Z",
    "id": "customer::42"
  },
  "expiresAt": "2026-11-25T03:00:00Z"
}
~~~

This only illustrates structure; Base64URL **is not secret encryption**, and the sample token string is not a real signature. If sensitive data is present, minimize the payload or apply proper encryption.

The backend must verify signature/expiration, authenticated tenant context, filter/sort hashes, and value types; cursors **never grant access permissions**. When filters or sorts change, clients restart from page 1 rather than reusing old cursors.

Parenthesize the seek predicate whenever `OR` is present so tenant filters are never bypassed:

~~~sql
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
  AND (
      c.createdAt < $afterCreatedAt
      OR (
          c.createdAt = $afterCreatedAt
          AND META(c).id < $afterId
      )
  )
~~~

Without parentheses, an `OR` branch can bypass the tenant check and leak another tenant's records.

## 17. NULL, MISSING, data types, and schema changes

Even without concurrent writes, order can be hard to reproduce when sort fields are inconsistent:

- One document has `createdAt` as a normalized string.
- Another document has `createdAt: null`.
- Another lacks `createdAt` altogether (`MISSING`).
- Legacy documents store numeric timestamps.
- Some documents store differing timezones or precisions.

SQL++ orders values by data-comparison rules; keyset range predicates do not automatically cover `NULL`/`MISSING` groups like a normalized sort expression would.

A simple policy restricts cursors to documents with valid sort keys:

~~~sql
WHERE c.tenantId = $tenantId
  AND c.createdAt IS NOT MISSING
  AND c.createdAt IS NOT NULL
~~~

However, that **excludes** documents lacking creation dates from the result set. If business rules require returning them too, design a normalized key or a grouping/seek scheme covering missing and null cases.

When sorting by Vietnamese names, SQL++ string order may differ from linguistic expectations around accents, casing, and Unicode normalization. Standardize sort keys before introducing cursors, and remember that **schema migrations altering sort rules** can invalidate existing cursors.

## 18. Freshly written data, reactive APIs, and `CouchbaseTemplate`

Spring Data Couchbase offers multiple access paths:

- Repository queries/`Pageable` for lists of entities or projections.
- `CouchbaseTemplate` for query/mapping operations aligned with your model and version.
- Couchbase Java SDK `Cluster.query(...)` for explicit SQL++ and custom DTOs.
- Reactive repositories, `ReactiveCouchbaseTemplate`, or the reactive SDK for WebFlux.

**None of these turns multiple independent requests into a frozen snapshot.**

### Reactive does not change pagination semantics

Reactive programming avoids blocking threads on IO and supports asynchronous streams. Yet if two pages are queried at two different instants, they can still observe different data. `Flux`/`Mono` do not prevent documents from being inserted/deleted or sort positions from changing.

For "load more," use a reactive query with sensible limits, a cursor, and fixed filters; never call `block()` on an event loop. Avoid firing parallel requests for multiple pages and merging results purely by completion order: request completion order is not the dataset's `ORDER BY`.

### When reading in order to edit

If a list row has an "Edit" button, use the document ID to re-read the current version via the appropriate KV/repository path. When optimistic locking is needed, preserve CAS/`@Version` from that read for the form and conditional mutation. That solves **avoiding lost updates on a single document**, not keeping dozens of list pages frozen in unison.

## 19. Easy-to-make design mistakes

| Statement / symptom | Why it is wrong | Resolution |
| --- | --- | --- |
| "With `ORDER BY`, pages cannot duplicate" | Per-query ordering does not block inserts/deletes between requests | Pick cursors or accept live-list semantics |
| "Adding `META().id` freezes page 2" | ID only breaks ties on equal sort values | Separate tiebreakers from snapshot semantics |
| "`Slice` prevents offset drift" | `Slice` can still use `PageRequest` with offset | Use keyset when advancing by value is needed |
| "Keyset never skips rows" | Docs can mutate sort keys, filters, or vanish | Use immutable keys, bounded watermarks, or snapshots |
| "`REQUEST_PLUS` freezes all pages" | It governs index freshness within a single query | Do not conflate scan consistency with multi-request snapshots |
| "With `totalPages`, the last page always exists" | Totals shift with mutations and TTL | Handle empty pages gracefully and reset when needed |
| "A `createdAt` watermark is a snapshot" | Backfills, deletes, updates, and TTL still alter sets/values | Materialize sets/versions if strictness is required |
| "CAS can bookmark pages" | CAS is a per-document version token | Cursors use sort key tuples |
| "Client ID dedup prevents omissions" | Blocking duplicates does not recover skipped IDs | Define the right semantics and read mechanism |
| "Calling repository `save` on a paged DTO" | Projections may omit fields and metadata | Load full entities or use CAS-guarded targeted mutations |
| "COUNT and page data share one instant" | Two separate queries can see different states | Accept live semantics or design snapshots |
| "Checking the index plan once is enough" | Optimizers, data, and workloads evolve | Benchmark with query profiles and production-like data |

## 20. Concurrency testing: do not test only stationary data

A typical pagination test seeds 100 records, calls `page=0` and `page=1`, and asserts no duplicates. That is **insufficient** for multi-writer systems.

Write integration tests against real Couchbase with mutations interleaved between queries:

### Test A — Insert ahead of offset boundary

~~~text
Given  ordered items A B C D E F G, size=3
When   query OFFSET 0 -> A B C
And    insert X ahead of A
And    query OFFSET 3
Then   observe C can reappear
~~~

### Test B — Delete ahead of offset boundary

~~~text
Given  ordered items A B C D E F G, size=3
When   query OFFSET 0 -> A B C
And    delete B
And    query OFFSET 3
Then   observe D can be skipped
~~~

### Test C — Keyset with immutable sort key

~~~text
Given  ordered items A B C D E F G, size=3
When   query first page -> A B C, cursor=C
And    insert X ahead of A
And    query after cursor C
Then   rows with keys after C are still found via predicate
And    X does not inject itself into the next page
~~~

This conclusion holds only under the assumption that **sort keys and filters of traversed rows remain unchanged**.

### Test D — Keyset with mutable sort key

~~~text
Given  ordered by updatedAt DESC
When   read first page and keep cursor
And    edit updatedAt on an already-seen document
And    the document moves past the cursor
Then   that document can reappear
~~~

### Test E — TTL and count

~~~text
Given  documents nearing TTL expiration
When   query first page
And    wait for documents to expire
And    query next page and COUNT
Then   total and page contents can change
~~~

### Test F — Scan consistency

1. Write a new document via KV or repository.
2. Query SQL++ immediately afterward under the configured scan consistency.
3. Record when the document becomes visible, latency, and cases where mutations are not yet reflected.
4. Compare `NOT_BOUNDED` and `REQUEST_PLUS` per SDK/Server support.
5. Never conclude from a single query seeing fresh data that subsequent queries share a snapshot.

These tests must separate **nondeterminism from mutations** from **lack of total order** and **index lag**. Test all three factors independently to pinpoint root causes.

## 21. Performance and correctness measurement plan

Across 10,000, 100,000, and 1,000,000 documents, measure:

| Metric | Purpose |
| --- | --- |
| `p50`, `p95`, `p99` query latency | Latency under realistic load |
| Index entries scanned | Index Service workload |
| Presence of `Fetch`/`Order` operators | Document read and sort overhead |
| Response bytes | Payload from projection and page size |
| `COUNT` queries per request | Additional `Page` overhead |
| Duplicate-ID ratio across pages | Drift symptoms under churn |
| Missing target-set IDs | Omission check against a defined target set |
| Snapshot/export duration | Cost of stronger consistency requirements |
| Timeouts, retries, post-retry skew | Operational risk |

Use `EXPLAIN` on SQL++ to inspect plans, but run real profiling/metrics to determine latency and scanned row counts. Compare offset and keyset under identical filters, sort, projection, indexes, and consistency.

To measure **omissions** over a mutating dataset, define what the target set is. You cannot count "missing relative to snapshot T0" without recording state at T0; use a snapshot test fixture or a pinned baseline ID set for verification.

## 22. Decision table for product design

| True requirement | Starting choice | What to communicate clearly to users |
| --- | --- | --- |
| Admin table with numbered page jumps | `Pageable` + total `ORDER BY` | Data and totals can shift between pages |
| Continuous scrolling feed | Keyset/cursor, `pageSize+1` | Items added ahead of cursor may not appear in current session |
| High-churn "live" list | Stable-key cursor or refresh-first UX | Sort/filter edits still cause shifts |
| List needing only `hasNext` | `Slice` or custom cursor | `Slice` has no snapshot by default |
| Exact total for a given filter | Filter-matched `COUNT` | Count query can be costly and not at page's instant |
| Full scan for business processing | Batch job with checkpoints and idempotency | Do not treat page numbers as exactly-once proof |
| Audit/report requiring "as of T0" state | Snapshot/versioned data/materialized results | Design storage, creation, expiration, and operations costs |
| Reading/editing a single document | KV get by ID + CAS/`@Version` | CAS handles per-document contention, not list snapshots |

When choosing a UI pattern, ask explicitly:

- Do users really need to jump to arbitrary page numbers, or only scroll onward?
- Is it acceptable for new items to appear and old ones to disappear during a session?
- Must totals and content strictly agree "as of" one instant?
- If an item is edited while viewed, should the UI refresh, retain old values, or warn?
- If a request times out or retries, must duplicate business side effects be prevented?
- Are snapshot, index, and storage costs proportional to the consistency requirement?

## 23. Hands-on exercise

Build the `GET /customers` list API with two modes:

**Mode 1 — numbered-page live list**

~~~http
GET /customers?page=0&size=20&sort=createdAt,desc
~~~

- Use Spring Data `Pageable` and a SQL++-verified total order.
- Cap page size and maximum offset.
- Document openly that totals and content can shift between requests.
- Test inserts/deletes between two pages and observe duplicates/skips.
- Handle a vanishing final page gracefully rather than throwing a server error.

**Mode 2 — cursor-based feed**

~~~http
GET /customers/feed?limit=20&cursor=...
~~~

- Use SQL++ keyset over (`createdAt DESC`, `META(c).id DESC`).
- Fetch up to 21 rows to compute `hasNext`.
- Build cursors from the last displayed row, not the look-ahead row.
- Keep tenant, filters, sort, and permissions identical across pages.
- Test updating a sort field and a TTL-expired document; record snapshot limits.
- Test a watermark: evaluate what it prevents and where backfills/deletes still skew results.

**Extension — export needing a fixed set**

- Write a specification for a job generating a materialized ID list or versioned data.
- Specify snapshot timestamp, tenant scope, snapshot result TTL, and checkpoints.
- Decide whether values **as of T0** are needed or only identities present at T0.
- Design idempotent retries and test mutations occurring during snapshot creation.
- Compare complexity against a live feed to see why snapshots should not be forced onto every UI.

### Self-check questions

1. Why does `ORDER BY createdAt, id` not prevent offset drift on inserts?
2. After deleting a document ahead of the offset, why can rows be skipped?
3. Which issues does keyset with an immutable sort key avoid, and which does it leave unsolved?
4. If an already-viewed document changes `updatedAt` to move behind the cursor, what can happen?
5. What does `REQUEST_PLUS` solve? Does it create a snapshot across 10 paginated requests?
6. Why is `Page.getTotalElements()` not a promise of an immutable total?
7. Why can `createdAt <= cutoff` still pick up backfilled documents and fail to rescue deleted ones?
8. Is storing only the ID list at T0 enough to reconstruct **field values as of T0**?
9. When is CAS/`@Version` used, and why is it not used as a pagination cursor?
10. Why does client-side ID deduplication still not prove the entire initial set was traversed?
11. Which tenant/filter/sort invariants must stay bound to a cursor?
12. When business logic needs exactly-once processing across retries, what is required beyond pagination?

## 24. Official references

- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository queries, pagination, `Pageable`, and `@Query`.
- [Spring Data — Query Methods](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html): differences among `Page`, `Slice`, `List`, metadata, and total counting.
- [Couchbase SQL++ — ORDER BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html): query ordering rules.
- [Couchbase SQL++ — LIMIT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/limit.html): limiting result counts.
- [Couchbase SQL++ — OFFSET](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/offset.html): positional skipping in results.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): query parameters, scan consistency, and result rows.
- [Couchbase Server — Index Pushdowns](https://docs.couchbase.com/server/current/indexes/index_pushdowns.html): conditions for index-level `ORDER BY/LIMIT/OFFSET` optimization.
- [Couchbase Server — Transactions](https://docs.couchbase.com/server/current/learn/data/transactions.html): transaction scope and semantics; not equivalent to long-lived pagination snapshots.

**Version note:** syntax/query optimizations, `CouchbaseTemplate` capabilities, reactive repositories, and consistency options must be cross-checked against the **Couchbase Server, Java SDK, and Spring Data Couchbase** versions locked in your project. This lesson describes design and semantic limits; do not treat examples as a promise that every version automatically provides multi-request snapshots.

> **Remember:** Pagination is **how query results are split**, not a mechanism that preserves historical state. `ORDER BY` with a tiebreaker defines order; keyset advances by key value instead of position; scan consistency affects index freshness; CAS protects a single document on write. If the product requires **the exact same set and values from one point in time**, you need a dedicated snapshot/versioned-data strategy designed and verified separately.
