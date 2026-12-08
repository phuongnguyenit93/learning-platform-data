# Rollover by Size, Age, and Document Count

## 1. Why is rollover needed?

An Elasticsearch index can keep receiving data until its size and document count grow very large. For logs, metrics, application events, and time-series data, writing indefinitely to a single index causes shards to grow continuously, makes maintenance operations hard to control, and increases query costs.

**Rollover** is the operation of switching the write target to a new index when the current index meets configured conditions. The old index remains available to serve search queries and is managed in subsequent lifecycle stages.

For example, an application writes logs through the alias `app-events-write`. Initially, the alias points to `app-events-000001`. When the largest primary shard reaches 40 GB or the index reaches 7 days old, Elasticsearch creates `app-events-000002` and moves the write alias to the new index. The application continues writing to the same alias without changing index names in code.

Rollover is commonly combined with Index Lifecycle Management (ILM). For append-only data such as logs and metrics, data streams are a suitable choice for new systems; rollover can be managed automatically through a lifecycle policy.

This lesson focuses on three groups of conditions: size, index age, and document count. The key point is understanding whether each condition is measured across the entire index or on the largest primary shard.

### Learning Objectives

After this lesson, you will be able to:

1. Explain rollover and why rotating indices is necessary.
2. Distinguish between an index alias, write index, and data stream.
3. Understand `max_primary_shard_size`, `max_size`, `max_age`, `max_docs`, and `max_primary_shard_docs`.
4. Distinguish primary shard metrics from replica metrics.
5. Combine multiple `max` and `min` conditions with the right semantics.
6. Create an ILM policy with a rollover action.
7. Bootstrap an alias-based index following naming rules.
8. Create a data stream and attach a lifecycle policy.
9. Check rollover conditions using the REST API and `dry_run`.
10. Monitor ILM, troubleshoot errors, and benchmark rollover thresholds.

## 2. How does rollover work?

Rollover creates a new backing index and switches the write target to that index:

```mermaid
flowchart TD
    A["Application writes to app-events-write"] --> B["app-events-000001<br/>write index"]
    B --> C{"Rollover condition met?"}
    C -->|Not yet| B
    C -->|Met| D["Create app-events-000002"]
    D --> E["Switch write alias"]
    E --> F["app-events-000001<br/>old index, read/search"]
    E --> G["app-events-000002<br/>new write index"]
    A --> G
```

After rollover:

- The old index retains its data and can continue serving searches.
- The new index becomes the write index.
- The alias or data stream continues to be the target name used by applications.
- ILM can transition the old index to warm, cold, frozen, or delete according to policy.

Rollover does not automatically delete old data. Retention and index deletion are separate lifecycle actions.

### 2.1. Rollover does not mean creating daily indices

You can include dates in index names, but rollover decisions should be driven by operational goals: limiting shard size, document count, and data age. If traffic varies widely, creating a fixed daily index can produce many tiny shards on low-traffic days.

### 2.2. Rollover does not move documents

Rollover creates a new write index. Documents already stored in the old index stay there; Elasticsearch does not copy old documents into the new index. An alias or data stream allows querying multiple backing indices as a single logical target.

### 2.3. Rollover can occur after thresholds are exceeded

ILM evaluates conditions on a background schedule, and rollover takes time to execute. Under continuous ingestion, an index may exceed a threshold slightly before the operation finishes. Treat thresholds as size-control targets, not exact hard limits down to a single byte or document.

## 3. Types of rollover targets

Elasticsearch supports rollover for two main targets:

| Target | How it works | Use case |
| --- | --- | --- |
| Index alias | Alias points to one or more indices and designates a write index | Existing systems, traditional indices |
| Data stream | Data stream manages backing indices and the write index | Logs, metrics, events, append-only time series |

### 3.1. Index alias

An alias is a logical name pointing to one or more indices. For rollover, one index is marked `is_write_index: true` to receive write operations.

Example:

```http
GET /_alias/app-events-write
```

An alias can be used for both reads and writes. On rollover, the old index stays in the alias; the write index moves to the new index.

### 3.2. Data stream

A data stream groups backing indices under a single logical name. Applications write to the data stream name; Elasticsearch manages the backing index receiving writes.

Data streams fit append-only data with timestamps, such as application logs, infrastructure metrics, audit events, security events, and IoT telemetry.

If you need to update or delete specific documents, you can operate directly on the backing index following data stream rules. Confirm that your use case fits the append-only model before choosing it.

### 3.3. Which approach should you choose?

For new projects storing logs or metrics, prioritize evaluating data streams and index templates. For stable existing alias-based systems or when legacy index management is required, continuing with alias rollover is a valid choice.

Elasticsearch Serverless does not support ILM; data streams in Serverless use Data Stream Lifecycle (DLM). Check your deployment type before designing policies.

## 4. Understanding each rollover condition

The rollover action supports `max` and `min` conditions. A policy must define at least one `max` condition.

| Condition | What it measures | Scope |
| --- | --- | --- |
| `max_primary_shard_size` | Size of the largest primary shard | Single largest primary shard |
| `max_size` | Total size of all primary shards | Entire index, deprecated as of Elasticsearch 9.3 |
| `max_age` | Time elapsed since index creation | Index age |
| `max_docs` | Number of documents across all primary shards | Entire index |
| `max_primary_shard_docs` | Number of documents in the primary shard with the most documents | Single largest primary shard |

Replica shards are not counted toward these size and document conditions.

### 4.1. Max conditions combine with OR

If multiple `max` conditions are declared, meeting **just one `max` condition** can trigger rollover, provided all `min` conditions are also met.

Example:

- The largest primary shard reaches 40 GB; or
- The index reaches 7 days old; or
- Total documents across primary shards reach 50 million.

Any one of the three `max` conditions being met is sufficient unless blocked by a `min` condition.

### 4.2. Min conditions combine with AND

If multiple `min` conditions are declared, **all `min` conditions must be satisfied** before rollover occurs.

For example, with `min_docs: 1000`, the index must contain at least 1,000 documents even if `max_age` or `max_primary_shard_size` has been reached.

### 4.3. Logical formula

\[
Rollover =
(\text{at least one max condition is met})
\land
(\text{all min conditions are met})
\]

If no `min` conditions are set, only one `max` condition needs to be met, along with other valid target requirements.

## 5. Size-based rollover

Size is the most common condition when the goal is keeping primary shards at a manageable size.

### 5.1. max_primary_shard_size

`max_primary_shard_size` triggers rollover when the largest primary shard reaches the threshold.

Example:

```json
{
  "rollover": {
    "max_primary_shard_size": "40gb"
  }
}
```

Suppose an index has three primary shards:

| Primary shard | Store size |
| --- | ---: |
| shard 0 | 22 GB |
| shard 1 | 39 GB |
| shard 2 | 18 GB |

With a 40 GB threshold, the index has not met the condition yet. When shard 1 reaches or exceeds the threshold, the condition is satisfied.

This is usually the better condition when aiming to control shard size, because a single oversized shard can cause memory, recovery, and search pressure even when the other shards are small.

### 5.2. max_size

`max_size` calculates the total size of all primary shards in the index. For example, if an index has three primary shards of 20 GB, 18 GB, and 15 GB, the total primary size is 53 GB.

However, `max_size` is deprecated as of Elasticsearch 9.3. For new configurations, use `max_primary_shard_size` to bound the largest shard. For older clusters, check version-specific documentation before modifying policies.

### 5.3. Replicas are not added to size conditions

If each primary has one replica, the total store size displayed across the cluster can be nearly double the primary portion. Rollover size conditions ignore replicas.

Example:

- Primary shard: 40 GB.
- Replica shard: 40 GB.
- Total disk across both copies: about 80 GB.
- `max_primary_shard_size` of `40gb` is already met on the primary.

Do not use total disk including replicas to infer rollover condition status.

### 5.4. Why track the largest shard?

Primary shards may not be perfectly balanced due to routing, data characteristics, and document distribution. Tracking average size can hide a single oversized shard.

When aiming to keep shards within a healthy operating range, inspect individual primary shard sizes and configure thresholds based on the largest shard.

## 6. Age-based rollover

`max_age` triggers rollover when the index reaches its maximum age measured from index creation time.

Example:

```json
{
  "rollover": {
    "max_age": "7d"
  }
}
```

If an index is created on day 1 and has not rolled over after 7 days, the age condition is met. In ILM, `max_age` is measured from the index creation time, even if the index has a custom origination date.

### 6.1. max_age is not document age

Documents may contain timestamps from days earlier or late-arriving timestamps. `max_age` does not measure individual document timestamps; it measures index age.

For event-time data, a document's timestamp and the backing index's creation time are two distinct concepts.

### 6.2. max_age limits low-volume indices

A low-ingest system might never reach the size threshold. `max_age` acts as an age cap so older indices still move into subsequent lifecycle stages.

For example, combining size and age:

```json
{
  "rollover": {
    "max_primary_shard_size": "40gb",
    "max_age": "7d"
  }
}
```

The index rolls over when the largest shard reaches 40 GB or when the index reaches 7 days old.

### 6.3. Do not confuse max_age with subsequent phase min_age

After rollover, the rollover timestamp is recorded and used as the baseline for calculating `min_age` in subsequent ILM phases. For example, a delete phase with `min_age: 90d` means the old index becomes eligible for deletion 90 days after rollover, not necessarily 90 days from the original creation date.

Meanwhile, `max_age` on the rollover action is measured from the current index's creation time.

## 7. Document-count-based rollover

There are two ways to measure document counts, serving different objectives.

### 7.1. max_docs — total index documents

`max_docs` counts documents across all primary shards of the index.

Example:

```json
{
  "rollover": {
    "max_docs": 50000000
  }
}
```

If an index has three primary shards and the total document count across primaries reaches 50 million, the condition is satisfied.

Documents in replicas are not added. Documents added since the last refresh are not yet included in the document count used by this condition.

### 7.2. max_primary_shard_docs — documents on the largest shard

`max_primary_shard_docs` triggers rollover when the primary shard with the most documents reaches the threshold.

Example:

```json
{
  "rollover": {
    "max_primary_shard_docs": 20000000
  }
}
```

Suppose three primary shards have:

| Shard | Document count |
| --- | ---: |
| shard 0 | 12 million |
| shard 1 | 20 million |
| shard 2 | 11 million |

The condition is satisfied because shard 1 has 20 million documents.

### 7.3. Why have two doc conditions?

`max_docs` controls the total number of documents across the index. `max_primary_shard_docs` controls the shard with the most documents, which helps when distribution is uneven or when avoiding a single shard holding too many documents.

If the goal is protecting individual shards, the per-primary condition aligns more closely with the objective.

### 7.4. Built-in 200-million-document limit per shard

Elasticsearch has a built-in rollover limit if any shard contains 200,000,000 or more documents. This is a safety safeguard; setting `max_primary_shard_docs` higher than 200 million does not raise the effective limit.

A shard typically reaches its size limit before hitting this document limit, but very small, highly compressible documents make it necessary to monitor both metrics.

## 8. Important notes about document counts

### 8.1. Unrefreshed documents are not counted in max_docs

Elasticsearch is near-real-time. Newly written documents that have not yet been refreshed may not appear in the count used by the rollover action.

Under high ingest rates, the actual document count can exceed the threshold somewhat before the condition is evaluated.

### 8.2. Replicas are excluded

Document conditions use primary metrics only. Do not add replica document counts when calculating thresholds.

### 8.3. Document count is not business event count

A document may be updated multiple times, or one business event may produce multiple documents. Rollover counts documents in the index and does not understand application event semantics.

If you need to limit business events, determine how the application maps events to documents and choose the threshold accordingly.

### 8.4. Deleted documents and Lucene statistics

Document statistics APIs may include deleted docs or report live docs depending on the endpoint. When reconciling numbers, verify whether the field being read includes deleted docs. Do not grab a number from a dashboard and assume it exactly matches the rollover condition.

## 9. Choosing rollover thresholds

Suitable thresholds depend on document size, primary shard count, ingest rate, retention, and node capacity.

Practical guidelines:

- Monitor the largest primary shard, not only total index size.
- Use size as the primary threshold when keeping shards within size limits.
- Use age as an upper bound for low-volume indices.
- Use document count when documents are small but numerous.
- Avoid creating too many tiny primary shards.
- Leave headroom for ILM polling and rollover completion time.

Elastic often cites 10–50 GB as a recommended shard size range across many workloads, though this is not a mandatory rule for every cluster. Search workload, hardware, document size, replicas, and recovery objectives all matter.

### 9.1. Example based on ingest rate

Suppose an application generates 5 GB of primary data per day and targets roughly 35 GB per shard. You can start benchmarking with:

- `max_primary_shard_size`: `35gb`.
- `max_age`: `14d`.
- `max_primary_shard_docs` based on expected docs/shard.

If traffic drops, `max_age` prevents the index from staying open too long. If traffic spikes, the size condition rolls over earlier.

### 9.2. Choose primary shard count before thresholds

Rollover does not fix a poor shard count design. If an index has too many primary shards, it may roll over frequently and create many tiny shards. If it has too few shards, each primary may grow too large.

Estimate total ingestion over the write index lifespan and divide by the planned primary shard count. Then validate with real data and adjust.

### 9.3. Avoid creating tiny indices continuously

For low-volume workloads, using only `max_age` can generate small backing indices. You can use `min_docs` or `min_primary_shard_size` to prevent rollover until enough data accumulates.

However, `min` conditions can also keep an index open longer than intended. Choose them based on retention, time-series requirements, and shard overhead.

## 10. Configuring an ILM policy for rollover

An ILM policy describes an index's lifecycle actions. The rollover action can only be configured in the `hot` phase.

Example policy combining size, age, document count, and `min_docs`:

```http
PUT /_ilm/policy/app-events-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "40gb",
            "max_age": "7d",
            "max_docs": 50000000,
            "max_primary_shard_docs": 20000000,
            "min_docs": 1000
          }
        }
      }
    }
  }
}
```

Interpretation:

- Rollover if the largest primary shard reaches 40 GB; or the index reaches 7 days old; or total primary documents reach 50 million; or the primary shard with the most documents reaches 20 million.
- However, the index must contain at least 1,000 documents.
- Replicas do not affect the size/docs conditions.

### 10.1. The min_docs condition

`min_docs` helps prevent rolling over very small indices just because the index age was reached. If you want to roll over empty indices as well, the policy can set `min_docs` to `0`. The default behavior is not to roll over empty indices.

### 10.2. Hot-phase-only policy

The example above illustrates rollover only. A production policy may add warm, cold, frozen, and delete phases depending on retention, storage tiers, and query requirements.

Do not add a delete phase without confirming retention requirements and legal/business obligations for the data.

### 10.3. Verifying the policy

```http
GET /_ilm/policy/app-events-policy
```

Verify that the policy is saved properly and defines at least one `max` condition.

## 11. Alias-based rollover: mandatory requirements

When using an index alias, three requirements must be met:

1. The index name ends with a numeric suffix, e.g., `app-events-000001`.
2. The index setting `index.lifecycle.rollover_alias` points to the alias to roll over.
3. The alias marks the current index as the write index with `is_write_index: true`.

Example initial index configuration:

```http
PUT /app-events-000001
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "index.lifecycle.name": "app-events-policy",
    "index.lifecycle.rollover_alias": "app-events-write"
  },
  "mappings": {
    "properties": {
      "@timestamp": {
        "type": "date"
      },
      "event_id": {
        "type": "keyword"
      },
      "message": {
        "type": "text"
      }
    }
  },
  "aliases": {
    "app-events-write": {
      "is_write_index": true
    }
  }
}
```

The index name has the `-000001` suffix, the rollover alias setting matches the alias, and the alias designates the write index.

### 11.1. Why is a write index required?

When an alias points to multiple indices, Elasticsearch needs to know which index receives new documents. Without an explicit write index, writes through the alias can fail or behave differently than the application expects.

### 11.2. Index names must be incrementable

For alias rollover, the write index name needs a trailing numeric component so Elasticsearch can generate the next name, for example:

- `app-events-000001`
- `app-events-000002`
- `app-events-000003`

Do not use arbitrary bootstrap index names such as `app-events-current` if you want to use automatic suffix incrementing.

## 12. Using an index template for alias rollover

In production, manage settings and mappings through an index template so new indices created on rollover receive the same configuration.

Example:

```http
PUT /_index_template/app-events-template
{
  "index_patterns": [
    "app-events-*"
  ],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "index.lifecycle.name": "app-events-policy",
      "index.lifecycle.rollover_alias": "app-events-write"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "event_id": {
          "type": "keyword"
        },
        "message": {
          "type": "text"
        }
      }
    }
  },
  "priority": 100
}
```

Create the bootstrap index after the policy and template exist:

```http
PUT /app-events-000001
{
  "aliases": {
    "app-events-write": {
      "is_write_index": true
    }
  }
}
```

The first index receives the write alias. On rollover, the new index matches the template and inherits the required mappings and settings.

### 12.1. Deployment order

1. Create the ILM policy.
2. Create the index template containing lifecycle settings.
3. Create the bootstrap index with the write alias.
4. Write data through the alias.
5. Inspect ILM explain and rollover conditions.

### 12.2. Applications always write to the alias

Example document write:

```http
POST /app-events-write/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "event_id": "evt-001",
  "message": "User signed in"
}
```

The application does not need to know whether the current backing index is `app-events-000001` or `app-events-000002`.

## 13. Data streams and rollover

With a data stream, you do not manually create a write alias. The data stream maintains the write backing index, and rollover creates the next backing index.

Example policy:

```http
PUT /_ilm/policy/app-logs-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "40gb",
            "max_age": "1d"
          }
        }
      }
    }
  }
}
```

Create the index template:

```http
PUT /_index_template/app-logs-template
{
  "index_patterns": [
    "app-logs-prod"
  ],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "app-logs-policy"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "service": {
          "type": "keyword"
        },
        "message": {
          "type": "text"
        }
      }
    }
  }
}
```

Create the data stream:

```http
PUT /_data_stream/app-logs-prod
```

Write documents via the data stream name:

```http
POST /app-logs-prod/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "service": "checkout",
  "message": "Payment request accepted"
}
```

Data streams are designed for append-only data. In Elastic Stack deployments with ILM, the lifecycle policy manages rollover. In Serverless, use Data stream lifecycle according to deployment capabilities.

## 14. Manual rollover via API

The Rollover API is useful for testing conditions or performing a controlled operation. In routine operations, let ILM manage rollover automatically once the policy is configured.

Check conditions with a dry run:

```http
POST /app-events-write/_rollover?dry_run=true
{
  "conditions": {
    "max_primary_shard_size": "40gb",
    "max_age": "7d",
    "max_docs": 50000000
  }
}
```

`dry_run=true` evaluates conditions without creating a new index. The response includes the status of each condition, expected old/new index names, and the `rolled_over` flag.

Perform a conditional rollover:

```http
POST /app-events-write/_rollover
{
  "conditions": {
    "max_primary_shard_size": "40gb",
    "max_age": "7d",
    "max_docs": 50000000
  }
}
```

The API rolls over only if the conditions are met. If `conditions` is omitted, the API can perform an unconditional rollover; use with caution.

### 14.1. When to use the API vs. ILM?

| Approach | Purpose |
| --- | --- |
| ILM policy | Automatic, consistent lifecycle-driven rollover |
| Rollover API with conditions | Testing or conditional manual operations |
| Rollover API with `dry_run` | Verify conditions without modifying indices |

Do not let a cron script and ILM simultaneously control rollover for the same target without clear coordination.

## 15. Inspecting size and docs before rollover

Use Cat APIs to observe metrics.

### 15.1. Total primary size of an index

```http
GET /_cat/indices/app-events-*?v&h=index,docs.count,pri,rep,pri.store.size,store.size
```

- `pri.store.size`: total size of primary shards.
- `store.size`: size including primaries and replicas.
- `docs.count`: document count displayed for the index.
- `pri` and `rep`: number of primary and replica shards.

### 15.2. Individual shard size

```http
GET /_cat/shards/app-events-*?v&h=index,shard,prirep,docs,store,node
```

Use `prirep` to distinguish primary (`p`) and replica (`r`). For `max_primary_shard_size`, focus on primary rows and find the shard with the largest store size.

### 15.3. Counting documents per primary shard

The `docs` column in Cat Shards helps observe document counts per shard. Compare only primary shards when analyzing rollover conditions; replicas are copies and are not added.

### 15.4. Reading metrics at the right moment

Statistics APIs reflect index state at the time of the call. Unrefreshed documents, running merges, and indexing traffic can change metrics. Record sampling timestamps when benchmarking.

## 16. Monitoring ILM and rollover

### 16.1. Explain lifecycle

Check the lifecycle state of indices:

```http
GET /app-events-*/_ilm/explain
```

The response reports whether the index is managed by ILM, its phase, action, step, and any errors. Use this API when an index has not rolled over even though metrics appear to meet thresholds.

### 16.2. Checking the ILM service

```http
GET /_ilm/status
```

If ILM is stopped or inactive, policies will not execute rollover steps. Check cluster health and ILM status before modifying policies.

### 16.3. Checking the alias

```http
GET /_alias/app-events-write
```

Verify the write index and alias mapping. For alias rollover, the index must have `index.lifecycle.rollover_alias` matching the alias name.

### 16.4. Checking the attached policy

```http
GET /_ilm/policy/app-events-policy
```

Verify the policy name, rollover conditions, and phases. A policy existing in the cluster does not guarantee an index has it attached.

## 17. ILM phases after rollover

Rollover is typically the first lifecycle step for time-series data.

A complete policy may include:

- Hot: ingests data and rolls over.
- Warm: optimizes storage, potentially reducing replicas or force merging depending on workload.
- Cold: less frequently accessed storage.
- Frozen: uses searchable snapshots in supported architectures.
- Delete: deletes the index when retention expires.

Illustrative example with hot and delete:

```http
PUT /_ilm/policy/app-events-retention
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "40gb",
            "max_age": "7d"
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

`min_age: 90d` in the delete phase is measured from the rollover time of the rolled-over index. This policy illustrates 90-day retention after rollover; verify actual retention requirements before applying it.

## 18. Impact of rollover on queries

When applications search through an alias or data stream, queries can span multiple backing indices. The number of backing indices grows over time, so rollover must be paired with retention and lifecycle policies.

### 18.1. Aliases reading across multiple indices

An alias can point to old indices and the new write index. Queries via the alias search across the indices covered by the alias, depending on alias filters/routing.

### 18.2. Data streams querying across backing indices

Applications use the data stream name. Elasticsearch processes queries across the backing indices belonging to the stream.

### 18.3. Rollover does not replace retention

Without a deletion or archival policy, old indices continue to exist. Over months, backing index counts and disk usage keep growing. A clear retention strategy is essential.

## 19. Optimizing shard size and shard count

Rollover helps keep shard sizes stable, but thresholds cannot be chosen independently of the primary shard count.

For example, an index has three primary shards at roughly 40 GB each. Total primary store can be close to 120 GB. When the largest primary shard reaches 40 GB, rollover creates a new index.

If you increase the primary shard count to six while ingest volume stays the same, each shard may be much smaller and rollover may happen more frequently under per-primary conditions.

### 19.1. Balancing too large vs. too small

Oversized shards make recovery, relocation, and merges heavy. Too many small shards increase cluster overhead and search fan-out.

### 19.2. Choosing thresholds based on recovery objectives

A shard must recover within an acceptable time. Shard size should align with network, disk throughput, CPU, and the system's recovery time objectives.

### 19.3. Using document count for small documents

With very small documents, a shard can hold huge numbers of documents before reaching the size threshold. `max_primary_shard_docs` helps control document counts per shard in this scenario.

## 20. Troubleshooting: why hasn't rollover occurred?

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Reached age but did not roll over | Empty index or `min_docs` not met | ILM explain, policy conditions |
| Total store size large but no rollover | Replicas are included in `store.size` or `max_primary_shard_size` not met | Cat shards, check primaries only |
| Total docs met but no rollover | `max_primary_shard_docs` has a different threshold or documents not refreshed | Cat shards and refresh state |
| Alias does not roll over | Alias missing write index or wrong setting | Get alias and index settings |
| Index not managed by ILM | Policy not attached or template did not match | ILM explain and get settings |
| Invalid index name | Missing numeric suffix compatible with alias rollover | Check index naming |
| ILM has an error step | Permission, allocation, or action error | ILM explain |
| Rollover happens past threshold | ILM runs in background, ingest continues while waiting | Monitor ILM and ingest rate |

### 20.1. Checking index settings

```http
GET /app-events-000001/_settings?filter_path=*.settings.index.lifecycle
```

Verify `index.lifecycle.name` and `index.lifecycle.rollover_alias`.

### 20.2. Viewing ILM explain

```http
GET /app-events-000001/_ilm/explain
```

Read `phase`, `action`, `step`, `failed_step`, and `step_info` if present. Fix the root cause before retrying the failed step according to version guidance.

### 20.3. Checking allocation and cluster health

Rollover must create a new index and allocate shards. If the cluster lacks disk space, shards fail to allocate, or the cluster is unhealthy, the operation can stall or fail.

```http
GET /_cluster/health
GET /_cat/allocation?v
GET /_cat/shards/app-events-*?v
```

## 21. Benchmarking rollover thresholds

Do not pick thresholds just from a 50 GB example. Measure actual ingest rates and sizes.

A benchmark should record:

- Documents ingested per second.
- Primary data bytes added per hour/day.
- Largest primary shard size.
- Documents on the largest primary shard.
- Time for ILM to detect conditions and complete rollover.
- Time to create/allocate new shards.
- Search latency before and after rollover.
- Disk headroom during rollover.
- Recovery time and merge activity.

### 21.1. Calculating storage growth rate

If primary data grows on average by `r` GB/day and you want to roll over near `S` GB, the expected time to reach the size threshold is:

\[
T \approx \frac{S}{r}
\]

For example, growing 5 GB/day with a 40 GB target takes about 8 days. Use `max_age` to cap age during low-ingest periods.

### 21.2. Estimating document count

If an average of `q` documents/day arrives and you want at most `D` documents per shard:

\[
T_{\text{docs}} \approx \frac{D}{q}
\]

This is an estimate. Document updates/deletes, refreshes, and routing distribution can shift actual numbers.

### 21.3. Using production-like data

Benchmark with document sizes, mappings, routing, replicas, ingest concurrency, and query patterns similar to production. Synthetic data with uniform sizes may not reflect real distribution.

## 22. Hands-on lab

This lab uses the alias `app-events-lab-write` and a policy rolling over by size, age, and docs.

### Exercise A — Create a small policy for the lab

```http
PUT /_ilm/policy/app-events-lab-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "5mb",
            "max_age": "1d",
            "max_docs": 1000
          }
        }
      }
    }
  }
}
```

Small thresholds are for lab use only. Do not copy them into production.

### Exercise B — Create the template

```http
PUT /_index_template/app-events-lab-template
{
  "index_patterns": [
    "app-events-lab-*"
  ],
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "index.lifecycle.name": "app-events-lab-policy",
      "index.lifecycle.rollover_alias": "app-events-lab-write"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "message": {
          "type": "text"
        }
      }
    }
  }
}
```

### Exercise C — Bootstrap the index

```http
PUT /app-events-lab-000001
{
  "aliases": {
    "app-events-lab-write": {
      "is_write_index": true
    }
  }
}
```

### Exercise D — Index documents

```http
POST /app-events-lab-write/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "message": "Rollover lab event 1"
}
```

Send additional documents to hit the lab docs or size threshold. `max_age` requires real elapsed time unless conditions are adjusted.

### Exercise E — Check conditions

```http
POST /app-events-lab-write/_rollover?dry_run=true
{
  "conditions": {
    "max_primary_shard_size": "5mb",
    "max_age": "1d",
    "max_docs": 1000
  }
}
```

Record which conditions return `true` or `false`. Do not predict results before calling the cluster.

### Exercise F — Perform conditional rollover

If the dry run shows conditions are met, you can send the conditional rollover request or wait for ILM to process it. Inspect the alias afterward:

```http
GET /_alias/app-events-lab-write
GET /_cat/indices/app-events-lab-*?v
```

### Exercise G — Check ILM

```http
GET /app-events-lab-*/_ilm/explain
```

Verify the old index is managed and the new index inherits the lifecycle settings.

### Exercise H — Record results

| Test item | Observed value |
| --- | --- |
| Primary shard size before rollover | … |
| Primary shard docs before rollover | … |
| Index age | … |
| `max` condition met | … |
| `min` condition met | … |
| Old index name | … |
| New index name | … |
| Write alias after rollover | … |
| ILM phase/action/step | … |

Record the actual cluster responses.

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `max_size` in new configurations | Uses a field deprecated in Elasticsearch 9.3 | Prefer `max_primary_shard_size` |
| Confusing `max_size` with largest shard | Mispredicts rollover timing | Distinguish total primary size from largest primary |
| Adding replicas to size conditions | Miscalculates thresholds | Use primary shard metrics only |
| Treating `max_docs` as largest shard doc count | Fails to control shard skew | Use `max_primary_shard_docs` when needed |
| Assuming `max_age` uses document timestamp | Unexpected rollover timing | Understand age is from creation time |
| Forgetting `min_docs` | Rollover gets blocked | Check all `min` conditions |
| Expecting empty indices to roll over by age | Index does not roll over by default | Use `min_docs: 0` if genuinely required |
| Alias missing write index | Writes or rollover fail | Mark `is_write_index` |
| Bootstrap name lacks trailing number | Cannot auto-increment index name under alias rollover rules | Use a numeric suffix like `000001` |
| Missing `rollover_alias` setting | ILM does not know which alias to roll over | Set `index.lifecycle.rollover_alias` |
| Writing directly to backing index | Application depends on concrete index name | Write via alias or data stream |
| Rollover without retention | Old indices accumulate indefinitely | Design warm/cold/delete phases |
| Both cron and ILM performing rollover | Competing operations | Choose a single control mechanism |
| Setting thresholds too low | Many tiny shards | Benchmark ingest and shard size |

## 24. Pre-deployment checklist

- [ ] Chosen alias or data stream according to use case.
- [ ] Confirmed whether data is append-only.
- [ ] Estimated daily ingested bytes and docs.
- [ ] Selected a reasonable primary shard count.
- [ ] Determined `max_primary_shard_size` threshold.
- [ ] Determined `max_age` for low-ingest workloads.
- [ ] Chosen `max_docs` or `max_primary_shard_docs` where needed.
- [ ] Understood that replicas are excluded from rollover size/docs.
- [ ] Checked `max_size` if cluster runs an older version; prefer newer fields.
- [ ] Verified `min_*` conditions do not block rollover.
- [ ] Verified empty index behavior.
- [ ] Attached ILM policy to template/index.
- [ ] For aliases, configured `rollover_alias` and write index.
- [ ] Bootstrapped index with numeric suffix.
- [ ] Used `dry_run` before manual operations.
- [ ] Monitored Cat Indices, Cat Shards, and ILM Explain.
- [ ] Reserved disk headroom for new indices, merges, and recovery.
- [ ] Configured a retention policy for old indices.
- [ ] Benchmarked with production-like data and traffic.
- [ ] Documented Elasticsearch version and APIs/conditions in use.

## 25. Self-check questions

1. What is rollover, and what problem does it solve?
2. How does an index alias differ from a data stream?
3. Why does alias rollover require a write index?
4. What naming rule must a bootstrap index satisfy?
5. What size does `max_primary_shard_size` measure?
6. How does `max_size` differ from `max_primary_shard_size`?
7. Why are replicas not added to rollover size?
8. From what point in time is `max_age` measured?
9. How does `max_docs` differ from `max_primary_shard_docs`?
10. How do unrefreshed documents affect `max_docs`?
11. Why does Elasticsearch have a 200-million-docs/shard threshold?
12. When multiple `max` conditions are configured, what logic combines them?
13. What logic combines multiple `min` conditions?
14. Why do empty indices not roll over by default?
15. What behavior does `min_docs: 0` change?
16. When should you use `max_age` alongside `max_primary_shard_size`?
17. Why can time-based rollover create small shards?
18. Which phase hosts the ILM rollover action?
19. How do index templates support rollover?
20. What advantages do data streams offer for logs and metrics?
21. What does `dry_run` on the rollover API do?
22. Which API shows the size of each primary shard?
23. Which API shows ILM steps and errors?
24. Why must rollover be paired with a retention policy?
25. Which metrics should be measured before choosing production thresholds?

**Key takeaway:** Rollover creates a new write index when conditions are met. For size conditions, `max_primary_shard_size` measures the largest primary shard, whereas `max_size` measures total primary size and is deprecated as of Elasticsearch 9.3. `max_age` measures index age from creation time; `max_docs` counts documents across all primary shards, while `max_primary_shard_docs` measures the shard with the most documents. Multiple `max` conditions combine with OR, and all `min` conditions must be met. Use ILM or Data stream lifecycle to automate, verify with `dry_run`, and monitor actual cluster status before finalizing production thresholds.

## References

- [ILM Rollover action — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-rollover)
- [Index rollover and routing allocation — Elastic Docs](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/rollover)
- [Rollover API — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-rollover)
- [Manage time-series data with data streams — Elastic Docs](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/tutorial-time-series-with-data-streams)
- [Data stream lifecycle settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/data-stream-lifecycle-settings)

Field names, compatibility conditions, and lifecycle capabilities may vary by version or deployment type. Always confirm documentation for your running cluster.
