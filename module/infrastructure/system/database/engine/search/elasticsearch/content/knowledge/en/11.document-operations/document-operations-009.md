# Distinguishing Visibility Between Get API and Search API

## Lesson Objectives

In the **Document Operations** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, a successful write operation does not mean every read API sees the new data immediately. Elasticsearch has two common read paths with distinct semantics:

- The **Get API** retrieves a single document by `_id` and supports **real-time** reads by default.
- The **Search API** searches documents via Query DSL over refreshed structures, making it **near real-time**.

After this lesson, you will be able to:

1. Explain why `GET /index/_doc/id` can see a new document while `_search` does not find it yet.
2. Distinguish `realtime=true` and `realtime=false` in the Get API from the Search API's refresh mechanism.
3. Describe how refresh alters search visibility and distinguish refresh from flush/commit.
4. Test create, update, and delete scenarios before and after refresh.
5. Choose `refresh=false`, `refresh=true`, or `refresh=wait_for` appropriately based on latency and throughput requirements.
6. Identify factors such as routing, replicas, `_source`, access permissions, and caches that can affect read outcomes.
7. Design proper read/write flows for Java or Spring Data Elasticsearch applications.

The lesson uses the Elasticsearch REST API in Kibana Dev Tools. Examples can be run on a dedicated lab index; exact syntax and refresh defaults should be checked against your actual Elasticsearch version.

## 1. Two Different Data-Reading Questions

Suppose an application just wrote a document:

```http
PUT /products/_doc/p01
{
  "sku": "ES-001",
  "title": "Elasticsearch Basics",
  "status": "active"
}
```

Immediately afterward, the application sends two requests:

```http
GET /products/_doc/p01

GET /products/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

The following situation can occur:

- The Get API returns `found: true` along with `p01`'s `_source`.
- The Search API returns `hits.total.value: 0` because the change has not yet been refreshed for searching.

This is not a contradiction. The two APIs read via **two different mechanisms**:

| API | How It Locates Documents | Visibility of Recent Changes | When to Use |
|---|---|---|---|
| **Get API** | Accesses one document by `_id` (and routing if used) | Real-time by default; can see unrefreshed changes | Reading a known-ID record, verifying an ID write |
| **Search API** | Executes query across shards and refreshed search structures | Near real-time; sees only changes published via refresh | Searching by content/fields, filtering, sorting, aggregations, pagination |
| **Multi Get API** | Retrieves multiple documents by a list of IDs | Real-time by default per Get semantics | Reading a set of known IDs |
| **Count API** | Counts documents via the search mechanism | Depends on refresh visibility | Counting results matching criteria |

**Remember:** Get answers "What is the current content of the document with this ID?". Search answers "Which documents match these conditions in the currently searchable dataset?".

## 2. Get API: Reading by ID and Real-Time by Default

### 2.1. The Get API Does Not Run a Full-Text Query

Basic syntax:

```http
GET /products/_doc/p01
```

A typical successful response:

```json
{
  "_index": "products",
  "_id": "p01",
  "_version": 1,
  "_seq_no": 0,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "sku": "ES-001",
    "title": "Elasticsearch Basics",
    "status": "active"
  }
}
```

Explanation:

- `_index`: index containing the document.
- `_id`: document identifier.
- `_version`: document version per versioning mechanics.
- `_seq_no` and `_primary_term`: metadata for operation ordering and concurrency control.
- `found`: indicates whether the document exists for this Get call.
- `_source`: JSON source content if the index retains `_source`.

The Get API retrieves a document by identifier. It does not analyze `title` with an analyzer, compute relevance `_score` like a full-text query, or use `match`/`bool` across multiple documents.

### 2.2. Get Defaults to `realtime=true`

The Get API is **real-time by default**. Once an index/update/delete operation is acknowledged, Get can return the latest state even if the change has not appeared in the Search API yet.

You can specify the parameter explicitly:

```http
GET /products/_doc/p01?realtime=true
```

This is also the default behavior when `realtime` is omitted. The Get API can leverage the latest update state managed by Elasticsearch, including information not yet exposed to searchers through a refresh.

Therefore, when a backend writes a document and immediately reads back the same ID to confirm its content, the Get API is usually better suited than immediately running a Search query.

### 2.3. `realtime=false` Reads According to Refreshed State

The Get API also supports:

```http
GET /products/_doc/p01?realtime=false
```

In this mode, Get skips the real-time path for unrefreshed changes. The result reflects state already readable by searchers; if a new document has not been refreshed yet, the request can return `found: false`. If a document was just updated without a refresh, non-real-time Get can return the older published version.

This clearly demonstrates the difference between the latest acknowledged state and the state published for search.

**Note:** `realtime=false` is not a mechanism to "wait for new data to appear" like `refresh=wait_for`. It turns off Get's real-time behavior; if you need to wait for a refresh, control refresh on the write operation or follow an appropriate workflow.

### 2.4. Conditions for Get to Retrieve Content

Get can return `found: true` without returning `_source` if the index disables storing `_source` or the request omits source. When business content is needed, verify mapping settings and source retrieval options.

If a document was written with **custom routing**, the Get operation must pass the exact same routing value to locate the right shard:

```http
GET /products/_doc/p01?routing=tenant-7
```

If a document was indexed with `routing=tenant-7` yet Get omits that routing, the request can hit the wrong shard and return `found: false` even though the document exists. This mistake is easily confused with a refresh issue.

## 3. Search API: Searching Refreshed Data

### 3.1. Search Uses Lucene Search Structures

Syntax:

```http
GET /products/_search
{
  "query": {
    "match": {
      "title": "Elasticsearch"
    }
  }
}
```

The Search API distributes the query to relevant shards, executes against search structures already open for searching, gathers results, and returns matching hits.

A typical response includes:

- `hits.total`: matching document count, exact or relational depending on configuration/query type.
- `hits.hits[]`: list of hits containing `_id`, `_score`, `_source`, or requested fields.
- `aggregations`: statistical results if aggregations were requested.
- Shard info: counts of successful/failed shards during execution.

Search can query text, exact terms, ranges, bool queries, nested queries, and more. Yet Search only sees changes already published via **refresh** on the shard copies chosen to execute the query.

### 3.2. Why Is Search Near Real-Time?

Elasticsearch uses Lucene underneath. When a document is written, the change is handled by the write engine and related storage structures. Lucene has not necessarily opened a new searcher seeing that change yet.

**Refresh** creates/publishes a new segment state for searching, making eligible changes visible to the Search API. Consequently, there is a delay window between writing data and searching it.

```mermaid
sequenceDiagram
    participant App as Application
    participant ES as Elasticsearch
    participant GET as Get API
    participant SEARCH as Search API
    participant L as Lucene searcher

    App->>ES: PUT /index/_doc/id
    ES-->>App: Operation acknowledged
    App->>GET: GET /index/_doc/id
    GET-->>App: Can see new version
    App->>SEARCH: _search by id/field
    SEARCH->>L: Search on refreshed state
    L-->>SEARCH: New document not present yet
    SEARCH-->>App: Change not visible yet
    Note over ES,L: Refresh publishes new state
    App->>SEARCH: _search again
    SEARCH->>L: Search on new searcher
    L-->>SEARCH: New document present
    SEARCH-->>App: Return hit
```

This is why Elasticsearch is described as a **near real-time search** engine rather than guaranteeing every write immediately appears in every search query.

### 3.3. Searching by ID Still Depends on Refresh

You can use an `ids` query or query on `_id` to find a document with a known ID:

```http
GET /products/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Despite filtering by ID, this is still the **Search API**, so it follows post-refresh searcher visibility. Never confuse an ID query with the Get API just because both know `_id`.

Similarly, `_count` and other search-backed APIs do not magically turn into real-time Get just because the query is simple.

## 4. Refresh: The Transition Between Write Acknowledgment and Searchability

### 4.1. What Does Refresh Do?

Refresh makes acknowledged changes visible to the Search API by publishing new segment/searcher state. This operation is shard-level; an index refresh request instructs Elasticsearch to refresh the relevant shard copies per cluster mechanics.

After a refresh:

- Search can find newly indexed documents.
- Search reflects updated content.
- Search stops returning deleted documents once the delete state refreshes.
- Real-time Get continues reading the latest state, and now Get and Search agree on visibility.

Refresh **does not equal flush/commit** and is not a backup operation. It serves searchability; data durability and translog/commits are separate concerns.

### 4.2. Manual Refresh

Syntax:

```http
POST /products/_refresh
```

Use manual refreshes only in testing, deliberate operational tools, or evaluated scenarios. Calling refresh after every single document creates many small segments, raising merge cost, I/O, and harming ingestion throughput.

### 4.3. Refresh Interval

An index has the `index.refresh_interval` setting. The actual automatic refresh cycle depends on configuration, version, and index activity. Inspect it via:

```http
GET /products/_settings?filter_path=*.settings.index.refresh_interval
```

Do not hardcode an assumption that every index refreshes strictly every one second. Some versions/defaults behave conditionally based on whether the index is actively receiving searches; systems may configure custom intervals to favor ingestion or search.

When testing in a lab, you can set `refresh_interval: -1` to disable automatic refreshes and explicitly call `_refresh`. This is a testing configuration for reproducible results, not a production default.

### 4.4. How Does Refresh Differ from Flush?

| Operation | Purpose | Makes Search See New Changes? | Main Meaning |
|---|---|---|---|
| **Index request** | Write document/update/delete | Not necessarily right away | Acknowledge operation |
| **Refresh** | Publish new segment/searcher state | **Yes** | Makes changes searchable |
| **Flush** | Perform Lucene commit and manage translog lifecycle | Not a user mechanism for exposing data | Supports recovery management |
| **Merge** | Consolidate segments | Not a user operation for exposing data | Optimizes storage/search structures |

Never call flush after every request thinking that enables Search. Refresh is what publishes changes to searchers; flush serves different storage and recovery goals.

## 5. Three Refresh Options on Write Operations

The index, update, delete, and Bulk APIs accept the `refresh` parameter with three common choices:

| Value | Behavior | When Appropriate |
|---|---|---|
| `false` | Does not wait for refresh; typical default | High-throughput ingestion without immediate Search reads |
| `true` | Performs immediate refresh on affected shards before completing | Labs or cases genuinely needing instant Search visibility with cost weighed |
| `wait_for` | Waits for the next refresh to make changes visible before returning | Need Search right after write while leveraging scheduled refreshes |

### 5.1. `refresh=false`

Example:

```http
PUT /products/_doc/p01?refresh=false
{
  "sku": "ES-001",
  "title": "Elasticsearch Basics"
}
```

The operation does not request an immediate refresh. Real-time Get can read the new document, while Search may not see it until the next refresh.

### 5.2. `refresh=true`

Example:

```http
PUT /products/_doc/p02?refresh=true
{
  "sku": "ES-002",
  "title": "Lucene in Practice"
}
```

The request triggers an immediate refresh so the change is visible to Search when the response returns. This is heavier on resources if repeated at high frequency; avoid applying it indiscriminately to individual writes under heavy load.

### 5.3. `refresh=wait_for`

Example:

```http
PUT /products/_doc/p03?refresh=wait_for
{
  "sku": "ES-003",
  "title": "Query DSL"
}
```

The request waits for the next scheduled refresh instead of forcing an isolated immediate refresh. This fits applications needing searchability before returning a response while keeping refreshes aligned with the index rhythm.

If `refresh_interval` is `-1`, periodic refreshes will not occur; a `wait_for` request can hang waiting until a refresh is triggered externally. Therefore, never combine `refresh_interval: -1` with `refresh=wait_for` blindly without a refresh plan.

### 5.4. `wait_for_active_shards` Is Different from `refresh=wait_for`

Both parameters contain "wait", yet they address different concerns:

- `wait_for_active_shards` checks how many shard copies are active before starting the write.
- `refresh=wait_for` waits for changes to become visible to Search after a refresh.

A request can wait for active shard copies and still not be visible to Search without a refresh. Conversely, a refresh does not prove the cluster has enough replicas or required fault tolerance.

## 6. Hands-On: Observing Get and Search Before/After Refresh

This lab uses a dedicated index `es-lab-visibility-009`. Run in Kibana Dev Tools or an equivalent HTTP client. You need privileges to create indices, index/update/delete documents, and search.

Before creating, check the index name:

```http
HEAD /es-lab-visibility-009
```

If the index already exists, pick a different name and replace it consistently across requests; never delete someone else's data.

### Step 1 — Create an Index with Automatic Refresh Disabled

```http
PUT /es-lab-visibility-009
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": { "type": "text" },
      "status": { "type": "keyword" },
      "price_vnd": { "type": "long" }
    }
  }
}
```

`refresh_interval: -1` prevents the lab from auto-refreshing during inspection, making pre/post-refresh behavior clear and reproducible. Never apply this setting to a production index without evaluating the impact on Search users.

### Step 2 — Create a Document with `refresh=false`

```http
PUT /es-lab-visibility-009/_doc/p01?refresh=false
{
  "sku": "ES-001",
  "title": "Elasticsearch Old Version",
  "status": "draft",
  "price_vnd": 250000
}
```

The write succeeds without requesting a refresh. Now execute three API calls:

```http
GET /es-lab-visibility-009/_doc/p01

GET /es-lab-visibility-009/_doc/p01?realtime=false

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Expected results:

| Request | Expected Result Before Refresh |
|---|---|
| `GET /_doc/p01` | `found: true`, title "Elasticsearch Old Version" |
| `GET /_doc/p01?realtime=false` | Document not yet found in refreshed state |
| `_search` by ID | `hits.total.value: 0` |

This demonstrates that real-time Get sees unrefreshed documents, while non-real-time Get and Search do not yet see them.

### Step 3 — Refresh and Read Again

```http
POST /es-lab-visibility-009/_refresh
```

Then rerun:

```http
GET /es-lab-visibility-009/_doc/p01?realtime=false

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Expect both non-real-time Get and Search to see `p01` with title "Elasticsearch Old Version". The search state has refreshed.

### Step 4 — Update the Document Without Refreshing

Write a new version with the same ID:

```http
PUT /es-lab-visibility-009/_doc/p01?refresh=false
{
  "sku": "ES-001",
  "title": "Elasticsearch New Version",
  "status": "published",
  "price_vnd": 320000
}
```

Read back:

```http
GET /es-lab-visibility-009/_doc/p01

GET /es-lab-visibility-009/_doc/p01?realtime=false

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Expected results:

| API | Content Visible Before Second Refresh |
|---|---|
| Real-time Get | Title "Elasticsearch New Version", status `published` |
| Get `realtime=false` | Previously refreshed version: "Elasticsearch Old Version", status `draft` |
| Search | Still returns the previously refreshed version |

When updating a document, Elasticsearch tracks both the new version and the older published state internally; existing searchers keep serving queries until a refresh publishes the new change.

### Step 5 — Refresh to Publish the New Version

```http
POST /es-lab-visibility-009/_refresh
```

Search again:

```http
GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Expect Search to return title "Elasticsearch New Version" and status `published`. Real-time Get, non-real-time Get, and Search now observe the same version.

### Step 6 — Delete the Document Without Refreshing

```http
DELETE /es-lab-visibility-009/_doc/p01?refresh=false
```

Then:

```http
GET /es-lab-visibility-009/_doc/p01

GET /es-lab-visibility-009/_doc/p01?realtime=false

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Expected results:

- Real-time Get reports `found: false` because the latest state is deleted.
- Non-real-time Get may still see the previously refreshed version.
- Search may still return the document until the delete state is refreshed.

This shows the divergence occurs not only on creations, but also on **updates and deletes**. A system that just deleted a document may temporarily still see stale search hits before refresh.

### Step 7 — Refresh to Publish the Delete

```http
POST /es-lab-visibility-009/_refresh
```

Run again:

```http
GET /es-lab-visibility-009/_doc/p01

GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p01"]
    }
  }
}
```

Expected:

- Real-time Get: `found: false`.
- Search: no hit for `p01`.

You have now verified the full create/update/delete lifecycle before and after refresh.

## 7. Practicing `refresh=true` and `refresh=wait_for`

The lab index currently has `refresh_interval: -1`. To test `wait_for` against an automatic refresh rhythm, restore the interval:

```http
PUT /es-lab-visibility-009/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

The `1s` value here is a **lab configuration**, not a statement that all clusters must use one second. Check settings:

```http
GET /es-lab-visibility-009/_settings?filter_path=*.settings.index.refresh_interval
```

### 7.1. Try `refresh=wait_for`

```http
PUT /es-lab-visibility-009/_doc/p02?refresh=wait_for
{
  "sku": "ES-002",
  "title": "Document published on refresh",
  "status": "published",
  "price_vnd": 280000
}
```

The request waits for the next refresh before returning. Once the response completes, run:

```http
GET /es-lab-visibility-009/_search
{
  "query": {
    "ids": {
      "values": ["p02"]
    }
  }
}
```

Expect Search to already see `p02`. Latency depends on when the request arrived relative to the refresh cycle; there is no fixed response time across all environments.

### 7.2. Try `refresh=true`

```http
PUT /es-lab-visibility-009/_doc/p03?refresh=true
{
  "sku": "ES-003",
  "title": "Document refreshed immediately",
  "status": "published",
  "price_vnd": 300000
}
```

Once the response returns, Search can see `p03` because an immediate refresh was requested on the affected shard.

`refresh=true` helps when instant Search visibility is strictly required, yet forcing refreshes frequently degrades write performance. If many concurrent requests demand refreshes, the system generates more segment publication points than needed.

### 7.3. Restore Lab Configuration

If you want to leave the lab index in normal automatic refresh mode per environment policy, set an appropriate value. For example:

```http
PUT /es-lab-visibility-009/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

If you used a custom value earlier, restore it per your lab/cluster policy. Never alter a production index's refresh interval just to run practice exercises.

## 8. Data Visibility and Consistency in Applications

### 8.1. When Should You Use Get Right After Writing?

Example product-creation API flow:

1. Backend receives product creation request.
2. Backend issues Index API with a deterministic `_id`.
3. Elasticsearch acknowledges the write.
4. Backend calls Get by ID to read back the document.
5. Backend returns product details to the client.

If the use case only needs to **read the exact document by ID**, real-time Get handles it without forcing a Search refresh. This is typically much cheaper than refreshing shards just to confirm one ID.

### 8.2. When Must Search See It Immediately?

Example: a user creates a product and immediately opens a filtered/searchable list page. The list page queries the Search API; if the index has not refreshed, the new product may not show up yet.

Several strategies exist:

- Use `refresh=wait_for` on the write if the request must wait for Search visibility.
- Use `refresh=true` only for special flows needing immediate publication where cost is accepted.
- After writing, load the detail page via Get by ID; let the list page accept near-real-time updates after refresh.
- Temporarily display the newly created item in the UI from the write response or a local cache, while carefully managing consistency between temporary state and Search.

The right choice depends on UX, latency budget, ingestion rate, and concurrent request volume.

### 8.3. Never Refresh After Every Document

A common anti-pattern:

```text
for each document:
    index(document, refresh=true)
```

When ingesting thousands of documents, forcing refresh per request generates many small segments, increasing I/O, CPU, and merge cost. Better alternatives:

- Write in batches/Bulk with `refresh=false` (or default).
- Rely on periodic automatic refreshes.
- If you must read right after a batch, use `refresh=wait_for` on the appropriate request or refresh **once after the batch** in controlled lab/bulk workflows.
- Measure throughput and latency rather than setting an arbitrarily low refresh interval by guesswork.

### 8.4. Which Shard Copy Can Search Pick?

In a distributed cluster, Search can route to an eligible primary or replica shard copy. Refreshes and replication happen across shard copies; individual copy states, shard selection, and observation timing can influence results during transient intervals.

Never assume Get and Search always hit the exact same node or shard copy. If an application requires strict read-after-write semantics across multiple operations, understand refresh, routing, replication, retries, and concurrency mechanics for your Elasticsearch version.

### 8.5. Get/Search and Custom Routing

With custom routing, writes and Get calls must agree on the routing value to reach the same shard. Search without routing fans out across relevant shards and finds the document once refreshed; passing matching routing narrows the search to that shard.

Example:

```http
PUT /tenant-products/_doc/p01?routing=tenant-7
{
  "title": "Product of tenant 7"
}

GET /tenant-products/_doc/p01?routing=tenant-7
```

If Get omits `routing=tenant-7`, it can check the wrong shard. Do not rush to blame refresh or assume deletion when the real bug is a routing mismatch.

## 9. Distinguishing Commonly Confused Concepts

| Concept | Question It Answers | What Does It Not Guarantee? |
|---|---|---|
| Write acknowledgement | Did Elasticsearch accept/process the write per request preconditions? | Does not guarantee immediate Search visibility |
| Real-time Get | What is the current state of the document with this ID? | Does not replace multi-document querying |
| Refresh | Are recent changes visible to Search yet? | Is not a backup or flush/commit |
| `refresh=wait_for` | Can we wait until changes are visible to Search? | Does not guarantee sufficient redundant replicas |
| `wait_for_active_shards` | Are enough shard copies active per preconditions before writing? | Does not guarantee Search has refreshed |
| Flush | How are Lucene commits and translog lifecycle managed? | Is not a substitute for Search refresh |
| Snapshot | Do we have a backup copy for recovery? | Does not replace real-time reads or search |

### 9.1. Write Acknowledgement Does Not Mean Search Visibility

A write request can return success while Search still does not see the data. That is normal without a refresh. Distinguish:

- **Acknowledged:** index/update/delete was processed per the response.
- **Readable via Get:** real-time Get can see the new state.
- **Searchable:** refresh has published changes to searchers.

These three moments are related, yet do not necessarily coincide.

### 9.2. Refresh Is Not a Durability Guarantee

Refresh makes changes visible to Search; do not treat it as persisting every byte durably under flush/translog semantics. Durability relies on write mechanics, translog, durability settings, replicas, and underlying storage/infrastructure.

Similarly, real-time Get seeing a new document does not prove a snapshot exists. Recovery from accidental deletion or catastrophic failure requires dedicated snapshot/restore design.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Get sees document yet Search does not | Not refreshed yet | Call `_refresh` on lab index; check `refresh_interval` |
| Real-time Get sees new data, Get `realtime=false` sees old | Change not refreshed yet | Refresh then read again |
| Search still returns deleted document | Delete not refreshed yet | Refresh and re-run Search |
| Search misses newly created document | Write succeeded without refresh, or querying wrong index | Check write response, index, routing, and refresh |
| `_count` is lower than write count | Some operations failed or not refreshed yet | Check Bulk item errors, refresh, and IDs |
| `refresh=wait_for` hangs too long | Refresh interval disabled/too long or cluster unhealthy | Check `index.refresh_interval` and shard status |
| `refresh=true` slows ingestion | Forcing refresh too frequently | Drop forced refresh per request; use controlled batches/`wait_for` |
| Get returns `found: false` even though Search finds document | Missing/wrong custom routing on Get or reading wrong index | Compare routing used at index time vs. Get |
| Get returns `found: true` without `_source` | `_source` disabled or excluded by request | Check mapping and source parameters |
| Non-real-time Get misses new document | Searcher not refreshed yet | Refresh and try again |
| Results differ across searches in cluster | Refresh/replica/relocation timing and shard copy selection | Check shard health, refresh, routing, and write timing |
| Using `ids` query still does not see immediately | `ids` is still the Search API | Use Get for ID reads or wait for refresh |

### Short Diagnostic Flow

```mermaid
flowchart TD
    A["Just wrote document"] --> B["GET /index/_doc/id"]
    B --> C{"found = true?"}
    C -->|No| D["Check write response, index, id, routing, permissions"]
    C -->|Yes| E["GET /index/_doc/id?realtime=false"]
    E --> F["Run _search or _count"]
    F --> G{"Does Search see it?"}
    G -->|Yes| H["Readable both by ID and via Search"]
    G -->|No| I["Check refresh_interval"]
    I --> J["Refresh or use refresh=wait_for per use case"]
    J --> K["Run Search again"]
```

This diagnostic sequence targets newly written documents. If real-time Get also misses the document, investigate write failures, routing, index/ID, permissions, and shard status before blaming refresh.

## 11. Notes on Java / Spring Data Elasticsearch Integration

In Java applications, these two operations have distinct semantics:

- Retrieving a document by ID via the Get API: suited for detail pages or reading back an object just written.
- Querying by conditions via the Search API: suited for lists, filters, full-text, sorting, and aggregations; depends on refresh.

When using the Elasticsearch Java API Client or Spring Data Elasticsearch:

1. Identify which repository methods emit ID-based Get requests vs. search queries.
2. Never treat `findById` and `search` as having identical visibility semantics.
3. If a document creation API needs Search to see data immediately, deliberately pick a refresh policy on that write or batch.
4. If you only need to return details of a newly created document, read by ID or return validated data from the write result.
5. With custom routing, pass identical routing on both index and Get calls.
6. Write integration tests covering write → Get → Search before refresh → refresh → Search after refresh.
7. Measure the impact of `refresh=wait_for` or `refresh=true` under load; avoid forcing it on all repository calls just to hide "not visible yet" timing.

Exact method names, annotations, and refresh configuration depend on your Spring Data Elasticsearch and client versions. Verify the API of your deployed version instead of copying configuration from a different major version.

## 12. Self-Check Questions

1. Why can `GET /index/_doc/p01` see a new document while `GET /index/_search` does not yet see it?
2. Does the Get API default `realtime` to true or false?
3. How does `GET /index/_doc/p01?realtime=false` change read behavior?
4. If you use an `ids` query in the Search API, does the request turn into a real-time Get?
5. Which changes does refresh publish to Search? Why is refresh not equivalent to flush?
6. How do `refresh=false`, `refresh=true`, and `refresh=wait_for` differ?
7. If `index.refresh_interval = -1`, why can `refresh=wait_for` block for a long time?
8. After updating a document without refreshing, how can real-time Get and Search return different content?
9. After deleting a document without refreshing, what can Get and Search return?
10. Why should you avoid `refresh=true` after every document in Bulk ingestion?
11. Does `wait_for_active_shards` guarantee Search sees the document right away?
12. If a document was written with custom routing, why must Get pass the same routing?
13. When is using the Get API better than running a Search by ID?
14. Does disabling `_source` prevent the Get API from finding the document?
15. In a Java/Spring Data Elasticsearch application, which checkpoints should you test to catch visibility bugs?

**Suggested answers:**

1. Get is real-time by default; Search sees changes only after refresh.
2. `true`.
3. Disables the real-time read path; results reflect refreshed state.
4. No; `ids` is still a Search API query and depends on refresh.
5. Refresh publishes new segment/searcher state; flush handles Lucene commits and translog lifecycle.
6. `false` does not wait; `true` forces immediate refresh; `wait_for` waits for the next refresh.
7. Because no automatic periodic refresh runs when the interval is disabled; another refresh must trigger it.
8. Real-time Get can return the new content; Search can return the older refreshed version.
9. Real-time Get can report not found; Search can still return the old version until refresh.
10. Because it creates many small segments, increasing CPU/I/O/merge overhead and hurting throughput.
11. No; it checks active shard copies before writing, not refresh visibility.
12. Because routing determines which shard holds the document; omitting it can query the wrong shard.
13. When the exact ID is known and you only need to fetch one document.
14. No; the document can still be found, though source content will not be returned under the disabled configuration.
15. Write, real-time Get, non-real-time Get, Search before refresh, refresh, Search after refresh, and update/delete flows.

## 13. Key Takeaway

**The Get API and Search API answer two different questions.** Get is real-time by default and retrieves documents by ID; Search queries across refreshed structures and is therefore near real-time. Consequently, after a write, Get can see the new version before Search can find it. After updates/deletes, the two APIs can also temporarily observe different states until refresh.

When designing document-operation flows, decide clearly whether your application needs to **read back by ID** or **search by criteria**. Use Get when IDs are known; use Search when Query DSL is needed; use `refresh=wait_for` or `refresh=true` only when business logic genuinely demands immediate Search visibility and the cost has been evaluated. This distinction helps Java/Spring Data Elasticsearch applications deliver accurate read-after-write experiences while preserving cluster throughput and scalability.
