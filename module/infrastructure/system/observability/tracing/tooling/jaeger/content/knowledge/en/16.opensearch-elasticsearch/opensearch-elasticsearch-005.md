# Time-Based Indices, Aliases, and Rollover Strategies

Jaeger stores traces in search backends such as Elasticsearch or OpenSearch using indices with mappings and partitioning tailored to trace queries. As data grows continuously, keeping every span in a single index causes it to bloat, makes shards unwieldy, and complicates retention. Splitting indices by time or using rollover bounds the size of each index, while aliases provide stable logical names so applications and operators do not have to change index names after every rotation.

Three concepts must work together:

- **Time-based index:** an index name tied to a date or time window, partitioning data and simplifying time-based retention.
- **Alias:** a logical name pointing to one or more physical indices; it can be used for reading, writing, or both depending on configuration.
- **Rollover:** creating the next index once the current index reaches an age, size, or document-count threshold, then shifting the write alias to the new index.

With Jaeger v2, verify which index naming, alias, and lifecycle mechanisms your storage extension and backend version support. Elasticsearch/OpenSearch can manage indices via ILM/ISM, yet you must not assume a Jaeger plugin automatically uses aliases or understands arbitrary index templates. The storage writer, query service, templates, and policies must agree on index names and how data is located.

## 1. Why Split Indices?

Traces are continuously generated data. A system may ingest thousands or millions of spans per minute. Writing forever into one index causes:

- Unbounded growth in document count and storage footprint.
- Ever-larger shards that strain heap, disk, and recovery.
- Difficulty deleting old data by retention without partitioning.
- Short time-range queries potentially touching large volumes of unrelated data.
- Mapping or settings changes affecting a much broader scope of data.

Splitting indices by time or rollover creates smaller operational units. Old indices can be deleted per retention, less-accessed indices moved to cheaper tiers, or subsets of data restored without impacting the entire trace store.

Do not create indices that are too small or rotated too frequently. Each index carries cluster state overhead, and each shard consumes heap, file descriptors, segment metadata, and background resources. The goal is balancing shard size, shard count, write throughput, queries, and retention.

## 2. Index Families in Jaeger Storage

Jaeger's Elasticsearch/OpenSearch storage may use separate data groups for spans, services, and dependencies depending on version and configuration. A common layout seen in Jaeger deployments is:

| Data group | Role |
|---|---|
| Span index | Stores spans and data needed to retrieve traces |
| Service index | Supports service lists and certain search queries |
| Dependency index | Stores service dependency data if a pipeline/job generates dependency data |

Actual index names may have custom prefixes, date suffixes, or different structures. Do not assume every Jaeger v2 deployment uses these exact example names or the same schema. Inspect the storage configuration, installed templates, actual indices, and release documentation before creating aliases or lifecycle policies.

Each data group has a different workload. Span indices usually have high write volume; service indices are typically smaller; dependency indices depend on how and how often dependency data is generated. Different retention policies may be needed per group. Do not attach one identical lifecycle policy solely because indices share a prefix.

## 3. Time-Based Indices

Time-based indices embed a timestamp into the index name. Illustrative example:

~~~text
jaeger-span-2026-12-06
jaeger-span-2026-12-07
jaeger-span-2026-12-08

jaeger-service-2026-12-06
jaeger-service-2026-12-07
jaeger-service-2026-12-08
~~~

Each index holds data belonging to one day or time window. When querying around Dec 8, the query service can narrow the scope to the relevant indices instead of scanning all history. Old indices can also be deleted or tiered by age.

### Choosing Time Granularity

| Index cadence | Suitable when | Considerations |
|---|---|---|
| Hourly | Very high ingest or granular retention/deletion needed | Creates more indices and shards |
| Daily | Steady workload needing simple retention management | Indices can grow too large under very high traffic |
| Weekly/monthly | Low volume, typically wide queries | Less flexible deletion of old data and indices may grow large |

Do not pick a cadence based solely on retention days. Estimate daily volume, primary shard count, shard size, query latency, and cluster overhead. A day with traffic spikes can produce a much larger index than an ordinary day.

### Event Time vs. Ingest Time

An important distinction is which timestamp selects the index:

- **Event time:** when the span occurred or started according to telemetry timestamps.
- **Ingest time:** when the backend receives and writes the span.

If indices are selected by event time, late-arriving spans may be written to a previous day's index. This happens with SDK queues, Collector batches, Kafka backlogs, or prolonged exporter retries. If the old index was already deleted per retention, late data might not be stored as expected.

If ingest time is used, late data lands in the active index, yet event-time searches still require the query service to know which indices to inspect. Do not alter the Jaeger storage plugin's timestamp rules on your own; check release behavior and test with late-arriving spans.

## 4. Aliases: Logical Names for Physical Indices

An alias is a name referencing one or more indices. Applications can use an alias instead of specific index names. As physical indices change, the alias is updated so it continues pointing to the appropriate dataset.

Two common roles exist:

- **Read alias:** points to multiple indices to query across the entire active retention window.
- **Write alias:** points to the single index receiving writes; that index is marked as the write index.

Example:

~~~text
jaeger-span-read
    |--------------------|--------------------|
    v                    v                    v
jaeger-span-000041   jaeger-span-000042   jaeger-span-000043
                                           ^
                                           |
jaeger-span-write -------------------------+
~~~

In the diagram, the read alias spans multiple indices; the write alias designates the current index. This is an illustrative layout. The Jaeger storage backend must be configured or supported to write through a write alias and search through a read alias. If the plugin generates daily index names natively, creating aliases on the backend will not make the plugin switch to them automatically.

### Write Index

When an alias points to multiple indices, the backend must know which index receives writes. In Elasticsearch, an alias can mark one index with `is_write_index: true`. If an alias covers multiple indices without a designated write index when required, writes can fail or lack an unambiguous target.

Never mark multiple indices as the write index under the same write alias simultaneously. After rollover, ensure the alias transitions to the new index in a consistent update. If the writer keeps writing to the old index while the query service searches via a different alias, new data will not appear in query results.

### Read Alias

A read alias can point to multiple physical indices. It gives query clients a stable name as new indices are created and old ones remain within retention. However, Jaeger Query does not necessarily use a single shared alias by default. The query service may construct an index list based on time ranges and storage configuration. Verify actual behavior instead of creating an alias and assuming Jaeger uses it.

## 5. How Rollover Differs from Daily Indices

Rollover creates a new index when the current index meets conditions such as:

- Reaching maximum age.
- Reaching a primary shard size or total index size threshold.
- Reaching a document count threshold.

Example index sequence:

~~~text
jaeger-span-000041  ->  jaeger-span-000042  ->  jaeger-span-000043
       write alias shifts on each rollover
~~~

Time-based indices rotate on calendar boundaries, such as daily. Rollover rotates when thresholds are met, so indices can roll over at any time. Rollover helps when traffic fluctuates sharply: low-traffic indices live longer, while high-traffic indices rotate early upon reaching size limits.

Rollover does not automatically delete old indices. Deletion, tiering, or retention must be handled by a lifecycle policy or separate retention workflow. Rollover without a delete policy causes index counts to grow endlessly.

## 6. Designing Rollover Thresholds

Thresholds should reflect shard size and workload rather than just total index size. Common criteria:

| Condition | Meaning | When to use |
|---|---|---|
| `max_age` | Maximum age of the index | Bounds how long data stays in the write index |
| `max_primary_shard_size` | Maximum size of a single primary shard | Prevents any primary shard from becoming too large |
| `max_size` | Total index size per backend semantics | Controls overall index storage footprint |
| `max_docs` | Document count | Useful when document sizes are relatively uniform |

Condition names and semantics differ between Elasticsearch ILM and OpenSearch ISM as well as backend versions. Consult release documentation before configuring.

If rollover happens too early:

- Index and shard counts climb rapidly.
- Cluster state grows larger.
- Searches must open more shards.
- Snapshots and lifecycle jobs must track more objects.

If rollover happens too late:

- Shards become large, slowing recovery.
- Merge/compaction consumes heavy resources.
- Query latency may climb.
- A single shard takes a long time to relocate or recover.

There is no universal GB threshold for every cluster. Benchmark with realistic span sizes, mappings, replicas, heap, disk, and queries. Alert before shards hit operational limits and monitor rollover duration.

## 7. Elasticsearch ILM: Rollover and Retention

Elasticsearch Index Lifecycle Management (ILM) can automatically move indices through phases, trigger rollover, and delete expired indices. With alias-based rollover, the write alias is declared in the index template and the initial index must be created with the write alias properly flagged.

Illustrative policy example:

~~~json
PUT _ilm/policy/jaeger-span-lifecycle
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
      },
      "delete": {
        "min_age": "14d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

This example demonstrates a policy that rolls over based on size or age and deletes data after a configured period. It is not a complete Jaeger configuration. `min_age` in subsequent phases is measured according to ILM lifecycle semantics; verify exact timing and phase transition behavior for your Elasticsearch version.

The index template must attach the policy and write alias:

~~~json
PUT _index_template/jaeger-span-template
{
  "index_patterns": ["jaeger-span-*"],
  "template": {
    "settings": {
      "index.lifecycle.name": "jaeger-span-lifecycle",
      "index.lifecycle.rollover_alias": "jaeger-span-write",
      "number_of_shards": 3,
      "number_of_replicas": 1
    },
    "aliases": {
      "jaeger-span-read": {}
    }
  },
  "priority": 200
}
~~~

When creating the bootstrap index, attach the write alias and designate the write index. Example:

~~~json
PUT jaeger-span-000001
{
  "aliases": {
    "jaeger-span-write": {
      "is_write_index": true
    },
    "jaeger-span-read": {}
  }
}
~~~

This is a general Elasticsearch index management example. Apply it only if the Jaeger storage writer and query path are configured compatibly with these aliases. If Jaeger manages daily index names itself or requires specific schemas/templates, use the Jaeger-supported mechanism and avoid creating out-of-band parallel indices.

## 8. OpenSearch ISM: Policies and Rollover

OpenSearch uses Index State Management (ISM) to transition indices across states and execute actions such as rollover, read-only, or delete. The concept resembles ILM, yet APIs, settings, and policy schemas differ.

An ISM policy typically contains:

- `hot` state: index is actively written and frequently queried.
- `rollover` action: creates the next index upon reaching thresholds.
- `warm` or `cold` states if the cluster has corresponding tiers.
- Transitions based on age or conditions.
- `delete` state: deletes the index when retention expires.

Illustrative policy structure example:

~~~json
PUT _plugins/_ism/policies/jaeger-span-policy
{
  "policy": {
    "description": "Rollover and expire Jaeger span indices",
    "default_state": "hot",
    "states": [
      {
        "name": "hot",
        "actions": [
          {
            "rollover": {
              "min_index_age": "1d",
              "min_size": "40gb"
            }
          }
        ],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "14d"
            }
          }
        ]
      },
      {
        "name": "delete",
        "actions": [
          {
            "delete": {}
          }
        ],
        "transitions": []
      }
    ]
  }
}
~~~

The policy above illustrates states and actions, not a verbatim configuration for every OpenSearch release. Rollover syntax, how policies attach to indices/templates, alias settings, and how `min_index_age` is evaluated must be verified against your ISM version. Some releases use plugin endpoints with different prefixes or schemas.

Do not use Elasticsearch's ILM API on OpenSearch or OpenSearch's ISM API on Elasticsearch. Although the lifecycle concepts align, implementations are not interchangeable. Choose the policy engine matching your running backend.

## 9. Templates and Mappings Must Be Managed Alongside Index Lifecycle

Index templates define settings, mappings, and aliases for new indices matching a pattern. For Jaeger, templates must match the schema for spans, tags, services, and fields expected by the query service.

When designing templates:

- Base them on templates/schemas supported by your Jaeger release.
- Set primary shards and replicas based on volume, node count, and availability targets.
- Configure lifecycle policies on the appropriate index patterns.
- Declare aliases if the storage plugin uses aliases.
- Prevent uncontrolled dynamic mapping growth from arbitrary tags.
- Verify field types for timestamps, durations, service names, and tags.
- Set template priorities to prevent unintended overrides by other templates.

If mappings conflict between old and new indices, queries across a read alias may fail or return inconsistent results. For instance, a field that used to be `keyword` becoming `object` in a new index triggers a mapping conflict. Do not modify Jaeger mappings by applying ad-hoc templates; compare schemas against the exact release and identify any indices created with wrong mappings.

## 10. Aliases, Rollover, and Jaeger v2 Must Agree

A system can involve three parties deciding index names:

1. Jaeger storage writer choosing the index or write alias to write spans.
2. Jaeger Query choosing indices or the read alias to search traces.
3. Elasticsearch ILM / OpenSearch ISM creating new indices, updating aliases, and deleting old indices.

If the three parties disagree, issues arise:

- Writer writes to an old alias/index after lifecycle moved the write alias.
- Query searches by date pattern while writer writes to non-dated rollover indices.
- Query uses a read alias that omits newly rolled-over indices.
- Lifecycle deletes an index that Query still includes in search targets.
- A new index is created without Jaeger mappings/templates.

Before enabling rollover, verify the storage extension supports aliases in the planned manner. Check write target names, read target names, index patterns, templates, policies, and how Query builds index lists. If the plugin does not support write aliases or rollover-managed indices, use the index lifecycle mechanism supported by Jaeger rather than forcing out-of-band rollover.

## 11. Safe Retention and Index Deletion

Retention governs how long data is kept. Rollover only creates new indices; lifecycle deletion removes old indices. Determine retention based on investigation needs, costs, compliance policies, and recoverability.

Example:

| Data group | Illustrative retention | Reason |
|---|---:|---|
| Span index | 7–14 days | Detailed data, grows rapidly |
| Service index | Per schema and search features | Must align with searchable span window |
| Dependency index | Per generation cadence and analysis needs | Used for topology within time windows |

These numbers are examples. Confirm the schema and how Jaeger uses each index group. If service/dependency data expires earlier than spans, the UI may miss services or topology; if auxiliary indices outlive spans, they may point to traces that no longer exist.

Before deleting indices:

1. Confirm the index belongs to the right environment and prefix.
2. Check age, document count, and retention policy.
3. Confirm the index is no longer the write index.
4. Check read aliases and query time ranges.
5. Verify backups/snapshots per policy.
6. Monitor lifecycle execution and deletion errors.

Do not manually delete an index actively used by the writer or query service. Deleting an index destroys data; ensure backups exist and follow organizational operational approval processes.

## 12. Rollover and Shard Sizing

An index usually has one or more primary shards plus replica shards. Undersized shards increase management overhead; oversized shards increase recovery time, relocation overhead, and heap/disk pressure. Appropriate sizing depends on backend version, hardware, document size, query patterns, and node counts.

When planning:

- Estimate bytes/span after mapping and compression.
- Estimate spans/day and peak ingest rate.
- Choose primary shard counts to balance writes and reads.
- Configure rollover by primary shard size if supported by the backend.
- Reserve headroom for replicas, merges/compaction, and recovery.
- Check total shards per node and across the cluster.

You cannot increase the primary shard count of an existing index simply by editing settings after creation. Changing shard counts usually requires reindexing or creating new indices with the updated schema. Updating shard counts in a template affects only subsequently created indices.

Rolling over on `max_primary_shard_size` helps bound individual primary shard size, though you should check how many primaries the index has and what conditions the policy engine evaluates. A large total index size does not automatically mean every primary shard grew evenly.

## 13. Querying Across Multiple Indices

Jaeger Query may search traces across multiple indices matching a time range. With time-based indices, the query service identifies relevant indices. With aliases, an alias can span multiple active indices within retention. If index patterns are too broad, the backend searches more shards and query latency climbs.

Query optimization practices:

- Choose time ranges narrow enough for the investigation.
- Filter by service and operation when known.
- Limit high-cardinality tags or queries on unindexed attributes.
- Keep mappings consistent across indices.
- Monitor shards queried and search thread pool queues.
- Avoid a read alias pointing to unbounded old indices.

If trace ID lookups are slow while service searches are fast, inspect the corresponding mappings and index paths. If service searches are slow, inspect auxiliary indices, tag dimensions, query ranges, and shard counts. Do not merely raise timeouts; inspect query profiles, shard sizes, and backend health.

## 14. Inspecting Rollover and Aliases

With Elasticsearch, check aliases and indices via management APIs such as:

~~~text
GET _cat/indices/jaeger-span-*?v
GET _cat/aliases/jaeger-span-*?v
GET jaeger-span-write/_settings
GET _ilm/explain/jaeger-span-000001
~~~

With OpenSearch, use the corresponding APIs:

~~~text
GET _cat/indices/jaeger-span-*?v
GET _cat/aliases/jaeger-span-*?v
GET _plugins/_ism/explain/jaeger-span-000001
~~~

Endpoints may require administrative privileges and differ by version. Use read-only GET commands first to inspect; execute rollover, policy updates, or deletions following runbooks.

After a rollover, verify:

1. The new index was created with the right template and mappings.
2. The write alias points strictly to the single new index with its write flag set.
3. The read alias includes both older indices within retention and the new index.
4. The lifecycle policy manages the new index.
5. The Jaeger writer writes new spans successfully.
6. Jaeger Query retrieves both newly written traces and older traces within retention.

## 15. Common Errors

| Symptom | Possible cause | Remediation |
|---|---|---|
| Write alias has no write index | Initial index lacked `is_write_index` or rollover failed | Inspect alias metadata and set/create write index properly |
| Rollover does not create a new index | Thresholds not reached, policy not attached, or wrong alias | Check ILM/ISM explain and policy execution |
| Jaeger writes to daily indices while policy waits on alias | Jaeger still uses date-based naming instead of write alias | Verify storage config and how the plugin picks indices |
| Newly written traces not found | Read alias/query index pattern omits new index | Check aliases and Query index selection |
| New index has different mapping | Template did not apply or wrong priority | Run template simulation and check mappings |
| Indices grow without bound | Missing delete phase/state or policy not managing indices | Check retention policy and lifecycle status |
| Too many shards | Rollover too early, too many shards/index, or tiny indices | Re-evaluate shard sizing and rollover intervals |
| Queries slow after many rollovers | Alias too broad or too many shards searched | Narrow time range, inspect alias, and check shard fan-out |
| Late-arriving data dropped | Event-time index already deleted or no longer writable | Check late spans, retention, and index selection |
| Index read-only after disk watermark | Backend applied read-only block due to disk threshold | Free/expand disk and clear block per runbook |

## 16. Step-by-Step Deployment Procedure

1. Identify whether the backend is Elasticsearch or OpenSearch and its exact version.
2. Identify the Jaeger v2 storage extension, schema, and index naming in use.
3. Check whether writer/query support aliases.
4. Select time-based indices or rollover aliases according to supported capabilities.
5. Create templates with proper Jaeger mappings, shards, replicas, and lifecycle settings.
6. Create ILM or ISM policies matching the backend.
7. Create the bootstrap index and aliases with the proper write index if using aliases.
8. Write test spans and look up traces via Jaeger Query.
9. Test rollover in staging using small thresholds.
10. Verify writer, read alias, templates, and policies after rollover.
11. Test retention/deletion with test data.
12. Roll out to production per index group, monitor errors, and keep a rollback plan.

Do not enable policies across all indices using a broad wildcard before verifying patterns. A mis-scoped policy can roll over or delete non-Jaeger data. Use dedicated prefixes per environment and data group.

## 17. Operational Checklist

Before taking time-based indices or rollover to production:

- Exact index names created by the Jaeger writer are verified.
- Whether Jaeger Query searches by pattern or alias is confirmed.
- Span, service, and dependency indices each have appropriate retention.
- Event time and ingest time behavior are understood, including late spans.
- Release-appropriate Jaeger templates are installed prior to index creation.
- Mappings are consistent across indices.
- Write alias has strictly one write index.
- Read alias includes all indices needed within retention.
- ILM is used only with Elasticsearch; ISM is used only with OpenSearch.
- Rollover thresholds are grounded in measured shard sizes and workloads.
- Delete phase/state has been tested on sample indices.
- Cluster has sufficient capacity for replicas, merges/compaction, and recovery.
- Dashboards track index count, shard count, rollover failures, and lifecycle status.
- Runbooks exist for wrong aliases, failed rollovers, mapping conflicts, disk watermarks, and late spans.

## 18. Conclusion

Time-based indices partition trace data into units aligned with time windows. Aliases provide stable logical names for reading or writing. Rollover creates new indices upon reaching age, size, or document-count thresholds; Elasticsearch ILM and OpenSearch ISM automate rollover, tier transitions, and retention-based deletion.

In Jaeger v2, these mechanisms work properly only when the storage writer, Query service, index templates, aliases, and lifecycle policies agree on index names and access paths. Verify the behavior of your exact Jaeger/backend release, test late-arriving traces, and verify both ingestion and queries after rollover. Disciplined index management keeps performance and retention predictable without breaking trace lookup in Jaeger.
