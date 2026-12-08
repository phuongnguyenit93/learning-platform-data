# Index Lifecycle Management with Hot, Warm, Cold, Frozen, and Delete Phases

**Chapter:** Index Lifecycle  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Designing ILM policies to roll over indices, move data across data tiers, optimize write-complete indices, archive with searchable snapshots, and delete upon retention expiry; configuring policies for data streams or alias rollover; understanding `min_age`, phase transition conditions, SLM, monitoring, and troubleshooting; integrating via REST API and Java/Spring Data Elasticsearch.

## 1. Why is index lifecycle management needed?

Elasticsearch often stores data whose access rate changes over time:

- New logs and metrics are written continuously and queried frequently.
- Data a few weeks old is rarely updated but still needs lookup.
- Data a few months old is only queried during incident investigations.
- Older data must be retained for audit or compliance, though rarely read.
- Data past its retention period must be deleted according to policy.

If every index sits on the same node type with identical replica, shard, and storage configurations, costs can rise rapidly. If indices are deleted manually, operations teams must track data age, rollover, snapshots, shard movement, and retention themselves.

**Index Lifecycle Management (ILM)** automates actions on indices according to a policy. A policy defines phases, actions within each phase, and when an index becomes eligible to transition phases.

ILM supports five phases:

- **hot:** data is actively being written and queried.
- **warm:** data changes rarely and is still queried regularly.
- **cold:** data is queried infrequently; higher latency is acceptable to lower cost.
- **frozen:** data is near long-term archive and very rarely queried; significantly slower searches are acceptable.
- **delete:** data has reached the end of its retention period and can be deleted.

Phases represent an operational model. Not every index needs to go through all five phases. A small index may only need hot and delete; data requiring long retention may pass through warm, cold, and frozen.

### Learning Objectives

After this lesson, learners will be able to:

- Explain ILM policies, phases, actions, and how ILM tracks indices.
- Distinguish between hot, warm, cold, frozen, and delete.
- Configure rollover by shard size, age, and document count.
- Apply policies to data streams or alias rollover.
- Understand accurately how `min_age` is calculated.
- Use data tiers and searchable snapshots appropriately.
- Choose shrink, force merge, replicas, and priority according to workload.
- Distinguish ILM from Snapshot Lifecycle Management (SLM) and Data Stream Lifecycle.
- Monitor status with the Explain API and troubleshoot failed actions.
- Design retention, rollback, and data protection.
- Integrate lifecycle policies into Java/Spring Data Elasticsearch workflows.

## 2. How does ILM work?

An index is associated with an ILM policy via the `index.lifecycle.name` setting. ILM periodically checks index state, determines the current phase/action, and executes each step.

~~~mermaid
flowchart TD
    A["New index / write index"] --> B["HOT: ingest and rollover"]
    B --> C["WARM: few writes, shard optimization"]
    C --> D["COLD: lower-cost storage"]
    D --> E["FROZEN: searchable snapshot, rare queries"]
    E --> F["DELETE: delete upon retention expiry"]
    B -. "skippable phase" .-> D
    C -. "skippable phase" .-> E
~~~

The flow above illustrates a full policy. In practice, a policy can skip unnecessary phases. For example, an index that does not need frozen can move from cold straight to delete.

### 2.1. Policy, phase, and action

| Component | Meaning | Example |
|---|---|---|
| Policy | Lifecycle rules attached to an index | `logs-retention-policy` |
| Phase | Data lifecycle stage | `hot`, `warm`, `cold`, `frozen`, `delete` |
| `min_age` | Minimum age to become eligible for a phase | `30d` |
| Action | Task ILM performs in a phase | `rollover`, `shrink`, `forcemerge`, `delete` |
| Step | Sub-step inside an action | wait for shards, update settings, execute operation |

Policies are stored in the cluster and can be attached to multiple indices. Each ILM-managed index stores its own execution state.

### 2.2. ILM is not a cron job running to the exact second

ILM runs on a polling interval. Once an index meets conditions, an action may take multiple steps and time to complete. For example, rollover must create a new index, update the alias or data stream, and wait for safety checks.

Therefore, `min_age` is the earliest time an index becomes eligible to transition phases; it is not a guarantee that the action will complete at that exact moment. Actual timing also depends on the poll interval, cluster state, shard allocation, and workload volume.

### 2.3. Action order is controlled by Elasticsearch

Within each phase, Elasticsearch executes actions in a predefined order for that phase. The order is not simply the JSON order written by the user. When designing a policy, check the list of supported actions per phase and their dependencies.

When an index enters a phase, ILM caches the phase definition in the index metadata. This mechanism prevents indices from getting stuck when a policy is edited mid-flight. Some updates can be applied safely; some indices continue using the cached phase definition until transitioning to the next phase.

## 3. Five phases and their purposes

### 3.1. Hot phase

The hot tier holds the newest data that is actively written and frequently queried. Hot nodes need fast CPU, RAM, and storage; SSDs typically suit high-intensity ingest/search workloads.

Common actions:

- `rollover`: creates a new write index when thresholds are reached.
- `set_priority`: sets a high recovery priority for recent data.
- `readonly`: blocks writes once the index finishes ingesting.
- `shrink` and `forcemerge`: can be used when data in the hot phase is no longer written to, though typically placed in warm.
- `downsample`: aggregates time-series data if the index meets TSDS requirements and version support.

The hot phase is usually where the rollover action is placed. An active write index cannot be converted into a searchable snapshot; it must roll over to create a new write index first before the old index can be processed.

### 3.2. Warm phase

The warm tier holds data that changes rarely yet still requires reasonable query latency. It can use nodes with cheaper storage than the hot tier.

Common actions:

- `readonly`: prevents document modifications after ingestion completes.
- `shrink`: reduces the number of primary shards.
- `forcemerge`: reduces the number of Lucene segments.
- `set_priority`: lowers recovery priority relative to hot.
- `migrate`: moves the index to the data tier matching the phase.

The warm phase fits when data is no longer written to but still has notable lookup demand. Shrink and force merge reduce overhead, though they are resource-intensive operations; avoid triggering them simultaneously on too many indices.

### 3.3. Cold phase

The cold tier holds infrequently queried data. You can choose between two approaches:

1. Keep regular indices on cold nodes, still using replicas for resilience.
2. Use a fully mounted searchable snapshot to reduce local storage. This requires a snapshot repository; mounted indices are read-only and typically do not need replicas like regular indices.

Cold data remains searchable, though higher latency than warm is acceptable.

### 3.4. Frozen phase

The frozen tier is meant for very rarely queried data. ILM uses searchable snapshots to mount indices as partially mounted. Only needed portions are read from the snapshot repository and cached, reducing the data kept on local disk.

Trade-offs:

- Lower local storage cost.
- Old data remains searchable.
- Queries can be noticeably slower because portions must be fetched from the snapshot repository.
- A snapshot repository and `data_frozen` tier are key requirements.
- Data in the frozen tier is unsuitable for interactive search workloads with low SLOs.

The frozen phase uses searchable snapshots; do not confuse it with the legacy freeze index API. The freeze action in modern ILM is deprecated/no-op in newer versions; current frozen storage relies on searchable snapshots.

### 3.5. Delete phase

The delete phase deletes the index upon retention expiry. You can add `wait_for_snapshot` to wait for an SLM policy to complete before deleting the index.

Distinguish between:
- The ILM delete action deletes the index.
- SLM creates and manages snapshot schedules.
- The searchable snapshot action creates a snapshot for mounting/searching.
- Deleting a searchable snapshot index may also delete its associated snapshot, depending on delete action configuration.

Do not assume ILM automatically creates a safe backup before deleting every index. Design a separate snapshot/restore policy and test recovery capabilities.

## 4. Data tiers: where indices are stored

Elasticsearch supports data tiers with corresponding node roles:

| Tier | Role | Suitable data |
|---|---|---|
| `data_hot` | High-performance ingest and search | New data |
| `data_warm` | Less frequent searches, few writes | Recent data |
| `data_cold` | Cost-effective storage, still searchable | Older, infrequently queried data |
| `data_frozen` | Very rare search via partial searchable snapshots | Long-term archive data |
| `data_content` | Non-time-series content data | Catalogs, articles, documents |

Data tiers classify nodes by workload and storage characteristics. Not every index must pass through hot → warm → cold → frozen. For example, a product catalog can remain in the content tier throughout its entire lifecycle.

### 4.1. Tier preference

The `index.routing.allocation.include._tier_preference` setting specifies the preferred tier order for placing shards. Elasticsearch typically configures tier preference automatically when an index is created or when ILM migrates an index across phases.

With ILM and data tiers, the `migrate` action is usually injected automatically into warm/cold phases. ILM updates tier preference to move shards to the corresponding tier. Manual allocation rules are not needed in every policy.

If you disable `migrate`, you must define appropriate allocation rules yourself. Disabling `migrate` without replacement allocation rules can prevent indices from moving to the desired tier even after ILM advances phases.

### 4.2. Tier preference can have fallbacks

Tier preference can list multiple tiers in priority order, such as `data_cold,data_warm,data_hot`. If the preferred tier has no suitable nodes, Elasticsearch can fall back to the next configured tier. This avoids unassigned shards, though it also means data may reside on a more expensive tier than planned.

When investigating shard placement, inspect index settings and allocation explain rather than relying solely on the ILM phase name.

### 4.3. Do not equate tiers with replica counts

Moving to cold does not automatically mean reducing replicas. If keeping a regular index, design replicas for availability. Fully mounted searchable snapshots recover differently and generally do not require replicas like regular indices.

Evaluate together:
- Replica count and fault tolerance.
- Snapshot repository and recoverability.
- Required local disk.
- Search latency.
- Snapshot storage and data access costs.

## 5. Rollover: rotating the write index

Rollover creates a new index when the current write index meets one or more conditions. The old index becomes a rolled-over index and proceeds through subsequent phases.

Rollover helps:
- Bound shard size.
- Prevent indices from growing infinitely.
- Partition data by time or volume.
- Establish a clear starting point for retention.
- Keep write workloads focused on the newest index.

### 5.1. Rollover conditions

Commonly used conditions:

| Condition | Meaning |
|---|---|
| `max_primary_shard_size` | Maximum primary shard size |
| `max_age` | Maximum index age |
| `max_docs` | Maximum number of documents |
| `max_primary_shard_docs` | Maximum documents per primary shard |
| `min_*` | Minimum conditions required to allow rollover, depending on action support |

When multiple `max` conditions are configured, rollover generally triggers as soon as any one condition hits its threshold. Primary shard size is a useful signal because total index size can hide the largest shard.

Example:
- `max_primary_shard_size` = `50gb`.
- `max_age` = `30d`.

The index rolls over when either condition meets its threshold, provided the write index contains documents. Rollover for an empty write index is typically skipped even when `max_age` is reached, unless `min_docs: 0` or the corresponding cluster setting is configured.

In newer Elasticsearch versions, prefer `max_primary_shard_size` over `max_size`, which is deprecated in recent releases.

### 5.2. Data stream or alias rollover?

There are two common models:

| Model | Suitable for | How writes work |
|---|---|---|
| Data stream | Logs, metrics, append-only events | Write to the data stream name |
| Write alias | Legacy systems or custom alias needs | Write to an alias pointing to the write index |

For new time-series data, data streams are generally simpler. Alias rollover remains useful for legacy systems or cases requiring custom index naming and aliases.

### 5.3. Data stream rollover

A data stream manages backing indices and the write index. Producers write to the data stream name; on rollover, Elasticsearch creates a new backing index and switches the write target.

The ILM policy is attached via the index template applied to backing indices. You do not need to configure a rollover alias for a data stream.

### 5.4. Alias-based rollover

With aliases, you need:
- A write alias such as `orders-write`.
- The first index with a numeric suffix, e.g., `orders-000001`.
- The alias marking `is_write_index: true` on the current index.
- The `index.lifecycle.rollover_alias` setting pointing to the write alias.
- The policy attached via `index.lifecycle.name`.

If the write alias is missing or the index name violates rollover rules, ILM can report an error and fail to roll over.

## 6. Complete policy example for time-series logs

This example policy illustrates a lifecycle from hot to delete:

- Hot: roll over when a primary shard reaches 50 GB or the index reaches 30 days.
- Warm: 7 days after rollover, set read-only, shrink to one primary shard, and force merge.
- Cold: after 30 days, create a fully mounted searchable snapshot on the cold tier.
- Frozen: after 90 days, mount a partial searchable snapshot on the frozen tier.
- Delete: after 365 days, delete the index.

~~~http
PUT _ilm/policy/logs-retention-policy
{
  "policy": {
    "phases": {
      "hot": {
        "min_age": "0ms",
        "actions": {
          "set_priority": {
            "priority": 100
          },
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "30d"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "set_priority": {
            "priority": 50
          },
          "readonly": {},
          "shrink": {
            "number_of_shards": 1
          },
          "forcemerge": {
            "max_num_segments": 1
          }
        }
      },
      "cold": {
        "min_age": "30d",
        "actions": {
          "set_priority": {
            "priority": 0
          },
          "searchable_snapshot": {
            "snapshot_repository": "logs-snapshots"
          }
        }
      },
      "frozen": {
        "min_age": "90d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "logs-snapshots"
          }
        }
      },
      "delete": {
        "min_age": "365d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

Before using the policy:
- The `logs-snapshots` repository must be registered and operational.
- The cluster must have the appropriate data tiers.
- The index template must attach the policy.
- The initial primary shard count must be compatible with the shrink target.
- Test in staging with data and shard topology close to production.

The example only illustrates a policy. Values like 50 GB, 7 days, 30 days, 90 days, and 365 days are not universal defaults for every workload.

### 6.1. Why does the warm phase use shrink and force merge?

Rolled-over indices often use multiple primary shards to support ingest throughput. Once an index is read-only, it can be shrunk to reduce shard count and management overhead.

The shrink target must be a valid divisor of the source primary shard count. For instance, an index with 4 primary shards can shrink to 2 or 1; it cannot shrink to 3.

Force merge reduces Lucene segment count. It can improve read efficiency and prepare for searchable snapshots, but consumes CPU and I/O. Force merging down to one segment should not be run continuously on actively written indices.

### 6.2. Searchable snapshots in cold and frozen

The searchable snapshot action requires a registered snapshot repository:
- In the cold phase, the index is mounted fully mounted; index data has a local copy on the cold tier.
- In the frozen phase, the index is mounted partially mounted; Elasticsearch reads required portions from the snapshot repository and caches them.

Do not place `searchable_snapshot` actions in both hot and cold within the same policy, as doing so can cause migration errors. The example above uses cold and frozen, matching the supported phase sequence.

### 6.3. Deleting searchable snapshots

When the delete action runs on a searchable snapshot index, the snapshot created by the searchable snapshot action is deleted along with the index by default. If you need to keep the snapshot after deleting the mounted index, configure the delete action with `delete_searchable_snapshot: false` per version requirements.

Do not confuse snapshots created for searchable snapshots with your organization's SLM backup policy. Clearly define which snapshots are retained, who owns them, and which retention period applies.

## 7. Attaching an ILM policy to a data stream

For new logs/metrics/events, a data stream is usually the simplest option.

### 7.1. Create the index template

~~~http
PUT _index_template/logs-app-template
{
  "index_patterns": [
    "logs-app-*"
  ],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "logs-retention-policy",
      "number_of_shards": 4
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "service": {
          "type": "keyword"
        },
        "level": {
          "type": "keyword"
        },
        "message": {
          "type": "match_only_text"
        }
      }
    }
  }
}
~~~

The template attaches the ILM policy to backing indices created for the data stream. Timestamp mapping should match time-series data requirements.

### 7.2. Create the data stream

~~~http
PUT _data_stream/logs-app-prod
~~~

The data stream name must match `index_patterns` in the template. Elasticsearch creates the first backing index and sets up the write target.

### 7.3. Write a document

~~~http
POST logs-app-prod/_doc
{
  "@timestamp": "2026-11-29T08:00:00Z",
  "service": "checkout",
  "level": "INFO",
  "message": "Order accepted"
}
~~~

Producers write to the data stream name without needing to choose a specific backing index.

### 7.4. Inspect backing indices

~~~http
GET _data_stream/logs-app-prod
GET logs-app-prod/_ilm/explain
~~~

The Data stream API shows the backing indices; the Explain API shows the ILM status of the respective indices.

Note: modifying an index template generally affects backing indices created afterward. If the data stream already exists, inspect and update settings on older backing indices under a separate plan.

## 8. Attaching an ILM policy using a write alias

Alias-based rollover fits when existing systems already write via an alias or require custom naming.

### 8.1. Create a simple policy

~~~http
PUT _ilm/policy/orders-retention-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "30gb",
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
~~~

### 8.2. Create an index template

~~~http
PUT _index_template/orders-template
{
  "index_patterns": [
    "orders-*"
  ],
  "template": {
    "settings": {
      "index.lifecycle.name": "orders-retention-policy",
      "index.lifecycle.rollover_alias": "orders-write"
    },
    "aliases": {
      "orders-write": {},
      "orders-read": {}
    },
    "mappings": {
      "properties": {
        "order_id": {
          "type": "keyword"
        },
        "created_at": {
          "type": "date"
        },
        "status": {
          "type": "keyword"
        }
      }
    }
  }
}
~~~

### 8.3. Bootstrap the first write index

~~~http
PUT orders-000001
{
  "aliases": {
    "orders-write": {
      "is_write_index": true
    },
    "orders-read": {}
  }
}
~~~

The first index has a numeric suffix and the `orders-write` alias is marked as the write index. The `index.lifecycle.rollover_alias` setting comes from the template.

### 8.4. Write through the alias

~~~http
POST orders-write/_doc
{
  "order_id": "ORD-10001",
  "created_at": "2026-11-29T08:00:00Z",
  "status": "accepted"
}
~~~

Once rollover conditions are met, ILM creates a new index and moves the write alias to the new index. The old index continues through phases according to the policy.

Do not write directly to `orders-000001` after rollover; producers should write through the alias so they do not depend on the current physical index.

## 9. min_age: understanding exact phase transition timing

`min_age` is one of the most commonly misconfigured points in ILM.

### 9.1. Rolled-over indices

If an index has rolled over, `min_age` for subsequent phases is calculated from the rollover time, not the index creation time.

Example:
- Index created on day 1.
- Rollover occurs on day 10.
- Warm `min_age` = `7d`.
- The index becomes eligible for warm starting day 17, after hot actions complete.

Do not count 7 days from day 1 in this scenario.

### 9.2. Indices without rollover

If an index has never rolled over, index age is typically calculated from index creation time. When an existing old index is attached to a policy later, `min_age` may already be satisfied immediately and ILM may walk through multiple phases consecutively.

When migrating old indices to ILM:
- Evaluate creation dates.
- Use an appropriate `min_age` for older data.
- Control age with `index.lifecycle.origination_date` if the use case requires it.
- Avoid bulk-applying policies with force merge/shrink that cause many indices to run heavy tasks at once.

### 9.3. Phase min_age values must increase logically

Warm, cold, frozen, and delete should have ascending `min_age` values. Example:
- warm: `7d`
- cold: `30d`
- frozen: `90d`
- delete: `365d`

An index transitions phases only when actions in the current phase finish and index age meets the `min_age` of the next phase.

### 9.4. min_age is not retention from event date

If events are ingested several days late, ILM age still relies on index lifecycle age, usually anchored to rollover time when rolled over. It does not automatically interpret `@timestamp` inside documents as the retention start time.

If retention must strictly follow business event time, design index partitioning/rollover and policies accordingly, or implement a separate event-time deletion process. Do not assume ILM reads individual documents to compute retention from timestamp fields.

## 10. Key actions in ILM

### 10.1. Rollover

Rollover can only be configured in the hot phase. It creates a new index when thresholds are met. With data streams, ILM rolls over the backing index. With aliases, a valid rollover alias is required.

### 10.2. Read-only

Read-only prevents further document writes. This is a useful prerequisite before shrink/force merge and once an index leaves the hot phase.

### 10.3. Shrink

Shrink creates a new index with fewer primary shards. Basic conditions:
- The source index must be in an appropriate state and write-blocked.
- The target primary shard count must be valid relative to the source.
- Shard allocation must satisfy shrink action requirements.
- ILM coordinates required steps when the action is configured properly.

Shrink reduces shard count without reducing document count. It can reduce cluster overhead once data stabilizes.

### 10.4. Force merge

Force merge merges Lucene segments down to a specified maximum count, e.g., `max_num_segments = 1`.

Notes:
- Force merge consumes CPU and I/O.
- Run when the index no longer receives writes.
- Running many force merges concurrently can strain the cluster.
- It is best-effort; relocating shards may not be merged during that pass.
- Force merge does not replace snapshots/backups.

### 10.5. Set priority

`set_priority` sets the index recovery priority after node restarts. Hot indices typically have higher priority than warm/cold indices. This is a recovery ordering signal, not query priority or search ranking.

### 10.6. Allocate and migrate

Allocate lets you specify node allocation rules and replica counts as needed. Migrate moves the index to the corresponding data tier.

With data tiers, ILM generally injects the migrate action automatically in warm/cold phases. Configure manual allocation only when there is a clear reason and you understand its interaction with tier preference. Do not disable migrate without replacement allocation rules.

### 10.7. Searchable snapshot

Searchable snapshot creates a snapshot and mounts it back as a searchable index. The action is supported in hot, cold, and frozen phases depending on the current version; frozen mounts partially, while other phases mount fully.

Requires a valid repository, appropriate tiers, and an understanding of data read costs from snapshot storage.

### 10.8. Wait for snapshot and delete

`wait_for_snapshot` waits for an SLM policy to execute before deleting the index. Then the delete action deletes the index.

If the snapshot policy does not run or snapshots fail, the delete action may stay waiting. Monitor SLM separately so indices do not linger longer than expected.

## 11. ILM and SLM: two distinct responsibilities

| Criterion | ILM | SLM |
|---|---|---|
| Purpose | Manage index lifecycle | Schedule snapshots |
| Tasks | Rollover, shrink, tier migration, delete | Create, retain, and delete snapshots |
| Managed unit | Index / data stream backing index | Snapshot repository and snapshots |
| Data recovery | Not the primary goal | Provides restore source |
| Integration | Can wait for SLM snapshot before delete | Can protect data before retention expiry |

A safe data strategy requires both retention and backup:
- ILM defines how long an index stays searchable.
- SLM defines how often snapshots are taken and how long they are kept.
- Restore tests verify that backups actually work.

Do not delete critical indices solely based on the assumption that snapshots exist. Verify snapshot state, repository health, and restore capability.

### 11.1. Searchable snapshots are not regular SLM backups

The searchable snapshot action creates a snapshot to mount an index and keep it queryable. This snapshot is tightly bound to the lifecycle of the searchable snapshot index. When the delete action deletes the mounted index, the associated snapshot may also be deleted by default.

If your organization must keep independent snapshots longer than the mounted index, configure `delete_searchable_snapshot` appropriately and coordinate with SLM retention. Do not treat searchable snapshots as independent backups retained indefinitely.

### 11.2. Waiting for an SLM snapshot before deleting regular indices

If you want to ensure an SLM policy has run before ILM deletes a regular index, add `wait_for_snapshot` to the delete phase:

~~~json
{
  "delete": {
    "min_age": "90d",
    "actions": {
      "wait_for_snapshot": {
        "policy": "daily-snapshots"
      },
      "delete": {}
    }
  }
}
~~~

The `daily-snapshots` policy must exist in SLM and be configured to snapshot the protected indices. If the SLM policy does not run or the snapshot has not finished, ILM waits before executing delete. Monitor both SLM and ILM; `wait_for_snapshot` does not replace testing whether snapshots are restorable.

## 12. ILM and Data Stream Lifecycle

ILM and Data Stream Lifecycle both manage data over time, but they apply in different deployment scopes.

| Criterion | ILM | Data Stream Lifecycle |
|---|---|---|
| Unit | Indices and backing indices | Data streams |
| Control | Policy with phases/actions | Simpler lifecycle policy for data streams |
| Tier transitions | Has hot/warm/cold/frozen | Has its own lifecycle mechanism by version/deployment |
| Suitability | Stack deployments, customized index lifecycle | Time-series data streams with simple retention |
| Elasticsearch Serverless | ILM not supported | Uses data lifecycle tailored to Serverless |

For new time-series data, data streams are often a good starting point. ILM fits when fine-grained control over rollover, phases, tiers, searchable snapshots, and per-index actions is required. In Elasticsearch Serverless, ILM is unavailable; use Data Stream Lifecycle according to deployment capabilities.

## 13. Inspecting and monitoring lifecycle

Do not just check the policy JSON and assume every index is progressing through phases properly. Observe actual runtime state.

### 13.1. Check cluster ILM status

~~~http
GET _ilm/status
~~~

This API shows the cluster's ILM status, such as whether ILM is running or stopped.

### 13.2. Check a specific index's status

~~~http
GET logs-app-prod/_ilm/explain
~~~

The Explain API shows:
- Whether the index is managed by ILM.
- Policy name and version.
- Current phase.
- Current action and step.
- Time spent in the phase/action.
- Errors or wait details if any.

This is the first API to call when an index does not advance phases as expected.

### 13.3. Inspect the policy

~~~http
GET _ilm/policy/logs-retention-policy
~~~

Verify that the policy stored in the cluster has the expected version and actions.

### 13.4. Inspect the data stream and backing indices

~~~http
GET _data_stream/logs-app-prod
~~~

Cross-check backing indices against Explain API output. A write backing index cannot be processed by the searchable snapshot action until rollover creates a new write index.

### 13.5. Inspect shard allocation

~~~http
GET _cat/shards?v
GET _cluster/health
~~~

If an index is waiting on migration or allocation, check node roles, tier preferences, disk watermarks, and shard allocation explain.

### 13.6. Retry a failed action

After fixing the root cause, you can ask ILM to retry the action:

~~~http
POST .ds-logs-app-prod-2026.11.29-000001/_ilm/retry
~~~

Replace the example name with the actual backing index retrieved from the Data Stream API. Retry only after understanding and resolving the cause. Retrying does not automatically fix mappings, repositories, missing tier nodes, or allocation constraints.

### 13.7. Inspect the snapshot repository

~~~http
GET _snapshot/logs-snapshots
GET _snapshot/logs-snapshots/_all
~~~

Verify that the repository exists, snapshots complete, and statuses are healthy before relying on searchable snapshots or retention workflows.

## 14. Troubleshooting and operational scenarios

| Symptom | Common cause | Resolution |
|---|---|---|
| Rollover does not run | Missing alias, alias lacks write index, conditions unmet | Check template, alias, and Explain API |
| Empty write index does not roll over | Rollover skips empty indices by default | Consider `min_docs: 0` if business requires it |
| Index does not enter warm | Hot actions unfinished or `min_age` not reached | Check Explain API and rollover timestamp |
| `min_age` appears delayed | Measured from rollover time, not creation time | Check against rollover date |
| Shrink fails | Invalid target shard count or unmet shard allocation | Check source/target shards and cluster health |
| Force merge runs very long | Large index, relocating shards, or resource-constrained cluster | Reduce concurrency, monitor merges and I/O |
| Index does not move to cold | Missing `data_cold` nodes or unavailable tier allocation | Check node roles and tier preference |
| Searchable snapshot fails | Wrong repository, repository permissions, or snapshot storage error | Check repository and snapshot state |
| Frozen search is slow | Partial mount requires reading from snapshot repository | Evaluate cache, repository, and latency expectations |
| Index unassigned after migrate | No eligible nodes or disk watermark | Use allocation explain and fix capacity/roles |
| Delete does not run | Prior phase unfinished or `wait_for_snapshot` waiting | Check Explain API and SLM policy |
| Policy update has no immediate effect | Index uses cached phase definition | Check current phase and cached definition |
| Many indices force merge simultaneously | Bulk policy application or `min_age` reached together | Stagger migrations and adjust schedule |
| Snapshot disappears after delete | Deleting searchable snapshot deletes linked snapshot by default | Configure `delete_searchable_snapshot` if retention needed |
| ILM does not run on Serverless | ILM is unsupported on this deployment | Use Data Stream Lifecycle |

### 14.1. Policy attached but index is unmanaged

Check:
- Whether `index.lifecycle.name` is accurate.
- Whether the policy exists.
- Whether the index is skipped or unmanaged.
- Whether the security role of the user who updated the policy has sufficient privileges for ILM to run all actions.
- Whether cluster versions are uniform and support the configured actions.

In secured environments, ILM executes operations using the privileges of the user who most recently updated the policy. If that user's permissions change or are revoked, lifecycle actions can hit permission errors.

### 14.2. Policy updates do not always apply immediately

Once an index enters a phase, ILM caches the phase definition in metadata. If a policy change cannot be safely applied to the active phase, the index continues using the cached definition. Check the Explain API to see which action/step the index is actually running.

### 14.3. Applying ILM to existing indices

When attaching a policy to pre-existing indices:
- Indices may already meet `min_age` for multiple phases.
- Heavy actions may start almost immediately.
- If many old indices exist, they may shrink/force merge concurrently.
- Use `origination_date` or distinct `min_age` values if migration scheduling needs control.
- Test on a small batch before applying cluster-wide.

You can attach a policy to an existing index via settings:

~~~http
PUT old-logs-000123/_settings
{
  "index.lifecycle.name": "logs-retention-policy"
}
~~~

If the policy has a rollover action, the index must be configured with a matching rollover alias or belong to an appropriate data stream. For historical indices that are no longer write targets, use a separate policy without a rollover action to avoid an unexecutable action.

## 15. Retention and capacity design

### 15.1. Start from product requirements

Before writing a policy, determine:
- How long must data remain searchable?
- For what window does data need fast queries?
- Are there audit/compliance requirements?
- When can data move to searchable snapshots?
- When can it be deleted?
- Must snapshots outlive the index?
- What are the required RPO/RTO?
- How are storage and query costs allocated?

Do not pick 30/90/365 days merely because they are common examples. Retention must derive from data and business requirements.

### 15.2. Size-based rollover instead of schedule-only

Daily rollover can create many tiny indices during low ingest. Primary-shard-size rollover keeps shard sizes steadier. You can add `max_age` as an upper limit so indices do not linger too long during low traffic.

Target shard size depends on workload, hardware, mappings, and queries. The 10–50 GB range is commonly used as a reference point, not a mandatory threshold.

### 15.3. Capacity sizing by retention

A rough estimate:

`Local storage ≈ daily ingest × days in local tiers × replica/overhead factor`

Account additionally for:
- Replica count.
- Lucene segments and merge overhead.
- Snapshot repository storage.
- Searchable snapshot cache.
- Ingest growth.
- Recovery headroom.
- Temporary space during shrink, force merge, or snapshots.

Do not assume searchable snapshots have zero snapshot storage cost; the snapshot repository still stores the data and incurs storage/read costs.

### 15.4. Set replicas for availability

Hot/warm regular indices typically need replicas to survive node failures. Cold regular indices may also need replicas depending on SLOs. Fully mounted searchable snapshots recover from the repository and generally do not need replicas like regular indices.

Reducing replicas to save space must be accompanied by availability, recovery, and snapshot repository evaluation. Do not remove replicas merely because an index is old.

## 16. Rollout procedure for an ILM policy

A repeatable rollout process:

1. Define retention and search SLOs per data group.
2. Choose data stream or alias rollover.
3. Design index templates and mappings.
4. Create snapshot repositories/SLM policies if using snapshots.
5. Create the ILM policy with the minimum required phases/actions.
6. Apply the policy to the index template or index.
7. Create the data stream or first write index.
8. Write test data and verify rollover.
9. Check the Explain API after each phase.
10. Test snapshot restore, searchable snapshots, and deletion in staging.
11. Roll out to a small group of indices.
12. Monitor cluster health, allocation, ingest/search latency, and storage.
13. Adjust policies through versioned change review.
14. Maintain rollback and snapshot recovery procedures.

### 16.1. Do not edit production policies just to force phases to run immediately

To test phases, create a lab index or lab policy with short `min_age` and small test data. Do not reduce `min_age` broadly in production just to verify actions; doing so can trigger unexpected early force merges, shrinks, or deletions.

### 16.2. Deleting a policy intentionally

Before deleting a policy:
- List indices/data streams referencing it.
- Switch indices to another policy if needed.
- Confirm no templates still attach the old policy.
- Confirm no actions are currently executing.
- Do not delete a policy simply to stop a failing action; understand the lifecycle state first.

## 17. Java and Spring Data Elasticsearch integration

ILM is typically managed through administrative APIs or deployment automation. Java applications should not create/modify policies on every startup.

### 17.1. Separate lifecycle provisioning from business indexing

A clean architecture:

- Infrastructure provisioning creates snapshot repositories, ILM policies, and index templates.
- Applications write only to configured data streams or write aliases.
- Applications do not target backing indices directly.
- Monitoring jobs track lifecycles and alert when indices get stuck.
- Policy changes go through a versioned release process with rollback.

### 17.2. Writing documents to a data stream with Java API Client

Conceptual example with Java API Client:

~~~java
// PSEUDOCODE: generated builder depends on Elasticsearch Java API Client version.
IndexRequest<LogDocument> request = IndexRequest.of(i -> i
    .index("logs-app-prod")
    .document(logDocument)
);

IndexResponse response = elasticsearchClient.index(request);
~~~

Producers write to the data stream name. ILM manages backing indices behind the scenes. Applications do not need to know the current backing index is `.ds-logs-app-prod-...`.

### 17.3. Writing via write alias

~~~java
// PSEUDOCODE: generated builder depends on client version.
IndexRequest<OrderDocument> request = IndexRequest.of(i -> i
    .index("orders-write")
    .document(orderDocument)
);

IndexResponse response = elasticsearchClient.index(request);
~~~

Producers write through the alias. Rollover switches the write alias to the new index without requiring changes to caller code.

### 17.4. Spring Data Elasticsearch

Spring Data Elasticsearch provides repositories and `ElasticsearchOperations` to store/search documents. With ILM:
- Mappings and index templates can be pre-provisioned via administrative APIs.
- Repositories should point to stable data stream or alias names appropriate for your version and mappings.
- Do not hard-code backing indices like `.ds-*` or `orders-000001` in entities/services.
- If policy management is needed, use the Java API Client or separate deployment tooling.
- Verify data stream and alias support in your Spring Data version.

Service pseudocode:

~~~java
@Service
public class LogIngestionService {
    private final ElasticsearchOperations operations;

    public LogIngestionService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public void ingest(LogDocument document) {
        // The index name is configured as a stable data stream/alias.
        operations.save(document, IndexCoordinates.of("logs-app-prod"));
    }
}
~~~

This snippet illustrates the idea; verify mappings, `IndexCoordinates`, and how Spring Data generates requests for your exact dependency version.

### 17.5. Do not let business applications choose lifecycle policies dynamically

Policies are operational configurations affecting multiple indices and capable of deleting data. Do not accept policy names, phases, `min_age`, or backing index names from end users. Lifecycle changes must pass through reviewed deployment/operations workflows with dedicated privileges.

## 18. Hands-on lab: lifecycle from hot to delete

**Environment:** Elasticsearch development/staging with ILM and appropriate data tiers. If the lab uses searchable snapshots, a snapshot repository must be pre-registered with read/write access.

### Step 1 — Create a short lab policy

To test rollover, you can use small thresholds in a lab index:

~~~http
PUT _ilm/policy/lifecycle-lab-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "1gb",
            "max_age": "1d"
          }
        }
      },
      "delete": {
        "min_age": "3d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

In a small lab environment, you can use `min_docs`/appropriate conditions to observe rollover. You do not need to wait for real data to reach 1 GB if only testing the API.

### Step 2 — Create template and data stream

~~~http
PUT _index_template/lifecycle-lab-template
{
  "index_patterns": [
    "lifecycle-lab-*"
  ],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "lifecycle-lab-policy"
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
~~~

~~~http
PUT _data_stream/lifecycle-lab-events
~~~

### Step 3 — Ingest data

~~~http
POST lifecycle-lab-events/_doc
{
  "@timestamp": "2026-11-29T08:00:00Z",
  "message": "Lifecycle lab event one"
}
~~~

Write additional documents to check the index and mappings.

### Step 4 — Check ILM

~~~http
GET lifecycle-lab-events/_ilm/explain
GET _ilm/status
GET _data_stream/lifecycle-lab-events
~~~

Observe policy name, phase, action, and backing index.

### Step 5 — Try alias rollover separately

If practicing alias-based rollover, create a separate lab policy/alias as in Section 8. Do not share production aliases or indices.

### Step 6 — Observe phases

With a full policy, monitor:
- Hot: write index receives documents and rolls over upon hitting thresholds.
- Warm: old index becomes read-only, shrinks/force merges if configured.
- Cold: fully mounted searchable snapshot or regular index moved to cold.
- Frozen: partial searchable snapshot.
- Delete: index deleted upon reaching age.

Do not wait months just to finish a lab. Use a lab policy with short `min_age` and appropriate test tiers/repositories; never edit production retention policies.

### Step 7 — Clean up the lab

~~~http
DELETE _data_stream/lifecycle-lab-events
DELETE _index_template/lifecycle-lab-template
DELETE _ilm/policy/lifecycle-lab-policy
~~~

Delete only resources you created in the lab after confirming no data needs to be kept.

## 19. Production readiness checklist

- [ ] Retention defined from business/compliance requirements.
- [ ] Chosen data stream or alias rollover.
- [ ] Policy attached via proper template or index setting.
- [ ] Rollover alias has a valid write index if using aliases.
- [ ] Rollover uses appropriate shard size thresholds.
- [ ] `max_age` used as a backstop if needed.
- [ ] `min_age` understood relative to rollover time for rolled-over indices.
- [ ] Phase `min_age` values ascend in valid order.
- [ ] Actions in each phase are supported on the cluster version.
- [ ] Data tier node roles and capacity are ready.
- [ ] Shrink target is valid for the source shard count.
- [ ] Force merge runs only on stable indices with sufficient capacity.
- [ ] Searchable snapshot repository registered and tested.
- [ ] Frozen tier has appropriate nodes and cache.
- [ ] Snapshot/SLM policy designed separately.
- [ ] Delete action and `delete_searchable_snapshot` behavior understood.
- [ ] Explain API and retry procedures verified.
- [ ] Pre-existing indices and policy updates tested in staging.
- [ ] Storage, recovery, search latency, and allocation measured.
- [ ] Applications write via stable data streams/aliases.
- [ ] Owner, alerting, rollback, and restore tests established.

## 20. Self-check questions

1. How do an ILM policy, phase, and action differ?
2. Why is ILM not a cron job executing at an exact wall-clock instant?
3. Which actions typically belong in the hot phase?
4. Which workloads fit the warm phase?
5. Can the cold tier store regular indices or searchable snapshots?
6. Does the frozen tier use partially mounted or fully mounted searchable snapshots?
7. How do data tiers differ from ILM phases?
8. When should you use a data stream instead of alias rollover?
9. Why does alias rollover require `is_write_index`?
10. How do the goals of `max_primary_shard_size` and `max_age` differ?
11. Why is rollover on empty indices typically skipped?
12. From what point is `min_age` calculated for a rolled-over index?
13. What can happen when attaching a policy to an old existing index?
14. Why must a shrink target shard count be compatible with the source?
15. How can force merge cause resource pressure?
16. How does the `migrate` action relate to tier preference?
17. What infrastructure components does the searchable snapshot action require?
18. How do ILM and SLM differ?
19. What states does the Explain API help diagnose?
20. Why should applications avoid writing directly to backing indices?
21. When should you use Data Stream Lifecycle instead of ILM?
22. How do you keep a snapshot after a searchable snapshot index is deleted?

### Case study exercise

An observability system ingests 300 GB of logs per day with 8 primary shards per backing index. Logs require fast search for 7 days, slower search for the next 30 days, and then only need to be kept for rare investigations. Total retention is 365 days. The organization has hot, warm, cold, and frozen nodes along with a snapshot repository.

Design:

1. Data stream and index template attaching an ILM policy.
2. Rollover by `max_primary_shard_size` and `max_age`.
3. Hot phase priority and write behavior.
4. Warm phase read-only, shrink, and force merge.
5. Cold phase regular index or fully mounted searchable snapshot.
6. Frozen phase partial searchable snapshot.
7. Delete phase after 365 days.
8. SLM snapshot policy and restore requirements.
9. `min_age` timeline measured from rollover.
10. Explain API, alerting, and retry handling when migrate/searchable snapshot fails.
11. Estimates for local storage, snapshot storage, replicas, and cache.
12. Verification that producers write through the data stream without depending on backing indices.

Explain why the policy must balance search latency, storage cost, availability, and data recoverability.

## 21. References

- [Index lifecycle management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management) — ILM overview and attaching policies to indices/data streams.
- [Index lifecycle phases and actions](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/index-lifecycle) — phases, actions, and transition conditions.
- [Rollover](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/rollover) — rollover conditions and how they work with ILM.
- [Data tiers](https://www.elastic.co/docs/manage-data/lifecycle/data-tiers) — hot, warm, cold, frozen, and content tiers.
- [Searchable snapshot action](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-searchable-snapshot) — fully/partially mounted searchable snapshots.
- [Force merge action](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-forcemerge) — force merge and performance impact.
- [Create or update lifecycle policy API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ilm-put-lifecycle) — creating and updating policies.
- [Explain lifecycle API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-ilm-explain-lifecycle) — viewing an index's ILM state.
- [Manage time series data streams with ILM](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/tutorial-time-series-with-data-streams) — data stream example combined with ILM.
- [Data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream) — lifecycle for data streams and supported deployments.

**Completion criteria:** Learners can design an ILM policy covering hot, warm, cold, frozen, and delete phases; configure rollover for data streams or aliases; calculate `min_age` accurately from rollover time; select shrink, force merge, data tiers, and searchable snapshots according to workload; distinguish ILM from SLM/Data Stream Lifecycle; monitor and troubleshoot errors using the Explain API; and implement Java/Spring producers writing through stable data streams or aliases with controlled retention, snapshots, and rollback.
