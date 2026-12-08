# Pipeline Versioning, Safe Updates, and Performance Monitoring

## 1. Why manage the ingest pipeline lifecycle?

An ingest pipeline is a sequence of processors executed by Elasticsearch before writing a document to an index. Pipelines can normalize data, rename fields, parse logs, enrich metadata, compute derived fields, route documents, or drop invalid documents.

Once a pipeline serves production traffic, changing a single processor can impact the entire write data flow:

- Fields can change types or structures.
- A processor may start rejecting previously valid documents.
- A new pipeline can increase CPU usage and reduce ingest throughput.
- Logic changes can cause new documents to be represented differently from older data.
- Multiple indices or applications may share the same pipeline ID.
- An uncontrolled update can switch every bulk request onto new logic simultaneously.

Therefore, pipelines must be managed like software components with versioning, testing, controlled releases, observability, and rollback.

Elasticsearch provides mechanisms to manage this:

- `version` and `_meta` fields in pipeline definitions to store business revision numbers and metadata.
- The `if_version` parameter on the Put Ingest Pipeline API for conditional updates, preventing concurrent overwrites.
- Versioned pipeline IDs, such as `orders-enrich-v1` and `orders-enrich-v2`, for parallel deployment.
- The Ingest Simulate API to test pipelines with sample documents.
- `index.default_pipeline` and `index.final_pipeline` to control pipelines bound to an index.
- `on_failure` and `ignore_failure` to handle processor errors.
- The Node Stats API to monitor document counts, execution times, failures, and processor states.

This lesson belongs to the **Ingest pipeline** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It ties together processor lifecycle, pipeline versioning, optimistic concurrency, rollout, rollback, failure handling, reindex/backfill, ingest node capacity, and monitoring.

After this lesson, you will be able to:

1. Explain pipeline ID, `version`, `_meta`, and `if_version`.
2. Distinguish version metadata from concurrency control.
3. Create new pipeline versions without overwriting running pipelines.
4. Test individual processors and full pipelines via the Simulate API.
5. Shift traffic using request pipelines or index settings.
6. Distinguish request pipelines, default pipelines, and final pipelines.
7. Handle errors with `ignore_failure`, `on_failure`, and failure metadata.
8. Roll back pipeline configurations safely.
9. Assess the impact of pipeline changes on already-indexed documents.
10. Backfill data safely using the Reindex API.
11. Monitor processor counts, times, failures, and ingest node capacity.
12. Optimize `grok`, `script`, `enrich`, `foreach`, bulk operations, and concurrency.

**Release principle:** create a new version, test with representative data, shift a portion of traffic, observe metrics, and only then expand. If issues arise, switch traffic back to a known-good pipeline.

## 2. Where do pipelines run in the indexing flow?

### 2.1. Position of ingest pipelines

Ingest pipelines run before documents are written to shards. Nodes with the `ingest` role accept requests and execute processors; only after processing finishes does the transformed document proceed to indexing.

~~~mermaid
flowchart TD
    A["Application sends Index / Bulk request"] --> B["Ingest node receives document"]
    B --> C["Request pipeline if specified"]
    C --> D["Default pipeline if no request pipeline"]
    D --> E["Final pipeline if configured"]
    E --> F["Indexing and shard routing"]
    F --> G["Document stored in index"]
~~~

The diagram illustrates the typical logical flow. When a request specifies a pipeline, that pipeline replaces the default pipeline. If no request pipeline is specified, Elasticsearch uses `index.default_pipeline` if present. Afterward, `index.final_pipeline` always executes if configured.

### 2.2. Three ways to attach a pipeline

| Attachment | Configuration | Behavior |
|---|---|---|
| Request pipeline | `pipeline` parameter in Index/Bulk request | Pipeline explicitly requested |
| Default pipeline | `index.default_pipeline` | Runs automatically when request specifies no pipeline |
| Final pipeline | `index.final_pipeline` | Always runs after request/default pipeline |

Requests can pass `pipeline=_none` to skip the default pipeline. This does not skip the final pipeline.

Final pipelines are useful for mandatory steps such as normalizing audit fields or attaching platform-managed metadata. Permissions to update index settings and swap pipelines must be tightly controlled to prevent accidentally disabling mandatory logic.

### 2.3. Pipeline processor and nested pipelines

A pipeline can invoke another pipeline via the `pipeline` processor. This helps reuse shared normalization steps:

~~~json
{
  "processors": [
    {
      "pipeline": {
        "name": "common-normalization-v1"
      }
    },
    {
      "set": {
        "field": "ingest_schema_version",
        "value": 2
      }
    }
  ]
}
~~~

Never create cycles where pipeline A calls B and B calls A. Nested pipelines also increase total executed processors and must be factored into the performance budget.

## 3. Defining pipelines with versions and metadata

### 3.1. Pipeline ID and version are two distinct concepts

The pipeline ID is the identifier referenced by requests or index settings, such as `orders-enrich-v2`.

The `version` field inside the body is a version number used by external deployment systems to track pipeline revisions. Elasticsearch does not interpret business meaning from this number. When updating with `if_version`, Elasticsearch verifies the current version and increments `version` upon a successful update. When updating without `if_version`, deployment systems can set `version` according to their own release conventions.

Example:

~~~http
PUT _ingest/pipeline/orders-enrich-v1
Content-Type: application/json

{
  "description": "Normalize orders and compute derived fields",
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "change_id": "ING-104",
    "released_at": "2026-11-29",
    "schema_version": 1
  },
  "processors": [
    {
      "set": {
        "field": "ingest_schema_version",
        "value": 1
      }
    }
  ]
}
~~~

Field meanings:

- `description`: describes the pipeline's purpose.
- `version`: version number for deployment systems to track revisions.
- `_meta`: arbitrary metadata for governance, owner, change ID, schema version, or release notes.
- `processors`: list of processors executed sequentially.

`_meta` does not replace `version` and must not be used as a concurrency control mechanism.

### 3.2. Inspecting the current pipeline

~~~http
GET _ingest/pipeline/orders-enrich-v1
~~~

The response returns the pipeline definition, including `description`, `version`, `_meta`, and `processors`. Use this API to verify what is actually stored on the cluster before deploying changes.

You can retrieve multiple pipelines at once:

~~~http
GET _ingest/pipeline/orders-enrich-v1,orders-enrich-v2
~~~

Do not rely solely on config files in a repository to assume the cluster received the new version. Always read back from Elasticsearch after deploying.

### 3.3. Version metadata is not optimistic locking

There are two separate needs:

- **version:** helps operators know which revision the pipeline logic is on.
- **if_version:** instructs Elasticsearch to update only if the pipeline's current version matches the expected value.

If two engineers read version 3 simultaneously and the first updates it to version 4, the second engineer sending a request with `if_version=3` has their update rejected instead of silently overwriting the newer revision.

Example conditional update. Suppose `GET` pipeline shows the current version is 3:

~~~http
PUT _ingest/pipeline/orders-enrich?if_version=3
Content-Type: application/json

{
  "description": "Normalize orders revision 4",
  "_meta": {
    "owner": "search-platform",
    "change_id": "ING-108"
  },
  "processors": [
    {
      "set": {
        "field": "ingest_schema_version",
        "value": 4
      }
    }
  ]
}
~~~

`if_version` evaluates against the currently stored pipeline version. If the version does not match, the update is not applied. When the update succeeds, Elasticsearch increments `version`; call `GET` on the pipeline to verify the new version. Always re-read the pipeline and resolve concurrent changes before retrying.

Avoid sending unnecessary updates because every successful conditional update increments the version. Tie versions to reviewed and released revisions.

### 3.4. When to reuse an ID vs. create a new ID?

| Strategy | Advantages | Risks / limitations |
|---|---|---|
| Update same pipeline ID with `if_version` | Preserves references from indices/apps | All traffic using that ID receives new behavior immediately after update |
| Create new versioned pipeline ID | Enables parallel testing and execution; rollback by changing reference | Requires updating requests or index settings |
| Shared nested sub-pipeline | Reuses normalization logic | Modifying the shared pipeline can affect multiple parent pipelines |

For high-impact changes, versioned IDs like `orders-enrich-v1` and `orders-enrich-v2` enable safer rollouts. For small, well-tested changes with a single management point, updating the same ID with `if_version` may be suitable.

## 4. Designing pipelines for safe releases

### 4.1. Separating pipelines by responsibility

Avoid stuffing all ingest logic into one giant pipeline. Split by responsibility:

- `common-normalization-v1`: trim, lowercase, string normalization.
- `orders-validate-v1`: required field checks.
- `orders-enrich-v2`: data enrichment and derived field computation.
- `orders-route-v1`: routing based on business conditions.
- `orders-final-v1`: mandatory steps at the end of the flow.

A parent pipeline invokes sub-pipelines via the `pipeline` processor. Split only when responsibility boundaries are clear and reuse brings genuine value; excessive nesting makes debugging and latency profiling harder.

### 4.2. Prefer declarative processors

Use built-in processors whenever sufficient:

| Need | Common processor |
|---|---|
| Assign value | `set` |
| Rename field | `rename` |
| Delete field | `remove` |
| Normalize types or structure | `convert`, `trim`, `lowercase` |
| Parse timestamp | `date` |
| Parse string by pattern | `grok` |
| Parse string by fixed delimiter | `dissect` |
| Iterate array elements | `foreach` |
| Custom transformation | `script` |
| Call shared pipeline | `pipeline` |
| Drop document conditionally | `drop` |
| Change destination index | `reroute` |
| Enrich reference data | `enrich` |

Dedicated processors are generally easier to read and measure than general-purpose scripts. Use Painless only when built-in processors cannot reasonably express the logic.

### 4.3. Idempotent design

An idempotent pipeline yields consistent results when the same document passes through the pipeline multiple times. This matters for retries, reindexing, and backfills.

Examples:

- Derive normalized fields from source fields rather than appending strings repeatedly on each run.
- Check field existence before renaming.
- Do not add onto an already-computed field if a subsequent run would add again.
- Use schema version markers to know which logic a document already underwent.
- Write scripts that tolerate `null` and missing fields.

Non-idempotent example:

~~~painless
ctx.title = ctx.title + " processed";
~~~

Running twice produces `"processed processed"`.

More stable example:

~~~painless
if (ctx.title != null) {
  ctx.normalized_title = ctx.title.toLowerCase().trim();
}
~~~

`normalized_title` is recomputed from the original `title` so changes do not accumulate across runs.

### 4.4. Keeping mapping contracts stable

Pipelines can create new fields or alter data types. Before rollout, verify:

- Target fields have the correct mapping types.
- Strings are not written to `long`/`date` fields.
- Objects are not created where the mapping expects a scalar.
- Scalars are not unexpectedly turned into arrays.
- Required fields carry valid values.
- Dynamic mapping does not create thousands of uncontrolled fields.
- Derived fields retain consistent semantics across old and new documents.

Pipelines do not replace mappings. Processors transform data, yet mappings still govern how Elasticsearch indexes the final values.

## 5. Testing pipelines with the simulate API

### 5.1. Simulating a stored pipeline

API:

~~~http
POST _ingest/pipeline/orders-enrich-v2/_simulate
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "order_id": "o-101",
        "title": "  Bluetooth Headphones  ",
        "gross_minor": 1200000,
        "cost_minor": 800000,
        "status": "paid"
      }
    }
  ]
}
~~~

Simulate runs the pipeline against mock documents and returns processed outputs. It does not write documents to an index.

### 5.2. Verbose mode

Enable verbose mode to inspect results after each processor:

~~~http
POST _ingest/pipeline/orders-enrich-v2/_simulate?verbose=true
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "order_id": "o-101",
        "title": "  Bluetooth Headphones  ",
        "gross_minor": 1200000,
        "cost_minor": 800000
      }
    }
  ]
}
~~~

Verbose responses help identify which processor created an invalid field or dropped data. Because they produce larger responses, use them only with small document sets during testing and debugging.

### 5.3. Simulating an unsaved pipeline

You can pass a pipeline definition directly to the simulate API:

~~~http
POST _ingest/pipeline/_simulate
Content-Type: application/json

{
  "pipeline": {
    "description": "Unreleased experimental pipeline",
    "processors": [
      {
        "trim": {
          "field": "title"
        }
      },
      {
        "lowercase": {
          "field": "title"
        }
      }
    ]
  },
  "docs": [
    {
      "_source": {
        "title": "  Wireless Headphones  "
      }
    }
  ]
}
~~~

This approach fits testing logic before creating an official pipeline ID.

### 5.4. Minimum test suite

Do not test only one clean document. Include these scenarios:

| Scenario | Data | What to verify |
|---|---|---|
| Happy path | All valid fields present | Values normalized properly |
| Missing optional | Missing non-required field | Pipeline continues cleanly |
| Missing required | Missing ID or required timestamp | `on_failure`/validation behaves properly |
| Null | Field set to `null` | No unexpected exceptions |
| Wrong type | Numbers sent as strings | Converted or handled properly on error |
| Empty string | Empty string / spaces | Normalized cleanly |
| Large payload | Large array/object | No abnormal overhead |
| Duplicate input | Document already has derived fields | Does not duplicate data |
| Malformed timestamp | Unparseable date | Failure path and error metadata accurate |
| Unknown category | Out-of-list value | Fallback or rejection works properly |

### 5.5. Simulate does not replace integration testing

Simulate verifies processor logic and outputs. It does not test full index mapping behavior, shard routing, bulk concurrency, dynamic mapping, ingest node pressure, or application privileges.

After simulation, test on a canary index with production-equivalent mappings before rolling out.

## 6. Handling processor errors

### 6.1. Failures can fail indexing requests

If a processor errors without error handling configured, the ingest request can fail for that document. In the Bulk API, read each item's result; a single bulk request can have both succeeding and failing items.

Never check only the HTTP status of the overall bulk response. Inspect `errors` and each item's `status`/`error`.

### 6.2. ignore_failure

`ignore_failure=true` allows the pipeline to continue when that processor fails:

~~~json
{
  "grok": {
    "field": "message",
    "patterns": [
      "%{TIMESTAMP_ISO8601:timestamp} %{LOGLEVEL:level} %{GREEDYDATA:body}"
    ],
    "ignore_failure": true
  }
}
~~~

Use when the processor is best-effort and the document remains valid if that step fails. Do not use `ignore_failure` to hide errors in required data or lose visibility into parse failures.

### 6.3. Processor-level on_failure

A processor can declare `on_failure` to handle errors locally:

~~~json
{
  "date": {
    "field": "event_time",
    "formats": [
      "ISO8601"
    ],
    "target_field": "@timestamp",
    "on_failure": [
      {
        "set": {
          "field": "ingest_error",
          "value": "invalid event_time"
        }
      },
      {
        "set": {
          "field": "ingest_status",
          "value": "quarantined"
        }
      }
    ]
  }
}
~~~

After processor-level `on_failure` completes, the pipeline can continue with the next processor. Define clearly whether the document is kept with an error status, routed to a quarantine index, or dropped.

### 6.4. Pipeline-level on_failure

A pipeline can have a shared `on_failure` to handle errors not handled locally by individual processors:

~~~http
PUT _ingest/pipeline/orders-safe-v1
Content-Type: application/json

{
  "description": "Pipeline with shared error handling",
  "processors": [
    {
      "convert": {
        "field": "gross_minor",
        "type": "long"
      }
    },
    {
      "date": {
        "field": "event_time",
        "formats": [
          "ISO8601"
        ],
        "target_field": "@timestamp"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest_status",
        "value": "failed"
      }
    },
    {
      "set": {
        "field": "ingest_error_message",
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "set": {
        "field": "ingest_error_processor",
        "value": "{{ _ingest.on_failure_processor_tag }}"
      }
    }
  ]
}
~~~

Useful failure metadata includes:

- `_ingest.on_failure_message`
- `_ingest.on_failure_processor_type`
- `_ingest.on_failure_processor_tag`
- `_ingest.on_failure_pipeline`

Use metadata to record errors or route documents to isolation. Do not expose full internal error messages via public APIs if they might contain sensitive details.

### 6.5. Tagging processors for observability

Adding `tag` identifies processors in verbose simulations and processor stats:

~~~json
{
  "date": {
    "tag": "parse-event-time",
    "field": "event_time",
    "formats": [
      "ISO8601"
    ],
    "target_field": "@timestamp"
  }
}
~~~

Use stable, meaningful, and ideally unique tags within a pipeline. Good tags help dashboards pinpoint slow or frequently failing processors.

### 6.6. Distinguishing ignore, quarantine, and drop

| Strategy | Outcome | When suitable |
|---|---|---|
| `ignore_failure` | Ignores processor error and continues | Optional step, data remains usable |
| processor `on_failure` | Handles error right at that processor | Errors with local fallbacks |
| pipeline `on_failure` | Handles unhandled errors across pipeline | Shared error policy |
| quarantine index | Stores failed document for investigation | Input data must not be lost |
| `drop` processor | Does not index document | Document is disallowed or unneeded |

Do not use `drop` to hide invalid data. If auditing is needed, persist error details per retention policy before discarding documents.

## 7. Safe updates with versioned pipeline IDs

### 7.1. Creating v2 alongside v1

Suppose v1 normalizes `title` and sets ingest schema version 1. Version v2 adds margin calculation and a default status:

~~~http
PUT _ingest/pipeline/orders-enrich-v2
Content-Type: application/json

{
  "description": "Order enrichment revision 2",
  "version": 2,
  "_meta": {
    "owner": "search-platform",
    "change_id": "ING-112",
    "schema_version": 2,
    "supersedes": "orders-enrich-v1"
  },
  "processors": [
    {
      "trim": {
        "tag": "trim-title",
        "field": "title",
        "ignore_missing": true
      }
    },
    {
      "lowercase": {
        "tag": "normalize-title",
        "field": "title",
        "ignore_missing": true
      }
    },
    {
      "script": {
        "tag": "calculate-margin",
        "lang": "painless",
        "source": """
          if (ctx.gross_minor != null && ctx.cost_minor != null) {
            ctx.margin_minor = ctx.gross_minor - ctx.cost_minor;
          }

          if (ctx.status == null) {
            ctx.status = 'pending';
          }

          ctx.ingest_schema_version = 2;
        """
      }
    }
  ]
}
~~~

Keep v1 active throughout canary testing and rollout. Never delete the old pipeline right after creating v2.

### 7.2. Testing v2 with multiple documents

~~~http
POST _ingest/pipeline/orders-enrich-v2/_simulate?verbose=true
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "order_id": "o-201",
        "title": "  TAI NGHE BLUETOOTH  ",
        "gross_minor": 1200000,
        "cost_minor": 800000,
        "status": "paid"
      }
    },
    {
      "_source": {
        "order_id": "o-202",
        "title": "Wireless Mouse",
        "gross_minor": 450000,
        "cost_minor": 260000
      }
    },
    {
      "_source": {
        "order_id": "o-203",
        "title": "Mechanical Keyboard"
      }
    }
  ]
}
~~~

Verify:

- `title` is trimmed and lowercased.
- `margin_minor` is created only when both `gross_minor` and `cost_minor` exist.
- `status` defaults to `pending` when missing.
- `ingest_schema_version` is `2`.
- Documents missing optional values still pass through the pipeline.
- No fields are accidentally mistyped or dropped.

### 7.3. Using a canary index

Create a canary index with a production-equivalent mapping and attach v2 as its default pipeline:

~~~http
PUT orders-canary
Content-Type: application/json

{
  "settings": {
    "index.default_pipeline": "orders-enrich-v2"
  },
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "gross_minor": {
        "type": "long"
      },
      "cost_minor": {
        "type": "long"
      },
      "margin_minor": {
        "type": "long"
      },
      "status": {
        "type": "keyword"
      },
      "ingest_schema_version": {
        "type": "integer"
      }
    }
  }
}
~~~

Test indexing a few representative documents into the canary index. Confirm documents are processed and mappings accept the exact types. Do not send sensitive production data to a canary index unless that environment shares identical access controls and safeguards.

### 7.4. Shifting traffic via request pipelines

Applications can specify a specific pipeline per request:

~~~http
POST orders-write/_bulk?pipeline=orders-enrich-v2
Content-Type: application/x-ndjson

{"index":{"_id":"o-301"}}
{"order_id":"o-301","title":"  Bluetooth Headphones  ","gross_minor":1200000,"cost_minor":800000}
{"index":{"_id":"o-302"}}
{"order_id":"o-302","title":"Mini Speaker","gross_minor":780000,"cost_minor":500000}
~~~

This suits rolling out by service, tenant, or application-controlled traffic percentage. Ensure all writers have migrated to the new pipeline before considering the rollout complete.

### 7.5. Switching the index's default pipeline

To have an index automatically apply the new pipeline to every writer not specifying one:

~~~http
PUT orders-write/_settings
Content-Type: application/json

{
  "index": {
    "default_pipeline": "orders-enrich-v2"
  }
}
~~~

The default pipeline is configured on a concrete index. If a write alias points to a physical index, settings must be updated on the actual write index. When rolling over to a new backing index, ensure templates or index-creation workflows set the right default/final pipelines.

### 7.6. Final pipelines for mandatory steps

Example configuring a final pipeline:

~~~http
PUT orders-write/_settings
Content-Type: application/json

{
  "index": {
    "final_pipeline": "orders-audit-final-v1"
  }
}
~~~

The final pipeline always executes after the request/default pipeline. The `pipeline=_none` request parameter does not bypass the final pipeline.

Use final pipelines for genuinely mandatory steps. If the final pipeline contains heavy logic, every write path into the index pays that cost.

## 8. Rollback and managing concurrent changes

### 8.1. Rollback with versioned IDs

When running v1 and v2 in parallel, rolling back only requires switching references back to v1.

Request-based rollback:

~~~http
POST orders-write/_bulk?pipeline=orders-enrich-v1
Content-Type: application/x-ndjson

{"index":{"_id":"o-401"}}
{"order_id":"o-401","title":"Headphones"}
~~~

Default pipeline rollback:

~~~http
PUT orders-write/_settings
Content-Type: application/json

{
  "index": {
    "default_pipeline": "orders-enrich-v1"
  }
}
~~~

Do not delete v2 immediately. Keep it around for investigation, comparison, and in-flight requests. Clean up only after the rollback window ends and no index or application references it.

### 8.2. Rollback does not revert already-indexed documents

Switching the default pipeline back to v1 affects only newly written documents. Documents already transformed by v2 retain their v2 data.

If existing data needs fixing:

- Identify the scope of documents with schema version 2.
- Write a repair pipeline or reindex into a new index.
- Test on a copy or small subset.
- Verify mappings and duplicate behavior.
- Have a data/alias rollback plan.

Never assume rolling back a pipeline ID will automatically restore older document contents.

### 8.3. Updating the same ID with if_version

If your organization updates a single ID in place, always read the current version before editing:

~~~http
GET _ingest/pipeline/orders-enrich
~~~

Then pass the read version as a condition:

~~~http
PUT _ingest/pipeline/orders-enrich?if_version=7
Content-Type: application/json

{
  "description": "Revision 8",
  "processors": [
    {
      "set": {
        "field": "ingest_schema_version",
        "value": 8
      }
    }
  ]
}
~~~

If the request is rejected because the version changed, do not drop `if_version` and blindly force the update. Read the latest pipeline, inspect the diff, and merge necessary changes.

### 8.4. Rollback procedure

1. Stop expanding traffic to the new version.
2. Switch the request pipeline or `default_pipeline` back to the prior stable version.
3. Verify `GET` pipeline and index settings.
4. Send a small batch to confirm the write path.
5. Monitor ingest failures and processor latency.
6. Identify documents transformed by the faulty version.
7. Plan a separate backfill/reindex if older data needs repair.
8. Keep the faulty pipeline unreferenced until investigation completes.

## 9. default_pipeline, final_pipeline, and the Bulk API

### 9.1. Clear precedence

| Request / index setting | Executed pipelines |
|---|---|
| Request specifies `pipeline=p-v2` | `p-v2`, then final pipeline if configured |
| Request specifies no pipeline, index has `default=p-v1` | `p-v1`, then final pipeline |
| Request specifies `pipeline=_none` | Skips default, still runs final if configured |
| Index has no default/final and request specifies none | No ingest pipeline runs |

### 9.2. Bulk items and pipelines

The `pipeline` parameter on the Bulk API URL applies to eligible operations in the request. If items need different pipelines, structure requests or split batches by pipeline to avoid confusion.

A bulk response can have `errors=true` even when some items succeed. Applications must inspect every item and decide retries individually for failed documents.

### 9.3. Reindex with a destination pipeline

Reindex can apply a pipeline at the destination:

~~~http
POST _reindex
Content-Type: application/json

{
  "source": {
    "index": "orders-v1"
  },
  "dest": {
    "index": "orders-v2",
    "pipeline": "orders-enrich-v2"
  }
}
~~~

The pipeline runs as documents are written to the destination index. If the destination index also has default/final pipelines, verify the actual ordering and configuration to prevent duplicate processing.

Reindex is a heavy workload. Tune `slices`, `requests_per_second`, and batch sizing to cluster capacity; monitor the Tasks API and ingest stats throughout execution.

## 10. Monitoring pipeline performance

### 10.1. Node Stats API

Use:

~~~http
GET _nodes/stats/ingest
~~~

The API returns ingest stats per node. Summary fields typically include:

- `count`: number of documents that passed through ingest pipelines.
- `time_in_millis`: cumulative ingest execution time recorded.
- `current`: number of documents actively being processed at snapshot time.
- `failed`: number of failed ingest executions.

Per-pipeline and per-processor stats can include:

- Pipeline `count`/`time`/`current`/`failed`.
- Processor type and `tag`.
- Processor `count`/`time_in_millis`/`current`/`failed`.

Exact structure depends on the Elasticsearch version. Read the full response or use `filter_path` matching your running version.

### 10.2. Retrieving compact metrics

~~~http
GET _nodes/stats/ingest?filter_path=nodes.*.name,nodes.*.ingest
~~~

You can poll metrics periodically to compute deltas between two readings:

- Delta `count`: newly processed documents.
- Delta `time_in_millis`: additional processing time.
- Delta `failed`: new failures.
- `current`: documents in flight at snapshot time.

If `count` increases by 10,000 and `time` increases by 20,000 ms in the same interval, the cumulative average is roughly 2 ms/document in that window. Remember this is only an average, not p95/p99 latency.

### 10.3. Processor-level stats

Tag important processors and inspect pipeline stats:

~~~http
GET _nodes/stats/ingest
~~~

Compare `time_in_millis`/`count` per processor to find steps with high average processing time. A processor with low average time that runs very frequently can still consume most of the total CPU.

Do not compare `count` across two processors if they run in different conditional branches or if one processor can be invoked via nested pipelines.

### 10.4. Monitoring failures

Watch for:

- Spikes in `ingest.failed`.
- Processor failures by `tag`.
- Bulk item errors.
- Documents routed to quarantine.
- Rate of documents missing fields after pipelines.
- Rate of dropped documents.
- Mapping conflicts or post-ingest indexing failures.

A pipeline may report zero ingest failures if `ignore_failure` or `on_failure` handles them. Therefore, pair failure metrics with business validation and output checks.

### 10.5. Time-series monitoring

The Node Stats API returns snapshot counters. To view trends over time, scrape metrics periodically into your monitoring stack or use Stack Monitoring / an appropriate metrics pipeline.

Monitor per node because ingest load may not be evenly distributed. A single dedicated ingest node can become overloaded even while data nodes remain idle.

## 11. Optimizing processors and ingest throughput

### 11.1. Choosing processors for data structures

- Data with fixed delimiters: prefer `dissect` over complex `grok` regexes.
- Logs with varying formats: `grok` fits well, but keep patterns tightly bounded.
- Simple normalization: `trim`, `lowercase`, `set`, `rename`, `remove`.
- Small computational logic: `script` processor.
- Reference data enrichment: `enrich` processor or an appropriate enrichment service.
- Small arrays: `foreach`; for large arrays, carefully weigh per-element cost.

### 11.2. Grok and regex

Grok is helpful, yet complex patterns can burn CPU. Avoid regexes with unpredictable backtracking or overly broad patterns.

Practices:

- Use specific patterns.
- Test both valid and invalid inputs.
- Never parse the same field multiple times.
- If structure is fixed, evaluate `dissect`.
- Add `tag` to monitor processor duration.
- Cap input string lengths if the application controls them.

### 11.3. Script processor

The `script` processor is flexible, yet runs Painless for every document. Follow these guidelines:

- Pass variables via `params`.
- Avoid nested loops.
- Avoid allocating large Maps/Lists unnecessarily.
- Check for `null`/missing fields.
- Do not repeatedly read/write the same field.
- Keep script `source` constant to reuse compiled scripts.
- Prefer built-in processors wherever possible.

### 11.4. Enrich processor

The `enrich` processor looks up data from an enrich index. Enrich policies must be executed to build the enrich index before pipelines can consume new data.

When updating enrich data:

1. Update the source index.
2. Re-execute the enrich policy.
3. Confirm the enrich index built successfully.
4. Test the pipeline with simulate.
5. Monitor latency and enrich dataset size.

Enrich adds CPU/memory overhead and requires its own lifecycle management. Never run execute policy continuously after every document.

### 11.5. Limiting foreach and pipeline nesting

`foreach` executes its child processor on every element of an array/object. Cost grows with element count and child processor complexity.

Nested pipelines increase total processor invocations. Limit:

- Pipeline nesting depth.
- Array element counts.
- Number of processors per pipeline.
- Number of `script`/`grok`/`enrich` steps.
- Repeated runs of the same transformation.

### 11.6. Bulk and concurrency

To improve throughput:

- Use the Bulk API instead of single-document requests.
- Tune batch sizes based on payload size and latency.
- Scale concurrency gradually while monitoring CPU and queues.
- Do not send too many concurrent batches that overwhelm ingest nodes.
- Apply backpressure when failures, rejections, or latency spike.
- Consider adjusting refresh intervals during massive ingestion.
- Monitor merge pressure on data nodes during indexing.

Too-small batches increase network/request overhead; too-large batches create memory pressure and high latency. Size batches using real document dimensions.

### 11.7. Dedicated ingest nodes

Clusters can deploy dedicated ingest nodes using the `ingest` node role to offload pipeline CPU from data nodes. Consider this when:

- `grok`/`script`/`enrich` consume significant CPU.
- Ingest throughput degrades search latency.
- Pipeline workloads need independent scaling.
- Ingestion resource consumption must be isolated.

Dedicated ingest nodes will not automatically speed up pipelines if the bottleneck sits in data node indexing, disk I/O, or merges. Profile the full path before changing cluster topology.

## 12. Pipeline updates do not automatically fix old documents

### 12.1. Pipelines run only when documents pass through ingest

When a pipeline definition changes, already-indexed documents do not rerun automatically. Only documents ingested after the change receive the updated logic.

If older data must adopt new fields or formats, you must:

- Reindex into a new index with the new pipeline.
- Run Update By Query if the logic can update documents in place.
- Run a batch job that reads and rewrites documents through the pipeline.
- Leave older data untouched if the new schema applies only to new documents.

### 12.2. Blue-green reindexing

A safe workflow:

1. Create the destination index with the new mapping.
2. Create the new pipeline version.
3. Reindex source data to the destination through the new pipeline.
4. Verify document counts, mappings, errors, and sample documents.
5. Synchronize changes produced during backfill according to an appropriate strategy.
6. Switch write/read aliases once verified.
7. Retain the old index for rollback during a defined window.

Never switch aliases merely because the reindex task reports completed. Verify document counts, error logs, mappings, and data consistency.

### 12.3. Update By Query with a pipeline

Update By Query can run an ingest pipeline on documents selected by a query. Pass the pipeline ID via query parameter:

~~~http
POST orders-write/_update_by_query?pipeline=orders-enrich-v2&requests_per_second=200
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "ingest_schema_version": 1 } }
      ]
    }
  }
}
~~~

This request selects schema version 1 documents and passes them through pipeline v2. The `pipeline` parameter chooses the pipeline for the update; the index's final pipeline still runs if configured. Rate-limit execution using `requests_per_second` and monitor tasks for long-running jobs.

Update By Query fits in-place updates of documents matching a query. Reindexing to a new destination index is better when changing mappings, building a fresh index for verification, keeping the source index for rollback, or switching aliases post-backfill. Both must be tested with representative data and throttled appropriately.

## 13. Managing pipelines as code

### 13.1. Storing definitions in version control

Each pipeline should live in its own configuration file inside the deployment repository, for example:

~~~text
ingest/
  common-normalization-v1.json
  orders-enrich-v1.json
  orders-enrich-v2.json
  orders-final-v1.json
~~~

A CI/CD pipeline can:

1. Validate JSON.
2. Check ID, `version`, and `_meta`.
3. Test pipelines via simulate in a test environment.
4. Review diffs between revisions.
5. Deploy the new pipeline ID.
6. Verify via `GET` pipeline.
7. Route canary traffic.
8. Promote default/request pipelines.
9. Monitor ingest stats.
10. Keep old versions for rollback.

Never allow multiple release branches to deploy pipelines sharing the same ID without concurrency guards.

### 13.2. Useful metadata

You can store:

- `owner`/`team`.
- `change_id`/ticket.
- `version`.
- `schema_version`.
- `created_by` or source revision.
- Release date.
- `supersedes`.
- Compatibility notes.

Never store secrets or personal information in `_meta`. Pipeline metadata is not a credential store.

### 13.3. Drift detection

Periodically `GET` pipelines from the cluster and compare them against definitions in version control. Drift can happen when operators edit pipelines directly via Dev Tools or another deployment runs out-of-band.

When drift is detected:

- Do not overwrite blindly.
- Diff the contents.
- Determine whether the change was intentional or out-of-process.
- Create a new revision from the reconciled state.
- Use `if_version` when updating the same ID.

## 14. REST lab: releasing v1, rolling out v2, monitoring, and rollback

This lab uses a sample orders index. You need an HTTPS Elasticsearch endpoint and an API key with permissions to manage ingest pipelines, create indices, write bulk requests, read node stats, and update index settings.

### 14.1. Setup

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_orders_pipeline_009"
~~~

These values are placeholders. Do not commit API keys or expose secrets in URLs/logs. If an index with the same name exists, choose a different lab name; never delete data whose ownership is unclear.

### 14.2. Creating pipeline v1

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_ingest/pipeline/lab-orders-v1" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "description": "Normalize order title - revision 1",
    "version": 1,
    "_meta": {
      "owner": "lab",
      "change_id": "LAB-009-1",
      "schema_version": 1
    },
    "processors": [
      {
        "trim": {
          "tag": "trim-title",
          "field": "title",
          "ignore_missing": true
        }
      },
      {
        "lowercase": {
          "tag": "lowercase-title",
          "field": "title",
          "ignore_missing": true
        }
      },
      {
        "set": {
          "tag": "set-schema-version",
          "field": "ingest_schema_version",
          "value": 1
        }
      }
    ]
  }'
~~~

### 14.3. Inspecting pipeline v1

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_ingest/pipeline/lab-orders-v1" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Verify `version=1`, tags, and processors match the definition.

### 14.4. Simulating v1

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_ingest/pipeline/lab-orders-v1/_simulate?verbose=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "docs": [
      {
        "_source": {
          "order_id": "o-001",
          "title": "  TAI NGHE BLUETOOTH  "
        }
      },
      {
        "_source": {
          "order_id": "o-002"
        }
      }
    ]
  }'
~~~

The first document should have `title` trimmed/lowercased and schema version 1. The second document lacks `title`, yet the pipeline uses `ignore_missing` so it still succeeds.

### 14.5. Creating pipeline v2

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_ingest/pipeline/lab-orders-v2" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "description": "Normalize and enrich orders - revision 2",
    "version": 2,
    "_meta": {
      "owner": "lab",
      "change_id": "LAB-009-2",
      "schema_version": 2,
      "supersedes": "lab-orders-v1"
    },
    "processors": [
      {
        "trim": {
          "tag": "trim-title",
          "field": "title",
          "ignore_missing": true
        }
      },
      {
        "lowercase": {
          "tag": "lowercase-title",
          "field": "title",
          "ignore_missing": true
        }
      },
      {
        "script": {
          "tag": "calculate-margin",
          "lang": "painless",
          "source": "if (ctx.gross_minor != null && ctx.cost_minor != null) { ctx.margin_minor = ctx.gross_minor - ctx.cost_minor; } if (ctx.status == null) { ctx.status = '\''pending'\''; } ctx.ingest_schema_version = 2;"
        }
      }
    ]
  }'
~~~

### 14.6. Simulating v2 with boundary data

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_ingest/pipeline/lab-orders-v2/_simulate?verbose=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "docs": [
      {
        "_source": {
          "order_id": "o-101",
          "title": "  TAI NGHE BLUETOOTH  ",
          "gross_minor": 1200000,
          "cost_minor": 800000,
          "status": "paid"
        }
      },
      {
        "_source": {
          "order_id": "o-102",
          "title": "Mini speaker"
        }
      }
    ]
  }'
~~~

Document `o-101` should have `margin_minor=400000` and schema version 2. Document `o-102` has no margin because gross/cost are missing, and `status` is set to `pending`.

### 14.7. Creating the canary index

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/lab_orders_canary_009" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "index.default_pipeline": "lab-orders-v2"
    },
    "mappings": {
      "properties": {
        "order_id": { "type": "keyword" },
        "title": { "type": "text" },
        "gross_minor": { "type": "long" },
        "cost_minor": { "type": "long" },
        "margin_minor": { "type": "long" },
        "status": { "type": "keyword" },
        "ingest_schema_version": { "type": "integer" }
      }
    }
  }'
~~~

### 14.8. Writing a document through the default pipeline

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/lab_orders_canary_009/_doc/o-201?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "order_id": "o-201",
    "title": "  Bluetooth Headphones  ",
    "gross_minor": 1200000,
    "cost_minor": 800000
  }'
~~~

Read back the document:

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/lab_orders_canary_009/_doc/o-201" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Verify `title`, `margin_minor`, `status`, and `ingest_schema_version`.

### 14.9. Testing a request pipeline override

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/lab_orders_canary_009/_doc/o-202?pipeline=lab-orders-v1&refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "order_id": "o-202",
    "title": "  MINI SPEAKER  ",
    "gross_minor": 780000,
    "cost_minor": 500000
  }'
~~~

The request specifies v1, so default v2 does not run for this document. If the index had a final pipeline, that final pipeline would still execute after the request pipeline.

### 14.10. Viewing ingest stats

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/_nodes/stats/ingest?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Locate pipelines `lab-orders-v1` and `lab-orders-v2`, then observe `count`, `time_in_millis`, `current`, `failed`, and processor-level stats.

### 14.11. Updating the same pipeline ID with if_version

Create a third pipeline or use a separate lab pipeline to test optimistic concurrency. For example, if the pipeline currently has version 2:

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/_ingest/pipeline/lab-orders-v2?if_version=2" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "description": "Normalize and enrich orders - revision 3",
    "_meta": {
      "owner": "lab",
      "change_id": "LAB-009-3"
    },
    "processors": [
      {
        "set": {
          "field": "ingest_schema_version",
          "value": 3
        }
      }
    ]
  }'
~~~

Try resending the request with `if_version=2`. Since the current version incremented after the successful update, Elasticsearch must reject the conditional update. Call `GET` on the pipeline to verify its current state.

### 14.12. Rolling back the default pipeline

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/lab_orders_canary_009/_settings" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "index": {
      "default_pipeline": "lab-orders-v1"
    }
  }'
~~~

Write a new document and verify schema version 1. Older documents already indexed with v2 still keep their margin and schema version 2.

### 14.13. Reindexing to a new index with pipeline v2

Create a destination index with an appropriate mapping, then:

~~~http
POST _reindex
Content-Type: application/json

{
  "source": {
    "index": "lab_orders_canary_009"
  },
  "dest": {
    "index": "lab_orders_rebuilt_009",
    "pipeline": "lab-orders-v2"
  }
}
~~~

Check the task response, failures, and document count. This is a backfill creating a new index; do not run it against business data without proper planning and permissions.

### 14.14. Cleaning up lab resources

Delete only after confirming you created the resources and no longer need them:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/lab_orders_canary_009" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/lab_orders_rebuilt_009" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_ingest/pipeline/lab-orders-v1" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_ingest/pipeline/lab-orders-v2" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Delete commands are solely for lab resources. Never run them against business indices or pipelines.

## 15. Java and Spring Data Elasticsearch integration

### 15.1. Choosing where to declare pipelines

Applications can specify pipelines per request or rely on an index's default pipeline.

- Request pipeline: fits rollouts by service version or tenant.
- Default pipeline: fits when every writer to an index must share the same logic.
- Final pipeline: fits mandatory platform-managed steps.

If multiple services write to the same index, a default pipeline reduces the risk of one service forgetting to pass the `pipeline` parameter. However, it also changes behavior for all writers whenever the index setting is updated.

### 15.2. Elasticsearch Java API Client

Example bulk request specifying a pipeline:

~~~java
BulkRequest request = new BulkRequest.Builder()
    .index("orders-write")
    .pipeline("orders-enrich-v2")
    .operations(operations)
    .build();

BulkResponse response = client.bulk(request);
~~~

Builder syntax and operation creation depend on the Elasticsearch Java API Client version. Afterward, always inspect `response.errors()` and each item response rather than only checking that the request completed.

### 15.3. Spring Data Elasticsearch

Spring Data Elasticsearch can write documents via repositories or `ElasticsearchOperations`. Specifying a pipeline depends on the API/version and how `IndexRequest` is constructed.

If repository abstractions do not expose the `pipeline` parameter, use the Elasticsearch Java API Client in a dedicated adapter or configure `index.default_pipeline`. Avoid creating two write paths with differing semantics without integration tests.

### 15.4. Versioning pipelines in application configuration

Do not hard-code pipeline IDs across multiple services. Manage them in centralized configuration:

~~~yaml
search:
  ingest:
    orders-pipeline: orders-enrich-v2
~~~

The application can switch back to v1 during a rollback. If using an index's default pipeline, application config does not need to send `pipeline` per request, yet still needs to know the schema/version the index expects.

### 15.5. Error handling for bulk

Applications should:

1. Check the `errors` flag of `BulkResponse`.
2. Iterate over every failed item.
3. Classify ingest processor failures, mapping errors, version conflicts, and transient resource errors.
4. Record the pipeline ID/version and processor tag if available.
5. Never infinitely retry data-error documents with the same payload.
6. Retry only transient errors with backoff and limits.
7. Route business-invalid documents to a dead-letter/quarantine flow if needed.

Never log raw documents containing PII or sensitive data when reporting pipeline errors.

## 16. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Pipeline does not run | Request specifies no pipeline and index has no default | Check request params and index settings |
| Default pipeline does not run | Request passes another pipeline or `pipeline=_none` | Check request builders |
| Final pipeline still runs with `pipeline=_none` | Final pipeline cannot be overridden by requests | Check `index.final_pipeline` |
| Pipeline update rejected | `if_version` does not match current version | `GET` pipeline, review diff, and update again |
| Version does not increment after conditional update | Request omitted `if_version` or update failed | Inspect response, current version, and `if_version` parameter |
| Pipeline v2 fails on old documents | Data missing fields or different schema | Test legacy fixtures and handle missing/`null` |
| Mapping conflict after rollout | Pipeline changed field types | Check target mapping and simulate outputs |
| Document processed twice | Request pipeline and nested logic duplicate work | Inspect pipeline chain and make logic idempotent |
| Reindex does not run new pipeline | Missing `dest.pipeline` or different index settings | Check reindex request and default/final pipelines |
| Bulk returns `errors=true` | One or more items failed | Read every item, not just HTTP status |
| Ingest failures rise | Processor parse/convert/script failed | Use processor tags and `on_failure` metadata |
| Slow processor | CPU-heavy `grok`/`script`/`enrich` or `foreach` | Inspect processor stats, simplify, and benchmark |
| Ingest node overloaded | Batch/concurrency too high or insufficient capacity | Apply backpressure, scale ingest nodes, and tune batches |
| Simulate passes yet indexing fails | Mapping/shard/indexing phase differs from simulate | Test on a canary index with equivalent mappings |
| Stats do not show p95 latency | Node stats are counters/cumulative time | Collect latency histograms from monitoring/application |
| Rollback leaves data with new schema | Rollback changes pipeline only for new writes | Backfill/reindex if older documents need repair |

### 16.1. Diagnostic sequence

1. Identify the request pipeline, default pipeline, and final pipeline.
2. `GET` the pipeline to read the actual definition and version.
3. Check index settings on the write index.
4. Run simulate with failing and representative documents.
5. Enable verbose mode to find the processor producing wrong outputs.
6. Check `on_failure`, `ignore_failure`, and failure metadata.
7. Read Bulk API item errors.
8. Read `_nodes/stats/ingest` by node and processor tag.
9. Compare `count`/`time`/`failed` across time windows.
10. Check mappings, shards, ingest node CPU, and bulk concurrency.
11. Roll back pipeline references if SLOs or data quality breach thresholds.
12. Backfill separately if older documents need conversion.

## 17. Pipeline release checklist

- [ ] Pipeline IDs and versions follow clear conventions.
- [ ] `_meta` contains owner, change ID, and appropriate schema version.
- [ ] Pipeline definitions are stored in version control.
- [ ] Updates to the same ID use `if_version` to prevent concurrent overwrites.
- [ ] Major changes create new versioned pipeline IDs.
- [ ] No pipeline nesting cycles exist.
- [ ] Processors carry stable tags.
- [ ] Logic is idempotent or guarded against repeated runs.
- [ ] Target mappings are compatible with outputs.
- [ ] Simulated happy paths and boundary inputs.
- [ ] Used verbose simulate to verify each processor.
- [ ] Tested on a canary index with equivalent mappings.
- [ ] Verified request/default/final pipeline precedence.
- [ ] Traffic shift plan by batch or service exists.
- [ ] Rollback reference to a stable pipeline is ready.
- [ ] Understood that rollback does not revert already-indexed documents.
- [ ] Reindex/backfill plan exists if older schemas need updating.
- [ ] Bulk clients inspect per-item errors.
- [ ] `on_failure`/quarantine configured for invalid data.
- [ ] `ignore_failure` is not used to hide required data errors.
- [ ] Monitoring tracks ingest `count`, `time`, `current`, and `failed`.
- [ ] Monitoring tracks processor-level stats via tags.
- [ ] Monitoring tracks CPU, queues, bulk concurrency, and merge pressure.
- [ ] Rollout halt thresholds and owners are defined.
- [ ] Old pipeline kept until the rollback window ends.

## 18. Self-check questions

1. How does a pipeline ID differ from `version` metadata?
2. What kinds of information is `_meta` used to store?
3. What problem does `if_version` solve when two people update a pipeline concurrently?
4. When should you create a new pipeline ID instead of updating the same ID?
5. How do request pipelines, default pipelines, and final pipelines differ?
6. Why does `pipeline=_none` not skip the final pipeline?
7. What do the Simulate API and verbose mode help verify?
8. Why does simulate not replace canary index testing?
9. How does `ignore_failure` differ from processor-level `on_failure`?
10. Which errors does pipeline-level `on_failure` handle?
11. What fields does failure metadata provide?
12. How do processor tags help when reading stats?
13. Design an idempotent pipeline so reindexing does not duplicate data.
14. Why do pipeline updates not automatically modify already-indexed documents?
15. When should the Reindex API be used to backfill?
16. How are `count`, `time_in_millis`, `current`, and `failed` interpreted?
17. Why does average processor time not represent p95 latency?
18. When is `dissect` better suited than `grok`?
19. What is the throughput impact of `foreach` and pipeline nesting?
20. When should dedicated ingest nodes be used?
21. Design a rollout from v1 to v2 with canary and rollback.
22. Design a dead-letter/quarantine flow for documents failing parsing.
23. How should a Java application handle `BulkResponse.errors`?
24. Propose a dashboard to monitor pipeline health and processor performance.

## 19. Official references

- [Elasticsearch — Ingest pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines): pipeline concepts, structure, and usage.
- [Elasticsearch — Put ingest pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-put-pipeline): creating/updating pipelines, `version`, and `if_version`.
- [Elasticsearch — Get ingest pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-get-pipeline): retrieving pipeline definitions.
- [Elasticsearch — Simulate ingest pipeline API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ingest-simulate): testing pipelines and verbose outputs.
- [Elasticsearch — Ingest node stats](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): node ingest metrics and processor statistics.
- [Elasticsearch — Default and final pipelines](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines#default-pipeline): configuring default and final pipelines.
- [Elasticsearch — Handle pipeline failures](https://www.elastic.co/docs/manage-data/ingest/transform-enrich/ingest-pipelines#handling-pipeline-failures): `ignore_failure`, `on_failure`, and failure metadata.
- [Elasticsearch — Reindex API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex): backfilling documents through a destination pipeline.
- [Elasticsearch — Update By Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update-by-query): updating documents matching a query and applying an ingest pipeline.
- [Elasticsearch — Ingest processors](https://www.elastic.co/docs/reference/enrich-processor): processor reference and configuration.

**Remember:** `version` describes business revisions; `if_version` protects concurrent updates. Create new pipeline IDs for major rollouts, simulate and canary test before shifting traffic, understand request/default/final pipelines accurately, use `on_failure` to observe errors, and monitor ingest stats at both node and processor levels. Pipeline rollbacks affect only newly written documents; already-indexed data requires a separate backfill or reindex if it must change.
