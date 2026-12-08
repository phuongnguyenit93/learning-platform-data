# Post-Upgrade Verification of Data, Queries, Security, and Performance

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, you learn how to use Elasticsearch for indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. This lesson belongs to the **Upgrades and Migration** chapter and focuses on the acceptance phase after upgrading Elasticsearch or migrating data to a new cluster: confirming cluster stability, data completeness, accurate mappings and aliases, preserved query semantics, proper application access permissions, and target performance.

A cluster starting up successfully does not mean the upgrade is complete. Nodes may run the new version while shards are still recovering; indices may exist while mappings or aliases changed; queries may return HTTP 200 yet suffer shard failures or timeouts; admin accounts may have access while an application service account lacks privileges. Therefore, you need a repeatable, evidence-backed verification suite before opening full traffic.

## 1. Objectives of Post-Upgrade Verification

Post-upgrade verification answers six questions:

1. **Cluster:** are all nodes running the target version, is the cluster stable, and are all shards fully allocated?
2. **Data:** are documents, mappings, settings, templates, aliases, data streams, and business data intact?
3. **Search:** do legacy queries still execute and return expected result sets, ordering, aggregations, and relevance?
4. **Security:** do applications, users, API keys, TLS, and index/cluster privileges work properly?
5. **Performance:** are indexing throughput, search latency, error rates, and resource usage within acceptance thresholds?
6. **Operations:** do snapshots, ILM, SLM, ingest pipelines, transforms, alerts, dashboards, and downstream integrations continue working?

Results should be recorded as an acceptance evidence package containing timestamps, versions, environment, verification commands, expected outputs, and actual outputs. Do not sign off based solely on a single snapshot of cluster health.

## 2. Distinguishing Upgrades from Data Migrations

Different types of changes emphasize different checks:

| Scenario | Primary Change | Verification Focus |
|---|---|---|
| In-place/rolling upgrade | Elasticsearch version changes; existing index data remains in use | Node versions, shard recovery, archived/deprecated settings, API compatibility, query behavior |
| Reindex into a new index | Mappings, analyzers, settings, or document schemas may change | Document counts, field conversions, missing values, alias cutover, replay/catch-up |
| Migration to a new cluster | Endpoints, security, topology, repositories, clients, and data may all change | Data parity, access, TLS, routing, integrations, performance, and cutover |
| Data stream/index lifecycle changes | Backing indices, templates, retention, and rollover may change | Template resolution, write index, ILM/retention, timestamps, and search coverage |

For migrations, do not assume source and target document counts are always equal. A projection may filter rows, join tables, or reshape documents. Define transformation rules and reconciliation criteria upfront for each dataset.

## 3. Building a Pre-Upgrade Baseline

To detect regressions after upgrading, capture a baseline from the old cluster or an equivalent staging environment:

- Versions of Elasticsearch, Kibana, plugins, and ingest components.
- Cluster health, node counts, node roles, primary/replica shard counts, and recovery status.
- Lists of indices/data streams/aliases, document counts, deleted docs, and store sizes.
- Mappings, index settings, component/index templates, ingest pipelines, and alias metadata.
- ILM/SLM policies, index lifecycle states, transforms, and machine learning jobs if used.
- Representative query suite, top document IDs, aggregation values, and response times.
- Indexing throughput, search throughput, p50/p95/p99 latency, and error rate.
- CPU, heap, GC, disk I/O, thread-pool queues/rejections, indexing pressure, and circuit breakers.
- Login flows, service account permissions, API keys, TLS, and external integrations.

Store the baseline in comparable formats such as normalized JSON API responses, CSV metrics, and golden query outputs. Strip volatile fields like timestamps, node IDs, UUIDs, or cumulative counters during structural diffs; keep them in separate telemetry logs for investigation.

### 3.1. Maintaining Comparable Conditions

Meaningful comparisons keep conditions as identical as possible:

- Same dataset or same snapshot/source watermark.
- Same workload and read/write ratio.
- Same shard count, replica count, and resource specs when isolating version impact.
- Same concurrency, warm-up duration, and measurement window.
- Same cache state when comparing cold-start or warm-cache behavior.
- Same client location and network path when measuring end-to-end latency.

Changing version, mappings, shard counts, and hardware simultaneously prevents pinpointing regression causes. Separate changes into stages whenever possible.

## 4. Verifying Versions and Node State

Start at the root endpoint:

~~~http
GET /
~~~

The response returns cluster name, node name, version, and build info. Next, inspect all nodes:

~~~http
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version,uptime
~~~

Check:

- All Elasticsearch nodes run the target version.
- No legacy-version nodes remain once rolling upgrade completes.
- Nodes hold expected roles and fit the planned topology.
- Master-eligible nodes maintain quorum with a stable elected master.
- No nodes repeatedly leave/rejoin or restart.
- Plugins on each node match the running Elasticsearch version.

Clusters may run mixed-version temporarily during a rolling upgrade. Once finished, never leave a cluster in a prolonged mixed-version state.

### 4.1. Checking Plugins

~~~http
GET /_cat/plugins?v=true
~~~

Compare plugin names, versions, and installed nodes against the pre-upgrade inventory. Missing or mismatched plugins can prevent nodes from starting, disable APIs, or change ingest/search behavior.

Do not conclude a plugin works merely because its node joined the cluster. Exercise an actual API or pipeline using that plugin.

## 5. Verifying Cluster Health and Shard Allocation

Cluster health has three states:

| State | Meaning | Assessment |
|---|---|---|
| `green` | All primary and replica shards are allocated | Normal target state |
| `yellow` | Primaries allocated; one or more replicas unassigned | Primary data operates, but redundancy is degraded |
| `red` | One or more primary shards unassigned | Risk of partial data unavailability |

Check the cluster:

~~~http
GET /_cluster/health?wait_for_status=green&timeout=5m
~~~

If a single-node topology cannot place replicas alongside primaries on the same node, the cluster may stay `yellow` by design. In that case, acceptance criteria must reflect topology and desired replica counts; neither treat all `yellow` states blindly as errors nor ignore `yellow` without explanation.

Inspect detailed shard state:

~~~http
GET /_cat/shards?v=true&h=index,shard,prirep,state,unassigned.reason,node
~~~

Confirm:

- Primary/replica counts match configuration.
- Zero `UNASSIGNED` shards outside approved exceptions.
- No shards stuck in `INITIALIZING` or `RELOCATING` abnormally long.
- No primary shards lost data.
- Allocation is not blocked by disk watermarks, awareness, tier preferences, or unexpected filters.

If shards remain unassigned, ask Elasticsearch why:

~~~http
POST /_cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
~~~

Never force manual reroutes solely to turn health `green`. Read the allocation explanation first, then fix the underlying resource/topology constraint or configuration.

### 5.1. Checking Recovery and Pending Tasks

~~~http
GET /_cat/recovery?v=true&expand_wildcards=all&active_only=true
~~~

~~~http
GET /_cluster/pending_tasks
~~~

Recovery generates substantial I/O and CPU load. Before ramping traffic, verify recoveries are complete or within acceptable steady bounds. If pending cluster tasks grow continuously, diagnose the cause instead of simply waiting.

CAT APIs are designed primarily for human operators in terminals or Kibana Console. For automated monitoring/applications, prefer structured Stats APIs.

## 6. Verifying Indices, Data Streams, and Document Counts

List indices and backing indices:

~~~http
GET /_cat/indices?v=true&expand_wildcards=all
~~~

CAT indices displays shard counts, document counts, deleted document counts, and store sizes. CAT document counts come from Lucene and may include hidden nested documents; to count documents by Elasticsearch semantics, use the Count API.

Example:

~~~http
POST /orders-read/_count
{
  "query": {
    "match_all": {}
  }
}
~~~

Verify:

- Index/data stream names are complete and match patterns.
- Search-serving indices are `open`.
- Document counts match source projections after CDC/reindex reaches the watermark.
- Deleted document counts and store sizes show no anomalous spikes.
- No unexpected indices were auto-created by overly broad template patterns.
- No historical backing indices of data streams are missing.

### 6.1. Why Might Document Counts Differ from Source Row Counts?

One document may represent multiple rows; rows may be filtered out; entities may use nested documents; or an index may combine historical and live data.

Document the mapping function explicitly:

~~~text
source rows
  -> filter / join / transform
  -> projection documents
  -> Elasticsearch index
~~~

Compare source and target at a shared checkpoint. If the source keeps receiving writes, use watermarks/LSNs/CDC offsets to ensure both sides are compared at the same logical point in time.

### 6.2. Reconciling by Business Partition

Do not compare only aggregate counts. Slice data by tenant, date, status, entity type, or source partition:

| Segment | Source Count | Target Count | Diff | Result |
|---|---:|---:|---:|---|
| Current month orders | 125,000 | 125,000 | 0 | PASS |
| Previous month orders | 980,000 | 979,998 | -2 | Investigate |
| Cancelled orders | 31,200 | 31,200 | 0 | PASS |

Numbers above are illustrative. For mismatched groups, check document IDs, filter logic, dead-letter queues, mapping rejections, and un-replayed events.

### 6.3. Inspecting Sample Documents

Select representative IDs:

- New, old, and recently updated documents.
- Documents with null/missing fields.
- Documents containing arrays, nested objects, or multilingual fields.
- Documents with timestamps on timezone/day boundaries.
- Documents with large values, Unicode characters, or special strings.

Fetch directly:

~~~http
GET /orders-read/_doc/O-1001
~~~

Compare key fields against the source after applying identical transformation rules. You can canonicalize JSON and compute hashes at the application layer to compare batches of documents, excluding target-generated fields such as ingest timestamps or non-business metadata.

## 7. Verifying Mappings and Index Settings

Retrieve mappings:

~~~http
GET /orders-read/_mapping
~~~

Retrieve settings, including defaults if needed:

~~~http
GET /orders-read/_settings?include_defaults=true
~~~

Inspect fields affecting queries and sorting:

- `keyword`, `text`, numeric, `date`, `boolean`, `object`, or `nested` types.
- Multi-fields such as `name` and `name.keyword`.
- Analyzers, search analyzers, and normalizers.
- Date formats and timezone assumptions.
- `index`, `doc_values`, `ignore_above`, `null_value`.
- Dynamic mappings and dynamic templates.
- `_source`, routing, and field limits.
- `number_of_shards`, `number_of_replicas`, and allocation preferences.

If migration intentionally changed mappings, compare against the data contract rather than doing brittle line-by-line JSON diffs. Adding a field may be approved; changing `text` to `keyword` or `object` to `nested` can alter query results.

### 7.1. Wrong Mappings Cannot Always Be Fixed In Place

Elasticsearch allows adding fields and updating certain supported mapping parameters. You cannot arbitrarily change the type of an already-indexed field, such as `text` to `keyword` or `long` to `date`.

If a field type is wrong:

1. Create a new index with the correct mapping.
2. Reindex or rebuild the data.
3. Reconcile counts and sample documents.
4. Run golden queries.
5. Swap aliases per the cutover plan.

Do not attempt forced direct mapping updates where Elasticsearch prohibits them.

## 8. Verifying Index Templates, Component Templates, and Aliases

Upgrades or migrations can alter how templates merge, especially when multiple templates match the same pattern.

~~~http
GET /_index_template
~~~

~~~http
GET /_component_template
~~~

~~~http
GET /_alias
~~~

Verify:

- Index patterns match the intended index sets.
- Template priorities do not suffer unintended overrides.
- Component templates merge in the right order.
- Mappings/settings/aliases are inherited properly.
- Read and write aliases point to the right indices.
- `is_write_index`, filters, routing, and hidden flags are correct.
- Data stream templates have valid timestamp fields and data stream declarations.

### 8.1. Simulating Templates Before Creating New Indices

Simulate the resolved configuration:

~~~http
POST /_index_template/_simulate
{
  "index_patterns": ["orders-v2-*"],
  "composed_of": ["orders-settings", "orders-mappings"],
  "priority": 300
}
~~~

Simulation returns merged settings, mappings, aliases, and overlapping templates. It is a dry-run and writes nothing to the cluster.

### 8.2. Verifying Alias Cutover

If migration uses versioned indices like `orders-v1` and `orders-v2`, read/write aliases must switch per plan:

~~~http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "orders-v1",
        "alias": "orders-read"
      }
    },
    {
      "add": {
        "index": "orders-v2",
        "alias": "orders-read"
      }
    },
    {
      "remove": {
        "index": "orders-v1",
        "alias": "orders-write"
      }
    },
    {
      "add": {
        "index": "orders-v2",
        "alias": "orders-write",
        "is_write_index": true
      }
    }
  ]
}
~~~

This illustrates cutover once the system is ready to shift full traffic. In production, freeze or synchronize the write path, catch up CDC, and verify data before swapping aliases. Never run this snippet casually against live production indices.

## 9. Verifying Ingest Pipelines and Lifecycle

Pipelines may still exist while processors, scripts, or field mappings behave differently after upgrading.

~~~http
GET /_ingest/pipeline
~~~

Check critical pipelines:

- Pipeline IDs referenced in index settings/templates.
- Processor order and `on_failure` handlers remain intact.
- Script processors execute under the new runtime.
- Timestamps, timezones, `rename`/`remove`/`set`, and `grok` patterns produce right outputs.
- Final pipelines and default pipelines apply as expected.

Simulate a document through a pipeline:

~~~http
POST /_ingest/pipeline/orders-normalize/_simulate
{
  "docs": [
    {
      "_source": {
        "order_id": "O-1001",
        "created_at": "2026-11-29T10:15:00Z",
        "status": "paid"
      }
    }
  ]
}
~~~

Compare output against pre-upgrade golden inputs/outputs. Simulation verifies processor logic on sample payloads; still perform one real indexing test to confirm index/template-attached pipelines actually trigger.

### 9.1. Index Lifecycle Management

~~~http
GET /_ilm/status
~~~

~~~http
GET /orders-*/_ilm/explain
~~~

Confirm indices sit in expected lifecycle phases, rollover aliases/data streams match, policies have no errors, and actions are not stuck. Watch out for newly created indices inheriting wrong policies due to overlapping templates.

### 9.2. Snapshot Lifecycle Management

~~~http
GET /_slm/status
~~~

~~~http
GET /_slm/policy
~~~

Confirm snapshot schedules are active, the latest run succeeded, repositories are healthy, and retention does not prune required snapshots.

### 9.3. Transforms and Machine Learning Jobs

If using transforms or ML:

~~~http
GET /_transform/*/_stats
~~~

Confirm transforms are not stopped/failed, checkpoints advance, and destination indices receive new data. For ML jobs, check job/datafeed state, models or inference endpoints, and processes paused during upgrade.

## 10. Checking Deprecations and Archived Settings After Upgrading

Upgrade Assistant prepares for major upgrades by aggregating info from deprecation APIs/logs and related sources. Post-upgrade, continue inspecting deprecation warnings and archived settings:

~~~http
GET /_migration/deprecations
~~~

~~~http
GET /_migration/deprecations/orders-*
~~~

Warnings can flag cluster/index settings, APIs, or behaviors needing replacement in future versions. Categorize them:

- Warnings resolved prior to upgrade.
- New warnings triggered by live post-upgrade traffic.
- Warnings with no current impact but needing documentation.
- Config/template errors that could break future index creation or rollover.

Do not ignore warnings merely because the cluster is `green`. Cluster health does not check whether applications still call APIs or settings slated for removal.

## 11. Verifying Query Syntax and Mapping Semantics

A query may parse cleanly yet return wrong results if mappings or analyzers changed.

First, validate the query:

~~~http
POST /orders-read/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "PAID"
          }
        },
        {
          "range": {
            "created_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        }
      ]
    }
  }
}
~~~

The Validate Query API confirms query validity against indices/shards and provides an explanation. It does not prove the query returns accurate business data. Run real searches against known fixtures.

### 11.1. Golden Query Suite

Build a representative query list covering all major patterns:

| Group | Examples to Verify |
|---|---|
| Exact match | `term` on `keyword`, ID, status |
| Full-text | `match`, analyzers, synonyms, and language fields |
| Range | Numeric/date ranges, inclusive/exclusive bounds |
| Bool | `must`, `filter`, `should`, `must_not` |
| Nested | Nested objects, inner hits, and nested aggregations |
| Sort | Numeric/date/keyword sorting, missing values, and tie-breakers |
| Aggregation | `terms`, `date_histogram`, metrics, `cardinality` |
| Pagination | `from`/`size`, `search_after`, PIT if used |
| Suggestions | Completion, phrase/prefix suggesters if used |
| Vector/hybrid | kNN, filters, reranking, and hybrid scores if used |

Each test should record query, index/alias, user role, fixture data, expected result, and acceptance threshold.

### 11.2. Inspecting Search Responses

Example search requiring complete results:

~~~http
GET /orders-read/_search?allow_partial_search_results=false
{
  "track_total_hits": true,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "PAID"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "order_id": "asc"
    }
  ],
  "size": 20
}
~~~

In this example, `order_id` must be a sortable field, such as `keyword` or numeric with doc values. Never sort directly on a plain `text` field.

Inspect these response fields:

- `timed_out` must be `false` if the test requires complete results.
- `_shards.failed` must equal `0`.
- `hits.total.relation` should be `eq` when exact counts are expected and `track_total_hits` is enabled.
- `hits.total.value` matches the test expectation.
- Top IDs and order match golden results.
- Aggregation buckets and metrics match expected values.

HTTP 200 does not guarantee all shards returned results. Search can return partial results upon timeout or shard failure; always inspect response metadata.

### 11.3. Checking Relevance Without Comparing Absolute Scores

After an upgrade, `_score` values can shift due to segment changes, shard distribution, Lucene updates, or implementation changes. Do not enforce identical raw scores unless an explicit business contract requires it.

Instead, evaluate:

- Are top-k document IDs still relevant?
- Does result ordering preserve the search experience?
- Do Precision@k, Recall@k, or NDCG@k meet thresholds?
- Do queries miss any critical data segments or languages?
- Do synonyms, analyzers, and boosting still work?

If the application maintains a relevance benchmark, run the same query set and relevance judgments before and after upgrading. Small score shifts are acceptable if ranking quality holds; major top-result shifts require investigation.

## 12. Verifying Aggregations and Total Hits

Aggregations can change output if mappings, field cardinality, or shard topology change.

For every critical aggregation:

- Compare bucket keys and bucket ordering.
- Compare `doc_count` and metric values.
- Check `missing`/null value handling.
- Check whether `terms` aggregations drop buckets due to `shard_size` or `sum_other_doc_count`.
- Verify whether `cardinality` is approximate or exact as required.
- Verify `date_histogram` timezones, calendar intervals, and fixed intervals.

Do not equate `hits.total` with aggregation `doc_count`. Aggregations can run under post-filters or separate nested scopes.

## 13. Verifying Application and Client Compatibility

Upgrading Elasticsearch may require upgrading Java API Client, Spring Data Elasticsearch, Logstash, Beats, Elastic Agent, APM, connectors, and plugins.

Verify the inventory:

| Component | Verification |
|---|---|
| Java API Client | Version supports target server; requests/responses serialize cleanly |
| Spring Data Elasticsearch | Release train compatible with Spring Boot and server |
| Logstash/Beats/Elastic Agent | Output/input plugins compatible; pipelines run |
| Kafka connectors | Sink/source connectors support version and security mode |
| Elasticsearch plugins | Plugin versions match Elasticsearch nodes |
| Kibana | Version compatible with Elasticsearch and saved objects |
| APM/ML/Transforms | Jobs, ingest, and inference paths work |
| Custom scripts/tools | No removed APIs or altered semantics invoked |

Run smoke tests from the application's actual runtime. A `curl` command succeeding from an admin workstation does not prove production containers, pods, or service accounts can connect.

### 13.1. Application Smoke Tests

Test at a minimum:

1. Health check and cluster info.
2. Indexing a test document into an isolated index.
3. Getting a document by ID.
4. Searching documents through the read alias.
5. Updating a document and checking the result.
6. Deleting the test document.
7. Multi-item bulk requests.
8. Ingest pipelines and mapping conversions.
9. Retries on 429/timeout per policy.
10. Closing/reopening connection pools and verifying reconnect.

Never test create/update/delete directly on production data without isolated test fixtures and dedicated indices.

## 14. Verifying Authentication and Security Context

Call the authenticate API using the application's own credentials:

~~~http
GET /_security/_authenticate
~~~

Confirm the returned username/service account/API key owner, realm, and roles match expectations. Do not test only with a superuser account.

Check the current user's privileges:

~~~http
POST /_security/user/_has_privileges
{
  "cluster": [
    "monitor"
  ],
  "index": [
    {
      "names": ["orders-read"],
      "privileges": ["read", "view_index_metadata"]
    },
    {
      "names": ["orders-write"],
      "privileges": ["write", "create_doc"]
    }
  ]
}
~~~

Exact privileges depend on which APIs the application calls. A read-only search service should never receive `manage` or `all` just to work around permission errors. Test privileges per persona: search service, ingestion service, operator, backup service, and migration job.

### 14.1. Positive and Negative Authorization Tests

For each role:

- Permitted actions must succeed.
- Forbidden actions must return 403.
- Invalid credentials must be rejected.
- Out-of-scope tenants must be unreadable.
- Search aliases and backing indices must not accidentally widen data scope.

Test aliases, wildcards, data streams, and system indices if applications access them. Pay special attention to role mappings and API keys after migrating clusters.

## 15. Verifying TLS, Certificates, and Connectivity

Elasticsearch may be healthy while certain clients fail due to truststores, hostnames, certificate chains, or mTLS.

Inspect certificates managed by Elasticsearch:

~~~http
GET /_ssl/certificates
~~~

Check:

- Certificates are valid, match hostnames/SANs, and chain to CAs trusted by clients.
- HTTP TLS and transport TLS are properly configured.
- Clients load new truststores/CAs if certificates were rotated.
- Node-to-node transport preserves mutual TLS.
- Proxies/load balancers preserve SNI and hostnames.
- API keys/basic auth are sent over TLS.

Never set `ssl.verification_mode: none` just to pass a smoke test. That disables certificate verification and masks trust/hostname bugs needing resolution.

`/_ssl/certificates` does not list certificates sourced from the JRE's default SSL context. Always verify handshakes from the client's real runtime.

## 16. Verifying API Keys, Users, and Roles After Migration

API keys and users may reside in security indices or external identity providers. When migrating clusters:

- Check whether API keys remain valid or must be reissued.
- Do not assume old API key IDs/secrets transfer cleanly to a new cluster.
- Check expiration and rotation policies.
- Verify role descriptors, index privileges, application privileges, and run-as rules.
- Verify service account tokens or realm mappings.
- Revoke temporary migration credentials once finished.

Separate upgrade/migration operational credentials from runtime application credentials. After cutover, applications should retain only permissions needed for their normal workflows.

## 17. Verifying Snapshot Repositories and Restore Capability

A successful pre-upgrade snapshot does not guarantee the repository continues working post-upgrade. Verify the repository:

~~~http
GET /_snapshot
~~~

~~~http
POST /_snapshot/my_backup/_verify
~~~

Repository analysis tests read/write functionality and consistency in supported environments:

~~~http
POST /_snapshot/my_backup/_analyze
~~~

Repository analysis writes and reads back test data across multiple nodes. Run it only after rolling upgrade finishes and all nodes are on the target version. It can consume significant network bandwidth, storage, and I/O; run only within approved windows, starting with default parameters and scaling load cautiously. A passing run does not guarantee a repository can never fail, and the API's response format can change across versions.

### 17.1. Creating a Verification Snapshot

~~~http
PUT /_snapshot/my_backup/post-upgrade-smoke-2026-11-29?wait_for_completion=true
{
  "indices": "orders-read,products-read",
  "include_global_state": false
}
~~~

This example snapshots only the named data indices. If Elastic Stack configs need recovery, plan appropriate feature state/system index backups; never assume data index snapshots include all system configurations.

### 17.2. Testing Restore in an Isolated Scope

Test restoring one index under a temporary name:

~~~http
POST /_snapshot/my_backup/post-upgrade-smoke-2026-11-29/_restore
{
  "indices": "orders-read",
  "rename_pattern": "orders-read",
  "rename_replacement": "restore-check-orders",
  "include_global_state": false
}
~~~

After restoring:

- Check shard allocation and recovery.
- Count documents and compare samples.
- Run golden queries.
- Delete the temporary test index when finished.

Snapshots have version compatibility limits. Newer-version snapshots cannot be restored backward into older clusters. Elasticsearch does not support in-place downgrades; rollback usually requires standing up a cluster at the previous version and restoring a compatible pre-upgrade snapshot.

## 18. Verifying Post-Upgrade Performance

Measure at least two workload categories:

**Indexing:** documents/second, bulk size, ingest latency, refresh/merge time, rejected requests, write error rate.

**Search:** requests/second, p50/p95/p99 latency, timeouts, shard failures, cache behavior, query mix, and top slow queries.

Capture resources concurrently:

- CPU, load average, and disk I/O.
- JVM heap, old-gen usage, GC pauses, and allocation rate.
- Search/write thread pool active, queued, and rejected counts.
- Indexing pressure and circuit breaker trips.
- Segment counts, merge times, and refresh times.
- Free disk space and shard size distribution.

Fetch node stats:

~~~http
GET /_nodes/stats/jvm,fs,thread_pool,breaker,ingest,indices
~~~

Fetch index stats:

~~~http
GET /orders-read/_stats/indexing,search,store,segments,refresh,merge
~~~

Compare metrics over identical durations and workloads. Measurements immediately post-restart can reflect cold caches, recovery, or merge backlogs; allow warm-up and observe long enough before concluding.

### 18.1. Distinguishing Elasticsearch `took` from End-to-End Latency

`took` in Search responses measures how long Elasticsearch spent processing the request from when the coordinating node received the query until it was ready to send the response. It includes search thread pool wait time and distributed execution, but excludes client network transit, request/response serialization, and application processing time.

Therefore:

- Use `took` to track Elasticsearch server execution.
- Use APM/client metrics to track end-to-end latency.
- Compare p50, p95, and p99 rather than averages alone.
- Track timeouts and shard failures alongside latency.

### 18.2. Controlled Use of the Profile API

~~~http
GET /orders-read/_search
{
  "profile": true,
  "query": {
    "match": {
      "description": "mountain bike"
    }
  }
}
~~~

The Profile API reveals time spent in query/collector components per shard. It adds substantial overhead and omits network latency, queue wait time, and coordinating-node result merging. Use it only to debug specific queries, never in overall load benchmarks.

## 19. Benchmarking with Representative Workloads

Elasticsearch Rally is a benchmarking tool using tracks to define datasets and workloads. You can run the same track before and after upgrading or build custom tracks matching production workloads.

A good benchmark needs:

1. Equivalent dataset and document counts.
2. Recorded index settings, shard counts, and replica counts.
3. Dedicated warm-up before the measurement phase.
4. Matching concurrency and throughput targets.
5. Separate indexing-only, search-only, and mixed workloads.
6. Captured latency distributions, throughput, and errors.
7. Multiple runs to detect variance.
8. Results tagged with hardware, JVM, version, and configuration.

Never cite a public benchmark on different hardware as proof your cluster is faster. Benchmarks must reflect your own data, queries, and infrastructure.

## 20. Checking Regressions and Setting Acceptance Gates

Before upgrading, establish pass/fail thresholds:

| Category | Example Acceptance Criterion |
|---|---|
| Version | 100% of nodes run the target version |
| Cluster | Zero unassigned primaries; replicas meet target redundancy |
| Recovery | No abnormal recoveries or prolonged relocations |
| Data | Counts match checkpoints and partitions within allowed tolerance |
| Mapping | No unplanned field/type/analyzer drift |
| Query | Golden tests pass; shard failures = 0; `timed_out` = false |
| Relevance | NDCG@k/Recall@k stay above business thresholds |
| Security | Service accounts hold exact roles; negative tests return 403 |
| TLS | Certificate chain and hostnames verified |
| Snapshot | Repository verify/analysis and restore tests pass |
| Performance | p95/p99 and throughput stay within SLO/regression budget |
| Operations | ILM/SLM, pipelines, transforms, alerts, and integrations work |

Specific numbers must be defined by product/ops teams per SLO. Never apply one generic threshold to all clusters.

## 21. Canary Traffic and Phased Cutover

When upgrading to a new cluster or reindexing into a new index, ramp traffic incrementally:

1. Run internal smoke tests.
2. Shift a controlled subset of read requests to the new read alias.
3. Compare old/new results in shadow mode if architecture allows.
4. Monitor latency, error rate, shard failures, and relevance.
5. Ramp traffic percentages across defined gates.
6. Switch write alias or CDC sink once target catches up.
7. Monitor post-cutover and maintain the planned rollback path.

If dual-writing, define ordering, retries, idempotency, and partial failure handling between both clusters. Two writes succeeding in two places do not form an atomic transaction.

## 22. Rollback Plans and Downgrade Limits

Elasticsearch does not support downgrading an upgraded cluster back to an older version by swapping binaries. Once upgrade starts, metadata or index state may become incompatible with the prior version.

A rollback plan should specify:

- Rollout stop conditions.
- Who holds authority to call rollback.
- Which snapshot serves as the pre-upgrade recovery point.
- Which version the old cluster is rebuilt on.
- Whether the snapshot is compatible for restoring into that cluster.
- How DNS/endpoints/aliases/application configs revert to the old cluster.
- How writes occurring after the snapshot and prior to rollback are handled.
- How audit logs and cutover-window data are preserved.

If writes occurred on the new cluster, restoring an old snapshot can lose new writes. Have a replay/dual-write/outbox mechanism or reconciliation process so data is never silently dropped.

Do not delete the old cluster or snapshot before the rollback window ends and acceptance is signed off.

## 23. Post-Upgrade Failure Runbooks

### 23.1. Red Cluster or Unassigned Primaries

1. Identify affected indices/shards.
2. Run allocation explain.
3. Check dropped nodes, disk watermarks, tiers, awareness, and version mismatches.
4. Inspect recovery status and logs.
5. Never force-allocate a stale primary without understanding data loss risk.
6. If safe recovery is impossible, execute the verified snapshot/recovery plan.

### 23.2. Mismatched Counts or Sample Documents

1. Lock source watermark and target checkpoint.
2. Check CDC/reindex tasks and DLQs.
3. Compare counts by tenant/date/status.
4. Locate missing/extra IDs.
5. Check mapping rejections, ingest pipelines, and filters.
6. Replay/reindex missing items ordered by `source_version`.
7. Rerun reconciliation before opening traffic.

### 23.3. Queries Returning Different Results

1. Save request and response metadata.
2. Inspect mappings/analyzers/normalizers.
3. Validate the query.
4. Run against a small fixture.
5. Verify target aliases/indices.
6. Compare query rewrite/profile output if needed.
7. Adjust the query or migrate mappings via a new index if old mappings cannot change in place.

### 23.4. 401/403 After Cutover

1. Call authenticate with the service's credentials.
2. Inspect role and API key descriptors.
3. Run `has_privileges` API with exact index/cluster actions.
4. Check aliases, wildcards, and tenant filters.
5. Check certificates/trust if connection errors happen before auth.
6. Grant least-privilege permissions and re-run negative tests.

### 23.5. Performance Regression

1. Compare workloads and cache warm-up state.
2. Check recovery/relocation/merge backlogs.
3. Inspect node stats, thread pools, JVM, and disk.
4. Separate indexing and search benchmarks.
5. Profile a representative slow query.
6. Isolate whether the change stems from version, mapping, shard count, or config.
7. Shed traffic or roll back per gate if SLOs are breached.

## 24. Lab Exercise: Post-Upgrade Cluster Acceptance

### Objective

Create a repeatable post-upgrade verification suite capturing data, query, security, and performance evidence.

### Prerequisites

- A staging cluster before and after upgrade, or a migrated target cluster.
- A test index `orders` behind alias `orders-read`.
- A registered snapshot repository.
- Separate credentials for operator and application service.
- A fixture/golden query suite.
- Baseline workload metrics.

### Step 1: Verify Versions and Health

~~~http
GET /
~~~

~~~http
GET /_cat/nodes?v=true&h=name,node.role,version,uptime
~~~

~~~http
GET /_cluster/health?wait_for_status=green&timeout=5m
~~~

Record node versions, cluster status, and unassigned shard count.

### Step 2: Reconcile Data

~~~http
POST /orders-read/_count
{
  "query": {
    "match_all": {}
  }
}
~~~

~~~http
GET /orders-read/_mapping
~~~

~~~http
GET /orders-read/_settings?include_defaults=true
~~~

Compare counts against source checkpoints, and check mappings and sample IDs.

### Step 3: Run Golden Query

~~~http
GET /orders-read/_search?allow_partial_search_results=false
{
  "track_total_hits": true,
  "query": {
    "term": {
      "status": "PAID"
    }
  },
  "size": 10
}
~~~

Record top IDs, total hits, aggregation values, `took`, `timed_out`, and `_shards.failed`.

### Step 4: Verify Security

~~~http
GET /_security/_authenticate
~~~

~~~http
POST /_security/user/_has_privileges
{
  "index": [
    {
      "names": ["orders-read"],
      "privileges": ["read"]
    }
  ]
}
~~~

Run the same test with application credentials and verify forbidden actions are still denied.

### Step 5: Verify Snapshots

~~~http
POST /_snapshot/my_backup/_verify
~~~

If the lab allows, take a snapshot and restore it into a temporary index to verify recoverability.

### Step 6: Measure Performance

~~~http
GET /_nodes/stats/jvm,fs,thread_pool,breaker,ingest,indices
~~~

Run the baseline workload and compare throughput, p95/p99 latency, errors, heap/GC, and rejected requests.

### Expected Outcome

- Node versions match and cluster is stable.
- Zero lost primary shards or critical data.
- Counts and sample documents match source checkpoints.
- Mappings, templates, aliases, and lifecycles are accurate.
- Golden queries and relevance checks meet thresholds.
- Application credentials work with exact privileges.
- TLS verified from real runtimes.
- Snapshot repository passes verification and restore.
- Performance stays within SLO or regression budget.
- Acceptance evidence recorded and traffic-open decision made.

## 25. Post-Upgrade Acceptance Checklist

- [ ] All Elasticsearch nodes run the target version.
- [ ] Plugins and ingest components are compatible.
- [ ] Cluster health meets defined target level.
- [ ] Zero unassigned primary shards remain.
- [ ] Replicas and recoveries reach target redundancy.
- [ ] No unexplained pending tasks or prolonged recoveries remain.
- [ ] Indices/data streams/aliases are complete with right write targets.
- [ ] Document counts reconciled at matching source checkpoint.
- [ ] Sample documents and hash/field checks pass.
- [ ] Mappings/settings/templates have no unplanned drift.
- [ ] Ingest pipeline simulation and real indexing pass.
- [ ] ILM/SLM/transform/ML jobs continue operating.
- [ ] Deprecations and archived settings classified.
- [ ] Golden queries have zero timeouts and zero shard failures.
- [ ] Aggregations, pagination, and relevance meet thresholds.
- [ ] Java/Spring Data/Logstash/Beats/Agent/Kibana clients compatible.
- [ ] Application authentication and role privileges accurate.
- [ ] Negative authorization tests pass.
- [ ] TLS chain, hostname, certificate expiry, and client trust pass.
- [ ] Snapshot repository verify/analysis and restore test pass.
- [ ] Indexing/search performance meets SLO.
- [ ] Monitoring, dashboards, alerts, and external integrations work.
- [ ] Rollback path and write reconciliation rehearsed.
- [ ] Baselines, logs, API responses, and test results archived.

## 26. References

- [Plan your upgrade](https://www.elastic.co/docs/deploy-manage/upgrade/plan-upgrade) — component inventory, staging testing, cluster stability, indexing/search performance, snapshots, and authentication.
- [Prepare to upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade) — breaking changes, archived settings, plugin compatibility, snapshots, and deprecation logs.
- [Upgrade Assistant](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade/upgrade-assistant) — deprecation sources, compatibility issues, and required privileges.
- [Upgrade Elasticsearch](https://www.elastic.co/docs/deploy-manage/upgrade/deployment-or-cluster/elasticsearch) — rolling upgrades, node versions, shard allocation, and recovery.
- [Troubleshoot upgrades](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-upgrades) — mixed-version, quorum, startup, and shard allocation issues.
- [Cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health) — green/yellow/red and wait-for health.
- [Explain shard allocation API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-allocation-explain) — reasons shards are unassigned.
- [Get mapping API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-get-mapping) — mappings of indices/data streams.
- [Simulate index template API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-simulate-template) — testing template merge and overlap.
- [Search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search) — query responses, total hits, timeouts, and shard failures.
- [Validate query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-validate-query) — validating syntax and query explanations.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — analyzing query execution and Profile API limits.
- [Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore) — snapshot compatibility, restore, and feature states.
- [Check user privileges API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-security-has-privileges) — checking cluster/index/application privileges.
- [Authenticate API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-security-authenticate) — verifying user, roles, and authentication realm.
- [Get SSL certificates API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ssl-certificates) — inspecting certificates used by Elasticsearch.
- [Get node statistics API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-stats) — JVM, filesystem, thread pool, breaker, ingest, and index stats.
- [Get index statistics API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-stats) — primary/total index statistics.
- [Get a compact list of indices API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-indices) — index counts, deleted documents, shard, and store-size summary.
- [Get a compact list of nodes API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-nodes) — node versions, roles, and overall status.
- [Analyze a snapshot repository API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-analyze) — verifying read/write behavior and performance of a snapshot repository.
- [Get deprecation information API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-migration-deprecations) — detecting cluster/node/index features in use that may change or be removed.
- [Get transform stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-transform-get-transform-stats) — status, health, and checkpoints of transforms.
- [Explain the lifecycle state API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ilm-explain-lifecycle) — phase, action, step, and errors for each ILM-managed index.
- [Get SLM status API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-slm-get-status) — Snapshot Lifecycle Management operational status.
- [Get SLM policy API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-slm-get-lifecycle) — policies and latest snapshot outcomes.
- [Elasticsearch Rally](https://esrally.readthedocs.io/) — benchmarking workloads with tracks and comparing results.

APIs, permissions, and compatibility depend on Elasticsearch version and deployment type. Before applying the checklist to production, consult version-specific documentation, keep reproducible baselines, and open full traffic only once acceptance gates are confirmed.
