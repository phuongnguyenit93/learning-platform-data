# Data Stream Lifecycle and Scope by Deployment Type

## 1. The problem of managing time-series data lifecycles

Logs, metrics, and events are written continuously. Over time, recent data requires high write and query throughput, while older data is accessed less often or only retained for a period to support investigations, reporting, and compliance.

Keeping all data in a single index forever causes the index to grow unbounded, makes shards difficult to manage, and increases storage costs. Manually creating daily indices and deleting old ones via cron jobs forces applications or scripts to handle rollover, retention deadlines, operational failures, and per-index state themselves.

Elasticsearch provides two common lifecycle management mechanisms:

- **Index Lifecycle Management (ILM)**: manages indices and data stream backing indices through phases such as hot, warm, cold, frozen, and delete.
- **Data Stream Lifecycle (DSL)**: a built-in mechanism focused on data streams, automating rollover, segment optimization, time-series downsampling, and retention.

This lesson focuses on Data Stream Lifecycle and its applicability by Elasticsearch deployment type. A crucial point is that DSL manages **data streams**, not standalone indices; whereas ILM can manage both standalone indices and data stream backing indices.

This lesson belongs to the **Index Lifecycle** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers document indexing and full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Managing data lifecycles keeps indices and data streams operating smoothly at real-world growth scale.

After this lesson, you will be able to distinguish DSL from ILM, identify features suited to Elastic Stack versus Serverless, configure retention for new or existing data streams, monitor lifecycles, and plan migrations from ILM to DSL.

## 2. What is Data Stream Lifecycle?

Data Stream Lifecycle is a mechanism that automatically manages a data stream's backing indices according to a lifecycle policy configured at the data stream level.

A data stream is a logical resource representing multiple backing indices. Applications send documents to the data stream name, and Elasticsearch writes them to the current write backing index. When a backing index rolls over, a new backing index becomes the write index and older backing indices continue serving queries.

DSL can perform these primary tasks:

- **Automatic rollover**: creates a new write backing index when rollover conditions are met.
- **Tail merge**: optimizes trailing small segments once a backing index is no longer the write index.
- **Downsampling**: reduces granularity of older time-series data by aggregating across larger time intervals.
- **Retention**: deletes backing indices once data exceeds its effective retention period.
- **Frozen transition**: on supported Stack versions, transitions older backing indices to partially mounted searchable snapshots on the frozen tier before retention expires.

DSL is configured on the data stream. Lifecycle operations run asynchronously in the background on a periodic schedule, not synchronously on each document index request.

## 3. Data streams and backing indices

A data stream typically has a name such as `logs-app-prod`, while backing indices have internal names formatted like:

```text
.ds-logs-app-prod-2026.11.29-000001
.ds-logs-app-prod-2026.11.30-000002
.ds-logs-app-prod-2026.12.01-000003
```

Applications send data to the data stream:

```http
POST /logs-app-prod/_doc
{
  "@timestamp": "2026-11-29T10:15:00Z",
  "message": "User signed in",
  "service": "identity"
}
```

Elasticsearch routes the document to the current write backing index. Upon rollover, the write index switches to a new generation. Queries against the data stream name search across the backing indices managed by the stream.

Data streams fit append-only data with a timestamp field, such as:

- Application logs and audit events.
- Server, container, or device metrics.
- Telemetry and security events.
- Business events continuously recorded over time.

Data streams require a timestamp field declared in the data stream template, defaulting to `@timestamp`. Index requests to a data stream must use document creation (`op_type=create`); data streams do not support updating existing documents like a regular index. When data modifications are needed, evaluate APIs and data models compatible with data streams.

## 4. Support scope by deployment type

An important distinction between DSL and ILM is availability on Elasticsearch Serverless.

| Deployment type | Data Stream Lifecycle | Index Lifecycle Management |
|---|---|---|
| Self-managed Elastic Stack | Yes | Yes |
| Elastic Cloud Hosted (versioned Stack) | Yes | Yes |
| Elastic Cloud on Kubernetes / ECK (versioned Stack) | Yes | Yes |
| Elasticsearch Serverless | Yes | No |
| Standalone index, not in a data stream | No | Yes on versioned Stack |

Current Elastic documentation confirms DSL is supported across all versioned Elastic Stack deployments and Elasticsearch Serverless. DSL applies only to data streams, not directly to standalone indices.

ILM is not available on Elasticsearch Serverless. In Serverless, the platform optimizes performance and infrastructure automatically instead of requiring user-managed tier transitions. DSL is the choice for managing retention and supported data stream optimizations.

For Elastic Cloud Hosted, do not confuse it with Serverless. Hosted runs the versioned Elastic Stack, so both DSL and ILM can be used depending on deployment version, configuration, and subscription.

## 5. How do DSL and ILM differ?

| Criterion | Data Stream Lifecycle | Index Lifecycle Management |
|---|---|---|
| Target | Data streams and their backing indices only | Standalone indices and data stream backing indices |
| Goal | Automatic rollover, storage optimization, downsampling, and retention | Fine-grained index lifecycle management across phases and data tiers |
| Configuration | At the data stream or index template level | ILM policy attached to index/template |
| Data tiers | No general hot/warm/cold phase model like ILM | Has hot, warm, cold, frozen, delete |
| Retention | Retain for at least a duration; delete afterward | Can delete by index/phase age and policy |
| Serverless | Yes | No |
| Standalone indices | No | Yes |
| Flexibility | Simpler, data-stream focused | More actions and finer control |

DSL fits when the main need is automatic rollover, retaining data for at least N days, and optimizing data streams. ILM fits when managing standalone indices or moving data across specific tiers for storage and performance needs.

Do not choose DSL solely because it is newer. Start from the data target, deployment model, and storage requirements. A cluster hosting both standalone indices and data streams can use ILM for standalone indices and either DSL or ILM per data stream depending on architecture.

## 6. DSL execution cycle

DSL checks data streams on a schedule configured by `data_streams.lifecycle.poll_interval`, currently defaulting to `5m`.

A lifecycle run can execute these key steps:

1. Check whether lifecycle is enabled on the data stream.
2. Roll over the write backing index if rollover conditions are met.
3. Tail merge small segments on backing indices that are no longer write indices.
4. Execute downsampling rounds if configured and eligible.
5. On versioned Stack 9.5+, transition eligible backing indices to partially mounted searchable snapshots if frozen is configured.
6. Apply retention and delete backing indices past their effective retention period.

These steps apply to backing indices managed by DSL. If a backing index is managed by ILM, DSL skips the corresponding lifecycle operations on that backing index.

```mermaid
flowchart TD
    A["Data stream lifecycle poll"] --> B["Check stream and backing indices"]
    B --> C["Roll over write index if eligible"]
    C --> D["Tail merge old backing indices"]
    D --> E["Downsample if configured"]
    E --> F["Frozen searchable snapshot if Stack supports it"]
    F --> G["Apply effective retention"]
    G --> H["Delete expired backing indices"]
```

Rollover and index deletion are background operations. The exact time a backing index is deleted may be later than when retention expires because DSL polls periodically and ensures data has been retained long enough.

## 7. Retention is a minimum retention period

A common misconception: `data_retention: "30d"` does not mean Elasticsearch deletes documents at the exact second they reach 30 days.

Retention is the minimum duration data must be kept. Once that duration elapses, Elasticsearch **is allowed** to delete the backing index during an appropriate lifecycle run.

DSL uses the `generation_time` of a rolled-over backing index to evaluate retention, rather than simply its creation time. This ensures every document inside the backing index has passed the minimum retention period before the whole index is deleted.

Example:

- A data stream has 30-day retention.
- A backing index rolls over on day 1.
- Lifecycle does not delete it before `generation_time` exceeds 30 days.
- Once eligible, the index is deleted during a subsequent lifecycle run.

Therefore, retention is a minimum retention guarantee, not an exact deletion schedule. Do not rely solely on actual deletion timestamps for legal compliance guarantees; design safety margins and monitor lifecycles.

## 8. Four retention concepts

DSL calculates effective retention from the following configurations:

| Concept | Setting | Meaning |
|---|---|---|
| Data stream retention | `data_retention` | Retention configured specifically on a data stream. |
| Global default retention | `data_streams.lifecycle.retention.default` | Retention applied to DSL-managed data streams without custom retention. |
| Global max retention | `data_streams.lifecycle.retention.max` | Upper bound overriding longer per-stream retentions. |
| Effective retention | `effective_retention` | Actual retention computed from the settings above. |

If neither custom retention nor a global default is set, data is retained indefinitely. If a global default is configured, data streams without custom retention inherit that default.

If a data stream configures retention longer than the global max, the global max caps the effective retention. Global default and global max help administrators enforce consistent retention standards across a cluster.

These global retention settings do not apply to Elastic internal data streams (system data streams or streams whose names start with a dot).

## 9. Creating a new data stream with lifecycle via an index template

For a new data stream to receive a lifecycle, declare `lifecycle` in the index template matching the stream name.

Example creating a template for application logs:

```http
PUT /_index_template/logs-app-template
{
  "index_patterns": ["logs-app-*"],
  "data_stream": {},
  "priority": 501,
  "template": {
    "lifecycle": {
      "data_retention": "30d"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        },
        "service": {
          "type": "keyword"
        },
        "level": {
          "type": "keyword"
        }
      }
    }
  },
  "_meta": {
    "description": "Application logs with 30-day data stream retention"
  }
}
```

Explanation:

- `index_patterns`: data stream names matching the template.
- `data_stream: {}`: marks the template for data streams.
- `priority`: template priority; e.g., 501 avoids colliding with lower-priority built-in templates.
- `template.lifecycle.data_retention`: minimum retention duration.
- `template.mappings`: mappings used for backing indices.

Create the data stream by indexing a document to the stream name:

```http
POST /logs-app-prod/_doc
{
  "@timestamp": "2026-11-29T10:15:00Z",
  "message": "User signed in",
  "service": "identity",
  "level": "info"
}
```

If the data stream does not exist yet, Elasticsearch creates it from the matching index template. Documents must have a valid timestamp. For data streams, writes are create operations; do not send update requests as you would for regular indices.

Inspect the data stream:

```http
GET /_data_stream/logs-app-prod
```

Inspect the lifecycle:

```http
GET /_data_stream/logs-app-prod/_lifecycle
```

The output should confirm lifecycle is enabled and `effective_retention` matches the template.

## 10. Configuring lifecycle for an existing data stream

For an existing data stream, update its lifecycle via API:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "data_retention": "60d"
}
```

The change applies at the data stream level and governs backing indices belonging to the stream according to lifecycle rules. You do not need to edit each backing index individually.

To disable DSL:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "enabled": false
}
```

When `enabled: false`, DSL stops managing the lifecycle for that data stream. If backing indices carry an ILM policy, ILM can take over management depending on `prefer_ilm`.

Do not confuse disabling retention with deleting the data stream. Disabling lifecycle only stops DSL; data remains in backing indices until another mechanism manages or deletes them.

## 11. Configuring cluster-level default and maximum retention

Administrators can set default retention and an upper limit:

```http
PUT /_cluster/settings
{
  "persistent": {
    "data_streams.lifecycle.retention.default": "7d",
    "data_streams.lifecycle.retention.max": "90d"
  }
}
```

Meaning:

- Data streams without custom retention get a default effective retention of 7 days.
- Data streams specifying 365-day retention are capped at 90 days.
- Data streams specifying 30-day retention keep 30 days since it falls within the limit.

`data_streams.lifecycle.retention.max` must be greater than 10 seconds. The default value must be greater than 10 seconds and less than or equal to max. Check limits and settings for your running version before applying cluster-wide changes.

Use persistent settings so configurations survive restarts. For temporary testing, transient settings can be used, provided you understand precedence between transient and persistent settings.

Never set global max lower than the compliance requirement of any data stream. Such a change could allow Elasticsearch to delete data earlier than the retention configured on that stream.

## 12. Inspecting effective retention

Read a data stream's lifecycle configuration:

```http
GET /_data_stream/logs-app-prod/_lifecycle
```

The response may contain:

```json
{
  "data_streams": [
    {
      "name": "logs-app-prod",
      "lifecycle": {
        "enabled": true,
        "data_retention": "30d",
        "effective_retention": "30d",
        "retention_determined_by": "data_stream_configuration"
      }
    }
  ],
  "global_retention": {
    "default_retention": "7d",
    "max_retention": "90d"
  }
}
```

Key fields:

- `enabled`: whether lifecycle is active.
- `data_retention`: the data stream's custom retention.
- `effective_retention`: actual retention applied.
- `retention_determined_by`: which configuration determined effective retention.
- `global_retention`: cluster-level default and max bounds.

The example response is illustrative. Actual values depend on templates, the lifecycle API, and cluster settings.

## 13. Explaining lifecycle on backing indices

Use the Explain API to inspect the status of backing indices:

```http
GET /logs-app-prod/_lifecycle/explain
```

This API helps determine:

- Whether a backing index is managed by DSL.
- Which lifecycle applies.
- Effective retention.
- Time since index creation or rollover.
- Diagnostics explaining why a backing index is not yet eligible for deletion.

When a data stream contains both ILM-managed and DSL-managed backing indices during a migration, Explain checks each index individually rather than only showing stream-level configuration.

You can also view lifecycle statistics:

```http
GET /_lifecycle/stats
```

The stats API helps observe lifecycle activity across the cluster. Combine it with the data stream API, Explain API, and cluster health to diagnose why rollover or retention has not executed as expected.

## 14. Downsampling in Data Stream Lifecycle

Downsampling reduces time-series granularity by grouping multiple measurements into larger time buckets and storing aggregated values.

For example, metrics recorded every 10 seconds: as data ages, applications may only need averages, mins, maxes, or sums at 5-minute or 1-hour resolution instead of 10-second samples.

Downsampling applies only to time series data streams. The data stream must have time-series-compatible mappings and index mode; do not apply it arbitrarily to regular logs or documents.

Example configuring two downsampling rounds:

```http
PUT /_data_stream/metrics-host-prod/_lifecycle
{
  "data_retention": "90d",
  "downsampling_method": "aggregate",
  "downsampling": [
    {
      "after": "1d",
      "fixed_interval": "10m"
    },
    {
      "after": "7d",
      "fixed_interval": "1h"
    }
  ]
}
```

Meaning:

- Once a backing index rolls over and becomes eligible, the first round aggregates data into 10-minute intervals.
- The next round aggregates data into 1-hour intervals after sufficient time since rollover.
- The 90-day retention remains the minimum retention duration for the stream's data.

Downsampling only runs after an index has rolled over and its time-series end time has passed. Data currently being written into the write index is not downsampled.

Choose `fixed_interval` based on measurement frequency and analytical needs. Larger intervals reduce data points further at the cost of losing detail. Test all queries and aggregations needed after downsampling before rolling out.

## 15. Downsampling methods and version limits

Data Stream Lifecycle supports downsampling methods depending on version configuration:

- `aggregate`: stores aggregated statistics, retaining richer analytical detail.
- `last_value`: keeps only the latest value in each bucket, yielding stronger storage savings while discarding statistical details of prior values.

Do not assume every version supports every method at the same maturity level. Current Elastic documentation marks certain methods as preview as of Stack 9.3 or Serverless preview; check feature status per deployment before using them.

Downsampling requires read-only data and valid time-series configuration. Test dashboards, alerts, and aggregations against downsampled data to confirm applications still receive expected results.

Starting in Stack 9.5 and Serverless, DSL limits the number of backing indices per data stream submitted for concurrent downsampling via `data_streams.lifecycle.downsampling.max_indices_in_progress`, defaulting to 10. This prevents many historical indices from downsampling simultaneously and overloading the cluster.

## 16. Frozen transition and searchable snapshots

Starting in versioned Elastic Stack 9.5, DSL can transition older backing indices to partially mounted searchable snapshots on the frozen tier via `frozen_after`.

Example:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "data_retention": "365d",
  "frozen_after": "30d"
}
```

Requirements:

- `frozen_after` must be shorter than `data_retention` when both are specified.
- A suitable default snapshot repository is required.
- Appropriate license/subscription for searchable snapshots per deployment.
- Supported on Stack 9.5+; Serverless does not support DSL frozen transitions.

Frozen transitions lower local storage usage for older data while preserving searchability through searchable snapshots. It is not a backup replacement for a snapshot strategy; separate backup, retention, and recovery designs are still necessary.

## 17. Global minimum lifecycle

On versions with this setting, `data_streams.lifecycle.minimum.enabled` defaults to `true`. Minimum lifecycle handles essential maintenance operations to keep time-series data streams healthy even when no explicit lifecycle is declared.

Minimum lifecycle only runs background operations such as rollover and tail merge. It does not downsample or delete data, even when cluster global retention is configured.

If a backing index has an ILM policy, ILM remains in control by default when `index.lifecycle.prefer_ilm: true`. To have DSL manage backing indices when both mechanisms are configured, verify and set `prefer_ilm: false` properly.

Do not confuse minimum lifecycle with a retention policy. Automatic rollover on a data stream does not mean its data will automatically be deleted after a number of days.

## 18. When ILM and DSL are both configured

A data stream can have an ILM policy on its backing indices while also having a data stream lifecycle configured. However, a single backing index is managed by only one system at a time.

The `index.lifecycle.prefer_ilm` setting determines precedence when both ILM and DSL can manage a backing index:

| `index.lifecycle.prefer_ilm` | Managing system for backing index |
|---|---|
| `true` | ILM takes precedence if the index has an ILM policy. |
| `false` | DSL takes precedence when the data stream has a lifecycle. |

The current default is `true`. Therefore, merely adding a lifecycle to a data stream does not automatically switch existing ILM-managed backing indices to DSL.

You can check status with:

```http
GET /_data_stream/logs-app-prod
```

The response describes each backing index, including:

- `managed_by`: system currently managing the backing index.
- `ilm_policy`: ILM policy attached to the backing index, if any.
- `prefer_ilm`: ILM preference value.
- `next_generation_managed_by`: system expected to manage the next backing index.

This is a key API when operating a data stream during migration.

## 19. Migrating a data stream from ILM to DSL

Migration typically happens gradually by generation rather than switching all old backing indices immediately.

Suppose a data stream currently has two ILM-managed backing indices. To have new backing indices use DSL:

1. Update the index template to set `index.lifecycle.prefer_ilm: false` for new backing indices.
2. Add lifecycle configuration to the template for new data streams.
3. Update the lifecycle on the existing data stream via the lifecycle API.
4. Roll over the data stream to create a new write backing index.
5. Verify `managed_by` for each backing index.

Example template update:

```http
PUT /_index_template/logs-app-template
{
  "index_patterns": ["logs-app-*"],
  "data_stream": {},
  "priority": 501,
  "template": {
    "settings": {
      "index.lifecycle.name": "logs-app-ilm-policy",
      "index.lifecycle.prefer_ilm": false
    },
    "lifecycle": {
      "data_retention": "30d"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        }
      }
    }
  }
}
```

In this example, `logs-app-ilm-policy` is the existing ILM policy on the data stream prior to migration. Keep the policy reference in the template if needed so older backing indices can finish ILM and a rollback path to ILM remains; simply set `prefer_ilm: false` so DSL manages new generations. If the system has no existing ILM policy, omit `index.lifecycle.name` and configure only the DSL lifecycle.

Templates apply only to backing indices created after the template change. They do not automatically alter lifecycle configuration on an existing data stream.

Update the existing data stream:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "data_retention": "30d"
}
```

Roll over to create a new generation:

```http
POST /logs-app-prod/_rollover
```

Inspect again:

```http
GET /_data_stream/logs-app-prod
```

Old backing indices remain managed by ILM until they complete the policy and get deleted. New backing indices are managed by DSL because the template specifies `prefer_ilm: false`. A data stream can thus temporarily contain backing indices managed by two different systems.

Do not delete the old ILM policy while backing indices still depend on it. Wait for old indices to finish, verify status, and clean up the policy only when nothing references it.

## 20. Rolling back to ILM or disabling DSL

If you need to revert to ILM, ensure the template and data stream are configured consistently:

- Keep the ILM policy and attach it to new backing indices.
- Set `index.lifecycle.prefer_ilm: true` for new generations.
- Disable or remove DSL lifecycle on the data stream.
- Roll over if needed to create a new backing index under ILM settings.
- Verify `next_generation_managed_by` and `managed_by`.

Example disabling DSL:

```http
PUT /_data_stream/logs-app-prod/_lifecycle
{
  "enabled": false
}
```

If the template still attaches an ILM policy and `prefer_ilm` permits ILM management, the next backing index can revert to ILM. Without an appropriate ILM policy, new backing indices may end up unmanaged.

Do not delete policies or templates before verifying both existing backing indices and the next generation are managed as intended.

## 21. Applicability in Serverless

Elasticsearch Serverless provides DSL without ILM. This changes architectural design:

- Use data streams for time-series logs, metrics, and events.
- Configure lifecycle retention at the data stream level or project settings according to provided Serverless features.
- Do not build workflows based on moving across hot/warm/cold tiers via ILM.
- Do not call `_ilm/policy` or the ILM explain API as if Serverless supported ILM.
- Do not configure DSL frozen transitions on Serverless; current documentation marks this capability unavailable.
- Check project feature tiers and supported settings/APIs, as Serverless exposes a subset of Elasticsearch configurations.

In Serverless, Kibana Streams/Index Management can offer a convenient UI for adjusting retention. The data stream lifecycle API can also be used for operations supported by the deployment.

Do not extrapolate Serverless capabilities from an Elastic Cloud Hosted cluster sharing the same version number. They are distinct deployment types with different API scopes and infrastructure management.

## 22. Required permissions

To update lifecycle on a data stream, operators need the `manage_data_stream_lifecycle` index privilege on the data stream and its related backing indices.

Additionally:

- Reading data stream status requires appropriate read/monitor privileges.
- Configuring global retention requires cluster settings management privileges.
- Performing rollover requires corresponding data stream management privileges.
- Configuring searchable snapshots requires appropriate privileges and licensing for the snapshot repository.
- Accessing the Streams UI requires corresponding Kibana privileges for enabled features.

Grant least privilege by role. Normal ingest applications do not need permissions to modify lifecycle or cluster retention settings.

## 23. Best practices

- **Use data streams for append-only timestamped data**: logs, metrics, events, and telemetry are ideal fits.
- **Choose retention from business requirements**: distinguish how long data must be kept from when it becomes eligible for deletion.
- **Set global max deliberately**: avoid accidentally deleting data sooner than legal commitments or SLAs allow.
- **Monitor effective retention**: do not look only at the per-stream `data_retention` value.
- **Check the managing system per backing index**: inspect `managed_by` and `next_generation_managed_by` when ILM and DSL coexist.
- **Size rollover and downsampling**: select intervals based on ingest rate, shard size, and dashboard granularity requirements.
- **Keep backups independent of lifecycle**: retention or frozen transitions do not replace backups.
- **Test in staging**: especially when migrating from ILM to DSL or changing cluster-wide retention.
- **Consult deployment-specific docs**: Serverless, Hosted, and self-managed may differ in APIs and features.
- **Preserve operational evidence**: record configurations, change timestamps, and Explain API output for auditability.

## 24. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cannot configure DSL for a standalone index | DSL applies only to data streams. | Use ILM for individual indices on versioned Stack or migrate the data model to a data stream if suitable. |
| ILM APIs unavailable on Serverless | Serverless does not support ILM. | Use Data Stream Lifecycle and Serverless-supported lifecycle features. |
| Data stream has lifecycle yet backing indices remain ILM-managed | `prefer_ilm` defaults to true and backing index carries an ILM policy. | Check template and `index.lifecycle.prefer_ilm`; transition by generation. |
| 30-day retention set yet index not deleted | Retention is minimum retention, lifecycle runs periodically, and uses `generation_time`. | Check effective retention, rollover time, and Explain API. |
| Data stream does not have expected retention | Global default/max or another template determines the value. | Read lifecycle API and global settings. |
| Global max rejected | Invalid value or below minimum threshold. | Ensure value exceeds 10 seconds and default does not exceed max. |
| Downsampling does not run | Stream is not time-series, index not rolled over, or end time has not passed. | Check index mode, rollover, and timestamp range. |
| Frozen transition fails on Serverless | DSL frozen transition is unavailable on Serverless. | Use lifecycle options supported on Serverless. |
| New backing index reverts to ILM | Template still attaches ILM policy and `prefer_ilm` is true. | Update template and verify next generation. |
| New backing index is unmanaged | No fallback ILM policy and DSL disabled or inapplicable. | Check template, lifecycle `enabled`, and `next_generation_managed_by`. |
| Cannot update lifecycle | Missing `manage_data_stream_lifecycle` or backing index privileges. | Grant appropriate index privileges to the operator account. |

## 25. Hands-on exercises

**Exercise 1 — Scope.** Can Data Stream Lifecycle be applied directly to a standalone `orders-2026` index outside a data stream?

*Answer:* No. DSL manages only data streams. Use ILM for standalone indices on versioned Elastic Stack if appropriate.

**Exercise 2 — Deployment.** A project running on Elasticsearch Serverless needs automatic 30-day log retention. Which mechanism should be used?

*Answer:* Data Stream Lifecycle. ILM is not available on Serverless.

**Exercise 3 — Retention.** Does `data_retention: "30d"` mean documents are deleted exactly 30 days after being written?

*Answer:* No. It is a minimum retention duration. DSL evaluates retention on rolled-over backing indices using `generation_time` and deletes them during a subsequent lifecycle run.

**Exercise 4 — Global maximum.** A data stream specifies 365 days while the cluster sets `retention.max=90d`. What is the maximum effective retention?

*Answer:* 90 days, because global max caps longer per-stream configurations.

**Exercise 5 — Global default.** A data stream does not specify custom retention while the cluster configures default 7 days and max 90 days. Which retention applies?

*Answer:* 7 days, assuming the data stream is managed by DSL and no other configuration dictates effective retention.

**Exercise 6 — Coexistence.** Why does a backing index remain managed by ILM after adding a DSL lifecycle to the data stream?

*Answer:* `index.lifecycle.prefer_ilm` defaults to `true`. When an index has an ILM policy and both mechanisms are configured, ILM takes precedence.

**Exercise 7 — Migration.** When migrating from ILM to DSL, do existing backing indices immediately switch to DSL?

*Answer:* No. Backing indices already managed by ILM continue under ILM; new generation backing indices can be managed by DSL once templates and lifecycle are configured properly.

**Exercise 8 — Downsampling.** Can you downsample a standard log index?

*Answer:* Not with Data Stream Lifecycle downsampling. Downsampling applies to properly configured time series data streams.

**Exercise 9 — Frozen.** A Serverless project wants to use DSL's `frozen_after`. Is this possible?

*Answer:* No. DSL frozen transitions currently require versioned Elastic Stack 9.5+ and are unavailable on Serverless.

**Exercise 10 — Diagnostics.** Which API tells whether backing indices are managed by ILM, DSL, or unmanaged?

*Answer:* `GET /_data_stream/<name>`, inspecting `managed_by`, `prefer_ilm`, and `next_generation_managed_by`; combine with Explain lifecycle for details.

## 26. References

- [Elastic — Data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream): support scope, mechanics, rollover, tail merge, downsampling, frozen transitions, and retention.
- [Elastic — Data lifecycle](https://www.elastic.co/docs/manage-data/lifecycle): comparing Data Stream Lifecycle with Index Lifecycle Management and Serverless limits.
- [Elastic — Setting retention for data streams](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-data-stream-retention): data retention, global default, global max, and effective retention.
- [Elastic — Create a data stream with a lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-create-data-stream-with-lifecycle): configuring lifecycle in an index template and verifying it.
- [Elastic — Update the lifecycle of a data stream](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-update-existing-data-stream): updating lifecycle on an existing data stream.
- [Elastic — Data stream lifecycle settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/data-stream-lifecycle-settings): cluster settings, polling, rollover, and ILM precedence.
- [Elastic — Migrate ILM-managed data streams to data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-migrate-ilm-managed-data-stream-to-data-stream-lifecycle): gradual migration by backing index generation.
- [Elastic — Downsampling a time series data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/run-downsampling): downsampling with DSL and ILM.
- [Elastic — Get data streams API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-get-data-stream): inspecting backing indices, `managed_by`, and `prefer_ilm`.

**Key takeaway:** Data Stream Lifecycle is a streamlined lifecycle mechanism for data streams, supporting versioned Elastic Stack and Elasticsearch Serverless; it does not manage standalone indices. ILM manages both indices and data streams on versioned Stack but is absent on Serverless. Retention is a minimum retention period; check effective retention, deployment type, `prefer_ilm`, and per-backing-index status before changing policies.
