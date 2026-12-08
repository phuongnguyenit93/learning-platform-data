# Checking Versions, Licenses, and Limits for Each Tool

Elasticsearch provides numerous tools for querying and analyzing data: Query DSL, SQL, EQL, ES|QL, aggregations, transforms, vector search, hybrid ranking, and Machine Learning. An API may exist in the running version while part of a feature remains unsupported, stays in technical preview, or requires a higher subscription tier. Conversely, a properly licensed feature can still fail to run because a node lacks a role, a user lacks a privilege, or an operational limit has been hit.

Before designing an advanced query, verify four independent layers:

1. **Version:** Are the API and exact feature needed available in the running versions of Elasticsearch, Kibana, and all participating nodes?
2. **License and deployment tier:** Does the feature belong to Basic, require a paid subscription or trial, or incur separate usage charges?
3. **Access privileges:** Does the user/API key have sufficient cluster privileges, index privileges, and Kibana feature privileges?
4. **Operational limits:** Are result limits, bucket counts, vector dimensions, candidate counts, memory, CPU, and processing times within acceptable bounds?

Do not conflate these four layers. For example, EQL is a query language included in Basic, yet a user still needs `read` privileges on the index. Basic vector search works on Basic, whereas calling managed inference models or using advanced reranking capabilities may require a separate subscription/usage entitlement.

## 1. Inspecting the Environment Before Choosing a Tool

### 1.1. Checking Elasticsearch Versions

Call the root endpoint to see the version of the node receiving the request:

```http
GET /
```

Inspect all nodes in the cluster, because during rolling upgrades nodes may temporarily run different versions:

```http
GET _nodes?filter_path=nodes.*.name,nodes.*.version,nodes.*.roles,nodes.*.attributes
```

Do not inspect only the coordinating node's version. A query may be routed to a data node or remote cluster that does not yet support a new capability. For cross-cluster search, check both the local and remote clusters.

For self-managed Elastic Stack deployments, Elastic recommends keeping stack components—Elasticsearch, Kibana, Beats, APM Server, and Logstash—on matching versions. For Java/Python/.NET clients, review the client compatibility policy; do not assume a newer server automatically enables older clients to understand new capability requests/responses.

At the time of writing, Elastic's official download page lists Elasticsearch 9.5.7, released on November 23, 2026. This is a reference point at the time of writing; real environments may run 8.x, 9.x, or other patch versions. Always consult the release notes and API reference matching your installed version.

### 1.2. Checking Licenses on Self-Managed and Cloud Hosted

For self-managed clusters or Cloud Hosted clusters exposing the License API, check:

```http
GET _license
```

The response reports the license type, status, and expiration if applicable. A `basic` license does not mean every product feature is free; capabilities such as Machine Learning, LTR, advanced ranking, certain security features, or cross-cluster capabilities have separate subscription requirements.

Kibana must also match version and feature privileges. On managed deployments, inspect the deployment/project management page and the feature matrix for that specific service type. Elastic Cloud Serverless uses project feature tiers; do not mechanically apply self-managed subscription tables or assume every project has identical capabilities.

### 1.3. Checking User or API Key Privileges

A valid license does not automatically grant permissions to users. Inspect effective privileges with:

```http
GET _security/user/_privileges
```

To check a specific privilege before calling an API, use the Has Privileges API:

```http
POST _security/user/_has_privileges
{
  "cluster": ["monitor", "manage_transform"],
  "index": [
    {
      "names": ["orders-*"],
      "privileges": ["read", "view_index_metadata"]
    }
  ]
}
```

The example above illustrates how to check privileges. Do not grant `manage_transform` or administrative privileges if a user only runs read queries. For API keys, effective permissions are further bounded by the owner's privileges and the role descriptors specified when creating the key.

### 1.4. Quick Verification Matrix

| Layer | Question | Where to Check |
| --- | --- | --- |
| Elasticsearch | Which node is running which version? | `GET /`, `GET _nodes` |
| Kibana | Is Kibana on a compatible branch with Elasticsearch? | Kibana status and release notes |
| Plugins/models | Does the plugin or model support this version? | Plugin list, model deployment, and respective documentation |
| License | Does the license or project tier entitle the feature? | `GET _license` or Cloud project feature tier |
| Privilege | Does the user/API key have required cluster, index, and Kibana privileges? | `_security/user/_privileges`, `_has_privileges`, Kibana roles |
| Limit | Does the request exceed result, bucket, candidate, or memory limits? | API reference, cluster settings, and metrics |
| Preview/GA | Is the feature GA or still technical preview? | Version-specific documentation and release notes |

## 2. Distinguishing GA, Technical Preview, and Deprecated

Release status directly impacts operational readiness:

- **Generally Available (GA):** the feature is officially released within the scope described in documentation.
- **Technical Preview:** interfaces or behaviors may change, limitations may exist, and support guarantees differ from GA features.
- **Experimental/opt-in:** requires explicit opt-in or acceptance of experimental status; read feature-specific conditions.
- **Deprecated:** may still function, but requires a migration plan prior to upgrading.
- **Removed:** the API or setting no longer exists in the current version.

Do not infer GA status for an entire tool from a single API or command. ES|QL debuted in technical preview in 8.11 and reached GA in 8.14, yet new commands, functions, data sources, and integrations continue rolling out across subsequent releases. Likewise, basic vector search is GA in current ecosystems, while specific vector index formats, model integrations, or GPU indexing capabilities may carry separate statuses and conditions.

## 3. Version and License Matrix for Major Tools

The table below summarizes common milestones and conditions. Version milestones denote when the stated API or capability was introduced or became GA, not that every command or limit in that tool reached completeness in that release.

| Tool | Notable Version Milestone | License/Deployment | Limits to Check |
| --- | --- | --- | --- |
| Query DSL / Search API | Core Elasticsearch API | Basic | `from`/`size`, `max_result_window`, shard fan-out, timeouts, circuit breakers |
| Aggregations | Core Elasticsearch API | Basic aggregations belong to Basic | `search.max_buckets`, cardinality, terms size, composite cost, memory |
| Elasticsearch SQL | GA since 6.3 | Basic; JDBC/ODBC connecting to servers with valid licenses | Query length, fetch size, cursor timeout, array/nested limitations |
| EQL | GA since 7.9 | Core Query API belongs to Basic | Timestamp/event category, sequence fetch size, async retention, partial results |
| ES|QL | Technical Preview in 8.11; GA since 8.14 | Core ES|QL belongs to Basic | Row truncation, field type support, shard availability, per-command versions |
| ES|QL full-text | `MATCH`/`QSTR` preview in 8.17, GA in 9.1; `KQL` preview in 8.18, GA in 9.1 | Part of ES|QL core; check individual command status | Position of full-text commands in pipeline, field mappings, and analyzers |
| ES|QL relevance/semantic/hybrid | Scoring, semantic, and hybrid capabilities appeared starting in 8.18/9.0 | Depends on specific model/inference and capability | Model compatibility, dimensions, ranking behavior, query limits |
| Cross-cluster ES|QL | Technical Preview in 8.13; GA in 8.19 and 9.1 | Subscription/tier dependent; participating clusters must match tier | Versions of all remote clusters, networking, privileges, and remote capabilities |
| Transforms | API added in 7.7; transforms are a Basic feature | Basic for core transforms | Transform nodes, checkpoints, `max_page_search_size`, frequency, source/destination privileges |
| Dense vector / kNN | `dense_vector` GA since 7.6; approximate kNN since 8.0 (initially technical preview) | Core vector search included in Basic | Dimensions, `num_candidates`, recall, page cache, indexing/merge cost |
| Search retrievers / RRF | Retriever abstraction and RRF since 8.14 | Some advanced retrievers/RRF are gated by subscription tier; check current self-managed matrix before deploying | Candidate windows, fusion configuration, feature entitlement |
| Learning to Rank (LTR) | Introduced in 8.12 | Only certain subscription levels; self-managed feature matrix places LTR in Enterprise tier | GBDT models, model deployment, feature extraction, and rerank window |
| Machine Learning anomaly detection / data frame analytics | Depends on version and job type | Requires appropriate subscription or trial; not included in Basic by default | ML nodes, memory, job limits, CPU architecture, and ML privileges |
| Managed inference / ELSER / E5 / Elastic Inference Service | Capabilities and models depend on release | Requires appropriate subscription or trial; some services incur usage charges | Model availability, allocation, memory, inference throughput, and cost |

Elastic updates feature matrices by deployment type and subscription. Notably, legacy Platinum/Gold tiers may no longer be sold to new customers; Cloud Hosted, Serverless, and self-managed deployments also maintain distinct entitlement tables. When making purchasing or tier-upgrade decisions, check the current subscription page rather than copying a license table from outdated documentation.

## 4. Query DSL and the Search API

Query DSL is the core query interface, suited for applications needing granular control over filters, scoring, sorting, pagination, highlighting, and aggregations. It belongs to core search functionality and requires no separate query-language subscription.

Example query combining full-text, filters, and aggregations:

```http
POST orders-*/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        { "match": { "description": "wireless keyboard" } }
      ],
      "filter": [
        { "term": { "status": "paid" } },
        { "range": { "created_at": { "gte": "now-30d" } } }
      ]
    }
  },
  "aggs": {
    "by_status": {
      "terms": { "field": "status", "size": 10 }
    }
  }
}
```

### 4.1. Pagination Limits

The Search API defaults to returning 10 hits if `size` is omitted. `index.max_result_window` defaults to 10,000 for `from`/`size` pagination. Raising this limit increases memory usage and work on the coordinating node because Elasticsearch must hold intermediate hits across shards.

For deep pagination, consider `search_after` and Point in Time (PIT) to preserve a consistent view of data while iterating. For long-running or asynchronous workloads, look at Async Search instead of raising `max_result_window` without bounds.

### 4.2. Limits on Expensive Queries

Queries with broad wildcards/prefixes/regexes, script scoring, wide fuzzy matching, or queries hitting many shards can consume high CPU and heap. `search.allow_expensive_queries` blocks certain costly queries, but is not a universal guardrail for every query type.

Also inspect `size`, `track_total_hits`, shard count, concurrency, query timeouts, aggregation buckets, and response size. Even a request returning 10 hits can be expensive if it scans huge document sets or builds thousands of buckets.

## 5. Elasticsearch SQL

Elasticsearch SQL enables queries using `SELECT`, `WHERE`, `GROUP BY`, `ORDER BY`, and SQL functions on indices/data streams. The SQL API has been GA since 6.3 and is included in Basic subscriptions. You can use the REST API, SQL CLI, JDBC, or ODBC; drivers must match server compatibility and the server must hold a valid license.

Example:

```http
POST _sql?format=json
{
  "query": "SELECT status, COUNT(*) AS total FROM orders-* WHERE status = 'paid' GROUP BY status ORDER BY total DESC LIMIT 20"
}
```

### 5.1. Key SQL Limits to Know

- `xpack.sql.max_query_length` defaults to 1,000,000 characters. Queries exceeding this limit are rejected before parsing because the parser can consume large amounts of memory.
- `fetch_size` defaults to 1,000 rows per page; cursors must be tracked and closed properly.
- `page_timeout` defaults to 45 seconds for scroll cursors; subsequent requests extend lifetime per configuration.
- SQL does not support every mapping type the same way Query DSL does. Array/multi-valued fields, nested fields, normalized keywords, and certain geo types carry dedicated limitations.
- With `GROUP BY`, SQL uses composite aggregations to paginate buckets. Sorting by aggregation may occur client-side and is row-bounded.
- When sorting by aggregation, SQL enforces a safety cap of 65,535 rows for client-side sorting; use `LIMIT` to request only the needed top N.
- Sub-selects that cannot be flattened into a single query are unsupported.

If an SQL query cannot express required nested relationships or data types, check SQL limitations before concluding the mapping is wrong. You can switch to Query DSL or ES|QL if that tool supports the required field types and transformations.

## 6. Event Query Language (EQL)

EQL suits chronological event data, especially when detecting event sequences or relationships across event categories. The EQL Search API has been GA since 7.9, and its core requirement is the `read` index privilege.

Example detecting a process launching a shell and then running a suspicious command:

```http
POST logs-endpoint.events.process-*/_eql/search
{
  "query": "sequence by process.entity_id with maxspan=5m [process where process.name == \"powershell.exe\"] [process where process.name == \"whoami.exe\"]",
  "size": 50,
  "timestamp_field": "@timestamp",
  "event_category_field": "event.category"
}
```

### 6.1. Data Requirements and Limits

- Standard EQL queries require a timestamp field; the default is `@timestamp`.
- EQL requires an event category; the default is `event.category`. Use `any` to match documents without a category.
- ECS is not mandatory, though recommended because EQL understands ECS fields by default.
- Basic event searches return the 10 most recent events by default; `size` controls hit count.
- Sequence queries use a default `fetch_size` of 1,000 to fetch events in batches.
- Async EQL searches retain results for 5 days by default; `keep_alive` adjusts retention.
- For sequences, `allow_partial_sequence_results` defaults to `false`; weigh carefully before accepting partial-shard results.

EQL excels at event correlation, but does not replace SQL or ES|QL for general tabular analytics. Query quality relies on timestamps, event categories, join keys, and event stream completeness.

## 7. ES|QL

ES|QL is a pipeline query language using pipes to chain filtering, computation, grouping, joining, and sorting steps. The Query API debuted in technical preview in 8.11 and became GA in 8.14. Core ES|QL resides in the Basic subscription; new commands are added across releases and may carry separate Preview statuses.

Example:

```http
POST _query
{
  "query": "FROM orders-* | WHERE status == \"paid\" AND created_at >= NOW() - 30 days | STATS order_count = COUNT(*), revenue = SUM(total) BY customer_id | SORT revenue DESC | LIMIT 20"
}
```

### 7.1. Version Milestones for Selected Capabilities

| Capability | Stack Version Milestone |
| --- | --- |
| ES|QL Query API | Technical Preview 8.11; GA 8.14 |
| Full-text `MATCH` and `QSTR` | Preview 8.17; GA 9.1 |
| `KQL` function | Preview 8.18; GA 9.1 |
| `MATCH_PHRASE` and `FORK` | 8.19 / 9.1 |
| `FUSE`, `KNN`, and `RERANK` commands | 9.2 |
| Relevance scoring, semantic search, and hybrid search in ES|QL | 8.18 / 9.0 |
| Cross-cluster ES|QL | GA since 8.19 / 9.1; previously technical preview |
| `time_zone` in query API | 9.4 |
| Request-body `settings` and query approximation | 9.5 |

These are milestones for specific capabilities. When using `LOOKUP JOIN`, subqueries, `FORK`, `RERANK`, `PROMQL`, data federation, or newer functions, check individual release notes and command statuses.

An example of a patch/minor-version restriction: current documentation notes that `KNN` on `dense_vector` expressions is not uniformly supported until 9.6.0 and requires all participating nodes to run that version. Thus, on 9.5.x clusters, use indexed vector fields and verify compatibility before using `KNN` on expressions during rolling upgrades or cross-cluster queries.

### 7.2. Result and Data Type Limits

- Standard queries return up to 1,000 rows by default.
- `LIMIT` can raise output up to 10,000 rows by default. The ceiling can be adjusted via `esql.query.result_truncation_max_size`.
- Time-series queries using `TS` or `PROMQL` have separate truncation settings and different default ceilings.
- Limiting output rows does not mean the query only reads that many documents. Filters and aggregations may still scan the entire dataset.
- Certain field types remain unsupported, such as `nested`, `binary`, `completion`, `rank_feature`, `rank_vectors`, and some range types.
- `_source` must be available for configurations supported by ES|QL.
- Full-text functions such as `MATCH`, `MATCH_PHRASE`, and the `:` operator on indexed fields must appear in a `WHERE` immediately after `FROM` or at a pipeline position where pushdown remains valid; placing them after `STATS` can trigger validation errors.
- When querying multiple indices, a field sharing the same name with different mapping types must be cast to a common type before use.
- Queries spanning multiple indices/data streams require active shards; an unassigned shard or unavailable frozen index can fail the query even if filters do not target that shard's data.

Do not raise row limits merely to dump entire datasets to clients. Use `STATS` to compute server-side, `KEEP`/`DROP` to trim columns, filter by time/tenant, and use appropriate pagination or export mechanisms.

### 7.3. Cross-Cluster ES|QL

Cross-cluster ES|QL reached GA in 8.19 and 9.1. This feature requires compatible versions on coordinating and remote clusters, remote access privileges, reliable networking, and matching subscription tiers. Elastic requires clusters participating in cross-cluster operations to run the same subscription tier.

Do not execute new commands on a cluster during a rolling upgrade while any node or remote cluster lacks support for that command. For new capabilities, wait until all participating nodes are upgraded and tested before enabling production traffic.

## 8. Aggregations and Bucket Analytics

Aggregations are part of the Search API, and basic aggregations are included in Basic. You can use metric aggregations, bucket aggregations, pipeline aggregations, and composite aggregations to summarize data by field, range, time, or multiple dimensions.

Example:

```http
POST orders-*/_search
{
  "size": 0,
  "query": {
    "range": {
      "created_at": {
        "gte": "now-30d"
      }
    }
  },
  "aggs": {
    "by_region": {
      "terms": {
        "field": "region.keyword",
        "size": 20
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total"
          }
        }
      }
    }
  }
}
```

### 8.1. Bucket Limits

`search.max_buckets` defaults to 65,536 buckets per response. Requests exceeding this threshold return an error. This guardrail protects nodes from aggregations generating excessive buckets that can consume large amounts of heap.

`terms` aggregations default to returning the top 10 buckets. Increasing `size` does not guarantee enumerating all terms; shard distribution and `shard_size` affect top-bucket accuracy. When iterating over all buckets is necessary, consider composite aggregations.

Composite aggregations support bucket pagination via `after_key`, though they carry high cost themselves and are incompatible with top-level pipeline aggregations. Load-test with production-scale data and cardinality.

### 8.2. Controlling Cost

- Filter data via `query` before aggregating.
- Bucket only on properly mapped fields, typically `keyword`, numeric, or `date`.
- Limit sub-aggregation depth and high-cardinality dimensions.
- Use `composite` with `after_key` instead of huge `terms.size` values.
- Treat `search.max_buckets` as a guardrail; do not raise it before measuring heap and processing time.
- With `scripted_metric`, check allowlist settings if the cluster enables `search.aggs.only_allowed_metric_scripts`.

## 9. Transforms

Transforms build a summarized or reshaped destination index from source indices. Two common modes are `pivot` and `latest`. Transforms run as persistent tasks, store state in cluster state, and resume from checkpoints; source indices remain intact.

Core Transforms are a Basic feature. They require at least one transform node (`transform` node role), along with transform management privileges and source read / destination write privileges. Managing transforms via API typically requires `transform_admin` or `manage_transform`; source requires `read` and `view_index_metadata`; destination requires `create_index`, `index`, `manage`, and `read`. If a retention policy is configured, the destination also requires `delete`.

Example creating a pivot transform:

```http
PUT _transform/orders-by-customer
{
  "source": {
    "index": "orders-*",
    "query": {
      "term": {
        "status": "paid"
      }
    }
  },
  "dest": {
    "index": "orders-by-customer"
  },
  "pivot": {
    "group_by": {
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      }
    },
    "aggregations": {
      "revenue": {
        "sum": {
          "field": "total"
        }
      },
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      }
    }
  },
  "frequency": "5m",
  "sync": {
    "time": {
      "field": "created_at",
      "delay": "60s"
    }
  }
}
```

### 9.1. Transform Limits

- `max_page_search_size` defaults to 500 buckets per page; minimum is 10.
- For continuous transforms, `frequency` controls the interval between change checks. The maximum documented in scaling docs is one hour.
- Transforms automatically shrink page size under memory pressure; checkpoints can consequently take longer.
- If page size drops to the minimum and still fails, the transform can transition to `failed`.
- `index.max_terms_count` defaults to 65,536; setting `max_page_search_size` higher than this limit can fail transforms on execution paths using `terms` queries.
- Destination indices may be auto-created with one primary shard by default; size the destination according to read workload and data volume.

Transforms suit entity-centric indices and pre-aggregated datasets read repeatedly. For ad hoc analysis, SQL, ES|QL, or aggregations may be simpler. For near-real-time updates, measure checkpoint duration and pick `frequency` according to freshness SLOs.

## 10. Vector Search, Semantic Search, and Hybrid Search

### 10.1. Basic Vector Search

`dense_vector` stores embeddings and supports exact or approximate kNN. The `dense_vector` field type has been GA since 7.6; approximate nearest neighbor search was introduced in 8.0 as technical preview. The older `_knn_search` API was superseded by the `knn` option inside the Search API.

Example mapping and query:

```http
PUT product-catalog
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}

POST product-catalog/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.12, 0.04, 0.91],
    "k": 10,
    "num_candidates": 100
  }
}
```

The example uses a 3-dimensional vector to keep the request concise and self-contained. In production, set `dims` to match your actual embedding model; query vectors must have identical dimensions and be generated by the same model used for indexed vectors.

Basic vector search appears in the Basic subscription matrix. However, managed inference, model packages, Elastic Inference Service, ELSER/E5, and reranking services may require an appropriate subscription or trial, and some incur usage charges. Storing vectors and invoking embedding models are two distinct capabilities.

Some vector index types carry separate licensing. For example, `bbq_disk` became an Enterprise feature starting in 9.3.0; 9.2.0 permitted creating it due to missing license enforcement, whereas from 9.3 onward new indices using `bbq_disk` require Enterprise. Capabilities like `rank_vectors`/MaxSim and GPU vector indexing also require checking their respective feature matrices.

### 10.2. Vector and kNN Limits

- `dense_vector.dims` cannot exceed 4,096.
- `dense_vector` is single-valued and does not support standard aggregations or sorting.
- Query vectors must share identical dimensions and model space with document vectors.
- `num_candidates` cannot exceed 10,000 per shard; raising candidates generally improves recall at higher latency.
- `k` must be less than or equal to `num_candidates`.
- Approximate kNN trades accuracy/recall for latency and scalability.
- Exact kNN or `script_score` scans the entire candidate set, suitable only for small or tightly filtered sets.
- HNSW requires vector data to fit comfortably in page cache for performance; indexing vectors also increases ingest, merge, and storage costs.

Before production, measure recall on labeled query sets, p95/p99 latency, page cache sizing, segment counts, and indexing time. Do not pick `num_candidates` from a single small example.

### 10.3. Semantic and Hybrid Search

Semantic search requires an embedding model. You can generate embeddings externally and index into `dense_vector`, use `semantic_text`, use the Inference API, or deploy models on ML nodes. Each option has its own version, license, network, model size, and memory requirements.

Hybrid search combines lexical retrieval and vector retrieval. The retriever abstraction and RRF were introduced in 8.14. RRF merges rankings from multiple retrieval sources; advanced retriever/RRF capabilities are gated by subscription tier, and the current self-managed feature matrix places RRF in the Enterprise tier. Do not assume every hybrid query shares the same entitlement just because basic kNN runs on Basic.

## 11. Learning to Rank and Machine Learning

### 11.1. Learning to Rank

Learning to Rank (LTR) was introduced in 8.12 and is available only at certain subscription levels. LTR uses a trained GBDT model to rerank results in a second stage. Model training typically occurs outside Elasticsearch, e.g., with XGBoost; Elasticsearch stores and executes model inference.

LTR suits workloads with sufficient click/judgment data, stable feature extraction, and strong custom relevance needs. If you lack training data or a solid relevance baseline, optimize BM25, analyzers, synonyms, query structure, and hybrid retrieval first.

### 11.2. Anomaly Detection and Data Frame Analytics

Machine Learning features require an eligible subscription or trial. Clusters need ML enabled (default `xpack.ml.enabled: true`), at least one node with the `ml` role, and appropriate user privileges.

To manage jobs via API, full access typically requires `machine_learning_admin` plus `read` on source indices; data frame analytics additionally needs manage/write privileges on destination indices. Read-only access can use `machine_learning_user` and read privileges. ML roles can grant access to anomaly job outputs even if a user lacks direct privileges on source indices; manage these permissions carefully.

On x86_64, Machine Learning uses SSE4.2; CPUs lacking SSE4.2 cannot run ML functionality. Beyond licensing, size native process memory, CPU, and ML node capacity properly. Do not pack heavy ML jobs onto nodes sized only for search and indexing.

## 12. Distinguishing License, Privilege, Version, and Limit Errors

A failed request can stem from several distinct causes. Classify the failure before modifying licenses or cluster settings.

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `403 security_exception` | Missing cluster/index privilege or restricted API key | `_has_privileges`, role descriptors, index patterns, and API key owner |
| License/feature not available | Subscription excludes capability or trial expired | `_license`, Cloud project tier, and feature matrix |
| Unknown field/function/command | Unsupported version or syntax differences | Version-specific API reference, release notes, and node versions |
| Unsupported operation / type | Field type or query operator unsupported | Mapping, SQL/ES|QL limitations, and Field Capabilities API |
| Too many buckets | Exceeded `search.max_buckets` | Check bucket counts, cardinality, `search.max_buckets` |
| Result truncated | Hit row/result window limit | SQL `fetch_size`, ES|QL `LIMIT`, Search `max_result_window` |
| Circuit breaker exception | Query/aggregation/vector workload exceeded memory budget | Nodes Stats, breaker stats, query size, concurrency, and cardinality |
| Transform failed | Missing transform node/privilege, page size, or source/destination error | Transform stats, task state, logs, and source/destination privileges |
| kNN returns few or poor results | Dimension/model mismatch, overly tight filter, or small candidate set | Vector mapping, embedding model, `k`, `num_candidates`, recall test |
| Cross-cluster request fails | Incompatible version/tier/network/API key | Remote cluster status, versions of all nodes, tiers, and remote privileges |

Do not immediately raise limits upon seeing `too_many_buckets`, `circuit_breaking_exception`, or timeouts. First examine whether queries can narrow scope, reduce concurrency, paginate, or offload computations into another pipeline.

## 13. Example Pre-Deployment Check for a Tool

Suppose an application needs to run ES|QL to aggregate orders across two clusters and use RRF combining full-text and vector search. The verification checklist should proceed in order:

1. Call `GET /` and `_nodes` to confirm all nodes run versions supporting the ES|QL commands used.
2. Call `_license` or check project feature tier. Confirm cross-cluster ES|QL and RRF/advanced retrievers are entitled on the target deployment.
3. Check subscription tiers of all remote clusters; cross-cluster operations require compatible tiers.
4. Check that roles/API keys hold `read` privileges on all indices and remote targets.
5. Verify mappings: fields used by `MATCH` have suitable text mappings; vector fields match dimensions and models.
6. Verify row truncation, `search.max_buckets`, `num_candidates`, response sizes, and memory budgets.
7. Test on staging with representative queries, equivalent data, and concurrent load.
8. Record versions, licenses, roles, settings, test results, and verified limits.

This example demonstrates how one use case can span multiple entitlements. Basic ES|QL and basic kNN working on Basic does not prove cross-cluster ES|QL or every advanced retriever is permitted.

## 14. Tool Selection Workflow by Requirement

| Need | Tool to Consider | When to Inspect Closely |
| --- | --- | --- |
| Application search/filter/sort | Query DSL / Search API | Deep pagination, expensive queries, shard count, and timeouts |
| Tabular queries or BI | SQL | JDBC/ODBC drivers, nested/array handling, and cursors |
| Finding chronological event sequences | EQL | Timestamps, event categories, sequences, and async retention |
| Pipeline filtering/transforming/aggregating | ES|QL | Command versions, row truncation, field types, and CCS |
| Bucket/metric summarization | Aggregations | `search.max_buckets`, cardinality, and composite cost |
| Continuous summary index creation | Transforms | Checkpoints, transform nodes, page size, and freshness |
| Meaning-based content retrieval | Vector/semantic search | Model entitlements, embedding consistency, dimensions, and memory |
| Combining keywords + vectors | Hybrid/RRF | Retriever version, license tier, candidate windows, and relevance |
| Reranking from training data | LTR | Subscription, model format, feature extraction, and training data |
| Anomaly detection | ML anomaly detection | Subscription, ML nodes, job limits, and memory |

Choose tools based on how the application consumes outputs, version support, and operational cost. No single query language automatically outperforms Query DSL in every scenario; measure latency, correctness, implementation complexity, and maintainability.

## 15. Pre-Production Checklist

- [ ] Recorded versions of Elasticsearch, Kibana, plugins, clients, and all remote clusters.
- [ ] Verified the specific API/commands exist in the running version, not just the tool name.
- [ ] Distinguished GA, technical preview, experimental, deprecated, and removed statuses.
- [ ] Checked license via `_license` or the feature tier for the exact deployment type.
- [ ] Cross-checked the latest feature matrix for self-managed, Cloud Hosted, or Serverless.
- [ ] Verified cluster/index/Kibana privileges and effective API key permissions.
- [ ] Verified row limits, result windows, bucket limits, candidate limits, and cursor/async retention.
- [ ] Verified mappings, field types, timestamps, event categories, vector dimensions, and model IDs.
- [ ] Sized CPU, heap, native memory, page cache, disk, and network for real workloads.
- [ ] Load-tested queries/aggregations/transforms/vector search with production-like data and concurrency.
- [ ] Tested behavior under partial results, shard failures, timeouts, and disconnected remote clusters.
- [ ] Configured alerts for license expiration, task failures, truncation, circuit breakers, transform checkpoints, and model/inference errors.
- [ ] Documented verification date, release notes, subscription tier, settings, and owner sign-off.

## References

- [Elastic Downloads: Elasticsearch versions](https://www.elastic.co/downloads/elasticsearch)
- [Elasticsearch release notes](https://www.elastic.co/docs/release-notes/elasticsearch)
- [Elastic self-managed subscriptions and feature matrix](https://www.elastic.co/subscriptions/)
- [Elasticsearch SQL API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-sql-query)
- [Elasticsearch SQL limitations](https://www.elastic.co/docs/reference/query-languages/sql/sql-limitations)
- [EQL search API and reference](https://www.elastic.co/docs/reference/query-languages/eql)
- [ES|QL reference](https://www.elastic.co/docs/reference/query-languages/esql)
- [ES|QL search feature/version quick reference](https://www.elastic.co/docs/solutions/search/esql-for-search)
- [ES|QL limitations](https://www.elastic.co/docs/reference/query-languages/esql/limitations)
- [Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings)
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation)
- [Transforms setup](https://www.elastic.co/docs/explore-analyze/transforms/transform-setup)
- [Transforms limitations](https://www.elastic.co/docs/explore-analyze/transforms/transform-limitations)
- [kNN search](https://www.elastic.co/docs/solutions/search/vector/knn)
- [Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Approximate kNN search](https://www.elastic.co/docs/solutions/search/vector/knn/approximate-knn)
- [Elasticsearch known issues and version-specific license notes](https://www.elastic.co/docs/release-notes/elasticsearch/known-issues)
- [Learning to Rank](https://www.elastic.co/docs/solutions/search/ranking/learning-to-rank-ltr)
- [Machine Learning setup requirements](https://www.elastic.co/docs/explore-analyze/machine-learning/setting-up-machine-learning)

Versions, subscriptions, and limits are part of query design. Checking them before choosing an API prevents deploying solutions that rely on unavailable capabilities, lack permissions, or exceed resource bounds. Record verification results per environment and repeat them after every upgrade or deployment-tier change.
