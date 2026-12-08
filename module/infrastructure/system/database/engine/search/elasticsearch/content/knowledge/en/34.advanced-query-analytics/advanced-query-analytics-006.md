# Pivot and Latest Transforms for Building Aggregated Data

This lesson belongs to the **Advanced Queries and Analytics** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches how to use Elasticsearch for indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also covers hands-on shard administration, query optimization, security, backup, and connecting via Java or Spring Data Elasticsearch.

When applications need dashboards, reports, or views displaying the latest status of each entity, running complex aggregations on transactional indices for every request can consume excessive resources and increase latency. Elasticsearch Transform converts data from source indices into a destination index organized in a way better suited for read queries.

There are two common Transform modes. A **pivot transform** groups multiple documents along analytical dimensions and computes summary metrics. A **latest transform** selects the most recent document for each entity key, creating an index representing the latest state of every object. Choosing the right Transform type enables fast queryable datasets while clarifying how source changes update the destination index.

## Objectives

After this lesson, you will be able to:

- Explain Transforms and the role of the destination index in read models.
- Distinguish pivot transforms from latest transforms.
- Design `source`, `destination`, `group_by`, `aggregations`, and `unique_key`.
- Use preview to validate configuration before creating a Transform.
- Create and run batch transforms or continuous transforms.
- Understand sync fields, delay, checkpoints, and change-detection limitations.
- Monitor status, performance, and errors via the Transform Stats API.
- Safely operate, stop, restart, and rebuild aggregated data.

## 1. What Is a Transform?

A Transform is an Elasticsearch task that reads documents from one or more source indices, processes them according to its configuration, and writes results into a destination index. The destination index is tailored to a specific query pattern, such as:

- Revenue reports by day and customer.
- Order counts, average order value, and revenue by region.
- Latest status of each device.
- Current profile of each account aggregated from events.
- Metrics by product, store, or time window.

A Transform runs as a cluster-managed persistent task. It is not an ad hoc search query that the application sends whenever a user opens a dashboard. Once the Transform writes destination data, applications query the destination index using the Search API, simpler aggregations, or direct lookups.

### 1.1. Operating Model

```mermaid
flowchart LR
    A["Source indices<br/>orders-*"] --> B["Transform task"]
    B --> C{"Transform type"}
    C -->|Pivot| D["Group by + aggregations"]
    C -->|Latest| E["Latest document per key"]
    D --> F["Destination index"]
    E --> F
    F --> G["Dashboard / Search API"]
    H["Continuous sync field"] -.-> B
```

Transforms decouple reporting read workloads from transactional write index structures. Source indices continue serving writes and operational queries; the destination index holds data organized for analytical needs.

### 1.2. Batch vs. Continuous Transforms

| Execution Mode | How It Works | When It Fits |
|---|---|---|
| Batch | Processes source data present at run time and completes in one pass | Periodic reports, historical datasets, or analytical snapshots |
| Continuous | Runs continuously, detects changes via a sync field, and processes by checkpoint | Dashboards needing frequent updates, latest states, or near-real-time summaries |

Batch transforms do not monitor the source after finishing. When source data changes, the Transform must be re-run to produce updated results. Because batch transforms use composite aggregations to paginate without holding a single search context across the entire run, source modifications occurring mid-run may not be fully reflected in that pass's output. For workloads with continuous writes, pick an appropriate run window or use a continuous transform.

Continuous transforms rely on a `date`-type sync field to detect new changes. They process incrementally by checkpoint rather than re-scanning the entire source on every update. Continuous does not mean the destination updates instantaneously after every write; lag still depends on `frequency`, `delay`, cluster load, and checkpoint processing time.

## 2. Choosing Pivot or Latest?

The two Transform types answer different data questions.

### 2.1. Pivot Transform

A pivot transform groups source documents along one or more dimensions, then computes aggregations for each group. The output is one destination document representing each combination of `group_by` values.

For example, suppose the source contains orders:

| order_id | customer_id | event_time | amount |
|---|---|---|---:|
| O-1001 | C-01 | 2026-11-29 09:10 | 250000 |
| O-1002 | C-01 | 2026-11-29 10:20 | 150000 |
| O-1003 | C-02 | 2026-11-29 11:00 | 400000 |
| O-1004 | C-01 | 2026-11-30 08:30 | 300000 |

Grouping by day and customer produces a destination containing:

| day | customer_id | order_count | revenue |
|---|---|---:|---:|
| 2026-11-29 | C-01 | 2 | 400000 |
| 2026-11-29 | C-02 | 1 | 400000 |
| 2026-11-30 | C-01 | 1 | 300000 |

Pivot answers questions like "how many," "what is the total," "what is the average per group," or "what is the distribution over time."

### 2.2. Latest Transform

A latest transform picks the newest document for each entity based on one or more unique key fields and a sort field indicating recency.

Suppose the source holds device event history:

| device_id | event_time | status | firmware |
|---|---|---|---|
| D-01 | 09:00 | online | 2.1 |
| D-02 | 09:05 | offline | 2.0 |
| D-01 | 09:20 | warning | 2.1 |
| D-02 | 09:30 | online | 2.1 |

A latest transform with `unique_key` set to `device_id` and `sort` set to `event_time` outputs one document for `D-01` and one for `D-02`, preserving the full contents of each respective latest event.

Latest answers questions like "what is the current status of each device?", "what is the customer's latest address?", or "what is the latest version of each product?".

### 2.3. Decision Table

| Need | Choose | Result |
|---|---|---|
| Revenue by day and store | Pivot | One document per day/store combination |
| Order count and average value by customer | Pivot | Aggregated metrics per customer |
| Latest status of a device | Latest | One newest document per device |
| Most recent location of a vehicle | Latest | One newest document per vehicle |
| Full history of every event | Keep source index | Latest transform keeps only the most recent record per key |
| Multiple metrics per group | Pivot | One document containing aggregation fields |

Do not use latest to calculate sums or averages. Do not use pivot when the application needs all fields from the newest document and no aggregations.

## 3. Preparing Source and Destination Indices

### 3.1. Choosing the Source Index

The source can be a single index or an index pattern. Before creating a Transform, check:

- Mappings of `group_by`, `unique_key`, and `sort` fields.
- Data types and completeness of date fields.
- Whether `doc_values` is enabled on fields used for grouping, sorting, and aggregating.
- Document counts and cardinality of analytical dimensions.
- Whether the source query filters the exact subset of documents to aggregate.
- Whether documents are updated or deleted after the Transform has processed them.

`text` fields are generally unsuitable directly for `terms` grouping. To group by text, use a `keyword` multi-field such as `customer_name.keyword` or a normalized `keyword` field.

Numeric and date fields must have proper mappings. If a field has inconsistent data across indices in a pattern, the Transform may fail during searches or aggregations.

### 3.2. Choosing the Destination Index

The destination index stores the transformed results. Its name must be distinct from the source pattern so the Transform never reads back data it wrote itself.

Examples:

- Source: `orders-*`
- Destination: `orders-by-day`
- Source: `device-events-*`
- Destination: `latest-device-state`

You can let Elasticsearch create the destination index when the Transform starts, but in production you should consider pre-creating the index or an index template to control mappings, shards, replicas, analyzers, and lifecycle.

Explicit mappings prevent dynamic mapping from inferring wrong field types when source data contains nulls, numeric strings, or inconsistent formats. Inspect destination mappings after previewing and after the first run.

### 3.3. Preparing Privileges

The account creating and operating a Transform needs privileges to read the source, create or write the destination, and manage Transforms per cluster security policies. Dashboard accounts should have read-only access to the destination.

If the source contains multi-tenant data, verify source filters and access controls before aggregating. A Transform creates a new index; destination data must be protected with appropriate privileges, especially when the destination aggregates data from many source documents.

## 4. Pivot Transform: Multi-Dimensional Aggregation

### 4.1. Pivot Components

A pivot transform has three main parts:

- `source`: selects source indices and filter query.
- `group_by`: defines grouping dimensions such as `terms`, `histogram`, or `date_histogram`.
- `aggregations`: computes metrics per group, such as `sum`, `avg`, `min`, `max`, `value_count`, or `cardinality`.

A pivot transform creates a destination document for each combination of `group_by` buckets. Grouping by day, store, and product can expand destination document counts according to the actual combinations of those three dimensions.

### 4.2. Example: Aggregating Revenue by Day and Customer

Suppose source index `orders-*` has these fields:

- `order_id`: keyword.
- `customer_id`: keyword.
- `event_time`: date used for daily analysis.
- `ingested_at`: date recording when the document was ingested or updated.
- `amount`: numeric.
- `status`: keyword.

Create the destination index with the desired mapping:

```http
PUT /orders-by-day
{
  "mappings": {
    "properties": {
      "day": { "type": "date" },
      "customer_id": { "type": "keyword" },
      "order_count": { "type": "long" },
      "revenue": { "type": "double" },
      "average_order_value": { "type": "double" }
    }
  }
}
```

Create the pivot transform:

```http
PUT /_transform/orders-by-day-transform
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
    "index": "orders-by-day"
  },
  "pivot": {
    "group_by": {
      "day": {
        "date_histogram": {
          "field": "event_time",
          "calendar_interval": "1d"
        }
      },
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      }
    },
    "aggregations": {
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      },
      "revenue": {
        "sum": {
          "field": "amount"
        }
      },
      "average_order_value": {
        "avg": {
          "field": "amount"
        }
      }
    }
  }
}
```

Start the Transform:

```http
POST /_transform/orders-by-day-transform/_start
```

Check status:

```http
GET /_transform/orders-by-day-transform
GET /_transform/orders-by-day-transform/_stats
```

The destination contains one document per day and customer appearing in the source query. Aggregation fields are written into destination documents so dashboards can query them directly.

### 4.3. Choosing Appropriate group_by Clauses

| Grouping | Purpose | Examples |
|---|---|---|
| terms | Group by categorical values | `customer_id`, `category`, `region` |
| date_histogram | Group by time intervals | day, week, month |
| histogram | Group numbers into fixed intervals | price brackets, score ranges |
| geotile_grid | Group into geographic tiles | event density by region |

Grouping names and settings must match field data types. For `date_histogram`, choose calendar intervals when calendar boundaries like days or months are needed; choose fixed intervals when fixed duration windows are needed.

When using multiple `group_by` dimensions, combined cardinality can produce huge destination document counts. Before going to production, estimate combinations and check destination size.

### 4.4. Choosing Aggregations

Common metrics:

- `sum`: sum of values.
- `avg`: average.
- `min` and `max`: minimum/maximum values.
- `value_count`: number of present values of a field.
- `cardinality`: estimated count of distinct values.

`value_count` counts field values, which does not necessarily equal document count if the field is missing or multi-valued. If you need document counts per group, choose a field guaranteed to exist once per document or verify source data beforehand.

`cardinality` is a probabilistic estimate and should not be used when exact counts are strictly required. Review business requirements before selecting metrics.

### 4.5. Querying the Destination Index

After the Transform completes, applications can query the aggregated data:

```http
GET /orders-by-day/_search
{
  "size": 0,
  "query": {
    "range": {
      "day": {
        "gte": "2026-11-01",
        "lt": "2026-12-01"
      }
    }
  },
  "aggs": {
    "revenue_by_customer": {
      "terms": {
        "field": "customer_id"
      },
      "aggs": {
        "total_revenue": {
          "sum": {
            "field": "revenue"
          }
        }
      }
    }
  }
}
```

Reporting queries now execute against a smaller destination index that already holds daily/customer metrics. Moreover, if a dashboard only needs pre-computed totals, it can read destination documents directly without running another nested aggregation.

## 5. Latest Transform: Retaining the Newest Document per Key

### 5.1. Configuring Latest

A latest transform uses:

- `unique_key`: one or more fields identifying the entity.
- `sort`: the field used to identify the newest document.

`unique_key` should consist of stable fields with suitable mappings, usually `keyword` or numeric. The `sort` field must be a `date` field representing chronological recency. Check mappings and ensure this field is populated on documents to process before creating the Transform.

For example, each device emits many events, while the destination only needs the latest state:

```http
PUT /_transform/latest-device-state
{
  "source": {
    "index": "device-events-*"
  },
  "dest": {
    "index": "latest-device-state"
  },
  "latest": {
    "unique_key": [
      "device_id"
    ],
    "sort": "event_time"
  }
}
```

Start and monitor:

```http
POST /_transform/latest-device-state/_start
GET /_transform/latest-device-state/_stats
```

For each `device_id`, the destination retains the document with the highest `event_time`. Other fields on that document are preserved from the winning record rather than aggregated into metrics.

### 5.2. Composite Unique Keys

An entity may be identified by a combination of keys. For example, device status per device within each tenant:

```http
PUT /_transform/latest-tenant-device
{
  "source": {
    "index": "device-events-*"
  },
  "dest": {
    "index": "latest-tenant-device"
  },
  "latest": {
    "unique_key": [
      "tenant_id",
      "device_id"
    ],
    "sort": "event_time"
  }
}
```

Each `tenant_id` and `device_id` pair gets one latest document. Including tenant in `unique_key` prevents merging two distinct entities that happen to share the same `device_id` across different tenants.

### 5.3. Choosing the Right Sort Field

The sort field must reflect the update order required by business logic. You can use `event_time`, `updated_at`, or a sequence number if ordering is guaranteed.

If two documents with the same key share the exact same sort value, determining which record is newest may not match intended business order. Design a sort field with unambiguous ordering, such as a sufficiently granular timestamp or monotonically increasing sequence.

Do not rely on device-reported event times if device clocks can drift or events arrive late. When the goal is the most recent update received by the ingestion system, an ingestion/update timestamp controlled by the pipeline can be more reliable.

### 5.4. Latest Does Not Preserve History

A latest transform keeps only one document per key. Older records no longer exist as separate documents in the destination. If historical lookup is needed, keep the source index or add a pivot transform for historical statistics.

A latest destination works well for status screens, active device lists, current profiles, or fast-read indices. It does not replace the event log or raw source of truth.

## 6. Previewing Before Creating a Transform

The Transform Preview API lets you verify configuration and inspect sample output documents before creating a persistent task.

Example pivot preview:

```http
POST /_transform/_preview
{
  "source": {
    "index": "orders-*",
    "query": {
      "term": {
        "status": "paid"
      }
    }
  },
  "pivot": {
    "group_by": {
      "day": {
        "date_histogram": {
          "field": "event_time",
          "calendar_interval": "1d"
        }
      },
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      }
    },
    "aggregations": {
      "revenue": {
        "sum": {
          "field": "amount"
        }
      }
    }
  }
}
```

Preview returns sample documents and the inferred destination mapping. Use the output to verify:

- Destination field names are correct.
- Data types match dashboard expectations.
- Groups are not unexpectedly split by missing values or date formats.
- Aggregations yield sensible values.
- Whether the destination requires a pre-defined mapping.

Preview does not replace testing on a full dataset. It returns only a sample of results and does not measure the full production cost of running the Transform.

## 7. Continuous Transforms and Sync Fields

### 7.1. How Continuous Transforms Detect Changes

A continuous transform needs a `date` sync field in the source. Elasticsearch uses this field's value to identify new changes since the previous checkpoint.

Suppose a source has:

- `event_time`: when the event actually occurred, used to `group_by` day.
- `ingested_at`: when the document was written or updated in the system, used for sync.

These two fields serve different purposes. If an event occurred at 09:00 but arrived at 09:20, using `event_time` as the sync field could cause the late event to fall outside the already-processed checkpoint window. Using an ingestion/update timestamp is safer when every new write must be caught.

### 7.2. Configuring Continuous Pivot

Add `sync.time` to a pivot transform:

```http
PUT /_transform/orders-by-day-continuous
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
    "index": "orders-by-day-live"
  },
  "frequency": "1m",
  "sync": {
    "time": {
      "field": "ingested_at",
      "delay": "60s"
    }
  },
  "pivot": {
    "group_by": {
      "day": {
        "date_histogram": {
          "field": "event_time",
          "calendar_interval": "1d"
        }
      },
      "customer_id": {
        "terms": {
          "field": "customer_id"
        }
      }
    },
    "aggregations": {
      "order_count": {
        "value_count": {
          "field": "order_id"
        }
      },
      "revenue": {
        "sum": {
          "field": "amount"
        }
      }
    }
  }
}
```

`frequency` sets the interval at which the Transform checks and processes changes. `delay` provides a buffer giving briefly delayed documents time to become visible before the checkpoint advances.

The values 1 minute and 60 seconds are examples only. Choose `frequency` and `delay` according to actual ingest lag, dashboard freshness requirements, and processing overhead.

### 7.3. Delay Does Not Catch Arbitrarily Late Events

`delay` handles routine ingestion latency. It does not guarantee catching a very late document carrying a sync timestamp older than an already-completed checkpoint window.

To handle late-arriving data:

- Use a sync field representing actual ingestion or update time.
- Ensure every document modification updates the sync field.
- Set `delay` based on measured ingest latency distributions.
- Monitor events arriving later than `delay`.
- Maintain a reconciliation or rebuild workflow for severely late data.

Do not use an immutable event timestamp as the sync field if the application regularly updates old documents without changing that timestamp.

### 7.4. Source Updates and Deletes

Continuous transforms detect changed entities using the sync field and the checkpoint time window. When updating a document, the application must update the sync field so its new value falls within the window checked by the next checkpoint. If a document is modified without updating the sync field, or the new timestamp falls outside the unprocessed window, the Transform may miss the change.

Deleting a document from the source does not produce a new sync timestamp for the Transform to read. Therefore, never assume source deletes will automatically remove corresponding destination documents. Deleting old source indices from the source pattern can also leave behind entities in the destination that existed only in the deleted indices. If business logic involves deletes or status transitions that exclude documents from the source query, design destination reconciliation—such as soft-delete status flags instead of physical deletes, controlled rebuilds, or separate cleanup jobs.

This applies to both pivot and latest: the destination is a projection maintained by Transform rules, not a full replica where every source mutation propagates automatically.

## 8. Checkpoints and Transform State

### 8.1. What Is a Checkpoint?

Continuous transforms divide processing into checkpoints. Each checkpoint marks a batch of changes processed by the Transform. Once a checkpoint completes, the Transform can move on to subsequent changes.

Checkpoints help you:

- Track how far the Transform has progressed.
- Measure lag between source and destination.
- Tell whether the Transform is keeping up with ingestion.
- Identify search or indexing errors during runs.
- Track progress after restarts or recovery.

A checkpoint is not a snapshot backup; it represents task progress state.

### 8.2. Inspecting Stats

```http
GET /_transform/orders-by-day-continuous/_stats
```

The stats response can include:

- `state`: current Transform state.
- `checkpointing`: current checkpoint and progress details.
- `documents_processed`: number of source documents processed.
- `documents_indexed`: number of documents written to the destination.
- `pages_processed`: number of composite pages read.
- `search_failures` and `index_failures`: failures encountered during processing.
- Timing metrics for processing, triggers, and indexing.

Field names and response shapes can vary across versions. Inspect actual responses and rely on fields provided by your deployed version.

### 8.3. Assessing Whether a Transform Is Keeping Up

A Transform in `started` state is not necessarily keeping pace with the source. Compare checkpoints, processing duration, and ingest rates.

Signs worth investigating:

- New checkpoints fail to complete across multiple cycles.
- Pending operations or changes behind grow continuously.
- Search or indexing failures climb.
- Destination stops updating despite new source writes.
- Transform repeatedly retries or stops due to errors.
- Cluster CPU, heap, disk, or thread pools are under heavy pressure.

Destination lag also includes `frequency`, `delay`, and checkpoint processing duration. When setting dashboard SLAs, measure end-to-end latency from source write to destination visibility.

## 9. Tuning Performance and Cost

### 9.1. Reduce Source Data Volume

Often the highest-impact optimization is feeding only necessary documents into the Transform:

- Use a `source.query` to filter document types.
- `group_by` only truly required dimensions.
- Choose aggregations tailored to the business question.
- Keep source mappings clean with `doc_values` enabled on processed fields.
- Avoid grouping on excessively high-cardinality fields when unnecessary.

A pivot with multiple high-cardinality dimensions can generate huge bucket counts and destination sizes. Estimate combinations before running across full datasets.

### 9.2. Page Size and Processing Speed

Pivot and latest transforms read data in composite aggregation pages. `settings.max_page_search_size` tunes the initial page size per checkpoint; larger values reduce query count but increase per-page memory and processing cost. Common defaults are 500 for pivot and 5,000 for latest; configurable bounds are 10 to 65,536. Upon hitting a circuit breaker, Elasticsearch can automatically reduce page size to continue processing.

Adjust incrementally and observe:

- Processing time per checkpoint.
- Pages and documents processed.
- Heap, CPU, and search thread pools.
- Indexing pressure on the destination.
- Failure or retry rates.

Do not raise page size simply hoping to make the Transform faster. If nodes are low on heap or source shards face heavy search traffic, oversized pages can overload the cluster.

### 9.3. Frequency and Delay

Shorter `frequency` updates the destination more often but increases check cycles and overhead. Longer `frequency` reduces overhead at the cost of higher data staleness.

Longer `delay` accommodates late ingestion, while delaying fresh updates in dashboards. Balance freshness expectations against measured ingest pipeline latency distributions.

### 9.4. Isolating Destination from Source Workloads

The destination should have mappings and shard counts tuned for read queries. It does not always need the same primary shard count as the source; size it according to output volume, node count, read concurrency, and scaling needs.

You can use an alias or data view in the application layer to abstract physical index names, while planning how aliases and destinations swap during Transform rebuilds. Never allow a Transform to accidentally read its own destination through the source pattern.

## 10. Operating Transforms

### 10.1. Listing and Reading Configuration

```http
GET /_transform/_all
GET /_transform/orders-by-day-transform
```

Inspect `source`, `dest`, `pivot`/`latest`, `sync`, `frequency`, and `settings` before modifying or restarting.

### 10.2. Stopping a Transform

Stop a Transform:

```http
POST /_transform/orders-by-day-continuous/_stop?wait_for_completion=true
```

Stopping may take time while finishing in-flight work. While stopped, the destination retains previously written results.

### 10.3. Restarting

```http
POST /_transform/orders-by-day-continuous/_start
```

After starting, check stats and checkpoints to confirm the Transform resumes smoothly. Do not delete the destination merely to work around a transient error without understanding the impact.

### 10.4. Deleting a Transform

Stop a Transform before deleting its configuration:

```http
POST /_transform/orders-by-day-continuous/_stop?wait_for_completion=true
DELETE /_transform/orders-by-day-continuous
```

By default, deleting a Transform definition does not delete the destination index. The API accepts `delete_dest_index=true` to remove the destination along with the Transform; use this only after checking consumers, aliases, dashboards, and retention requirements. Without this parameter, the destination is preserved.

### 10.5. Resetting and Rebuilding

When all data must be recomputed, you may need to reset the Transform or create a new Transform with a fresh destination. Resetting requires the Transform to be stopped (or using `force` under controlled procedures). If the destination index was auto-created by the Transform, resetting deletes it; if created manually, resetting does not automatically delete it. Verify how the destination was created before resetting.

Example reset after stopping the Transform:

```http
POST /_transform/orders-by-day-continuous/_reset
```

Before resetting:

1. Check whether applications are actively querying the destination.
2. Prepare a snapshot or rollback plan if destination data is critical.
3. Verify source queries and mappings have been fixed.
4. Execute the reset during an appropriate maintenance window.
5. Restart and wait for the first checkpoint to complete.
6. Reconcile counts and metrics against the source or a reference query.

Do not use reset to fix an unresolved mapping or permission bug. The underlying error will simply recur on the next run.

## 11. Data Design and Result Verification

### 11.1. Reconciling Pivot Against Direct Aggregations

To validate a pivot, run an equivalent aggregation directly on the source with matching filters, `group_by`, and metrics. Compare several representative groups between the aggregation output and destination documents.

Example checking order count and revenue for one customer on one day:

```http
GET /orders-*/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "paid" } },
        { "term": { "customer_id": "C-01" } },
        {
          "range": {
            "event_time": {
              "gte": "2026-11-29T00:00:00Z",
              "lt": "2026-11-30T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "revenue": {
      "sum": {
        "field": "amount"
      }
    },
    "orders": {
      "value_count": {
        "field": "order_id"
      }
    }
  }
}
```

Compare against the corresponding document in the destination. If they differ, check `date_histogram` time zones, source queries, late-arriving documents, missing fields, and the latest checkpoint.

### 11.2. Reconciling Latest Against Source

For a latest transform, pick a few `unique_key` values and query the source by key sorted descending on the same sort field. The top document should match the destination document.

If results do not match:

- Check whether `unique_key` truly identifies the entity.
- Check whether the sort field has nulls or mismatched types.
- Check for duplicate timestamps or clock skew.
- Check whether `source.query` excluded the newest document.
- Check whether the Transform has processed the latest checkpoint.

### 11.3. Destination Is Derived Data

The destination index is derived data built from source data and Transform configuration. Establish clearly which source is authoritative, whether the destination can be rebuilt, and who owns consistency checks.

Avoid manually updating documents in the destination while a Transform manages it. Manual edits may be overwritten on the next run or drift out of sync with the source.

If a dashboard needs a new computed field, update the Transform or build a new versioned destination projection, then switch consumers once results are verified.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Preview reports missing field | Source mapping differs from expectations | Inspect mappings and index pattern |
| Terms grouping fails or behaves oddly | Used `text` field instead of `keyword` | Use `keyword` multi-field or proper mapping |
| Transform fails to create destination | Missing privileges or mapping conflict | Read Transform Stats and cluster logs |
| Latest picks the wrong document | Sort field does not reflect business order | Check timestamps, sequences, and ties |
| Destination stops updating | Sync field not advancing or Transform has not checkpointed | Inspect sync field values and checkpoints |
| Late-arriving data missing | Sync timestamp falls outside processed window | Use ingestion/update timestamp and reconcile |
| Destination retains deleted source docs | Source deletes do not emit timestamped changes | Design cleanup/rebuild or tombstone states |
| Transform runs slowly | High cardinality, page size, source load, or destination indexing | Check stats, node resources, and `group_by` |
| Checkpoint fails | Search/index failures or overloaded cluster | Read failure details and fix root cause |
| Reset does not clear error | Configuration or permissions still broken | Fix root cause before resetting |

## 13. Hands-On Lab

Build a lab with two data streams.

### Lab A: Revenue Pivot

Source index `orders-lab` has documents with fields:

- `order_id`: keyword.
- `customer_id`: keyword.
- `event_time`: date.
- `ingested_at`: date.
- `amount`: double.
- `status`: keyword.

Tasks:

1. Create the source index and ingest at least 100 orders across multiple customers and days.
2. Create destination index `orders-by-day-lab`.
3. Use Transform Preview to inspect daily/customer `group_by`.
4. Create a batch pivot transform with `order_count`, `revenue`, and `average_order_value`.
5. Start the Transform and wait for completion.
6. Compare 3 random groups against direct aggregations on the source.
7. Create a continuous transform using `ingested_at` as the sync field.
8. Add new documents, wait for a checkpoint, and inspect the destination.
9. Update an old document while advancing `ingested_at`, verifying the related group updates.
10. Delete a source document, observe, and document how the destination reflects delete-detection limitations.

### Lab B: Latest Device Status

Source index `device-events-lab` has `device_id`, `event_time`, `ingested_at`, `status`, and `firmware`.

Tasks:

1. Ingest multiple events per device.
2. Create a latest transform with `unique_key` as `device_id` and `sort` as `event_time`.
3. Verify the destination has exactly one document per device.
4. Add a new event with a larger `event_time` and newer `ingested_at`.
5. Wait for the checkpoint and verify the destination updates.
6. Create two events with identical timestamps to evaluate sort field suitability.
7. Try adding `tenant_id` to `unique_key` and test devices sharing IDs across tenants.
8. Compare latest results against a source query sorted descending.

Discussion questions:

- How do pivot and latest differ in destination document structure?
- When should an ingestion timestamp be used as the sync field instead of an event timestamp?
- Why does `delay` not guarantee catching every late-arriving event?
- If a source document is deleted, why might the destination retain stale data?
- How does `group_by` cardinality affect destination document count?
- Why is preview insufficient for evaluating production performance?
- When should you create a new Transform and destination rather than modifying a live projection in place?
- How do you prove a destination is consistent with its source?

## 14. Production Readiness Checklist for Transforms

- [ ] Defined the business question and chose pivot or latest appropriately.
- [ ] Verified source mappings and field types.
- [ ] Selected proper `group_by` and aggregations, or `unique_key` and `sort`.
- [ ] Checked cardinality and estimated destination size.
- [ ] Ran Transform Preview and inspected sample documents.
- [ ] Prepared destination mappings, shards, and lifecycle.
- [ ] Separated destination naming from the source pattern.
- [ ] Granted source, destination, and Transform privileges under least privilege.
- [ ] Chose batch or continuous based on freshness requirements.
- [ ] Selected a reliable sync field representing ingestion/update time.
- [ ] Tuned `delay` and `frequency` from measured data.
- [ ] Designed handling for late arrivals, updates, and deletes.
- [ ] Monitored checkpoints, documents processed/indexed, and failures.
- [ ] Reconciled results against reference aggregations or source queries.
- [ ] Prepared stop, start, reset, and rebuild procedures.
- [ ] Established the source as authoritative and the destination as a rebuildable projection.

Transforms produce projections tailored for analytics and read queries. Pivot summarizes multiple documents into grouped metrics; latest keeps the newest document per entity key. For reliable operations, choose the right destination structure, use a trustworthy sync field, monitor checkpoints, and validate results against the source. Treat the destination as derived data rebuildable through an explicit process rather than a replacement for the authoritative operational store.
