# Choosing Which Fields to Index, Enable Doc Values, and Store `_source`

An Elasticsearch document can contain many fields, yet not every field needs to participate in searching, filtering, sorting, aggregations, or script processing. Every data structure created for a field consumes storage and adds work when indexing documents. Enabling every capability for every field can make an index substantially larger without delivering value to real queries.

Good mapping design starts by determining what the application needs to do with each field. Elasticsearch provides three primary mechanisms to distinguish:

- **`index`** creates structures for efficient querying, typically an inverted index or specialized data-type-specific structures.
- **`doc_values`** stores values in columnar form for per-document access, suitable for sorting, aggregations, and scripts.
- **`_source`** retains the JSON payload sent when indexing the document so documents can be retrieved, updated, or reindexed.

Beyond those three mechanisms, mappings also offer `store` to store individual fields separately for fetching. `store` does not replace the inverted index, doc values, or `_source`.

## 1. Three Ways Elasticsearch Stores and Accesses Data

### 1.1. `index`: structures for searching

When a field has `index: true`, Elasticsearch builds data structures to query that field efficiently. For `text` and `keyword`, an inverted index maps terms to the documents containing them. For numbers, dates, booleans, IPs, and coordinates, Elasticsearch uses structures tailored to the data type, such as point structures for range queries.

For example, a `keyword` field `status` can be used in a `term` query to quickly locate documents with status `PAID`. A `text` field `description` is analyzed into tokens to support `match` and full-text queries.

The `index` parameter accepts `true` or `false`, defaulting to `true` for most indexable fields. When set to `index: false`, the field has no standard search structure. Certain data types can still be queried via doc values if doc values are enabled, but doing so scans values across the index and is much slower than querying through index structures. Other fields cannot be queried at all when unindexed.

### 1.2. `doc_values`: columnar structures for sorting and aggregations

An inverted index answers "which documents contain this term?". Sorting, aggregations, and accessing a field's value per document require the reverse lookup: "what value does this document have in this field?". `doc_values` solves that need with a columnar structure built at index time and stored on disk.

Doc values are typically enabled by default for supported fields. They serve:

- Sorting by field, such as lowest-priced products first.
- Aggregations, such as counting orders by status or computing average order value.
- Accessing field values in Painless scripts via `doc['field']`.
- Certain queries on doc-value-only fields, at a higher cost than normal queries.

Doc values are not a copy of the entire JSON. They store field values in columnar form and may normalize representation relative to the original JSON. Therefore, when returning documents in their exact input structure is required, rely on `_source`.

Most fields supporting doc values enable them by default. `text` and `match_only_text` support doc values but leave them disabled by default. If you are certain sorting, aggregations, or reading the field via scripts are never needed, you can set `doc_values: false` to save space. With doc values disabled, the field remains searchable if `index` stays enabled, but doc values will no longer be available for the operations above.

### 1.3. `_source`: the JSON content of the document

`_source` is a metadata field holding the original JSON body sent when indexing a document. Elasticsearch stores `_source` by default to return documents in Get/Search responses and support operations needing the original content.

`_source` is not an inverted index and cannot itself be used for searching. For instance, if `description` exists only in `_source` without an index structure, Elasticsearch cannot execute a `match` query on that field.

`_source` is critical for:

- Retrieving documents for the application to display or process.
- The `update` and `update_by_query` APIs, because Elasticsearch must read the current document to apply changes.
- The `_reindex` API, which uses source content to create documents in the destination index.
- Certain highlighting workflows and inspecting indexed data.
- Investigating query issues by inspecting actual input data.

Disabling `_source` can save disk space, but removes many operational capabilities. Consider it only after verifying that required features do not depend on source and having a long-term plan to substitute source data.

### 1.4. Quick comparison

| Mechanism | Question It Answers | Common Uses | Costs to Consider |
|---|---|---|---|
| `index` | Which documents match a term, range, or search condition? | Full-text, term, range, filter, geo queries | Index storage and ingest-time work |
| `doc_values` | What is the field's value for a document? | Sort, aggregations, scripts, some doc-value-only queries | Columnar storage and ingest-time work |
| `_source` | What is the original JSON document? | Fetch, update, reindex, debugging | Source storage and read/decompression cost |
| `store` | Which individual field values must be fetched independently? | `stored_fields` | Stored fields storage and an extra storage structure |

A single field can use multiple mechanisms simultaneously. For example, `price` can be indexed for range filtering, have doc values for sorting and aggregations, and appear in `_source` for returning documents.

## 2. Deciding Which Fields Need Indexing

Do not decide based solely on field name or data type. Examine every path the field takes in the application: queries, filters, sorting, aggregations, scripts, fetching, and updates.

### 2.1. Categorizing by usage

| How Application Uses Field | Typically Suitable Configuration | Reason |
|---|---|---|
| Full-text search | `text` with `index: true` | Analyzer produces tokens and an inverted index for text search |
| Exact match, filter, facet | `keyword` with `index: true`, `doc_values: true` | Fast exact lookups while supporting aggregations and sorting |
| Range query on numbers/dates | `integer`, `long`, `float`, `double`, `date`, etc. with `index: true` | Specialized index structures support range queries |
| Frequent sorting or aggregations | Appropriate data type with `doc_values: true` | Efficient columnar access |
| Only occasional filtering on a numeric or keyword field | Can consider `index: false` while keeping `doc_values: true` | Reduces index structures in exchange for slower doc-value-only queries |
| Display only or retained for downstream processing | Keep in `_source`; do not index if searching is unnecessary | Avoids building unused search structures |
| Used in sort/aggregation scripts | Keep `doc_values: true` if field type supports it | Scripts can read values via `doc['field']` |
| No search, no sort, no aggregation, no script | Can disable `index` and `doc_values` if data type permits | Stores values only in source to fetch when needed |

Evaluate the frequency and criticality of the operation. A rarely filtered field may suit doc-value-only. However, a field present in every search query, authorization check, or tenant filter needs index structures to sustain predictable latency.

### 2.2. Fields that usually need indexing

These fields typically need indexing if they appear in search or filter conditions:

- Names, titles, descriptions, and bodies requiring full-text search.
- Business IDs, SKUs, emails, statuses, and event types requiring exact match.
- Timestamps, prices, quantities, and scores used in range queries.
- Tenant IDs or owner IDs if queries routinely filter by data scope.
- IPs, geo locations, or bounding boxes if the application runs corresponding queries.

For fields used to filter data by tenant or access permissions, exercise particular caution before disabling indexing. Doc-value-only queries may still return accurate results for some field types, but carry high scanning cost; this change can impact both latency and load capacity.

### 2.3. Fields that may not need indexing

These fields may only need to be stored in `_source`:

- Auxiliary content used solely for display, not search.
- Raw JSON retained for reconciliation or forwarding to other systems.
- Internal notes absent from search criteria.
- Debug payloads with short retention that are never queried.
- Fields used only by the application after fetching documents.

If an object only needs to be stored verbatim without generating mappings for subfields, consider `enabled: false` on the object. Elasticsearch preserves the content in `_source` without analyzing subfields for indexing. This differs from `dynamic: false`; choose according to schema goals and desired behavior for new fields.

Do not index every field simply because dynamic mapping can auto-create mappings. A payload with hundreds of variable keys can bloat mappings, metadata, and storage. Define schemas, field limits, and handling for new fields before ingesting into an index.

## 3. Choosing `doc_values` by Field Type

Doc values are usually enabled by default for `keyword`, numeric types, `date`, `boolean`, `ip`, `geo_point`, and many others. `text` and `match_only_text` leave them off by default. Some field types have specific restrictions; check the field type's documentation before configuring.

| Field Type / Scenario | Typical `index` | Typical `doc_values` | Notes |
|---|---:|---:|---|
| `text` | `true` when full-text search is needed | Default `false` | Use a `keyword` multi-field for sort/facet; enabling fielddata on text can consume heavy heap |
| `keyword` | `true` for exact match and filtering | `true` | Ideal for sorting, terms aggregations, and scripts |
| `long`, `integer`, `double`, `float` | `true` for frequent term/range queries | `true` if sort/aggregation/script is needed | Can use doc-value-only for rarely queried fields |
| `date`, `date_nanos` | `true` for range/time filters | `true` | Commonly needs both time queries and histograms/sorting |
| `boolean`, `ip`, `geo_point` | `true` if corresponding queries exist | `true` when sort/aggregation/script is needed | These types support doc-value queries if index is disabled, though slower |
| Display-only field | Can be `false` | Can be `false` | `_source` can still retain the value |
| `wildcard` | Per wildcard search needs | Cannot disable doc values | Check field-type-specific constraints |

### 3.1. Doc-value-only fields

For numeric, date, boolean, IP, geo_point, and keyword types, Elasticsearch can query a field when `index: false` while `doc_values` stays enabled. The query must scan values across the index rather than using standard index structures, making it slower.

For example, `session_id` below primarily serves aggregations or rare investigative queries:

```http
PUT /events
{
  "mappings": {
    "properties": {
      "event_type": {
        "type": "keyword"
      },
      "session_id": {
        "type": "keyword",
        "index": false,
        "doc_values": true
      },
      "duration_ms": {
        "type": "long",
        "index": false,
        "doc_values": true
      }
    }
  }
}
```

You can aggregate on `session_id` or sort by `duration_ms`. A `term` query on `session_id` is still supported because it is a keyword with doc values, though it will be slower than querying through an inverted index.

```http
POST /events/_search
{
  "size": 0,
  "query": {
    "term": {
      "session_id": "session-8f31"
    }
  },
  "aggs": {
    "by_event_type": {
      "terms": {
        "field": "event_type"
      }
    }
  }
}
```

Adopt this pattern only after measuring on representative data and load. If `session_id` becomes a mandatory filter in most queries, enable indexing for the field in a new mapping.

### 3.2. When to disable doc values?

If a field is indexed for searching but never used for sorting, aggregations, or scripts, consider `doc_values: false` to save space if the field type permits it.

```json
{
  "properties": {
    "request_token": {
      "type": "keyword",
      "index": true,
      "doc_values": false
    }
  }
}
```

The `request_token` field can still be queried via index structures, but cannot use doc values for sorting, aggregations, or `doc['request_token']` in scripts. If the application later needs to aggregate by token, disabling doc values may require recreating the index to restore that capability.

Do not disable doc values across the board using a rule like "disable if never sorted." Check aggregations, scripts, runtime fields, reporting pipelines, and dashboards too. A field never used for sorting might still be used heavily in aggregations.

## 4. Combining `text` and `keyword` via Multi-Fields

A single string may require two treatments. Users searching `noise cancelling headphones` need the title analyzed into tokens; UI filters by brand or sorting by name need the intact string value. Multi-fields let you index the same value under multiple field types.

```http
PUT /products
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      }
    }
  }
}
```

`name` is analyzed for full-text search. `name.raw` preserves the keyword value for sorting or aggregations; `brand` also uses keyword for exact matches/facets. `price` has numeric structures for range filtering and doc values for sorting/aggregations.

Example searching by name and sorting by price:

```http
POST /products/_search
{
  "query": {
    "match": {
      "name": "noise cancelling headphones"
    }
  },
  "sort": [
    { "price": "asc" }
  ],
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand"
      }
    }
  }
}
```

Do not enable `fielddata: true` on `text` just to sort or run terms aggregations when a `keyword` multi-field can be used. Fielddata loads into JVM heap and can cause severe memory pressure when a field contains many distinct terms. For long string values, consider `ignore_above` on the keyword subfield; values exceeding the threshold can still remain in `_source` without being indexed in that subfield.

## 5. Storing `_source` and Space-Saving Options

### 5.1. Keeping `_source` by default

For most applications, keeping `_source` is the safe choice. It enables retrieving documents and keeps operational APIs fully functional. Before disabling source to save space, check requirements for reindexing, updates, highlighting, auditing, bug investigation, and future mapping migrations.

If the application only needs to return a few fields to users, use source filtering in the Search API:

```http
POST /products/_search
{
  "_source": {
    "includes": ["name", "brand", "price"],
    "excludes": ["internal_notes"]
  },
  "query": {
    "term": {
      "brand": "acme"
    }
  }
}
```

Source filtering shrinks the returned payload and the amount of data the application processes. It does not remove fields from `_source` stored on disk and does not shrink existing index size.

### 5.2. Do not confuse source filtering with source pruning

Mappings allow configuring `_source.includes` and `_source.excludes` to drop fields from the stored source after indexing. This is ingest-time pruning, distinct from per-request source filtering during search.

```http
PUT /telemetry
{
  "mappings": {
    "_source": {
      "excludes": [
        "debug.raw_stack_trace",
        "request.large_payload"
      ]
    },
    "properties": {
      "request": {
        "properties": {
          "large_payload": {
            "type": "keyword",
            "index": false,
            "doc_values": false
          }
        }
      }
    }
  }
}
```

In this example, the excluded fields are omitted from stored `_source`. Even if a field was indexed for search, if it is pruned from source, operations requiring the original content cannot recover that field from `_source`. This can break full reindexing or source-based document updates.

Use source pruning only when certain the omitted data is unnecessary for any operational or reprocessing flow. If the goal is merely shrinking query responses, use source filtering.

### 5.3. Synthetic `_source`

Synthetic `_source` reconstructs source content on fetch instead of storing the entire original JSON verbatim. Elasticsearch can use doc values and stored fields to rebuild the source. This can reduce storage significantly, though reconstruction is usually slower than reading stored source directly.

It can be enabled at index creation time:

```http
PUT /metrics-synthetic
{
  "settings": {
    "index.mapping.source.mode": "synthetic"
  },
  "mappings": {
    "properties": {
      "host": {
        "type": "keyword"
      },
      "@timestamp": {
        "type": "date"
      },
      "cpu_percent": {
        "type": "float"
      }
    }
  }
}
```

Synthetic source has characteristics to verify before adoption:

- Retrieving `_source` is generally slower because Elasticsearch must reconstruct the content.
- Reconstructed data may differ from the original JSON representation. Array element ordering or object structure can shift depending on field type and storage format.
- Some data types use doc values or stored fields to reconstruct source without storing an extra copy; others still retain auxiliary data.
- `synthetic_source_keep` can preserve arrays or source of specific fields/objects where needed, at higher storage cost.
- Synthetic source requires an appropriate subscription; verify your deployment's license entitlements before designing around it.

For example, a keyword array may be normalized according to doc values storage. If the application depends on array ordering or duplicate elements, inspect the reconstructed source output and configure `synthetic_source_keep` accordingly.

Do not pick synthetic source solely for a lower disk-usage number. Measure both storage savings and Get/Search latency when responses request `_source`. If most queries do not need source, fetch cost can be reduced simply by omitting source in those requests.

### 5.4. Disabling `_source` completely

`_source` can be disabled in mappings under certain index modes:

```http
PUT /minimal-events
{
  "mappings": {
    "_source": {
      "enabled": false
    },
    "properties": {
      "event_type": {
        "type": "keyword"
      },
      "event_time": {
        "type": "date"
      }
    }
  }
}
```

When `_source` is disabled, documents remain searchable via indexed fields, but features requiring source retrieval are impacted. Key limitations include `update`, `update_by_query`, `_reindex`, certain highlighting modes, and inspecting original documents in analytics tools.

Do not disable `_source` for business indexes if the system still needs mapping migrations, major version upgrades, reconciliation, or data reprocessing. If source data can be regenerated from another system, validate recovery and reindex workflows before accepting this design. Some index modes such as `logsdb` and `time_series` do not allow disabling `_source`.

## 6. `store`: Storing Individual Fields for Fetching

By default, fields can be indexed for searching without being saved separately as stored fields. Original values remain in `_source`, so applications usually do not need `store: true`.

`store: true` helps when documents contain a very large field, yet requests routinely fetch only a few small fields. For instance, an article has a title, date, and long body; if the application needs to fetch title and date without reading a huge source, those two fields can be stored separately:

```http
PUT /articles
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "store": true
      },
      "published_at": {
        "type": "date",
        "store": true
      },
      "content": {
        "type": "text"
      }
    }
  }
}
```

Requesting stored fields:

```http
POST /articles/_search
{
  "query": {
    "match": {
      "content": "elasticsearch mapping"
    }
  },
  "stored_fields": ["title", "published_at"],
  "_source": false
}
```

Stored fields are returned as arrays to accommodate both single-valued and multi-valued fields. If the application needs exact original values and JSON structure, read from `_source`. If only a few fields from source are needed, source filtering is usually simpler and avoids storing an extra separate copy.

## 7. Comprehensive Catalog Mapping Example

Suppose a product catalog has fields with distinct purposes:

| Field | Application Need | Recommended Configuration |
|---|---|---|
| `name` | Full-text search and sorting by intact string | `text` with a `keyword` multi-field |
| `description` | Full-text search | `text`, doc values off by default |
| `brand` | Exact match, filtering, facets | `keyword`, index and doc values enabled |
| `price` | Range filters, sorting, aggregations | `scaled_float`, index and doc values enabled |
| `created_at` | Time range queries, sorting, date histograms | `date`, index and doc values enabled |
| `rarely_used_counter` | Reports rarely filtering by value | Numeric type with `index: false`, doc values enabled after benchmarking |
| `render_payload` | Used only after fetching document | Keep in `_source`, do not index subfields if unnecessary |

Illustrative mapping:

```http
PUT /catalog-v1
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text"
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "created_at": {
        "type": "date"
      },
      "rarely_used_counter": {
        "type": "long",
        "index": false,
        "doc_values": true
      },
      "render_payload": {
        "type": "object",
        "enabled": false
      }
    }
  }
}
```

`dynamic: strict` rejects index requests containing undeclared fields. This fits when schemas are tightly governed and unexpected changes should be caught early. If the system must accept new fields without indexing them, consider `dynamic: false` and verify source storage behavior for the index mode in use.

Indexing a document:

```http
PUT /catalog-v1/_doc/p-1001
{
  "product_id": "p-1001",
  "name": "Wireless Noise Cancelling Headphones X200",
  "description": "Wireless headphones with active noise cancellation and long battery life.",
  "brand": "Acme Audio",
  "price": 2490000,
  "created_at": "2026-11-01T08:30:00Z",
  "rarely_used_counter": 7,
  "render_payload": {
    "layout": "compact",
    "experiments": ["A", "C"]
  }
}
```

Search, sort, and aggregation query:

```http
POST /catalog-v1/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "noise cancelling headphones"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "brand": "Acme Audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 3000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "price": "asc" }
  ],
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand"
      }
    }
  },
  "_source": ["product_id", "name", "brand", "price"]
}
```

In this mapping, `render_payload` stays in `_source` for the application to retrieve when needed, while Elasticsearch creates no mappings for the object's subfields. `rarely_used_counter` retains doc values to support sorting, aggregations, or scripts; if filtering on this field happens more often than expected, measure and consider enabling indexing.

## 8. Measuring Actual Field Usage and Storage

Mappings are design hypotheses. Before turning off indexing or doc values, verify whether the field is genuinely used in workloads and which structures consume storage.

### 8.1. Inspecting current mappings

Retrieve mappings to verify field types and parameters:

```http
GET /catalog-v1/_mapping
```

Do not look only at mappings. Cross-check query logs, dashboards, reporting jobs, pipelines, and application code to confirm every way fields are used.

### 8.2. Field Usage Stats API

Elasticsearch tracks which field structures are accessed as queries run. The `_field_usage_stats` API returns per-shard statistics on query usage of inverted indexes, stored fields, doc values, points, norms, and other structures.

```http
GET /catalog-v1/_field_usage_stats
```

This API helps spot fields or structures rarely used over the observation period. However, the counts only reflect workloads executed since stats began collecting. If a monthly reporting job or incident-recovery query did not run during the observation window, do not conclude a field is unnecessary based on low counts alone. The API requires `manage` privileges on the index, and availability may depend on version/deployment.

### 8.3. Analyze Index Disk Usage API

The `_disk_usage` API estimates disk usage by field and data structure, such as inverted index, stored fields, doc values, points, norms, and vectors. This is a resource-intensive API; run it on a specific index in an appropriate environment rather than calling it frequently across the whole cluster.

```http
POST /catalog-v1/_disk_usage?run_expensive_tasks=true
```

Results include `store_size` and breakdowns by structure. Use the `fields` section to identify fields consuming the most space. Figures are estimates; stored fields are compressed together and some metadata files are not fully broken down. For small indexes, results can be imprecise.

Combining both APIs:

- Fields with large footprints and low usage are candidates for mapping review.
- Fields with high usage in latency-critical queries generally need optimal index structures kept intact.
- Fields used primarily for sorting/aggregations need doc values even if they do not need indexing.
- Display-only fields may only need `_source`.

Never remove structures solely because an API reports low usage. Confirm the observation window covers full business cycles, check external consumers outside Elasticsearch, and test on a copy of the index first.

## 9. Changing Mappings and Reindexing Safely

Decisions such as toggling `index`, toggling `doc_values`, or changing a field type affect structures already built for documents. They cannot be treated as configuration changes applied retroactively to existing data. When storage structures must change, the safe procedure is generally creating a new index with the target mapping, reindexing data, and switching aliases.

Example creating a destination index with `rarely_used_counter` indexed to speed up filtering:

```http
PUT /catalog-v2
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "description": { "type": "text" },
      "brand": { "type": "keyword" },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "created_at": { "type": "date" },
      "rarely_used_counter": {
        "type": "long",
        "index": true,
        "doc_values": true
      },
      "render_payload": {
        "type": "object",
        "enabled": false
      }
    }
  }
}
```

Reindexing from the old index:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-v1"
  },
  "dest": {
    "index": "catalog-v2"
  }
}
```

Before switching aliases, verify document counts, mappings, query results, aggregations, sorting, and disk usage. If the old index continues receiving writes during reindex, you need a strategy to sync incremental changes—such as pausing writes during cutover, controlled dual-writes, or replaying changes. Never switch aliases before the destination data has caught up.

After verification, switch the alias with a single atomic request:

```http
POST /_aliases
{
  "actions": [
    { "remove": { "index": "catalog-v1", "alias": "catalog" } },
    { "add": { "index": "catalog-v2", "alias": "catalog", "is_write_index": true } }
  ]
}
```

If the alias does not yet exist, omit the corresponding `remove` action and create the alias pointing to the destination index. Retain the old index for a rollback window per operational policy, then delete it only after confirming no consumers remain.

Note: `_reindex` requires reading `_source` from the source index. If source was disabled or pruned of necessary fields, full documents cannot be reconstructed solely from inverted indexes and doc values. Verify source data and backfill plans before choosing hard-to-reverse space-saving settings.

## 10. Workload-Driven Mapping Design Workflow

You can apply this workflow to every new index or storage optimization pass:

1. **List fields:** gather schemas from producers, sample documents, existing mappings, and fields added by pipelines.
2. **Document purpose:** mark whether each field is used for full-text, exact match, filtering, range, sorting, aggregations, scripts, fetching, or storage only.
3. **Choose data types:** use `text` for analyzed text, `keyword` for intact values, and appropriate numeric/date/IP/geo types for their respective predicates.
4. **Choose `index`:** enable for fields needing fast queries; consider doc-value-only for certain rarely queried, supported fields.
5. **Choose `doc_values`:** keep when sorting, aggregations, or scripts exist; disable only after checking all consumers.
6. **Choose source storage:** keep `_source` for most applications; consider synthetic source after verifying licensing, data fidelity, and fetch latency.
7. **Test against workload:** run realistic queries; measure indexing throughput, disk footprint, sorting, aggregations, and fetch latency.
8. **Observe in production:** monitor usage, disk usage, and new queries after release.
9. **Change in a controlled way:** if current mappings fall short, create a new index, reindex, and switch aliases after verification.

```mermaid
flowchart TD
    A[List fields and consumers] --> B{Is the field queried?}
    B -->|No| C{Need sort, aggregation, or script?}
    C -->|No| D[Keep only in _source if fetch is needed]
    C -->|Yes| E[Keep doc_values; consider index false if field type supports]
    B -->|Yes| F{Need frequent and fast queries?}
    F -->|Yes| G[index true]
    F -->|Rarely| H{Does field type support doc-value-only?}
    H -->|Yes| E
    H -->|No| G
    D --> I[Benchmark and measure disk usage]
    E --> I
    G --> I
    I --> J{Quality and performance meet requirements?}
    J -->|Yes| K[Release mapping]
    J -->|No| L[Adjust mapping or queries]
    L --> I
```

## 11. Common Design Mistakes

- **Indexing every field:** builds unnecessary inverted indexes or search structures, increasing disk usage and ingest cost.
- **Disabling indexing on critical filter fields:** some types remain queryable via doc values but scan much more slowly, increasing latency.
- **Disabling doc values on aggregated fields:** queries can still search via the index, but sorting, aggregations, and scripts lose doc values access.
- **Using `text` for all strings:** exact matches, sorting, and facets usually fit `keyword` or a `keyword` multi-field.
- **Enabling `fielddata` on text without measuring heap:** can trigger heavy memory pressure; prefer a `keyword` multi-field where appropriate.
- **Treating `_source` as a search structure:** source stores JSON for fetching; it does not provide query capability.
- **Using source filtering expecting disk savings:** filtering alters only the request response.
- **Pruning `_source` prematurely:** can lose data required for updates, reindexing, or recovery.
- **Disabling `_source` for savings without checking:** breaks numerous administrative capabilities and data migration paths.
- **Confusing `store` with doc values:** stored fields serve fetching; doc values serve columnar access.
- **Relying on a single usage snapshot:** seasonal workloads, periodic reports, and incident queries might not appear in the stats window.
- **Changing mappings without reindexing:** already-indexed data is not automatically rebuilt under the new settings; you must create a target index and migrate data.

## 12. Hands-On Exercise

A system stores 20 million events. Each document has `event_name`, `tenant_id`, `event_time`, `severity`, `message`, `debug_payload`, and `sample_count`. Production queries commonly search by `event_name`, `tenant_id`, `event_time` ranges, and `severity`; dashboards aggregate by `event_name` and `severity`; `debug_payload` is retrieved only during incident investigations; `sample_count` is used only in weekly reports.

Complete the following steps:

1. Choose the field type and `index`/`doc_values` configuration for each field. Explain your reasoning based on the workload.
2. Design the mapping so `message` supports full-text search while `event_name` supports exact match and aggregations.
3. Decide whether to index `sample_count` or use doc-value-only; state the measurements required before finalizing.
4. Preserve `debug_payload` in source while avoiding generating mappings for dynamic subkeys.
5. Index sample data and run filter, full-text, sort, and aggregation queries to confirm the mapping works.
6. Run `_field_usage_stats` over a window covering the weekly report and `_disk_usage` on the test index.
7. Create a new mapping version with one change, reindex the data, and compare storage size, indexing throughput, query latency, and fetch latency.

**Self-check questions**

1. Why do `index` and `doc_values` serve two different data access patterns?
2. Which field types can be queried when `index: false` while doc values remain enabled?
3. What happens to sorting and aggregations if `doc_values` is disabled?
4. Why does source filtering not shrink the size of stored `_source`?
5. When should `store: true` be used instead of reading fields from `_source`?
6. How does synthetic `_source` save space and how can it alter data representation?
7. Why must `_source` be kept for `_reindex` to work completely?
8. If a field shows low usage in `_field_usage_stats`, what must be verified before disabling index or doc values?

## 13. References

- [Elasticsearch mapping parameter: `index`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-index) — enabling/disabling index structures and doc-value-only query limitations.
- [Elasticsearch mapping parameter: `doc_values`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values) — columnar storage, defaults by field type, and doc-value-only fields.
- [Elasticsearch `_source` field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-source-field) — default source, synthetic source, source pruning, and source-dependent features.
- [Elasticsearch mapping parameter: `store`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-store) — stored fields and fetching individual fields.
- [Source index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/source) — `stored`, `synthetic`, and `disabled` modes.
- [Get field usage stats API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-field-usage-stats) — statistics on field structures used by workloads.
- [Analyze index disk usage API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-disk-usage) — disk usage estimation by field and storage structure.
- [Tune for disk usage](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/disk-usage) — guidance on optimizing storage and avoiding indexing unused fields.
