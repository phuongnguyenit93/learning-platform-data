# Search After combined with Point In Time for consistent pagination

## 1. Why does search pagination need a consistent view?

In the **Search Results and Pagination** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we need to fetch results page by page to display in a UI, export data, or process in batches. Elasticsearch supports multiple pagination approaches, yet data can change while a user navigates from the first page to subsequent pages.

Imagine a product listing page sorted by update date:

1. A user opens the first page and receives 20 products.
2. A new product is indexed, or an existing product's date is updated.
3. The user clicks to the next page.
4. If each request looks at the latest index state, document positions can shift.

Results can appear duplicated across two pages or get skipped. This issue is especially noticeable during deep pagination, when sorting by frequently changing fields, or while data is continuously ingested.

Two features work together to solve this problem:

- **Search After:** uses the sort values of the previous page's last hit as a cursor to fetch the next page.
- **Point In Time (PIT):** holds a stable view of the index at the moment PIT was opened throughout the pagination process.

Combining **PIT + Search After** allows traversing a large result set in a stable order, even while the index continues receiving updates as the user browses pages.

### Learning objectives

After this lesson, you can:

1. Explain the limitations of deep pagination with `from/size`.
2. Distinguish the roles of Search After and Point In Time.
3. Open a PIT, send the first search request, and extract sort values.
4. Use `search_after` to resume from the last hit of the previous page.
5. Use the latest PIT ID and manage `keep_alive` properly.
6. Understand the `_shard_doc` tie-breaker and stable sort ordering.
7. Handle refreshes, data updates, timeouts, shard failures, and PIT expiration.
8. Close PIT to release resources.
9. Design secure cursor tokens for paginated APIs.
10. Integrate the PIT/Search After flow in Java or Spring Data Elasticsearch.

## 2. Three common pagination approaches

Elasticsearch has three commonly mentioned mechanisms:

| Mechanism | How it works | Suitable cases |
| --- | --- | --- |
| `from/size` | Skips the first `from` hits and returns the next `size` hits | First pages and shallow pagination |
| `search_after` | Continues after the sort values of the previous page's last hit | Cursor-based deep pagination |
| `scroll` | Holds a scroll context and returns batches via scroll ID | High-volume sequential data scanning/exporting |

Search After can be used standalone, but if the index changes between requests, results can shift. PIT adds a snapshot view to keep data stable.

### 2.1. from/size: simple but unsuitable for very deep pages

Example fetching page 101, 20 documents per page:

```http
POST /products/_search
{
  "from": 2000,
  "size": 20,
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "desc"
    }
  ]
}
```

To return 20 hits starting at position 2000, shards and the coordinator must process many hits before that position. Cost scales with page depth.

Elasticsearch usually caps `from + size` via `index.max_result_window` (commonly defaulting to 10,000). Do not raise this limit arbitrarily just to let users jump to very deep pages.

### 2.2. Search After: continuing from a sort position

Search After does not require skipping thousands of hits. The client sends the sort values of the previous page's last hit:

```json
{
  "size": 20,
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ],
  "search_after": [
    "2026-11-20T10:00:00.000Z",
    "P-1020"
  ],
  "query": {
    "match_all": {}
  }
}
```

`search_after` values must come from the `sort` array of the previous page's last hit, in the exact sort order. Do not reconstruct them from `_source` because formatting, precision, or data types may differ.

### 2.3. PIT: holding a stable index view

PIT holds a view of the shards at the moment the PIT is opened. Subsequent requests use the PIT ID to continue searching against that view.

PIT does not copy all data into a new index. It retains the segments needed so the old view remains readable while the PIT exists.

### 2.4. Combining the two mechanisms

`search_after` tracks the continuation position; PIT preserves the dataset that position references.

```mermaid
flowchart TD
    A["Open PIT on index/alias"] --> B["Search first page"]
    B --> C["Receive hits and sort values"]
    C --> D{"More hits?"}
    D -- "Yes" --> E["Send last hit's search_after"]
    E --> F["Use latest PIT ID"]
    F --> G["Receive next page"]
    G --> C
    D -- "No" --> H["Close PIT"]
```

This is the cursor pagination model. The client does not request page 50 directly; it advances sequentially from the previous page's cursor.

## 3. How does Point In Time preserve data?

When opening a PIT, Elasticsearch creates a consistent view across the shards of the specified index, alias, or target. Subsequent write operations can proceed normally, while search requests using the PIT keep seeing the data state at the time the PIT was opened.

For example:

- 10:00:00 open PIT.
- 10:00:05 add a new product.
- 10:00:10 update a product's price.
- 10:00:15 user loads the next page using the PIT opened at 10:00:00.

Requests using the PIT still see the 10:00:00 view. Products added after that time do not appear in the pagination session; new prices do not overwrite prices seen through the old PIT.

### 3.1. PIT does not lock the index

PIT does not block ingests, updates, or deletes. It allows those operations to continue while retaining the older segments needed for the opened view.

This means:

- Other applications can still write documents.
- Search requests not using PIT continue seeing the current refreshed state.
- Requests using PIT continue seeing the opened view.
- When PIT is closed or expires, Elasticsearch can release the related resources once no other references remain.

### 3.2. PIT is not a backup snapshot

PIT serves short-lived search consistency. It is not a storage snapshot and does not replace snapshot repositories, backups, or disaster recovery workflows.

PIT has a bounded lifecycle and depends on cluster, shard, and segment state. Do not use PIT to retain data across hours or days as a backup copy.

### 3.3. PIT stabilizes only Elasticsearch data within that view

If an application combines Elasticsearch results with data from a database or another service, PIT does not create a consistent transaction across systems. Synchronized combined data requires versioning or snapshots at the application layer.

## 4. Opening a PIT

Open a PIT on an index:

```http
POST /products/_pit?keep_alive=2m
```

Or open on a search alias:

```http
POST /products-read/_pit?keep_alive=2m
```

The response has the form:

```json
{
  "id": "46ToAwMD..."
}
```

The `id` field is the PIT ID. The client must store it to pass into subsequent search requests.

### 4.1. What does keep_alive mean?

`keep_alive` is how long the PIT stays alive from creation or extension. Each search request can send a new `keep_alive` to extend the PIT.

For example:

- Open PIT with `keep_alive=2m`.
- User loads the first page.
- Within two minutes, the next page request sends `keep_alive=2m`.
- PIT is extended for the next waiting interval.

You do not need to set `keep_alive` to the expected total duration of the entire pagination session. Set it long enough for the user to process the current page and send the next request.

### 4.2. Choosing a reasonable duration

- Too short: PIT may expire while the user reads the page or the app processes results.
- Too long: old segments and associated resources are retained longer than needed.
- Many users opening PITs concurrently: total retained resources can grow substantially.

The cluster enforces a maximum keep-alive via `search.max_keep_alive`. If the requested value exceeds the limit, the request can be rejected.

### 4.3. Opening a PIT across multiple indices

You can open a PIT on an alias or multiple compatible indices. Example:

```http
POST /products-2025,products-2026/_pit?keep_alive=2m
```

The target indices are resolved at the time PIT is opened. When searching across multiple indices, ensure sort fields have compatible mappings across them; for example, `created_at` is `date` everywhere and `product_id` is `keyword` everywhere.

PIT does not automatically resolve mapping or analyzer differences across indices.

## 5. First search request with PIT

After opening PIT, send Search API requests to `/_search`. Do not include an index in this request's path because the index scope was fixed when opening the PIT.

Example:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "created_at": {
        "order": "asc",
        "format": "strict_date_optional_time_nanos"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ],
  "_source": [
    "product_id",
    "name",
    "category",
    "price",
    "created_at"
  ],
  "track_total_hits": false
}
```

Explanation:

- `size: 2` requests up to two hits.
- `pit.id` is the ID received from the Open PIT API.
- `pit.keep_alive` extends the PIT while waiting for the next page.
- `query` is the search condition.
- `sort` defines result ordering.
- `_source` restricts the returned fields.
- `track_total_hits: false` avoids counting every hit accurately when the UI does not need a total count.

### 5.1. Do not send index, routing, or preference in PIT search requests

Once PIT is opened, Search API requests using PIT must not re-specify indices in the path. Options such as `routing` and `preference` should be decided when opening the PIT if the use case requires them.

Correct example:

```http
POST /_search
{
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  }
}
```

Avoid sending `POST /products/_search` with a PIT or arbitrarily changing routing between pages. The search scope must stay consistent with the opened PIT.

### 5.2. Keep query and sort identical across pages

Every subsequent request must use the same query, filters, sort, and options affecting the result set. Change only:

- PIT ID to the latest ID if the response returned a new ID.
- `search_after` to the sort values of the current page's last hit.
- `keep_alive` if extending.

If you alter the query or sort midway, the old cursor no longer represents the same result ordering.

## 6. Reading sort values from the response

A search response may have the abbreviated form:

```json
{
  "pit_id": "46ToAwMD...new-id...",
  "timed_out": false,
  "_shards": {
    "total": 2,
    "successful": 2,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "hits": [
      {
        "_index": "products",
        "_id": "p-101",
        "_source": {
          "product_id": "P-101",
          "name": "Tai nghe Bluetooth",
          "category": "audio",
          "price": 1490000,
          "created_at": "2026-11-01T08:00:00Z"
        },
        "sort": [
          "2026-11-01T08:00:00.000Z",
          "P-101",
          4294967298
        ]
      },
      {
        "_index": "products",
        "_id": "p-102",
        "_source": {
          "product_id": "P-102",
          "name": "Tai nghe chống ồn",
          "category": "audio",
          "price": 1890000,
          "created_at": "2026-11-02T08:00:00Z"
        },
        "sort": [
          "2026-11-02T08:00:00.000Z",
          "P-102",
          8589934595
        ]
      }
    ]
  }
}
```

Dates, codes, and numbers in the example illustrate response structure only. In implementation, use the actual values returned by your cluster.

There are two important parts:

- `pit_id`: the latest PIT ID returned in the response.
- `hits.hits[last].sort`: the `sort` values array of the page's last hit, used as the cursor for the next page.

Do not take `_id` or fields from `_source` and substitute them for the `sort` array. The `sort` array may contain internal tie-breaker values absent from `_source`.

## 7. _shard_doc and stable tie-breakers

If multiple documents share the same `created_at` and `product_id`, sorting solely by those two fields may not determine a unique order. A non-unique order makes it difficult for a cursor to resume accurately.

When using PIT, Elasticsearch automatically appends `_shard_doc` as a sort tie-breaker. This value combines shard information within the PIT with the Lucene document ID to establish a unique order within the PIT scope.

In the response, the `sort` array can contain an extra `_shard_doc` value at the end:

```json
"sort": [
  "2026-11-02T08:00:00.000Z",
  "P-102",
  8589934595
]
```

Therefore, when constructing `search_after`, copy the **entire `sort` array** from the previous page's last hit, including the final value.

### 7.1. Do you need to add _shard_doc to sort manually?

With PIT, Elasticsearch automatically adds the `_shard_doc` tie-breaker. You do not need to add it yourself just to obtain a unique ordering.

If you want to scan all documents without caring about business ordering, you can sort directly by `_shard_doc`. This is suitable for certain scan jobs because it avoids computing relevance scores and optimizes document traversal.

### 7.2. Search After without PIT needs an explicit tie-breaker

If using `search_after` without PIT, declare a sort ending with a unique, stable field across all searched indices, such as a keyword `product_uid`.

Do not sort directly by `_id` by default; it is not designed as a standard doc-values field for sorting. If you need a business ID as a tie-breaker, index it into a keyword field with doc values.

PIT solves tie-breaking internally via `_shard_doc` within its view.

## 8. Sending the next page with search_after

Suppose the last hit on page 1 had the `sort` array:

```json
[
  "2026-11-02T08:00:00.000Z",
  "P-102",
  8589934595
]
```

Next page request:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<LATEST_PIT_ID_FROM_PAGE_1>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "created_at": {
        "order": "asc",
        "format": "strict_date_optional_time_nanos"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ],
  "search_after": [
    "2026-11-02T08:00:00.000Z",
    "P-102",
    8589934595
  ],
  "_source": [
    "product_id",
    "name",
    "category",
    "price",
    "created_at"
  ],
  "track_total_hits": false
}
```

Things to keep identical:

1. Use the latest PIT ID from the previous response.
2. Keep the query identical.
3. Keep the sort identical.
4. Set `search_after` to the entire `sort` array of the previous page's last hit.
5. Keep necessary options such as source filtering and page size identical.

### 8.1. Do not alter sort value data types

If a sort value is an integer, keep it as a number type. If it is a date string, keep the exact response string. Do not convert large integers to floating-point numbers that can lose precision, do not reformat dates to a different timezone, and do not strip the trailing `_shard_doc` value.

### 8.2. Do not use from together with search_after

`search_after` is a continuation position along the sort order. Do not combine it with `from` to try jumping to deep pages. For cursor pagination, omit `from` and send the cursor from the previous page.

### 8.3. Stop when no hits remain

If the response returns an empty `hits.hits` array, there is no next page. The application should close the PIT and end the pagination session.

## 9. Complete lifecycle from opening PIT to closing PIT

Full REST flow:

```mermaid
sequenceDiagram
    participant App as Application
    participant ES as Elasticsearch
    App->>ES: POST /products/_pit?keep_alive=2m
    ES-->>App: PIT ID
    App->>ES: POST /_search (PIT, query, sort)
    ES-->>App: Page 1, sort values, latest PIT ID
    App->>ES: POST /_search (latest PIT ID, search_after)
    ES-->>App: Page 2, sort values, latest PIT ID
    App->>ES: POST /_search (latest PIT ID, search_after)
    ES-->>App: Page N or empty hits
    App->>ES: DELETE /_pit (latest PIT ID)
    ES-->>App: PIT closed
```

Application-side pseudocode:

```text
1. pit = openPointInTime(index, keepAlive)
2. cursor = null

3. repeat:
     response = search(
       pitId = latestPitId,
       query = fixedQuery,
       sort = fixedSort,
       searchAfter = cursor,
       keepAlive = keepAlive
     )

     latestPitId = response.pit_id if present
     if response is timed out or has shard failures:
         do not advance cursor
         handle the incomplete request

     hits = response.hits.hits
     if hits is empty:
         stop

     return/process hits
     cursor = hits[last].sort

4. closePointInTime(latestPitId)
```

This is pseudocode, not syntax for a specific language. The important point is updating the PIT ID and cursor after each successful page.

## 10. Managing PIT IDs across multiple requests

PIT IDs can change between search requests. Elasticsearch may return a new PIT ID in the response; the application must store and use the **latest ID received** for the next request.

### 10.1. Do not reuse the initial PIT ID forever

A common mistake is opening a PIT once and reusing that initial ID for every page. That violates the API contract: always extract the latest PIT ID from each response when present.

### 10.2. Storing the cursor alongside the PIT ID

An application cursor can contain:

- The latest PIT ID.
- The `sort` values array of the page's last hit.
- A query/filter fingerprint.
- Sort schema version.
- Expiration timestamp.
- Server-side user/tenant binding info.

You do not need to expose every field as plain JSON to the browser. You can encrypt or sign the cursor token so the client only holds an opaque string.

### 10.3. A cursor is not a page number

Search After does not allow jumping randomly to page 30 without having page 29's sort values. Clients must follow the cursor chain or store server-managed cursor bookmarks.

This is the natural trade-off of stable deep pagination.

## 11. Refreshes and new data during pagination

PIT sees data that has been refreshed and made available by the time the PIT is opened. Documents indexed but not refreshed prior to opening the PIT may not yet appear in that view.

Workflow if recent writes must be included:

1. Finish write operations.
2. Wait for refresh per application policy, e.g., using an appropriate refresh policy or waiting for periodic refresh.
3. Open PIT once the needed data is searchable.
4. Use the same PIT for subsequent pages.

### 11.1. PIT does not automatically pick up new documents

After PIT is opened, newly indexed/refreshed documents do not appear in the old PIT. To show users newer data, start a new pagination session with a fresh PIT.

### 11.2. Updates and deletes after opening PIT

If a document is updated or deleted after PIT is opened, the old PIT view can still see the version as of opening time. This behavior is essential so paginated results do not shift under a newer state.

PIT does not prevent those changes; it merely holds the older view for its lifetime.

## 12. Extending and closing PIT

### 12.1. Extending on the next page load

Each search request can pass:

```json
{
  "pit": {
    "id": "<LATEST_PIT_ID>",
    "keep_alive": "2m"
  }
}
```

The new `keep_alive` value determines how long the PIT is retained after the current request. Pick an interval sufficient for the user's next action.

### 12.2. Closing PIT when finished

Once all data is read or the user leaves the page, close the PIT:

```http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
```

Illustrative response:

```json
{
  "succeeded": true,
  "num_freed": 1
}
```

Use the latest PIT ID stored by the application. Closing PIT lets Elasticsearch release resources that no longer need retention.

### 12.3. Always close in finally

In the backend, place the PIT close call in a cleanup/`finally` branch when the workflow concludes. If a user abandons a session midway, PIT still expires per `keep_alive`, but active cleanup shortens resource retention.

Do not close PIT after each page; keep PIT alive until the pagination session completes.

## 13. PIT expiration and errors during pagination

PIT can expire if not extended before `keep_alive` elapses or if the cluster can no longer retain the required view.

### 13.1. PIT expiration

If PIT expires, the next request may fail with an error stating the PIT or search context was not found.

Handling:

1. Inform the caller that the old pagination session expired.
2. Open a new PIT.
3. Restart from page 1 if consistency must be preserved.
4. Do not pair an old cursor with a new PIT and claim results still belong to the same snapshot.

A new PIT represents a newer data state; it is a separate pagination session.

### 13.2. Timeouts

If a response has `timed_out: true`, do not treat that page as complete. Keep the previous cursor and handle timeout/retry per application policy.

Do not update the cursor with the last hit of an incomplete response, as part of the results may not have been collected.

### 13.3. Shard failures and partial results

For pagination requiring completeness, you can pass `allow_partial_search_results=false`:

```http
POST /_search?allow_partial_search_results=false
{
  "pit": {
    "id": "<LATEST_PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  }
}
```

If a shard cannot serve the request, Elasticsearch can return an error instead of an incomplete page. The application must not advance the cursor when the request fails.

Even when partial results are allowed, still inspect `_shards.failed` and `timed_out` before treating a page as complete.

### 13.4. Client timeout after server processing

If the client times out and does not know whether the server sent a response, there is no reliable new cursor to advance with. Retain the last confirmed cursor on the client/server.

You can retry the request using the last saved PIT ID and `search_after`. If the PIT ID rotated but the response carrying the new ID was lost and the old ID is no longer usable, restarting the pagination session is the safe way to guarantee snapshot consistency.

### 13.5. Do not advance cursor on error

Practical rule:

| Response status | Update cursor? | Action |
| --- | --- | --- |
| Success, has hits, no timeout/shard failure | Yes | Take sort values of last hit |
| Success, empty hits | Not needed | Close PIT, finish |
| Timeout | No | Retry or return error |
| Shard failure / partial result | No | Recover shard or retry |
| PIT expired | Cannot continue old snapshot | Open a new PIT and restart |
| Query/mapping error | No | Fix request or data |

## 14. Choosing a suitable sort for Search After

The sort defines result order and cursor structure.

### 14.1. Prefer fields with stable values

Example:

```json
"sort": [
  {
    "created_at": {
      "order": "desc"
    }
  },
  {
    "product_id": {
      "order": "asc"
    }
  }
]
```

`created_at` is the creation date, `product_id` is a stable code. PIT adds `_shard_doc` to distinguish hits tied on both values.

### 14.2. Sort fields must have suitable mappings

- `keyword`: suited for sorting by exact string value.
- Number: suited for numeric sorting.
- Date: suited for chronological sorting.
- `text`: generally not sorted directly; use a `keyword` subfield if needed.
- Potentially missing fields: define `missing` semantics.
- Multiple indices: verify matching mapping types or use `unmapped_type` where appropriate.

Do not sort by a formatted display price string like `"1.200.000đ"` expecting numeric order. Store prices in a separate numeric field.

### 14.3. Sorting by _score

You can sort by relevance score:

```json
"sort": [
  {
    "_score": "desc"
  }
]
```

When using PIT, `_shard_doc` is still appended as a tie-breaker. However, if the query or scoring changes between requests, the cursor no longer corresponds to the same ordering. Keep query and sort fixed across the entire session.

### 14.4. Sorting by _shard_doc to scan

If the goal is scanning every document without business ordering and minimizing scoring overhead:

```http
POST /_search
{
  "size": 1000,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "sort": [
    "_shard_doc"
  ],
  "query": {
    "match_all": {}
  },
  "track_total_hits": false
}
```

`_shard_doc` is an efficient choice for scan tasks combined with PIT. This ordering carries no date, price, or relevance meaning; use it only when business ordering does not matter.

## 15. Performance and resource optimization

PIT + Search After makes deep pagination more efficient than `from/size`, but you still must control page size and resources.

### 15.1. Choosing page size

A page size that is too small creates many round trips; too large bloats responses and increases heap, network, and client processing time.

Choose page size based on:

- Average document/`_source` size.
- Number of fields returned.
- Target latency.
- Client processing capacity.
- Number of concurrently paginating users.
- Frequency of next-page requests.

No single page size is optimal for every workload. Benchmark it.

### 15.2. Using _source filtering

Return only necessary fields:

```json
"_source": [
  "product_id",
  "name",
  "price",
  "created_at"
]
```

This reduces payload size and serialization work. If only IDs or sort values are needed, consider trimming source further according to API and application needs.

### 15.3. Skip counting total hits if unnecessary

For cursor pagination, the UI might only need a "Next" button. In that case:

```json
"track_total_hits": false
```

avoids the work of accurately counting all matches. If an exact total is required, request it deliberately and evaluate the cost.

### 15.4. Keep keep_alive short but sufficient

PIT retains older segments that are still needed. Many long-lived PITs can increase disk usage, file handles, and merge pressure. Choose a `keep_alive` tailored to the gap between pages and close PITs immediately upon completion.

### 15.5. Limit concurrent sessions

A public API can be abused by opening many PITs without closing them. The backend should limit sessions per user/tenant, session lifetimes, page sizes, and request rates.

### 15.6. Backpressure and timeouts

Set appropriate timeouts, cap concurrent requests, and prevent clients from spawning unbounded cursors. If Elasticsearch is overloaded, return retryable errors instead of holding many PITs and queued requests open.

## 16. PIT + Search After vs. Scroll

| Criterion | PIT + Search After | Scroll |
| --- | --- | --- |
| Purpose | Deep pagination, cursor pagination on a stable view | Batch reading/scanning of a dataset |
| Continuation position | Sort values of the last hit | Scroll ID/context |
| Snapshot view | PIT holds a consistent view | Scroll holds a search context |
| Ordering control | Query `sort` and `search_after` | Result order per scroll request |
| UI usage | Suitable when cursor-based next/previous is needed | Generally not the preferred choice for UI pagination |
| Large exports | Can be used | Still suitable for batch streams depending on version/workload |
| Completion | Close PIT | Clear scroll context |

PIT + Search After is usually the recommended choice for deep pagination on the modern Search API. Scroll still has use cases for batch extraction, provided scroll contexts are managed and cleared upon completion.

Do not choose out of habit; decide based on cursor requirements, consistency, retryability, and workload.

## 17. Designing cursor tokens at the application layer

In web APIs, do not ask the frontend to maintain many arbitrary parameters manually. The backend can encapsulate pagination state into a single cursor token.

Example internal structure:

```json
{
  "pit_id": "<LATEST_PIT_ID>",
  "search_after": [
    "2026-11-02T08:00:00.000Z",
    "P-102",
    8589934595
  ],
  "query_version": "product-search-v3",
  "sort_version": "created-at-product-id-v1",
  "expires_at": "2026-11-29T13:00:00Z"
}
```

The backend can serialize and HMAC-sign or encrypt the token before sending it to the client. When receiving a cursor:

1. Verify signature and expiration.
2. Verify the cursor belongs to the current user/tenant.
3. Verify the query/sort version is still supported.
4. Extract PIT ID and sort values from the token.
5. Build the query using server-side configuration.
6. Send the request and update the token with the latest PIT ID/sort values.

### 17.1. Do not trust queries inside client-editable cursors

If clients can modify queries, indices, routing, or tenant filters inside a cursor, they could expand data access scope. Cursors must be signed and bound to authorization context.

Do not treat a PIT ID as an authorization mechanism. Every request must still be authenticated and authorized per user/tenant.

### 17.2. Do not write PIT IDs to public logs

A PIT ID is a temporary search context handle. Avoid writing raw tokens into broadly accessible logs. For debugging, log a correlation ID and non-sensitive metadata.

### 17.3. Supporting Previous page

Search After naturally supports advancing to the next page. To navigate back to a previous page, the application can store cursors of previously visited pages in server-side session/history or signed client history.

You cannot compute a previous page's cursor simply by subtracting page size from a sort value. A cursor is a position in sort order, not a page index.

## 18. Complete hands-on lab

The lab creates a product index, opens a PIT, fetches the first page, continues with Search After, and closes the PIT. Run commands in Elasticsearch Dev Tools or an HTTP client.

### Step 1 — Create index

```http
PUT /products-pagination-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

### Step 2 — Index data

```http
POST /products-pagination-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-101"}}
{"product_id":"P-101","name":"Tai nghe Bluetooth","category":"audio","price":1490000,"created_at":"2026-11-01T08:00:00Z"}
{"index":{"_id":"p-102"}}
{"product_id":"P-102","name":"Tai nghe chống ồn","category":"audio","price":1890000,"created_at":"2026-11-02T08:00:00Z"}
{"index":{"_id":"p-103"}}
{"product_id":"P-103","name":"Tai nghe thể thao","category":"audio","price":990000,"created_at":"2026-11-03T08:00:00Z"}
{"index":{"_id":"p-104"}}
{"product_id":"P-104","name":"Bàn phím cơ","category":"accessories","price":890000,"created_at":"2026-11-04T08:00:00Z"}
{"index":{"_id":"p-105"}}
{"product_id":"P-105","name":"Tai nghe gaming","category":"audio","price":2190000,"created_at":"2026-11-05T08:00:00Z"}
```

The bulk request uses NDJSON, with each action/source on one line. Verify the response contains no item errors before continuing.

### Step 3 — Open PIT

```http
POST /products-pagination-lab/_pit?keep_alive=2m
```

Save the `id` field from the response.

### Step 4 — Fetch the first page

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "created_at": {
        "order": "asc",
        "format": "strict_date_optional_time_nanos"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ],
  "_source": [
    "product_id",
    "name",
    "price",
    "created_at"
  ],
  "track_total_hits": false
}
```

Expect the first page to contain `P-101` and `P-102` if the lab data matches what was loaded. Save the latest `pit_id` and the entire `sort` array of the last hit.

### Step 5 — Try writing a new document after PIT is opened

```http
PUT /products-pagination-lab/_doc/p-106?refresh=wait_for
{
  "product_id": "P-106",
  "name": "Tai nghe mới",
  "category": "audio",
  "price": 1290000,
  "created_at": "2026-11-02T12:00:00Z"
}
```

The new document does not belong to the opened PIT view. While continuing to use the old PIT, document `P-106` does not appear in that pagination session.

### Step 6 — Fetch the next page

Use the latest PIT ID from the first page response and the `sort` array of the last hit:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<LATEST_PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "created_at": {
        "order": "asc",
        "format": "strict_date_optional_time_nanos"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ],
  "search_after": [
    "<LAST_CREATED_AT_SORT_VALUE>",
    "<LAST_PRODUCT_ID_SORT_VALUE>",
    8589934595
  ],
  "_source": [
    "product_id",
    "name",
    "price",
    "created_at"
  ],
  "track_total_hits": false
}
```

Placeholders must be replaced with the real values from the previous page's last hit `sort` array; the `_shard_doc` number must also come from the response rather than using the illustrative number if different.

Expect the next page to continue in the order of data under the old PIT. The new document `P-106` does not appear.

### Step 7 — Continue until no results remain

Repeat the process:

1. Use the latest PIT ID.
2. Use the same query and sort.
3. Use the `sort` array of the last hit just received.
4. Stop when `hits.hits` is empty.

### Step 8 — Close PIT

```http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
```

Check the response confirming the PIT was closed.

### Step 9 — Open a new PIT to see the new document

Open a new PIT and re-run the query. If `P-106` became searchable before the new PIT was opened, it belongs to the new view and can appear in sort order.

### Step 10 — Record results

| Item | Experimental result |
| --- | --- |
| Initial PIT ID | … |
| Sort values of page 1 last hit | … |
| PIT ID after page 1 | … |
| Document added after opening PIT | … |
| Did document appear in old PIT? | … |
| Did document appear in new PIT? | … |
| Was PIT closed successfully? | … |

Record the exact actual responses from your cluster; do not fill in assumed data.

## 19. Java and Spring Data Elasticsearch integration

In Java, you can use the Elasticsearch Java API Client to call Open PIT, Search, and Close PIT. Spring Data Elasticsearch provides abstractions for queries/entities, though PIT and Search After configuration support varies by version.

General flow:

```java
// Pseudocode: builder names and response types depend on client version.
String pitId = openPointInTime(
    "products-pagination-lab",
    "2m"
);

List<FieldValue> searchAfter = null;

try {
    while (true) {
        SearchResponse<ProductDocument> response =
            searchWithPit(
                pitId,
                "2m",
                fixedQuery,
                fixedSort,
                searchAfter,
                100
            );

        if (response.timedOut() || hasShardFailures(response)) {
            throw new IncompleteSearchPageException();
        }

        if (response.pitId() != null) {
            pitId = response.pitId();
        }

        List<Hit<ProductDocument>> hits = response.hits().hits();

        if (hits.isEmpty()) {
            break;
        }

        process(hits);

        searchAfter = hits.get(hits.size() - 1).sort();
    }
} finally {
    closePointInTime(pitId);
}
```

This is pseudocode illustrating the lifecycle, not code guaranteed to compile verbatim. Builder APIs, sort value types, and getter names can differ by client version.

### 19.1. What the service layer must enforce

- Save the latest PIT ID after every response.
- Save all sort values of the page's last hit.
- Never change query or sort within the same session.
- Never advance the cursor on response timeouts or shard failures.
- Close PIT on completion or cancellation.
- Cap page size and `keep_alive`.
- Verify user/tenant on every request.
- Never log sources or cursors containing sensitive data.

### 19.2. Spring Data Elasticsearch

When using Spring Data Elasticsearch, queries can be built with `NativeQuery` or an appropriate abstraction and executed through the corresponding operations/client. Not every Spring Data version exposes identical convenience APIs for PIT.

If your current abstraction does not fully expose PIT ID, Search After, or sort values, you can use the Elasticsearch Java API Client directly for specialized pagination while keeping mappings/entities in Spring Data.

Before implementing, check your Spring Data, Elasticsearch server, and Java API Client versions to avoid relying on APIs from another version.

## 20. Common mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Hits duplicated or skipped between pages | Sort not unique or not using the same PIT | Use PIT and preserve the entire sort values array |
| Next page returns PIT error | PIT ID expired or stale ID reused | Use latest ID; if expired, open a new session |
| Search After does not continue properly | Reconstructing sort values from source | Copy the exact `sort` array |
| Missing results when many hits share a timestamp | Missing tie-breaker | PIT auto-adds `_shard_doc`; without PIT use a unique key |
| Query changes between pages | Cursor no longer matches the same result set | Keep query/filter/sort fixed |
| New document does not appear | PIT holds view at opening time | Open a new PIT after data is searchable |
| PIT consumes resources too long | `keep_alive` too long or never closed | Extend modestly, close proactively |
| Deep pagination hits limit | Using `from/size` past result window | Use Search After |
| Sorting by `text` fails to work as expected | Field lacks appropriate doc values | Use a `keyword` subfield |
| Page missing data yet client advances | Not checking timeout/shard failures | Advance only after a complete page |
| Cursor tampered to alter tenant/filter | Trusting client-supplied data | Sign cursor, authenticate user, build filters server-side |
| Closing PIT with old ID | Failing to update to latest ID | Track and close the latest ID |

## 21. Production deployment checklist

Before shipping PIT + Search After in an API:

- [ ] Identify target index/alias when opening PIT.
- [ ] Choose sort fields with suitable mappings and doc values.
- [ ] Use PIT to maintain a stable view.
- [ ] Copy all sort values from the last hit.
- [ ] Update to the latest PIT ID after every response.
- [ ] Keep query, sort, and filters fixed throughout the session.
- [ ] Do not advance the cursor on timeouts or shard failures.
- [ ] Choose sufficient `keep_alive` and limit concurrent sessions.
- [ ] Close PIT on completion or cancellation.
- [ ] Sign/verify cursor tokens and bind user/tenant.
- [ ] Cap page size and total session duration.
- [ ] Monitor PIT count, search latency, heap, disk, and segment merges.
- [ ] Test under concurrent ingests, updates, and deletes.
- [ ] Test PIT expiration and retries.
- [ ] Ensure required data is refreshed before opening PIT.

## 22. Self-check questions

1. Why does `from/size` become expensive at deep pages?
2. Which data does Search After use to continue to the next page?
3. What does PIT preserve during pagination?
4. Does PIT block write operations?
5. Why are Search API requests using PIT sent to `/_search` instead of an index path?
6. Why must you use the latest PIT ID from the response?
7. In which request is `keep_alive` extended?
8. Why must the entire `sort` array of the last hit be copied?
9. What role does `_shard_doc` play when using PIT?
10. Without PIT, why is a unique tie-breaker needed?
11. Why should you avoid sorting directly by `_id`?
12. Do documents indexed after opening PIT appear in the old PIT?
13. What happens if PIT expires?
14. On timeout or shard failure, should you advance the cursor?
15. Why set `track_total_hits: false` when exact totals are not needed?
16. When is `_shard_doc` used as the sort?
17. How do PIT + Search After and Scroll differ in goal and continuation mechanism?
18. Why should cursor tokens be signed and bound to user/tenant?
19. Why must PIT be closed upon completion?
20. Which factors should be benchmarked before choosing page size?

**Takeaway:** Search After uses the previous page's last hit sort values to continue; PIT keeps a stable view of data throughout the pagination session. Each request must keep query and sort unchanged, use the latest PIT ID, and copy the entire `sort` array including the `_shard_doc` tie-breaker. Advance the cursor only after complete responses, extend PIT only as needed, and close PIT when finished. Backend cursor tokens must bind to user/tenant permissions so deep pagination is both consistent and secure.
