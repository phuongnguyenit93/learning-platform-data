# Designing a Log Index with Ingest Pipelines and Data Streams

Application logs are emitted continuously with a relatively stable structure, yet contain many time-varying values such as timestamp, request path, HTTP status, client IP, and processing duration. Indexing each log line directly without normalization can lead to wrong data types, missing timestamps, uncontrolled mapping growth, or difficulty querying across multiple days.

In this hands-on lab, we build a web access log ingestion pipeline using an Elasticsearch Data Stream. An ingest pipeline parses log lines, converts timestamps, and creates fields for searching; a composable index template defines mappings and attaches the default pipeline; and ILM automatically rolls over and deletes expired data. At the end, we verify ingestion, queries, rollover, parse failures, and operational principles.

## 1. Lab Objectives and Architecture

After completing this lab, you can:

- Name a data stream following the `logs-<dataset>-<namespace>` convention.
- Create an ingest pipeline to parse access logs and normalize data.
- Create a composable index template for a data stream with explicit field types.
- Attach a default ingest pipeline and lifecycle policy to the template.
- Create a data stream and send single logs as well as batches via the Bulk API.
- Query logs by time, HTTP status, service, and IP address.
- Verify parse failures, rollover, and retention.
- Understand the append-only constraint of data streams and how to handle update/delete events.

Data flow architecture:

```mermaid
flowchart LR
    A[Web application] --> B[Raw access log]
    B --> C[Elasticsearch ingest pipeline]
    C --> D[Data stream: logs-app.access-prod]
    D --> E[Backing indices]
    E --> F[ILM rollover and retention]
    D --> G[Search and aggregation]
```

The data stream `logs-app.access-prod` has `type=logs`, `dataset=app.access`, and `namespace=prod`. Similar streams can be created for `dev`, `staging`, or other datasets while sharing mapping conventions where appropriate.

This lab uses Elasticsearch APIs and an Apache/Nginx-style access log example. Endpoints and syntax may vary slightly across versions; use a consistent Elasticsearch version throughout the lab and consult the documentation for your exact version when deploying to production.

## 2. Environment Preparation and Input Data

You need a running Elasticsearch cluster with permissions to create ingest pipelines, index templates, ILM policies, and data streams. In production, these privileges should be scoped to a deployment account; the runtime ingest account only needs write permissions to the data stream.

Check cluster version and health:

```http
GET /
GET /_cluster/health?pretty
GET /_cat/nodes?v
```

Use a cluster with at least one data node to run the basic lab. To test replica allocation and node failure, you will need multiple data nodes. Do not create an index manually because the data stream creates its first backing index upon initialization.

### Data Conventions

Example input log:

```text
203.0.113.10 - - [29/Nov/2026:10:30:00 +0700] "GET /products/1007 HTTP/1.1" 200 1520 12
```

Components in order:

| Component | Example Value | Field After Ingest |
|---|---|---|
| Client address | `203.0.113.10` | `source.ip` |
| Request time | `29/Nov/2026:10:30:00 +0700` | `@timestamp` |
| HTTP method | `GET` | `http.request.method` |
| Request path | `/products/1007` | `url.original` |
| HTTP version | `1.1` | `http.version` |
| Status code | `200` | `http.response.status_code` |
| Response bytes | `1520` | `http.response.body.bytes` |
| Processing time (ms) | `12` | `event.duration_ms` |

We preserve the raw input line in the `message` field so parse failures can be investigated. The pipeline creates additional typed fields for querying and aggregations.

## 3. Creating an ILM Policy for Rollover and Retention

Logs grow continuously, so all data should not reside in a single index. A data stream manages backing indices and can roll over when reaching size or age thresholds. Index Lifecycle Management (ILM) automates rollover and deletion of expired backing indices.

Create a policy with an example: roll over when a primary shard reaches 30 GB or the index reaches 1 day old; delete after 30 days from when the index enters the delete phase.

```http
PUT /_ilm/policy/logs-app-retention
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
```

This is an illustrative policy. Real thresholds must be based on ingest rate, document size, primary shard count, storage capacity, query requirements, and business retention rules. `max_primary_shard_size` is the threshold per primary shard, not the total size of the entire data stream. The delete phase deletes a backing index according to its lifecycle; confirm age calculation and storage requirements before applying.

Inspect the policy:

```http
GET /_ilm/policy/logs-app-retention
```

If ILM is not enabled in the environment or the version does not support the configuration used, adjust the policy to match version capabilities. Do not attach a non-existent policy to a template in a controlled deployment environment.

## 4. Creating an Ingest Pipeline to Parse Access Logs

An ingest pipeline runs processors on documents before they are indexed. The pipeline below sets standard metadata, uses Grok to parse log strings, converts timestamps to `@timestamp`, and attaches tags on parse errors.

```http
PUT /_ingest/pipeline/logs-app-access-v1
Content-Type: application/json

{
  "description": "Parse web access logs for the app.access data stream",
  "processors": [
    {
      "set": {
        "field": "event.dataset",
        "value": "app.access"
      }
    },
    {
      "set": {
        "field": "event.kind",
        "value": "event"
      }
    },
    {
      "set": {
        "field": "event.category",
        "value": ["web"]
      }
    },
    {
      "set": {
        "field": "service.name",
        "value": "storefront",
        "override": false
      }
    },
    {
      "grok": {
        "field": "message",
        "patterns": [
          "%{IP:source.ip} - - \\[%{HTTPDATE:log.timestamp}\\] \"%{WORD:http.request.method} %{URIPATHPARAM:url.original} HTTP/%{NUMBER:http.version}\" %{NUMBER:http.response.status_code:long} (?:%{NUMBER:http.response.body.bytes:long}|-) %{NUMBER:event.duration_ms:long}"
        ],
        "ignore_missing": true,
        "on_failure": [
          {
            "append": {
              "field": "tags",
              "value": "_grokparsefailure"
            }
          },
          {
            "set": {
              "field": "error.message",
              "value": "{{ _ingest.on_failure_message }}"
            }
          }
        ]
      }
    },
    {
      "date": {
        "if": "ctx.log != null && ctx.log.timestamp != null",
        "field": "log.timestamp",
        "target_field": "@timestamp",
        "formats": ["dd/MMM/yyyy:HH:mm:ss Z"],
        "locale": "ENGLISH",
        "timezone": "UTC",
        "on_failure": [
          {
            "append": {
              "field": "tags",
              "value": "_dateparsefailure"
            }
          },
          {
            "set": {
              "field": "error.message",
              "value": "{{ _ingest.on_failure_message }}"
            }
          }
        ]
      }
    },
    {
      "remove": {
        "field": "log.timestamp",
        "ignore_missing": true
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "error.message",
        "value": "{{ _ingest.on_failure_message }}"
      }
    },
    {
      "append": {
        "field": "tags",
        "value": "_ingest_failure"
      }
    }
  ]
}
```

Notable aspects of the pipeline:

- `event.dataset`, `event.kind`, `event.category`, and `service.name` create consistent log metadata.
- Grok turns the `message` string into structured fields. The `:long` suffixes cast status, bytes, and duration to integers.
- The Date processor reads the timezone embedded in the log string and writes the normalized time to `@timestamp`.
- `on_failure` keeps the document and attaches an error tag so it can be searched and investigated. In production, you can choose stricter policies such as routing failed documents to a DLQ at the consumer layer.
- `event.duration_ms` is a custom field in milliseconds. Do not map it directly onto ECS `event.duration`, which represents nanoseconds.

If real logs have a different format, build a matching Grok pattern and test it against representative samples. Do not assume one pattern fits every application. You can add multiple patterns in order, or use `dissect` when logs have a stable delimiter structure and better parsing performance is needed.

### Testing the Pipeline Before Creating the Data Stream

Use `_simulate` to inspect processed documents:

```http
POST /_ingest/pipeline/logs-app-access-v1/_simulate
Content-Type: application/json

{
  "docs": [
    {
      "_source": {
        "@timestamp": "2026-11-29T03:30:00Z",
        "message": "203.0.113.10 - - [29/Nov/2026:10:30:00 +0700] \"GET /products/1007 HTTP/1.1\" 200 1520 12"
      }
    },
    {
      "_source": {
        "@timestamp": "2026-11-29T03:31:00Z",
        "message": "not a valid access log"
      }
    }
  ]
}
```

The first document should produce `source.ip`, `http.request.method`, `url.original`, `http.response.status_code`, `http.response.body.bytes`, `event.duration_ms`, and the parsed timestamp. The second document should preserve `message` and receive the `_grokparsefailure` tag. If the output is not as expected, fix the pipeline before sending data to the stream.

## 5. Creating a Composable Index Template for the Data Stream

A data stream requires an index template with a `data_stream` object and a mapping for `@timestamp`. The template also attaches the default pipeline, ILM policy, and shared settings for backing indices.

Create the template:

```http
PUT /_index_template/logs-app-access-template
Content-Type: application/json

{
  "index_patterns": ["logs-app.access-*"],
  "priority": 500,
  "data_stream": {},
  "template": {
    "settings": {
      "index.default_pipeline": "logs-app-access-v1",
      "index.lifecycle.name": "logs-app-retention",
      "number_of_shards": 1,
      "number_of_replicas": 1
    },
    "mappings": {
      "dynamic": false,
      "_meta": {
        "schema_version": 1,
        "owner": "application-platform"
      },
      "properties": {
        "@timestamp": { "type": "date" },
        "message": { "type": "match_only_text" },
        "event": {
          "properties": {
            "id": { "type": "keyword" },
            "kind": { "type": "keyword" },
            "dataset": { "type": "keyword" },
            "category": { "type": "keyword" },
            "type": { "type": "keyword" },
            "duration_ms": { "type": "long" }
          }
        },
        "service": {
          "properties": {
            "name": { "type": "keyword" },
            "version": { "type": "keyword" },
            "environment": { "type": "keyword" }
          }
        },
        "source": {
          "properties": {
            "ip": { "type": "ip" }
          }
        },
        "http": {
          "properties": {
            "version": { "type": "keyword" },
            "request": {
              "properties": {
                "method": { "type": "keyword" }
              }
            },
            "response": {
              "properties": {
                "status_code": { "type": "short" },
                "body": {
                  "properties": {
                    "bytes": { "type": "long" }
                  }
                }
              }
            }
          }
        },
        "url": {
          "properties": {
            "original": { "type": "keyword", "ignore_above": 2048 }
          }
        },
        "log": {
          "properties": {
            "level": { "type": "keyword" }
          }
        },
        "error": {
          "properties": {
            "message": { "type": "match_only_text" }
          }
        },
        "tags": { "type": "keyword" },
        "labels": { "type": "flattened" },
        "tenant": {
          "properties": {
            "id": { "type": "keyword" }
          }
        },
        "host": {
          "properties": {
            "name": { "type": "keyword" }
          }
        }
      }
    }
  }
}
```

`dynamic: false` prevents out-of-contract fields from automatically creating new mappings. Undeclared fields may still remain in `_source`, but they are not indexed for querying. `labels` uses `flattened` for flexible metadata, avoiding creating thousands of child mappings when label keys change.

`number_of_shards` and `number_of_replicas` here are examples for the lab. Choose the number of primary shards based on data volume and expected shard size; replicas depend on availability requirements and data node count. Avoid creating too many small shards.

Priority `500` lets this specific application template take precedence over broader templates with lower priority. Before deploying, inspect existing index templates to prevent unexpected pattern overlap:

```http
GET /_index_template/logs-app-access-template
POST /_index_template/_simulate_index/logs-app.access-prod
```

The simulation should show that the desired template is selected, the mapping contains `@timestamp`, and pipeline/ILM settings are correct. If another template has higher priority or component templates conflict, adjust patterns/priorities before creating the data stream.

## 6. Creating the Data Stream and Inspecting Backing Indices

Once the policy, pipeline, and template exist, create the data stream:

```http
PUT /_data_stream/logs-app.access-prod
```

Inspect:

```http
GET /_data_stream/logs-app.access-prod
GET /_cat/indices/.ds-logs-app.access-prod-*?v
GET /_ilm/explain/.ds-logs-app.access-prod-*
```

Elasticsearch creates the first backing index with an internal name formatted like `.ds-<data-stream-name>-<date>-000001`. Do not write directly to a backing index from applications; write through the data stream name. Rollover creates subsequent backing indices and the data stream automatically directs writes to the current write index.

Data streams require documents to have a valid `@timestamp`. In this lab, the pipeline parses the log timestamp into this field; the sample request still sends a fallback timestamp to ensure the document has a value if parsing fails. For production data, explicitly decide how to handle events with missing or invalid timestamps: quarantine to a DLQ, use ingest receive time with an error tag, or reject the message. Do not silently replace an invalid timestamp with current time if that distorts the meaning of the data.

## 7. Sending Logs to the Data Stream

Send a single document:

```http
POST /logs-app.access-prod/_doc
Content-Type: application/json

{
  "@timestamp": "2026-11-29T03:30:00Z",
  "event": {
    "id": "evt-000001"
  },
  "service": {
    "name": "storefront",
    "version": "2.4.1",
    "environment": "prod"
  },
  "tenant": {
    "id": "tenant-7"
  },
  "message": "203.0.113.10 - - [29/Nov/2026:10:30:00 +0700] \"GET /products/1007 HTTP/1.1\" 200 1520 12"
}
```

Data streams are designed for append-only data. `POST /<data-stream>/_doc` creates a new event; do not use a data stream as a stateful index requiring frequent document updates. If a log has a correction, emit a new corrective event with a clear ID and business timestamp. If updating or deleting an old document is strictly required, operate on the backing index following a controlled administrative process and your version's documentation.

### Sending Multiple Logs with the Bulk API

```http
POST /logs-app.access-prod/_bulk
Content-Type: application/x-ndjson

{"create":{}}
{"@timestamp":"2026-11-29T03:31:00Z","event":{"id":"evt-000002"},"service":{"name":"storefront"},"message":"198.51.100.22 - - [29/Nov/2026:10:31:00 +0700] \"GET /health HTTP/1.1\" 200 64 3"}
{"create":{}}
{"@timestamp":"2026-11-29T03:32:00Z","event":{"id":"evt-000003"},"service":{"name":"storefront"},"message":"192.0.2.40 - - [29/Nov/2026:10:32:00 +0700] \"POST /checkout HTTP/1.1\" 503 128 250"}
```

The Bulk body must end with a newline. For data streams, Bulk operations must use the `create` action. Check `errors` and each item's response; a successful HTTP request can still contain failed items due to mapping, pipeline, or shard availability issues.

### Verifying Ingestion Results

```http
GET /logs-app.access-prod/_search
Content-Type: application/json

{
  "size": 10,
  "sort": [
    { "@timestamp": "desc" }
  ],
  "query": {
    "match_all": {}
  }
}
```

Check that `_source` contains properly parsed fields and mappings contain no unexpected fields. If a search right after writing does not return the document yet, consider the refresh interval before concluding ingestion failed.

## 8. Querying Logs and Aggregations

Once data is normalized, you can filter by time, dataset, status code, service, and tenant.

### Finding HTTP 5xx Errors in the Last 15 Minutes

```http
GET /logs-app.access-prod/_search
Content-Type: application/json

{
  "size": 50,
  "query": {
    "bool": {
      "filter": [
        { "term": { "event.dataset": "app.access" } },
        { "term": { "service.name": "storefront" } },
        { "range": { "@timestamp": { "gte": "now-15m" } } },
        { "range": { "http.response.status_code": { "gte": 500 } } }
      ]
    }
  },
  "sort": [
    { "@timestamp": "desc" }
  ]
}
```

Conditions inside `filter` do not compute relevance scores, making them suitable for dashboards and monitoring queries.

### Counting Requests by HTTP Status

```http
GET /logs-app.access-prod/_search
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
    "requests_by_status": {
      "terms": {
        "field": "http.response.status_code",
        "size": 20
      }
    },
    "avg_duration_ms": {
      "avg": {
        "field": "event.duration_ms"
      }
    },
    "bytes_by_service": {
      "terms": {
        "field": "service.name"
      },
      "aggs": {
        "total_response_bytes": {
          "sum": {
            "field": "http.response.body.bytes"
          }
        }
      }
    }
  }
}
```

### Checking Parse Failures

```http
GET /logs-app.access-prod/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "tags": "_grokparsefailure"
    }
  },
  "sort": [
    { "@timestamp": "desc" }
  ]
}
```

Monitor the parse failure rate by pipeline version and service. If the rate spikes after a deployment, the application's log format may have changed or the pattern may not cover a new case.

## 9. Testing Ingest Errors and Handling Invalid Logs

Send various input cases:

| Data | Expected Outcome |
|---|---|
| Properly formatted access log | Grok succeeds, creates fields and timestamp |
| Non-numeric HTTP status | Grok fails or field conversion errors; error tag appears |
| Malformed timestamp | Date processor attaches `_dateparsefailure` |
| Missing `message` | Grok skips per `ignore_missing`; document evaluated by validation policy |
| Invalid IP | Grok does not match or mapping rejects `source.ip` |
| Document missing `@timestamp` and pipeline cannot produce one | Data stream rejects the document |
| New field not in mapping | `_source` may retain the field, but it is not indexed due to `dynamic: false` |

For production pipelines, explicitly decide whether to store parse-failure logs in the same data stream or route them to a separate error data stream. Storing together aids investigation but requires appropriate tags, dashboards, and retention. Separating isolates malformed payloads, though the consumer must guarantee writing to the error destination does not drop source messages.

One option is using ingest pipeline `on_failure` to attach error metadata and write to the main stream. If you want the pipeline to fail so the application routes the message to a DLQ, omit or adjust `on_failure` blocks that swallow errors; test to verify HTTP response and Bulk item response behavior. Do not assume a processor failure automatically creates a document in a DLQ.

## 10. Rollover and Lifecycle Verification

ILM monitors backing indices and rolls over automatically when policy conditions are met. The data stream continues accepting writes via the logical name used by applications.

Inspect the data stream and backing indices:

```http
GET /_data_stream/logs-app.access-prod
GET /_cat/indices/.ds-logs-app.access-prod-*?v&s=index
GET /_ilm/explain/.ds-logs-app.access-prod-*
```

In the lab, you can test manual rollover:

```http
POST /logs-app.access-prod/_rollover?dry_run
```

The dry run indicates whether rollover conditions are satisfied. You can invoke an actual rollover in the lab environment to verify a new backing index is created:

```http
POST /logs-app.access-prod/_rollover
```

Manual rollover is unnecessary in production if ILM is managing it properly. After rollover, send additional documents through the data stream and confirm new documents go into the write backing index. Querying through the data stream still finds documents in older backing indices within retention.

If ILM does not run as expected, check whether the policy is attached to the template, what phase the backing index is in, whether the cluster has health or permission issues, and whether rollover conditions have been met. Do not manually delete old backing indices to force retention; use policies and approved storage procedures.

## 11. Data Streams, Document IDs, and Append-Only Semantics

Data streams fit immutable events such as logs, metrics, or security events. Every event is appended to the stream; backing indices are rolled over according to lifecycle rules. Applications should treat an already-written log as a historical event.

The `event.id` field is useful for tracing a single event, but does not automatically guarantee data-stream-wide deduplication. `_id` is only unique within a shard/index; after rollover, the same `_id` can appear in another backing index. If duplicate prevention is needed, implement idempotency at the publisher/consumer or a deduplication store with an appropriate retention window. Do not rely on data stream `_id` as a permanent unique key across all backing indices.

When data needs correction, prefer emitting a new corrective event linked to the original event, such as via `event.id`, `event.action`, and `related.event`. This preserves change history and fits the append-only model. If deletion is required by data policy, identify the backing index holding the document and follow a controlled deletion procedure while considering snapshots and retention.

## 12. Scaling Templates and Multiple Datasets

When an application has multiple log types, use separate datasets to avoid mixing unrelated schemas:

| Data Stream | Dataset | Contents |
|---|---|---|
| `logs-app.access-prod` | `app.access` | HTTP access logs |
| `logs-app.error-prod` | `app.error` | Application error logs |
| `logs-payment.transaction-prod` | `payment.transaction` | Payment transaction logs |

You can use component templates to reuse common mappings such as `@timestamp`, `service.name`, `host.name`, `event.id`, and `labels`. Each dataset adds specialized fields. Avoid an overly broad template with dynamic mapping for every field because logs can contain arbitrary keys, leading to mapping explosion.

If you have `dev`, `staging`, and `prod` environments, namespaces separate data and access permissions. Standardize naming conventions so dashboards, data views, ILM, security permissions, and pipelines can be applied automatically by pattern.

## 13. Security and Ingest Operations

A log pipeline can carry IPs, URLs, user identifiers, headers, or sensitive information. Filter or mask unnecessary data before indexing; do not write access tokens, cookies, passwords, or authorization headers into `message` or `labels`.

Operational principles:

- Use TLS between shippers, applications, and Elasticsearch.
- Separate pipeline/template administration permissions from data stream write permissions.
- Restrict write permissions by `logs-app.access-*` pattern or the corresponding data stream.
- Limit message sizes and validate encoding before ingestion.
- Monitor ingest processor failures, indexing rejections, bulk latency, and queue lag.
- Set retention per legal/business requirements and verify snapshots align with retention.
- Manage pipeline and template changes via version control, review, and controlled rollout.

If parsing logic changes in a pipeline, you can create a new version such as `logs-app-access-v2`, test with `_simulate`, update the template, and verify new backing indices use the right pipeline. Changing `index.default_pipeline` in a template affects only newly created indices; existing backing indices may require setting updates via supported procedures. Verify exact behavior against a running data stream.

## 14. Extension Exercises

After the basic lab works, try the following exercises:

1. Add parser support for logs where status is `-` or response bytes are absent.
2. Add `user_agent.original` and parse the user agent with an appropriate processor.
3. Create a separate data stream for application errors and use a JSON parsing pipeline.
4. Use component templates to split shared mappings from dataset-specific mappings.
5. Create a `staging` namespace and restrict permissions so staging services cannot write to `prod`.
6. Test logs with invalid timestamps and design a DLQ or quarantine policy.
7. Measure ingest throughput while increasing bulk size, concurrency, and primary shard count.
8. Change the pipeline version and verify new indices use the new pipeline while old data remains queryable.
9. Build a dashboard counting requests by status, latency percentiles, and top URLs.
10. Test rollover and retention on synthetic data, verifying old backing indices transition through phases properly.

## 15. Lab Completion Checklist

- [ ] Cluster health and API permissions satisfy the lab.
- [ ] ILM policy is created and reads back accurately.
- [ ] Ingest pipeline is created and `_simulate` succeeds on valid logs.
- [ ] Malformed logs receive error tags and retain raw content.
- [ ] Index template includes `data_stream`, `@timestamp` mapping, default pipeline, and ILM policy.
- [ ] Template simulation selects the right template for `logs-app.access-prod`.
- [ ] Data stream is created and has a backing index.
- [ ] Single-document ingest and Bulk API succeed; per-item results were inspected.
- [ ] Queries by time, status, and aggregations return expected results.
- [ ] Rollover creates a new backing index and the data stream continues accepting writes.
- [ ] Understand append-only semantics, `_id` scope limits, and application-level deduplication.
- [ ] Access permissions, sensitive data, and retention have been reviewed.

The outcome of this lab is a log data stream with an explicit schema, consistent input processing pipeline, and automated lifecycle. By preserving accurate `@timestamp`, controlling mappings, monitoring parse failures, and having applications write through the data stream name, the system can ingest logs continuously, query across backing indices, and manage data lifecycle predictably.
