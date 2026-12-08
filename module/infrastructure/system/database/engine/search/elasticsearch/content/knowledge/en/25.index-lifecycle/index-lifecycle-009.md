# Searchable Snapshots and Usage Prerequisites

A searchable snapshot allows Elasticsearch to search snapshotted data without keeping entire shards as regular indices on local disk. Elasticsearch mounts an index from a snapshot repository, then serves queries using cached data on nodes or fetching additional needed portions from the repository.

This mechanism suits historical, infrequently queried, virtually read-only data. It lowers local disk usage by omitting replica shards in the default configuration; on the frozen tier, Elasticsearch caches only actively accessed data portions. In return, performance depends more heavily on the snapshot repository, cache hit rate, network, and query patterns.

**Critical prerequisite before designing:** Searchable snapshots require an Enterprise license in the current Elastic Stack. A supported, reliable snapshot repository is required; data inside the repository is the sole complete copy of a searchable snapshot. Never delete source snapshots or unregister the repository while mounted indices still rely on them.

This lesson belongs to the **Index Lifecycle** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches document indexing, full-text search, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Explain searchable snapshots and the relationship between index, snapshot, repository, and local cache.
2. Distinguish between fully mounted and partially mounted modes.
3. Choose cold or frozen tiers based on query, capacity, and cost requirements.
4. Identify prerequisites covering licensing, repositories, read-only state, and data stream rollover.
5. Create an ILM policy transitioning indices to searchable snapshots.
6. Manually mount snapshots not managed by ILM and verify results.
7. Monitor cache, repository, shard recovery, and query performance.
8. Evaluate risks around backup/restore, retention, and rehydrating back into regular indices.

> REST API examples in this lesson follow current Elasticsearch 8.19/9.x documentation. Capabilities and syntax may vary by version, license, and Elastic Cloud vs. self-managed deployments; consult documentation for your exact environment before deploying.

## 1. What problem do searchable snapshots solve?

A regular index keeps data segments on the local storage of data nodes. To improve fault tolerance and read throughput, indices typically maintain one or more replicas. For historical data that is rarely accessed, the cost of keeping multiple local copies can outweigh the query speed benefit they provide.

Searchable snapshots change the storage model:

- The snapshot repository holds the complete copy of each shard.
- Elasticsearch mounts the snapshot as a searchable index.
- Nodes use local cache to serve already-cached data.
- When local data is missing, Elasticsearch fetches needed portions from the repository.
- If a node fails, shards can be reallocated and required data fetched from the repository.

From the application's perspective, queries still use the regular Search API. Applications can query searchable snapshot indices just like other indices, except these indices are read-only.

### 1.1. Comparison with regular indices

| Criterion | Regular index | Searchable snapshot |
|---|---|---|
| Complete data source | Primary and replica shards in the cluster | Snapshot repository |
| Local storage | Stores full shard data on every shard copy | Fully mounted keeps local copy; partially mounted caches working set only |
| Replicas | Usually used for fault tolerance and read throughput | Zero replicas by default; repository provides recovery |
| Document updates | Can index/update/delete per privileges and index state | Read-only; must restore to regular index to modify |
| Recovery after node failure | Copies shards from replicas or peer recovery | Reads data from snapshot repository |
| Query latency | Primarily depends on local disk, CPU, cache, and shard layout | Also depends on cache misses, repository latency, and network |
| Best suited for | Hot data, frequent changes, low-latency SLAs | Older data, rare queries, long-term storage |

Do not treat searchable snapshots as backups replacing all other backup strategies. They are a way to mount snapshots for searching. The repository must be protected and managed as the authoritative source of data.

### 1.2. What is saved?

Regular indices keep primaries and replicas. Searchable snapshots do not need replicas by default for shard recovery because shard data can be rebuilt from the repository. For fully mounted indices on the cold tier, this can cut local storage roughly in half compared to a regular index with one replica.

Partially mounted indices on the frozen tier maintain only a bounded local cache. Local disk usage can be far smaller than the entire index, though cache misses must read from the snapshot repository. Elastic describes the frozen tier as able to scale storage capacity up to roughly 20x relative to the warm tier in suitable setups; this is a capacity target, not a guarantee of speed or savings ratio for every workload.

Do not assume total cost always drops. Account for repository storage, request/read operations, network transfer, cache capacity, frozen nodes, licensing, and query costs.

## 2. Prerequisites before adoption

Before adding searchable snapshots to your architecture, verify all of the following prerequisites.

### 2.1. Licensing and version

Searchable snapshots require an **Enterprise license** in the current Elastic Stack. Verify the license applied to your cluster and feature availability for your exact version and deployment.

Do not confuse having standard snapshot/restore capability with being licensed for searchable snapshots. Although related, their licensing terms differ.

The ILM searchable snapshot action requires the cluster to have data tiers. If the cluster only runs generic `data` role nodes without matching tiers, policies cannot automatically allocate mounted indices onto cold/frozen phases as shown in examples.

Certain newer lifecycle capabilities for data streams exist only in newer Stack releases. For example, current documentation notes Data stream lifecycle can automatically transition older backing indices to partially mounted searchable snapshots using `frozen_after` starting in Stack 9.5+. Do not apply this configuration to older versions without verifying support.

### 2.2. Snapshot repository

You must register an Elasticsearch-supported snapshot repository and ensure it meets consistency, concurrent read/write, and durability requirements.

Commonly supported repository types include:

- AWS S3.
- Google Cloud Storage.
- Azure Blob Storage.
- HDFS.
- Shared filesystems such as NFS.
- Read-only HTTP/HTTPS repositories.

Some protocol-compatible systems like S3-compatible storage can work if they faithfully implement all semantics Elasticsearch expects. Do not rely solely on "S3 compatible" marketing claims; run the Repository Analysis API and test performance under near-production load.

### 2.3. Data must fit a read-only model

Searchable snapshot indices are read-only. Use them once data has finished ingestion and no longer requires document updates.

If historical data must be corrected, fields added, reindexed, or mappings changed in ways requiring data rewrites, restore the snapshot to a regular index first. Then process the new index using an appropriate migration workflow.

### 2.4. The repository must always be protected

The snapshot repository holds the only complete copy of a searchable snapshot. Local cache may hold portions of the data, but it is never a complete backup.

Therefore:

- Never delete snapshots actively used by searchable snapshots.
- Never unregister a repository while indices are still mounted from it.
- Never let another cluster with write access delete source snapshots used by this cluster.
- Never assume an index is safe just because recent queries succeeded from cache.
- Ensure the repository has durability, monitoring, access controls, and its own recovery plan.

If a source snapshot is deleted or the repository is corrupted, data can be permanently lost upon cache misses, shard relocations, or node restarts.

## 3. Fully mounted vs. partially mounted

Searchable snapshots offer two primary mount models. Choose based on query frequency, acceptable latency, and local disk space available for caching.

### 3.1. Fully mounted

A fully mounted index caches all snapshot shard data on local storage within the cluster.

Characteristics:

- Elasticsearch uses local data for most queries once recovery finishes.
- Query performance typically approaches regular indices since repository reads are rare.
- During mounting/recovery, queries may run slower if data has not finished downloading.
- Downloaded data persists on disk across restarts.
- Requires zero replicas by default; the snapshot repository handles shard recovery.
- ILM uses this model in hot/cold phases, and ILM-mounted indices typically use the `restored-` prefix.

Fully mounted fits data still queried fairly regularly without needing further writes, such as historical logs or reports requiring better SLAs than the frozen tier.

### 3.2. Partially mounted

A partially mounted index keeps only recently accessed portions in a shared cache on local disk. The cache has a fixed capacity and is shared across partially mounted shards on the same data node.

Characteristics:

- Cache hits return results without fetching new data from the repository.
- Cache misses cause Elasticsearch to fetch needed blocks from the repository.
- Newly fetched data enters the cache so subsequent similar queries run faster.
- Less-used blocks may be evicted to make room.
- The shared cache is cleared upon node restart.
- ILM uses this model in the frozen phase; ILM-mounted indices typically use the `partial-` prefix.

Partially mounted fits massive, rarely queried archives where variable latency across cache hits and misses is acceptable.

### 3.3. Comparing the options

| Property | Fully mounted | Partially mounted |
|---|---|---|
| Local data | Entire shard data | Recent working set |
| Cache misses | Rare after full recovery | Can be frequent for new query patterns |
| Repository dependency at query time | Lower | Higher |
| Local disk | Roughly equal to mounted shard size | Bounded shared cache |
| Node restart | Downloaded data remains persisted | Shared cache is cleared |
| Typical tier | Cold | Frozen |
| Use case | Archives queried periodically | Very old archives queried rarely |

Do not pick frozen merely to cut local disk. If users query diverse slice ranges, the working set can exceed the shared cache, causing continuous fetches and driving up both query latency and repository load.

## 4. Choosing data tiers along the data lifecycle

Elasticsearch provides data tiers to distribute data by access frequency. For time-series data, a common flow is hot → warm → cold → frozen.

| Tier | Data characteristics | Storage and access | Searchable snapshot |
|---|---|---|---|
| Hot | Newest, write-heavy, frequently queried | SSD/local, high CPU and I/O | Can be fully mounted if policy places searchable snapshot in hot, though less common |
| Warm | Rarely updated, still queried regularly | More economical hardware than hot; usually still keeps replicas | Typically keeps regular indices prior to deeper archive |
| Cold | Infrequently accessed, rarely updated | Prioritizes storage savings over speed | Fully mounted searchable snapshot |
| Frozen | Very rarely accessed, virtually static | Local shared cache, repository-backed | Partially mounted searchable snapshot |

The cold tier can also store regular indices with replicas instead of searchable snapshots. That does not cut local disk like searchable snapshots, yet retains regular index behavior and fits when updates remain necessary or repository-backed storage is unsuitable.

### 4.1. When to choose cold?

Choose cold searchable snapshots when:

- Data has finished writes and is read-only.
- Historical queries still occur steadily.
- More predictable performance than cache-on-demand is needed.
- Local disk can accommodate fully mounted data.
- You want to cut replica overhead while keeping most query data local.

### 4.2. When to choose frozen?

Choose frozen searchable snapshots when:

- Data is very old and rarely queried.
- Higher or variable latency on cache misses is acceptable.
- Data volume far exceeds affordable local storage.
- The repository provides sufficient network throughput and acceptable latency.
- Dedicated frozen tier nodes and shared cache can be deployed.

### 4.3. When should you avoid them?

Do not use searchable snapshots as the primary tier for:

- Indices still actively ingesting or updating frequently.
- Catalogs, profiles, or application data needing continuous mutations.
- Search workloads with very strict low-latency SLAs and high query rates.
- Queries scanning most shard data repeatedly, triggering heavy cache misses.
- Repositories far from the cluster or carrying steep egress/operation fees.
- Data that cannot tolerate read-only mode or repository unavailability.

If historical data needs corrections, restore it to a regular index when modifications are required.

## 5. End-to-end flow from snapshot to query

A searchable snapshot passes through these steps:

1. The index finishes writing; typically rollover creates a new backing index so the old index is no longer the write index.
2. Elasticsearch force-merges the index before snapshotting under the searchable snapshot action's default behavior.
3. ILM takes a snapshot in the configured repository.
4. Elasticsearch mounts the snapshot as a fully or partially mounted index according to phase.
5. Shards allocate onto the corresponding tier.
6. Nodes recover or fetch data from the repository into local storage/cache.
7. The Search API reads local cache on hits; cache misses fetch additional blocks from the repository.
8. If a node fails, shards reallocate and recover data from the repository.

```mermaid
flowchart TD
    A["Hot index: ingest and search"] --> B["Rollover / stop writes"]
    B --> C["Force merge"]
    C --> D["Snapshot to repository"]
    D --> E{"Select mount model"}
    E -->|Cold| F["Fully mounted"]
    E -->|Frozen| G["Partially mounted"]
    F --> H["Local shard data"]
    G --> I["Shared cache"]
    H --> J["Search API"]
    I --> J
    J --> K{"Block in cache?"}
    K -->|Yes| L["Read locally"]
    K -->|No| M["Fetch from snapshot repository"]
    M --> I
```

This is a conceptual flow. In practice, ILM manages snapshotting, mounting, allocation, and backing index replacement inside a data stream. When using ILM, do not manually remount the same snapshot via API.

## 6. Preparing the snapshot repository

Searchable snapshots depend directly on the repository. A repository may work fine for small snapshots yet fail or crawl when multiple nodes read and write concurrently. Repository validation is thus part of searchable snapshot architecture, not merely initial setup.

### 6.1. Registering the repository

Registration depends on the storage backend. For a filesystem repository, the path must sit within `path.repo` on every participating node; for S3/GCS/Azure, configure credentials and access permissions via the corresponding security mechanism. Never put access keys or secrets directly into request bodies or source control.

Once registered, inspect the configuration:

```http
GET _snapshot/archive_repo
```

`archive_repo` in the example is an administrator-created repository name. Confirm type, bucket/container/path, region, credentials, and read/write permissions match your deployment environment.

### 6.2. Analyzing the repository

Elasticsearch provides the Repository Analysis API to test concurrent read/write behaviors and measure repository performance characteristics:

```http
POST _snapshot/archive_repo/_analyze?blob_count=10&max_blob_size=1mb&timeout=120s
```

Start with small parameters to catch basic issues. When evaluating production readiness, scale blob sizes and concurrency in an environment matching production node scale.

Repository Analysis writes substantial data and reads it back. It consumes network bandwidth, storage I/O, and repository capacity; never run it arbitrarily against shared storage serving sensitive workloads. This API is exploratory; parameters and responses may vary by version.

### 6.3. Region and networking

Place the cluster and snapshot repository in the same cloud region whenever possible. Mounting snapshots cross-region can incur egress charges and significant network latency. To search across multiple regions, consider separate clusters with cross-cluster search instead of cross-region snapshot mounting.

Evaluate:

- Network latency between data nodes and the repository.
- Read bandwidth when multiple shards hit cache misses simultaneously.
- Storage provider request/read and data transfer pricing.
- Repository throughput limits.
- How the repository handles high concurrency from many nodes.
- Resilience during storage provider outages.

## 7. Creating an ILM policy using searchable snapshots

In production, the recommended approach is letting Index Lifecycle Management handle snapshotting and mounting. ILM tracks index age, rollover, and phases; upon reaching a configured phase, the `searchable_snapshot` action creates a snapshot and mounts it onto the corresponding tier.

Before attaching the policy, the repository must be registered and tested. Data streams must also roll over so old indices are no longer write indices.

### 7.1. Policy transitioning indices to the cold tier

Example policy for time-series logs:

```http
PUT _ilm/policy/logs-cold-searchable-v1
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "1d"
          }
        }
      },
      "cold": {
        "min_age": "30d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "archive_repo"
          }
        }
      },
      "delete": {
        "min_age": "365d",
        "actions": {
          "delete": {
            "delete_searchable_snapshot": false
          }
        }
      }
    }
  }
}
```

Meaning:

- Hot phase continues receiving data and rolls over by shard size or age.
- Once an index ages sufficiently in policy, the cold phase snapshots to `archive_repo` and mounts it as a fully mounted searchable snapshot.
- Delete phase deletes the searchable snapshot index upon retention expiry.
- `delete_searchable_snapshot: false` preserves the source snapshot in the repository when ILM deletes the mounted index. If omitted, the delete action deletes the policy-created searchable snapshot by default.

`min_age` in policies with rollover is measured from rollover time, not simply backing index creation time. Calculate retention from the age anchor ILM uses and verify via the Explain API.

The `searchable_snapshot` action force-merges the index down to one segment per shard by default before snapshotting. Keep this default in most cases; skipping force merge can increase repository reads and slow down frozen/cold queries.

### 7.2. Policy transitioning directly to the frozen tier

If data is very rarely queried and maximizing local disk savings is the goal, you can pick the frozen phase to mount partially mounted indices. The example below is a standalone policy placing `searchable_snapshot` only in the frozen phase:

```http
PUT _ilm/policy/logs-frozen-searchable-v1
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "1d"
          }
        }
      },
      "frozen": {
        "min_age": "90d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "archive_repo"
          }
        }
      }
    }
  }
}
```

This policy skips cold and transitions old indices directly to frozen. Choose this only when search SLAs and query patterns permit. If you need cold followed by frozen, design phases/actions according to your running version's documentation; do not duplicate the action into both hot and cold phases, which can break automatic tier transitions.

### 7.3. Attaching the policy to an index template

For data streams, attach the ILM policy inside the index template so new backing indices inherit the setting:

```http
PUT _index_template/logs-app-template
{
  "index_patterns": ["logs-app-*"],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "logs-cold-searchable-v1"
    },
    "mappings": {
      "properties": {
        "@timestamp": {"type": "date"},
        "message": {"type": "match_only_text"},
        "service.name": {"type": "keyword"},
        "log.level": {"type": "keyword"}
      }
    }
  },
  "priority": 200
}
```

Template names, patterns, and mappings are illustrative. If you already have composable index templates, add the lifecycle setting to the appropriate active template/component template rather than creating a new template with a conflicting priority.

### 7.4. Monitoring ILM execution

Check policy status on indices:

```http
GET logs-app-*/_ilm/explain
```

The Explain API reveals the current phase, action, step, and any error details if ILM halted. If indices do not transition to cold/frozen, check:

- Whether the index has rolled over and is no longer the write index.
- Whether the repository exists and is reachable.
- Whether nodes carry the corresponding data tier role.
- Whether the license supports searchable snapshots.
- Whether ILM is waiting on snapshotting, force merging, or allocation.
- Whether any actions are duplicated or incompatible in the policy.

### 7.5. Data stream lifecycle for the frozen tier

Starting in Stack 9.5+, Data stream lifecycle can automatically move old backing indices to partially mounted searchable snapshots via `frozen_after`. This mechanism differs from ILM policies: DLM uses the cluster's default snapshot repository and handles cloning, force merging, snapshotting, mounting, and swapping the backing index inside the data stream.

Before enabling, verify licensing, confirm the default snapshot repository is registered, and configure `frozen_after` on the data stream lifecycle. Do not apply this DLM example to versions prior to 9.5; on older releases, use the ILM searchable snapshot action where supported.

## 8. Key constraints of ILM and data streams

### 8.1. Cannot mount a data stream's write index

The `searchable_snapshot` action cannot run on a data stream's write index. Attempting to transition the active write index fails.

Use rollover in the hot phase to create a new backing index. Older backing indices cease to be the write index and can proceed through subsequent lifecycle phases.

### 8.2. Do not blindly place the action in both hot and cold

Elastic documentation warns against placing `searchable_snapshot` in both hot and cold phases because it can prevent automatic migration to the cold tier as expected. If the action runs in the hot phase, later phases also cannot include `shrink` or `forcemerge` actions.

Design phases around the intended mount target and validate action ordering before applying to real data.

### 8.3. Replacing backing indices in a data stream

When a data stream backing index is replaced by a mounted searchable snapshot, the new index continues representing that slice of stream data. Inspect aliases, data stream membership, allocation, and ILM state after conversion.

Do not manipulate backing indices directly in ways that bypass the lifecycle policy. When needing to move or change tiers, use ILM or documented restore/rehydrate workflows.

### 8.4. Snapshot retention vs. index retention

The ILM `delete` action deletes the source searchable snapshot created by the searchable snapshot action by default. Set `delete_searchable_snapshot: false` if you need to keep the snapshot after the mounted index is deleted.

This retention is controlled by the ILM policy, not by Snapshot Lifecycle Management (SLM) policies. Explicitly define:

- How long the index stays searchable in the cluster.
- How long the source snapshot stays in the repository.
- When deleting the snapshot is permitted.
- Audit and approval processes prior to archive deletion.

## 9. Mounting snapshots manually

Manual mounting fits snapshots not managed by ILM when you need to turn an index inside a snapshot into a searchable index. If a snapshot was created and managed by ILM, let ILM mount it automatically; calling the Mount API manually can interfere with lifecycle tracking and corrupt snapshot management.

### 9.1. Taking a snapshot of a write-complete index

Example taking a snapshot of an archive index:

```http
PUT _snapshot/archive_repo/manual-logs-2026.01.01?wait_for_completion=true
{
  "indices": "logs-2026.01.01",
  "include_global_state": false
}
```

The index should be in a non-writing state prior to snapshotting. If data still changes, coordinate flush, rollover, or an application-consistent snapshot workflow.

If a snapshot holds multiple indices and you only need to mount one index, Elastic recommends creating a cloned snapshot containing only that target index and mounting the clone. This keeps backup snapshot lifecycles independent of searchable snapshots. ILM handles required cloning steps automatically for policy-managed snapshots.

### 9.2. Mounting as a searchable snapshot

Mount a snapshot with the Searchable Snapshots API:

```http
POST _snapshot/archive_repo/manual-logs-2026.01.01/_mount?wait_for_completion=true&storage=shared_cache
{
  "index": "logs-2026.01.01",
  "renamed_index": "logs-archive-2026.01.01",
  "index_settings": {
    "index.number_of_replicas": 0
  }
}
```

The **storage** parameter has two common values:

- **`full_copy`**: fully mounted; caches all shard data on local storage.
- **`shared_cache`**: partially mounted; uses shared cache and fetches missing blocks from the repository.

The API supports **`wait_for_completion=true`** to wait until mounting finishes. If omitted, the request may return before all work completes; check index state afterward.

The Mount API requires the `manage` index privilege and `manage` cluster privilege. Never use this API to mount ILM-managed snapshots.

### 9.3. Verifying the mounted index

Check settings and state:

```http
GET logs-archive-2026.01.01/_settings?filter_path=*.settings.index.store.snapshot,*.settings.index.number_of_replicas

GET _cat/indices/logs-archive-2026.01.01?v=true

GET logs-archive-2026.01.01/_search
{
  "size": 5,
  "query": {
    "match_all": {}
  }
}
```

Check:

- The index exists under the expected name.
- Shards allocated onto the tier/nodes matching the mount model.
- Search API returns expected data.
- The index is read-only.
- The source snapshot and repository still exist and remain reachable.

Do not attempt writing a document as a "quick check" on this index; searchable snapshots are read-only. Use queries to verify readability.

## 10. Shared cache and frozen tier

Partially mounted indices require shared cache on nodes eligible to host frozen shards. Without a dedicated frozen tier, shared cache must be explicitly configured on suitable nodes.

### 10.1. Configuring shared cache

The key setting is **`xpack.searchable.snapshot.shared_cache.size`**. This is a static setting configured at node startup. Example:

```yaml
xpack.searchable.snapshot.shared_cache.size: 3TB
```

Key rules:

- Configure shared cache only on nodes with the **`data_frozen`** role.
- Nodes with shared cache must use only a single data path.
- Dedicated frozen nodes with no other data roles default to reserving roughly 90% of disk space for cache, keeping up to 100GB headroom.
- On nodes without a dedicated frozen tier role, shared cache defaults to **`0b`**; an explicit size must be set for partially mounted indices to allocate there.
- Cache capacity must be sized for the active working set, not solely total archive volume.

Sizing cache too small drives up evictions and repository fetches. Sizing cache too large can starve space needed for temporary files, recovery, and other node tasks. Monitor disk watermarks and cache health post-deployment.

### 10.2. Cache behavior

Suppose a shard holds 2 TB of data while users routinely query only about 100 GB as their working set. A partially mounted index keeps recently accessed portions in shared cache. When a query requests uncached blocks, Elasticsearch downloads them from the repository into cache. When cache fills up, least-recently-used portions are evicted.

Consequently, performance depends on query locality:

- Repeated queries over the same time ranges enjoy high cache hit rates.
- Random queries across the entire history trigger frequent cache misses.
- Dashboards querying many time windows concurrently can create heavy repository loads.
- Node restarts wipe the shared cache; queries right after a restart may experience cold-cache latency until warmed.

Never treat cache as a durable copy of the snapshot. The repository remains the sole complete data source.

### 10.3. Blob cache and recovery

Elasticsearch also uses the **`.snapshot-blob-cache`** system index to speed up startup and recovery of searchable snapshot shards. This is an additional cache layer managed by Elasticsearch. Never manually modify or delete this system index.

## 11. Querying and reading searchable snapshots from applications

From the Search API perspective, querying a searchable snapshot looks nearly identical to querying a regular index:

```http
GET logs-archive-2026.01.01/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "range": {
            "@timestamp": {
              "gte": "2026-01-01T00:00:00Z",
              "lt": "2026-01-02T00:00:00Z"
            }
          }
        },
        {
          "term": {
            "service.name": "checkout"
          }
        }
      ]
    }
  },
  "sort": [
    {"@timestamp": "desc"}
  ]
}
```

Applications continue using Query DSL, aggregations, sorting, aliases, and data streams as with regular indices, subject to features supported for the index type and version. However, you cannot index, update, or delete documents on a searchable snapshot.

### 11.1. Tailoring queries for archives

- Always constrain time ranges when the use case allows.
- Filter on properly mapped fields.
- Return only required `_source` fields.
- Avoid full-archive scans on continuously refreshing dashboards.
- Split broad queries into manageable time chunks.
- Use Async Search for complex or long-running historical queries.
- Measure cache hits/misses and repository fetches alongside overall query latency.

A query can run fast on warm cache and far slower on its first cold run. Benchmarks must capture cold-cache behavior and post-node-restart queries.

### 11.2. Indices no longer accept writes

Searchable snapshots are built for read-only data. Sending Index API, Update API, or Delete API requests to these indices fails because they are write-locked.

If part of an archive needs editing, never try modifying the snapshot directly. Restore it to a regular index, apply edits, and decide how to swap aliases/data streams once verified.

## 12. Monitoring cache, shards, and repository

Do not rely solely on cluster health. A cluster can report `green` while frozen searches crawl due to cache misses and heavy repository fetches.

### 12.1. Cache statistics

Retrieve shared cache stats across nodes:

```http
GET _searchable_snapshots/cache/stats
```

This API exposes cache usage, hits/misses, and evictions depending on version. Use it to determine whether the working set fits cache capacity.

### 12.2. Per-index statistics

Check searchable snapshot stats for an index:

```http
GET logs-archive-2026.01.01/_searchable_snapshots/stats
```

Combine with node stats, shard allocation, recovery, and logs to inspect:

- How much data is cached locally.
- When repository fetches spike.
- Whether cache evictions climb continuously.
- Which nodes are recovering/relocating shards.
- How search latency shifts after mounting or restarts.

### 12.3. Checking shard allocation and recovery

Use standard administrative APIs:

```http
GET _cat/shards/logs-archive-2026.01.01?v=true

GET _cluster/health/logs-archive-2026.01.01

GET logs-archive-2026.01.01/_recovery?active_only=true

GET _cluster/allocation/explain
{
  "index": "logs-archive-2026.01.01",
  "shard": 0,
  "primary": true
}
```

After a node failure, searchable snapshot shards may take time to reallocate and recover data from the repository. During that window, cluster health may not be `green`; queries hitting unavailable shards may fail or return partial results. Factor this behavior into SLAs and runbooks.

## 13. Performance and total cost

Searchable snapshots cut certain costs while adding repository dependencies. Evaluate total cost and SLAs rather than comparing local GB alone.

### 13.1. Force merge before snapshotting

Elastic recommends force-merging indices down to one segment per shard before creating searchable snapshots. Fewer segments reduce metadata and segment reads from the repository, which is especially critical on the frozen tier.

The ILM searchable snapshot action performs force merge by default. If disabled, force-merge indices once all writes finish and before taking snapshots.

When force merge is enabled, the action by default may create a zero-replica clone and force-merge the clone prior to snapshotting. This avoids repeating force merge work across replica shards; `force_merge_on_clone` controls this cloning step. Keep defaults unless alternatives have been measured and understood.

Force merge consumes CPU, I/O, and temporary disk. Avoid launching bulk force merges across many indices simultaneously when the cluster is under heavy load. Monitor the merge thread pool, disk utilization, and phase transition times.

### 13.2. Replicas and read throughput

Searchable snapshot indices default to 0 replicas. This saves local storage while still allowing shard recovery from the snapshot repository.

If higher read throughput is required, replicas can be added. However, searchable snapshot replicas also recover data from the repository rather than from primaries like regular indices. Adding replicas increases local storage, repository reads, and recovery traffic.

In ILM, **`replicate_for`** can maintain a replica for a specified duration before automatically dropping it. This option is permitted only on the policy's first searchable snapshot action. Enable it only when extra query capacity is needed immediately after mounting; weigh costs before turning it on.

### 13.3. Cost factors to account for

| Component | Regular index | Searchable snapshot |
|---|---|---|
| Local primary data | Yes | Fully mounted: yes; partially mounted: working set |
| Local replica data | Usually yes | Default none |
| Snapshot repository storage | Optional for backups | Mandatory, stores full copy |
| Repository read requests | Mainly during snapshot/restore | Occur during mount, relocation, and cache misses |
| Network transfer | Mainly node-to-node | Node-to-repository, especially in frozen |
| Cache capacity | Page cache and filesystem cache | Additional shared cache for partially mounted |
| License | Per deployment | Requires Enterprise license |
| Operations | Cluster disk/replicas/recovery | Adds repository health, cache hit/miss, and snapshot retention |

Searchable snapshots generally save money when datasets are huge, queries are sparse, and repository read pricing is reasonable. If the repository carries high request/egress charges or workloads suffer constant cache misses, regular indices may cost less.

### 13.4. Benchmarking under realistic conditions

Benchmark at least these scenarios:

1. First query after mounting, with cold cache.
2. Repeated queries over the same time range.
3. Queries over uncached time ranges.
4. Queries with aggregations or returning many documents.
5. Multiple concurrent querying users.
6. Node restart followed by re-running queries.
7. Shard relocation or recovery while queries execute.

Record p50/p95/p99 latency, repository throughput, cache hits/misses, evictions, disk utilization, recovery time, and storage/network costs. Use realistic user workloads; a simple `match_all` query does not represent full archive behavior.

## 14. Restoring a searchable snapshot to a regular index

Searchable snapshots are read-only. When document updates or deletes are needed, convert the data back into a regular index via snapshot restore. Restoring creates a new index; it does not mutate the mounted index in place.

### 14.1. Inspect source metadata

Retrieve source snapshot details from the mounted index:

```http
GET logs-archive-2026.01.01/_settings?filter_path=**.index.store.snapshot.index_name,**.index.store.snapshot.snapshot_name,**.index.store.snapshot.repository_name,**.index.lifecycle.name,**.index.lifecycle.rollover_alias&expand_wildcards=all
```

Record:

- Repository name.
- Snapshot name.
- Actual index name stored inside the snapshot, from **`index.store.snapshot.index_name`**.
- ILM policy and rollover alias, if any.
- Any aliases or data stream the mounted index participates in.

For ILM-managed snapshots, the index inside the snapshot may be a clone prefixed with **`fm-clone-`** or **`dlm-clone-`**. Use the exact name returned in settings; do not guess it from the mounted index name.

### 14.2. Restoring to a new regular index

The example below uses illustrative values. Replace repository, snapshot, source index, and destination name with values read from settings:

```http
POST /_snapshot/archive_repo/manual-logs-2026.01.01/_restore
{
  "indices": "logs-2026.01.01",
  "rename_pattern": "(.+)",
  "rename_replacement": "rehydrated-logs-2026.01.01",
  "include_aliases": false,
  "index_settings": {
    "index.routing.allocation.include._tier_preference": "data_cold,data_warm,data_hot",
    "index.number_of_replicas": 1,
    "index.lifecycle.name": null,
    "index.lifecycle.rollover_alias": null
  }
}
```

Key points to remember:

- The destination index name must not conflict with any existing index, alias, or data stream.
- The destination tier must have enough local storage for the full regular index and replicas.
- Never restore a regular index onto the frozen tier, as frozen is reserved for partially mounted searchable snapshots.
- Restoring does not apply current index templates automatically; index metadata comes from the snapshot and is then modified by overrides in the request.
- Never restore old aliases blindly; verify aliases pointing to the mounted index and switch them after validation.
- If not using data tiers, remove inherited tier preferences by setting the corresponding setting to `null`.

### 14.3. Verifying the regular index

Wait for recovery to complete and verify:

```http
GET rehydrated-logs-2026.01.01/_recovery?active_only=true

GET _cat/indices/rehydrated-logs-2026.01.01?v=true

GET rehydrated-logs-2026.01.01/_settings?filter_path=**.index.store.snapshot
```

Confirm the new index has stable shard allocation, expected document counts and store size, and no remaining **`index.store.snapshot`** settings. At that point it is a regular index and can be managed under new mappings/lifecycles.

### 14.4. Switching traffic and cleaning up the mounted index

Before deleting the mounted index:

1. Verify queries and document counts on the regular index.
2. Switch aliases to the regular index in a single atomic aliases operation if applications use aliases.
3. If the index is a data stream backing index, use the Modify Data Stream API to replace the backing index in proper sequence.
4. Confirm clients and dashboards are querying the new index.
5. Only after verification, delete the mounted index.
6. Retain the source snapshot until the regular index is verified and covered by an appropriate backup.

If the index was previously ILM-managed, the restore request should clear lifecycle settings so it does not unexpectedly re-run the old policy. Then decide whether to attach a new policy or leave it unmanaged.

## 15. Backup, restore, and data durability

### 15.1. Snapshots of searchable snapshots do not contain full data

When taking a cluster snapshot that includes a searchable snapshot index, the new snapshot stores only metadata referencing the source snapshot. It does not re-copy the underlying shard data of the searchable snapshot.

When restoring a cluster snapshot containing searchable snapshot indices:

- You must re-register the repository holding the source snapshot.
- The source snapshot must still exist and remain accessible.
- Searchable snapshots are remounted against the original repository.
- If the source snapshot is gone, the searchable snapshot index cannot be fully restored.

Never use a source-only repository to back up searchable snapshot indices, as source-only repositories omit original index data and only carry reference metadata.

### 15.2. Rules for protecting source snapshots

The source snapshot is the single full copy. Never:

- Delete a source snapshot while any mounted index still depends on it.
- Unregister a repository actively used by mounted indices.
- Let another cluster automatically delete shared snapshots.
- Treat local cache as a recoverable backup.
- Delete a snapshot just because no cache misses occurred recently.

If repository data is lost or unreadable, local cache might keep queries running temporarily; errors will surface once shards read uncached blocks, nodes restart, or shards relocate.

### 15.3. Separating backup and searchable snapshot repositories

You can maintain separate repositories for regular backup snapshots and for searchable snapshots. Whether using one or multiple repositories, maintain metadata and procedures identifying which repositories/snapshots each mounted index relies on.

Explicitly define RPO, RTO, retention, snapshot deletion privileges, and ownership. Test restores periodically; a successful snapshot does not prove the end-to-end recovery process works.

## 16. Common errors and troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| ILM action fails to mount searchable snapshot | Unsupported license or missing data tiers | Verify Enterprise license and required tiers |
| Index does not move to cold | Index is still the write index or rollover has not occurred | Check rollover and ILM explain |
| Mount API reports missing repository/snapshot | Wrong repository/snapshot name or unregistered repository | Inspect repository and snapshot metadata |
| Searchable snapshot fails to allocate | No nodes in target tier or frozen node lacks shared cache | Check node roles, tier preference, and cache settings |
| Frozen search is slow | High cache miss rate, undersized cache, or slow repository | Inspect cache stats, increase cache/throughput, and avoid wide scans |
| Repository fetches spike | Fresh queries on large working set, relocation, or recovery | Inspect cache evictions, repository throughput, and shard recovery |
| Cluster stays non-green after node failure | Shards recovering from repository | Monitor allocation/recovery and repository availability |
| Cannot update/delete documents | Searchable snapshots are read-only | Restore to a regular index before modifying |
| Source snapshot deleted yet index still runs | Local cache still holds partial data | Restore snapshot/repository immediately; never rely on cache as full copy |
| Manual mount causes ILM anomalies | Snapshot was managed by ILM | Let ILM handle mounting; never manually mount ILM snapshots |
| Restored regular index fails to allocate | Tier preference, allocation filters, or replica settings conflict | Check restore overrides and allocation explain |
| Cluster snapshot restore misses searchable snapshot | Source repository unregistered or source snapshot missing | Register source repository and verify snapshot exists |

### 16.1. Pre-production checklist

- [ ] License and Elasticsearch version support searchable snapshots.
- [ ] Repository registered on all participating nodes and passed Repository Analysis.
- [ ] Repository and cluster sit in suitable regions with clear network budgets.
- [ ] Indices have rolled over and are no longer write indices.
- [ ] Mappings, force merges, and policies have been tested.
- [ ] Cold/frozen tiers have adequate nodes, disk, and shared cache.
- [ ] Query SLAs benchmarked on both cold and warm caches.
- [ ] Snapshot retention never deletes actively mounted snapshots.
- [ ] Runbooks for repository outage, node failure, and restore tested.
- [ ] Alerts configured for cache misses/evictions, repository throughput, and recovery.

## 17. Guidelines for choosing searchable snapshots

Use searchable snapshots when data is stabilized, needs long-term retention, is read-only, and does not require high-frequency queries. Choose fully mounted cold when better read performance is needed and local disk is affordable; choose partially mounted frozen when datasets are huge, queries are rare, and the repository can handle cache misses.

Before deciding, compare the cost of a regular index with replicas against repository storage, caching, network transfers, licensing, and operational overhead. If queries constantly read uncached data or demand low latency, a regular index may be the better choice.

## 18. Self-check questions

**Question 1.** What is a searchable snapshot?  
*Answer:* An index mounted from a snapshot repository so it can be searched without storing full data like a regular index.

**Question 2.** Which data is best suited for searchable snapshots?  
*Answer:* Historical, infrequently queried, virtually read-only data requiring long-term retention.

**Question 3.** Which license do searchable snapshots require in the current Elastic Stack?  
*Answer:* Enterprise license.

**Question 4.** How does fully mounted differ from partially mounted?  
*Answer:* Fully mounted caches full shard data on local storage; partially mounted caches only recently accessed portions and fetches cache misses from the repository.

**Question 5.** Which mount model does the cold tier typically use?  
*Answer:* Fully mounted searchable snapshot.

**Question 6.** Which mount model does the frozen tier typically use?  
*Answer:* Partially mounted searchable snapshot with shared cache.

**Question 7.** Why do searchable snapshots require zero replicas by default?  
*Answer:* The snapshot repository holds the complete data copy, and Elasticsearch can recover shards from the repository upon node failure.

**Question 8.** Is a partially mounted index's cache cleared on node restart?  
*Answer:* Yes. Shared cache is rebuilt from the snapshot repository after restart.

**Question 9.** Why should an index be force-merged to one segment per shard before snapshotting?  
*Answer:* It reduces the number of segments fetched from the repository, improving recovery and search efficiency, especially on the frozen tier.

**Question 10.** Can searchable snapshots be used on a data stream's active write index?  
*Answer:* No. Rollover must occur first so the older backing index is no longer the write index.

**Question 11.** Should you manually mount snapshots managed by ILM?  
*Answer:* No. Manual mounting interferes with ILM's automated lifecycle and snapshot management.

**Question 12.** What does **`delete_searchable_snapshot: false`** do?  
*Answer:* Keeps the source snapshot in the repository when ILM deletes the mounted searchable snapshot index.

**Question 13.** What happens if the source snapshot is deleted while a mounted index still uses it?  
*Answer:* Full data can be permanently lost upon cache misses, shard relocations, or node restarts.

**Question 14.** How do you modify documents inside a searchable snapshot?  
*Answer:* Restore the snapshot into a regular index, verify the new index, and switch the alias or data stream before deleting the mounted index.

**Question 15.** Why must you benchmark both cold cache and warm cache?  
*Answer:* Cache misses read from the repository, producing significantly different latency and cost than repeated queries served from cache.

## 19. Official references

1. [Searchable snapshots — architecture, licensing, mount models, cost, and durability](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/searchable-snapshots).
2. [ILM searchable snapshot action — cold/frozen phases, force merge, and snapshot retention](https://www.elastic.co/docs/reference/elasticsearch/index-lifecycle-actions/ilm-searchable-snapshot).
3. [Data tiers — hot, warm, cold, and frozen](https://www.elastic.co/docs/manage-data/lifecycle/data-tiers).
4. [Mount a snapshot API — `full_copy` and `shared_cache`](https://www.elastic.co/docs/api/elasticsearch/operation/operation-searchable-snapshots-mount).
5. [Analyze a snapshot repository API — verifying repository compatibility and performance](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-analyze).
6. [Restore searchable snapshot data to a regular index — rehydration, aliases, and data stream replacement](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-searchable-snapshot-to-regular-index).
7. [Searchable snapshots for data streams — `frozen_after` and Data stream lifecycle](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/dlm-searchable-snapshots).
8. [Searchable snapshots API group — cache statistics and index statistics](https://www.elastic.co/docs/api/elasticsearch/group/endpoint-searchable_snapshots).

Consult documentation matching your exact Elasticsearch version, license, and deployment type. Pay special attention to differences among ILM, Data stream lifecycle, manual mounting, and snapshot management APIs.

## 20. Lab cleanup

If you created a manually mounted index in the lab and no longer need it, you can delete the mounted index:

```http
DELETE /logs-archive-2026.01.01
```

Deleting a mounted index does not automatically delete the source snapshot. Delete the source snapshot only after confirming no mounted index depends on it and it is not needed as a backup:

```http
DELETE _snapshot/archive_repo/manual-logs-2026.01.01
```

Never manually delete snapshots managed by ILM. Never unregister a repository actively used by searchable snapshots. Run cleanup commands only on lab data you created and after verifying no consumers depend on it.
