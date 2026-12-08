# Profile API and Reading Query Component Costs

## 1. Why Do We Need the Profile API?

An Elasticsearch query can be slow for many reasons: the query scans too many documents, a bool query branch spends heavy effort scoring, an aggregation builds many buckets, the fetch phase loads large `_source` payloads, or one shard processes far more work than the others.

Looking only at the `took` field in a search response does not reveal which component consumed the time. The **Profile API** provides lower-level timing details for individual components during Search API execution. It helps pinpoint where the query tree, rewrites, collectors, aggregations, rescorers, fetch phase, and certain DFS/kNN steps are spending effort.

The Profile API is a diagnostic tool. It adds substantial overhead to a query and does not measure total end-to-end time. Therefore, use it to understand the relative cost across components, then verify improvements using normal requests and real latency measurements.

This lesson belongs to the **Search Optimization** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. The Profile API bridges query design with how Elasticsearch executes queries on Lucene.

After this lesson, you will be able to enable profiling on a search request, read per-shard profile structures, distinguish query time from collectors and fetch, analyze aggregations/rescore/DFS, recognize measurement limitations, and build a verifiable optimization workflow.

## 2. Enabling Profiling on the Search API

Any `_search` request can enable profiling via the top-level `profile: true` property:

```http
GET /orders/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "wireless noise cancelling headphones"
    }
  }
}
```

Elasticsearch returns the normal search results alongside a `profile` field containing diagnostic details. Profiling does not alter query semantics or result ranking; it adds instrumentation to record execution steps.

You can specify an index, alias, or data stream in the URL just like a regular Search API call:

```http
POST /logs-app-prod/_search
{
  "profile": true,
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "service.name": "checkout"
          }
        }
      ],
      "must": [
        {
          "match": {
            "message": "payment declined"
          }
        }
      ]
    }
  }
}
```

If a request searches across multiple indices or shards, the response contains a profile entry for every participating shard. This is why the response can become very large.

### 2.1. Filtering the Response During Investigation

You can use the `filter_path` URL parameter to retrieve only the profile sections you need:

```http
GET /orders/_search?filter_path=took,timed_out,_shards,profile.shards.id,profile.shards.searches.query,profile.shards.searches.rewrite_time,profile.shards.searches.collector,profile.shards.fetch
{
  "profile": true,
  "query": {
    "term": {
      "status": "pending"
    }
  }
}
```

When starting out, save the full response so you do not miss useful sections. Afterward, use `filter_path` to focus on `query`, `aggregations`, `rescore`, or `fetch`.

Profile responses contain many internal fields. Do not write production logic that depends on every Lucene class name or every `debug` field, as those internals can change across versions.

This section applies to the Search API using Query DSL. ES|QL has its own profiling mechanism; do not send an ES|QL request assuming Search API `profile: true` will produce the same profile structure.

## 3. Overall Structure of a Profile Response

The core information lives inside `profile.shards`. An abbreviated structure:

```json
{
  "took": 18,
  "timed_out": false,
  "_shards": {
    "total": 3,
    "successful": 3,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 125,
      "relation": "eq"
    },
    "hits": []
  },
  "profile": {
    "shards": [
      {
        "id": "[node-id][orders][0]",
        "node_id": "node-id",
        "shard_id": 0,
        "index": "orders",
        "cluster": "(local)",
        "searches": [
          {
            "query": [],
            "rewrite_time": 12000,
            "collector": []
          }
        ],
        "aggregations": [],
        "fetch": {}
      }
    ]
  }
}
```

Response-level and profile fields answer different questions:

| Field | Question |
|---|---|
| `took` | How long did Elasticsearch report processing the search request at the request level? |
| `timed_out` | Did the search time out? |
| `_shards` | How many shards succeeded, failed, or were skipped? |
| `hits` | What are the search results? |
| `profile.shards` | How did each individual shard execute the query? |

A profile is not a single total number. It is a tree organized by shard and by component. Read the structure carefully before comparing timings.

## 4. Every Shard Has Its Own Profile

Each element in `profile.shards` represents a shard that participated in the response. Common identifier fields include:

- `id`: combined identifier of node, index/cluster, and shard.
- `node_id`: node that executed the shard.
- `shard_id`: shard number.
- `index`: index containing the shard.
- `cluster`: executing cluster; for the local cluster this may show `(local)`.

With cross-cluster search, the profile can indicate which remote cluster a shard belongs to. This is helpful when a query spans multiple clusters.

Do not immediately collapse all shards into one number at the outset. Inspect which shard has unusually high query time, aggregation time, or fetch time. An abnormally slow shard may point to skewed data distribution, an oversized shard, differing node resources, or segment/cache differences.

One search request can also produce multiple `searches` entries on a single shard. For example, a `global` aggregation may trigger an extra search across the global query scope. Therefore, never assume each shard always contains only one search object.

## 5. Sections Inside a Shard Profile

A shard profile may contain the following components:

| Component | Contents |
|---|---|
| `searches[].query` | Lucene query tree and execution time of each node in the tree. |
| `searches[].rewrite_time` | Total query rewrite time on the shard. |
| `searches[].collector` | Collectors coordinating scoring, top hits, counting, and aggregations. |
| `aggregations` | Aggregation profiling tree on the shard. |
| `rescore` | Rescorer timing and breakdown if the request uses `rescore`. |
| `fetch` | Time spent loading fields/source for returned hits. |
| `dfs` | DFS phase details when the request uses DFS or kNN. |

Not every request includes all sections. For instance, a `size: 0` request typically has no fetch phase because no hit documents need loading; a request without aggregations has no aggregation profile.

## 6. Reading the Query Tree: `type`, `description`, and `children`

A query profile node typically contains these fields:

- `type`: internal Lucene query class name, such as `BooleanQuery`, `TermQuery`, `PhraseQuery`.
- `description`: Lucene's explanation string of the query, helping identify fields and terms.
- `time_in_nanos`: execution time of the query node, including its child nodes.
- `breakdown`: timing and invocation counts of low-level operations.
- `children`: child query nodes, if any.

Illustrative example:

```json
{
  "type": "BooleanQuery",
  "description": "+status:pending +description:wireless",
  "time_in_nanos": 2400000,
  "breakdown": {
    "create_weight": 150000,
    "create_weight_count": 1,
    "build_scorer": 700000,
    "build_scorer_count": 2,
    "next_doc": 800000,
    "next_doc_count": 1200,
    "score": 250000,
    "score_count": 300
  },
  "children": [
    {
      "type": "TermQuery",
      "description": "status:pending",
      "time_in_nanos": 250000,
      "breakdown": {}
    },
    {
      "type": "TermQuery",
      "description": "description:wireless",
      "time_in_nanos": 900000,
      "breakdown": {}
    }
  ]
}
```

The numbers in this example only illustrate how to read a response, not benchmarks or performance thresholds.

The query tree shows how Lucene translates a complex Query DSL expression. For example, a `match` on text may be analyzed into multiple terms and become a `BooleanQuery` containing `TermQuery` nodes. Therefore, the number of nodes in the profile does not necessarily equal the number of JSON objects in the original request.

## 7. Understanding `time_in_nanos` and Inclusive Time

`time_in_nanos` is typically the time of a query node **inclusive of its child nodes**. If a `BooleanQuery` has two `TermQuery` children, the `BooleanQuery` time already includes the execution time of both children.

Example:

| Node | `time_in_nanos` |
|---|---:|
| BooleanQuery | 2,400,000 |
| ├─ TermQuery status | 250,000 |
| └─ TermQuery description | 900,000 |

Do not sum these three values to 3,550,000 ns. Doing so double-counts the children's time because it is already included in the parent's time.

Search Profiler displays similar concepts as:

- **Self time**: time spent strictly within that component itself.
- **Total time**: time of that component plus all of its children.

If Total time is high while Self time is low, most of the cost lies in child components. If Self time is high, that query node itself warrants investigation.

Timings are measured in nanoseconds and can be affected by instrumentation overhead. Use them for relative comparisons within a profile rather than interpreting them as exact production request durations.

## 8. Reading the Query `breakdown`

`breakdown` decomposes time into internal operations. Common fields include:

| Field | General Meaning |
|---|---|
| `create_weight` | Creating the Lucene `Weight` for the query. |
| `build_scorer` | Building a scorer to iterate and score documents. |
| `next_doc` | Advancing to the next matching document. |
| `advance` | Jumping to the document with ID at least equal to a target. |
| `score` | Computing the score for a document. |
| `match` | Checking match conditions in queries that support two-phase iteration. |
| `shallow_advance` | Advancing the scorer in an optimized manner without full scoring. |
| `compute_max_score` | Computing maximum score bounds to optimize top-hit collection. |
| `count_weight` | Creating structures supporting match counting when using a count execution path. |

Exact field names depend on query type and version. Some fields may be 0 because that operation was not used on the current execution path.

Do not conclude that a high `next_doc` always means a poorly designed query. It may simply reflect how many documents need iteration; compare it against match counts, query selectivity, shard size, and the actual workload.

## 9. What Do `*_count` Fields Tell You?

Many breakdown fields have a `_count` counterpart, for example:

```json
{
  "next_doc": 800000,
  "next_doc_count": 1200,
  "score": 250000,
  "score_count": 300
}
```

- `next_doc`: total measured time for that operation.
- `next_doc_count`: number of times the operation was called.
- `score`: total time spent scoring.
- `score_count`: number of scoring calls.

You can use the ratio of time to invocation count as a hint when comparing two similar queries, but do not treat it as an isolated per-document latency. Cost depends on caches, CPU, segments, candidate count, and Lucene execution paths.

A query with many `next_doc` calls may be iterating over many documents. If `score_count` is high, check whether the query truly needs relevance scoring for every document or can move boolean-only conditions into filter context.

## 10. Rewrite Time

Lucene runs a **rewrite** process to transform a query into a more suitable executable form. A query may be rewritten multiple times until it stabilizes.

Rewriting can perform optimizations such as:

- Eliminating redundant clauses.
- Simplifying unnecessary Boolean structures.
- Converting multi-term queries into another execution path.
- Expanding or normalizing queries based on index metadata.

The profile records total rewrite time in `searches[].rewrite_time`. This is the cumulative time spent rewriting queries on the shard.

If rewrite time is large, check whether the query uses wildcards, prefixes, fuzzy matching, ranges, or many terms requiring expansion. However, inspect the specific query type and data; not every query with rewrite time represents a performance problem.

For kNN, much of the vector search work may show up in the DFS/rewrite profile. Do not mechanically apply ordinary `match` query rewrite-time interpretations to kNN.

## 11. Collectors: Coordinating Results and Top Hits

A collector is the Lucene component that coordinates iteration, scoring, and collecting matching documents. The profile displays a collector tree separately from the query tree.

Common collectors include:

| Collector / Reason | Role |
|---|---|
| `SimpleTopScoreDocCollector` / `search_top_hits` | Collects and orders hits by score; common in simple searches. |
| `search_count` | Counts matching documents without fetching `_source`; common when `size: 0`. |
| `QueryPhaseCollector` / `search_query_phase` | Combines top hits, aggregations, `post_filter`, `min_score`, or `terminate_after`. |
| `aggregation` | Collects documents for aggregations in the query scope. |
| `global_aggregation` | Runs aggregations on the global scope rather than query scope. |
| `search_timeout` | Collector that can stop execution when a request specifies a timeout. |

Collector timings are measured and normalized independently from the query tree. Do not add collector time and query time together into a synthetic total.

If collector time is large, check whether the request asks for many top hits, sorting, aggregations, `post_filter`, or `global` aggregations. With `size: 0`, the collector may only count results and skip fetching `_source`.

## 12. Profiling Aggregations

If a request includes aggregations, each shard may contain an `aggregations` tree with fields:

- `type`: internal aggregator class.
- `description`: aggregation name from the request or internal description.
- `time_in_nanos`: total time of the aggregation node.
- `breakdown`: timings and invocation counts for steps such as `initialize`, `collect`, `build_leaf_collector`, and `build_aggregation`.
- `debug`: deeper diagnostic details about execution strategy and buckets.

Abbreviated response example:

```json
{
  "type": "StringTermsAggregator",
  "description": "by_brand",
  "time_in_nanos": 1800000,
  "breakdown": {
    "initialize": 12000,
    "initialize_count": 1,
    "build_leaf_collector": 200000,
    "build_leaf_collector_count": 2,
    "collect": 900000,
    "collect_count": 5000,
    "build_aggregation": 500000,
    "build_aggregation_count": 1
  },
  "debug": {
    "total_buckets": 45,
    "built_buckets": 45
  }
}
```

Values are illustrative only. Aggregation node time includes its children, so again do not add parent and child timings together.

Breakdowns help identify whether cost lies in collecting documents or building aggregation results. However, the Profile API currently does not provide timing for the aggregation reduce phase on the coordinating node. If an aggregation response is slow, per-shard profiles may not explain the full final cost.

`debug` fields are internal diagnostic details that can vary across versions and aggregation types. Do not build stable dashboards or alerts on a specific debug key without verifying version compatibility.

## 13. Rescore Profile

If a request uses a rescorer, the shard profile may include a `rescore` section. Each element describes one rescorer:

- `type`: rescorer type.
- `description`: query or model used to rescore.
- `time_in_nanos`: rescore duration.
- `breakdown`: detailed steps if supported by that rescorer type.
- `debug`: details such as `window_size` or timeout status.

Example query rescore:

```http
GET /products/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "wireless headphones"
    }
  },
  "rescore": {
    "window_size": 100,
    "query": {
      "rescore_query": {
        "match": {
          "brand_description": "studio audio"
        }
      }
    }
  }
}
```

Rescoring only runs over a top-document window on each shard. If rescore time is high, inspect `window_size`, the complexity of the rescore query, and how many documents are re-scored.

Queries executed by a rescorer also appear in the query profile section after the main query. This child query time is already counted inside `rescore.time_in_nanos`; do not add both together when computing totals.

## 14. Fetch Phase: Document Loading Cost

The query phase locates matching documents and determines top hits. The fetch phase loads the data needed for those returned hits.

The fetch profile may display:

- `load_stored_fields`: time spent loading stored fields.
- `load_source`: time spent loading `_source`.
- `next_reader`: advancing to the next reader/segment.
- Children such as `FetchSourcePhase`, `StoredFieldsPhase`, and `FetchFieldsPhase`.

Example:

```json
{
  "type": "fetch",
  "time_in_nanos": 750000,
  "breakdown": {
    "load_stored_fields": 280000,
    "load_stored_fields_count": 20,
    "load_source": 350000,
    "load_source_count": 20
  },
  "debug": {
    "stored_fields": ["_id", "_routing", "_source"]
  }
}
```

If fetch accounts for a substantial share of cost:

- Reduce `size` if the UI does not need many hits.
- Return only the fields the application actually uses.
- Consider `_source` filtering when documents have a large `_source`.
- Avoid returning large nested objects or unnecessary payloads.
- Check stored fields and mappings before changing storage options.

Do not disable `_source` by default. Many features—such as updates, reindexing, and applications—rely on document source. Measure actual data sizes and assess impact before changing mappings.

## 15. DFS and Profiling kNN

The profile response may contain a `dfs` section when a request uses:

1. `search_type=dfs_query_then_fetch` on a multi-shard index.
2. A request containing a `knn` section.

With `dfs_query_then_fetch`, DFS gathers term statistics to compute relevance using more global statistics across shards. The profile can reveal the cost of collecting term and collection statistics.

Example:

```http
GET /products/_search?search_type=dfs_query_then_fetch
{
  "profile": true,
  "query": {
    "match": {
      "description": "wireless headphones"
    }
  }
}
```

With kNN, the profile places vector search work under DFS and rewrite. You may see `vector_operations_count` showing how many vector operations were performed. For kNN, `rewrite_time` may represent most of the vector search cost; inspect the `dfs.knn` branch rather than looking solely at the ordinary query tree.

Do not enable `dfs_query_then_fetch` just because DFS appears in profile documentation. It is a search type with cost and relevance trade-offs that must be evaluated on multi-shard data.

## 16. Comparing Timings Across Shards

A multi-shard index returns a profile for each participating shard. When comparing them:

- Identify the shard with the highest query time.
- Identify shards with unusually high aggregation or fetch times.
- Compare the same query node types across shards.
- Inspect document and segment counts for any shard that stands out.
- Check whether that shard resides on a busy node or slow storage.

Do not sum all shard timings and call that the request's wall-clock latency. Shards can execute in parallel across multiple nodes. Cumulative shard time can be far greater than how long the user actually waited.

In Kibana Search Profiler, cumulative time is the sum of individual shard times; it does not necessarily equal the actual elapsed time for the query to return. If shards reside on the same node and execute sequentially, wall-clock time may be closer to cumulative time.

One shard taking longer than others is a clue to check data skew, shard size, node load, or placement. By itself, it does not prove the root cause.

## 17. Profile Time Is Not Request Latency

The Profile API does not measure every component of a search request. Costs that may not be fully captured include:

- Network latency between client, coordinating node, and data nodes.
- Time requests wait in the search thread pool queue.
- Time merging shard results on the coordinating node.
- Certain work such as building global ordinals.
- The aggregation reduce phase.
- Suggestion profiling, which is currently not provided.

In addition, instrumentation can alter execution paths and disable certain Lucene optimizations that cannot be profiled.

Therefore:

- Do not compare `took` of a profiled request with latency of an unprofiled request as equivalent measurements.
- Do not use profiles as production SLI/SLO latency metrics.
- Do not assume a query is fast simply because total `time_in_nanos` is low.
- Do not assume a query is slow simply because the profile tree has many nodes.

Use APM, client-side latency, slow logs, node stats, and thread pool metrics to understand end-to-end timing.

## 18. Search Profiler in Kibana

Search Profiler turns profile JSON into a visual interface:

1. Open Kibana.
2. Go to Developer Tools.
3. Select Search Profiler.
4. Choose the index or data stream to search.
5. Paste the query JSON into the editor.
6. Click Profile.
7. Inspect the query tree, shards, self/total timings, and aggregation profiles.
8. Open View details to examine low-level breakdowns.

Search Profiler makes reading query trees and aggregations easier than inspecting raw JSON. It does not change the measurement limitations of the Profile API.

Search Profiler can also load previously saved profile JSON. This is helpful when investigating a query that only slows down during peak hours: an application can save a profile response from a controlled diagnostic capture and open it later in Kibana without re-running the query.

Cumulative time in the UI represents the sum of shard times; do not treat it as wall-clock latency when shards execute in parallel.

## 19. A Repeatable Profiling Workflow

An optimization workflow should include a baseline, hypothesis, change, and verification measurement.

1. **Find slow queries**: use APM, application logs, or search slow logs to pinpoint problematic requests.
2. **Save the exact query**: preserve URL, body, routing, preference, size, sort, and filters.
3. **Measure an unprofiled baseline**: run multiple iterations with a representative workload, recording p50/p95/p99 and error rates.
4. **Profile a representative request**: enable `profile: true` in an appropriate environment without putting heavy profiling load on production.
5. **Read per shard**: inspect query, rewrite, collector, aggregation, rescore, and fetch sections.
6. **Form a hypothesis**: for example, too many documents scored, too many aggregation buckets, or large `_source` fetch.
7. **Change one factor**: mapping, query structure, filter, aggregation, size, or shard strategy.
8. **Re-measure without profiling**: use the same workload and conditions closely matching the baseline.
9. **Compare relevance**: verify hit counts, ranking, aggregations, and business semantics did not break.
10. **Document results**: save the query, profile response, version, dataset, and before/after measurements.

Do not optimize merely to shrink a number in the profile if actual latency or search quality fails to improve.

## 20. Reading the Cost of a `bool` Query

Example request:

```http
GET /orders/_search
{
  "profile": true,
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-42"
          }
        },
        {
          "term": {
            "status": "paid"
          }
        }
      ],
      "must": [
        {
          "match": {
            "description": "wireless accessory"
          }
        }
      ],
      "should": [
        {
          "term": {
            "priority": "high"
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

When reading the profile:

- Check how many children `BooleanQuery` has.
- Identify which child creates heavy scorers or spends many `next_doc` calls.
- Check how many terms the text query rewrites into.
- Distinguish filter clauses from scoring clauses in the query tree.
- Check whether the collector must collect top hits and scores.

Filter context does not compute relevance scores for those clauses, but that does not guarantee filters are free. Cost still depends on document counts, mappings, caches, and Lucene execution.

If a condition is strictly boolean, placing it in filter context avoids unnecessary score computation. If ranking needs relevance signals, keep the clause in scoring context and evaluate results.

## 21. Reading Aggregation and Fetch Costs in the Same Request

Example:

```http
GET /orders/_search
{
  "profile": true,
  "size": 10,
  "query": {
    "term": {
      "status": "paid"
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region",
        "size": 20
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "amount"
          }
        }
      }
    }
  }
}
```

There are three areas to examine:

1. **Query**: cost of finding documents with `status` equal to `paid`.
2. **Aggregations**: cost of collecting documents, building buckets by `region`, and computing `sum`.
3. **Fetch**: cost of loading the 10 returned documents.

If aggregation time is high, check collected document counts, field cardinality, bucket counts, sub-aggregations, and mappings. If fetch time is high, check `_source` size, hit count, and required fields.

For requests needing only aggregations, try `size: 0` to avoid fetching unnecessary top hits. Do not do so if the UI also requires document hits.

## 22. Using Profile Together With Slow Logs and Node Statistics

Profiles answer "inside the shard, which component spent the time?". Other tools fill in the missing pieces:

| Tool | Purpose |
|---|---|
| Query logging | Available in Stack Preview 9.4+, logs Elasticsearch-measured end-to-end duration for search requests alongside query, index, outcome, and shard counts. Currently unavailable on Serverless. |
| Search slow log | Logs slow shard-level query/fetch phases above configured thresholds; still the option when query logging is unavailable and for indexing slow logs. |
| APM or client metrics | Measures actual application-observed latency, including network and retries. |
| Nodes Stats API | Monitors search thread pools, search contexts, caches, indexing, and node resources. |
| Index Stats API | Monitors search counts/times, query cache, request cache, and shard-level statistics. |
| Cluster Health / CAT APIs | Checks shard placement, cluster status, and imbalances. |
| Kibana Search Profiler | Visualizes profile JSON by query tree and shard. |

Query logging is a Stack Preview feature as of 9.4 per current documentation; check release/deployment availability before using it. Query logging runs on the coordinating node and measures Elasticsearch-observed request duration, so it does not include full client-side network latency. Search slow logs remain useful for separating query phase from fetch phase per shard.

Example retrieving node search statistics:

```http
GET /_nodes/stats/indices,thread_pool/search
```

Retrieving index statistics:

```http
GET /orders/_stats/search,query_cache,request_cache
```

Stats values are typically counters or cumulative totals since node/index startup. Take two snapshots over time and compute proper deltas; never read a cumulative counter as a single request's latency.

## 23. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Sum of query node times equals search time | Parent time already includes children; do not add levels of the query tree. |
| Collector time can be added directly to query time | Collector and query timings are accounted independently and cannot simply be summed into an exact total. |
| Sum of shard times equals user latency | Shards can run in parallel; cumulative time is not wall-clock time. |
| Profile includes network and queuing | Profile does not measure network overhead or thread pool queue waits. |
| Profile captures all of aggregations | The aggregation reduce phase currently has no profiling timing. |
| Profiling has no performance impact | Instrumentation adds substantial overhead and can disable certain optimizations. |
| Profile JSON is a stable schema | Internal fields, especially `debug`, may change across versions. |
| A high-time query node is the root cause | Correlate with mappings, data distribution, shards, workload, and external measurements. |
| `size: 0` always makes queries fast | It skips fetching hits, but aggregations or counting can still be expensive. |
| kNN only needs the query tree inspected | Much of kNN's cost can appear in DFS/rewrite profiles. |

## 24. Practice Exercises

**Exercise 1 — Enabling Profile.** Which property must be added to the Search API request body?

*Answer:* `"profile": true` at the top level of the search request.

**Exercise 2 — Shard Profiles.** Why does the response contain multiple entries in `profile.shards`?

*Answer:* Each entry represents one shard that participated in the query.

**Exercise 3 — Inclusive Time.** A parent `BooleanQuery` takes 2.4 ms and its two children take 0.25 ms and 0.9 ms. Do you sum all three to 3.55 ms?

*Answer:* No. The parent time already includes its children.

**Exercise 4 — Rewrite.** What does `rewrite_time` measure?

*Answer:* Total time Lucene spent rewriting queries on the shard before/to prepare the execution path.

**Exercise 5 — Collector.** When does the `search_count` collector typically appear?

*Answer:* When the request only needs to count matching documents, typically with `size: 0`, without fetching hit sources.

**Exercise 6 — Aggregation.** Why doesn't Profile explain the entire latency of an aggregation request?

*Answer:* Profile provides shard-level aggregation timing but no timing for the reduce phase on the coordinating node; there may also be costs outside profiling scope.

**Exercise 7 — Fetch.** If the fetch profile is high, what should you examine?

*Answer:* Hit count (`size`), `_source` size, stored fields, and how many fields the application actually needs.

**Exercise 8 — Rescore.** Why shouldn't you add rescore time to the query time of child queries executed by the rescorer?

*Answer:* Those child queries also appear in the query profile, and their time is already included in rescore time.

**Exercise 9 — Cumulative Time.** Does total shard time in Search Profiler always equal the time the user waited?

*Answer:* No. Shards can execute in parallel; cumulative time is total shard time, not wall-clock latency.

**Exercise 10 — Overhead.** Should the Profile API be enabled for all production requests?

*Answer:* No. Profiling incurs significant overhead and is a diagnostic tool; use it selectively on representative requests.

**Exercise 11 — kNN.** Why should you check `dfs.knn` and `rewrite_time` when profiling vector search?

*Answer:* kNN executes in the DFS phase and much of its work may appear in rewrite; the profile can also expose `vector_operations_count`.

**Exercise 12 — Combining Tools.** Profile does not show network latency. Which additional sources should you use?

*Answer:* APM/client-side latency, slow logs, node statistics, and thread pool metrics.

## 25. References

- [Elastic — Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): profile structure, query, collector, rewrite, aggregation, rescore, fetch, DFS/kNN, overhead, and limitations.
- [Elastic — Search Profiler](https://www.elastic.co/docs/explore-analyze/query-filter/tools/search-profiler): Kibana UI for visualizing profile responses, shards, and query trees.
- [Elastic — Tune Elasticsearch for search speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/search-speed): guidance on optimizing search requests, queries, shards, caches, and Search Profiler.
- [Elastic — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): request parameters, query body, profile, and response.
- [Elastic — Query logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/query-logs): logging search request duration, query text, outcome, and shard counts; note Preview/availability status.
- [Elastic — Slow query and index logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs): logging slow shard-level query/fetch and indexing operations.
- [Elastic — Slow log settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log): query/fetch thresholds and per-index slow log configuration.
- [Elastic — Nodes stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): observing node-level search, thread pool, and resource stats.
- [Elastic — Index stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats): search activity, cache, and index statistics.

**Key takeaway:** The Profile API reveals execution costs inside each shard, but does not measure full end-to-end latency. Read the query tree knowing parent time includes children, collector timings are independent of queries, aggregation reduce is unmeasured, and cumulative shard time is not wall-clock latency. Use Profile to form hypotheses, then verify with unprofiled requests, APM/slow logs, and realistic workloads.