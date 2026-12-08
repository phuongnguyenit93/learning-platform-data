# Degrading Search Functionality During Cluster Incidents

A search system can continue serving users when a node, a shard copy, or a remote cluster encounters an outage, although results may become incomplete or latency may rise. Designing **graceful degradation** enables the service to keep safe capabilities running, clearly communicate data limitations, and prevent retries or heavy queries from amplifying the outage.

This lesson belongs to the **Cross-Cluster Availability** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content progresses from green/yellow/red health states, shard availability, and partial search results to timeouts, application circuit breakers, cache fallbacks, Cross-Cluster Search (CCS), optional/required remote cluster settings, and per-cluster status verification.

The guiding principle throughout is: **distinguish empty results from incomplete results; distinguish stale data from live data; skip only data sources explicitly designated as optional; preserve access permissions and business rules across every fallback mode**.

## 1. Graceful degradation in search

Graceful degradation is how a service continues delivering partial value when a dependency can no longer fulfill requests completely. With Elasticsearch, failures may be scoped to a replica, a primary shard, a node, an entire cluster, or a remote cluster in cross-cluster queries.

For example, a product search page might offer features such as:

- Searching products by keywords.
- Filtering by brand, price, and inventory.
- Displaying total hit counts and facets.
- Sorting by relevance, price, or recency.
- Autocomplete suggestions.
- Combining current product data with archive data on a remote cluster.

When a cluster loses a replica, search can still run completely on active primary shards, though fault tolerance drops. When a primary shard has no active copy, data in that shard may become unreachable. When a remote cluster disconnects, CCS can skip that source if configured as optional. When Elasticsearch becomes completely unreachable, the application must serve an appropriate cache or return an unavailable status.

Not all features should be disabled at once. Identify which parts can degrade, which must stay exact, and which must refuse service if data is missing.

### 1.1. Goals of degraded mode

A solid design targets four goals:

1. Keep endpoints responding within reasonable deadlines.
2. Preserve accuracy and access controls for returned data.
3. Explicitly indicate whether results are complete, partial, or served from cache.
4. Cap generated load so the system has headroom to recover.

Graceful degradation does not mean always returning HTTP 200. If missing data could lead to bad decisions, returning an explicit error is the safer option.

### 1.2. Distinguishing result states

| Application state | Meaning | Example |
| --- | --- | --- |
| Complete | All required sources and relevant shards completed | Search without timeouts or shard failures |
| Partial | Some shards or optional sources did not contribute data | CCS skipped a remote cluster |
| Stale | Results served from cache or a replica with known lag | Popular results cache updated 3 minutes ago |
| Unavailable | Cannot produce reliable results | Required primary shard missing with no fallback |
| Empty | Search completed with zero matching documents | 0 hits, no errors or skipped sources |

Never collapse Empty, Partial, and Unavailable into the same empty response. If the UI shows "No results found" when Elasticsearch actually errored out, users may misinterpret the data.

## 2. Understanding cluster health before degrading features

Elasticsearch reports cluster health using three main states:

| State | Shard meaning | Typical impact |
| --- | --- | --- |
| Green | All primary and replica shards are allocated | Configured shard copy count is met |
| Yellow | All primary shards are allocated; some replicas are unassigned | Search can still access data; redundancy is reduced and load may concentrate |
| Red | At least one primary shard is unassigned | Data in that shard is unavailable; searches on affected indices may fail or return partial results |

An index's health is determined by its worst-performing shard. Global cluster health is governed by the worst index. Consequently, a red cluster does not automatically mean no index can be searched; inspect the health of the specific indices a request actually queries.

### 2.1. Yellow does not mean search is broken

When a cluster is yellow, primary shards remain active. Searches can continue using primary copies. However:

- A replica copy is missing for failover or search distribution.
- Load may concentrate onto fewer nodes.
- A subsequent node failure could make primary shards unavailable.
- Certain administrative or lifecycle tasks may pause until health recovers.

Do not automatically turn off search merely because the cluster is yellow. Shed non-essential load if needed, alert operators, and prioritize replica recovery.

### 2.2. Red indicates unready primary shards

When a primary shard is unassigned, data in that shard has no active copy to serve requests. Searches hitting the affected index may:

- Return partial results if partial results are permitted.
- Return an error if the request requires all-or-nothing.
- Return no results if all required shards are unavailable.

Other indices can still be fully searchable if their shards are active. Therefore, check index-level health before declaring a full search service outage.

### 2.3. Inspecting cluster and index health

~~~http
GET /_cluster/health?filter_path=status,active_shards,unassigned_shards,unassigned_primary_shards
~~~

Inspect a specific index:
~~~http
GET /_cluster/health/catalog-products?level=shards
~~~

Inspect shard allocation:
~~~http
GET /_cat/shards/catalog-products?v=true&h=index,shard,prirep,state,node,unassigned.reason&s=state
~~~

If shards are unassigned, use allocation explain to find why:
~~~http
POST /_cluster/allocation/explain
Content-Type: application/json

{
  "index": "catalog-products",
  "shard": 0,
  "primary": true
}
~~~

Never force-allocate a stale shard or delete shard data just to turn health green before determining which copy holds valid data.

## 3. Shard availability and search routing

Each primary shard may have one or more replica copies. Search requests can route to any eligible shard copy, not strictly the primary.

Elasticsearch defaults to **adaptive replica selection** to choose nodes based on signals such as:

- Prior response times between the coordinating node and target node.
- How long that node took to process earlier searches.
- Search thread pool queue depth on the node.
- Shard allocation awareness and eligible copies.

This mechanism avoids sending searches to overloaded nodes when healthier replicas exist.

### 3.1. When a node disconnects

If a node hosting a shard copy fails:

1. The cluster detects the node leaving.
2. If an active shard copy remains, Elasticsearch can continue serving data from that copy.
3. A remaining replica can be promoted to primary if needed.
4. The cluster attempts to restore redundancy by allocating a new replica.
5. Search routing targets remaining active shard copies.

During state transitions, requests may see elevated latency or transient errors. Applications should enforce deadlines and bounded retries for eligible errors.

### 3.2. No available shard copies

If neither a primary nor an active replica remains for a searched shard, data in that shard cannot be queried at that moment. Replicas are not independent backups; if all copies are lost or corrupted, restore procedures from snapshots or another data source are required.

### 3.3. Search routing and preferences

By default, Elasticsearch picks among eligible shard copies. You can use `preference` to constrain or stabilize shard selection in specific use cases:

~~~http
GET /catalog-products/_search?preference=_local
~~~

The **_local** value prefers shard copies on the receiving node and can fall back to other nodes if no local copy exists. Custom preferences help repeated requests hit the same shard copies for cache locality, though shard relocations or failures can alter routing.

Never use `preference` to pin requests to an unhealthy node or as a substitute for failover mechanisms.

## 4. Partial search results and data contracts

The Search API allows partial results by default when shard failures or shard request timeouts occur. The query parameter **allow_partial_search_results** controls per-request behavior. The current default is **true**; a cluster default can be set via **search.default_allow_partial_results**.

### 4.1. Allowing partial results

~~~http
GET /catalog-products/_search?allow_partial_search_results=true
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

On shard failures, the response can contain hits from succeeded shards plus metadata describing failed shards. This suits products that tolerate incomplete results, such as non-critical exploratory search.

### 4.2. Requiring complete results

~~~http
GET /catalog-products/_search?allow_partial_search_results=false
Content-Type: application/json

{
  "query": {
    "term": {
      "sku": "SKU-1001"
    }
  }
}
~~~

If a shard failure occurs, the request errors out rather than returning partial results. Use strict mode when completeness is mandatory, such as inventory lookups for transactions or reconciliation reports.

Choose the mode per business contract. Do not enable partial results on every API solely to reduce HTTP 5xx counts.

### 4.3. Reading metadata in responses

A search response includes fields that must be checked:
~~~json
{
  "took": 38,
  "timed_out": false,
  "_shards": {
    "total": 8,
    "successful": 7,
    "skipped": 0,
    "failed": 1,
    "failures": [
      {
        "shard": 3,
        "index": "catalog-products",
        "reason": {
          "type": "no_shard_available_action_exception",
          "reason": "No shard available"
        }
      }
    ]
  },
  "hits": {
    "total": {
      "value": 120,
      "relation": "eq"
    },
    "hits": []
  }
}
~~~

Applications must inspect at least:

- **timed_out**: whether any shard exceeded the search timeout.
- **_shards.failed**: count of shards that failed to return results.
- **_shards.failures**: detailed shard errors.
- **_shards.successful**: count of completed shards.
- **hits.total.relation**: **eq** is an exact count; **gte** is a lower bound.
- **terminated_early**: whether the query stopped early due to **terminate_after**.

**_shards.skipped** often reflects shards legitimately skipped during the can-match prefilter; do not automatically treat every skipped shard as an error.

### 4.4. HTTP 200 does not prove complete results

When **allow_partial_search_results=true**, Elasticsearch can return HTTP 200 alongside **timed_out=true** or **_shards.failed > 0**. Applications must evaluate metadata and data contracts before labeling a response as complete.

If an application checks only HTTP status, users may receive missing results with no warning.

### 4.5. Distinguishing exact counts from bounded counts

**hits.total.relation = gte** can occur when **track_total_hits** sets a threshold or disables exact counting. This does not indicate a shard failure. The UI should interpret this as a minimum count or lack of exact count, rather than displaying it as an exact total.

### 4.6. Early termination

**terminate_after** can stop hit collection early per shard. If a response includes **terminated_early: true**, results were capped as requested. Use this only for existence checks or limit-tolerant use cases; never use it to silently truncate results for features requiring full ranking.

## 5. Timeouts and deadlines when Elasticsearch is slow

By default, search requests do not automatically time out at the search level unless configured. You can pass **timeout** in the Search API to cap query-phase execution per shard.

~~~http
GET /catalog-products/_search
Content-Type: application/json

{
  "timeout": "150ms",
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

This timeout applies individually per shard, starting when the query phase begins on that shard. It is not a total deadline covering networking, queues, fetch phases, coordinator reduction, and application processing. When a shard exceeds the timeout, the response may return **timed_out: true** with incomplete results.

### 5.1. Three timeout layers

| Layer | Example | Goal |
| --- | --- | --- |
| Client/application deadline | 500 ms for the entire API request | Cap user wait time |
| Elasticsearch search timeout | 150 ms in search body | Cap query phase per shard |
| Gateway/proxy timeout | 700 ms | Cap connection and upstream wait time |

Timeouts must have clear ordering and budgets. If a proxy times out before the application, the application may keep processing a request the user already abandoned. If the application deadline is too tight relative to Elasticsearch, many requests get canceled after already consuming cluster resources.

### 5.2. Total deadline in the application

Applications should propagate an overall deadline for search operations and cancel work upon expiration when clients/APIs support it. Elasticsearch's search timeout is an extra safeguard, not a replacement for an overall deadline.

A cluster-level default search timeout can be configured via **search.default_search_timeout** in supported versions. Verify version and setting behavior before applying cluster-wide since it affects every search request lacking an explicit timeout.

### 5.3. Timeout does not mean empty results

If **timed_out=true**, never display "No results found." Tag the state as partial or timed out and apply the appropriate fallback policy. If completeness is mandatory, return a retryable error or indicate temporary service unavailability.

## 6. Shedding search work under cluster load

When a cluster is resource-constrained, shed non-essential work before queues and circuit breakers climb further.

Ways to reduce cost include:

- Capping **size** and returned fields.
- Disabling exact hit counts if the UI does not require them.
- Dropping non-essential aggregations/facets in degraded mode.
- Restricting time ranges and queried index counts.
- Limiting deep pagination.
- Temporarily disabling expensive autocomplete or suggest features.
- Limiting application concurrency.
- Rate-limiting bursty clients or tenants.
- Favoring simpler queries and recent data.

### 6.1. Basic search mode

Example full request with hits and facets:

~~~http
GET /catalog-products/_search
Content-Type: application/json

{
  "size": 24,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand.keyword",
        "size": 20
      }
    }
  }
}
~~~

Degraded mode can drop aggregations, disable exact hit counting, and return a smaller page:

~~~http
GET /catalog-products/_search
Content-Type: application/json

{
  "size": 12,
  "track_total_hits": false,
  "_source": [
    "name",
    "brand",
    "price",
    "thumbnail"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  }
}
~~~

This adjustment is valid when the product contract permits hiding exact counts and facets. Never drop access-control, tenant, or security filters when switching to a lighter mode.

### 6.2. Do not alter semantics silently

If aggregations, counts, or filters affecting results are omitted, reflect that in the response or UI. Never serve facets from stale cache alongside live hits without disclosing the timestamp mismatch.

### 6.3. Prioritizing by query class

Sample policy:

| Query class | Under high load | Rationale |
| --- | --- | --- |
| Exact ID/SKU lookup | Prioritize | Typically low cost and high direct value |
| Basic keyword search | Keep with capped hits | Preserves core functionality |
| Faceted aggregations | Reduce or pause | Can consume heavy CPU/heap |
| Autocomplete | Rate-limit or pause | High traffic, many repetitive requests |
| Long-running reporting | Move to async or defer | Should not compete with interactive search |
| Heavy vector/hybrid search | Reduce candidates or fall back to lexical | Can consume significant resources |

Priority order must reflect your system's SLAs and business value rather than universal rules.

## 7. Application circuit breakers, bulkheads, and retries

When Elasticsearch slows down or returns 429s, applications can inadvertently worsen the outage by firing more requests, retrying in lockstep, or holding too many pending calls.

### 7.1. Application circuit breakers

An application circuit breaker typically has three states:

- **Closed**: requests flow to Elasticsearch; errors and latency are tracked.
- **Open**: temporarily stops sending requests to the dependency once errors breach thresholds; uses a fallback or returns unavailable.
- **Half-open**: permits a few probe requests through to check whether the dependency has recovered.

Circuit breakers eliminate futile requests during dependency outages. They differ from Elasticsearch circuit breakers: Elasticsearch circuit breakers protect node JVM heap; application circuit breakers protect caller threads and prevent cascading failures.

### 7.2. Bulkheads and concurrency limits

Separate pools or semaphores for distinct search classes:

- Interactive search.
- Autocomplete.
- Reporting/aggregations.
- Cross-cluster search.

If reporting consumes every application connection or worker, interactive search suffers. Bulkheads cap how many resources a single group may consume.

### 7.3. Bounded retries

Elasticsearch can return HTTP 429 **TOO_MANY_REQUESTS** when thread pools or resources saturate. Certain requests can be retried, using exponential backoff and jitter so all clients do not retry simultaneously.

Principles:

- Cap retry count and total retry budget.
- Retry only transient failures; never retry mapping, authentication, or query syntax errors.
- Respect the overall request deadline.
- Add jitter to wait times.
- Reduce concurrency if 429s persist.
- Never retry immediately in a tight loop.
- Never retry an expired request or one canceled by the user.

Search requests are read operations and are generally safe to retry within bounds; however, retries still consume resources and can observe a slightly different data snapshot if indices change between attempts.

### 7.4. Do not grow queues just to mask overload

Long queues increase wait times and retain extra work in memory. When rejections spike, investigate query cost, node hotspots, CPU/heap, disk, traffic bursts, and shard fan-out. Shedding or throttling load is usually more effective than merely expanding queue capacity.

## 8. Cache and fallbacks when Elasticsearch is unavailable

Caching is a useful fallback for popular queries or slowly changing data. Caches require freshness metadata and access-control-aware design.

### 8.1. Fallback types

| Fallback | Suitable when | Limitations |
| --- | --- | --- |
| Popular query cache | Repeated queries, slow-changing data | Can become stale |
| Category/landing page cache | Homepages, featured categories | Cannot serve arbitrary queries |
| Curated/static lists | Exploratory search without strict personalization | Less flexible content |
| Synchronized replica/DR cluster | Must continue search when primary cluster fails | Replication lag and cutover procedures |
| Unavailable notice | No reliable fallback exists | Users temporarily cannot search |

Never present a cached fallback as live results. Responses should disclose the source and timestamp when data was generated.

### 8.2. Cache keys must include permission context

If results depend on tenant, user role, region, or ACLs, cache keys must incorporate every factor affecting the result set. Never share caches across users with differing permissions if documents could leak.

Every fallback must preserve tenant filters, access-control filters, and data-hiding rules. Never strip security filters to "save" search.

### 8.3. Cache freshness and stale-while-revalidate

A viable strategy:

1. Serve fresh cache within normal TTL.
2. When Elasticsearch slows down, serve cache within the stale window and mark it **stale**.
3. Refresh cache only once the dependency recovers and under rate limits.
4. When data exceeds the stale window or business risk is high, return unavailable.

Stale-while-revalidate is unsuitable for data requiring real-time accuracy such as checkout inventory, payment status, or access permissions.

### 8.4. Never cache errors as empty entries

If an Elasticsearch request fails, never store the error response as an empty search result. Cache negative results only when a search genuinely completes with zero hits, and apply an appropriate TTL.

## 9. Designing responses for partial, stale, and unavailable states

Application APIs should return explicit status indicators so frontends and downstream services do not have to infer meaning from HTTP status alone.

Example partial response:

~~~json
{
  "status": "partial",
  "results": {
    "items": [],
    "total": null,
    "total_relation": "unknown"
  },
  "degradation": {
    "reason": "remote_cluster_unavailable",
    "omitted_sources": [
      "archive"
    ],
    "message": "Some archive data is currently unavailable."
  },
  "data_as_of": "2026-11-29T10:15:00Z"
}
~~~

Example stale response:

~~~json
{
  "status": "stale",
  "results": {
    "items": []
  },
  "degradation": {
    "reason": "search_cluster_unavailable",
    "source": "application_cache",
    "message": "Displaying most recently cached data."
  },
  "data_as_of": "2026-11-29T10:12:00Z"
}
~~~

Example unavailable response:

~~~json
{
  "status": "unavailable",
  "error": {
    "code": "SEARCH_TEMPORARILY_UNAVAILABLE",
    "message": "Search is temporarily unavailable. Please try again later."
  }
}
~~~

These are application-level response contracts, not Elasticsearch's default schema.

### 9.1. Suggested status mapping

| Scenario | Application status | Possible HTTP behavior |
| --- | --- | --- |
| Complete search | complete | 200 |
| Partial results accepted by business | partial | 200 with clear metadata |
| Data from cache | stale | 200 with clear freshness |
| Dependency overloaded with no fallback | unavailable | 503 |
| Invalid request | client error | 4xx |
| User lacks permissions | forbidden | 403 |

Do not return 200 for every case. Status codes must remain consistent with API contracts and client behavior.

## 10. When should partial results be accepted?

Partial results help if the product prioritizes availability and users understand data may be incomplete. However, partial data can skew totals, ranking, facets, and pagination.

### 10.1. Acceptable use cases

- Exploratory search over public content.
- Log/observability search when one data region temporarily disconnects.
- Non-critical suggestions or autocomplete.
- Dashboards clearly labeled as incomplete data.
- CCS across multiple independent sources where certain sources are designated optional.

### 10.2. Use cases requiring completeness

- Financial reconciliation or auditing.
- Permission checks, compliance, or fraud detection.
- Inventory checks to confirm transactions.
- Official reports requiring exact totals.
- Searches where omitting a shard could cause dangerous user decisions.
- Business queries requiring all mandatory remote clusters.

### 10.3. Impact on ranking and pagination

If a shard or remote cluster is skipped:

- A document that should rank first may be absent.
- Scores/ranks across remaining results may not reflect the full corpus.
- Facet counts may be lower than reality.
- `hits.total` may be inaccurate or only a lower bound.
- Subsequent pages may become inconsistent with earlier pages once the source recovers.

Therefore, during partial mode, consider hiding exact totals/facets, disabling full data exports, and avoiding claiming results are sorted across the entire dataset.

## 11. Cross-cluster search and optional/required remote clusters

Cross-cluster search (CCS) lets one request query the local cluster and one or more remote clusters. A remote cluster can be a required or optional source depending on business rules.

Example:
~~~http
GET /catalog-products-*,archive:catalog-products-*/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "wireless keyboard"
    }
  }
}
~~~

CCS responses include **_clusters** metadata describing search status per cluster.

### 11.1. skip_unavailable

The **cluster.remote.<cluster_alias>.skip_unavailable** setting controls how CCS behaves when a remote cluster is unavailable or errors under supported conditions.

- **true**: the remote cluster is considered optional; if unreachable, CCS can skip it and return results from remaining sources.
- **false**: the remote cluster is required; if unavailable or searches fail on all of its shards, the entire CCS request can fail.

Do not set `true` on every remote cluster out of habit. If missing remote data invalidates the result, that cluster must be required.

### 11.2. Default change in Elasticsearch 8.15

Starting in Elasticsearch 8.15, the default for **skip_unavailable** changed from `false` to `true`. Prior to 8.15, the default was `false`. This value is evaluated on the local/querying cluster where the remote cluster is configured.

During upgrades, configurations omitting **skip_unavailable** can change behavior without altering requests. Explicitly configure each remote alias to avoid discrepancies across versions or environments.

### 11.3. Explicit optional and required configuration

Example dynamic cluster settings when remote aliases are already registered:
~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.remote.archive.skip_unavailable": true,
    "cluster.remote.regulatory.skip_unavailable": false
  }
}
~~~

In this example:
- **archive** is an optional historical source; when disconnected, search continues using local and other sources.
- **regulatory** is a required source; if unreachable, the application must not treat results as complete.

Verify effective settings after changes and document business justification per alias.

### 11.4. Partial shard failures on remote clusters

**skip_unavailable=true** primarily allows skipping an unavailable remote cluster and certain remote errors per CCS semantics. If at least one shard on a remote cluster returns results while other shards fail, Elasticsearch can still use the succeeded portion and mark the cluster as partial, regardless of `skip_unavailable`.

Thus, `skip_unavailable=true` does not enforce strictly all-or-nothing outcomes for a remote cluster. In this mode, CCS also ignores `allow_partial_search_results` and its cluster default during remote search; remote search can still return partial results. If at least one remote shard responds while others fail, Elasticsearch may use partial data and mark the cluster `partial`. Applications must read **_clusters.details** and shard failure metadata.

## 12. Reading _clusters in CCS responses

When searching one or more remote clusters, the response can contain:
~~~json
{
  "took": 120,
  "timed_out": false,
  "_shards": {
    "total": 12,
    "successful": 12,
    "skipped": 0,
    "failed": 0
  },
  "_clusters": {
    "total": 2,
    "successful": 1,
    "skipped": 1,
    "running": 0,
    "partial": 0,
    "failed": 0,
    "details": {
      "(local)": {
        "status": "successful",
        "indices": "catalog-products-*"
      },
      "archive": {
        "status": "skipped",
        "indices": "catalog-products-*"
      }
    }
  },
  "hits": {
    "total": {
      "value": 80,
      "relation": "eq"
    },
    "hits": []
  }
}
~~~

HTTP 200 does not mean every remote source contributed data. In this example, `archive` was `skipped` and the 80 hits reflect only the clusters searched successfully.

### 12.1. Cluster statuses

| Status | Meaning |
| --- | --- |
| running | Search on the cluster is still executing, typical in incomplete async searches |
| successful | Search completed on all relevant shards of the cluster |
| partial | Some shards succeeded while others failed or search was interrupted |
| skipped | Optional remote cluster was unavailable and skipped |
| failed | Search on a required cluster failed |

Counters under `_clusters` summarize cluster counts in each state. `details` reports per-alias status, index expressions, timings, and shard results where applicable.

### 12.2. Conditions applications should check

For CCS, check at minimum:

- **_clusters.failed > 0**: a required source failed.
- **_clusters.skipped > 0**: an optional source was skipped.
- **_clusters.partial > 0**: a source returned partial results only.
- **_clusters.running > 0**: async search is still running.
- **_shards.failed > 0**: shard failures occurred within response scope.
- **timed_out = true**: part of the search timed out.

If `skipped` or `partial` rises, never automatically classify the response as complete just because HTTP 200 returned.

### 12.3. Async search

CCS async search can return a running status and update `_clusters` as individual clusters finish. The **is_partial** field indicates whether current results are partial; **is_running** indicates whether execution continues.

When using async search:

- Set an appropriate `wait_for_completion_timeout`.
- Poll with backoff rather than tight polling loops.
- Inspect `is_running`, `is_partial`, and `_clusters`.
- Publish final results only upon completion or when the product explicitly accepts partial snapshots.
- Cancel unneeded searches and manage keep-alive/result retention.

## 13. Checking remote clusters before and during search

Two APIs are commonly used to inspect CCS readiness.

### 13.1. Remote info

~~~http
GET /_remote/info
~~~

This API shows how the local cluster is currently connected to remote clusters, including `connected`, connected node counts, mode, and `skip_unavailable`.

However, `connected=true` only reflects connectivity from the local cluster at check time. It does not guarantee the user has remote search permissions, all shards are active, or the remote cluster stays healthy for the next request.

### 13.2. Resolve cluster

~~~http
GET /_resolve/cluster/catalog-products-*,archive:catalog-products-*
~~~

**_resolve/cluster** actively attempts to contact remote clusters in an index expression and reports:

- Whether the remote cluster is reachable.
- Whether `skip_unavailable` is `true` or `false`.
- Whether indices, aliases, or data streams match the expression.
- Whether query or authorization errors are likely.
- The cluster version.

This API is useful before CCS to decide which sources to include or flag as unavailable. It requires appropriate privileges, typically including `view_index_metadata` for resolved indices.

### 13.3. Preflight does not replace in-request error handling

A remote cluster can disconnect after preflight succeeds. Therefore, applications must still read `_clusters` in actual search responses. Health checks and resolve prepare the call; they do not lock cluster state throughout query execution.

### 13.4. Checking privileges separately from connectivity

A connected remote cluster does not mean the user is authorized to search data. Missing remote privileges can surface as shard/query errors. Inspect security privileges, remote index permissions, and API key scopes when investigating CCS failures.

## 14. Data source selection strategies

With multiple clusters, classify sources by role:

| Source | Role | When unavailable |
| --- | --- | --- |
| Local catalog | Primary source for current product search | On error, fall back only if cache/DR is fresh enough |
| Archive cluster | Supplemental historical data | Can skip if product tolerates missing history |
| Regulatory cluster | Mandatory data for compliance checks | Fail closed if unreachable |
| Analytics cluster | Secondary stats/facet data | Can hide panels or use labeled cache |
| DR cluster | Standby copy | Fail over only per runbook and freshness thresholds |

### 14.1. Required sources

A source is required if omitting it makes the answer fundamentally wrong. For instance, searching all compliance records cannot skip a cluster holding a mandatory data region.

Set `skip_unavailable=false` and enforce an application contract returning an error if that source fails.

### 14.2. Optional sources

A source is optional if its data merely enriches the experience and results from remaining sources remain meaningful. For example, an archive cluster holds older records while the search page can temporarily show current data only.

Set `skip_unavailable=true`, but have the UI disclose that some historical data is unavailable.

### 14.3. Do not substitute wildcards for source policies

Wildcard searches can unintentionally expand to newly added indices or remote clusters. Explicitly manage aliases, index patterns, and source classifications. When adding a remote cluster, review `skip_unavailable`, privileges, mapping compatibility, and data semantics before adding it to the query mix.

## 15. Failing over to cache or a DR cluster

If the local cluster cannot serve searches, you can use a cache or a standby cluster. The two options have distinct properties.

### 15.1. Cache fallback

Caching fits popular queries, slowly changing data, and fast-response demands. It requires:

- Clear TTL and stale window.
- Data timestamp.
- Cache keys containing tenant/security context.
- Invalidation or refresh mechanisms.
- Entry count and memory caps.
- Eviction rules for overly stale results.

### 15.2. DR/search replica cluster

A standby cluster can receive data via snapshot/restore, CCR followers, or pipeline replication. Before routing traffic, verify:

- Followers/indices are caught up to an acceptable point.
- Mappings, analyzers, and aliases are compatible.
- Security roles/API keys exist.
- Query templates and runtime configurations are ready.
- DNS/load balancers can shift routing.
- A failback procedure back to the primary cluster exists.

Never treat replicas or CCR followers as strictly synchronous copies. Replication lag and unshipped data windows can always exist.

### 15.3. Read failover is not automatically write failover

A DR cluster can serve read-only searches. Shifting indexing/write traffic requires a separate procedure to prevent split-brain, duplicate writes, or data loss. This lesson focuses on degraded read/search paths; never automatically promote a DR cluster into a write destination.

## 16. Protecting correctness in degraded mode

Partial results can remain helpful, yet must never violate security or business constraints.

- Never drop tenant filters, ACLs, or document-level security.
- Never serve cached data belonging to another tenant.
- Never display partial counts as exact counts.
- Never allow official exports/reporting from partial data.
- Never execute transactions based on stale inventory results.
- Never treat a skipped optional source as having zero documents.
- Never store partial results in a complete-results cache.
- Never serve fallback data older than the business freshness threshold.
- Never mask authorization errors by skipping a required source.

If a response combines hits and facets from sources at different timestamps, clearly disclose freshness or omit the unreliable portion.

## 17. Monitoring and alerting

An availability dashboard should observe both Elasticsearch and the application.

| Layer | Metrics | What to detect |
| --- | --- | --- |
| Cluster | Health, active/unassigned primary shards | Primary shard unavailable |
| Index | Per-index health, shard allocation | Critical indices impacted |
| Search response | `timed_out`, `_shards.failed`, partial result ratio | Missing results or timeouts |
| CCS | `_clusters.skipped`, `partial`, `failed`, `running` | Unstable remote sources |
| Remote connectivity | `/_remote/info`, resolve status | Cross-cluster connectivity |
| Load | Search queue, rejected, 429 | Overload |
| JVM | Heap, GC, circuit breakers | Memory pressure |
| Application | p95/p99, error rate, circuit state | User impact |
| Fallback | Cache hit rate, stale age, DR lag | Fallback data quality |

### 17.1. Diagnostic APIs

~~~http
GET /_cluster/health?filter_path=status,*_shards
~~~

~~~http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason&s=state
~~~

~~~http
GET /_cat/thread_pool/search?v&h=node_name,active,queue,rejected,completed
~~~

~~~http
GET /_nodes/stats/breaker,jvm,thread_pool
~~~

~~~http
GET /_remote/info
~~~

Counters like rejections and breaker trips accumulate since node startup; monitor deltas/rates over windows rather than reading raw totals alone.

### 17.2. Impact-based alerting

Priority alerts:

- Primary shard of a critical index unassigned.
- Rising search partial ratio or timeout rate.
- Required remote cluster failed.
- Optional remote cluster skipped above threshold.
- Sustained rise in HTTP 429/rejections.
- Application circuit breaker opened.
- Cache fallback returning data beyond stale window.

Do not page solely for yellow cluster status if user-facing SLAs remain healthy and redundancy is actively recovering; still generate appropriate operational tickets/alerts.

## 18. Search incident response runbook

Upon receiving a degraded search alert:

1. Identify affected routes, tenants, and query classes.
2. Check application latency, timeouts, error rates, and circuit breakers.
3. Inspect Elasticsearch cluster health and specific index health.
4. Check unassigned shards and allocation explain.
5. Check search queues, rejections, breakers, and node pressure.
6. For CCS, check `/_remote/info`, `_resolve/cluster`, and `_clusters` responses.
7. Identify which sources are required vs. optional.
8. Choose partial, cache fallback, or unavailable per contract.
9. Reduce concurrency, disable non-essential features, or rate-limit during overload.
10. Restore cluster/remote connectivity and wait for shard recovery.
11. Verify complete results before exiting degraded mode.
12. Record outage duration, root cause, missing data scope, and fallback freshness.

Never re-enable all features simultaneously as soon as the cluster recovers. Ramp load gradually so recovery traffic and search traffic do not trigger another overload.

## 19. Lab: simulating degraded search and CCS optional sources

The lab requires two Elasticsearch clusters: a local cluster and at least one remote cluster. Use a dedicated test environment; never disconnect production clusters to simulate failures.

### Step 1. Prepare data sources

Create an index with identical simple mappings on local and remote:

~~~http
PUT /catalog-products
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      }
    }
  }
}
~~~

Ingest distinct documents into local and remote so you can identify which source contributes results.

### Step 2. Configure remote cluster

Declare the remote alias, security, and connection mode per your lab environment. Ensure the local coordinating node has the `remote_cluster_client` role and remote connectivity is authenticated.

### Step 3. Verify connectivity

~~~http
GET /_remote/info
~~~

Then resolve the index expression:

~~~http
GET /_resolve/cluster/catalog-products,archive:catalog-products
~~~

Verify the alias, matched indices, connected state, and `skip_unavailable`.

### Step 4. Mark archive as optional

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.remote.archive.skip_unavailable": true
  }
}
~~~

Apply only if `archive` is truly optional for the product.

### Step 5. Run normal CCS

~~~http
GET /catalog-products,archive:catalog-products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
~~~

Inspect `hits`, `_shards`, and `_clusters`. Confirm both local and `archive` report `successful`.

### Step 6. Simulate remote unavailable in lab

In the test environment, block networking or stop the remote cluster in a recoverable manner. Do not alter data or allocations on the local cluster.

Re-run the same CCS request. When the remote alias is optional and unreachable, the response can still return HTTP 200, while `_clusters.skipped` increments and `archive` details report `skipped`.

### Step 7. Verify application classifies partial state

The application must read `_clusters.skipped` and return a `partial` state, for example informing users that archive data is temporarily unavailable. Do not display results as a complete search.

### Step 8. Switch archive to required

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.remote.archive.skip_unavailable": false
  }
}
~~~

While remote remains unavailable, re-run the request and observe the CCS failure. The application must return `unavailable`/error per contract instead of presenting local hits as complete results.

### Step 9. Test partial shard results locally

Execute searches with `allow_partial_search_results=true` and inspect metadata. Then test `false` to verify strict requests fail on shard errors. Never intentionally corrupt shards on shared clusters; use approved fault-injection scenarios in an isolated lab.

### Step 10. Test timeout and fallback

Run a query with a short timeout:

~~~http
GET /catalog-products/_search
Content-Type: application/json

{
  "timeout": "1ms",
  "query": {
    "match_all": {}
  }
}
~~~

Outcomes depend on load and data; do not assume the request is guaranteed to time out. Inspect `timed_out`, shard metadata, and application deadlines. Finally, end the remote outage simulation, wait for connectivity recovery, confirm `_clusters` reports `successful`, and only then return the application to complete mode.

## 20. Common mistakes when degrading search

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Treating yellow as a full search outage | Disables features unnecessarily | Inspect primaries and index-level health |
| Treating red as all indices broken | Loses service for healthy indices | Identify affected indices/shards |
| Checking only HTTP 200 | Ignores partial results | Inspect `timed_out`, `_shards`, and `_clusters` |
| Returning 0 hits on Elasticsearch timeout | Users assume data does not exist | Distinguish Empty from Unavailable |
| Enabling partial results for all queries | Critical data may be omitted | Select policy per business requirement |
| Treating `skip_unavailable=true` as complete results | Remote data may have been skipped | Inspect `_clusters.skipped` and `partial` |
| Omitting explicit `skip_unavailable` | Upgrading to 8.15 changes default behavior | Explicitly configure each remote alias |
| Calling only `/_remote/info` to confirm remote health | Connectivity can change after check | Inspect CCS responses and resolve when needed |
| Immediate retry on 429 | Triggers retry storms | Use exponential backoff, jitter, and bounded retries |
| Growing queues to eliminate rejections | Queue backlog and latency rise | Shed load and resolve bottlenecks |
| Using stale cache for inventory/permissions | Wrong decisions or data leaks | Enforce freshness thresholds and preserve ACLs |
| Dropping filters to make queries faster | Violates security/business constraints | Keep mandatory filters in all modes |
| Using partial data for exports/reconciliation | Reports miss records | Fail closed or rerun when complete |
| Routing reads to DR without checking lag | Data staleness exceeds acceptable levels | Check replication freshness and runbooks |

## 21. Production checklist

- [ ] Classified Empty, Complete, Partial, Stale, and Unavailable states.
- [ ] Defined SLOs and overall application deadlines.
- [ ] Checked health at both cluster and index levels.
- [ ] Identified which primary shards affect search.
- [ ] Understood yellow means missing replicas and red means missing primaries.
- [ ] Decided which endpoints permit partial results.
- [ ] Inspected `timed_out`, `_shards.failed`, and failure details.
- [ ] Distinguished `hits.total.relation` from shard failures.
- [ ] Checked `terminated_early` if using early termination.
- [ ] Classified every remote cluster as optional or required.
- [ ] Set `skip_unavailable` explicitly for each alias.
- [ ] Reviewed the `skip_unavailable` default change starting in Elasticsearch 8.15.
- [ ] Inspected `_clusters.skipped`, `partial`, `failed`, and `running`.
- [ ] Implemented cache/DR fallback with freshness metadata.
- [ ] Preserved tenant and authorization context in cache keys.
- [ ] Maintained ACLs and business filters in degraded mode.
- [ ] Implemented application circuit breakers, bulkheads, and concurrency limits.
- [ ] Bounded retries with backoff and jitter.
- [ ] Built dashboards and alerts for shard health, 429s, timeouts, and CCS.
- [ ] Rehearsed local shard failures and remote cluster outages.
- [ ] Defined criteria for entering/exiting degraded mode and recovery workflows.

## 22. Self-check exercises

1. What problems does graceful degradation aim to solve in a search service?
2. Distinguish Empty, Partial, Stale, and Unavailable.
3. How does a yellow cluster differ from a red cluster in primary and replica allocation?
4. Why does a red cluster not mean every index is unsearchable?
5. How does adaptive replica selection help search continue when a node is overloaded?
6. When can a search request return partial results?
7. How does `allow_partial_search_results=false` change behavior?
8. Why is HTTP 200 insufficient to conclude search results are complete?
9. Distinguish `timed_out`, `_shards.failed`, and `hits.total.relation`.
10. What scope does the search timeout inside a request apply to?
11. Why does an application still need an overall deadline despite setting an Elasticsearch timeout?
12. When should you drop exact hit counts, aggregations, or autocomplete?
13. Distinguish Elasticsearch circuit breakers from application circuit breakers.
14. Why do 429 retries require backoff and jitter?
15. Under what conditions is cache fallback unsafe?
16. How do `skip_unavailable=true` and `false` differ?
17. Why must `skip_unavailable` be set explicitly after upgrading to Elasticsearch 8.15?
18. How do you read `_clusters.skipped`, `partial`, and `failed` to pinpoint which source is failing?
19. How do `/_remote/info` and `/_resolve/cluster` differ?
20. Design a degraded search policy across local catalog, optional archive, and required regulatory clusters.

## 23. Summary

Degrading search functionality during cluster incidents must be guided by shard scope and the business value of each data source. Yellow clusters usually continue serving searches via primary shards; red indicates unavailable primary shards, and only affected data necessarily loses searchability. The Search API can return partial results, so applications must inspect `timed_out`, `_shards.failed`, and failure details rather than looking at HTTP status alone.

With CCS, `skip_unavailable` separates optional from required remote clusters. Since Elasticsearch 8.15, the default switched to `true`, making explicit per-alias configuration essential. `_clusters` reports whether remote sources were `successful`, `partial`, `skipped`, or `failed`; HTTP 200 can still omit data from a remote cluster.

At the application tier, apply deadlines, circuit breakers, bulkheads, bounded retries, and cache fallbacks carrying freshness metadata. Preserve tenant/ACL filters in all modes; never turn partial into empty or stale into live. Once clusters recover, return to complete mode only after shards and remote sources meet health, freshness, and correctness requirements.

### References

- [Elasticsearch – The search API](https://www.elastic.co/docs/solutions/search/the-search-api)
- [Elasticsearch – Run a search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search)
- [Elasticsearch – Cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health)
- [Elasticsearch – Red or yellow cluster health status](https://www.elastic.co/docs/troubleshoot/elasticsearch/red-yellow-cluster-status)
- [Elasticsearch – Search shard routing and adaptive replica selection](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-shard-routing)
- [Elasticsearch – Cross-cluster search](https://www.elastic.co/docs/explore-analyze/cross-cluster-search)
- [Elasticsearch – Remote cluster settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/remote-clusters)
- [Elasticsearch – Resolve cluster API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-resolve-cluster)
- [Elasticsearch – Troubleshoot remote clusters](https://www.elastic.co/docs/troubleshoot/elasticsearch/remote-clusters)
- [Elasticsearch – Rejected requests](https://www.elastic.co/docs/troubleshoot/elasticsearch/rejected-requests)
- [Elasticsearch – Circuit breaker errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors)
