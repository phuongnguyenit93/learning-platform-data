# Distinguishing Static and Updatable Settings of an Elasticsearch Index

Every **index** in Elasticsearch has a set of **settings** that determine how primary shards are split, replica counts, refresh intervals, shard allocation rules, query limits, and certain indexing behaviors. Some settings can only be decided when the index is created; others can be changed while the index is actively serving requests. Confusing these two groups often leads to API errors, unnecessary downtime, or poor optimization choices.

This lesson belongs to the **Indexes and Aliases** chapter in the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers document indexing, full-text search with mappings/analyzers and Query DSL, relevance scoring, aggregations, vector search, shard administration, query tuning, security, backup, and Java/Spring Data Elasticsearch integration. Here, the focus is on **classifying, reading, modifying, and verifying index settings**, while using **aliases** when a new index is needed to change structural settings that cannot be edited in place.

After studying this lesson, you will be able to:

1. Distinguish **static** and **dynamic index settings**; understand why "static" does not always mean "permanently unchangeable."
2. Explain examples such as `index.number_of_shards`, `index.number_of_replicas`, `index.refresh_interval`, `index.max_result_window`, and `index.analysis.*`.
3. Use `GET /{index}/_settings` and `PUT /{index}/_settings`, interpret responses, and reset a setting to its default value.
4. Determine when you must **close/open** an index, and when you must **create a new index + reindex + switch aliases**.
5. Predict the impact of configuration changes on availability, shard allocation, data freshness, search performance, and Java/Spring Data applications.

> **Scope:** Examples use Elasticsearch 8.19/9.x with Kibana Dev Tools Console on **self-managed** deployments or environments with equivalent APIs. Some capabilities and defaults differ on **Elastic Cloud Serverless**. Always cross-check setting classifications in the documentation for your **exact version**, because settings can be added, deprecated, or have limits changed across releases.

## 1. What Index Settings Are, and What They Are Not

An index is a logical collection of documents split across primary shards. Index settings control how shards are formed and operate. They reside in the index configuration, distinct from document contents or queries.

| Concept | Purpose | Commonly Used APIs | Examples |
|---|---|---|---|
| **Index settings** | Operational/structural configuration of an index | `PUT /articles/_settings`, `GET /articles/_settings` | Primary/replica counts, refresh interval, index sorting |
| **Mappings** | Field definitions and how Elasticsearch indexes values | `PUT /articles/_mapping`, `GET /articles/_mapping` | `title: text`, `category: keyword`, `embedding: dense_vector` |
| **Analysis settings** | Index-level definitions of analyzers, tokenizers, and token filters | `settings.analysis` | User-defined analyzers |
| **Index templates** | Provide default settings/mappings/aliases when **creating new indices** | `PUT /_index_template/{name}` | Pattern `articles-*` |
| **Index aliases** | Logical access name pointing to one or more indices | `POST /_aliases`, `GET /_alias/{name}` | Alias `articles` pointing to `articles-v2` |
| **Cluster settings** | Configuration scoped to the cluster rather than a single index | `PUT /_cluster/settings` | Shard allocation, cluster-wide limits/operations |

For example, wanting exact search on `category` with `keyword` is a **mapping** concern, not changing `index.refresh_interval`. Making newly indexed results appear sooner is a **refresh** concern, not changing the analyzer. Changing from 1 to 3 primary shards is an **index structure** change requiring a new data design or dedicated APIs.

Do not confuse **dynamic mapping** (auto-inferring field types upon receiving documents) with **dynamic index settings** (allowing configuration values to change while the index is open). They share the word "dynamic" but solve two completely different problems.

## 2. Static vs. Dynamic: Distinguishing by Index State

Elasticsearch divides index settings into two main groups:

- **Dynamic setting:** can be changed via the **Update Index Settings API** while the index is **open**, without halting all activity on the index. Changes may trigger background work such as replica allocation or refreshes; the API accepting a setting **does not mean** the operational effect happens instantaneously.
- **Static setting:** cannot be modified directly on an open index. **Some** static settings can be updated while the index is **closed** and then reopened; newer API versions also support `reopen=true` to automatically close/open within allowed bounds. **Other static settings are set only at index creation** and cannot be modified even when closed.

Decision flow:

```text
                 Want to change an index setting
                               |
                               v
            Check docs for exact version/deployment
                               |
              +----------------+----------------+
              |                                 |
           DYNAMIC                           STATIC
              |                                 |
              v                                 v
     PUT /{index}/_settings         Supported when closed?
     while index is open                       |
              |                     +----------+---------+
              v                     |                    |
     GET to confirm                Yes                   No
     + check impact                 |                    |
                                    v                    v
                           Consider downtime      Create new index
                           close → update → open  with right config
                                                         |
                                                         v
                                                  reindex/migrate
                                                  data + switch alias
```

**Important definition:** "no node restart needed" does not automatically mean "dynamic." When closing/opening an index, the Elasticsearch node does not necessarily restart, yet the index temporarily stops serving reads and writes. Likewise, changing a dynamic setting usually requires no downtime, but still requires observing impacts on search capability and load.

### 2.1. Example Matrix

| Setting | Group / Updatability | Meaning | Notes |
|---|---|---|---|
| `index.number_of_shards` | **Static: creation-only** | Initial primary shard count | **Cannot be changed even when the index is closed**; needs split/shrink or a new index and reindex |
| `index.sort.field`, `index.sort.order` | **Static: index sorting set at creation** | Physical ordering of Lucene segments | Cannot add/change index sorting on an existing index |
| `index.analysis.analyzer.*` | **Static: new analyzers can be added on a closed index** per supported API | Custom analyzer/tokenizer/filter declarations | Does not re-analyze already-indexed documents; changing an existing field's analyzer usually needs a new index + reindex |
| `index.number_of_replicas` | **Dynamic** | Replica copies per primary | Raising replicas needs eligible nodes, disk, and recovery time; setting 0 lowers fault tolerance |
| `index.refresh_interval` | **Dynamic** | Background refresh interval making new documents searchable | Increasing interval can help ingest; trades off data freshness |
| `index.max_result_window` | **Dynamic** | Limit on `from + size` in `_search` | Raising the limit does not solve root deep-pagination issues and can consume heap |
| `index.routing.allocation.require.*` | **Dynamic** | Shard placement constraint by node attributes | Changing may relocate shards or leave them unassigned if valid nodes are missing |
| `index.blocks.write` | **Dynamic** | Blocks index write operations | Used to protect or migrate data safely; does not mean blocking all read operations |

This table lists **selected examples**, not an exhaustive catalog. Other settings related to merging, translog, slowlog, index lifecycle, or vector search have their own rules. Do not assume a setting is dynamic simply because its name starts with `index.`.

## 3. Practice 1 — Create an Index and Read Settings

Run these commands in **Kibana Dev Tools → Console** on a test cluster. Use only the index names below to avoid affecting existing data. You need an account with appropriate `create_index` and `manage` privileges to create/update indices, along with metadata read permissions. If using Elastic Cloud Serverless, check the supported settings list before running.

### 3.1. Create an Index with Static and Dynamic Settings

```http
PUT /settings_lesson_000001
{
  "settings": {
    "index": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "refresh_interval": "1s",
      "max_result_window": 10000
    }
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

At creation time, both **static and dynamic** settings can be included in `settings`. The Create Index API accepting them **does not prove** they can all be changed later.

- `number_of_shards: 1` fits a small lab. This is the primary count, **not** total shard copies.
- `number_of_replicas: 0` avoids unassigned replicas in a single-data-node lab; it is **not** recommended for production clusters requiring node fault tolerance.
- `refresh_interval: "1s"` illustrates an explicit refresh interval suitable for a small lab. In Elastic Stack, the default is typically `1s` with optimization when a shard has no search traffic; in Serverless, the documented default and minimum is `5s`. Explicitly writing `1s` can behave differently from **omitting** the value.
- `max_result_window: 10000` limits hit retrieval with `from + size`; it does not mean "the index can only store 10,000 documents."

### 3.2. Read the Effective Configuration

```http
GET /settings_lesson_000001/_settings

GET /settings_lesson_000001/_settings/index.number_of_shards,index.number_of_replicas,index.refresh_interval,index.max_result_window?flat_settings=true

GET /settings_lesson_000001/_settings?include_defaults=true&flat_settings=true
```

**How to read the response** (condensed example):

```json
{
  "settings_lesson_000001": {
    "settings": {
      "index": {
        "number_of_shards": "1",
        "number_of_replicas": "0",
        "refresh_interval": "1s",
        "max_result_window": "10000"
      }
    }
  }
}
```

Elasticsearch may add `index.creation_date`, `index.uuid`, `index.version.created`, or other attributes; the response above omits them to focus on the four settings.

| Read Option | Purpose |
|---|---|
| `GET /{index}/_settings` | View stored index settings |
| `GET /{index}/_settings/{name}` | Select only specific setting(s) or setting groups by name |
| `flat_settings=true` | Return flat keys like `index.refresh_interval` for easy comparison |
| `include_defaults=true` | Include default values alongside configured settings; useful when a setting is absent from `settings` |

Do not rely solely on `_settings` to conclude the cluster has enough replicas: `number_of_replicas: 1` only reflects the **target**, whereas allocation state must be checked via `/_cluster/health/{index}` or `/_cat/shards/{index}`.

### 3.3. Index a Sample Document

```http
PUT /settings_lesson_000001/_doc/1?refresh=wait_for
{
  "title": "Tìm kiếm toàn văn với Elasticsearch",
  "category": "search",
  "created_at": "2026-11-29"
}

GET /settings_lesson_000001/_search
{
  "query": {
    "match": { "title": "tìm kiếm" }
  }
}
```

`refresh=wait_for` waits for an appropriate refresh so the document can be found right after writing. It is useful for lab checks, though throughput must be considered when an application writes many documents.

## 4. Practice 2 — Changing Dynamic Settings on an Open Index

### 4.1. Updating the Refresh Interval

Suppose you want fewer background refreshes during a large data load:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "refresh_interval": "10s"
  }
}

GET /settings_lesson_000001/_settings/index.refresh_interval
```

The index remains **open** and does not need to be closed/opened to update. However, new documents may appear more slowly in search; applications with near-real-time requirements must re-measure their **freshness SLO**.

To pause **periodic refresh** while loading data:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

The value `-1` disables **periodic refresh**; it does **not** mean Elasticsearch will never refresh by any mechanism, nor does it disable writes/translog or make the index read-only. If you need search to see new data in a lab, you can call `POST /settings_lesson_000001/_refresh` or use an appropriate refresh-wait mechanism. Do not call manual refresh after every document in high-write systems because it consumes resources.

Restore default automatic behavior (remove the explicit override):

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "refresh_interval": null
  }
}

GET /settings_lesson_000001/_settings?include_defaults=true&flat_settings=true
```

**Special behavior of `null`:** The Update Index Settings API uses `null` to **reset a setting to its default**, not to set the literal string `"null"`. Distinguish resetting to default from "reverting to the value used prior to the most recent edit." Defaults also depend on version/deployment and whether shards are search-idle.

### 4.2. Updating the Replica Count

On a cluster with at least two data nodes and sufficient allocation headroom, try increasing replicas:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}

GET /settings_lesson_000001/_settings/index.number_of_replicas
GET /_cluster/health/settings_lesson_000001
GET /_cat/shards/settings_lesson_000001?v=true
```

If there is only **one data node**, a primary and replica of the same shard cannot coexist on that node; the index usually turns **yellow** with `UNASSIGNED` replicas. This is the clearest illustration that **a successful settings update** does not guarantee **the desired operational state**.

Increasing replicas can improve redundancy and concurrent read query capacity when eligible nodes exist; it also costs disk, network, I/O, and refresh/indexing resources. Reduce back to 0 in the lab:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}
```

Use the lab result for observation only. In production, removing replicas strips node fault tolerance and raises the risk of data loss on disk/data failure.

### 4.3. Updating Pagination Limits

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "max_result_window": 20000
  }
}

GET /settings_lesson_000001/_settings/index.max_result_window
```

`index.max_result_window` is dynamic. Yet **being updatable** does not mean **it should be raised indefinitely**: queries with large `from + size` require resources to hold and sort many intermediate results. For deep pagination in Java/Spring Boot, prefer `search_after` combined with point-in-time (PIT) when a consistent snapshot of results is needed; large reporting dashboards may need other strategies depending on business requirements.

Restore the default:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "max_result_window": null
  }
}
```

### 4.4. Why Dynamic Changes Still Require Planning

A settings update can return:

```json
{
  "acknowledged": true
}
```

This only confirms the update was accepted under the API contract. For `number_of_replicas`, wait for shard allocation; for `refresh_interval`, monitor data freshness and ingest throughput; for `max_result_window`, measure heap/latency under load. Never assume a configuration is safe just because it returned HTTP 200 and `acknowledged: true`.

## 5. Practice 3 — Uneditable Static Setting: Primary Shard Count

Suppose you want to increase `index.number_of_shards` of an active index from 1 to 2 to distribute data. If you call:

```http
# Example illustrating an operation that WILL BE REJECTED; do not apply to modify an index.
PUT /settings_lesson_000001/_settings
{
  "index": {
    "number_of_shards": 2
  }
}
```

The result is an error indicating that a static setting cannot be updated that way. **Closing the index and calling it again still does not allow changing `index.number_of_shards`**: this is an exception that is **creation-only**.

Common solutions:

| Approach | When to Consider | Conditions and Limitations |
|---|---|---|
| **New index + `_reindex`** | Want to change primary count, mappings, analyzers, or data layout together | Create mappings/settings first; plan how to handle in-flight writes and swap aliases |
| **Split index** | Want to multiply primaries by a valid factor | Restricted by routing/shard counts, requires suitable source index and storage preparation; check your version |
| **Shrink index** | Want to reduce primaries by a valid factor | Requires placement/read-only/size conditions; often used on older lifecycle indices |
| **Rollover to a new index** | Data grows continuously and new writes need different index settings | Apply new settings/template to the new index; existing backing indices do not auto-change |

In particular, `index.number_of_routing_shards` has conditions tied to **index creation version**; newer 9.x documentation notes routing behavior changes starting in Elasticsearch 9.4. Do not take a split formula from an 8.x index and assume it always applies to every 9.x index. Read the official **Split Index API** guide and test on staging before operating.

## 6. Static Settings Editable When Closed: Analysis

Not every static setting is "creation-only." For example, Update Index Settings documentation allows **adding new analyzer definitions** after **closing the index**, updating analysis settings, and **reopening** it. Note that this operation **temporarily makes the index unreadable and unwritable**.

### 6.1. Optional Practice: Adding a New Analyzer

Perform this on the **lab** index `settings_lesson_000001` only if you are ready to pause the index temporarily. When closed, Elasticsearch blocks search/index operations on that index.

```http
POST /settings_lesson_000001/_close

PUT /settings_lesson_000001/_settings
{
  "analysis": {
    "analyzer": {
      "lowercase_whitespace_lab": {
        "type": "custom",
        "tokenizer": "whitespace",
        "filter": ["lowercase"]
      }
    }
  }
}

POST /settings_lesson_000001/_open
```

Once reopened, the new analyzer can be used for a **new field**, for example:

```http
PUT /settings_lesson_000001/_mapping
{
  "properties": {
    "title_lab_analyzed": {
      "type": "text",
      "analyzer": "lowercase_whitespace_lab"
    }
  }
}

POST /settings_lesson_000001/_analyze
{
  "analyzer": "lowercase_whitespace_lab",
  "text": "Elastic SEARCH"
}
```

The `_analyze` output shows tokens `elastic` and `search` from the created analyzer. Do **not** assume existing indexed documents gain `title_lab_analyzed` values or that the old `title` field is re-analyzed. To change the analyzer of an **existing field along with already-indexed data**, the standard approach is creating a **new index with the right mapping**, reindexing, and switching aliases.

Some API versions support `PUT /{index}/_settings?reopen=true` to automatically close/open the index when applying non-dynamic changes. That mechanism **does not make** `number_of_shards` or index sorting editable on an existing index. Automatic close/open still introduces a service interruption; do not use it as a substitute for a production upgrade plan.

### 6.2. Know When You **Cannot** Close an Index

- A **data stream's write index** cannot be closed. To change analyzers for new incoming data, update the **index template** and **rollover** the data stream to get a new backing index.
- Updating an index template does not update existing backing indices. To re-analyze historical data, plan a corresponding **new data stream/index + reindex**.
- Close/open may require shard recovery time; for large, high-traffic indices, creating a new index and performing an alias cutover is often less disruptive when properly prepared.

## 7. Aliases Enable Changing Static Settings by Switching Indices

An **alias** is a logical name an application can use instead of a physical index name. An alias does not alter index settings; it allows a Java/Spring Data backend to keep querying one stable name while swapping the index behind it.

```text
Before:
Application → alias learning_articles → learning_articles_v1 (1 primary)

Create new index and migrate data:
                         learning_articles_v1 (1 primary)
                                        |
                                    _reindex
                                        v
                         learning_articles_v2 (2 primaries)

After verification and alias switch:
Application → alias learning_articles → learning_articles_v2 (2 primaries)
```

### 7.1. Create the Target Index with New Static Settings

Assume a system already has `learning_articles_v1` with suitable mappings and alias `learning_articles`. Before switching, verify index health, mappings, document counts, and actual write activity.

The standalone lab example below creates both generations:

```http
PUT /learning_articles_v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" }
    }
  }
}

POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "learning_articles_v1",
        "alias": "learning_articles",
        "is_write_index": true
      }
    }
  ]
}

PUT /learning_articles/_doc/1?refresh=wait_for
{
  "title": "Giới thiệu index settings",
  "category": "elasticsearch"
}

PUT /learning_articles_v2
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" }
    }
  }
}
```

`is_write_index: true` designates the index that receives write operations when the alias is used for writing. Because an alias can point to multiple indices, manage the write target explicitly to avoid write errors or writing to the wrong index.

### 7.2. Reindex Does Not Carry Over All Configurations Automatically

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "learning_articles_v1"
  },
  "dest": {
    "index": "learning_articles_v2"
  }
}

GET /learning_articles_v1/_count
GET /learning_articles_v2/_count
GET /learning_articles_v2/_settings/index.number_of_shards
```

`_reindex` copies documents from source to destination; you must **pre-create** the destination with appropriate settings, mappings, and design. Reindex does not automatically copy all mappings/settings/aliases from source to dest. Matching document counts are only an initial check; in real migrations you must also verify content, queries, aggregations, analyzers, mappings, IDs, routing, versioning, and concurrent writes.

**Crucial point under continuous writes:** If v1 still receives writes during reindex, new/updated data may be incomplete in v2. To switch safely, use a tested strategy such as a brief write pause + final delta sync, controlled dual-write/CDC, or snapshot/reconciliation depending on the system. Running `_reindex` once and immediately swapping aliases **does not guarantee** zero lost updates.

### 7.3. Switch the Alias in One Request

After verifying v2 and syncing in-flight writes:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "learning_articles_v1",
        "alias": "learning_articles"
      }
    },
    {
      "add": {
        "index": "learning_articles_v2",
        "alias": "learning_articles",
        "is_write_index": true
      }
    }
  ]
}

GET /_alias/learning_articles
GET /learning_articles/_search
{
  "query": {
    "match": {
      "title": "index settings"
    }
  }
}
```

The `remove` and `add` actions are sent together in the **Aliases API** to switch the target within a single cluster state update, avoiding a gap where the alias is deleted before being recreated by two separate requests. Even though the alias switch is atomic, **write synchronization and data consistency** between v1/v2 still require a separate plan. Also keep v1 until verification is complete and a rollback/recovery plan is established; do not rush to delete the old index.

In applications, search/write URLs or repository configs should point to the `learning_articles` alias rather than hard-coding `learning_articles_v1`. This is useful when changing the number of primary shards, altering analyzers/mappings, or deploying new index versions.

## 8. Index Templates, Data Streams, and Configuration Precedence

### 8.1. Templates Apply Only to Future Indices

`PUT /_index_template/{name}` defines configurations applied when creating new indices or data stream backing indices. Changes to a template **do not cause existing indices to change automatically**. This is especially important for static settings.

Example:

```http
PUT /_index_template/learning_articles_template
{
  "index_patterns": ["learning-articles-*"],
  "priority": 200,
  "template": {
    "settings": {
      "number_of_shards": 2,
      "number_of_replicas": 1,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "title": { "type": "text" },
        "category": { "type": "keyword" }
      }
    }
  }
}
```

New indices matching the pattern and matched by this template receive the corresponding configuration unless overridden by higher-precedence settings. When the **Create Index API** passes settings/mappings directly, they can override matching parts of the template. If multiple templates match a name, Elasticsearch picks the template by **priority**; component templates merge according to their own precedence rules.

**Common misconception to avoid:** updating a template from `number_of_shards:1` to `2` will not "upgrade" an existing index from 1 primary to 2 primaries. You must create a new index generation and migrate data/aliases or rollover as appropriate.

### 8.2. How Are Data Streams Different?

A data stream consists of **backing indices** and a single **write index** at any given time. When calling the Update Index Settings API on a data stream name, setting changes generally apply to targeted backing indices according to the API contract; to update only one specific backing index, target its exact supported name/target. In particular, changing analysis for the write index cannot be done by closing it; update the template and rollover instead. Existing backing indices are not automatically re-analyzed.

On Elastic Cloud **Serverless**, only a subset of index settings is supported; default refresh and shard management capabilities differ from self-managed clusters. Never transfer all self-managed node/index lifecycle commands to Serverless without consulting the supported settings catalog.

### 8.3. Do Not Confuse with Cluster Settings

`index.refresh_interval` is per-index. By contrast, settings such as `cluster.routing.allocation.*` are cluster-level settings updated via `PUT /_cluster/settings` with broader impact. Just because a cluster setting is documented as **dynamic** does not mean it can be sent to `PUT /{index}/_settings`.

## 9. Impact on Search, Data, and Java/Spring Data Elasticsearch

| Change | Potential Positive Impact | Risks or Metrics to Measure |
|---|---|---|
| Increase `number_of_replicas` | Redundancy and read throughput when nodes suffice | Disk/CPU/network, recovery, unassigned replicas if nodes are lacking |
| Increase `refresh_interval` | Fewer refreshes, can improve bulk ingest | Search results reflect new writes later |
| Set `refresh_interval: -1` | Avoids periodic refresh during bulk phases | Needs a mechanism to restore refresh and measure visibility |
| Increase `max_result_window` | Allows larger `from + size` short-term | Increases memory and processing time; easily pushes p95/p99 up |
| Change index sorting on a new index | Can optimize matching queries/sorts | Higher write/merge cost; benchmark before deciding |
| Change analyzer via a new index | Fixes full-text search/relevance behavior and language handling | Search results change; requires reindexing and quality comparison |
| Change primary shard count via a new index | Better distribution of data/resources | Reindex, routing, latency, storage, and complex cutover |

In the Java API Client, corresponding operations are grouped under **Indices API** (e.g., `indices.getSettings`, `indices.putSettings`, `indices.create`), while queries go through **Search API**. In Spring Data Elasticsearch, index operations typically go through `IndexOperations` or a dedicated admin layer depending on the Spring Data version. Only administrative accounts/pipelines should have permission to alter index settings; end-user search services should keep **read** privileges on the necessary indices/aliases.

Design tips for Spring Boot applications:

1. Use a fixed alias name such as `learning_articles` in repositories or search request callers.
2. Keep **settings/mappings/templates** under project version control, reviewed similarly to database schema changes.
3. Use a dedicated migration/admin job to create new indices, reindex, and swap aliases; do not alter sensitive settings inside user request paths.
4. Measure p50/p95/p99 search latency, search freshness, indexing throughput, unassigned replica count, and disk usage after every config change.
5. When changing analyzers, compare **relevance scoring**, Vietnamese search results, and aggregations on a baseline query set rather than comparing document counts alone.

## 10. Checks Before and After Updating

A safe operational checklist may include:

1. **Confirm target:** which index, which alias, is it part of a data stream, self-managed or Serverless, which version?
2. **Classify:** check the setting in the official docs for that exact version; is it dynamic, static-closed, or static-create-only?
3. **Capture baseline:** `GET /{index}/_settings`, mappings, health, shard placement, traffic, and relevant metrics.
4. **Estimate impact:** will it change data freshness, create replicas, increase storage, close the index, or require reindexing?
5. **Apply on staging/lab:** change only the necessary setting; avoid cluster-wide `PUT /_settings` when targeting a single index.
6. **Readback:** read back the setting value, check `acknowledged`, and inspect shard/cluster status.
7. **Measure operational quality:** compare before/after under the same workload, tracking errors/timeouts, p95/p99, throughput, refresh, recovery, and query correctness.
8. **Revert or proceed:** reset dynamic settings with `null` if needed; for static settings, follow the tested index versioning and alias cutover/rollback plan.

### Distinguishing Three Types of "Revert"

- **Reset dynamic to default:** `PUT /{index}/_settings` with `null` to remove an explicit override.
- **Revert to previous configuration:** explicitly set the **recorded previous value**, since the default is not necessarily the same as the prior value.
- **Rollback after reindex/alias cutover:** pointing the alias back to v1 requires accounting for writes that occurred on v2, mapping compatibility, and bidirectional syncing; flipping the alias back alone does not move new data back to v1.

## 11. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `illegal_argument_exception` when updating `number_of_shards` | Setting is creation-only | Create a new index/reindex or evaluate Split/Shrink API if eligible |
| API reports setting is not dynamic on an open index | Setting is static | Check docs: is it updatable when closed? Consider downtime |
| Closed index still cannot update index sorting | `index.sort.*` is creation-only | Create a new index with index sorting and reindex |
| PUT settings succeeds, but index is yellow | Replicas cannot all be allocated | `GET /_cluster/health/{index}`, `GET /_cat/shards/{index}`, allocation explain |
| New documents not appearing in search | Periodic/conditional refresh hasn't run yet | Check `refresh_interval`, `refresh=wait_for`, and freshness SLO |
| Slow deep pagination after increasing `max_result_window` | Heap and fan-out grow with `from + size` | Use `search_after`/PIT or revise pagination strategy |
| Template updated, but existing indices unchanged | Template applies only at index/backing index creation | Rollover or migrate to a new index |
| `_reindex` completed, but recent updates missing | Writes continued hitting the source during reindex | Reconciliation/catch-up, write pause, or controlled dual-write |
| `403 security_exception` | Account lacks `manage` or required privileges | Use an admin account with least-privilege permissions |
| Setting valid on self-managed rejected on Serverless | Not in the Serverless supported settings set | Check the supported settings catalog and Serverless management model |

Do not ignore `error.type`, `error.reason`, and the index/setting name in HTTP error responses. Likewise, a configuration issue on a **specific index** should not be solved by changing **cluster-wide** settings unnecessarily.

## 12. Self-Check Questions and Exercises

**Q1.** Create index `books` with `number_of_shards: 1`. After storing 10 million documents, can you use `PUT /books/_settings` to change it to 4 primary shards?  
*Hint:* No. That is a **creation-only** static setting; consider split/shrink under preconditions or a new index + reindex.

**Q2.** You have two data nodes and an index with `number_of_replicas: 0`. Does increasing it to 1 require closing the index, and what else must you check?  
*Hint:* It is **dynamic**; no need to close. Check shard allocation, disk, recovery, and cluster health.

**Q3.** How do `index.refresh_interval: "10s"` and `index.refresh_interval: -1` differ?  
*Hint:* 10 seconds is the periodic refresh interval; `-1` disables periodic refresh. It does not mean data will never be refreshed by other mechanisms.

**Q4.** `index.max_result_window` can be changed while the index is open. Should you raise it from 10,000 to 1,000,000 for convenient pagination?  
*Hint:* Do not do so just because the API accepts it; measure memory/latency and consider `search_after`/PIT.

**Q5.** Why does adding a custom analyzer on a closed index **not** automatically change how older documents are analyzed?  
*Hint:* Tokens were already indexed using the old analyzer; you must reindex data with the appropriate mapping.

**Q6.** Does updating an index template from 1 primary to 3 primaries increase shards on already-existing indices?  
*Hint:* No. Templates apply to indices/backing indices created afterward.

**Q7.** Once reindexing finishes and the alias is switched atomically, are you guaranteed not to lose the latest updates?  
*Hint:* Not yet; you need a plan to sync changes written during reindexing and verify before cutover.

**Q8.** Why can `number_of_replicas: 1` show up in settings while the index stays yellow?  
*Hint:* The setting value is the target; replicas still have to be successfully **allocated** on eligible nodes.

## 13. Official References

1. [Index settings — static vs dynamic, setting modules](https://www.elastic.co/docs/reference/elasticsearch/index-settings).
2. [General index settings — number_of_shards, replicas, refresh_interval, max_result_window](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules).
3. [Get index settings API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-get-settings).
4. [Update index settings API — update, reset to default, reopen, and analyzers](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-settings).
5. [Create index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-create).
6. [Close index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-close) and [Open index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-open).
7. [Index sorting settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/sorting).
8. [Index templates](https://www.elastic.co/docs/manage-data/data-store/templates) and [Create/update index template API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-index-template).
9. [Index aliases — coordinating index transitions](https://www.elastic.co/docs/manage-data/data-store/aliases).
10. [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex).
11. [Split index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-split) and [Shrink index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-shrink).
12. [Search after / pagination](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results).
13. [Supported Serverless index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/serverless-index-settings).

**Static/dynamic** classification, close/open support, and limits of each setting are defined per **Elasticsearch version and deployment type**. When making production changes, rely on current API documentation, cluster metrics, and a tested recovery plan.
