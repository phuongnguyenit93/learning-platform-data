# Migrating Mappings to a New Index Using Reindex and Aliases

Once an Elasticsearch index holds data, many mapping changes cannot be applied in place. For example, changing a field type from double to scaled_float, changing a text field's analyzer, or converting a field from text to keyword typically requires creating a new index and reindexing the data.

This hands-on lab belongs to the **Integrated Labs** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. We will migrate product data from products-v1 to products-v2, modify the mapping, use the Reindex API to copy documents, verify the results, and switch the application to the new index using aliases. The guide also covers keeping data consistent when new writes continue occurring during reindexing.

## 1. When Is Reindexing Required?

Mappings determine how Elasticsearch analyzes and stores fields. Some mapping properties can be added or adjusted, yet changing the data type of an existing field is usually disallowed because existing data has already been indexed under the old structure.

For instance, an old index has a price field typed as double. The application wants to store prices with fixed decimal precision using scaled_float, or the name field needs a new analyzer tailored to a language. You cannot simply edit the old index's mapping and expect Elasticsearch to rebuild inverted indices from _source.

The standard workflow is:

1. Create the target index with new settings and mappings.
2. Copy documents from the source index to the target index via the Reindex API.
3. Verify document counts, mappings, data, and queries.
4. Switch read/write aliases to the new index.
5. Monitor the application while keeping the old index for planned rollback.
6. Delete the old index only after the retention window expires and rollback is confirmed unnecessary.

Reindex copies documents from the source index's _source. This API does not automatically copy settings, mappings, templates, aliases, or ILM policies from the source index. Those components must be provisioned separately on the target index.

The source index must have `_source` enabled because the Reindex API reads document contents from it. If `_source` is disabled or required data is no longer in `_source`, identify another data source and an appropriate ingestion pipeline before starting migration.

## 2. Pre- and Post-Migration Architecture

Using versioned index names identifies which physical index serves the application. Applications access data through stable aliases, such as products-read and products-write.

Before migration:

```mermaid
flowchart LR
    App["Application"] --> ReadAlias["products-read"]
    App --> WriteAlias["products-write"]
    ReadAlias --> V1["products-v1"]
    WriteAlias --> V1
```

After cutover:

```mermaid
flowchart LR
    App["Application"] --> ReadAlias["products-read"]
    App --> WriteAlias["products-write"]
    ReadAlias --> V2["products-v2"]
    WriteAlias --> V2
    V1["products-v1<br/>retained for rollback"]
```

Aliases let you swap physical indices without changing endpoints across the entire application. Updating multiple aliases in a single _aliases request is applied atomically by Elasticsearch at the cluster state level: all actions in the request are processed as one alias update.

Both read and write aliases can point to the same index. Separating them allows adjusting read and write paths independently later and prevents applications from accidentally writing to a multi-index read alias.

## 3. Preparing the Source Index and Aliases

This example uses product data. The source index has a simple mapping:

```json
PUT /products-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
```

One shard and zero replicas fit a single-node lab. In production, choose shard counts, replicas, refresh intervals, and allocation based on data size, topology, and recovery goals.

Load a few sample documents:

```json
POST /products-v1/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"product_id":"p-1001","name":"Mechanical Keyboard","description":"Bàn phím cơ dùng cho công việc và chơi game","category":"keyboard","price":89.9,"updated_at":"2025-01-10T09:30:00Z"}
{"index":{"_id":"p-1002"}}
{"product_id":"p-1002","name":"Wireless Mouse","description":"Chuột không dây có cảm biến quang học","category":"mouse","price":35.5,"updated_at":"2025-01-11T10:00:00Z"}
{"index":{"_id":"p-1003"}}
{"product_id":"p-1003","name":"USB-C Hub","description":"Bộ chuyển đổi USB-C nhiều cổng","category":"accessory","price":49.0,"updated_at":"2025-01-12T08:15:00Z"}
```

Create read and write aliases on the source index:

```json
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

From this point forward, the application should use products-read for queries and products-write for writes. Before migrating, verify applications and background jobs no longer access products-v1 directly; if any direct write path remains, switching the alias will fail to redirect those writes to the new index.

Inspect aliases and document count:

```http
GET /_alias/products-read
GET /_alias/products-write
GET /products-v1/_count
GET /products-v1/_mapping
```

Record the count, mapping, settings, aliases, key queries, and capture timestamp as a baseline for post-migration comparison.

## 4. Designing the New Mapping

Assume the new version requires these changes:

- name gets a multi-field name.raw for sorting and exact matching.
- name and description use a custom analyzer to normalize letter casing and Vietnamese diacritics in the example.
- price changes from double to scaled_float with a factor of 100 to represent two decimal places.
- category remains keyword.
- updated_at uses explicitly declared date formats.

Create the target index before running reindex:

```json
PUT /products-v2
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "folded_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "category_normalizer": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "analyzer": "folded_text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "folded_text"
      },
      "category": {
        "type": "keyword",
        "normalizer": "category_normalizer"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "updated_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      }
    }
  }
}
```

The target mapping may differ from the source mapping, yet must be compatible with all values in `_source` being copied. The folded_text analyzer uses the standard tokenizer, lowercase, and asciifolding to normalize letter casing and accents; this is an example for basic text search, whereas Vietnamese applications should evaluate word segmentation and specialized analyzers further. With scaled_float, Elasticsearch multiplies the value by scaling_factor and stores it as a scaled integer; upon reading, the value is represented according to that scale. Choose a factor matching business precision and verify rounding behavior at boundary values.

dynamic: strict causes Elasticsearch to reject documents containing unmapped fields. This is useful for fixed-schema fixtures because field-name typos are caught immediately upon indexing. For applications requiring dynamic fields, test that policy in a separate suite or use an appropriate dynamic mapping.

The category_normalizer applies only to keyword fields. It normalizes values for matching and aggregations without turning the field into text for full-text search.

Check the target mapping before loading data:

```http
GET /products-v2/_mapping
GET /products-v2/_settings
```

Do not point aliases named products-read or products-write to the target index before cutover. During migration, application aliases continue serving the source index.

## 5. Running the Reindex API

For small datasets, you can run reindex synchronously to observe results immediately:

```json
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create",
    "routing": "keep"
  }
}
```

Reindex reads `_source` from each document in the source index and writes it to the target index. Without a script, document contents remain unchanged. Document IDs are preserved, so IDs p-1001, p-1002, and p-1003 remain in the new index. `routing: keep` preserves custom routing of source documents; if the application uses custom routing or parent/child relationships, verify routing and join fields after reindexing.

op_type: create instructs Elasticsearch to create only new documents at the destination. If an ID already exists, that operation raises a version conflict. For a fresh empty target index, expected conflicts equal 0. Do not use conflicts=proceed to mask data errors; use it only when skipping duplicate IDs is explicitly intended and you have reporting for skipped counts.

The reindex response contains key fields:

- total: total documents processed.
- created: documents created in the target index.
- updated: documents updated when using a write mode permitting updates.
- version_conflicts: count of version conflicts.
- failures: per-operation read or write errors.
- batches: number of batches processed.

For the lab example, expect total and created equal to 3, version_conflicts equal to 0, and empty failures.

### Running Reindex Asynchronously for Large Datasets

For large datasets, do not hold an HTTP request open until the job finishes. Run it as a background task:

```json
POST /_reindex?wait_for_completion=false
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  },
  "slices": "auto"
}
```

The response returns a task ID. Use this ID to monitor progress:

```http
GET /_tasks/<task_id>
```

You can cancel the task if needed:

```http
POST /_tasks/<task_id>/_cancel
```

A canceled task may have already written a subset of documents to the target. Before rerunning, determine how to handle already-written data: delete and recreate the target index, or use a controlled write strategy to resume. Do not treat task cancellation as an automatic rollback.

For large indices, slices: auto splits the work into slices for parallel execution. Too many slices can spike CPU, heap, and I/O load on both source and destination. Start with a moderate load, monitor search/indexing latency, thread pools, and disk, then tune. You can throttle throughput with the Reindex API's requests_per_second parameter to reduce cluster pressure.

### Transforming Data During Reindex

If the new mapping requires reshaping documents, the Reindex API supports a script in the request. The example below illustrates renaming an old legacy_category field to category when writing to the target index:

```json
POST /_reindex
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  },
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.category == null && ctx._source.legacy_category != null) { ctx._source.category = ctx._source.remove('legacy_category'); }"
  }
}
```

Use scripts only after defining exact transformation rules and testing documents covering all cases: old field populated, new field already present, both present, and both missing. A script alters data in the destination copy; it does not modify documents in the source index.

## 6. Reindex Does Not Automatically Sync New Writes

Reindex is not continuous replication. It reads source data from a snapshot search context created when the job starts. Documents added or updated after that moment are not automatically copied to the target; deletes occurring after that moment are not reflected in the new index either.

This is the single most critical detail when migrating while the application remains live.

### Simple Approach: Pause Writes

For small systems or during a maintenance window, the simplest workflow is:

1. Block or pause all writes to the source index.
2. Wait for in-flight write requests to complete.
3. Run reindex.
4. Verify counts, mappings, and queries.
5. Switch read/write aliases to the new index.
6. Resume writes.

This is easy to verify because the source does not change during reindexing. The trade-off is that write downtime lasts as long as data copying and verification take.

### Minimizing Downtime: Background Reindex and Change Replay

For systems that must continue accepting writes, you can run initial reindexing while the application writes to the source index, while capturing every change occurring after reindexing begins.

One implementation uses a transactional outbox or change data capture:

1. Start recording create, update, and delete events into an outbox or ordered log.
2. Record the migration start watermark or offset.
3. Run full background reindex from products-v1 to products-v2.
4. Replay events after the watermark onto the target index in order.
5. Briefly pause writes and wait for in-flight requests to finish.
6. Replay remaining events up to the final watermark.
7. Verify counts and critical data, then switch aliases.
8. Resume writes through the new alias and continue normal consumer processing.

For update events, events should contain full document state or sufficient data to update accurately. For delete events, issue matching delete operations against the target index. If the system lacks an outbox or CDC, an updated_at-based delta scan may work under appropriate conditions, though you must carefully handle deleted documents, identical timestamps, clock skew, and updates occurring during the delta scan.

Direct dual-writes from the application to both indices are another option, but introduce the risk of succeeding on one index while failing on the other. Dual-writes require retries, idempotency, reconciliation, and handling partial failures. An outbox or durable event log usually provides clearer control and replayability.

Never switch aliases solely because the reindex task finished. You must finish processing changes generated during reindexing and confirm no unsynchronized data gap remains.

## 7. Verifying Data After Reindex

Before cutover, check document counts on both indices:

```http
POST /products-v1/_refresh
POST /products-v2/_refresh
GET /products-v1/_count
GET /products-v2/_count
```

In a lab with no concurrent writes, both counts must be equal. In systems receiving new writes, compare counts only after syncing deltas or pausing writes and aligning on the same watermark.

Compare mappings:

```http
GET /products-v1/_mapping
GET /products-v2/_mapping
```

Inspect key settings, aliases, templates, and lifecycle policies:

```http
GET /products-v1/_settings
GET /products-v2/_settings
GET /_alias/products-read
GET /_alias/products-write
GET /_index_template
GET /_ilm/policy
```

The target mapping is intentionally modified, so it need not match the source mapping verbatim. Verify each planned change: price is scaled_float, name.raw is keyword, description uses the intended analyzer, and required fields are not missing.

Inspect several documents by ID:

```json
GET /products-v2/_doc/p-1001
GET /products-v2/_doc/p-1002
GET /products-v2/_doc/p-1003
```

Test queries the application actually runs:

```json
POST /products-v2/_search
{
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

Test filtering by category and sorting by price:

```json
POST /products-v2/_search
{
  "query": {
    "term": {
      "category": "keyboard"
    }
  },
  "sort": [
    { "price": "asc" },
    { "product_id": "asc" }
  ]
}
```

Because the new mapping uses scaled_float, compare values before and after migration for cases with many decimal places. Choose rounding rules appropriate for business requirements and document acceptable tolerances. Do not compare only document counts; verify key field values and query outputs as well.

You can use aggregations to compare category distributions or price ranges:

```json
POST /products-v2/_search
{
  "size": 0,
  "aggs": {
    "categories": {
      "terms": {
        "field": "category"
      }
    },
    "price_stats": {
      "stats": {
        "field": "price"
      }
    }
  }
}
```

If there is a new analyzer, use the Analyze API to inspect tokens and run relevance evaluation queries. If the mapping has nested fields, vector fields, geo fields, or runtime fields, add dedicated assertions for each type.

## 8. Atomically Switching Aliases to the New Index

Perform cutover only after the target index finishes reindexing, data is synced up to the final watermark, key queries pass, and the application is ready to use the aliases.

Switch both read and write aliases in a single request:

```json
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-write"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

If an alias points to multiple indices, identify all existing alias associations and remove only the links belonging to this migration. Do not use a broad alias deletion action if the alias is shared across other indices.

Verify after cutover:

```http
GET /_alias/products-read
GET /_alias/products-write
GET /products-read/_count
GET /products-write/_mapping
```

Next, run smoke tests through the aliases, not just directly against products-v2. Write a test document via products-write, read it back via products-read, confirm data lands in the target index, and verify application requests no longer reference the old physical index name.

A write alias should have a single unambiguous destination index. If a write alias spans multiple indices, declare is_write_index so Elasticsearch knows where writes go. For multi-index read aliases, queries merge results from all backing indices; verify that is the intended behavior.

## 9. Updating Index Templates and Lifecycle Policies

If the application creates new indices daily, per tenant, or on rollover, creating products-v2 alone is insufficient. Update index templates or component templates so indices created after migration receive the new mapping and settings.

Example index template for product indices:

```json
PUT /_index_template/products-template
{
  "index_patterns": ["products-*"],
  "priority": 200,
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "analysis": {
        "analyzer": {
          "folded_text": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "asciifolding"]
          }
        },
        "normalizer": {
          "category_normalizer": {
            "type": "custom",
            "filter": ["lowercase", "asciifolding"]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "product_id": {
          "type": "keyword"
        },
        "name": {
          "type": "text",
          "analyzer": "folded_text",
          "fields": {
            "raw": {
              "type": "keyword"
            }
          }
        },
        "category": {
          "type": "keyword",
          "normalizer": "category_normalizer"
        },
        "description": {
          "type": "text",
          "analyzer": "folded_text"
        },
        "price": {
          "type": "scaled_float",
          "scaling_factor": 100
        },
        "updated_at": {
          "type": "date",
          "format": "strict_date_optional_time||epoch_millis"
        }
      }
    }
  }
}
```

In a real template, include all required mappings, analyzers, aliases, settings, component templates, and lifecycle policies. Check which template matches the pattern and which priority wins before creating new indices. If multiple templates match, configurations may merge according to composable template rules; verify the simulated output before applying.

Templates apply only when creating new indices; they do not update mappings of existing products-v1 or products-v2 indices. The example keeps replicas disabled to fit a single-node lab; production must configure replicas and shards for actual topology.

You can simulate the resulting configuration for an index name:

```http
POST /_index_template/_simulate_index/products-v3
```

If using ILM, verify the new policy and how rollover aliases behave with the new index version. Avoid leaving an application alias pointing to the new index while a rollover policy still creates subsequent indices with the old mapping.

## 10. Rollback Plan

Retain products-v1 during an observation window. If mapping or query issues appear after cutover, switching aliases back to the old index quickly restores the read path:

```json
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v2",
        "alias": "products-read"
      }
    },
    {
      "remove": {
        "index": "products-v2",
        "alias": "products-write"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v1",
        "alias": "products-write",
        "is_write_index": true
      }
    }
  ]
}
```

However, an alias rollback only switches the read/write target. It does not copy documents written to products-v2 after cutover back to the old index. If new writes occurred, pointing the alias back to products-v1 can hide those changes from the application.

Before migrating, choose a reverse-sync strategy:

- Pause writes after cutover during the observation period and permit rollback only before resuming writes.
- Maintain an outbox/CDC stream to replay post-cutover changes to the old index if rollback is needed.
- On rollback, pause writes, sync deltas from the new index back to the old index using tested rules, verify, and then switch aliases.
- If reverse sync is not possible, define explicit rollback criteria and accept potential data loss before deploying.

Do not delete the old index immediately after switching aliases. Delete it only after the observation window ends, backups are verified, and the service owner signs off on the migration.

## 11. Common Issues

| Symptom | Cause | Resolution |
|---|---|---|
| Reindex fails due to mapping | Source field incompatible with target type or strict target mapping lacks field | Inspect `_source`, mapping, and error list in response |
| `version_conflicts` greater than 0 | ID already exists in target or job was run twice | Define write policy; clean target index or handle conflicts intentionally |
| Counts differ between indices | Reindex incomplete, concurrent writes, or documents rejected | Wait for task, sync deltas, and compare at the same watermark |
| Alias switch fails | Alias missing or current index/alias links differ from assumptions | Inspect `_alias` before constructing the cutover request |
| App still writes to old index | A client or job hardcodes the physical index name | Locate and move all producers to the write alias |
| Post-migration queries return different results | Analyzer, normalizer, mapping, or data changed | Run Analyze API, check mapping, and run query evaluation suite |
| Rollback loses new documents | Post-cutover writes went only to the new index | Reverse-sync deltas or halt writes before rolling back |
| Reindex overloads cluster | Too many slices or write rate exceeds cluster capacity | Reduce concurrency, set `requests_per_second`, monitor heap and I/O |

When the Reindex API returns failures, read every error rather than checking only created. A request can process most documents while failing to write a subset. Never cut over while unexplained failures remain.

## 12. Migration Completion Checklist

- [ ] Recorded baseline counts, mappings, settings, aliases, and queries of the source index.
- [ ] Verified applications and background jobs use aliases instead of physical index names.
- [ ] Created target index with verified mappings, analyzers, and settings.
- [ ] Checked that all `_source` fields are compatible with the target mapping.
- [ ] Reindex completed with empty failures and explained conflicts.
- [ ] Synced changes occurring after reindex began.
- [ ] Compared counts, sample documents, queries, and aggregations.
- [ ] Checked related templates, ILM policies, data streams, or rollover aliases.
- [ ] Switched read and write aliases in a single `_aliases` request.
- [ ] Ran smoke tests through aliases after cutover.
- [ ] Verified rollback plan and handling of post-cutover writes.
- [ ] Retained old index for the agreed retention period.

## 13. Suggested Practice Workflow

To practice in the lab, follow this order:

1. Create products-v1, load three sample documents, and configure read/write aliases.
2. Record counts, mappings, and query results on the source index.
3. Create products-v2 with scaled_float, multi-fields, and the new analyzer.
4. Run the Reindex API with `op_type: create`.
5. Inspect the response, counts, documents by ID, and representative queries.
6. Simulate new writes occurring during reindexing and design a delta sync strategy.
7. Switch read/write aliases in a single `_aliases` request.
8. Send a new document through the write alias and read it back through the read alias.
9. Practice rollback in the lab environment, including handling documents created after cutover.
10. Delete the source index only after migration is confirmed and the retention period ends.

The lab is complete once the new index has the right mapping, data is fully transferred, the application accesses it via aliases, concurrent writes are synchronized, and the rollback plan is verified. Reindex moves data between two index structures; aliases control the application's access point. Combining these two mechanisms establishes a controlled migration workflow that minimizes downtime during mapping changes.
