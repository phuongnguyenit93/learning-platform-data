# Retention, Downsampling, and Time-Series Data

## Lesson Objectives

In the **Index Lifecycle** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, time-series data is continuously recorded from servers, applications, IoT devices, payment systems, or observability platforms. Document counts grow over time while the operational value of older data declines for many queries. Retaining every raw sample at original granularity forever increases storage capacity, replica overhead, snapshot duration, and management burden.

Elasticsearch provides mechanisms to manage the data lifecycle:

- **Retention:** determines how long data is kept and when an index becomes eligible for deletion.
- **Downsampling:** combines multiple samples across a time interval into lower-granularity aggregated data.
- **Time Series Data Streams (TSDS):** a model for storing time-series data with timestamps, dimensions, and metric fields.
- **Index Lifecycle Management (ILM):** automatically rolls over, transitions phases, downsamples, and deletes indices by policy.
- **Data tiers and snapshots:** places data according to access frequency, cost, and retention requirements.

After this lesson, you will be able to:

1. Distinguish index-level retention from per-event retention deadlines.
2. Explain data streams, backing indices, and rollover.
3. Design mappings for time-series dimensions and metrics.
4. Choose rollover intervals based on time and shard size.
5. Design ILM policies with hot, warm, and delete phases.
6. Select downsampling intervals and understand what information is preserved.
7. Identify limitations when querying downsampled data.
8. Monitor lifecycle execution and troubleshoot stuck policies.
9. Combine retention with snapshots, data tiers, and compliance requirements.
10. Integrate ingest/search workflows with Java or Spring Data Elasticsearch.

Examples use the Elasticsearch REST API in Kibana Dev Tools. ILM downsampling and TSDS have version, mapping, and index-state requirements. Verify version-specific cluster documentation before deploying to production.

## 1. Why is data lifecycle management needed?

### 1.1. Time-series data grows continuously

A metrics system might record CPU, memory, request counts, and latency every 10 seconds. With 1,000 hosts, 4 metrics per host, and 6 samples per minute per metric, document volume grows rapidly with host count and time.

As data grows:
- Primary and replica shards consume more disk.
- Snapshots grow larger and take longer.
- Recovery after incidents takes longer.
- Search must manage many old segments and indices.
- Storage costs for rarely queried data rise.

Not all data requires the same granularity throughout its entire lifecycle.

### 1.2. Data value changes with age

Example for infrastructure metrics:

| Data age | Typical purpose | Appropriate granularity |
|---|---|---|
| 0–7 days | Incident investigation, spike inspection | Raw samples, high resolution |
| 7–30 days | Hourly trend comparisons | Aggregated by 1 hour |
| 30–180 days | Long-term reporting | Aggregated by day |
| Beyond 180 days | End of operational need | Delete or archive per policy |

These milestones are only examples. Security logs, financial transactions, and compliance data may require longer retention or be prohibited from routine deletion.

### 1.3. Three concepts to keep distinct

- **Retention** determines whether data is still kept.
- **Downsampling** reduces data points by aggregating multiple samples.
- **Rollover** closes the current backing index and creates a new backing index for ongoing writes.

Rollover does not delete data. Downsampling is not retention. Retention does not automatically produce aggregated data. A policy can coordinate all three into a complete lifecycle.

### 1.4. Lifecycle diagram

```mermaid
flowchart LR
    A["Write metric samples"] --> B["Hot: raw data"]
    B --> C["Rollover"]
    C --> D["Warm: downsample hourly"]
    D --> E["Retain aggregated data"]
    E --> F["Delete: retention expired"]
    F --> G["Delete backing index"]
```

Each backing index progresses through phases according to its age. Once an index rolls over, ILM processes the old index while the new write index continues ingesting incoming data.

## 2. Data streams and backing indices

### 2.1. What is a data stream?

A data stream is an abstraction for append-only data, commonly used for timestamped logs, metrics, and events. Applications write documents to the data stream name, while Elasticsearch manages an underlying set of backing indices.

Example data stream names:

```text
metrics-production
logs-api
traces-service
```

When writing:

```http
POST /metrics-production/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "service.name": "catalog-api",
  "cpu.usage": 0.42
}
```

Elasticsearch writes the document to the current backing index of the data stream. Applications do not need to pick daily index names manually.

### 2.2. Backing index

A backing index is a physical index storing a portion of a data stream's documents. Names typically look like:

```text
.ds-metrics-production-2026.11.29-000001
.ds-metrics-production-2026.11.30-000002
```

Actual names are generated by Elasticsearch and can change upon rollover. Applications should write and read via the data stream or alias, never hard-code backing indices.

### 2.3. Rollover

Rollover creates a new backing index when the current index meets conditions on age, size, or document count.

Example conditions:
- The index has existed for 1 day.
- A primary shard exceeds 30 GB.
- Document count hits a chosen threshold.

Rollover bounds index size, keeps shards manageable, and establishes natural boundaries for ILM to process older indices.

### 2.4. Data streams vs. regular indices

| Characteristic | Regular index | Data stream |
|---|---|---|
| Purpose | General documents | Time-ordered append-only data |
| Writing | Write to a specific index | Write via stream name |
| Physical layout | Single index or alias | Multiple backing indices |
| Rollover | Alias/ILM or manual actions | Built-in stream rollover |
| Timestamp | Optional per mapping | Mandatory timestamp field by convention |
| Retention | Usually managed per index | Can apply lifecycle across backing indices |

Data streams suit continuous incoming data. If you frequently update or delete individual documents by ID, a regular index may be more suitable.

### 2.5. Data streams and index templates

A data stream is created from an index template declaring `data_stream`. The template defines mappings and settings for new backing indices.

When mappings or settings must change, update the template so subsequently created backing indices use the new configuration. Updating a template does not automatically alter mappings on existing backing indices; migration or reindexing is needed to change older data.

## 3. Time Series Data Streams (TSDS)

### 3.1. What is TSDS?

A Time Series Data Stream is a data stream configured in time-series mode. It is optimized for data containing:
- A timestamp identifying measurement time.
- Dimensions identifying the series or measured entity.
- Metric fields containing measured values.

For example, a CPU series for host `node-01` in service `catalog-api` is identified by dimensions `host.name` and `service.name`. Each timestamp can hold a `cpu.usage.pct` value.

### 3.2. Timestamp

The timestamp field is typically `@timestamp` mapped as `date`. The timestamp indicates when the event occurred, not when the document was indexed.

Distinguish:
- Event time: when the metric was measured.
- Ingest time: when the data arrived at Elasticsearch.
- Index creation time: when the backing index was created.

These three times can differ when data arrives late or is backfilled.

### 3.3. Dimensions

Dimensions identify a time series. Examples:
- `host.name`
- `service.name`
- `cloud.region`
- `device.id`
- `container.name`

Dimensions are typically mapped with `time_series_dimension: true`. Combining dimensions uniquely identifies a specific series.

Avoid putting high-cardinality, non-identifying values into dimensions, such as `request.id` or a fresh UUID per event. High cardinality inflates series counts and increases storage and indexing costs.

### 3.4. Metrics

Metric fields hold measured values. With TSDS, mappings can tag fields with `time_series_metric` to declare semantics:

- `gauge`: measured values that can go up or down, such as CPU usage, temperature, or memory utilization.
- `counter`: cumulative counters, such as requests or bytes processed; values generally increase over time and may reset.
- `position`: positional data under supported semantics.
- `histogram`: histogram data following supported structures.

Choose the metric type matching the data. Do not map every number as `gauge` when the data is actually a `counter` or `histogram`.

### 3.5. Dimensions vs. metrics

| Field | Role | Example mapping |
|---|---|---|
| `host.name` | Dimension | `keyword` + `time_series_dimension` |
| `service.name` | Dimension | `keyword` + `time_series_dimension` |
| `cloud.region` | Dimension | `keyword` + `time_series_dimension` |
| `cpu.usage.pct` | Gauge | `double` + `time_series_metric=gauge` |
| `requests.total` | Counter | `long` + `time_series_metric=counter` |
| `@timestamp` | Timestamp | `date` |

Dimensions distinguish series; metrics aggregate values over time.

### 3.6. Why is TSDS helpful for downsampling?

When downsampling, Elasticsearch needs to know which fields identify a series and which fields are metrics to aggregate. TSDS mappings provide these semantics.

If dimension/metric fields are declared incorrectly, aggregated data may misrepresent business meaning. Design mappings before ingesting large data volumes.

## 4. Retention and ways to manage retention duration

### 4.1. Index-level retention

ILM typically deletes indices when they reach age in the delete phase. With data streams, that means backing indices are deleted as whole units.

Example:
- Backing index A holds data from day 1 to day 2.
- Backing index B holds data from day 2 to day 3.
- When A reaches retention age, ILM deletes all of A.

You cannot use the ILM delete phase to selectively delete individual old documents inside a backing index.

### 4.2. Retention is not necessarily individual event age

An important detail: ILM phase `min_age` is measured by index lifecycle age, typically anchored to rollover time for rolled-over indices or index creation time when not rolled over. It does not compare `@timestamp` per document to delete individual events at exact ages.

Example:
- A backing index rolls over after holding nearly 24 hours of data.
- Warm phase begins 7 days after rollover.
- Delete phase begins 90 days after rollover.

The first and last events in the backing index can span almost a full day. Thus, actual retention per event varies within the rollover window.

### 4.3. Choosing rollover windows for retention precision

If approximate daily retention suffices, daily rollover may work well. If tighter retention bounds are required, shrink the rollover window, recognizing it creates more indices.

Trade-offs:
- Frequent rollover: tighter retention precision, more small backing indices.
- Infrequent rollover: fewer indices, wider retention variance and potentially larger indices.
- Size-based rollover: handles uneven loads, though rollover timing shifts with volume.

Choose based on compliance bounds and operational overhead.

### 4.4. Per-document retention

If a requirement mandates deleting each event exactly 30 days after `@timestamp`, index-level ILM is not precise enough when one backing index spans multiple days.

Options to consider:
- Partition indices into smaller time windows.
- Run a controlled timestamp-based cleanup job.
- Design data stream retention according to features supported in your version.
- Store data in a system with native per-document TTL/expiration if required.

Delete By Query can remove documents by range, though running it routinely on large indices is costly and impacts indexing/merges. Do not treat it as a free TTL mechanism.

### 4.5. Retention, snapshots, and legal hold

Automated retention must not destroy data required under regulations. Before a policy deletes data:
- Confirm legal/business retention periods.
- Check snapshot archives if needed.
- Handle legal holds or investigation requests.
- Verify whether data exists in backups/other replicas.
- Define restore procedures and snapshot retention limits.

Snapshots do not replace retention policies. Snapshots create restorable backups; deleting indices and deleting snapshots are separate operations.

## 5. Index Lifecycle Management (ILM)

### 5.1. What is ILM?

Index Lifecycle Management manages index lifecycles via policies. A policy consists of phases and actions.

Common phases:
- `hot`: index receives writes or frequent queries.
- `warm`: data changes rarely, mostly read.
- `cold`: data accessed less often.
- `frozen`: data very rarely accessed, optionally via searchable snapshots depending on setup.
- `delete`: deletes the index upon retention expiry.

Not every deployment needs all phases. A small metrics stream might only use hot, warm, and delete.

### 5.2. ILM and data tiers

Data tiers allocate shards by hardware role:
- `hot` tier prioritizes fast indexing and queries.
- `warm` tier optimizes storage for read-mostly data.
- `cold` tier prioritizes lower storage cost.
- `frozen` tier can read data from searchable snapshots.

ILM coordinates phase transitions and tier migrations. Check node roles, allocation, and snapshot licensing/configuration before using cold/frozen.

### 5.3. Common actions

| Action | Purpose |
|---|---|
| `rollover` | Create a new index/backing index |
| `set_priority` | Adjust recovery priority |
| `readonly` | Block writes to old indices |
| `forcemerge` | Merge segments once data stops changing |
| `downsample` | Aggregate TSDS to lower resolution |
| `allocate`/`migrate` | Route shards by tier or node attributes |
| `searchable_snapshot` | Use snapshots to serve searches on appropriate tiers |
| `delete` | Delete the index |

Valid actions depend on phase and Elasticsearch version. Not every action is allowed in every phase.

### 5.4. Phase age

`min_age` is the earliest time an index can enter a phase. Once met, ILM still needs time to run actions and the cluster needs adequate resources.

For rolled-over indices, phase age is typically measured from rollover time. Hence warm `min_age` 7d and delete `min_age` 90d are measured from that index's rollover, not from when the first document was created.

### 5.5. Rollover and multi-threshold conditions

A policy can specify multiple rollover conditions. When any condition hits its threshold, the index can roll over.

Example:
- `max_age`: `1d`.
- `max_primary_shard_size`: `30gb`.

The size condition prevents oversized shards during traffic spikes. The age condition ensures rollover even during low traffic.

Do not pick `max_primary_shard_size` from total index size alone; it is a per-primary-shard threshold. Estimate shard count and per-shard volume to choose sensibly.

## 6. Downsampling

### 6.1. What is downsampling?

Downsampling lowers time resolution by grouping multiple samples in an interval into an aggregated record.

Example CPU data recorded every 10 seconds:

```text
09:00:00  20%
09:00:10  24%
09:00:20  22%
09:00:30  35%
09:00:40  28%
...
```

After 1-hour downsampling, the system stores summary statistics for that hour instead of every 10-second sample. This reduces stored documents while continuing to support long-term trend queries.

### 6.2. Does downsampling lose information?

Yes. Downsampling is a lossy aggregation. After compaction:
- Individual raw samples cannot be reconstructed.
- Short spikes may only appear via min/max if supported by the metric.
- Exact ordering of samples within an interval is lost.
- Queries at finer resolution than the interval cannot recreate raw data.

Therefore, retain raw data long enough before downsampling.

### 6.3. Choosing a fixed interval

Downsampling uses fixed intervals such as:
- `1m`
- `5m`
- `1h`
- `1d`

Select intervals based on the questions you need to answer:
- Incident investigation: small intervals.
- Hourly dashboards: `1h` interval.
- Long-term reporting: `1d` interval.

Target intervals must be compatible with existing resolution and Elasticsearch requirements. Do not use calendar intervals like `1M` when an action requires fixed intervals. Verify interval-multiple constraints on your running version.

### 6.4. Downsampling and metric types

For `gauge`, downsampling stores summary statistics such as `min`, `max`, `sum`, and `value_count` to support lower-resolution aggregate queries. Averages can be derived from `sum` and `count`.

For `counter` and other metric types, Elasticsearch applies semantics suited to the metric type. Understand counter resets, histograms, and input structures before deciding how to query results. Do not interpret every metric as a gauge.

### 6.5. Dimensions are preserved

Dimensions identifying a series are retained in downsampled data so hosts, services, regions, or devices stay distinct.

Example:
- `node-01` / `catalog-api`
- `node-02` / `catalog-api`
- `node-01` / `search-api`

Hourly downsampling still keeps these series separate. If dimensions are missing or mis-mapped, results can unintentionally merge distinct sources.

### 6.6. Choosing intervals by query need

| Question | Suggested interval to benchmark |
|---|---|
| CPU spikes in the last 15 minutes | Raw or 10s |
| Hourly CPU trends over a month | 1h |
| Daily load comparisons over a quarter | 1d |
| Multi-year monthly overview | 1d or longer interval per storage model |

These values are starting points. If short-spike investigation is needed, do not discard raw data too early.

### 6.7. Downsampling is not plain compression

Compression reduces storage representation while preserving logical contents. Downsampling alters the dataset by aggregating multiple samples.

You can use both compression and downsampling:
- Compression optimizes segment storage.
- Downsampling reduces data point counts.
- Retention deletes data upon expiry.

## 7. Designing an ILM policy for TSDS

### 7.1. Sample lifecycle

A simple policy:

| Phase | Condition | Action |
|---|---|---|
| Hot | Active writes | Roll over at 1 day or 30 GB/primary shard |
| Warm | 7 days after rollover | Downsample to 1 hour |
| Delete | 90 days after rollover | Delete backing index after lifecycle |

In this model, the data stream continues writing to a new write backing index while ILM handles older backing indices independently.

### 7.2. Creating the ILM policy

Create the policy:

```http
PUT /_ilm/policy/metrics-retention-008
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_age": "1d",
            "max_primary_shard_size": "30gb"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "downsample": {
            "fixed_interval": "1h"
          }
        }
      },
      "delete": {
        "min_age": "90d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

A policy is only configuration. It has no effect on indices until attached via a matching index template or index settings.

### 7.3. Explaining the policy

Hot phase:
- Index receives new data.
- Rolls over upon hitting `max_age` or `max_primary_shard_size`.
- A new write backing index continues receiving events.

Warm phase:
- Starts when the index reaches 7 days in lifecycle age.
- Downsamples TSDS data to a 1-hour fixed interval.
- Aggregated data remains available for trend queries.

Delete phase:
- When the index reaches 90 days in lifecycle age, ILM deletes it.
- If longer retention is needed, adjust delete age and verify snapshots/legal holds.

The downsample action applies only to eligible time-series indices meeting Elasticsearch requirements. Do not attach this policy to regular log indices lacking TSDS mappings expecting the action to parse fields automatically.

### 7.4. Another policy for non-TSDS logs

For regular logs, use rollover and delete without downsampling:

```http
PUT /_ilm/policy/log-retention-008
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_age": "1d",
            "max_primary_shard_size": "40gb"
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Do not apply downsampling to logs simply because logs have a timestamp. Downsampling requires time-series semantics and valid metric mappings.

## 8. Creating a TSDS index template

### 8.1. Mappings and settings

Create an index template for the data stream:

```http
PUT /_index_template/metrics-ts-template-008
{
  "index_patterns": ["metrics-ts-008*"],
  "data_stream": {},
  "template": {
    "settings": {
      "index.mode": "time_series",
      "index.routing_path": [
        "host.name",
        "service.name",
        "cloud.region"
      ],
      "index.lifecycle.name": "metrics-retention-008"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "host.name": {
          "type": "keyword",
          "time_series_dimension": true
        },
        "service.name": {
          "type": "keyword",
          "time_series_dimension": true
        },
        "cloud.region": {
          "type": "keyword",
          "time_series_dimension": true
        },
        "cpu.usage.pct": {
          "type": "double",
          "time_series_metric": "gauge"
        },
        "memory.used.bytes": {
          "type": "long",
          "time_series_metric": "gauge"
        },
        "requests.total": {
          "type": "long",
          "time_series_metric": "counter"
        }
      }
    }
  }
}
```

The template attaches the ILM policy to new backing indices and sets `index.mode` to `time_series`. Dimensions use `keyword` in this example; metrics use numeric types with metric semantics.

### 8.2. Why does routing_path match dimensions?

`routing_path` specifies which dimensions distribute series across shards. Selected fields must align with dimensions declared in mappings.

Routing ensures data for the same series distributes consistently. However, adding too many dimensions to the routing path can inflate cardinality and affect shard balance.

### 8.3. Creating the data stream

Once the template exists:

```http
PUT /_data_stream/metrics-ts-008
```

Verify:

```http
GET /_data_stream/metrics-ts-008
```

The response lists the data stream and its backing indices. Verify the template applied correctly before ingesting high data volumes.

### 8.4. Writing sample data

Write a few samples:

```http
POST /metrics-ts-008/_doc
{
  "@timestamp": "2026-11-29T09:00:00Z",
  "host.name": "node-01",
  "service.name": "catalog-api",
  "cloud.region": "ap-southeast-1",
  "cpu.usage.pct": 0.35,
  "memory.used.bytes": 4294967296,
  "requests.total": 1200
}
POST /metrics-ts-008/_doc
{
  "@timestamp": "2026-11-29T09:00:10Z",
  "host.name": "node-01",
  "service.name": "catalog-api",
  "cloud.region": "ap-southeast-1",
  "cpu.usage.pct": 0.42,
  "memory.used.bytes": 4311744512,
  "requests.total": 1210
}
POST /metrics-ts-008/_doc
{
  "@timestamp": "2026-11-29T09:00:20Z",
  "host.name": "node-01",
  "service.name": "catalog-api",
  "cloud.region": "ap-southeast-1",
  "cpu.usage.pct": 0.38,
  "memory.used.bytes": 4328521728,
  "requests.total": 1225
}
```

Data is illustrative only. In production, counters require consistent semantics, including handling process resets/restarts.

### 8.5. Checking mappings and documents

```http
GET /metrics-ts-008/_mapping
GET /metrics-ts-008/_search
{
  "size": 10,
  "sort": [
    { "@timestamp": "asc" }
  ]
}
```

Check:
- `@timestamp` is `date`.
- Dimension fields have `time_series_dimension`.
- Metric fields have `time_series_metric`.
- The data stream has a backing index.
- The ILM policy is attached to the backing index.

### 8.6. Inspecting the template before scaling out

Read the saved template:

```http
GET /_index_template/metrics-ts-template-008
```

If the cluster supports simulating index templates, use the simulate API to preview the final resolved configuration before creating the data stream. Specifically check template priority and component templates if multiple templates share overlapping patterns.

## 9. Downsampling in ILM

### 9.1. Why must rollover happen first?

Downsampling should not run on an active write index receiving data. Rollover creates a new backing index for the write stream so the old backing index becomes a lifecycle target.

ILM runs actions based on phase state and conditions. Hence the policy must roll over before downsampling.

### 9.2. Downsample action

Basic configuration:

```json
{
  "downsample": {
    "fixed_interval": "1h"
  }
}
```

The ILM downsample action applies to eligible time-series indices. Elasticsearch generates aggregated data per interval, preserving dimension and metric semantics for historical queries.

Do not treat the downsample action as an ingest processor. It is a lifecycle action operating on rolled-over indices.

### 9.3. Multiple granularity levels

You can design:
- Raw: retain raw samples in the hot phase.
- Hourly: downsample to `1h` upon entering warm.
- Daily: if needed, reduce resolution further in a later stage after verifying multi-stage downsampling support on your cluster version.
- Delete: delete upon retention expiry.

Each reduction in granularity discards additional detail. Before deploying multi-tier downsampling, benchmark query results and check interval compatibility.

### 9.4. Do not downsample too early

If downsampling runs after just a few minutes, short spikes or anomalies may lack enough detail for investigation. Base warm `min_age` on:
- Typical investigation windows needed by operations teams.
- Incident detection cycles.
- Reporting needs.
- SLAs and compliance.
- Raw storage cost.

### 9.5. Querying downsampled data

After downsampling, queries by timestamp and dimensions still serve long-term trends. However, results reflect interval summaries rather than individual raw samples.

For example, an hourly dashboard should clearly indicate data represents hourly aggregates. Never label downsampled data as raw measurements.

### 9.6. Downsampling and averages

For gauges, aggregated records may store `sum` and `value_count`. Averages can be calculated from total sum divided by sample count; never average pre-computed bucket averages if buckets contain different sample counts.

Example:
- Bucket A: sum 100, count 10, average 10.
- Bucket B: sum 300, count 30, average 10.
- Combined average must be `(100 + 300) / (10 + 30) = 10`.

For metrics needing percentiles, histograms, or distributions, verify metric types and retained aggregate structures. Do not assume all raw percentiles can be accurately reconstructed after downsampling.

## 10. Monitoring ILM and troubleshooting

### 10.1. Checking ILM status

Check the ILM service:

```http
GET /_ilm/status
```

Check the data stream and backing indices:

```http
GET /_data_stream/metrics-ts-008
```

List indices:

```http
GET /_cat/indices/.ds-metrics-ts-008-*?v
```

After retrieving backing index names from the data stream, inspect lifecycle execution:

```http
GET /.ds-metrics-ts-008-*/_ilm/explain
```

The explain response reports phase, action, step, phase transition timestamps, and errors if the policy stopped.

### 10.2. Stuck policies

Common causes:
- Cluster lacks nodes matching tier allocation.
- Disk watermarks or shard allocation issues.
- Snapshot repository unavailable.
- Mappings fail downsampling requirements.
- Index is still the write index.
- Action fails due to incompatible configuration/version.
- ILM service is stopped or cluster state is unhealthy.

Read the step and error in explain before retrying. Do not delete indices or edit policies arbitrarily just to clear `ERROR` status.

### 10.3. Retrying a lifecycle step

Once the root cause is fixed, Elasticsearch provides a retry operation for indices in `ERROR`. Verify the API and privileges for your running version, then retry the specific index.

Do not retry repeatedly while the underlying cause remains unresolved; the action will keep failing and prolong recovery.

### 10.4. Updating an active policy

ILM policies can be updated. Managed indices continue under their attached policy and phase execution; phase/action changes must be understood in light of Elasticsearch's policy versioning and cached phase definition mechanics.

After editing a policy, check explain to verify indices actually follow the intended configuration. Never assume editing policy JSON immediately reverses actions that already ran.

### 10.5. Late-arriving data

An event with an old `@timestamp` may arrive after its corresponding backing index rolled over or downsampled. Determine:
- Whether late events are accepted into the current write index.
- Whether historical indices need backfilling.
- Whether TSDS index time bounds/routing permit that timestamp.
- Whether downsampled data must be rebuilt from raw sources.

For critical late-arriving events, keep raw sources or build a dedicated backfill workflow rather than expecting lifecycle to retroactively fix existing aggregates.

## 11. Data Stream Lifecycle and ILM

### 11.1. Data Stream Lifecycle

Elasticsearch includes Data Stream Lifecycle for managing data stream lifecycles with simpler retention settings in supported versions.

This mechanism suits cases where the main requirement is automatically retaining/deleting data stream data without needing ILM's full phase/action model.

### 11.2. Choosing the right mechanism

| Need | Mechanism to evaluate |
|---|---|
| Rollover, multiple phases, and tier migration | ILM |
| Downsampling TSDS via lifecycle action | ILM on supported versions |
| Simple retention for data streams | Data Stream Lifecycle |
| Exact per-document retention | Cleanup job or alternative data design |
| Long-term archive/restore | Snapshot lifecycle and repositories |

Specific Data Stream Lifecycle capabilities vary by version. Check cluster documentation before deciding; do not assume every ILM option exists in DSL.

### 11.3. Avoiding two competing controllers

A data stream should have one clear lifecycle strategy. Before switching from DSL to ILM or vice versa:
- Inspect the active policy.
- Identify which indices/backing indices are managed.
- Clarify which system handles rollover, retention, and downsampling.
- Test the transition on a test data stream.
- Verify status after switching.

Never configure two independent policies trying to delete or modify the same backing index.

## 12. Snapshots, archives, and data tiers

### 12.1. Snapshots differ from retention

Snapshots back up indices/data streams to a repository. Retention deletes data from the cluster after an expiry period. An existing snapshot can retain data longer than online retention.

Define separate policies for:
- Snapshot frequency.
- Snapshot retention.
- Repository lifecycle.
- Restore testing.
- Deleting snapshots when archive retention expires.

### 12.2. Warm and cold tiers

Warm/cold tiers allocate shards according to access frequency and cost. During phase transitions, ILM can coordinate migrate/allocation actions depending on cluster setup.

Check:
- Do nodes carry the right roles?
- Is sufficient disk available?
- Are replicas and shard allocation satisfied?
- Is search latency acceptable?
- Does the snapshot repository meet requirements?

### 12.3. Frozen and searchable snapshots

The frozen tier can use searchable snapshots to query rarely accessed data without keeping full active copies like hot/warm. Configuration depends on version, license, and repository.

This is an option for archive data needing occasional queries. If continuous low-latency searches are needed, frozen may not fit.

### 12.4. Restore and recovery

Before deleting data on retention expiry:
- Verify snapshots succeed.
- Test restores in a test environment.
- Verify mappings, aliases, data streams, and templates.
- Define procedures to replay new data generated after the snapshot timestamp.
- Verify access permissions post-restore.

A snapshot that has never been test-restored is not full proof that recovery works.

## 13. Designing retention policies by business domain

### 13.1. Operational metrics

Example:
- Raw for 7 days.
- Hourly aggregates up to 90 days.
- Daily aggregates up to 1 year.
- Delete afterward if no archive requirement exists.

Verify whether multi-tier downsampling is supported and yields valid results on your deployment version. Otherwise, build a separate aggregation pipeline writing to another data stream/archive index.

### 13.2. Application logs

Logs might be retained 7–30 days depending on environment. Time-structured logs that are not TSDS metrics typically use rollover + tier migration + delete without downsampling.

### 13.3. Audit and security events

Audit/security events may carry regulatory retention and legal hold requirements. Never apply generic 30/90-day defaults to such data. Align with security policies and data owners.

### 13.4. IoT data

IoT devices can send frequent samples across large device fleets. Ensure you:
- Choose stable dimensions.
- Avoid excessive dimension cardinality.
- Configure volume-based rollover.
- Downsample according to analytical needs.
- Handle late-arriving data and offline devices.
- Define per-device/tenant deletion policies.

### 13.5. Per-tenant retention

If tenants have varying retention periods, a single shared data stream with one ILM policy may not suffice. Consider separating streams/indices by retention class or using a storage architecture capable of per-tenant policies.

Do not create one index per tenant at high tenant counts without accounting for shard and cluster state overhead.

## 14. Performance and cost

### 14.1. Backing index count

Rolling over too frequently creates many backing indices and tiny shards. Rolling over too rarely creates large shards, slow recovery, and coarse retention.

Choose thresholds based on:
- Ingest rate.
- Primary shard count.
- Target shard size.
- Replica count.
- Recovery time.
- Maximum backing indices in the retention window.

### 14.2. Downsampling reduces data points

If a series produces 1 sample every 10 seconds:
- 6 samples/minute.
- 360 samples/hour.
- 8,640 samples/day.

Hourly downsampling can drastically cut representative records depending on dimensions and metric fields. Total post-downsample records also depend on series count and interval.

### 14.3. Dimension cardinality

If dimensions include host, service, and region, maximum series count grows as the product of dimension cardinalities.

Example:
- 500 hosts.
- 20 services.
- 3 regions.

Theoretical series combinations equal 30,000 series. Adding a `request_id` with millions of values causes series count to explode.

Select only dimensions needed to distinguish series and drive queries. Attributes describing single events should be kept as regular fields, not dimensions.

### 14.4. Downsampling cost

Downsampling consumes CPU, disk I/O, and processing time. If many indices enter the warm phase simultaneously, cluster load can spike.

Coordinate by:
- Staggering rollovers where possible.
- Monitoring lifecycle queues and node load.
- Avoiding large rebuilds/reindexes concurrently when resources are tight.
- Checking temporary space during downsampling.
- Measuring search latency before and after downsampling.

### 14.5. Snapshots and merges

Force merge can reduce segment count after writes stop, though it consumes I/O and temporary disk. Never run force merge on an active write index. Schedule downsampling, force merge, and snapshots to avoid resource contention.

## 15. Security and data governance

### 15.1. Lifecycle privileges

Separate privileges:
- Ingest applications: write to data stream.
- Search applications: read authorized data.
- Lifecycle administrators: create/edit ILM policies and index templates.
- Backup operators: manage snapshot repositories and restores.

Do not grant ILM administration privileges to applications that only write metrics.

### 15.2. Sensitive data in metrics/logs

Never put tokens, passwords, session IDs, or personal data into labels/dimensions. High dimension cardinality wastes resources and risks exposing identifying data.

Apply redaction before ingestion and restrict who can query raw data.

### 15.3. Data deletion and auditing

Delete policies must be treated as critical data operations:
- Confirm retention periods.
- Verify policies attach to the right streams.
- Take snapshots when required.
- Track backing indices scheduled for deletion.
- Keep an audit trail of policy changes.
- Maintain exception/legal hold procedures.

Never shorten production retention without assessing compliance and investigative impact.

## 16. Hands-on: building a data stream with retention and downsampling

This lab uses Kibana Dev Tools Console. Resource names ending in `008` are reserved for these examples. If they already exist, pick new names consistently.

### 16.1. Preflight

Check ILM and data stream state:

```http
GET /_ilm/status
GET /_ilm/policy/metrics-retention-008
GET /_index_template/metrics-ts-template-008
GET /_data_stream/metrics-ts-008
```

If resources already exist, inspect their settings before updating. Never delete policies/data streams used by other workloads.

### 16.2. Create the policy

Run the request creating `metrics-retention-008` from Section 7.2. Read the policy back:

```http
GET /_ilm/policy/metrics-retention-008
```

Verify:
- Hot rollover has `max_age` and `max_primary_shard_size`.
- Warm downsample uses `fixed_interval` `1h`.
- Delete phase uses `min_age` `90d`.

### 16.3. Create the template and data stream

Create the `metrics-ts-template-008` template from Section 8.1, then create the stream:

```http
PUT /_data_stream/metrics-ts-008
GET /_data_stream/metrics-ts-008
```

Verify the first backing index has `index.mode=time_series` and the right lifecycle policy.

### 16.4. T01 — Write metrics

```http
POST /metrics-ts-008/_bulk
{"create":{}}
{"@timestamp":"2026-11-29T09:00:00Z","host.name":"node-01","service.name":"catalog-api","cloud.region":"ap-southeast-1","cpu.usage.pct":0.35,"memory.used.bytes":4294967296,"requests.total":1200}
{"create":{}}
{"@timestamp":"2026-11-29T09:00:10Z","host.name":"node-01","service.name":"catalog-api","cloud.region":"ap-southeast-1","cpu.usage.pct":0.42,"memory.used.bytes":4311744512,"requests.total":1210}
{"create":{}}
{"@timestamp":"2026-11-29T09:00:20Z","host.name":"node-02","service.name":"search-api","cloud.region":"ap-southeast-1","cpu.usage.pct":0.68,"memory.used.bytes":8589934592,"requests.total":980}
```

Verify the Bulk response has `errors=false` and every item succeeded. Bulk uses the `create` action because data streams are append-only.

### 16.5. T02 — Verify documents and dimensions

```http
GET /metrics-ts-008/_search
{
  "size": 10,
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-29T00:00:00Z",
        "lt": "2026-11-30T00:00:00Z"
      }
    }
  },
  "sort": [
    { "@timestamp": "asc" }
  ]
}
```

Expected:
- Three documents exist.
- `node-01`/`catalog-api` and `node-02`/`search-api` are two distinct series.
- `cpu.usage.pct` and `memory.used.bytes` are metric fields.
- `@timestamp` is parsed as a date.

### 16.6. T03 — Aggregation by host

```http
GET /metrics-ts-008/_search
{
  "size": 0,
  "aggs": {
    "by_host": {
      "terms": {
        "field": "host.name"
      },
      "aggs": {
        "avg_cpu": {
          "avg": {
            "field": "cpu.usage.pct"
          }
        }
      }
    }
  }
}
```

The output shows average CPU by host in the sample data. Once data is downsampled, remember results reflect aggregated statistics rather than individual original samples.

### 16.7. T04 — Check lifecycle

Fetch the data stream to find the backing index name:

```http
GET /_data_stream/metrics-ts-008
```

Then use the returned index name:

```http
GET /.ds-metrics-ts-008-*/_ilm/explain
```

In a lab environment, the policy uses `min_age` in days, so warm/delete actions will not execute immediately. This is expected behavior. Never edit production retention down to seconds just to force a lab run.

### 16.8. T05 — Test rollover in a test environment

Manual rollover can verify creating a new backing index if your version and data stream type support the endpoint. Example:

```http
POST /metrics-ts-008/_rollover
```

Check the data stream again to see the new backing index. This operation changes the write index, so run it only on an isolated lab stream. Never run manual rollover in production solely for testing.

### 16.9. T06 — Verify downsample readiness

Before downsampling, verify:
- Index is a TSDS.
- Index has rolled over and is no longer the write index.
- Dimensions and metric fields have valid mappings.
- `fixed_interval` is valid for current resolution.
- Cluster has sufficient disk and processing resources.
- ILM policy sits at the expected phase/action.

You cannot prove a downsample action solely with a search query; inspect lifecycle explain after the action executes.

### 16.10. T07 — Check policy and error state

```http
GET /_ilm/policy/metrics-retention-008
GET /_ilm/status
GET /.ds-metrics-ts-008-*/_ilm/explain
```

Expected:
- Policy exists.
- ILM service is running.
- Explain returns phase/action/step for backing indices.
- New index stays in the hot phase waiting on rollover conditions.

### 16.11. T08 — Delete lab resources

Delete only lab resources you created and after finishing verification. To clean up the data stream:

```http
DELETE /_data_stream/metrics-ts-008
```

Deleting a data stream deletes its backing indices. Do not run this request if the stream holds data that must be retained.

If you want to keep the data stream while removing the template/policy, inspect index settings and policy references before deleting management resources.

### 16.12. Lab results table

| Test | Goal | Result to verify |
|---|---|---|
| T01 | Bulk ingest | Three metric documents indexed successfully |
| T02 | Time-range search | Timestamps and dimensions are accurate |
| T03 | Aggregation | Avg CPU computed by host |
| T04 | Lifecycle explain | Phase/action/step visible |
| T05 | Rollover test | New backing index created in lab |
| T06 | Downsample readiness | TSDS, mappings, and interval are valid |
| T07 | Policy status | Policy and ILM status confirmed |
| T08 | Cleanup | Deleted only the lab data stream |

## 17. Common errors and diagnostics

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cannot create data stream | Missing template with `data_stream` | Create matching template first |
| TSDS mapping error | Invalid dimension/metric field declaration | Check field types and `time_series` attributes |
| Document missing `@timestamp` | Payload lacks timestamp field | Normalize timestamp before ingestion |
| Rollover does not run | Thresholds unmet or ILM inactive | Check policy, status, and explain |
| Backing index too large | Rollover threshold too high or ingest spiked | Tune `max_primary_shard_size`/`max_age` |
| Many small shards | Rollover too frequent or high shard count | Optimize shards and rollover window |
| Downsample fails | Index is not TSDS or conditions unmet | Check mode, mappings, and write state |
| Invalid downsample interval | Interval incompatible with current resolution | Choose a valid fixed interval for your version |
| Dashboard misses spikes | Raw data downsampled too early | Retain raw longer or reduce interval |
| Wrong metric average | Averaged bucket averages instead of sum/count | Compute weighted average from sums and counts |
| Retention deletes too early/late | Confused `min_age` with event timestamp | Measure from rollover/index lifecycle age |
| Old data persists | Backing index has not reached delete phase | Check explain and retention age |
| ILM `ERROR` | Tier, disk, snapshot, or action failure | Read step/error and resolve root cause |
| Late events miss target index | Old timestamp and write/index time bounds | Design a late-arrival/backfill strategy |
| Snapshot cannot restore | Never tested restore or missing templates | Conduct restore drills and verify metadata |
| Cardinality explodes | Dimension holds unique ID per event | Remove unnecessary dimensions |

### Pre-production policy checklist

```text
[ ] Retention defined from business and compliance needs?
[ ] Event time distinguished from index lifecycle age?
[ ] Data stream vs. regular index chosen appropriately?
[ ] TSDS mapping includes @timestamp, dimensions, and metric semantics?
[ ] Dimension cardinality estimated?
[ ] Rollover based on age and primary shard size?
[ ] Downsampling applied only to eligible TSDS?
[ ] fixed_interval aligned with resolution and queries?
[ ] Raw data retained long enough for incident investigation?
[ ] Evaluated retention variance from rollover window?
[ ] Warm/cold/frozen tiers have appropriate nodes and repositories?
[ ] Snapshots test-restored?
[ ] Checked _ilm/explain on backing indices?
[ ] Alerts configured for ILM ERROR or rejected ingests?
[ ] Plan ready for late-arriving events and backfills?
[ ] Legal hold and retention exception process defined?
[ ] Policy tested on a lab data stream before production?
```

## 18. Java / Spring Data Elasticsearch integration

In Java applications, treat data streams, mappings, ILM policies, and index templates as data infrastructure managed alongside deployments. Business services focus on writing events and querying; the cluster executes lifecycles automatically.

### 18.1. DTO for metric events

A DTO might contain:
- `timestamp`
- `hostName`
- `serviceName`
- `region`
- `cpuUsagePct`
- `memoryUsedBytes`
- `requestsTotal`

Serialize the DTO into a document matching the defined mapping. Ensure `timestamp` reflects measurement time and counters maintain consistent semantics.

### 18.2. Writing to a data stream

Applications can use the Elasticsearch Java API Client to send create/index requests to the data stream name. With append-only data streams, the create action suits new documents.

Pseudocode:

```java
Map<String, Object> metric = Map.of(
    "@timestamp", "2026-11-29T09:00:00Z",
    "host.name", "node-01",
    "service.name", "catalog-api",
    "cloud.region", "ap-southeast-1",
    "cpu.usage.pct", 0.35,
    "memory.used.bytes", 4294967296L,
    "requests.total", 1200L
);

CreateRequest<Map<String, Object>> request =
    CreateRequest.of(builder -> builder
        .index("metrics-ts-008")
        .document(metric));

client.create(request);
```

This is directional pseudocode; class and builder names depend on the Java API Client version. Verify dependency compatibility against your Elasticsearch cluster.

### 18.3. ILM does not run inside the application

Do not build a Java scheduler that deletes indices when ILM already manages the policy. If the application deletes indices in parallel, it can conflict with lifecycle execution.

Applications should:
- Write to the data stream.
- Never hard-code backing indices.
- Monitor ingest errors and bulk responses.
- Supply accurate timestamps and dimensions on metric events.
- Never alter mappings or lifecycle policies during business requests.

### 18.4. Managing policies on deployment

ILM policies and index templates can be managed via:
- Deployment scripts.
- Infrastructure as Code.
- Versioned migration jobs.
- Schema administration tools.

When updating policies:
1. Inspect the current policy.
2. Review diffs.
3. Apply the change.
4. Check templates and backing indices.
5. Check ILM explain.
6. Monitor actions post-rollout.

### 18.5. Required integration tests

- Template creates the data stream properly.
- Dimension/metric mappings are valid.
- Events carry timestamps and values of the expected types.
- Bulk/create writes succeed into the data stream.
- Searches filter accurately by time and dimensions.
- Metric aggregations work properly.
- ILM policy attaches to backing indices.
- Rollover creates a new backing index.
- Downsample action is cluster-supported and executes on test TSDS.
- Delete phase runs according to retention age.
- Snapshot restores retain needed templates/mappings.

## 19. Self-check questions

1. Why do time-series datasets need retention policies?
2. How does rollover differ from downsampling?
3. Where does a data stream write data?
4. What is a backing index?
5. How does TSDS differ from a standard data stream?
6. What does a dimension identify in a time series?
7. How does a metric field differ from a dimension?
8. How do gauges and counters represent data differently?
9. Why should `request_id` not be used as a dimension?
10. From what point in time is ILM `min_age` calculated?
11. Why does index-level retention not delete individual events strictly by `@timestamp`?
12. When is per-document retention needed?
13. What kind of information does downsampling discard?
14. Why retain raw data before downsampling?
15. How does the downsampling interval affect dashboards?
16. Why must rollover happen before ILM downsamples?
17. How do Data Stream Lifecycle and ILM differ in purpose?
18. What should you inspect when ILM enters `ERROR`?
19. How do snapshots differ from retention?
20. How should a Java application interact with data streams and ILM?

**Guided answers:**

1. To bound storage capacity and cost according to data value.
2. Rollover creates a new backing index; downsampling aggregates samples inside an old index.
3. To the current backing index managed by Elasticsearch.
4. A physical index holding part of a data stream's data.
5. TSDS enables time-series mode with dimension/metric semantics.
6. Identifies a specific series such as host/service.
7. Dimensions identify series; metrics hold measured values.
8. Gauges can rise/fall; counters are cumulative totals that may reset.
9. High cardinality inflates series counts and costs.
10. Index lifecycle age, usually measured from rollover for rolled-over indices.
11. Because ILM delete deletes entire backing indices rather than filtering individual documents by event timestamp.
12. When strict retention based on each event's timestamp is required.
13. Original raw samples and intra-interval ordering/detail.
14. For spike investigation and reprocessing if needed.
15. Larger intervals smooth data while removing short-term detail.
16. So the old index is no longer an active write index receiving writes.
17. DSL simplifies data stream lifecycles; ILM offers finer phase/action index management.
18. Explain phase/action/step/error, tier allocation, disk, snapshots, and TSDS prerequisites.
19. Snapshots are backups; retention defines online data longevity.
20. Write events via the data stream; let the cluster handle rollover, downsampling, and deletion by policy.

## 20. Key takeaway

**Retention decides when data expires; downsampling decides at what granularity old data is kept; rollover creates index boundaries for safe lifecycle handling.** For metrics, TSDS supplies timestamps, dimensions, and metric semantics so Elasticsearch understands series and aggregates data. ILM coordinates hot rollover, warm downsampling, and delete phases; phase timing for rolled-over indices is measured by index lifecycle age, not individual document timestamps.

Retain raw data long enough for investigation, pick dimensions with reasonable cardinality, benchmark downsampling intervals against real queries, and inspect lifecycles with `_ilm/explain`. Pair snapshot/restore, data tiers, and legal holds with retention needs. In Java/Spring Data Elasticsearch, write via the data stream name and let ILM manage backing indices rather than deleting indices in business code.
