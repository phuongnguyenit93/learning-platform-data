# Continuous Transforms, Checkpoints, and Update Latency

## 1. What Problems Do Continuous Transforms Solve?

A system may ingest millions of events into time-based indices, yet dashboards or analytics apps often need data summarized by customer, device, account, or time bucket. If every dashboard request runs aggregations across the entire historical dataset, search costs repeat and grow alongside data volume.

A **Transform** creates a destination index containing data transformed from source indices. With a pivot transform, data is grouped by fields and aggregated to produce entity-level summaries. With a latest transform, the transform retains the most recent document for each identifying key.

Transforms can run once (batch) or continuously (continuous). A continuous transform periodically detects new or updated data in the source and updates the destination. It fits summary indices that must stay fresh in near real time without re-running full aggregations on every read.

This lesson belongs to the **Advanced Queries and Analytics** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Continuous transforms turn event data into easily queryable analytical views, while requiring clear operational targets for latency and data completeness.

After this lesson, you will be able to configure continuous transforms, choose a sync time field, set `frequency` and `delay`, understand the checkpoint lifecycle, measure lag via the Stats API, handle late-arriving data, recognize update/delete limitations, and tune workloads to protect the cluster.

## 2. How Do Transforms Work?

A Transform reads data from a source index or index pattern, executes search/aggregations, and writes results to a destination index. Source indices remain unmodified.

In a pivot transform, configuration has two core sections:

- `group_by`: defines keys or buckets used to group data, such as `customer_id`, `host.name`, or day.
- `aggregations`: defines metrics computed per group, such as `sum`, `avg`, `value_count`, `max`, or `cardinality`.

For example, millions of order events can be condensed into one document per customer and day containing order count, revenue, and latest ingest timestamp. The destination index then serves queries and dashboards faster because the data is pre-aggregated.

In a latest transform, instead of computing aggregations, you specify a unique key and a time field to retain the newest document for each key. Both pivot and latest can run continuously.

## 3. Batch Transforms vs. Continuous Transforms

| Criterion | Batch Transform | Continuous Transform |
|---|---|---|
| Execution model | Processes existing data once | Runs in background and checks periodically for changes |
| Checkpoints | One logical checkpoint for the run | Increments checkpoints when changes are detected |
| New source data | Does not auto-update after completion | Can be detected in subsequent checkpoints |
| Best fit | Building summary snapshots or one-time migrations | Summary indices requiring frequent updates |
| Sync configuration | Not required | Requires `sync.time.field` |
| Latency | Depends on batch runtime | Depends on frequency, delay, checkpoint time, and cluster capacity |

A continuous transform does not re-scan the entire source on every scheduler tick. It identifies entities or time buckets that changed since the previous checkpoint and recomputes only the affected portions. This reduces work compared to a full re-run, though it still consumes search, composite aggregation, and indexing capacity on the cluster.

## 4. What Is a Checkpoint?

A **checkpoint** is a processing milestone of a transform. Each time the transform inspects the source and applies new or changed data to the destination, it creates a checkpoint. Once all changes for that checkpoint are processed, the checkpoint is marked complete.

For a continuous transform:

1. The scheduler checks the source at the configured `frequency`.
2. The transform checks whether changes occurred in the time window since the last checkpoint.
3. It identifies changed entities or time buckets.
4. It uses composite aggregations to paginate through groups.
5. It writes or updates corresponding results in the destination.
6. Once all pages finish, the checkpoint completes.

If the source has no changes, the transform waits for the next cycle without necessarily creating a new checkpoint. If the previous checkpoint is still running, the scheduled check skips and retries on the next cycle.

## 5. First Checkpoint vs. Subsequent Checkpoints

The first checkpoint typically processes all historical data matching the source query. Consequently, it is usually the most resource- and time-intensive checkpoint, especially when the source spans years of data or high cardinality.

Subsequent checkpoints use change detection to target changed groups. For instance, if a transform groups by customer and only customers A and C received new events, the transform focuses on updating results for A and C rather than recomputing every customer.

When `date_histogram` is used in `group_by`, the transform can also detect changed time buckets and update only those buckets.

Do not judge continuous transform performance solely from the first checkpoint. Measure initial bootstrap time separately from steady-state incremental runs.

## 6. Timestamps Inside Checkpoints

The Stats API exposes details about the last completed checkpoint and the next checkpoint. Key fields include:

- `checkpointing.last.checkpoint`: sequence number of the latest completed checkpoint.
- `checkpointing.last.timestamp_millis`: timestamp when the latest checkpoint was recorded.
- `checkpointing.last.time_upper_bound_millis`: upper bound of the time window processed by the checkpoint.
- `checkpointing.changes_last_detected_at`: latest time the transform detected source changes.
- `checkpointing.next`: details of the next checkpoint if being prepared or running.

`timestamp_millis` and `time_upper_bound_millis` carry different meanings. The timestamp shows when the checkpoint occurred; the time upper bound indicates the data-time boundary covered by the checkpoint. For transforms using `date_histogram`, this upper bound may be aligned to bucket boundaries.

Do not treat the checkpoint completion time as if it were the latest business event timestamp. One event can be ingested after another while carrying an older business event timestamp.

## 7. Choosing the Sync Time Field

A continuous transform must declare `sync.time.field`, a `date` field used to detect new or modified data.

Example:

```json
{
  "sync": {
    "time": {
      "field": "event.ingested"
    }
  }
}
```

Elastic recommends using an **ingest timestamp** in most cases. If data follows ECS, `event.ingested` can be used. If the field does not exist yet, it can be populated via an ingest pipeline using `_ingest.timestamp`.

Avoid defaulting to business event times such as `order_date` or device-generated timestamps as the sync field. Events can arrive late, out of order, or carry historical timestamps. If a document's timestamp falls outside the current checkpoint window, the transform may fail to detect that change.

Separate the two roles:

- `event.ingested`: used for checkpointing and change detection.
- `event.created`, `order_date`, or business timestamps: used for grouping, filtering, or aggregation calculations.

The sync field should be an indexed field in the source. Using a runtime field as the time field can slow down transforms because Elasticsearch must evaluate values at search time.

## 8. Adding an Ingest Timestamp with an Ingest Pipeline

If the source lacks an ingest timestamp, create an ingest pipeline:

```http
PUT /_ingest/pipeline/set_event_ingested
{
  "description": "Record the timestamp when a document is ingested into Elasticsearch",
  "processors": [
    {
      "set": {
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}"
      }
    }
  ]
}
```

Then attach the pipeline to indexing requests or configure it as the default pipeline on the appropriate source index. The field mapping should be `date`.

Example mapping:

```http
PUT /orders-events-v1
{
  "mappings": {
    "properties": {
      "event": {
        "properties": {
          "ingested": {
            "type": "date"
          }
        }
      },
      "order_date": {
        "type": "date"
      },
      "customer_id": {
        "type": "keyword"
      },
      "total_amount": {
        "type": "double"
      }
    }
  }
}
```

When using a pipeline, verify that actual documents contain `event.ingested` and parse cleanly with expected formats/time zones. If some documents lack the sync field, the transform may skip them during change detection.

## 9. Frequency: Source Polling Interval

`frequency` sets the interval between scheduler checks for changes in the source index. The default is `1m`; supported values range from `1s` to `1h`.

Example:

```json
{
  "frequency": "2m"
}
```

A shorter `frequency` lets the transform detect changes more often, at the cost of more frequent checks and higher search/index workload. A longer `frequency` eases cluster load while making the destination lag further behind.

`frequency` is not a latency SLA, nor does it mean a checkpoint finishes on every tick. If the prior checkpoint is still running, the next scheduled trigger can be skipped and retried on the following cycle.

Choose `frequency` based on ingest rate, freshness requirements, average checkpoint duration, and remaining cluster headroom. Do not set `1s` just because you want a dashboard to refresh quickly.

## 10. Delay: Leaving Room for Delayed Data

`sync.time.delay` shifts the search window's upper bound backward relative to current time. The default is `60s`.

Example:

```json
{
  "sync": {
    "time": {
      "field": "event.ingested",
      "delay": "90s"
    }
  }
}
```

If current time is 10:00 and `delay` is 90 seconds, the transform processes data only up to around 09:58:30 rather than trying to read the very newest data immediately. This gives newly ingested documents time to become searchable before the checkpoint scans them.

`delay` should reflect real-world ingestion latency: queues, batch producers, network, ingest pipelines, and refresh visibility. Too small a delay increases the risk of missing documents that are not yet searchable; too large a delay keeps the destination staler.

`delay` is not a mechanism that automatically recovers documents with arbitrary historical timestamps. If events arrive very late with timestamps older than the upper bound, use an ingest timestamp as the sync field or build a separate backfill workflow.
## 11. Frequency, Delay, and Update Latency

Observed latency at the destination is shaped by multiple factors:

```text
Observed freshness lag
  ≈ ingest visibility delay
  + sync delay
  + scheduler wait
  + checkpoint processing time
  + destination refresh visibility
```

This is an estimation model for planning, not an exact SLA formula. A checkpoint may run longer than `frequency`; in that case, the scheduler cannot complete checkpoints at the nominal interval.

Configuration examples:

| Frequency | Delay | Characteristics |
|---|---|---|
| 30s | 30s | Frequent updates; requires stable ingestion and sufficient cluster capacity. |
| 1m | 60s | Common defaults; fits workloads with short ingest delays. |
| 5m | 2m | Reduces check frequency; fits dashboards not needing minute-level updates. |
| 15m | 5m | Cuts overhead for large transforms; tolerates higher destination lag. |

Do not sum these numbers into a hard latency guarantee. Measure p50/p95 checkpoint durations and actual freshness on representative data.

## 12. Business Example: Aggregating Orders by Customer and Day

Suppose source index `orders-events-*` stores order events with these fields:

| Field | Data Type | Purpose |
|---|---|---|
| `customer_id` | keyword | Group by customer |
| `order_id` | keyword | Count orders |
| `order_date` | date | Group by business day |
| `total_amount` | double | Sum total revenue |
| `event.ingested` | date | Synchronize checkpoints |

The goal is creating destination `orders-customer-daily`, where each document represents one customer on one day, containing order count, revenue, and latest ingest time.

Use `event.ingested` as the sync field because events can arrive late; use `order_date` as the `date_histogram` field to analyze by business day.

## 13. Creating a Continuous Pivot Transform

Configuration example:

```http
PUT /_transform/orders-customer-daily
{
  "description": "Aggregate order count and revenue by customer and day",
  "source": {
    "index": "orders-events-*",
    "query": {
      "term": {
        "event_type": "order_completed"
      }
    }
  },
  "dest": {
    "index": "orders-customer-daily"
  },
  "frequency": "1m",
  "sync": {
    "time": {
      "field": "event.ingested",
      "delay": "90s"
    }
  },
  "pivot": {
    "group_by": {
      "customer_id": {
        "terms": {
          "field": "customer_id",
          "missing_bucket": false
        }
      },
      "order_day": {
        "date_histogram": {
          "field": "order_date",
          "calendar_interval": "day"
        }
      }
    },
    "aggregations": {
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      },
      "gross_sales": {
        "sum": {
          "field": "total_amount"
        }
      },
      "latest_ingest": {
        "max": {
          "field": "event.ingested"
        }
      }
    }
  }
}
```

This configuration creates one summary document for each `customer_id` and `order_day` pair. `frequency` polls the source every minute; `delay` holds back 90 seconds of recent data to avoid processing prematurely.

Fields used for `terms`, `date_histogram`, and aggregations need proper mappings. If documents lack `customer_id`, this example omits that group because `missing_bucket` is `false`.

## 14. Previewing Before Starting

Use the Preview API to inspect expected results and the inferred destination mapping:

```http
POST /_transform/_preview
{
  "source": {
    "index": "orders-events-*",
    "query": {
      "term": {
        "event_type": "order_completed"
      }
    }
  },
  "pivot": {
    "group_by": {
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      },
      "order_day": {
        "date_histogram": {
          "field": "order_date",
          "calendar_interval": "day"
        }
      }
    },
    "aggregations": {
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      },
      "gross_sales": {
        "sum": {
          "field": "total_amount"
        }
      }
    }
  }
}
```

Check sample documents, output field names, data types, and group counts. Preview helps spot unsuitable inferred mappings before the transform starts.

If custom mappings or settings like shard count are needed, create the destination index before starting the transform. Transforms infer mappings where possible, but you cannot rely on index templates to override every inferred mapping. For script-generated fields, inspect data types especially carefully and create destination mappings manually if needed.

## 15. Starting and Monitoring Transform State

After creating the transform, start it:

```http
POST /_transform/orders-customer-daily/_start
```

Retrieve configuration:

```http
GET /_transform/orders-customer-daily
```

Common states:

| State | Meaning |
|---|---|
| `started` | Transform is running but not currently actively indexing. |
| `indexing` | Transform is processing and writing documents. |
| `stopping` | Stopping in progress. |
| `stopped` | Stopped. |
| `failed` | Transform hit an error it cannot recover from under current retry policies. |
| `aborting` | Aborting processing. |

A transform in `started` state does not mean it is idle permanently. If no changes appeared in the source during the current cycle, the transform remains `started` while waiting for the next check.

## 16. Get Transform Stats API

The Stats API is the primary tool for monitoring checkpoints, progress, search/index timings, and health:

```http
GET /_transform/orders-customer-daily/_stats
```

You can request basic info with:

```http
GET /_transform/orders-customer-daily/_stats?basic=true
```

Starting in Elasticsearch 8.13, `basic=true` skips heavier statistics calculations such as `operations_behind`, `changes_last_detected_at`, `last_search_time`, and checkpoint timestamps. Use basic mode for lightweight checks, and full mode when investigating lag.

The Stats API requires the `monitor_transform` cluster privilege along with `read` and `view_index_metadata` on source indices. Accounts managing transforms need transform management privileges and appropriate source/destination permissions.

To manage transforms via Elasticsearch APIs, users need `manage_transform` or the built-in `transform_admin` role, plus `read` and `view_index_metadata` on the source. Destinations typically require `create_index`, `index`, `manage`, and `read`; if using a retention policy, `delete` is also required. If the transform uses an ingest pipeline, `read_pipeline` is required. The cluster must also have at least one node with the `transform` role.

## 17. Reading Checkpointing and Checkpoint Progress

Part of a stats response may look like:

```json
{
  "count": 1,
  "transforms": [
    {
      "id": "orders-customer-daily",
      "state": "indexing",
      "stats": {
        "documents_processed": 12500,
        "documents_indexed": 420,
        "search_failures": 0,
        "index_failures": 0,
        "exponential_avg_checkpoint_duration_ms": 18500
      },
      "checkpointing": {
        "last": {
          "checkpoint": 12,
          "timestamp_millis": 1790000000000,
          "time_upper_bound_millis": 1789999910000
        },
        "next": {
          "checkpoint": 13,
          "checkpoint_progress": {
            "total_docs": 3000,
            "docs_processed": 1200,
            "docs_indexed": 95,
            "docs_remaining": 1800,
            "percent_complete": 40
          }
        }
      },
      "health": {
        "status": "green"
      }
    }
  ]
}
```

The values above illustrate structure only. In real responses, some fields appear only while a checkpoint is actively running or when calling the full Stats API.

How to read it:

- `last.checkpoint`: latest completed checkpoint.
- `next.checkpoint`: currently processing or upcoming checkpoint.
- `checkpoint_progress.percent_complete`: progress of the current checkpoint if provided.
- `docs_remaining`: documents remaining to process in this checkpoint.
- `exponential_avg_checkpoint_duration_ms`: exponentially weighted moving average checkpoint duration.
- `health.status`: health status of the transform.

Do not assume `documents_processed` must equal `documents_indexed`. A transform can process many source documents while creating or updating far fewer summary documents because many source events collapse into one group.

## 18. Measuring Lag and How Far Behind Source Is

Several fields help evaluate whether a transform is keeping up with the source:

| Field | Usage |
|---|---|
| `operations_behind` | Indicates how much work the transform is lagging behind per transform measurement. |
| `changes_last_detected_at` | Most recent timestamp when source changes were detected. |
| `last_search_time` | Most recent time the transform searched the source. |
| `checkpointing.last.time_upper_bound_millis` | Upper time boundary processed by completed checkpoints. |
| `checkpoint_duration_time_exp_avg` | Trend of checkpoint completion duration. |
| `checkpoint_progress.percent_complete` | Progress of an active checkpoint. |

If `operations_behind` climbs steadily, checkpoint duration exceeds `frequency`, and `last_search_time` rarely updates, the transform may be falling behind change volume. Examine both source ingest rates and search/index timings rather than drawing conclusions from one field alone.

You can quickly inspect transforms using the CAT API:

```http
GET /_cat/transforms?v=true&h=id,state,checkpoint,checkpoint_progress,frequency,last_search_time,checkpoint_duration_time_exp_avg,documents_processed,documents_indexed
```

The CAT API is convenient for human operators scanning multiple transforms at once; the Stats API fits automated monitoring needing structured JSON.

## 19. Why Too Small a Delay Can Cause Missing Data

After a document is indexed, it is not immediately searchable. Refresh intervals and ingestion delays can cause a transform to run before the document appears in search results.

A continuous transform advances its inspection window chronologically without overlap. If a document carries a sync timestamp inside an already-scanned window while not yet searchable at the time the transform executed its search, that document can be missed by that checkpoint.

A small or zero delay raises this risk. Measure end-to-end time from event creation to indexing and search visibility, then pick a `delay` large enough to cover real latency and variance.

Do not pick an arbitrarily huge delay because the destination will lag needlessly. The goal is balancing completeness with freshness.

## 20. Late-Arriving Events and Out-of-Window Timestamps

Suppose a device generates an event with `event.created=08:00`, but because it was offline, the event is only ingested into Elasticsearch at 11:00.

If the transform syncs on `event.created` and the checkpoint has already reached 10:55, the 08:00 event may fall outside the new window and go undetected. Increasing `delay` only helps within expected latency bounds; events arriving hours or days late can still be missed.

A better design is:

- Record `event.ingested` when the document actually enters Elasticsearch.
- Use `event.ingested` as `sync.time.field`.
- Keep `event.created` as the business field for grouping or time-range analysis.
- If a source document is updated, refresh the ingest timestamp so the transform detects the change.
- For historical backfills, run a separate batch transform or a controlled backfill process.

## 21. Updating and Deleting Documents in the Source

Continuous transforms are best suited to append-mostly data with monotonically advancing timestamps. They carry important limitations:

- An entity is detected as changed only if its sync time field is also updated and falls inside the checkpoint window being evaluated.
- Modifying a document while keeping the old sync timestamp may leave the change undetected by the transform.
- When a document is deleted from the source, the transform does not automatically infer that the corresponding summary document should be removed from the destination.
- Removing old source indices from the index pattern can leave entities in the destination that existed only in the removed indices.

If business requirements demand accurate reflection of updates and deletes, design tombstones or change events carrying fresh ingest timestamps, or rebuild the transform/destination via a defined procedure. Do not treat continuous transforms as general-purpose CDC guaranteeing automatic propagation of every source deletion.

## 22. Handling Historical Data and Backfills

There are two distinct cases:

**Initial backfill:** creating a new transform to summarize all historical data. The first checkpoint processes everything matching `source.query`. Budget time, CPU, heap, disk I/O, and write load accordingly.

**Incremental backfill:** older data ingested after the transform has already advanced past that time range. If the sync field is event time, older documents may fall outside the active window. Use ingest timestamps for change detection or run a separate batch/backfill job.

Do not merely lower `frequency` to handle a backfill. With large data volumes, checkpoints can outlast the scheduler interval and strain the cluster. Narrow source queries, stage backfills in batches, or throttle the transform.

## 23. Handling Checkpoint Errors

Transform failures usually involve search or indexing issues. There are three failure categories:

| Error Category | Behavior |
|---|---|
| Temporary failure | Transform retries. After 10 consecutive failures, the transform transitions to `failed`. |
| Irrecoverable failure | Transform fails immediately, e.g., source index does not exist. |
| Adjustment failure | Transform adjusts processing settings and retries, e.g., lowering bucket count after a parent circuit breaker. |

When hitting a circuit breaker during composite aggregation, a transform can reduce page size and retry. If failures persist even at the minimum page size, the transform transitions to `failed`.

If the node running the transform fails, the transform can restart from the most recently persisted cursor position. Some work may be repeated, while the mechanism helps preserve consistency.

## 24. Diagnosing a Failed or Stalled Transform

Start with the Stats API:

```http
GET /_transform/orders-customer-daily/_stats
```

Inspect:

- `state` and `reason`.
- `health.status` and `health.issues`.
- `search_failures` and `index_failures`.
- `checkpoint_progress`, `docs_remaining`, and `percent_complete`.
- Which node is running the transform.
- Checkpoint duration and operations behind.

You can inspect persistent tasks:

```http
GET /_tasks?actions=data_frame/transforms*&detailed
```

Transform notifications are stored in `.transform-notifications-read`; query by transform ID:

```http
GET /.transform-notifications-read/_search
{
  "query": {
    "term": {
      "transform_id": "orders-customer-daily"
    }
  },
  "sort": [
    {
      "@timestamp": "desc"
    }
  ]
}
```

Inspect Elasticsearch logs on the node running the transform. If source shards are unhealthy or searches return partial results, resolve cluster/shard health before restarting the transform.

## 25. Tuning Frequency, Page Size, and Workload

Transforms rely on search aggregations and indexing. They cannot use fewer resources than the underlying search, aggregation, and indexing operations they execute.

Tuning levers:

- **Increase frequency interval**: lowers check frequency at the cost of staler destination data.
- **Narrow source query**: process only needed indices, event types, or time ranges.
- **Use indexed fields**: avoid runtime/script fields for sync fields and `group_by` where possible.
- **Tune `max_page_search_size`**: defaults to 500 buckets per page; raising it can boost throughput at higher memory and latency cost.
- **Use `docs_per_second`**: throttle processing speed to protect concurrent workloads.
- **Pre-create the destination index**: choose shard counts and mappings sized for the summary index.
- **Track checkpoint duration**: avoid checkpoints routinely taking longer than `frequency`.

`max_page_search_size` ranges from 10 to 65,536 and defaults to 500; on circuit breakers, transforms can automatically shrink page size. This setting must also stay compatible with `index.max_terms_count` because lists of changed entities are passed into `terms` queries.

## 26. Retention Policies and Destination Lifecycle

Transforms can use a retention policy to delete aged summary documents from the destination based on a date field.

Example:

```json
{
  "retention_policy": {
    "time": {
      "field": "order_day",
      "max_age": "90d"
    }
  }
}
```

Retention policies act on the destination index and never delete source documents. They require `delete` privileges on the destination index.

Avoid standard ILM rollover on a transform destination if the transform needs to update older summary documents. A transform writes to its current destination and cannot delete or update documents in previously rolled-over backing indices, which can create duplicate documents. Data streams are also unsupported as destinations because transforms require document updates and deletes.

When retaining time-series summaries, consider `date_histogram` grouping, retention policies, or purpose-built destination strategies.

## 27. Updating, Stopping, and Deleting Transforms

Update mutable properties:

```http
POST /_transform/orders-customer-daily/_update
{
  "frequency": "3m",
  "docs_per_second": 800
}
```

Updated properties (aside from `description`) take effect starting from the next checkpoint per API semantics. After updating, watch the next checkpoint to confirm the new configuration took effect.

Stop a transform:

```http
POST /_transform/orders-customer-daily/_stop
```

Restart it:

```http
POST /_transform/orders-customer-daily/_start
```

Delete a transform:

```http
DELETE /_transform/orders-customer-daily
```

Deleting a transform does not automatically remove its destination index or Kibana index patterns. Clean those up separately after verifying no downstream workloads depend on them.

To delete a `failed` transform, first stop it with `_stop?force=true`, then call the Delete Transform API.

## 28. Best Practices

- **Pick an ingest timestamp as the sync field**: detects newly arrived documents even when business event timestamps are old.
- **Use indexed fields**: sync and `group_by` fields are accessed frequently, so avoid runtime fields when possible.
- **Set delay from measured telemetry**: cover ingest/refresh delays and out-of-order arrivals.
- **Set frequency from freshness SLOs**: account for actual checkpoint durations and cluster headroom.
- **Evaluate the first checkpoint separately**: large initial bootstraps behave very differently from steady-state increments.
- **Monitor via Stats API**: track checkpoint duration, progress, operations behind, search/index failures, and health.
- **Respect delete semantics**: source deletions do not automatically remove corresponding summaries.
- **Use selective source queries**: avoid scanning irrelevant data.
- **Keep destination indices stable**: avoid data streams and ILM rollovers that cause duplicate entries.
- **Define destination mappings intentionally**: especially with scripts, numeric precision, and poorly inferred field types.
- **Throttle when necessary**: protect search/index workloads of other applications.
- **Maintain a separate backfill workflow**: do not expect continuous checkpoints to catch arbitrary historical timestamps.
- **Retain logs and notifications**: crucial for debugging failed transforms and stalled checkpoints.

## 29. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Destination lags behind frequency | Checkpoints take too long or scheduler skips ticks while prior checkpoint runs | Inspect checkpoint duration and operations behind; lower workload or raise interval |
| Late documents never appear | Sync field uses old event time or delay is too small | Switch to ingest timestamp, raise delay based on measurements, or backfill separately |
| Source updates do not update summary | Sync field was not updated alongside the document | Refresh sync timestamp on updates or emit new events |
| Source deletes leave stale summaries | Continuous transforms do not automatically sync source deletes | Use tombstones, cleanup jobs, retention policies, or rebuild destination |
| Transform fails with circuit breaker | Composite aggregation/page size exceeds available memory | Reduce page size, narrow source query, reduce concurrency, or add capacity |
| First checkpoint takes very long | Must process all historical data | Run during off-peak hours, stage backfills, or narrow source query |
| `search_failures` increasing | Unhealthy source shards, timeouts, or partial search results | Check source cluster health, shard failures, and logs |
| `index_failures` increasing | Mapping mismatch, ingest pipeline error, or destination write rejections | Inspect destination mapping, pipeline, and indexing errors |
| Wrong destination mappings | Inferred mappings unsuitable or scripts generate dynamic fields | Preview transform and manually create destination mappings before starting |
| High resource consumption | Frequency too short, broad query, large page size, or too many concurrent transforms | Increase frequency, narrow source, throttle, and profile each transform |
| Duplicate documents after ILM rollover | Transform cannot delete documents from older destination indices | Avoid standard ILM rollover on destinations; design around `date_histogram`/retention |
| Destination remains after deleting transform | Delete Transform leaves destination indices intact | Delete index separately after verifying no consumers remain |

## 30. Practice Exercises

**Exercise 1 — Checkpoints.** When does a continuous transform create a checkpoint?

*Answer:* When the scheduler checks the source and detects new or modified data to apply to the destination. If no changes exist, it waits for the next cycle.

**Exercise 2 — Frequency.** What is the default `frequency` and what does it mean?

*Answer:* `1m`; it is the interval between source change checks, not a guarantee that a checkpoint completes every minute.

**Exercise 3 — Delay.** Why is `sync.time.delay` set to 90 seconds?

*Answer:* To shift the time upper bound backward, giving newly ingested data time to become searchable and reducing the chance of missing delayed events.

**Exercise 4 — Sync field.** Why prefer `event.ingested` over `event.created`?

*Answer:* Ingest timestamps reflect when Elasticsearch receives data; event timestamps can be old or arrive out of order, potentially falling outside the checkpoint window.

**Exercise 5 — First checkpoint.** Why does the first checkpoint usually take longer than subsequent checkpoints?

*Answer:* It must aggregate all matching source data, whereas subsequent checkpoints usually process only changed entities or time buckets.

**Exercise 6 — Change detection.** A transform groups by customer. If only customers A and C have new events, must the transform recompute every customer?

*Answer:* No. Change detection can limit updates to the changed entities.

**Exercise 7 — Latency.** Why can destination lag exceed `frequency + delay`?

*Answer:* Because checkpoint processing time, scheduler wait, ingest visibility, and destination refresh also contribute to freshness lag.

**Exercise 8 — Late events.** An event carries a timestamp older than the time upper bound but was just ingested. How should this be handled?

*Answer:* Use an ingest timestamp as the sync field; keep the event time separately for analytics, or run a backfill.

**Exercise 9 — Source deletes.** Does a continuous transform automatically delete summary documents when source documents are deleted?

*Answer:* No. You must design tombstones, cleanup jobs, retention policies, or destination rebuilds.

**Exercise 10 — Stats.** Which API provides checkpoint progress, search/index failures, and operations behind?

*Answer:* `GET /_transform/{transform_id}/_stats`.

**Exercise 11 — Circuit breakers.** What can a transform do when composite aggregation triggers a circuit breaker?

*Answer:* Reduce page size and retry; if it still fails at the minimum page size, the transform transitions to `failed`.

**Exercise 12 — Destination.** Why are data streams unsuitable as transform destinations?

*Answer:* Transforms need to update and delete summary documents, whereas data streams are designed for append-only writes and do not support direct updates/deletes like standard indices.

## 31. References

- [Elastic — Transforms overview](https://www.elastic.co/docs/explore-analyze/transforms/transform-overview): pivot/latest, batch/continuous, and performance considerations.
- [Elastic — How checkpoints work](https://www.elastic.co/docs/explore-analyze/transforms/transform-checkpoints): checkpoint lifecycle, sync timestamps, change detection, and error handling.
- [Elastic — Transform limitations](https://www.elastic.co/docs/explore-analyze/transforms/transform-limitations): late-arriving data, update/delete semantics, page size, destination, and ILM limitations.
- [Elastic — Create a transform API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-transform-put-transform): source, pivot, sync, frequency, delay, and retention policy.
- [Elastic — Get transform stats API](https://www.elastic.co/docs/api/elasticsearch/v9/operation/operation-transform-get-transform-stats): checkpointing, progress, operations behind, health, and usage statistics.
- [Elastic — CAT transforms API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cat-transforms): monitoring multiple transforms and checkpoint columns.
- [Elastic — Update a transform API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-transform-update-transform): updating frequency, delay, page size, and transform properties.
- [Elastic — Transform troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/transform-troubleshooting): notifications, Stats API, task API, and Elasticsearch logs.
- [Elastic — Transforms at scale](https://www.elastic.co/docs/explore-analyze/transforms/transform-scale): optimizing frequency, source queries, destination shards, page size, and throughput.
- [Elastic — Transform setup and privileges](https://www.elastic.co/docs/explore-analyze/transforms/transform-setup): transform nodes and source/destination management privileges.

**Key takeaway:** Continuous transforms use a sync time field to detect changes, `frequency` to check periodically, and `delay` to avoid processing newly ingested data prematurely. A checkpoint completes only after changed entities or time buckets have been updated in the destination. Monitor via the Stats API, choose an ingest timestamp as the sync field, measure actual lag, and design explicitly for late-arriving data, updates, and deletes.
