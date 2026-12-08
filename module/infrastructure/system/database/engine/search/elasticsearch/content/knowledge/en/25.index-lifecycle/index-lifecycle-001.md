# Data Stream, Backing Index, @timestamp, and Append-Only Data

A **data stream** is an abstraction layer for writing and searching time-series data across multiple hidden indices (backing indices). Applications send data to a stable stream name; Elasticsearch automatically routes write operations to the backing index currently receiving writes and read operations across the backing indices belonging to the stream. This model fits logs, events, metrics, and continuously generated data.

This lesson belongs to the **Index Lifecycle** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content focuses on data stream architecture, the role of backing indices, the write index, rollover, the required `@timestamp` field, and append-only characteristics. The hands-on lab covers creating an index template, configuring mappings, creating a stream, indexing a batch of events, searching through the stream, inspecting backing indices, and monitoring the lifecycle.

A data stream is not a single large index. It is a logical name standing in front of multiple physical indices. Send requests to the stream name, let Elasticsearch manage the backing indices, and avoid depending on internal index names.

## 1. When should you use a data stream?

A data stream is suitable when data has a timestamp and most operations involve appending new documents. Common examples include:

- Application logs, access logs, and audit events.
- Security events, business events, and telemetry.
- CPU, memory, network, and device metrics.
- IoT events, sensors, and system observability.
- Historical data that is only appended and rarely modified in place.

Data streams are especially useful when data grows continuously and requires rollover, retention, or moving older data to cheaper storage tiers.

| Workload characteristic | Data stream |
| --- | --- |
| Every document has an occurrence timestamp | Suitable |
| Primarily appends new events | Suitable |
| Reads data across multiple time ranges | Suitable |
| Requires automatic backing index rollover | Suitable |
| Frequently updates the same document by `_id` with last-write-wins semantics | Consider an index alias with a write index |
| Current-state catalog where each entity is frequently replaced | A regular index or standard alias is usually more suitable |

Data streams are designed for append-only data. Elasticsearch still provides APIs to update or delete when necessary, but those operations are exceptions and must target the exact backing index or use update/delete by query.

### 1.1. Overview diagram

~~~mermaid
flowchart LR
    A["Producer / Agent"] --> B["Data stream name"]
    B --> C["Current write index"]
    C --> D["Rollover"]
    D --> E["New backing index"]
    C --> F["Old backing index"]
    E --> G["Search via data stream"]
    F --> G
    C --> G
    H["ILM or Data stream lifecycle"] --> F
    H --> C
~~~

Producers do not need to manually pick an index by date or generation number. They only write to the stream name. When rollover occurs, a new write index is created and Elasticsearch redirects subsequent writes.

## 2. Data stream and backing indices

A data stream consists of one or more hidden backing indices, automatically created and managed by Elasticsearch. Each backing index is a physical Elasticsearch index with its own mappings, settings, shards, segments, and data.

### 2.1. Write index

For a standard data stream:

- The newest backing index is the **write index**.
- New documents are written to the write index.
- Searching via the data stream name reads across all backing indices of the stream.
- During rollover, Elasticsearch creates a new backing index, and this backing index becomes the write index.

For example, the `logs-myapp-prod` stream has three backing indices:

| Backing index | Role |
| --- | --- |
| Generation 000001 | Older index, read-only under normal write flow |
| Generation 000002 | Older index, read-only under normal write flow |
| Generation 000003 | Current write index |

If the application calls:

~~~http
POST /logs-myapp-prod/_doc
Content-Type: application/json

{
  "@timestamp": "2026-11-29T03:15:00Z",
  "message": "Payment request accepted",
  "service": {
    "name": "checkout"
  }
}
~~~

Elasticsearch routes the document to the current write index. When the application searches:

~~~http
GET /logs-myapp-prod/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "message": "payment"
    }
  }
}
~~~

The search is executed across all backing indices currently belonging to the stream.

### 2.2. Backing index naming

Elasticsearch currently uses a naming convention of the form:

~~~text
.ds-<data-stream>-<yyyy.MM.dd>-<generation>
~~~

Illustrative example:

~~~text
.ds-logs-myapp-prod-2026.11.29-000003
~~~

The generation is an incrementing sequence number, typically six digits starting from `000001`. The date portion in the name is the creation date of the backing index, not proof that every document in the index occurred on that date.

Backing index names are an implementation detail. Some operations such as shrink or restore can change the name; the generation can also change without creating a new index. Therefore:

- Do not construct backing index names yourself to write data.
- Do not parse the date from the index name to determine event time.
- Do not hard-code generations in your application.
- Use the data stream API to inspect backing indices and status.

### 2.3. Rollover

Rollover creates a new backing index and transfers the write index role to that index. Rollover conditions can be based on index age, primary shard size, or document count.

Example rollover policy:

- Rollover when the write index age reaches 1 day.
- Or when a primary shard reaches 30 GB.
- Or when a configured document count threshold is reached.

Rollover does not mean deleting old data. The old index still belongs to the data stream and can still be searched until a lifecycle policy deletes or moves it.

Trigger a manual rollover:

~~~http
POST /logs-myapp-prod/_rollover
~~~

If you do not want to create an empty backing index when the stream has low traffic, you can defer rollover until the next index operation:

~~~http
POST /logs-myapp-prod/_rollover?lazy
~~~

In production, let ILM or Data stream lifecycle manage rollover based on conditions measured from throughput and shard size. Manual rollover is useful for deliberate operational actions or testing.

### 2.4. Standard data stream vs. Time Series Data Stream

Do not confuse a standard data stream with a **Time Series Data Stream (TSDS)**:

| Characteristic | Standard data stream | TSDS |
| --- | --- | --- |
| Goal | Logs, events, metrics, and append-only data with a timestamp | Time-series metrics |
| Write routing | Writes to the newest write index | Selects the backing index whose time range contains `@timestamp` |
| Required fields | `@timestamp` | `@timestamp` and at least one dimension |
| Special mapping | Mapping suited to the workload | Has dimensions, metrics, routing path, and time-series mode |
| Document ID | Can use application-provided ID with create semantics | ID generated by Elasticsearch from dimensions and timestamp; custom IDs are not used |

TSDS is optimized for metrics arriving near real time and in timestamp order. For standard logs or events, start with a standard data stream; choose TSDS only when the workload truly meets time-series dimension and metric requirements.

## 3. Role of @timestamp

Every document written to a data stream must contain the `@timestamp` field. This field must be mapped as `date` or `date_nanos`.

Example:

~~~json
{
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
~~~

If the index template does not declare a mapping for `@timestamp`, Elasticsearch can automatically create a `date` mapping with default formats. Even so, you should declare it explicitly so the data contract is clear and unwanted dynamic mappings are avoided.

### 3.1. Timestamp formats

Common formats:

~~~json
{
  "@timestamp": "2026-11-29T10:15:30.123Z"
}
~~~

ISO-8601 with UTC timezone is readable and unambiguous. Elasticsearch also supports epoch milliseconds if the mapping format allows:

~~~json
{
  "@timestamp": 1795947330123
}
~~~

Standardize the time unit between producers and pipelines. Epoch seconds and epoch milliseconds differ by a factor of one thousand; sending the wrong unit can place events far away from their actual time.

### 3.2. Event time and ingest time

In log/event systems, distinguish between:

| Field | Meaning |
| --- | --- |
| `@timestamp` | Time when the event actually occurred or the business timestamp chosen as the reference |
| `event.created` | Time when the event was created at the source, if the system distinguishes it from occurrence time |
| `event.ingested` | Time when the event entered the ingest system |

Example where an event occurred at 10:00 but arrived in Elasticsearch at 10:03:

~~~json
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "event": {
    "ingested": "2026-11-29T10:03:00Z"
  },
  "message": "Order paid"
}
~~~

Ingest latency can be calculated as `event.ingested - @timestamp`. If you write the ingest time into `@timestamp` when the source already has an event time, time-range queries will reflect when data was received rather than when the event happened.

### 3.3. Late-arriving events and backfill data

With a standard data stream, a document with an old `@timestamp` is still written to the current write index. `@timestamp` does not automatically route the document into an older backing index.

This has several consequences:

- Historical event backfills can still be written into the current stream.
- Searching by `@timestamp` still finds events by business time.
- The backing index name reflects index creation time, not the event time span.
- Backing index lifecycle retention does not equate to exact per-document timestamp retention.

TSDS has its own time-bound routing rules: documents are routed to the backing index whose time range accepts that `@timestamp`. If no backing index can accept the timestamp, Elasticsearch rejects the document by default. You can enable past index creation so Elasticsearch creates historical backing indices within the eligible write window; timestamps outside this window or in the future are still rejected. This is an important difference when ingesting late metrics or backfilling.

## 4. Append-only data and write operations

Data streams target an append-only model. The Index API must use `op_type=create`; the Bulk API only supports the `create` action.

### 4.1. Writing a single document with an auto-generated ID

~~~http
POST /logs-myapp-prod/_doc
Content-Type: application/json

{
  "@timestamp": "2026-11-29T10:15:30Z",
  "message": "User signed in",
  "user": {
    "id": "u-1042"
  }
}
~~~

Elasticsearch auto-generates `_id`. This approach fits when each request represents a new event.

### 4.2. Writing a single document with an application-provided ID

Data streams do not accept index requests of the form `PUT /<target>/_doc/<_id>`. If you need to specify an ID, use the `_create` endpoint:

~~~http
PUT /logs-myapp-prod/_create/event-0001
Content-Type: application/json

{
  "@timestamp": "2026-11-29T10:16:00Z",
  "message": "Invoice generated",
  "invoice_id": "inv-0001"
}
~~~

`_create` guarantees create-only semantics. If the ID already exists in the same target, the request receives a conflict error instead of overwriting the document.

### 4.3. Bulk create

~~~http
POST /logs-myapp-prod/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"create":{}}
{"@timestamp":"2026-11-29T10:17:00Z","message":"Request started","request_id":"r-001"}
{"create":{}}
{"@timestamp":"2026-11-29T10:17:01Z","message":"Request completed","request_id":"r-001","status":200}
{"create":{"_id":"event-0004"}}
{"@timestamp":"2026-11-29T10:18:00Z","message":"Cache refreshed","cache":"product"}
~~~

Bulk requests use the `create` action. Do not use the `index` action for a data stream. When handling the response, check `errors` and each item; a successful HTTP request does not mean all items were indexed successfully.

### 4.4. Duplicate IDs and idempotency

Because writes are create-only, repeated requests with the same `_id` may return HTTP 409 conflict. This behavior is helpful for detecting producers sending duplicate events, though the application must define its semantics:

- If events are immutable and a duplicate ID means a duplicate event, recording the conflict as a duplicate may be acceptable.
- If the same ID must update the latest state, a data stream is not the ideal choice.
- If a producer retries after a timeout, an idempotency key and deliberate conflict handling are needed.
- Do not treat conflicts as ignorable errors without metrics; the duplicate rate can indicate queue or producer issues.

### 4.5. Updates and deletes are exceptions

Do not send document updates or deletes directly to the data stream name as you would with a regular index. When already-written data must be modified, Elasticsearch supports:

- `update_by_query` and `delete_by_query` targeting the data stream name.
- Update/delete APIs targeting the specific backing index containing the document.

Example update by query:

~~~http
POST /logs-myapp-prod/_update_by_query
Content-Type: application/json

{
  "query": {
    "term": {
      "request_id": "r-001"
    }
  },
  "script": {
    "source": "ctx._source.reviewed = true"
  }
}
~~~

To update a specific document directly in a backing index, you need the backing index name and `_id`. To protect against overwriting concurrent changes, retrieve `_seq_no` and `_primary_term` from the search response and use optimistic concurrency control.

~~~http
GET /logs-myapp-prod/_search
Content-Type: application/json

{
  "seq_no_primary_term": true,
  "query": {
    "term": {
      "request_id": "r-001"
    }
  }
}
~~~

The response returns `_index`, `_id`, `_seq_no`, and `_primary_term`. Use the exact `_index` from the hit to call the update or delete API. Do not infer the backing index name by concatenating strings yourself.

### 4.6. When should you use an index alias?

If the workload needs repeated writes to the same `_id` and expects last-write-wins, an index alias with a write index may be more suitable:

| Requirement | Choice |
| --- | --- |
| Write immutable events, create-only | Data stream |
| Continuously growing logs/events, searched by time | Data stream |
| Automatic rollover and retention for events | Data stream |
| Frequent updates to current entity state by `_id` | Index or alias |
| Application-level control over physical indices and write index | Index alias |

Data streams can still handle updates/deletes when needed, but if updates are the primary operation, the alias/index model is simpler.

## 5. Index template as a prerequisite for creating a data stream

A data stream requires a matching index template that includes the `data_stream` configuration. The template provides mappings and settings for the first backing index and subsequent backing indices created on rollover.

A composable template can embed configuration directly or combine component templates. Component templates are useful when reusing mappings and settings across multiple streams.

### 5.1. Event mapping

~~~json
{
  "properties": {
    "@timestamp": {
      "type": "date"
    },
    "message": {
      "type": "match_only_text"
    },
    "service": {
      "properties": {
        "name": {
          "type": "keyword"
        }
      }
    },
    "log": {
      "properties": {
        "level": {
          "type": "keyword"
        }
      }
    },
    "request_id": {
      "type": "keyword"
    },
    "duration_ms": {
      "type": "long"
    }
  }
}
~~~

Explicit mappings ensure backing indices across generations share a consistent schema. If the same field is dynamically mapped to different types across indices, queries across the whole stream can hit field type conflicts.

### 5.2. Creating an index template

Example template for the `logs-myapp-prod` stream:

~~~http
PUT /_index_template/logs-myapp-template
Content-Type: application/json

{
  "index_patterns": [
    "logs-myapp-*"
  ],
  "data_stream": {},
  "priority": 501,
  "template": {
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        },
        "service": {
          "properties": {
            "name": {
              "type": "keyword"
            }
          }
        },
        "log": {
          "properties": {
            "level": {
              "type": "keyword"
            }
          }
        },
        "request_id": {
          "type": "keyword"
        },
        "duration_ms": {
          "type": "long"
        }
      }
    }
  },
  "_meta": {
    "description": "Template for MyApp log data streams"
  }
}
~~~

`data_stream: {}` enables data stream mode on the template. `index_patterns` must match the stream name. Priority 501 is used in this example to take precedence over current built-in templates; in a real cluster, inspect existing templates and choose a non-conflicting priority.

### 5.3. Component templates

When multiple data streams share a schema, you can extract mappings:

~~~http
PUT /_component_template/myapp-event-mappings
Content-Type: application/json

{
  "template": {
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        },
        "service": {
          "properties": {
            "name": {
              "type": "keyword"
            }
          }
        }
      }
    }
  }
}
~~~

Then reference the component template inside a composable index template using `composed_of`. You can separate settings, mappings, and aliases components by responsibility for reuse, but verify the merge order and final output.

### 5.4. Validating the template before creating the stream

Simulate the template for the stream name:

~~~http
POST /_index_template/_simulate_index/logs-myapp-prod
~~~

Verify the resulting mappings, settings, lifecycle, and which templates were applied. Simulating helps catch overlapping template patterns or overridden mappings before creating a backing index.

### 5.5. Changing a template after the stream exists

Modifying an index template only affects indices created afterward, such as new backing indices on rollover. Existing backing indices do not automatically receive all new mappings/settings.

For additive mapping changes, use the put mapping API on the indices that need updating according to plan. For incompatible field type changes, you typically must create a new index and reindex. Always verify all backing indices if searching across the stream requires a consistent schema.

## 6. Creating a complete data stream

A manual workflow to create a data stream typically includes:

1. Defining the stream name and naming convention.
2. Creating a lifecycle policy if using ILM.
3. Creating component templates if configuration reuse is desired.
4. Creating an index template with `data_stream: {}` and the `@timestamp` mapping.
5. Testing the template with the simulate API.
6. Creating the data stream or sending the first indexing request to the stream name.
7. Verifying the backing index and mappings were created properly.

In systems using Fleet, Elastic Agent, or Logstash, integrations may create data streams and templates automatically. In those cases, inspect integration-managed configurations before creating templates with overlapping patterns.

### 6.1. Creating the data stream

Once the `logs-myapp-template` template exists:

~~~http
PUT /_data_stream/logs-myapp-prod
~~~

The name `logs-myapp-prod` matches the `logs-myapp-*` pattern. Elasticsearch creates the data stream and its first backing index.

A stream can be created automatically by the first indexing request if its name matches a template. Explicitly creating it beforehand separates configuration from data ingestion and makes permission checks easier.

### 6.2. Ingesting events with the Bulk API

~~~http
POST /logs-myapp-prod/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"create":{}}
{"@timestamp":"2026-11-29T10:00:00Z","message":"Checkout started","service":{"name":"checkout"},"log":{"level":"INFO"},"request_id":"req-100","duration_ms":12}
{"create":{}}
{"@timestamp":"2026-11-29T10:00:01Z","message":"Payment authorized","service":{"name":"payment"},"log":{"level":"INFO"},"request_id":"req-101","duration_ms":85}
{"create":{}}
{"@timestamp":"2026-11-29T10:00:03Z","message":"Payment gateway timeout","service":{"name":"payment"},"log":{"level":"ERROR"},"request_id":"req-102","duration_ms":3000}
~~~

After the bulk request:

- Check `errors` in the response.
- Inspect `items` to identify which documents failed.
- Confirm `@timestamp` has valid values.
- Check mappings of any new fields.
- Avoid adding fields with the same name and different types across different producers.

### 6.3. Inspecting the data stream and backing indices

~~~http
GET /_data_stream/logs-myapp-prod
~~~

The response shows the data stream, generation, and backing indices. You can also use the stats API:

~~~http
GET /_data_stream/logs-myapp-prod/_stats?human=true
~~~

These APIs let you inspect the stream without inferring backing index names from dates or generations.

## 7. Searching and querying data through the stream name

Applications read data using the data stream name. Elasticsearch sends search requests to the backing indices belonging to the stream.

### 7.1. Filtering by time range

~~~http
GET /logs-myapp-prod/_search
Content-Type: application/json

{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-29T00:00:00Z",
        "lt": "2026-11-30T00:00:00Z"
      }
    }
  },
  "sort": [
    {
      "@timestamp": {
        "order": "desc"
      }
    }
  ]
}
~~~

For event data, filtering on `@timestamp` narrows the time range to scan. Using a half-open interval `[gte, lt)` for daily queries avoids boundary overlaps between adjacent ranges.

### 7.2. Time-based aggregations

~~~http
GET /logs-myapp-prod/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "range": {
      "@timestamp": {
        "gte": "now-24h"
      }
    }
  },
  "aggs": {
    "events_over_time": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1h"
      }
    },
    "errors_by_service": {
      "terms": {
        "field": "service.name"
      },
      "aggs": {
        "error_count": {
          "filter": {
            "term": {
              "log.level": "ERROR"
            }
          }
        }
      }
    }
  }
}
~~~

Data streams do not change how standard Query DSL is written. The stream name acts as the search target; mappings across backing indices must remain compatible for queries and aggregations to run reliably.

### 7.3. Searching by stream vs. by backing index

Normally, use the stream name:

~~~http
GET /logs-myapp-prod/_search
~~~

Target a backing index directly only for specific operational tasks, such as fixing an identified document or inspecting a generation. Avoid storing backing index names in business applications because rollover changes the write index.

## 8. Managing backing index lifecycle

A data stream provides a logical name; a lifecycle policy determines when backing indices roll over, move across storage tiers, or get deleted. Two common mechanisms are **Index Lifecycle Management (ILM)** and **Data stream lifecycle**.

| Criterion | ILM | Data stream lifecycle |
| --- | --- | --- |
| Scope | Indices and data stream backing indices | Data streams |
| Goal | Control phases, tiers, and index actions | Rollover, retention, downsampling, and searchable snapshots |
| Phases | Hot, warm, cold, frozen, delete | Simpler lifecycle configuration without an ILM-style phase model |
| Versioned Elastic Stack | Yes | Yes |
| Elasticsearch Serverless | No ILM | Yes |
| Configuration | Policy attached to backing indices via index template | Lifecycle configured on data stream or template |

Choose one management mechanism for backing indices. If a backing index has both an ILM policy and a data stream lifecycle, the `index.lifecycle.prefer_ilm` setting determines which one manages it; by default, ILM takes precedence. Avoid configuring two lifecycle mechanisms without explicit intent.

### 8.1. ILM policy with rollover and retention

Example policy for logs:

~~~http
PUT /_ilm/policy/logs-myapp-policy
Content-Type: application/json

{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "30gb",
            "max_age": "1d"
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
~~~

The policy triggers rollover when trigger conditions hit their thresholds. In ILM, `min_age` for phases after hot is measured from rollover time, not simply from index creation time. Thus `delete.min_age: 30d` means a rolled-over backing index must age past that threshold from rollover before entering the delete phase; do not interpret this as the exact moment each individual document turns 30 days old.

Attach the policy to an index template:

~~~http
PUT /_index_template/logs-myapp-ilm-template
Content-Type: application/json

{
  "index_patterns": [
    "logs-myapp-ilm-*"
  ],
  "data_stream": {},
  "priority": 501,
  "template": {
    "settings": {
      "index.lifecycle.name": "logs-myapp-policy"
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
          "properties": {
            "name": {
              "type": "keyword"
            }
          }
        }
      }
    }
  }
}
~~~

Data streams manage the write index and rollover automatically. With data streams, you do not need to configure `index.lifecycle.rollover_alias` as in the traditional index alias model.

Create a stream whose name matches the pattern:

~~~http
PUT /_data_stream/logs-myapp-ilm-prod
~~~

The first backing index and any backing indices created after rollover inherit the ILM policy from the template.

### 8.2. Data stream lifecycle with retention

Data stream lifecycle is suitable when you want simple retention configured per data stream. Example template for another stream group:

~~~http
PUT /_index_template/audit-events-template
Content-Type: application/json

{
  "index_patterns": [
    "audit-events-*"
  ],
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
        "event.action": {
          "type": "keyword"
        },
        "user.id": {
          "type": "keyword"
        }
      }
    }
  }
}
~~~

Create the stream:

~~~http
PUT /_data_stream/audit-events-prod
~~~

Retention guarantees data is kept for at least the configured duration. Elasticsearch may delete the backing index after that period when the lifecycle poll runs; this is not a guarantee that the index disappears at the exact second of expiration. The lifecycle calculates age on rolled-over backing indices to ensure data in the index meets the minimum retention period.

### 8.3. ILM and Data stream lifecycle are not the same

- ILM controls individual backing indices through phases and can move indices between data tiers.
- Data stream lifecycle is configured at the data stream level and focuses on common needs such as rollover, retention, downsampling, and searchable snapshots.
- ILM is available in versioned Elastic Stack; Serverless uses Data stream lifecycle instead of ILM.
- If a backing index is already managed by ILM, Data stream lifecycle steps do not control that index by default when `index.lifecycle.prefer_ilm` is true.

Verify available features on your actual deployment and version before choosing a policy.

### 8.4. Inspecting lifecycle status

With ILM:

~~~http
GET /logs-myapp-ilm-prod/_ilm/explain
~~~

With Data stream lifecycle:

~~~http
GET /logs-myapp-prod/_lifecycle/explain
~~~

To view lifecycle configuration at the data stream level:

~~~http
GET /_data_stream/audit-events-prod/_lifecycle
~~~

Review the status, current step, rollover time, effective retention, and error messages. If an index is not progressing, check rollover conditions, shard allocation, shard limits, and action errors rather than merely waiting longer.

## 9. Time Series Data Stream (TSDS)

TSDS is a data stream variant specialized for time-series metrics. Each document represents an observation of a time series; a series is identified by a combination of dimensions and timestamp. TSDS documents must contain `@timestamp`, one or more dimension fields, and one or more metric fields.

Example:
- `host.name` identifies the host.
- `cpu.core` identifies the CPU core.
- `@timestamp` identifies the measurement time.
- `cpu.usage` holds the metric changing over time.

### 9.1. Dimensions and metrics

Dimensions are fields that identify a series and typically stay constant across measurements of the same entity. Metrics are fields holding measured values that vary over time.

Illustrative mapping example:

~~~json
{
  "properties": {
    "@timestamp": {
      "type": "date"
    },
    "host.name": {
      "type": "keyword",
      "time_series_dimension": true
    },
    "cpu.core": {
      "type": "integer",
      "time_series_dimension": true
    },
    "cpu.usage": {
      "type": "half_float",
      "time_series_metric": "gauge"
    }
  }
}
~~~

A template for TSDS needs appropriate index mode and routing path settings:

~~~json
{
  "index_patterns": [
    "metrics-myapp-*"
  ],
  "data_stream": {},
  "priority": 501,
  "template": {
    "settings": {
      "index": {
        "mode": "time_series",
        "routing_path": [
          "host.name",
          "cpu.core"
        ]
      }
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
        "cpu.core": {
          "type": "integer",
          "time_series_dimension": true
        },
        "cpu.usage": {
          "type": "half_float",
          "time_series_metric": "gauge"
        }
      }
    }
  }
}
~~~

This is an abbreviated configuration illustrating core components. TSDS has additional constraints on dimensions, metrics, routing, and time ranges; verify the complete mapping for your running Elasticsearch version.

### 9.2. Time-bound backing indices

Each TSDS backing index has an allowed `@timestamp` range. Elasticsearch routes a document to the backing index whose time range covers its timestamp. A document can be written to an older backing index than the newest write index if that backing index still exists, remains writable, and has a matching time range.

By default, if no backing index accepts the timestamp, Elasticsearch rejects the document. A cluster can enable past index creation to automatically create historical backing indices within the eligible write window. Timestamps outside the allowed window or in the future are still rejected. When ingesting historical data or late-arriving events, verify time ranges, look-ahead/look-back times, retention, and TSDS rollover policies.

### 9.3. When to choose TSDS?

Choose TSDS when:

- Data consists primarily of metrics.
- Producers send data near real time and in timestamp order.
- Every document has dimensions identifying the series.
- Metric fields use supported types.
- You want time-bound routing and storage optimization for metrics.

Do not choose TSDS merely because documents have a timestamp. Logs, traces, and business events are usually well served by standard data streams.

## 10. Ingest pipelines and timestamps

Data streams always require `@timestamp`. If the source already provides the event time, preserve that source value. If the source lacks a timestamp and the business accepts ingest time as the reference, you can add a timestamp using an ingest pipeline.

### 10.1. Adding ingest time

~~~http
PUT /_ingest/pipeline/logs-myapp-add-ingest-time
Content-Type: application/json

{
  "description": "Add ingestion time when the producer did not send it",
  "processors": [
    {
      "set": {
        "field": "@timestamp",
        "value": "{{_ingest.timestamp}}",
        "override": false
      }
    },
    {
      "set": {
        "field": "event.ingested",
        "value": "{{_ingest.timestamp}}",
        "override": true
      }
    }
  ]
}
~~~

The first processor populates `@timestamp` only if the producer did not send it. The second processor records the ingest timestamp. Map `event.ingested` as `date` in the template if you need to query or sort by that field.

### 10.2. Attaching the pipeline to the template

~~~json
{
  "template": {
    "settings": {
      "index.default_pipeline": "logs-myapp-add-ingest-time"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "event": {
          "properties": {
            "ingested": {
              "type": "date"
            }
          }
        }
      }
    }
  }
}
~~~

The pipeline is invoked during ingest according to the index setting. When updating a pipeline, verify the template and new backing indices to ensure the configuration is applied as expected.

Do not use ingest timestamps to mask producers failing to send event time if business reporting needs actual occurrence time. Choose timestamps with clear meaning and document their semantics.

## 11. Java application integration

When using the Java API Client, the request target is the data stream name. Because data streams require create semantics, explicitly set `opType` to `Create` when using the Index API rather than relying on client defaults.

Example record:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.Instant;

public record LogEvent(
    @JsonProperty("@timestamp") Instant timestamp,
    String message,
    String requestId
) {}
~~~

Indexing an event:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch.core.IndexResponse;

LogEvent event = new LogEvent(
    Instant.parse("2026-11-29T10:20:00Z"),
    "Checkout completed",
    "req-200"
);

IndexResponse response = client.index(i -> i
    .index("logs-myapp-prod")
    .opType(OpType.Create)
    .document(event)
);
~~~

If an application-supplied ID is needed, set `id("event-200")` while keeping `opType(OpType.Create)`. If the ID already exists, handle the conflict according to the application's idempotency policy.

With Spring Data Elasticsearch, check the request semantics of your version before using repository `save` with a data stream. Repository `save` is generally designed for save/update entity operations; data streams require create-only. If strict create semantics are required, use the API client with `OpType.Create` or a Spring Data abstraction configured for create accordingly.

## 12. Permissions and operations

A data stream acts as a logical target for index privileges. Granting privileges on a data stream applies accordingly to its backing indices. Separate producer, reader, and operator permissions.

| Role | Typical privileges needed |
| --- | --- |
| Producer writing events | Document create privileges; auto-configure privileges if the ingest flow needs to create indices or fields automatically |
| Reader | Read/search privileges on the data stream |
| Operator | Metadata viewing, rollover, and lifecycle privileges |
| Template administrator | Privileges to manage index templates and lifecycle policies |

Follow the principle of least privilege. Normal producers do not need permissions to delete data streams or modify lifecycle policies.

### 12.1. Useful operational APIs

| Purpose | API |
| --- | --- |
| Inspect data stream and backing indices | `GET /_data_stream/name` |
| View statistics | `GET /_data_stream/name/_stats` |
| Search | `GET /name/_search` |
| Manual rollover | `POST /name/_rollover` |
| View ILM | `GET /name/_ilm/explain` |
| View Data stream lifecycle | `GET /name/_lifecycle/explain` |
| Reindex into a data stream | `POST /_reindex` with destination `op_type=create` |

Do not call delete index on an active write index. If you need to delete the entire stream, use the data stream management API and understand that doing so deletes the stream along with its backing indices.

## 13. Common errors and troubleshooting

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Cannot create data stream | No matching index template or template missing `data_stream` | Simulate index template and check patterns |
| Document rejected for missing timestamp | Document lacks `@timestamp` | Check producer and ingest pipeline |
| Timestamp parse error | Wrong date format or time unit | Check date mapping, timezone, and epoch unit |
| Field type conflict on search | Backing indices have different mappings | Inspect mappings per index and standardize template |
| Bulk returns `errors: true` | Some items failed, e.g., missing timestamp or duplicate ID | Inspect each entry in `items` |
| HTTP 409 on create | `_id` already exists | Determine whether duplicate or valid retry |
| Cannot update via stream target | Data streams do not support direct index-style updates | Use update by query or target the backing index |
| Rollover does not happen | Policy not attached, threshold not met, or lifecycle error | Check ILM explain or lifecycle explain |
| Retention has not deleted index on expected day | Age is calculated from rollover/generation time and lifecycle polls periodically | Check effective retention and lifecycle status |
| Historical events end up in new backing index | Standard data streams write to current write index | Query by `@timestamp`, do not infer from index name |
| TSDS rejects old events | No backing index accepts the timestamp's time range | Check time-bound index range and backfill plan |
| Search missing old data | Backing index was closed or deleted by lifecycle | Check data stream metadata and retention policy |

### 13.1. Checking templates and mappings

~~~http
POST /_index_template/_simulate_index/logs-myapp-prod
~~~

~~~http
GET /logs-myapp-prod/_mapping
~~~

If a field has inconsistent mappings, identify which index introduced the unexpected type. Fixing the template only affects future backing indices; for existing indices, update mappings where permitted or create a new index and reindex.

### 13.2. Checking failed lifecycles

With ILM:

~~~http
GET /logs-myapp-ilm-prod/_ilm/explain
~~~

With Data stream lifecycle:

~~~http
GET /logs-myapp-prod/_lifecycle/explain
~~~

Read the error, phase, action, step, and waiting time. Common causes include insufficient disk space, failed shard allocation, shard limits, unavailable snapshot repository, or a policy containing actions incompatible with the cluster version/deployment.

## 14. End-to-end hands-on lab

This lab uses the data stream `logs-lab-app-prod` to store application logs. Run the steps in order in Kibana Dev Tools or send requests with a REST client.

### Step 1. Create the template

~~~http
PUT /_index_template/logs-lab-app-template
Content-Type: application/json

{
  "index_patterns": [
    "logs-lab-app-*"
  ],
  "data_stream": {},
  "priority": 501,
  "template": {
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "match_only_text"
        },
        "service": {
          "properties": {
            "name": {
              "type": "keyword"
            }
          }
        },
        "log": {
          "properties": {
            "level": {
              "type": "keyword"
            }
          }
        },
        "request_id": {
          "type": "keyword"
        },
        "duration_ms": {
          "type": "long"
        }
      }
    }
  }
}
~~~

### Step 2. Simulate the template

~~~http
POST /_index_template/_simulate_index/logs-lab-app-prod
~~~

Confirm the result has `data_stream` mode enabled and `@timestamp` mapped as `date`.

### Step 3. Create the stream

~~~http
PUT /_data_stream/logs-lab-app-prod
~~~

### Step 4. Write events

~~~http
POST /logs-lab-app-prod/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"create":{}}
{"@timestamp":"2026-11-29T08:00:00Z","message":"Application started","service":{"name":"api"},"log":{"level":"INFO"},"request_id":"lab-001","duration_ms":18}
{"create":{}}
{"@timestamp":"2026-11-29T08:01:00Z","message":"Database connection ready","service":{"name":"api"},"log":{"level":"INFO"},"request_id":"lab-002","duration_ms":35}
{"create":{}}
{"@timestamp":"2026-11-29T08:02:00Z","message":"Request failed","service":{"name":"checkout"},"log":{"level":"ERROR"},"request_id":"lab-003","duration_ms":1200}
~~~

### Step 5. Search events

~~~http
GET /logs-lab-app-prod/_search
Content-Type: application/json

{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-29T08:00:00Z",
        "lt": "2026-11-29T09:00:00Z"
      }
    }
  },
  "sort": [
    {
      "@timestamp": {
        "order": "asc"
      }
    }
  ]
}
~~~

The result should contain all three events within the selected time range.

### Step 6. Count errors by service

~~~http
GET /logs-lab-app-prod/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "log.level": "ERROR"
    }
  },
  "aggs": {
    "errors_by_service": {
      "terms": {
        "field": "service.name"
      }
    }
  }
}
~~~

The expected result shows one error event from the `checkout` service.

### Step 7. Inspect backing indices

~~~http
GET /_data_stream/logs-lab-app-prod
~~~

Note the backing index name, generation, and write index. Use the stream name for subsequent read/write operations.

### Step 8. Manual rollover

~~~http
POST /logs-lab-app-prod/_rollover
~~~

Inspect the metadata again:

~~~http
GET /_data_stream/logs-lab-app-prod
~~~

Verify that the generation incremented and the new backing index became the write index. Searching via the stream name must still return the three events written in the previous generation.

### Step 9. Write an event after rollover

~~~http
POST /logs-lab-app-prod/_doc
Content-Type: application/json

{
  "@timestamp": "2026-11-29T09:00:00Z",
  "message": "Application health check passed",
  "service": {
    "name": "api"
  },
  "log": {
    "level": "INFO"
  },
  "request_id": "lab-004",
  "duration_ms": 7
}
~~~

The new document is written to the new write index. Searching via the stream name must return both old and new events.

### Step 10. Test duplicate ID

Send two `_create` requests with the same ID. The first succeeds; the second receives a conflict. Explain why this matches append-only behavior and decide how the application should record duplicates.

### Step 11. Check lifecycle

If the lab attached ILM or Data stream lifecycle, call the corresponding explain API. Verify whether the policy was applied to the new backing index after rollover. If not, inspect the template pattern and backing index settings.

## 15. Data stream design checklist

Before deploying a data stream to production:

- [ ] Workload primarily writes new events and includes a timestamp.
- [ ] Decided between standard data stream and TSDS.
- [ ] Stream name and index template pattern are standardized.
- [ ] Template includes `data_stream` and non-conflicting priority.
- [ ] `@timestamp` is mapped as `date` or `date_nanos`.
- [ ] Producers send timestamps with correct timezone and units.
- [ ] Event time and ingest time have distinct semantics.
- [ ] Field mappings are sufficiently declared to prevent dynamic type conflicts.
- [ ] Producers use create semantics; duplicate IDs are handled.
- [ ] Bulk clients check `errors` and individual items.
- [ ] Chosen ILM or Data stream lifecycle fits the deployment.
- [ ] Rollover thresholds are based on actual shard size and throughput.
- [ ] Retention is calculated correctly from rollover/generation time.
- [ ] Alerts exist for lifecycle errors and shard allocation.
- [ ] Readers use the data stream name instead of backing index names.
- [ ] Backfill and late-arriving event processes are defined.
- [ ] Plan exists for exceptional document updates/deletes.
- [ ] Producer, reader, and operator privileges are separated.

## 16. Self-check exercises

1. What problem do data streams solve when storing continuously growing logs and events?
2. What is a backing index, and why should applications not manage its name directly?
3. When does the write index change?
4. Which indices does a search via the data stream name read from?
5. Why must every document in a data stream have `@timestamp`?
6. Which data types can `@timestamp` be mapped to?
7. Distinguish between event time and ingest time. When should both be stored?
8. In a standard data stream, which backing index receives an event with an older timestamp?
9. How does TSDS differ from a standard data stream in write routing?
10. Why do data streams only support create semantics for the Index API and Bulk API?
11. How do you write a document with an application-supplied ID?
12. When encountering HTTP 409 on create, how should a producer handle it?
13. When should you use update by query or operate directly on a backing index?
14. Why must the index template include `data_stream`?
15. Do template changes automatically update existing backing indices?
16. Distinguish between ILM and Data stream lifecycle.
17. Why is `min_age` in the ILM delete phase not the exact time each individual document reaches that age?
18. When should you use an index alias instead of a data stream?
19. What steps should you check when rollover does not occur?
20. Design a data stream for audit logs with event time, ingest time, 90-day retention, and duplicate detection.

## 17. Summary

A data stream is a management layer for append-only data across multiple backing indices. Applications write and search via a stable stream name; Elasticsearch routes writes to the write index and reads across all backing indices. Rollover creates a new write index, while ILM or Data stream lifecycle manages the lifecycle of older backing indices.

Every document must have `@timestamp` mapped as `date` or `date_nanos`. Distinguish event time from ingest time, and standardize timezones and timestamp units. Standard data streams write new events to the current write index even when events carry older timestamps; TSDS has its own time-bound routing rules and requires appropriate dimensions and metrics.

Because data streams target append-only workloads, the Index API and Bulk API use create semantics. If a workload frequently updates the same ID with last-write-wins behavior, consider an index alias with a write index. Finally, define the index template before creating the stream, verify mappings across generations, choose one lifecycle manager, and monitor rollover, retention, and ingest errors in operations.

### References

- [Elasticsearch – Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams)
- [Elasticsearch – Set up a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/set-up-data-stream)
- [Elasticsearch – Use a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/use-data-stream)
- [Elasticsearch – Data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream)
- [Elasticsearch – Create a data stream with a lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-create-data-stream-with-lifecycle)
- [Elasticsearch – Index lifecycle management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management)
- [Elasticsearch – Time series data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams/time-series-data-stream-tsds)
