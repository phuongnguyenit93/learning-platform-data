# Query boundaries across a single index, multiple indices, and multiple clusters

## 1. Why must query boundaries be defined?

In the **Distributed Architecture** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, you must distinguish three search scopes supported by Elasticsearch:

1. **Single index** within the current cluster: search documents belonging to one specific index.
2. **Multiple indices** within the same cluster: search simultaneously across a designated set of indices, aliases, or data streams.
3. **Multiple clusters**: **cross-cluster search** (**CCS**) via configured and authorized remote clusters.

The difference is not merely a URL path. Query scope impacts **which documents can be returned**, **how many shards are queried**, **comparability of relevance scores**, **mapping compatibility**, **network cost**, **authorization**, **likelihood of partial results on failure**, and **operations**.

Suppose an e-commerce platform stores:

- `products-2025`: last year's product catalog, in the current cluster.
- `products-2026`: new catalog, in the current cluster.
- `archive:products-2024`: historical catalog on an archive-center cluster, where `archive` is the configured **remote cluster** name.

A user types "noise cancelling headphones under two million." Depending on the API called, the application might return results from one year, both years in the current cluster, or also include remote archive data. For accurate system behavior, define the business scope clearly before optimizing queries.

Lesson objectives:

- Explain differences among **index, alias, data stream, shard, node, cluster, and remote cluster alias**.
- Write correct `_search` paths for all three scopes and interpret `_index` in results.
- Describe distributed search execution flow and additional costs when expanding scope.
- Spot conflicts in mappings, analyzers, relevance scoring, and aggregations across multiple sources.
- Distinguish CCS from replication/data copying and from the Multi Search API (`_msearch`).
- Assess errors, partial results, security, and observability when searching across multiple clusters.

> Examples use the Elasticsearch REST API. Local indices are assumed to exist on the local cluster. CCS examples **only work** once remote cluster connectivity and access privileges are configured. A `_search` command never establishes cross-cluster connections on its own.

## 2. Concepts to distinguish

| Concept | Nature | Role in queries |
| --- | --- | --- |
| **Document** | JSON record with `_id` and `_source` | Unit of data indexed and returned |
| **Index** | Indexing namespace for documents with shared mapping/settings | Common search target in the request path |
| **Primary shard** | Primary partition of an index | Portion of data that queries must access |
| **Replica shard** | Copy of a primary shard | Can serve searches; increases availability |
| **Node** | Elasticsearch process in a cluster | Holds shards and/or receives and coordinates requests |
| **Cluster** | Collection of nodes jointly managing cluster state and indices | Boundary for metadata management and shard allocation |
| **Index alias** | Logical name pointing to one or more indices | Abstracts physical index names and aids cutovers |
| **Data stream** | Logical name for time-series/event data backed by backing indices | Queries across multiple generations of backing indices |
| **Remote cluster alias** | Name of a remote cluster configured on the requesting cluster | `alias:target` prefix used for CCS |

A **multi-shard index** is still **one index**. An alias pointing to two indices does not turn them into a single physical index. A **remote cluster alias** is not an **index alias**: the colon in `archive:products-2024` marks a cluster boundary.

### 2.1. Illustrating the three boundaries

```mermaid
flowchart TB
  App["Search application"] --> Coordinator["Coordinating node of current cluster"]
  subgraph Local["Current cluster"]
    Coordinator --> L1["Index: products-2025"]
    Coordinator --> L2["Index: products-2026"]
    L1 --> S1["Primary/replica shards"]
    L2 --> S2["Primary/replica shards"]
  end
  Coordinator -->|"CCS: archive:products-2024"| Remote["Remote cluster: archive"]
  subgraph Archive["Archive cluster"]
    Remote --> A1["Index: products-2024"]
    A1 --> S3["Shards of remote index"]
  end
```

Simplified diagram: a coordinating node can dispatch searches to local shards or coordinate with remote clusters. Exact forwarding depends on CCS connection mode and execution optimizations; the key point is that **multi-cluster scope adds network and administrative boundaries**.

## 3. Single-index search: the smallest, most controllable boundary

Suppose index `products-2026` has a consistent mapping:

```http
PUT /products-2026
{
  "mappings": {
    "properties": {
      "name":       { "type": "text" },
      "category":   { "type": "keyword" },
      "price":      { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
```

Sample document:

```http
PUT /products-2026/_doc/101?refresh=wait_for
{
  "name": "Noise cancelling Bluetooth headphones",
  "category": "audio",
  "price": 1490000,
  "created_at": "2026-11-01"
}
```

Full-text search inside **one** index:

```http
GET /products-2026/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "noise cancelling headphones" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
```

This request only considers documents in `products-2026`, even if the cluster holds hundreds of other indices. The query may still span multiple shards if the index is sharded; **one index does not mean one node or one shard**.

### 3.1. Shard-level query flow

Elasticsearch typically executes distributed search across two logical phases:

1. **Query phase:** the coordinating node routes the request to eligible shard copies (usually one per primary/replica group). Shards find top hits and return metadata and scores to the coordinator.
2. **Fetch phase:** the coordinator picks the global top hits, requests the needed document contents from the relevant shards, and assembles one response.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Coordinating node
    participant S0 as Shard 0
    participant S1 as Shard 1
    C->>N: GET /products-2026/_search
    N->>S0: Query phase
    N->>S1: Query phase
    S0-->>N: Top hits + score
    S1-->>N: Top hits + score
    N->>S0: Fetch selected documents
    N->>S1: Fetch selected documents
    S0-->>N: _source
    S1-->>N: _source
    N-->>C: Hits + aggregations + metadata
```

The diagram helps visualize work distribution, though not every query or optimization produces this exact message sequence. Aggregations also perform local collection and coordinator-level merging.

### 3.2. When should you search only one index?

This is the natural choice when one index represents the exact dataset a user wants to query, such as the active catalog, a dedicated event lookup table, or one application's documents.

Advantages include tight control over scope, mappings, analyzers, filters, and access privileges; fewer shards normally need coordination than multi-index queries. Still, even a single index can be huge, hold many shards, or run heavy vector/aggregation queries: **a narrow boundary alone does not guarantee low latency**.

## 4. Multi-index search within the same cluster

When data is split by year, document type, index lifecycle, or deployment needs, a single search may need to touch multiple indices in the same cluster.

Three common targeting styles:

```http
GET /products-2025,products-2026/_search
```

```http
GET /products-*/_search
```

```http
GET /products-read/_search
```

The first two use an **index list** and a **wildcard**. The third assumes `products-read` is an **index alias** configured by administrators to point to one or more indices.

### 4.1. One Query DSL applied across multiple indices

```http
GET /products-2025,products-2026/_search
{
  "size": 20,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "noise cancelling headphones" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "price": "asc" }
  ]
}
```

At the API level, this remains **a single search request** with one Query DSL body. Elasticsearch resolves the target indices and shards, runs the query, and merges hits and aggregations. `size: 20` limits the final combined results for the request, **not 20 results per index**.

Each hit includes `_index` to identify its source:

```json
{
  "hits": {
    "hits": [
      {
        "_index": "products-2026",
        "_id": "101",
        "_score": 1.72,
        "_source": {
          "name": "Noise cancelling Bluetooth headphones",
          "category": "audio",
          "price": 1490000
        }
      }
    ]
  }
}
```

This is an abbreviated illustration; actual `_score` and hit order depend on data, analyzers, shards, and version.

If two indices both contain a document with `_id = 101`, they remain **two distinct documents**. For stable identification across multiple indices, applications should track at least the **(`_index`, `_id`) pair**, plus cluster context under CCS.

### 4.2. How do wildcards, aliases, and data streams differ?

| Target selector | Example | Characteristics and risks |
| --- | --- | --- |
| Explicit index list | `products-2025,products-2026` | Explicit scope; app must update when new indices are added |
| Wildcard | `products-*` | Matches indices by name pattern; may inadvertently include unintended indices |
| Index alias | `products-read` | Cluster-managed logical name; can point to multiple indices and define alias filters/routing |
| Data stream | `logs-app` | Queried by stream name while data lives in backing indices; suited for time-stamped events |
| Remote cluster target | `archive:products-*` | Extends scope to another cluster; meaningful only when remote alias is configured |

**Aliases are not a security boundary.** An alias filter does not replace index permissions or document-level security when restricting data access is required.

Inspect alias definitions and resolved indices:

```http
GET /_alias/products-read
GET /_resolve/index/products-*
```

`_resolve/index` reveals which indices, aliases, and data streams match a target expression. A wildcard query does not necessarily include hidden indices; behavior depends on wildcard expansion options and index states.

### 4.3. Searching a multi-index alias is still one search

Suppose an administrator maintains the `products-read` alias:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products-2025",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-2026",
        "alias": "products-read"
      }
    }
  ]
}
```

Then `GET /products-read/_search` searches both indices. During index generation rollovers, an alias keeps the query surface stable for the application while operations swap underlying physical indices.

**Do not confuse a read alias with a write alias.** When an alias points to multiple indices, writes require a designated write index (or another write pattern); never assume Elasticsearch automatically distributes writes across every index behind an alias.

### 4.4. When should you search multiple indices?

- Data is partitioned by time (such as daily/monthly logs or annual product catalogs).
- The application needs to search multiple source types sharing compatible query field semantics.
- Both old and new index versions must remain searchable during data migrations.
- You want a unified search surface via an alias or data stream.

If all documents share the same structure and lifecycle, splitting them into hundreds of tiny indices just to "distribute" data can bloat metadata, shards, and coordination work. Base index layout on real data and load.

## 5. Technical boundaries when searching multiple indices

### 5.1. Mappings must be compatible with operations

Suppose `products-2025.price` is `long`, while `products-2026.price` is `keyword`. `range`, `sort`, or `avg` queries on `price` may fail or behave inconsistently across those indices.

Conversely, if one index **lacks** the `name` field, a `match` query on `name` generally yields no hits from that index; in aggregations, documents missing the field are skipped or handled via a `missing` parameter if provided.

Check field capabilities across indices:

```http
GET /products-2025,products-2026/_field_caps?fields=name,category,price,created_at
```

`_field_caps` reports field types and capabilities such as searchability and aggregatability across indices. Use it to detect schema conflicts before deploying combined queries.

| Field | Desired consistent mapping | Reason |
| --- | --- | --- |
| `name` | `text` with intentional analyzer policy | Equivalent full-text search semantics |
| `category` | `keyword` | `term`/`terms aggregation` requires consistent exact matching |
| `price` | Compatible numeric type and same currency unit | `range`, `sort`, `avg` remain meaningful |
| `created_at` | `date` with timezone convention | Consistent sorting, time filtering, and histograms |
| `embedding` | Compatible vector model/dimensions | Vector retrieval requires a consistent embedding space |

If indices use different analyzers, the same string "headphones" can produce different tokens, directly affecting matched documents and relevance scores. Standardize text analysis when merging sources into a single search experience.

### 5.2. One result list does not imply identical absolute relevance scales

For full-text search, Elasticsearch typically computes `_score` using BM25 or the configured similarity. Scores are influenced by term frequencies, field lengths, shard statistics, and text analysis.

When searching across multiple indices:

- An index with a short corpus and one with a long corpus have very different term distributions.
- Two indices may use different mappings, analyzers, or similarities.
- Scores from different shards are not inherently a universal probability or business scale.

Test ranking with query sets and relevance judgments; apply boosts, filters, data normalization, rank fusion, or other ranking strategies as appropriate. **Never add or compare `_score` values across independent queries as if they were probabilities.**

### 5.3. Multi-index aggregations combine across matching documents

```http
GET /products-2025,products-2026/_search
{
  "size": 0,
  "query": {
    "term": { "category": "audio" }
  },
  "aggs": {
    "avg_price": {
      "avg": { "field": "price" }
    },
    "by_year": {
      "terms": {
        "field": "_index",
        "size": 10
      }
    }
  }
}
```

`avg_price` computes the average across matching documents in both indices. If each index uses a different currency, exchange rate, or data rule, the arithmetic can succeed while being **meaningless from a business standpoint**.

`by_year` in the example groups by `_index` name rather than reading a `year` field. Index names are not standardized temporal data; if the application needs annual breakdowns, index an explicit date or year field consistently.

Distributed aggregations merge local shard results. Certain aggregations—especially `terms` with bounded bucket sizes—can exhibit counting approximations and warrant tuning and careful validation when exact statistics are needed.

### 5.4. Expanding scope increases fan-out

Suppose each index has 5 primary shards and uses one copy per shard during search:

| Scope | Selected indices | Shard groups evaluated, per example |
| --- | ---: | ---: |
| Single index | 1 | 5 |
| Five indices | 5 | 25 |
| Twenty indices | 20 | 100 |

Illustrative table: the actual number of queried shards can shrink due to routing, shard selection optimizations, pruning, or related settings; replicas offer copy choices for serving queries rather than doubling the logical shard groups searched.

More shards increase coordination, connection, CPU, memory, and merge overhead. Even a `size: 10` query may still process many candidates across shards to pick the final 10 results.

## 6. Searching across clusters with Cross-Cluster Search

When indices reside in **independent clusters**, standard multi-index paths **do not cross cluster boundaries**. You must configure a **remote cluster** on the receiving cluster and prefix targets with its remote alias.

Suppose the current cluster is connected to a remote cluster named `archive`:

```http
GET /archive:products-2024/_search
{
  "query": {
    "match": {
      "name": "headphones"
    }
  }
}
```

The `:` in `archive:products-2024` separates:

- `archive`: the remote cluster name **in the current cluster's configuration**.
- `products-2024`: the index on the remote cluster.

This remains a `_search` call supporting standard Query DSL, within feature and version compatibility limits across clusters.

### 6.1. Combining local and remote data

```http
GET /products-2026,archive:products-2024/_search
{
  "size": 10,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "noise cancelling headphones" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" }
  ]
}
```

This request searches local `products-2026` and `products-2024` on `archive`. When multiple remote clusters are configured, target lists can include multiple prefixes:

```http
GET /products-2026,archive:products-2024,region-west:products-2026/_search
```

This is useful when organizations operate data across **regions, departments, environments**, or independent historical archive clusters.

### 6.2. Prerequisites before CCS works

1. The requesting cluster is configured to recognize the remote alias, e.g., `archive`.
2. Endpoints between clusters have network connectivity and an appropriate remote connection mode (such as **sniff** or **proxy**, depending on architecture).
3. Inter-cluster security is configured properly for your version: authentication, TLS, certificates/API keys or trust model, and data authorization.
4. Cluster versions and features are compatible per Elasticsearch requirements.
5. Target indices exist and the caller/application holds required privileges.

Never open transport ports indiscriminately or disable remote cluster security. Connection mechanics and permission details vary by Elasticsearch deployment architecture; follow operational documentation for your version.

Inspect remote cluster status from the local cluster:

```http
GET /_remote/info
```

The response displays configuration and connection status for registered remote clusters. If `archive` is missing, misspelled, or disconnected, `archive:...` queries cannot execute as expected. Having a registered remote alias **does not guarantee** every remote index is readable: permissions and shard health still apply.

### 6.3. How is a CCS request coordinated?

At a high level:

```mermaid
sequenceDiagram
    participant App as Search client
    participant Local as Local coordinating node
    participant LS as Local shard
    participant Remote as Remote cluster
    participant RS as Remote shard
    App->>Local: GET /products-2026,archive:products-2024/_search
    Local->>LS: Query local shards
    Local->>Remote: Send remote query portion
    Remote->>RS: Execute on remote shards
    RS-->>Remote: Per-shard results
    Remote-->>Local: Remote results
    LS-->>Local: Local results
    Local-->>App: Merged hits, aggregations, cluster status
```

Exact network round trips and coordination optimizations depend on CCS configuration, query type, and version. The flow highlights why cross-cluster queries add **network latency and independent failure points** compared to local multi-index search.

### 6.4. Identifying the source cluster in results

In CCS, remote hits can display `_index` prefixed with the remote cluster name, such as `archive:products-2024`, whereas local hits carry the local index name. Check real responses on your version and preserve cluster provenance when mapping to application objects.

An application merging multiple clusters should never treat `_id` alone as a global primary key. A safe business identifier needs **cluster/source + index + document ID** or an application-managed normalized ID.

## 7. Partial results and failure states at cluster boundaries

Common CCS failure modes:

- Remote cluster disconnects, becomes unreachable on the network, or times out.
- Remote cluster is alive, yet the index is missing or access is denied.
- Shards fail due to query errors, mapping conflicts, or node/resource issues.
- The cluster returns only partial data because a remote is unavailable and configuration permits skipping it.

When CCS succeeds or handles a skipped remote, the search response may contain `_clusters` metadata reporting participating, successful, skipped, or failed clusters, alongside `_shards` for shard status. Illustrative example:

```json
{
  "_clusters": {
    "total": 2,
    "successful": 1,
    "skipped": 1,
    "running": 0,
    "partial": 0,
    "failed": 0
  },
  "_shards": {
    "total": 5,
    "successful": 5,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "hits": []
  }
}
```

This is only a simplified response model, not a guaranteed lab output. Detailed metadata and status fields can vary across versions and CCS modes.

**Practical rule:** HTTP success and non-empty `hits` are **not enough** to conclude every target cluster participated. Applications must distinguish:

- **Full success:** all required sources responded validly.
- **Partial success:** data from some sources may be missing while UX permits continuing; display an appropriate status/warning if user decisions depend on completeness.
- **Failure:** a required remote is unavailable, authorization failed, or the query could not run.

### 7.1. The `skip_unavailable` policy

Remote cluster settings include `skip_unavailable` to control behavior when a **remote cluster is unreachable**. When skipping is permitted, a query can continue across available clusters; when disallowed, a remote outage fails the entire CCS request.

Do not rely on **default values** of this setting without verifying your running version and configuration. For statistics, auditing, or financial reporting, silently skipping a source can yield severely misleading totals even without an HTTP error. For non-critical recommendation widgets, returning local results with a notice about missing remote data may be acceptable.

### 7.2. Shard-level failure metadata matters too

Even within one cluster, if policy allows **partial search results**, a response may return hits despite failed shards. Check `_shards.failed`, `failures` details (if present), CCS cluster status, and failure-control flags instead of checking `hits.hits` alone.

When a cluster or shard drops out, retries should not simply "resend immediately": apply timeouts, backoff, retry caps, and avoid hammering recovering nodes.

## 8. How does Cross-Cluster Search differ from Cross-Cluster Replication?

Two concepts often confused because both say "cross-cluster":

| Aspect | Cross-Cluster Search (CCS) | Cross-Cluster Replication (CCR) |
| --- | --- | --- |
| Purpose | Query data residing on remote clusters | Replicate indices from a leader cluster to a follower cluster |
| Data | Reads from clusters holding data at query time | Maintains a local follower copy via replication |
| Read dependency | Depends on network link and target remote health | Querying a local follower needs no live link to leader at read time once data is replicated |
| Latency | Adds cross-cluster round trips, fan-out, and WAN latency | Incurs replication lag and duplicate storage cost |
| Use cases | Federated search across regions, domain clusters, and archives | Local low-latency reads near users, DR plans, inter-cluster copies |
| Transactionality | Does not create cross-cluster transactions | Does not turn two clusters into a synchronous transactional database |

CCR has specific version, privilege, license/feature, and deployment requirements. CCS and CCR can be combined in large architectures, provided you clarify **where authoritative data lives, where replicas live, and who handles replication lag**.

Another option is **reindexing/ingesting data into a central search cluster** and searching locally across multiple indices. This cuts read-time network dependencies at the cost of sync pipeline overhead, duplicate storage, and update lag.

## 9. Comparing the three scopes with a unified example

Suppose there are three data stores:

| Source | Location | Elasticsearch target | Expected data |
| --- | --- | --- | --- |
| Current catalog | Local cluster | `products-2026` | New products |
| Recent history | Local cluster | `products-2025` | Last year's products |
| Archive | Remote cluster `archive` | `products-2024` | Older products |

For the same keyword "headphones", the three query scopes look like:

**A. Single index**

```http
GET /products-2026/_search
{
  "query": { "match": { "name": "headphones" } },
  "size": 10
}
```

Searches only `products-2026` in the current cluster.

**B. Multiple indices, single cluster**

```http
GET /products-2025,products-2026/_search
{
  "query": { "match": { "name": "headphones" } },
  "size": 10
}
```

Searches both local indices and merges hits into one search response.

**C. Multiple clusters**

```http
GET /products-2025,products-2026,archive:products-2024/_search
{
  "query": { "match": { "name": "headphones" } },
  "size": 10
}
```

Searches two local indices and one index on a remote cluster. Requires extra attention to connectivity, permissions, schema compatibility, and missing remote data handling.

**These three calls will not necessarily return the same hit counts, totals, or top 10.** Expanding scope changes candidate documents, relevance statistics, and aggregation totals. If you only need exact match counts without top hits, pick APIs and settings suited to that requirement; when using `_search`, `track_total_hits` provides exact counts at additional cost.

## 10. Difference between multi-index search and the Multi Search API

Two easily confused concepts:

| Invocation | Example | Logical queries | Response |
| --- | --- | --- | --- |
| Search across multiple indices | `GET /a,b/_search` | One Query DSL running across two targets | Single `hits` / `aggregations` object |
| Multi Search API | `POST /_msearch` | Multiple independent search bodies in NDJSON | `responses[]` array, one element per search |
| CCS | `GET /a,remote:b/_search` | One Query DSL targeting multiple clusters | Merged search results and cross-cluster metadata |

An `_msearch` call can bundle multiple queries targeting the same index or different indices. Depending on version and privileges, sub-searches can also specify remote targets. However, **`msearch` does not inherently mean multi-cluster search**.

Example of a Multi Search returning two independent results:

```http
POST /_msearch
{"index":"products-2026"}
{"query":{"match":{"name":"headphones"}},"size":5}
{"index":"products-2025"}
{"query":{"term":{"category":"audio"}},"size":0,"aggs":{"by_category":{"terms":{"field":"category"}}}}
```

This payload is **NDJSON**, not a standard JSON object: each line is an object, alternating header/body pairs, ending with a trailing newline. The response contains `responses[0]` and `responses[1]`. In contrast, `GET /products-2025,products-2026/_search` returns a single combined hit list, which may require cross-source relevance normalization.

## 11. How do performance and consistency change across boundaries?

### 11.1. Latency and resources

| Factor | Single index | Multiple local indices | Multiple clusters |
| --- | --- | --- | --- |
| Shard fan-out | Per shards of one index | Grows across selected indices | Includes both local and remote shards |
| Coordination overhead | Within cluster | Merges across many shards/indices | Adds cross-cluster coordination and network |
| Schema mismatch impact | Usually uniform within one index | Must verify across indices | Must verify across clusters |
| Network latency | Mostly intra-cluster | Mostly intra-cluster | Adds inter-cluster WAN/LAN links |
| Failure sources | Node/shard/index | Multiple indices/shards | Also remote cluster and link outages |
| Security administration | Local index privileges | Multi-index privileges | Local + remote privileges, connectivity, and trust |

You cannot conclude CCS is **always slower** than every local query: total latency still depends on shard count, data size, load, caches, topology, and indexing design. However, CCS introduces **more components to measure** and additional network/remote failure modes.

### 11.2. Notes on pagination and top hits

Deep `from + size` pagination forces shards and the coordinator to buffer many candidates; under large fan-out, costs escalate sharply. For deep traversal, investigate `search_after` and Point in Time (PIT) **within version/API support limits**, alongside stable sort keys and tests under concurrent document updates.

For multi-cluster queries, verify PIT/CCS compatibility and client support before adopting; do not assume every single-index pagination technique behaves identically under CCS.

### 11.3. No single transactional snapshot across all indices/clusters

Searches read **near real-time** refreshed state per shard. Combining multiple sources in one search request **does not turn the system into an ACID transaction across indices or clusters**. A product updated on cluster A but not yet synced to cluster B can produce divergent results.

For reports requiring point-in-time accuracy, clearly define data cutoff times, replication lag, versioning, ingest protocols, and source-of-truth reconciliation before driving business decisions.

### 11.4. Set timeouts and bound work

Where appropriate, configure search `timeout`, cap `size`, narrow targets using well-designed wildcards/aliases, prune shards with routing when suitable, and cap concurrency. Use `profile` in test queries to diagnose bottlenecks; profiling adds overhead and should not be left enabled on all production traffic.

A well-targeted filter and concise aggregation often yield larger gains than adding nodes when the root bottleneck is query design.

## 12. Security and data boundaries

Query scope defines the data boundary an identity can access. As you expand from one index to multiple indices or clusters:

- **Access privileges:** accounts/roles must be granted permissions on each queried index, data stream, or remote source. Never grant broad `*` wildcards beyond real needs.
- **Inter-cluster links:** configure trust, authentication, and TLS per your version's supported model; protect keys and certificates. Never embed credentials in examples, logs, or URLs.
- **Data residency:** CCS can transmit query criteria and results across regional or organizational boundaries; evaluate residency rules, auditing, and sensitive-data restrictions.
- **Alias filters:** helpful for organizing views, but never a substitute for security access control.
- **Data completeness:** if a remote cluster was skipped, dashboards and counters must never present partial totals as global system counts.

When applications display merged hits from multiple clusters managed by different teams, surface the source explicitly whenever users need traceability, auditing, or follow-up actions on a document.

## 13. Inspection APIs and diagnostic workflow

| API | When to use | Question it helps answer |
| --- | --- | --- |
| `GET /_resolve/index/products-*` | Before searching via wildcard or alias | Which exact indices does the target expression resolve to? |
| `GET /_alias/products-read` | Inspecting an alias | Which indices does the alias point to? |
| `GET /products-2025,products-2026/_field_caps?fields=name,price` | Before multi-index search/aggregations | Are field types and capabilities consistent? |
| `GET /_cat/indices/products-*?v` | Inspecting local indices | Which indices currently exist? |
| `GET /_cat/shards/products-*?v` | Investigating fan-out and allocation | Which shards/nodes hold the data? |
| `GET /_remote/info` | Before using CCS | Which remote aliases are configured and what is their status? |
| `GET /_cluster/health?pretty` | When queries are slow or shards fail | Does the local cluster have allocation issues? |
| `GET /products-2026/_search?profile=true` | Diagnosing slow queries in a lab | Which query parts consume time on shards? |

**Recommended diagnostic workflow:**

1. **Verify targets:** are index/alias/remote alias names correct? Is a wildcard over- or under-matching?
2. **Verify privileges:** does the identity have read access to every target source?
3. **Check mappings:** use `_field_caps`, checking analyzers and number/date formats.
4. **Check cluster/shards:** inspect health, node states, and failed/unassigned shards; for CCS, check `_remote/info` and `_clusters` metadata.
5. **Measure timing:** benchmark the same query body across one index, multiple local indices, and CCS; record shard counts, latency, result sizes, and error rates.
6. **Verify completeness:** compare output against true business scope; check if any source was skipped or delayed by replication lag.

Never benchmark by comparing three requests that differ in query clauses, filters, datasets, or result sizes without controlling for those variables.

## 14. Common design decisions

### Scenario A: searching active products on one cluster

**Requirement:** Users see only active catalog items; transactional truth lives in a relational database while Elasticsearch serves search.

**Proposal:** Maintain an alias like `products-live` pointing to the active index; the app calls `GET /products-live/_search`. During index swaps, update the alias via deployment automation. Critical price/stock values must be revalidated against the transactional source before order checkout.

**Why:** Provides a stable search surface and clear scope without hardcoding index generations in application code.

### Scenario B: querying multi-day logs

**Requirement:** Search application logs across time spanning multiple backing indices.

**Proposal:** Use a data stream or time-based index strategy, always filtering appropriately on `@timestamp`; avoid wildcards matching every historical index when users only query the last 24 hours.

**Why:** Cuts evaluated shards when shard/time pruning applies, and keeps data scope transparent.

### Scenario C: multiple regions running independent clusters

**Requirement:** An admin console provides a unified view across regional clusters.

**Proposal:** Consider CCS with configured remote clusters and dedicated roles, define which clusters are mandatory, and display missing-source indicators if applicable. Measure network latency, schema conflicts, and behavior when one region disconnects.

**Why:** CCS enables read-time federation without copying all data into one place. If WAN latency or offline availability is unacceptable, evaluate replication or centralized ingestion instead.

### Scenario D: two products share `_id` across two indices

**Requirement:** Search results include links to open product details.

**Proposal:** Store source provenance alongside the ID when building detail routes. Across multiple clusters, include cluster/source or use globally unique normalized business IDs.

**Why:** `_id` only identifies documents within one index; merged search results easily encounter colliding IDs.

## 15. Hands-on exercises and review questions

### Exercise 1 — Choosing scope

There are three local indices `products-2024`, `products-2025`, `products-2026` and a remote cluster `archive` containing `products-2023`.

Write the `_search` paths for each requirement:

1. Search only the current catalog.
2. Search across all three years in the current cluster.
3. Search the current index plus 2023 on the archive cluster.
4. Search a configured alias `products-read` pointing to the three local indices.

**Hint:** use the explicit index name, comma-separated list or wildcard, `archive:` prefix, and alias name respectively. Explain which clusters must be reachable in each case.

### Exercise 2 — Detecting mapping risks

Index `products-2025` maps `price` as `long` and `category` as `keyword`; index `products-2026` maps `price` as `keyword` and `category` as `text`.

Answer:

- What risk arises when running a `range` query on `price` across both indices?
- Can `terms aggregation` on `category` run identically across both?
- Which API checks field capabilities before deployment?
- How should mappings/analyzers be standardized if both indices feed a unified UI?

### Exercise 3 — CCS result completeness

An application sends:

```http
GET /products-2026,archive:products-2024/_search
{
  "size": 10,
  "query": { "match_all": {} }
}
```

Suppose remote cluster `archive` is temporarily unreachable and current policy permits skipping it.

- Does a successful HTTP response prove data from both clusters is complete?
- Which response fields report cross-cluster execution status?
- How should a UI displaying total system product counts behave when a source is missing?
- If `archive` is mandatory, how should error-handling rules change?

### Exercise 4 — Performance evaluation

In a suitable test environment, run the same Query DSL against one index, two local indices, and a scope including a remote cluster. Record:

| Test | Target indices | Executed shards | Duration | Failed shards/clusters | Conclusion |
| --- | ---: | ---: | ---: | --- | --- |
| Single index | … | … | … | … | … |
| Two local indices | … | … | … | … | … |
| CCS | … | … | … | … | … |

Use actual measured numbers. If no remote cluster is available, do not spin up a new cluster just for the theory section; note the prerequisites needed to benchmark CCS.

### Review questions

1. Is searching an index split into 10 shards searching one index or ten indices? Why?
2. How does `GET /a,b/_search` differ from `POST /_msearch` in logical result structure?
3. How do an index alias and a remote cluster alias differ?
4. When searching multiple indices with differing mappings, what does `_field_caps` reveal?
5. Why can `_score` and aggregations be hard to compare when data spans multiple sources?
6. Why is an index's replica not equivalent to an independent remote cluster?
7. Does CCS automatically replicate data from remote to local?
8. How do you detect "partial success" when a remote cluster is unavailable?

**Key takeaway:** `_search` boundaries are governed by **request path targets and cluster configuration**. Single-index, multi-index local, and multi-cluster searches all support Query DSL, yet differ in where data is read, shard coordination, result reliability, schema constraints, performance, and security. Choose the boundary from data requirements first, then tune queries and resources.
