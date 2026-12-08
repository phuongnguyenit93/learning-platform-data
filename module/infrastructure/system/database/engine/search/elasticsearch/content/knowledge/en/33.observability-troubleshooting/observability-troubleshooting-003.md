# Search Slow Log, Indexing Slow Log, and Server Logs

When Elasticsearch is slow, an overall latency metric alone is rarely enough to pinpoint the cause. A search request may spend time on the coordinator, wait in a thread pool, execute a query on a shard, fetch documents, transfer data over the network, or wait for the application to process the response. Bulk indexing can slow down due to queues, mappings, ingest pipelines, disk I/O, refreshes, merges, or replicas. The right logs help narrow the investigation scope and connect node-level activity to application requests.

Elasticsearch has multiple log types tailored to different questions. The search slow log records search processing time on each shard; the indexing slow log captures slow document indexing operations; the server log records node operational events, warnings, and errors. In versions/deployments that support query logging, the query log provides coordinator-side search request timing and covers multiple query languages. These log types complement one another; no single log should be treated as complete evidence for the entire request path.

## 1. Distinguishing Elasticsearch Log Types

| Log Type | Recording Scope | Used to Answer |
| --- | --- | --- |
| Search slow log | Query phase and fetch phase duration on each shard | Which shard is slow? Is the query or fetch phase taking time? |
| Indexing slow log | Individual document indexing operations exceeding threshold on an index | Which document/index has slow write operations? |
| Query log | Coordinator-side query request duration, if supported by version/deployment | How long did the overall search request take, by which user and query? |
| Server log | Runtime events, cluster coordination, nodes, shards, transport, and errors | What is happening inside a node or the cluster? |
| Deprecation log | Usage of deprecated APIs, settings, or behaviors | What needs to be fixed before a major version upgrade? |
| Audit log | Authentication, authorization, and security events | Who was allowed or denied performing which action? |

Slow logs only record operations exceeding a threshold. They do not measure the full latency seen by the client. For example, a request might wait a long time in a queue before execution, or lose time on the network and application side, while individual shards still execute faster than the slow log threshold. Query logging, in supported versions, records request duration measured by Elasticsearch on the coordinator, helping close part of this gap.

## 2. Search Slow Log

The search slow log helps detect shards with slow query or fetch processing. Elasticsearch evaluates timing at the shard level and logs the two phases separately:

- **Query phase:** the shard executes the query, computes scores, selects top documents, and prepares result metadata.
- **Fetch phase:** the shard retrieves document contents for selected hits to return to the coordinator.

A distributed search request can produce multiple slow log entries across multiple shards. The sum of entry durations does not necessarily equal client request time because shards execute in parallel, the coordinator merges results, and requests incur queue/network overhead.

### 2.1. Configuring Search Slow Log Thresholds

Search slow logs are configured via index settings. Thresholds have four severity levels from least to most verbose: `warn`, `info`, `debug`, `trace`. By default, all thresholds are `-1`, meaning slow logging is disabled.

Example enabling logs for query and fetch phases on index `orders-2026.11`:

```http
PUT orders-2026.11/_settings
{
  "index.search.slowlog.threshold.query.warn": "10s",
  "index.search.slowlog.threshold.query.info": "5s",
  "index.search.slowlog.threshold.query.debug": "2s",
  "index.search.slowlog.threshold.query.trace": "500ms",
  "index.search.slowlog.threshold.fetch.warn": "1s",
  "index.search.slowlog.threshold.fetch.info": "800ms",
  "index.search.slowlog.threshold.fetch.debug": "500ms",
  "index.search.slowlog.threshold.fetch.trace": "200ms",
  "index.search.slowlog.include.user": true
}
```

These values are examples illustrating threshold ordering. Choose thresholds based on your baseline and investigation goals. Setting thresholds too low on high-traffic indices can cause log volume to surge and add load to nodes and the log collection pipeline.

`index.search.slowlog.include.user: true` instructs Elasticsearch to include `user.*` and `auth.type` metadata in entries when authentication details are available. This helps trace service accounts or users issuing queries, though identity fields must be protected in centralized logging systems.

### 2.2. Reading the Search Slow Log

Search slow logs are written under loggers corresponding to the query or fetch phase, typically named `index.search.slowlog.query` and `index.search.slowlog.fetch`. A JSON entry may contain fields such as:

```json
{
  "@timestamp": "2026-11-29T10:15:20.123Z",
  "log.level": "WARN",
  "log.logger": "index.search.slowlog.query",
  "elasticsearch.cluster.name": "orders-prod",
  "elasticsearch.node.name": "es-data-02",
  "elasticsearch.slowlog.message": "[orders-2026.11][2]",
  "elasticsearch.slowlog.took": "2.4s",
  "elasticsearch.slowlog.took_millis": 2400,
  "elasticsearch.slowlog.search_type": "QUERY_THEN_FETCH",
  "elasticsearch.slowlog.total_shards": 1,
  "elasticsearch.slowlog.total_hits": "100 hits",
  "elasticsearch.slowlog.id": "orders-api:request-8f2a",
  "elasticsearch.slowlog.source": "{\"query\":{\"term\":{\"status\":\"paid\"}}}",
  "user.name": "svc-orders-api",
  "user.realm": "native"
}
```

This is a normalized illustrative example, not a guarantee that every version emits all fields with this exact structure. Read raw JSON from your actual cluster and inspect logger, `took`, index/shard, query source, opaque ID, and user metadata if present.

If the query phase is slow, investigate query selectivity, mapping/analyzers, shard count, segments, caches, aggregations, and CPU. If the fetch phase is slow, examine hit count, `_source` size, stored fields, doc values, network transfer, page cache, and response size. Also compare request `size`, `from`, sorting, and returned fields.

### 2.3. Enabling Search Slow Log for New Indices

Slow log thresholds are index settings. For indices created continuously on a daily or rollover basis, put them in an index template so new indices inherit the configuration automatically.

```http
PUT _index_template/orders-slowlog-template
{
  "index_patterns": ["orders-*"],
  "priority": 200,
  "template": {
    "settings": {
      "index.search.slowlog.threshold.query.warn": "10s",
      "index.search.slowlog.threshold.query.info": "5s",
      "index.search.slowlog.threshold.fetch.warn": "1s",
      "index.search.slowlog.include.user": true
    }
  }
}
```

Check existing templates to avoid overwriting settings or creating templates with conflicting priorities. Templates only affect indices created after the template takes effect; existing indices must be updated separately using the Update Index Settings API.

### 2.4. Viewing and Disabling Search Slow Log Thresholds

Read current settings:

```http
GET _all/_settings?expand_wildcards=all&filter_path=*.settings.index.*.slowlog
```

Disable enabled thresholds by resetting them to `-1`:

```http
PUT orders-2026.11/_settings
{
  "index.search.slowlog.threshold.query.warn": "-1",
  "index.search.slowlog.threshold.query.info": "-1",
  "index.search.slowlog.threshold.query.debug": "-1",
  "index.search.slowlog.threshold.query.trace": "-1",
  "index.search.slowlog.threshold.fetch.warn": "-1",
  "index.search.slowlog.threshold.fetch.info": "-1",
  "index.search.slowlog.threshold.fetch.debug": "-1",
  "index.search.slowlog.threshold.fetch.trace": "-1"
}
```

After completing an investigation, turn off temporary thresholds to avoid unnecessary logging. Keep settings in a template only if your organization intentionally wants continuous monitoring on specific critical indices.

## 3. Indexing Slow Log

The indexing slow log records document indexing operations exceeding a threshold. Unlike the search slow log, which separates query and fetch phases, the indexing slow log uses `index` thresholds for indexing operations.

Example enabling logs for index `orders-2026.11`:

```http
PUT orders-2026.11/_settings
{
  "index.indexing.slowlog.threshold.index.warn": "10s",
  "index.indexing.slowlog.threshold.index.info": "5s",
  "index.indexing.slowlog.threshold.index.debug": "2s",
  "index.indexing.slowlog.threshold.index.trace": "500ms",
  "index.indexing.slowlog.include.user": true,
  "index.indexing.slowlog.source": "1000",
  "index.indexing.slowlog.reformat": true
}
```

`index.indexing.slowlog.include.user` adds `user.*` and `auth.type` when authentication info is available. `index.indexing.slowlog.source` specifies how many characters of `_source` are logged. By default, Elasticsearch logs the first 1,000 characters. Set `false` or `0` to omit source; set `true` to log the entire source regardless of size.

Do not log full `_source` in production without evaluating sensitive data and storage volume. Documents may contain emails, phone numbers, addresses, business tokens, or personal data. Only increase character limits during a controlled investigation window and ensure appropriate log access controls.

`index.indexing.slowlog.reformat` defaults to `true`, formatting the source into a single log line. Setting `false` preserves the original document formatting, which can create multiline entries and complicate log parsing/shipping.

### 3.1. Indexing Slow Log Is Not a Bulk API Latency Log

The indexing slow log records per-document operations on an index. A Bulk API request can contain many documents, succeed partially, and incur additional time at the client, coordinator, queue, or network. A slow bulk request does not necessarily generate an indexing slow log entry matching the full bulk duration.

When bulk latency increases, correlate:

- Per-item timing and errors in the Bulk API response.
- Indexing slow logs to identify slow document/shard operations.
- The `write` thread pool and its queues/rejections.
- Indexing pressure, ingest pipelines, mappings, and dynamic fields.
- Refreshes, translogs, merges, replicas, and disk I/O.
- `X-Opaque-Id` or request IDs in application logs to correlate requests with Elasticsearch activity.

### 3.2. Disabling Indexing Slow Log

Reset thresholds to `-1`; you can also set `source` to `false` to ensure document sources are not logged:

```http
PUT orders-2026.11/_settings
{
  "index.indexing.slowlog.threshold.index.warn": "-1",
  "index.indexing.slowlog.threshold.index.info": "-1",
  "index.indexing.slowlog.threshold.index.debug": "-1",
  "index.indexing.slowlog.threshold.index.trace": "-1",
  "index.indexing.slowlog.source": false
}
```

## 4. Logger Levels and Where Slow Logs Are Stored

Index settings determine which operations are slow enough to emit an event at a given level. Logger configuration determines whether events at that level are written to a file. Both layers must align.

Elasticsearch uses Log4j 2. In the default configuration, slow log loggers are set to `TRACE` so that events emitted by thresholds can be written to disk. If a logger is raised to `WARN`, `INFO`, `DEBUG`, and `TRACE` entries will be filtered out even when index settings specify those thresholds.

Slow logs are written to separate JSON files inside the node's log directory, typically with suffixes:

- Search: `*_index_search_slowlog.json`.
- Indexing: `*_index_indexing_slowlog.json`.

Actual filenames and paths depend on cluster name, `path.logs`, distribution, and logging configuration. Under the default configuration, files roll by size; current Elastic Docs describe default slow log rolling at 1 GB with up to four backup files. Verify `log4j2.properties` for your exact installation before assuming rotation policies.

### 4.1. Why Not Modify Log4j2 Arbitrarily?

Elastic recommends keeping the default Log4j 2 configuration packaged with Elasticsearch. Manually editing appenders, layouts, or rollover settings can drop logs, change schemas, or complicate upgrades.

Only edit `log4j2.properties` when there is a clear requirement for storage paths, rotation, or layouts and after testing in a matching environment. If you only need to adjust verbosity for one logger, prefer dynamic logger levels when appropriate.

### 4.2. Dynamically Updating Logger Levels

You can change logger levels via the Cluster Settings API using the `logger.` prefix. Example enabling `DEBUG` for shard recovery during an investigation:

```http
PUT _cluster/settings
{
  "transient": {
    "logger.org.elasticsearch.indices.recovery": "DEBUG"
  }
}
```

The logger name must match the exact package/class being investigated. Enable `DEBUG` or `TRACE` only per specific guidance, for short intervals, while monitoring log volume. Do not filter out `INFO` or higher levels cluster-wide, as doing so can lose critical diagnostic context during incidents.

Restore the default level after investigating:

```http
PUT _cluster/settings
{
  "transient": {
    "logger.org.elasticsearch.indices.recovery": null
  }
}
```

Setting `null` clears the transient override so the logger reverts to its default or lower-precedence configuration. If you used `persistent`, clear it in the corresponding scope.

## 5. Query Logging: Overall Search Request Perspective

In versions/deployments supporting query logging, Elasticsearch can write an entry for each eligible query request. According to current Elastic documentation, this feature is marked Stack Preview as of Elasticsearch 9.4+ and is unavailable on Serverless; availability may vary by version. Confirm availability in your version and deployment type documentation before using it.

Query logging can capture Query DSL, ES|QL, EQL, and SQL; current docs also list PromQL under its own rollout status. Unlike slow logs, the query log measures request duration at the coordinator and can include query text, index expressions, user, `X-Opaque-Id`, trace ID, and error details. The query log does not record indexing operations.

### 5.1. Enabling Query Logging When Supported

Example configuration via Cluster Settings API:

```http
PUT _cluster/settings
{
  "persistent": {
    "elasticsearch.querylog.enabled": true,
    "elasticsearch.querylog.threshold": "1s",
    "elasticsearch.querylog.include.user": true,
    "elasticsearch.querylog.include.system_indices": false
  }
}
```

`elasticsearch.querylog.enabled` turns the feature on. `elasticsearch.querylog.threshold` limits logged requests by duration; set a value greater than 0 to log only requests meeting or exceeding the threshold. Setting threshold to 0 makes every request eligible and can generate massive log volume. `include.user` controls user metadata; `include.system_indices` controls logging queries targeting only system indices.

Query logs are written on coordinator nodes into `*_querylog.json` files. Logging is asynchronous to minimize query execution overhead, though if request volume exceeds logging capacity some entries may be dropped. If drops or high volume occur, raise the threshold to retain only diagnostically valuable queries.

### 5.2. How Query Logs Differ from Slow Logs

| Criterion | Search Slow Log | Query Log |
| --- | --- | --- |
| Timing measured | Shard-level query/fetch phases | Request-level measured by Elasticsearch at the coordinator |
| Query scope | Search operations supported by slow logs | Query DSL, ES|QL, EQL, SQL, and others depending on version |
| Indexing scope | No | No |
| Configuration | Index-level, split query/fetch, multiple threshold levels | Cluster-level, one primary threshold |
| Entry count | Potentially multiple entries per request (per shard) | One entry per request at the coordinator |
| Limitations | Does not fully show queue/network/client delays | Does not measure full client round-trip across network and application processing |
| Availability | Stack deployments supporting slow logs | Version/deployment dependent; currently marked Preview 9.4+ in reference docs |

For search, query logging is a more unified direction when supported by your environment. The search slow log remains useful for inspecting shard-level query/fetch phases and is essential when running versions that do not support query logging. The indexing slow log remains necessary for slow write operations.

### 5.3. Disabling Query Logging After Investigation

```http
PUT _cluster/settings
{
  "persistent": {
    "elasticsearch.querylog.enabled": false
  }
}
```

If `transient` was used instead of `persistent`, clear the setting in the same scope. Verify cluster settings and confirm the query log file stops growing outside the expected window.

## 6. Server Logs

Server logs record Elasticsearch process activity. They are the primary source for investigating nodes failing to start, cluster formation, master elections, shard allocation, recovery, transport, circuit breakers, plugin errors, JVM warnings, and other operational events.

### 6.1. JSON Logs and Elastic Common Schema

Modern Elasticsearch versions use JSON logging following the Elastic Common Schema (ECS) for most logs. Each entry is typically a JSON object with fields such as:

Since Elasticsearch 8.0, server JSON logs follow ECS; slow logs and deprecation logs no longer emit plaintext versions. If legacy pipelines parse plaintext or pre-8.0 custom schemas, update parsers and mappings before upgrading. Server logs can still use plaintext depending on configuration, though ECS JSON should be preferred for standardization.

| Field | Meaning |
| --- | --- |
| `@timestamp` | Log emission timestamp |
| `log.level` | Severity level (`INFO`, `WARN`, `ERROR`, etc.) |
| `log.logger` | Logger emitting the message |
| `message` | Log message content |
| `ecs.version` | ECS schema version |
| `service.name` | Service name per schema |
| `elasticsearch.cluster.name` | Cluster name |
| `elasticsearch.node.name` | Node name |
| `process.thread.name` | Thread emitting the log |
| `error.type`, `error.message`, `error.stack_trace` | Error details if present |

Truncated server log example:

```json
{
  "@timestamp": "2026-11-29T10:15:20.123Z",
  "log.level": "WARN",
  "log.logger": "org.elasticsearch.cluster.routing.allocation",
  "message": "High disk watermark exceeded on node [es-data-02]",
  "service.name": "elasticsearch",
  "elasticsearch.cluster.name": "orders-prod",
  "elasticsearch.node.name": "es-master-01",
  "process.thread.name": "elasticsearch[es-master-01][clusterApplierService#updateTask][T#1]"
}
```

This example illustrates ECS structure, not a fixed message emitted by all versions. When a log includes an exception, the JSON object may span multiple lines because the stack trace is written as a subsequent JSON array. Collectors must support this format and should not assume every physical line is always a standalone JSON document.

### 6.2. Common Event Categories

| Category | Example Scenario | Signals to Look For |
| --- | --- | --- |
| Startup/configuration | Node fails to start | Invalid settings, invalid JVM options, plugin errors, file permissions |
| Cluster coordination | Node cannot join or master churns repeatedly | Discovery, voting configuration, network partition, cluster UUID |
| Shard allocation | Unassigned shards or repeated relocations | Disk watermarks, allocation deciders, tiers, node roles |
| Recovery | Peer or snapshot recovery fails | Repository, network, disk, shard corruption, recovery throttling |
| Indexing | Mapping exception, rejected execution | Mapping, ingest pipeline, write thread pool, indexing pressure |
| Search | Search rejections, timeouts, breakers | Search queue, CPU, heap, query, shard fan-out |
| Transport/network | Node disconnects or request timeouts | TLS, firewall, DNS, network latency, connection resets |
| JVM/resource | GC pauses, OOM, native thread failure | Heap, native memory, thread count, container limits |
| Security | Authentication/authorization errors | Realm, certificates, roles, API keys, audit events |

Read server logs for a specific time window and node. An error logged on a coordinator may originate from another shard node; search for the same request ID, task ID, shard ID, or timestamp across related nodes.

### 6.3. Locating Logs by Deployment Type

Log paths depend on the deployment method:

- **Self-managed:** typically under `path.logs` in node configuration; filenames depend on cluster name and Log4j2 configuration.
- **Docker:** logs may be written to stdout/stderr for collection by the container runtime or logging driver.
- **Kubernetes/ECK:** container logs can be inspected via Kubernetes tools and collected via Elastic Agent/Fluent Bit or your organization's pipeline.
- **Elastic Cloud:** use the deployment's Logs and metrics/monitoring section and observability tools provided by the service.

Never assume all deployments share identical file paths or filesystem access. Before writing a collector, verify the actual log source, format, rotation, retention, and access method.

## 7. Deprecation Logs and Upgrade Preparation

The deprecation log records messages when applications use deprecated APIs or features. It is an essential source for major version upgrade preparation because currently functional APIs may be removed in the next version.

Elasticsearch writes deprecation messages into the log directory. The `CRITICAL` level usually indicates features scheduled for removal in the next major version; `WARN` indicates less urgent warnings that may be removed in the future. Read exact structure and severity definitions for your version.

Deprecation remediation workflow:

1. Collect deprecation logs from all nodes and environments.
2. Group by API, logger, index, application, and caller.
3. Identify target version and replacement features.
4. Update clients/applications or configurations and deploy to staging.
5. Run integration tests and confirm the messages disappear.
6. Re-monitor in production prior to upgrading.

Do not disable deprecation logging just to keep logs clean; fix the underlying usage of deprecated features. Use Upgrade Assistant if provided by your environment for additional pre-upgrade checks.

## 8. Centralized Log Collection and Analysis

In multi-node clusters, SSHing into individual nodes to search logs is inefficient. Ship server logs, slow logs, query logs, and deprecation logs to a centralized system using Elastic Agent, Filebeat, Logstash, or your organization's observability platform.

Reference collection flow:

```mermaid
flowchart LR
    A[Elasticsearch nodes] --> B[Log shipper]
    C[Applications / API Gateway] --> B
    B --> D[Central logging]
    D --> E[Parse ECS and enrich]
    E --> F[Search and dashboards]
    E --> G[Alerts and incident response]
```

### 8.1. Filebeat Filestream Example

This example collects server JSON logs and slow log JSON files from a self-managed node. Update paths per actual `path.logs` and adjust patterns to match active filenames:

```yaml
filebeat.inputs:
  - type: filestream
    id: elasticsearch-server
    paths:
      - /var/log/elasticsearch/*_server.json
    parsers:
      - ndjson:
          target: ""
          add_error_key: true

  - type: filestream
    id: elasticsearch-slowlog
    paths:
      - /var/log/elasticsearch/*_index_*_slowlog.json
    parsers:
      - ndjson:
          target: ""
          add_error_key: true
```

Slow logs and server logs may have different rotation or compression rules. Test that the collector handles actively written files, rotated files, gzipped files, and multiline exceptions properly. For Docker/Kubernetes, collect stdout/stderr rather than reading node files directly.

### 8.2. Normalizing and Preserving Context

Fields to preserve or enrich during ingest:

- Cluster name/UUID, node name/ID, host, and deployment.
- UTC timestamp, log level, logger, message, and stack trace.
- Index, shard, phase, duration, and query source if available.
- User, realm, and auth type if enabled and permitted by policy.
- `X-Opaque-Id`, trace ID, task ID, and parent task ID.
- Dataset or log category to distinguish server, search slow, indexing slow, query, and deprecation logs.

Keep raw events so they can be reparsed if schemas evolve. Avoid mapping every field as `text`; timestamp, duration, log level, index, user, and node fields need appropriate mappings for filtering, sorting, and aggregations.

### 8.3. Monitoring Collectors and Log Loss

A dashboard showing recent logs does not prove all nodes are shipping logs. Monitor:

- Expected node count vs. nodes actively shipping events.
- Timestamp of the newest event per node and dataset.
- Collector errors, backpressure, retries, registry/state, and parse errors.
- Disk space on source nodes and destination storage.
- Rotation/retention, file read permissions, TLS, and authentication.
- Event count discrepancies between source and destination where measurable.

Create alerts when a node stops shipping logs beyond an acceptable threshold. In particular, during cluster incidents, log shippers must not silently stall due to full disks or unreadable files.

## 9. Correlating Logs with Requests and Tasks

To tie slow logs to application logs, clients should pass a unique `X-Opaque-Id` per request or business operation. Elasticsearch automatically includes the opaque ID in relevant logs, including search slow logs and query logs in supported versions. For query logs, a trace ID may also appear if supplied by the client and supported by the environment.

Example request:

```http
POST orders-*/_search
X-Opaque-Id: orders-api:request-8f2a
Content-Type: application/json

{
  "size": 20,
  "query": {
    "term": {
      "status": "paid"
    }
  }
}
```

Opaque ID values must not contain tokens, passwords, emails, or personal data. Gateways and application logs should also record request IDs to investigate errors that occur before requests reach Elasticsearch.

Task IDs link requests to child tasks or background operations. During investigations, combine logs with the Task Management API, thread pools, node hot threads, and cluster health instead of relying on a single log message.

## 10. Diagnostic APIs Supporting Log Analysis

### 10.1. Checking Slow Log Settings

```http
GET _all/_settings?expand_wildcards=all&filter_path=*.settings.index.*.slowlog
```

### 10.2. Checking Thread Pools

```http
GET _cat/thread_pool?v&s=t,n&h=type,name,node_name,pool_size,active,queue,rejected,completed
```

Rising queues and rejections can indicate overloaded nodes or workloads exceeding processing capacity. Cross-check with slow logs to determine whether heavy operations are the cause or merely a symptom.

### 10.3. Viewing Hot Threads

```http
GET _nodes/hot_threads
```

Hot threads show which threads are consuming CPU or stuck in an execution path at sampling time. It does not identify a specific request on its own; correlate timestamps, node, thread name, and the Task Management API.

### 10.4. Viewing Running Tasks

```http
GET _tasks?human=true&detailed=true
GET _tasks?human=true&detailed=true&actions=indices:*search*
GET _tasks?human=true&detailed=true&actions=indices:*write*
```

Look for tasks with high `running_time_in_nanos`, executing node, action, and status. Some query types such as ES|QL, EQL, or SQL represent tasks differently; use the APIs and documentation corresponding to the query type under investigation.

### 10.5. Viewing Cluster Health and Node Stats

```http
GET _cluster/health?pretty
GET _cat/nodes?v&s=cpu:desc
GET _nodes/stats/jvm,process,os,thread_pool,indices
```

Correlate heap/GC, CPU, filesystem, thread pools, indexing/search metrics, and shard status. If logs report allocation errors, use allocation explain to identify the decider preventing shard assignment.

### 10.6. Using the Profile API Appropriately

Once a specific problematic query is identified, the Profile API breaks down query component timings on shards. Profiling adds overhead and alters execution behavior, so it is best suited for investigating representative queries in staging or during controlled checks. Do not use Profile results as routine production latency measurements.

## 11. Search Task Watchdog and Automatic Hot Threads

Some Elasticsearch versions provide the Search Task Watchdog to log hot threads when search tasks run too long. The watchdog can monitor coordinator tasks and shard-level search operations; this feature may be disabled by default.

Settings commonly documented under Search Settings:

| Setting | Role |
| --- | --- |
| `search.task_watchdog.enabled` | Enables/disables the watchdog |
| `search.task_watchdog.coordinator_threshold` | Task threshold on the coordinator |
| `search.task_watchdog.data_node_threshold` | Search task threshold on data nodes |
| `search.task_watchdog.interval` | Inspection interval |
| `search.task_watchdog.cooldown_period` | Minimum interval between log entries on a node |

Example enabling the watchdog and choosing investigation thresholds:

```http
PUT _cluster/settings
{
  "persistent": {
    "search.task_watchdog.enabled": true,
    "search.task_watchdog.coordinator_threshold": "5s",
    "search.task_watchdog.data_node_threshold": "5s",
    "search.task_watchdog.interval": "1s",
    "search.task_watchdog.cooldown_period": "30s"
  }
}
```

Verify exact setting values for your version. Overly short intervals or low thresholds can increase observability overhead and generate heavy log volume while the cluster is already overloaded. The watchdog is a supporting signal; combine it with query/slow logs, tasks, thread pools, and metrics.

## 12. Workflow for Investigating Slow Searches

When users report rising search latency, follow this sequence:

1. Identify request ID, endpoint, start time, and target index/data stream.
2. Compare client latency with gateway and Elasticsearch request duration.
3. If query logging is available, find the entry by opaque ID, user, index, duration, and outcome.
4. If query logging is unavailable, use the search slow log to identify shards and query/fetch phases exceeding thresholds.
5. Check the number of queried shards, shards with abnormal times, and handling nodes.
6. Correlate thread pool queues/rejections, hot threads, task duration, CPU, heap/GC, disk, and network.
7. If the query phase is slow, examine Query DSL, filter selectivity, aggregations, sorting, mappings, analyzers, and shard distribution.
8. If the fetch phase is slow, examine `_source`, stored fields, hit count, doc values, response size, and page cache.
9. Run the Profile API with a representative query in an appropriate environment to inspect query components.
10. Document changes, validate with benchmarks using matching data/load, and disable temporary logging/watchdog after investigating.

Do not blame a query solely because it appeared in the slow log. Slow logs report operations exceeding thresholds; the node may be slow due to shared CPU, disk, or queue contention. Compare against baselines and metrics from the same timestamp.

## 13. Workflow for Investigating Slow Indexing

When bulk/indexing throughput drops:

1. Capture request IDs/opaque IDs and check per-request Bulk API timings on the client.
2. Inspect Bulk responses to identify failed, retried, or rejected items.
3. Check the indexing slow log on the relevant index to identify slow document operations.
4. Check the `write` thread pool queue/rejections and indexing pressure.
5. Examine ingest pipelines, mapping updates, dynamic fields, analyzers, and document size.
6. Check refresh interval, translog, segment merges, replica count, disk I/O, and recovery.
7. Inspect node hot threads and server logs for mapping errors, circuit breakers, disk watermarks, or transport issues.
8. Test adjustments to batch size/concurrency or pipelines in staging and measure throughput, latency, and rejections.
9. Disable source logging or raise thresholds once sufficient evidence has been gathered.

Indexing slow logs do not replace throughput and backpressure metrics. Monitor documents/second, bytes/second, rejected operations, bulk latency, queues, and disk/merge activity.

## 14. Managing Log Volume and Sensitive Data

Slow logs and query logs can contain query text, user metadata, index names, opaque IDs, and sometimes document sources. This information can expose data schemas, personal data, or business logic.

Apply these principles:

- Enable only the thresholds and events required for your investigation.
- Avoid `index.indexing.slowlog.source: true` in production unless a clear protection plan exists.
- Do not leave request body logging or query logging at threshold 0 enabled long-term without evaluating volume.
- Restrict log read permissions separately; do not grant broad permissions equivalent to business index read access.
- Use TLS when shipping logs and encrypt storage per policy.
- Configure retention, rollover, and archiving; monitor disk capacity.
- Mask or strip sensitive fields in pipelines when required by policy, while retaining raw evidence in controlled storage if needed.
- Synchronize clocks across Elasticsearch, gateways, applications, and centralized logging.

Logging consumes CPU, disk I/O, and storage. When a node is already overloaded, enabling `DEBUG`/`TRACE` or low thresholds across all indices can worsen an incident. Increase verbosity incrementally and monitor impact.

## 15. Common Issues

### Threshold Set but No Slow Logs Appear

Verify the threshold is not `-1`, the logger level permits that severity, operations actually exceed the threshold, and requests hit the configured index/node. Confirm log paths, file rotation, and collectors.

### Slow Logs Exist, Yet Client Latency Is Much Higher

Slow logs measure shard-level time. Check the coordinator, queues, network, response transfer, proxies, and clients. If supported by your version, use query logging to observe coordinator request duration; still compare against client-side timings.

### Indexing Slow Log Captures Too Much Document Source

Check `index.indexing.slowlog.source`. Set it to `false` or `0` to disable source logging, reduce character limits, or enable it only for a brief investigation window. Audit permissions and retention for already generated logs.

### Missing INFO/DEBUG Entries Despite Configured Thresholds

Check whether `index.search.slowlog` or `index.indexing.slowlog.index` loggers are set to a higher level. Index thresholds and Log4j logger levels are two independent filters.

### Server Log Shows Only Generic Errors Without Root Cause

Search the same timestamp on peer nodes; inspect node IDs, tasks, shards, thread pools, and hot threads. Enable `DEBUG` only for the specific logger once the suspect component is narrowed down.

### JSON Parse Errors After Shipping Logs

Check multiline exception stack traces, file rotation, gzip handling, and NDJSON parsers. Retain raw events and test pipelines with both normal entries and exception entries.

### Deprecation Logs Spiking Before Upgrade

Group messages by API/logger and caller; fix the client or configuration; confirm the corresponding events disappear in staging. Do not ignore them just because requests still succeed.

## 16. Operational Checklist

- [ ] Distinguish search slow log, indexing slow log, query log, server log, deprecation log, and audit log.
- [ ] Enable search slow logs separately for query and fetch phases when investigating shards.
- [ ] Enable indexing slow logs for problematic indices; pick thresholds matching baseline.
- [ ] Remember that indexing slow logs record document operations, not full Bulk API request durations.
- [ ] Check Log4j logger levels and output paths if thresholds are enabled but logs are missing.
- [ ] Place slow log thresholds in index templates when they must apply to newly created indices.
- [ ] Use query logging when supported by version/deployment and full request duration is needed.
- [ ] Keep server logs at INFO or higher; enable DEBUG/TRACE selectively and temporarily.
- [ ] Collect ECS JSON, preserve raw events, and monitor log shippers/rotation.
- [ ] Use opaque IDs, trace IDs, and task IDs to correlate logs with requests and nodes.
- [ ] Monitor thread pools, tasks, hot threads, node stats, and cluster health alongside logs.
- [ ] Restrict source/query bodies, enforce log access control, and configure retention.
- [ ] Remediate deprecation logs before major version upgrades.
- [ ] Disable temporary diagnostic logging once sufficient evidence has been collected.

## References

- [Elastic Docs: Slow query and index logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs)
- [Elastic Docs: Slow log settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/slow-log)
- [Elastic Docs: Query logging in Elasticsearch](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/query-logs)
- [Elastic Docs: Operational logging](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration)
- [Elastic Docs: Elasticsearch Log4j configuration](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/elasticsearch-log4j-configuration-self-managed)
- [Elastic Docs: Update Elasticsearch logging levels](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/update-elasticsearch-logging-levels)
- [Elastic Docs: Elasticsearch deprecation logs](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/elasticsearch-deprecation-logs)
- [Elastic Docs: Search settings and task watchdog](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings)
- [Elastic Docs: Task queue backlog](https://www.elastic.co/docs/troubleshoot/elasticsearch/task-queue-backlog)

Slow logs show which processing phase exceeded thresholds at the shard or index level; query logs, when supported, show coordinator-side search request duration; server logs explain node state and errors. Combining these sources with request IDs, tasks, thread pools, and metrics helps pinpoint true bottlenecks, measure change impact, and avoid excessive logging while the cluster is under load.
