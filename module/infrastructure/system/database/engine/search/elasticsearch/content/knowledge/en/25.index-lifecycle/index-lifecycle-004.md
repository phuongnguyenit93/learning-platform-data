# Data Tiers, Tier Preference, and Data Allocation by Access Pattern in Elasticsearch

A logging system may receive continuous writes during the first few days, then need only occasional lookups, and eventually be retained to satisfy retention compliance. If every shard resides on the same machine class, the system pays for high-performance storage even for rarely accessed data. Elasticsearch solves this problem with **data tiers**: grouping nodes by storage and access characteristics, then routing shards to the appropriate tier.

Common tiers include **hot**, **warm**, **cold**, and **frozen** for time-series data, and **content** for non-time-series data. The index setting **`index.routing.allocation.include._tier_preference`** specifies the ordered list of tiers a shard should use. Index Lifecycle Management (ILM) can update this preference automatically as an index moves through lifecycle phases.

This lesson belongs to the **Index Lifecycle** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers document indexing, full-text search, and analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—as well as shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. This lesson focuses on placing data by access frequency, choosing tiers, routing shards, and combining data tiers with ILM.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the purpose of data tiers and the role of each tier.
2. Distinguish between `data_hot`, `data_warm`, `data_cold`, `data_frozen`, and `data_content`.
3. Declare node roles to place nodes into the proper tier.
4. Read and configure `_tier_preference`.
5. Understand tier priority ordering and fallback behavior.
6. Distinguish tier preference from custom allocation filters.
7. Explain how ILM transitions indices across tiers by phase.
8. Understand how searchable snapshots support cold and frozen tiers.
9. Monitor shard allocation and diagnose unassigned shards.
10. Design tiers according to access patterns, capacity, availability, and cost.

## 2. What problem do data tiers solve?

A cluster can store multiple datasets with very different requirements:

- Fresh logs require continuous writes and frequent dashboard queries.
- Last month's logs are mostly read, with rare updates.
- Older logs are only opened during incident investigations.
- Historical data must be kept long-term, where longer access times are acceptable.
- Product profiles or catalog data do not follow a log-like hot-to-cold lifecycle.

If all data uses high-performance SSD nodes, costs rise. If all data uses slow storage, hot ingestion and queries suffer. Data tiers allow grouping nodes and placing shards on the group suited to the workload.

Data tiers organize **where shards are stored**. They do not change query syntax, analyzers, or document contents. When a shard moves to another tier, applications still query data through the index, alias, or data stream as before.

## 3. Types of data tiers

| Tier | Role | Access pattern | Typical infrastructure characteristics |
|---|---|---|---|
| Hot | Newest data, actively ingested and frequently read | Heavy read/write | Fast CPU, RAM, and storage; optimized for I/O |
| Warm | Stabilized data, mostly read | More reads than writes | Higher-capacity storage, lower performance than hot |
| Cold | Infrequently accessed data, still searchable when needed | Infrequent reads | Can use searchable snapshots and shared storage |
| Frozen | Historical data very rarely accessed | Rare reads, higher latency acceptable | Fully mounted searchable snapshots, leveraging shared storage and cache |
| Content | Non-time-series data | Application-dependent | General-purpose tier for content indices like catalogs or profiles |

Tiers are not five mandatory retention levels. One system may only use hot and warm; another may use hot, warm, cold, and frozen. The content tier typically serves non-time-series indices and does not necessarily transition through phases by data age.

### 3.1. Hot tier

The hot tier receives new data and usually handles high ingest, update, and search workloads. It typically requires storage with strong IOPS and throughput.

Examples:

- Logs from the last 1–7 days.
- Metrics actively monitored on dashboards.
- High-write event streams.

The hot tier needs sufficient capacity for primary shards, replicas, rollover, and data growth. If the hot tier fills up, new or migrating shards may fail to allocate due to disk watermarks or lack of eligible nodes.

### 3.2. Warm tier

The warm tier stores data that changes infrequently. For time-series indices, ILM typically marks indices read-only before moving them to the warm tier. You can consider force merge or shrink when suited to the workload.

Examples:

- Logs aged 7 to 30 days.
- Last month's metrics.
- Investigation data still requiring moderately fast queries.

The warm tier typically uses higher-capacity, less expensive storage than the hot tier. Moving shards must account for replica count, shard size, and query serving capacity.

### 3.3. Cold tier

The cold tier is for infrequently accessed data that still needs searchability. Searchable snapshots can be used to store data on a shared repository while maintaining local caches on nodes.

In the cold phase, searchable snapshots are typically mounted in partially mounted mode. This reduces the amount of data kept on local storage, though latency can rise when reading segments not yet cached.

If not using searchable snapshots, size cold nodes and storage for capacity, durability, and performance; verify support for your running version and license.

### 3.4. Frozen tier

The frozen tier is for historical data very rarely accessed. It uses fully mounted searchable snapshots: primary data is read from the snapshot repository while nodes use cache to serve queries.

The frozen tier suits rare investigative or compliance queries. Queries can be slower than hot/warm because cache does not hold every segment and data must be fetched from shared storage.

Searchable snapshots and related features depend on Elasticsearch version, repository setup, and license. Verify deployment prerequisites before building lifecycle policies around them.

### 3.5. Content tier

The content tier is for non-time-series data, such as:

- Product catalogs.
- Customer profiles.
- Articles and editorial content.
- Reference data and business metadata.

The content tier typically serves long-lived indices with relatively steady search workloads. If content data has differing lifecycles, use multiple indices/templates or dedicated allocation policies rather than assuming every index passes through hot, warm, cold, and frozen.

## 4. Node roles define tiers

Elasticsearch determines which tier a node belongs to via node roles. Roles are configured in `elasticsearch.yml` or the corresponding node configuration.

Example dedicated hot node:

~~~yaml
node.roles: [ data_hot ]
~~~

Dedicated warm node:

~~~yaml
node.roles: [ data_warm ]
~~~

Dedicated cold node:

~~~yaml
node.roles: [ data_cold ]
~~~

Dedicated frozen node:

~~~yaml
node.roles: [ data_frozen ]
~~~

Content node:

~~~yaml
node.roles: [ data_content ]
~~~

A single node can hold multiple roles if cluster design requires it, though production environments commonly separate dedicated master nodes from data nodes to reduce resource contention. Example dedicated master node:

~~~yaml
node.roles: [ master ]
~~~

When changing node roles, follow proper configuration and node restart procedures. Do not alter roles across the entire cluster at once if doing so risks losing master quorum or leaving a tier without nodes to serve shards.

### 4.1. Checking node roles

~~~http
GET /_nodes?filter_path=nodes.*.name,nodes.*.roles
~~~

The response lists node names and role arrays. Verify the cluster has nodes in the tier an index requires before changing tier preferences.

### 4.2. A tier must have appropriate resources

If an index requires `data_warm` but the cluster has no `data_warm` nodes, shards cannot be allocated to the desired tier. With a preference that includes fallbacks, Elasticsearch can use the next tier in the list when the preferred tier is unavailable.

Do not create policies that transition data to cold/frozen before preparing the corresponding nodes or searchable snapshot repository.

## 5. Tier preference (_tier_preference)

Tier preference is an index setting whose full name is:

**`index.routing.allocation.include._tier_preference`**

Its value is a comma-separated list of tiers in priority order. Elasticsearch prefers the first tier; subsequent tiers act as ordered fallbacks when earlier tiers are unavailable.

In standard tier configurations, time-series indices typically default to the hot tier, while content indices default to the content tier. Inspect actual settings and index templates because specific templates or policies may set different values.

Common values:

| Value | Meaning |
|---|---|
| `data_hot` | Prefer hot tier |
| `data_warm,data_hot` | Prefer warm, fall back to hot |
| `data_cold,data_warm,data_hot` | Prefer cold, then warm, finally hot |
| `data_frozen` | Require frozen tier |
| `data_content` | Place content index on content tier |

Tier preference is not a retention policy. It does not delete data, decide when to roll over, or create snapshots. It only guides allocation on where shards should be placed.

### 5.1. Viewing current tier preference

~~~http
GET /logs-000001/_settings?flat_settings=true&include_defaults=true
~~~

Look for `index.routing.allocation.include._tier_preference`. For data streams and time-series indices, ILM can manage this value according to lifecycle phase.

### 5.2. Manually configuring tier preference

Example moving an index to warm while allowing fallback to hot:

~~~http
PUT /logs-000001/_settings
{
  "index.routing.allocation.include._tier_preference": "data_warm,data_hot"
}
~~~

Elasticsearch relocates shards according to the new preference when allocation permits. Movement is not necessarily instantaneous; it depends on eligible nodes, disk watermarks, replicas, shard recovery, and other allocation deciders.

### 5.3. Fallback does not guarantee every shard allocates

Tier preference does not override other allocation constraints. A shard can still remain unassigned if:

- No nodes exist in the listed tiers.
- Disk watermarks block allocation.
- Allocation awareness or other filters disallow the node.
- There are not enough distinct nodes to place replicas.
- Shard recovery or cluster state has issues.

If a shard does not move, use allocation explain to identify which decider rejected it. Do not draw conclusions solely from `_tier_preference`.

### 5.4. Caution with ILM-managed indices

ILM updates tier preference automatically as indices move through warm, cold, or frozen phases. Avoid manually editing `_tier_preference` on ILM-managed indices because the next lifecycle execution may overwrite it according to policy.

If allocation behavior must change, modify the ILM policy or node/tier configuration instead of maintaining two conflicting control sources.

## 6. Tier preference and custom allocation filters

Tier preference relies on standard node roles. Elasticsearch also supports allocation filtering based on node attributes using `include`, `require`, or `exclude` conditions.

Example node attribute configuration:

~~~yaml
node.attr.storage_class: fast
~~~

Another node may declare:

~~~yaml
node.attr.storage_class: capacity
~~~

You can then require an index to allocate only onto nodes with `storage_class` set to `fast`:

~~~http
PUT /orders/_settings
{
  "index.routing.allocation.require.storage_class": "fast"
}
~~~

Filters help when partitioning by rack, zone, hardware class, or specific operational constraints. However, `require` filters can narrow the eligible node set until no valid nodes remain.

### 6.1. Comparing the two mechanisms

| Mechanism | Controls by | Example |
|---|---|---|
| `_tier_preference` | Node data tier role | `data_warm,data_hot` |
| `require`/`include`/`exclude` | Node attributes and allocation rules | `storage_class=fast` |
| Allocation awareness | Node location/topology | `zone`, `rack` |

Allocation conditions apply simultaneously. An index might request the warm tier while also requiring an attribute present only on hot nodes; in that case, no node satisfies both conditions and shards fail to allocate as intended.

### 6.2. When to use custom allocation filters?

Prefer data tiers for hot/warm/cold/frozen/content tiering. Use custom attributes when additional constraints are needed, such as:

- Spreading replicas across availability zones.
- Directing specific indices to nodes with specialized hardware.
- Isolating workloads by tenant or application group.
- Enforcing rack/region placement rules.

Do not use custom attributes to manually re-implement data tiers when standard node roles already meet your needs.

## 7. Combining data tiers with Index Lifecycle Management

Data tiers determine where shards can be placed. ILM determines **when** an index transitions phases and which actions run in each phase.

For time-series indices, ILM typically uses:

- Hot phase: ingest and rollover.
- Warm phase: read-only, force merge or shrink when appropriate; move to the warm tier.
- Cold phase: reduce storage costs and optionally create a searchable snapshot.
- Frozen phase: use fully mounted searchable snapshots for very rarely accessed data.
- Delete phase: delete the index upon retention expiry.

In warm/cold/frozen phases, ILM can automatically run the `migrate` action to update `_tier_preference` to match the phase's tier. You do not need custom scripts to move shards after every rollover.

### 7.1. Creating an illustrative ILM policy

Example policy for logs:

~~~http
PUT /_ilm/policy/app-logs-lifecycle
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "30d"
          }
        }
      },
      "warm": {
        "min_age": "30d",
        "actions": {
          "readonly": {},
          "forcemerge": {
            "max_num_segments": 1
          }
        }
      },
      "cold": {
        "min_age": "90d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "my_repository"
          }
        }
      },
      "frozen": {
        "min_age": "180d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "my_repository"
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

This example policy assumes the cluster has registered the `my_repository` snapshot repository and is licensed for searchable snapshots. The cold phase creates a partially mounted searchable snapshot; the frozen phase uses a fully mounted snapshot. If your environment does not use searchable snapshots, design cold/frozen lifecycles according to your licensed and configured features.

`min_age` for phases after rollover is measured from the index's rollover timestamp. Validate the policy and lifecycle explain on an actual cluster before selecting business retention deadlines.

### 7.2. Attaching the policy to a data stream via an index template

Example template for the `app-logs-prod` data stream:

~~~http
PUT /_index_template/app-logs-template
{
  "index_patterns": [
    "app-logs-*"
  ],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "app-logs-lifecycle"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "service.name": {
          "type": "keyword"
        },
        "message": {
          "type": "text"
        }
      }
    }
  }
}
~~~

Once the template is created, write an event to the data stream:

~~~http
POST /app-logs-prod/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "service": {
    "name": "checkout"
  },
  "message": "Payment request accepted"
}
~~~

The data stream creates backing indices, and ILM manages their lifecycle according to the template's attached policy. Applications write to the data stream name without choosing backing indices or tiers per event.

### 7.3. Coordination between ILM and tier preference

When an index transitions phases, ILM executes phase actions and the `migrate` action to set the corresponding tier preference. Example:

| Phase | Target tier | Goal |
|---|---|---|
| Hot | `data_hot` | Frequent ingest and queries |
| Warm | `data_warm`, optional fallback `data_hot` | Stable data, mostly reads |
| Cold | `data_cold`, optional fallback per policy | Infrequently accessed storage |
| Frozen | `data_frozen` | Very rarely accessed historical storage |

The actual `_tier_preference` value is managed by ILM and the cluster version. Check index settings after a phase transition to confirm rather than assuming the policy moved shards instantaneously.

### 7.4. Viewing ILM status

~~~http
GET /app-logs-prod/_ilm/explain
~~~

The response shows the lifecycle policy, phase, current action/step, and transition timestamps. If an index is waiting, inspect the step and error info before editing the policy.

## 8. Searchable snapshots in cold and frozen tiers

Searchable snapshots allow searching directly against snapshot data without keeping full shard copies on node local storage like regular indices.

### 8.1. Partially mounted snapshots

The cold phase commonly uses partially mounted searchable snapshots. Elasticsearch uses local cache to retain frequently accessed portions, while uncached segments are fetched from the snapshot repository.

This reduces local disk requirements, though latency can fluctuate depending on cache hit rate, repository speed, and query patterns.

### 8.2. Fully mounted snapshots

The frozen phase uses fully mounted searchable snapshots. Data is primarily read from the repository with local caching; frozen nodes are designed for this workload.

Do not route interactive query workloads with very tight SLAs onto the frozen tier without benchmarking with realistic data sizes and cache footprints.

### 8.3. Snapshot repository prerequisites

Before a policy uses `searchable_snapshot`:

1. Register a cluster-supported snapshot repository.
2. Verify all nodes needing repository access have valid configuration and permissions.
3. Test snapshot/restore.
4. Confirm license and searchable snapshot feature support.
5. Estimate repository capacity, network bandwidth, and cache sizing.

The snapshot repository must be managed as durable storage infrastructure. Never delete snapshots or unregister repositories actively used by mounted searchable snapshot indices.

## 9. Allocating shards by access requirements

When designing tiers, start from workload and service requirements rather than data age alone.

| Requirement | Suggested tier | What to verify |
|---|---|---|
| Continuous ingest, real-time dashboards | Hot | IOPS, CPU, RAM, shard size |
| Reports over recent weeks | Warm | Search latency, read-only, replicas |
| Investigating data from months ago | Cold | Snapshot repository, cache, latency |
| Rare historical lookups, long retention | Frozen | Shared storage, cache, license |
| Non-time-series catalogs and profiles | Content | Search workload and capacity |

### 9.1. Capacity and shard size

Do not calculate total index size alone. Review:

- Primary shard and replica counts.
- Individual shard size.
- Data growth rate.
- Free space needed for recovery and merges.
- Disk watermarks.
- Shard movement time across nodes.

Too many small shards increase cluster overhead. Oversized shards slow recovery, relocation, and force merges. Choose shard sizes based on benchmarks and operational guidelines suited to your workload.

### 9.2. Replicas and availability

Replicas improve fault tolerance and can scale read capacity, but increase disk usage and shard movement costs. Tier preference applies to both primary and replica allocation; enough eligible nodes are required to satisfy allocation awareness rules.

Do not drop replicas just to force shards onto a tier if doing so violates application availability requirements.

### 9.3. Availability zones and allocation awareness

If a cluster spans multiple zones, configure awareness so Elasticsearch spreads shards across topology. For example, nodes with a `zone` attribute:

~~~yaml
node.attr.zone: zone-a
~~~

Cluster setting:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
~~~

Allocation awareness and tier preference address two orthogonal dimensions: tiers select node groups by workload/storage, while awareness distributes copies across locations for fault tolerance.

## 10. Monitoring nodes, tiers, and shard allocation

Do not change tier preferences without knowing where shards currently live and which nodes are eligible.

### 10.1. View nodes and roles

~~~http
GET /_cat/nodes?v&h=name,node.role,heap.percent,disk.used_percent
~~~

Verify node roles and resource health.

### 10.2. View allocation capacity

~~~http
GET /_cat/allocation?v
~~~

The response shows shard counts and disk usage per node. Use it to spot tiers approaching capacity or uneven shard distribution.

### 10.3. View shards of an index

~~~http
GET /_cat/shards/logs-000001?v
~~~

Verify primary/replica status, shard state, and host nodes.

### 10.4. Explain why a shard is unassigned

~~~http
GET /_cluster/allocation/explain
{
  "index": "logs-000001",
  "shard": 0,
  "primary": true
}
~~~

Allocation explain lists deciders and why nodes were accepted or rejected. Inspect `node_allocation_decisions`, `deciders`, and shard-level details to find blocking conditions.

### 10.5. View tier preference

~~~http
GET /logs-000001/_settings?flat_settings=true&include_defaults=true
~~~

Compare `_tier_preference` against actual node roles. If the index is ILM-managed, also check ILM explain to understand its current phase.

## 11. Diagnosing allocation issues

### 11.1. Target tier has no nodes

Symptom: shards cannot transition to the preferred tier.

Check:

- Are node roles configured properly?
- Have the nodes joined the cluster?
- Are any nodes in that tier still healthy?
- Does the tier preference include fallbacks?

If the tier has no nodes and the preference lacks an eligible fallback tier, shards can become unassigned.

### 11.2. Disk watermarks block allocation

Nodes in the tier may exist, yet their disks exceed allowed watermarks. Check:

~~~http
GET /_cat/allocation?v
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Do not lower watermarks merely to cram shards onto full nodes. Free up space, expand the tier, or adjust retention/rollover according to operational procedures.

### 11.3. Custom filters conflict with tier

If an index specifies `require.storage_class=fast` while warm tier nodes carry `storage_class=capacity`, shards cannot satisfy both constraints simultaneously.

Read allocation explain to identify the blocking `filter` or `data_tier` decider. Fix filters to match actual goals or standardize node attributes appropriately.

### 11.4. Insufficient nodes for replicas

If an index has a primary and replica but the tier has only one eligible node, the replica cannot sit on the same node as its primary. Add nodes, reduce replicas only if the risk is acceptable, or adjust awareness rules properly.

### 11.5. ILM is waiting

If ILM does not move an index:

~~~http
GET /logs-*/_ilm/explain
~~~

Inspect `phase/action/step`, recent errors, rollover conditions, and allocation status. Do not manually override `_tier_preference` to mask policy errors; fix the underlying cause in ILM or infrastructure.

## 12. Tier preference is not search preference

Two similarly named concepts serve completely different purposes:

| Concept | Scope | Purpose |
|---|---|---|
| `_tier_preference` | Index allocation setting | Selects tiers for placing shards |
| Search preference | Search API parameter | Controls which shard copies/routes are preferred for a search request |

For example, passing `preference=_local` to the Search API does not move shards to hot or warm. It only affects shard copy selection for that query.

Similarly, `routing` in the Search API narrows shards by routing key; it does not replace tier preference.

## 13. Performance and cost during tier transitions

Moving shards between tiers has operational costs:

- Shard recovery reads and transfers data across nodes.
- Disk I/O and network utilization can spike.
- Caches on target nodes take time to warm up.
- Search latency may shift after relocation.
- Snapshot/restore traffic can consume repository bandwidth.

Schedule rollovers and migrations in line with ingest loads. Avoid moving too many shards simultaneously if the cluster lacks sufficient network or disk throughput.

### 13.1. Optimizing the hot tier

- Keep primary shards reasonably sized.
- Monitor ingest rate and indexing pressure.
- Leave headroom for rollover and relocation.
- Avoid force merging while an index still receives continuous writes.

### 13.2. Optimizing the warm tier

- Set indices read-only before running post-ingest optimizations.
- Force merge when segment/merge savings justify the cost for the workload.
- Consider shrink if the current shard count is excessive and shrink requirements are met.
- Keep enough replicas and nodes for availability needs.

### 13.3. Optimizing cold/frozen

- Measure latency against the actual repository.
- Monitor cache hit/miss ratios and network throughput.
- Configure query timeouts suited to the workload type.
- Do not use frozen for dashboards requiring fast responses.
- Ensure the snapshot repository meets durability and recovery requirements.

## 14. Designing policies by data group

Not every index should share the same ILM policy. Group datasets by purpose:

| Data group | Example lifecycle | Suggested policy |
|---|---|---|
| Application logs | Fast writes, heavy reads for a few days, long history | Hot → warm → cold/frozen → delete |
| Metrics | Steady writes, time-based queries, downsample-eligible | Hot → warm/cold, retention as required |
| Audit events | Compliance retention, irregular access | Hot → warm/cold, snapshots and strict retention |
| Product catalog | Frequent updates, continuous search | Content tier, updated via index/template |
| Reference data | Rarely changed, heavily read | Content tier or SLA-appropriate tier |

For audit/compliance data, retention durations and recovery guarantees must follow organizational requirements. Never delete an index simply because it reached a delete phase if retention obligations prohibit deletion.

## 15. Java API Client and Spring Data Elasticsearch integration

Applications ingesting time-series data typically write to a data stream or write alias. Applications do not select backing indices or tiers per write; ILM handles rollover and allocation.

Example writing an event to a data stream using the Java API Client:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.CreateResponse;
import java.io.IOException;
import java.util.Map;

public class LogIngestService {
    private final ElasticsearchClient client;

    public LogIngestService(ElasticsearchClient client) {
        this.client = client;
    }

    public CreateResponse writeEvent(Map<String, Object> event)
            throws IOException {
        return client.create(request -> request
                .index("app-logs-prod")
                .document(event));
    }
}
~~~

Requests write to the data stream name. The index template attaches the ILM policy; backing indices roll over and move across tiers according to lifecycle rules.

With Spring Data Elasticsearch, repositories or `ElasticsearchOperations` can write documents to a data stream/alias configured with matching mappings. Node roles, tier preferences, and ILM policies are cluster/index configurations, so manage them via deployment configuration or Elasticsearch APIs rather than embedding them inside entity models.

### 15.1. When applications create indices manually

If an application manages indices outside a data stream, tier preference settings should be managed centrally and coordinated with ILM. Avoid letting individual services override `_tier_preference` with ad-hoc logic, which can conflict with lifecycle policies and produce unpredictable allocation.

## 16. Data tier implementation workflow

A safe deployment workflow:

1. Classify indices by workload: time-series, content, audit, or reference.
2. Determine ingest rates, read patterns, latency SLAs, and retention.
3. Choose tiers and design node roles.
4. Prepare storage, networking, replicas, and allocation awareness.
5. Confirm default tier preferences or custom configurations.
6. Create tailored ILM policies for time-series groups.
7. Attach policies via index templates/data streams.
8. Test rollover and migration with sample data.
9. Monitor shard allocation, disk watermarks, and ILM explain.
10. Benchmark search latency after tier transitions.
11. Test snapshot/restore if using searchable snapshots.
12. Finalize alerting and rollback procedures.

## 17. Hands-on exercises

### Exercise 1 — Identify node roles

Create or inspect nodes having `data_hot`, `data_warm`, and `data_content` roles. Call the Nodes API to inspect roles.

**Expected outcome:** understand that node roles determine which tier a node joins.

### Exercise 2 — Manual tier preference

Create a test index and set `_tier_preference` to `data_warm,data_hot`. Observe shard allocation before and after.

**Expected outcome:** understand priority ordering and fallback behavior.

### Exercise 3 — Test a tier without nodes

In a lab cluster, set preference to a tier with no nodes and inspect allocation explain. Restore the preference afterward.

**Expected outcome:** read the decider reasons explaining why shards are unassigned.

### Exercise 4 — Custom allocation filter

Assign a `storage_class` node attribute and apply `require.storage_class` to an index. Compare with `_tier_preference`.

**Expected outcome:** understand how two constraints combine and can conflict.

### Exercise 5 — Hot/warm ILM

Create a policy that rolls over in hot and transitions to warm after a short delay, then inspect ILM explain and tier preference.

**Expected outcome:** understand how ILM manages lifecycle and tier migration.

### Exercise 6 — Data stream

Create an index template with `data_stream` and a lifecycle policy. Write events through the data stream and inspect backing indices.

**Expected outcome:** applications write to the stream name while ILM manages backing indices.

### Exercise 7 — Searchable snapshots

In an environment with an eligible license and repository, test cold/frozen searchable snapshots. Measure latency and observe caching.

**Expected outcome:** understand trade-offs across local storage, shared storage, and query performance.

### Exercise 8 — Diagnose allocation

Create a condition preventing a shard from moving tiers, then use `_cluster/allocation/explain`, `_cat/allocation`, and ILM explain to identify the cause.

**Expected outcome:** diagnose using allocation deciders rather than tweaking settings blindly.

## 18. Self-check questions

1. What operational problem do data tiers solve?
2. Which workloads suit the hot tier?
3. In what state is data typically stored in the warm tier?
4. How does the cold tier differ from the frozen tier?
5. Which types of indices suit the content tier?
6. How do node roles determine tiers?
7. How do `data_hot` and `data_content` differ?
8. What index setting is `_tier_preference`?
9. In what order is a tier preference list evaluated?
10. Does fallback guarantee that a shard will always be allocated?
11. Why can custom allocation filters conflict with tier preference?
12. How does the ILM `migrate` action relate to `_tier_preference`?
13. When are searchable snapshots needed?
14. How do partially mounted and fully mounted snapshots differ?
15. Why can the frozen tier exhibit higher latency?
16. Do routing or search preferences alter tier allocation?
17. What does allocation explain help diagnose?
18. How can disk watermarks affect tier migrations?
19. Why must replicas and awareness be factored into tier design?
20. Should a Java application write to a data stream or directly to a backing index?

## 19. Key takeaway

Data tiers group nodes by workload and storage characteristics: **hot** for newest data with frequent writes/reads; **warm** for stabilized, mostly-read data; **cold** for infrequently accessed data; **frozen** for rarely accessed historical data via fully mounted searchable snapshots; and **content** for non-time-series data.

`_tier_preference` specifies the ordered tiers a shard prefers. Node roles supply capacity for each tier; allocation filters and awareness add attribute or topology constraints. ILM controls when phases transition and updates tier preference automatically. Design from access patterns, SLAs, retention, replicas, and capacity; monitor allocation explain, ILM explain, and query latency after every tier transition.
