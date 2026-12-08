# Doc Values, Fielddata, and Causes of High Heap Usage

## 1. Objectives and Context

This lesson belongs to the **Search Optimization** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. A query can run quickly when merely finding documents via the inverted index yet consume substantial memory when sorting, aggregating, or reading field values across many documents. To understand this behavior, you must distinguish three mechanisms: **inverted index**, **doc values**, and **fielddata**.

Elasticsearch uses the inverted index to look up terms and identify documents containing them. For operations going in the reverse direction—retrieving field values from a document—Elasticsearch typically uses doc values, a columnar structure built at index time and stored on disk. By contrast, `text` fields analyzed into tokens do not enable doc values by default; if you need aggregations, sorting, or script access on analyzed tokens, Elasticsearch may load fielddata into the JVM heap.

This lesson explains why fielddata and global ordinals can drive up heap usage, how to design mappings to avoid unnecessary memory loads, and how to observe memory before changing configuration.

After this lesson, you will be able to:

1. Distinguish the inverted index from doc values by data access direction.
2. Explain doc values as an on-disk columnar structure and its role in sorting, aggregations, and scripts.
3. Understand why `text` fields do not enable fielddata by default.
4. Distinguish fielddata from doc values and global ordinals.
5. Design multi-fields to support both full-text search and sorting/aggregating on original values.
6. Identify high cardinality, segment counts, and aggregations as sources of memory pressure.
7. Read fielddata cache, global ordinals, and circuit breaker metrics.
8. Use `fielddata_frequency_filter` within its appropriate scope.
9. Evaluate `eager_global_ordinals` and the trade-off between refresh and search latency.
10. Optimize mappings, queries, and aggregations to reduce heap pressure.
11. Integrate appropriate mappings and queries in Java and Spring Data Elasticsearch.

> **Principle:** For content requiring full-text search, use `text`; for values requiring sorting, `terms` aggregations, or `doc` script access, use `keyword`/numeric/date fields with doc values. Only enable fielddata when you genuinely need aggregations over analyzed tokens and have measured the heap cost.

## 2. Two Data Access Directions: Inverted Index and Doc Values

The inverted index and doc values serve opposite access patterns.

- **Inverted index:** maps from a term to the documents containing that term. This is the primary structure for full-text and term-level search.
- **Doc values:** maps from a document to its field values. This structure serves sorting, aggregations, and field access in scripts.

Example product index document:

~~~json
{
  "product_id": "P-100",
  "name": "Wireless Headphone",
  "brand": "Acme Audio",
  "category": "audio",
  "price": 1250000
}
~~~

When searching for products with `category` equal to `audio`, Elasticsearch uses the inverted index to locate matching documents. When sorting those documents by `price` or counting products per `brand`, Elasticsearch needs each document's field value; doc values are the structure suited for this task.

~~~mermaid
flowchart LR
    TERM["Term: audio"] --> INV["Inverted index"]
    INV --> DOCS["Document IDs: 1, 4, 9"]
    DOCS --> DV["Doc values"]
    DV --> SORT["Sort by price"]
    DV --> AGG["Terms / metric aggregation"]
    DV --> SCRIPT["Script reads doc[field]"]
~~~

Both structures can coexist on the same field. For example, a `keyword` field typically has both an inverted index and doc values by default. Disabling `index` can keep doc values; disabling `doc_values` lets the field remain searchable via the inverted index while disabling doc-values-based sorting and aggregations.

## 3. What Are Doc Values?

Doc values are a columnar data structure built during indexing and stored on disk. They store field values in a layout optimized for reading the same field across many documents without loading entire documents.

Key characteristics:

- Built when documents are indexed.
- Optimized for sorting, aggregations, and field access in scripts.
- Enabled by default for most field types that support doc values.
- Avoids loading all field values into the JVM heap like `text` fielddata.
- Backed by the OS filesystem cache when disk pages are accessed frequently; filesystem cache is distinct from the JVM heap.
- Does not store arbitrary JSON object maps for direct script traversal as an object map.

Field types that typically enable doc values by default include `keyword`, numeric types, `date`, `boolean`, `ip`, and `geo_point`. `text` and `match_only_text` fields do not enable doc values by default. Some field types follow specialized rules; check the mapping reference for your exact version.

### 3.1. Doc Values Are Not `_source`

`_source` stores documents in JSON structure to return original document contents. Doc values store individual fields in columnar layout for efficient reading across many documents.

| Criterion | `_source` | Doc values |
|---|---|---|
| Structure | JSON document | Columnar per field |
| Purpose | Return original documents, read multiple/nested fields | Read specific field values across many documents |
| Best suited for | Displaying documents, accessing nested objects | Sorting, aggregations, script `doc` access |
| Access | May require loading/parsing source | Reads the required column |
| JVM heap | Does not require building full fielddata just to retain source | Does not load entire columns into fielddata heap |

If a script reads a `keyword` or numeric field across very many documents, doc values are usually far more efficient than reading `_source`. If only formatting display fields for a handful of top hits where JSON structure is needed, `_source` may fit better.

### 3.2. Doc-Value-Only Fields

Certain fields can be queried via doc values even without an inverted index. Example:

~~~http
PUT metrics-lab
{
  "mappings": {
    "properties": {
      "metric_name": {
        "type": "keyword"
      },
      "host_id": {
        "type": "keyword",
        "index": false
      },
      "value": {
        "type": "double"
      }
    }
  }
}
~~~

`host_id` still has doc values by default, but no inverted index. Elasticsearch can query this field via the doc-value-only path. This can save disk space for the inverted index if the field is rarely filtered, though queries run slower than queries using the index structure.

Do not use doc-value-only for fields frequently used in selective filters when latency matters.

### 3.3. When to Disable Doc Values

You can set `doc_values: false` on supported fields if you are certain they will never need sorting, aggregations, or `doc` access in scripts:

~~~json
{
  "session_id": {
    "type": "keyword",
    "doc_values": false
  }
}
~~~

The field remains searchable if inverted indexing is enabled, while operations requiring doc values become unavailable. Do not disable doc values as a blanket optimization across every field; decide based on workload and mapping contract.

Certain columnar index modes always enable doc values and may ignore manual `doc_values` configuration. Check the documentation for your version before applying this mapping parameter.

## 4. What Is Fielddata?

Fielddata is an in-JVM-heap data structure used by Elasticsearch to access analyzed token values of `text` fields during aggregations, sorting, or scripts.

`text` fields pass through an analyzer. For example:

~~~text
"Wireless Headphone"
        |
        v
standard analyzer
        |
        +-- wireless
        +-- headphone
~~~

If aggregating on a `text` field, the question is whether you mean aggregating over analyzed tokens or over the original full string. Fielddata supplies analyzed tokens; it does not reconstruct the original string as a single keyword value.

Fielddata is disabled by default on `text` fields because computing and holding this structure can consume substantial heap and CPU. If enabled on fields with many tokens or many unique values, the initial load can trigger latency spikes and heap pressure.

### 4.1. Enabling Fielddata

You can enable fielddata in the mapping:

~~~http
PUT articles-lab
{
  "mappings": {
    "properties": {
      "body": {
        "type": "text",
        "fielddata": true
      }
    }
  }
}
~~~

Or update an existing `text` field's mapping:

~~~http
PUT articles-lab/_mapping
{
  "properties": {
    "body": {
      "type": "text",
      "fielddata": true
    }
  }
}
~~~

This permits Elasticsearch to load fielddata on demand; it does not mean all data loads immediately upon updating the mapping. When the first query requests fielddata, building and loading it can slow down that request.

Enable it only when the use case genuinely requires analyzed tokens—for example, keyword frequency analysis in body text. When grouping by names, emails, product codes, or original categories, a `keyword` multi-field is usually the right choice.

### 4.2. Fielddata Returns Tokens, Not Original Phrases

For the text value `"New York City"`, the analyzer may emit tokens `"new"`, `"york"`, and `"city"`. An aggregation over fielddata creates buckets for those individual tokens. If the goal is a `"New York City"` bucket as a single value, use a `keyword` field.

That is why enabling fielddata merely to silence `"fielddata is disabled on text fields"` is usually the wrong fix. Clarify the intended semantics first.

## 5. Multi-Fields: The Standard Alternative to Fielddata

A field can be indexed in multiple ways using multi-fields. Use `text` for full-text search and a `keyword` subfield for exact matching, sorting, and aggregations.

~~~http
PUT products-lab
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "cost": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Use `name` for full-text search:

~~~http
GET products-lab/_search
{
  "query": {
    "match": {
      "name": "wireless headphone"
    }
  }
}
~~~

Use `name.keyword` for sorting or aggregating on exact values:

~~~http
GET products-lab/_search
{
  "size": 0,
  "aggs": {
    "names": {
      "terms": {
        "field": "name.keyword",
        "size": 20
      }
    }
  }
}
~~~

Use `brand` and `category` for exact filtering and `terms` aggregations; use `price` for ranges, sorting, and metric aggregations.

### 5.1. `ignore_above` and Long Values

`ignore_above` caps the string length indexed into the `keyword` subfield. Values exceeding the limit still remain in `_source` and in the `text` field, but are omitted from the `keyword` subfield. Consequently, they will not appear in sorting or aggregations on that subfield.

Choose the limit based on real data lengths and check for ignored values. Do not set the limit too low and later assume data was lost from documents.

### 5.2. Adding a Multi-Field to an Existing Index

You can add a subfield to an existing mapping, but previously indexed documents do not automatically acquire values for the new subfield. You need a planned backfill via `_update_by_query` or reindexing, followed by verifying document counts and aggregations.

Example adding a `keyword` subfield:

~~~http
PUT products-lab/_mapping
{
  "properties": {
    "name": {
      "type": "text",
      "fields": {
        "keyword": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  }
}
~~~

After updating the mapping, you can run `_update_by_query` to reprocess older documents under the updated mapping when appropriate. For major schema changes, creating a new index and reindexing is often easier to control.

## 6. Comparing Doc Values, Fielddata, and Global Ordinals

| Mechanism | Primary Data | Where Stored / Operates | Purpose |
|---|---|---|---|
| Inverted index | Term → document IDs | On-disk index structures | Search |
| Doc values | Document → field values | On-disk columnar structures | Sorting, aggregations, scripts |
| Fielddata | Analyzed `text` tokens | JVM heap, field data cache | Aggregations/sorting/scripts on `text` |
| Segment ordinals | Term → ordinal within a segment | Built from doc values/segments | Efficient bucket grouping |
| Global ordinals | Unified ordinals across a shard | JVM heap, field data cache | Aggregations and join operations |

A common point of confusion is that global ordinals are not `text` fielddata. Global ordinals map each segment's local ordinals into unified shard-wide ordinals. They can be built for `keyword`, `ip`, `flattened`, `text` using fielddata, and `join` fields.

The field data cache holds both fielddata and global ordinals. Thus, a node can use substantial heap in the field data cache even when the mapping never enables `fielddata` on any `text` field.

## 7. Global Ordinals and `terms` Aggregations

`keyword` fields store doc values using ordinal mappings. Each segment maintains its own ordinal table. When an aggregation gathers results across an entire shard, Elasticsearch can build global ordinals to unify ordinals across segments.

~~~mermaid
flowchart TD
    SEG1["Segment 1: local ordinals"] --> GLOBAL["Global ordinals for shard"]
    SEG2["Segment 2: local ordinals"] --> GLOBAL
    SEG3["Segment 3: local ordinals"] --> GLOBAL
    GLOBAL --> TERMS["Terms aggregation"]
    TERMS --> BUCKETS["Buckets by keyword value"]
~~~

Global ordinals help `terms` aggregations group documents efficiently by ordinal. However, this structure uses JVM heap. High-cardinality fields—those with very many unique values—can require significantly more memory.

### 7.1. Lazy Loading

By default, global ordinals are typically built when the first search needs them. This shifts the cost onto query time. If an index just refreshed and introduced many new segments, the first aggregation request can experience a delay while building ordinals.

Lazy loading fits when optimizing indexing/refresh speed or when a field is aggregated infrequently.

### 7.2. Eager Global Ordinals

You can instruct Elasticsearch to build global ordinals at refresh time via the `eager_global_ordinals` mapping parameter:

~~~http
PUT products-lab/_mapping
{
  "properties": {
    "brand": {
      "type": "keyword",
      "eager_global_ordinals": true
    }
  }
}
~~~

This shifts build cost from search requests to refreshes. It can reduce first-query latency spikes, but lengthens refresh times and increases heap pressure. Elasticsearch must also build ordinals when creating new shard copies or relocating shards.

Enable this only on fields heavily used in bucket aggregations and after measuring heap and refresh times. Do not enable it on every `keyword` field by default.

### 7.3. When to Consider `execution_hint: "map"`

Some bucket aggregations such as `terms` support `execution_hint`. The `map` mode operates directly on term values instead of global ordinals. It can fit when a query matches very few documents, though it is usually less efficient than ordinal-based execution on large document sets.

~~~http
GET products-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "rare-category"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "execution_hint": "map",
        "size": 20
      }
    }
  }
}
~~~

Do not force `execution_hint=map` for every aggregation. Benchmark against realistic matched document counts, cardinality, and concurrency.

## 8. Why Does Fielddata Increase Heap Usage?

Fielddata is derived from `text` field tokens and retained in the JVM heap. Usage depends on several factors:

- **Cardinality:** the more unique tokens/terms exist, the larger the retained structures.
- **Documents containing the field:** more documents with the field mean more document-term mappings to serve.
- **Segment count:** each segment has its own term structures; fielddata is constructed per segment.
- **Token length and diversity:** free-form text, URLs, UUIDs, or log lines can generate vast numbers of unique tokens.
- **Shard copies on the node:** each shard copy may maintain its own structures on the hosting node.
- **Concurrency:** multiple concurrent requests also increase transient memory for aggregations and queries beyond the fielddata cache itself.

A `text` field like `message`, `description`, `url`, or `user_agent` can hold huge numbers of unique tokens. Enabling fielddata on such fields can drive steep heap growth, especially when aggregating across many documents.

### 8.1. Cardinality Matters More Than Field Count

A `keyword` field with a few hundred repeating values has a completely different memory profile from one containing millions of unique UUIDs. Do not merely count fields or `_source` size; evaluate cardinality and queried document scope.

### 8.2. Aggregation Bucket Memory Differs From Fielddata Memory

Fielddata and global ordinals live in the field data cache. Buckets and temporary state created by a single aggregation request belong to per-request memory. A query can create memory pressure from both directions.

If a circuit breaker reports a `request` breaker trip, the cause may be too many buckets or an oversized aggregation rather than the fielddata cache. Read the exact breaker name before choosing a fix.

## 9. Common Error When Aggregating on `text`

Example mapping:

~~~json
{
  "properties": {
    "brand": {
      "type": "text"
    }
  }
}
~~~

The following aggregation may be rejected because fielddata is disabled by default:

~~~http
GET products-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand"
      }
    }
  }
}
~~~

The typical error message states that `fielddata is disabled on text fields`. The proper fix is usually targeting a `keyword` subfield:

~~~http
GET products-lab/_search
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand.keyword"
      }
    }
  }
}
~~~

If the field lacks a `keyword` subfield, evaluate adding a multi-field and backfilling existing documents. Enable `fielddata=true` only when you genuinely want to aggregate over analyzed tokens.

## 10. Fielddata Frequency Filter

The `fielddata_frequency_filter` mapping parameter limits which terms are loaded into fielddata based on document frequency. The filter supports:

- **min:** minimum term frequency.
- **max:** maximum term frequency.
- **min_segment_size:** skips segments below a document threshold.

`min` and `max` can be absolute counts or percentages. Ratios are calculated against the number of documents containing that field in the segment; frequency is evaluated per segment, not cluster-wide.

Illustrative example:

~~~http
PUT articles-lab
{
  "mappings": {
    "properties": {
      "body": {
        "type": "text",
        "fielddata": true,
        "fielddata_frequency_filter": {
          "min": 0.001,
          "max": 0.1,
          "min_segment_size": 500
        }
      }
    }
  }
}
~~~

This configuration loads only terms falling within the chosen frequency range and skips segments smaller than the threshold. This is an expert setting, not a safe default for arbitrary content.

### 10.1. Frequency Filters Change Aggregatable Data

Filtering out overly common or rare terms removes them from fielddata visibility in aggregations and scripts. That changes business results. Do not apply this filter merely to save heap if reports require all tokens.

### 10.2. When Can It Be Used?

It can be considered if a use case specifically targets terms within a defined frequency band—such as analyzing moderately common keywords. Compare results before and after filtering, verify which terms were dropped, and measure memory/latency.

If the goal is grouping by exact original strings, a `keyword` multi-field is usually more appropriate.

## 11. Managing the Field Data Cache

The field data cache holds built fielddata and global ordinals. Because building them is costly, Elasticsearch keeps them cached by default. By default, the cache size is unbounded on its own and can grow up to the fielddata circuit breaker limit.

If a cache size limit is configured, Elasticsearch evicts least-recently-used entries once the limit is reached. Subsequent requests may then rebuild cached structures, increasing latency.

### 11.1. Field Data Cache Size

The **`indices.fielddata.cache.size`** setting is static and unbounded by default. If set, it must stay below the fielddata circuit breaker limit. The snippet below only illustrates syntax in `elasticsearch.yml`, not a universal capacity recommendation:

~~~yaml
indices.fielddata.cache.size: 30%
~~~

Changing a static setting requires proper node configuration and restart procedures. Do not set the cache too low, as constant eviction forces repeated global ordinals/fielddata rebuilds and latency spikes. Equally, do not raise cache limits to mask an oversized fielddata mapping.

### 11.2. Fielddata Circuit Breaker

The fielddata breaker estimates the heap required to load a field into the cache. If an operation would exceed the limit, Elasticsearch rejects it rather than letting heap grow unchecked.

In current documentation, the default for **`indices.breaker.fielddata.limit`** is 40% of JVM heap with a default overhead factor of 1.03. This is a breaker cap, not a heap allocation target to dedicate exclusively to fielddata.

Do not raise breaker limits merely to silence errors. Breakers do not account for every type of memory usage perfectly and cannot guarantee a node will never hit `OutOfMemoryError`.

## 12. Request Breaker and Parent Breaker

Not every circuit breaker error is a fielddata breaker.

| Breaker | Typical Scope | Investigation Path |
|---|---|---|
| Fielddata breaker | Loading fielddata/global ordinals | Mapping, fielddata, cardinality, ordinals |
| Request breaker | Per-request temporary structures like aggregation buckets | Reduce buckets, query scope, concurrency |
| In-flight requests breaker | Requests currently in transit/processing | Request payload sizes, concurrency |
| Parent breaker | Total tracked memory | Node-wide heap pressure and child breakers |

The current default for **`indices.breaker.request.limit`** is 60% of JVM heap. The parent breaker default depends on real-memory accounting; with **`indices.breaker.total.use_real_memory=true`**, the default limit is 95% of heap. These figures are version reference defaults, not target heap utilization goals.

When receiving a breaker error, read the breaker name and estimated bytes in the error response. Never raise all breakers at once.

## 13. Monitoring Heap and Fielddata

Use the CAT API for quick inspection in a terminal or Kibana Console:

~~~http
GET _cat/fielddata?v&bytes=mb
~~~

Inspect specific fields only:

~~~http
GET _cat/fielddata/body,description,brand?v&bytes=mb
~~~

The CAT API is intended for human reading. Monitoring applications should use the Nodes Stats API.

### 13.1. Nodes Stats API

~~~http
GET _nodes/stats/indices/fielddata,breaker?human
~~~

You can filter specific fields in the response using the `fields` query parameter where supported:

~~~http
GET _nodes/stats/indices/fielddata?human&fields=brand.keyword
~~~

### 13.2. Index Stats

~~~http
GET products-lab/_stats/fielddata?human&fields=brand.keyword
~~~

### 13.3. Per-Node Heap

~~~http
GET _cat/nodes?v=true&h=name,heap.percent,ram.percent,cpu,load_1m
~~~

When heap rises, inspect simultaneously:
- JVM heap percentage and garbage collection.
- Fielddata memory and evictions.
- Breaker tripped counts.
- Request breaker and aggregation latency.
- Shard distribution per node.
- Document counts, cardinality, and segment counts.
- Query concurrency and refresh rate.

High heap on one node alone is insufficient to blame fielddata. Correlate fielddata, breaker, query, and heap metrics over time.

## 14. Clearing the Fielddata Cache When Necessary

You can clear the fielddata cache via the clear cache API:

~~~http
POST products-lab/_cache/clear?fielddata=true
~~~

Or limit to specific fields:

~~~http
POST articles-lab/_cache/clear?fielddata=true&fields=body
~~~

This frees current cached memory, but the next request needing fielddata or global ordinals will have to rebuild them. That causes latency spikes and impacts running searches. This is not a long-term fix for heap-heavy mappings or queries.

Clear caches only with a clear operational reason, an understanding of the impact, and a monitoring plan afterward.

## 15. Optimizing Aggregations to Reduce Heap Pressure

Practical techniques:

1. Use `keyword`/numeric/date fields with doc values instead of `text` fielddata when bucketing by original values.
2. Filter the document set with indexed fields before aggregating.
3. Limit returned buckets with an appropriate `size`.
4. Avoid aggregating on high-cardinality fields unnecessarily.
5. Avoid running many large aggregations concurrently on the same nodes.
6. Use `composite` aggregations to paginate through many buckets instead of requesting a huge `terms` `size`.
7. Measure the impact of global ordinals and eager loading.
8. Use Search Profiler to spot expensive query/aggregation parts; profiling does not replace measuring heap and breakers.
9. Review shard count and shard size since each shard copy maintains its own ordinal structures.
10. Separate heavy analytics workloads from interactive search workloads when architecture permits.

Do not assume increasing `size` or `shard_size` scales heap linearly by a fixed formula. Benchmark against real cardinality, matched document counts, shard counts, and concurrency.

## 16. Designing Optimal Mappings Up Front

Mappings govern what data is indexed and which structures are built. A practical product mapping:

~~~http
PUT catalog-v1
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "tags": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "created_at": {
        "type": "date"
      },
      "description": {
        "type": "text"
      }
    }
  }
}
~~~

This mapping supports:
- Searching names and descriptions with `match` queries.
- Sorting/aggregating names via `name.keyword`.
- Filtering/aggregating `brand`, `category`, and `tags` as `keyword`.
- Sorting/aggregating `price` and `created_at` using doc values.
- Keeping fielddata off on `description`.

### 16.1. Avoiding Unintended Dynamic Mapping

Logs, metadata, or user-generated fields can spawn many dynamic fields and bloat mappings. Use dynamic templates, explicit mappings, or `flattened` for appropriate object maps to control schema growth. `flattened` differs in semantics and query capabilities from `keyword`/`text`; confirm it fits the use case.

### 16.2. Choosing `keyword` vs. `text`

- `keyword`: identifiers, statuses, categories, emails, tags, brands, hostnames, and exact values.
- `text`: titles, descriptions, email bodies, messages, and analyzed content.
- Multi-field: same value needing both full-text search and sorting/aggregations.
- Numeric/date: numbers and timestamps needing ranges, sorting, and metric aggregations.

Do not use `text` merely because the input is a string. Data types must reflect how the application queries and analyzes each field.

## 17. Accessing Doc Values in Scripts

In Painless search scripts, `doc['field']` accesses doc values when the field supports them. This is generally an efficient way to read a field across many documents.

Example `script_fields` computing margin:

~~~http
GET products-lab/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "script_fields": {
    "margin": {
      "script": {
        "lang": "painless",
        "source": "if (doc['price'].size() != 0 && doc['cost'].size() != 0) { return doc['price'].value - doc['cost'].value; } return null;"
      }
    }
  }
}
~~~

Before reading `.value`, verify the field exists in the mapping and has a value on the document. Across multi-index aliases with heterogeneous schemas, use `doc.containsKey('field')` to confirm the field exists in the mapping context before accessing it.

For multi-valued fields, do not assume `.value` represents a single value. Check `.size()` and iterate over elements according to required semantics.

### 17.1. `text` Fields in Scripts

`doc['description']` does not work via doc values by default because `text` fields disable doc values. Enabling fielddata allows reading analyzed tokens, though at potentially high heap cost. If you only need original strings for top hits, consider `_source`; if frequent access or aggregation is needed, add a `keyword` subfield.

## 18. Returning Doc Values in Search Responses

You can use `docvalue_fields` to retrieve certain fields from doc values without returning full `_source`:

~~~http
GET products-lab/_search
{
  "_source": false,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "docvalue_fields": [
    "brand",
    "price",
    "created_at"
  ],
  "size": 10
}
~~~

Values are returned in each hit's `fields` object. Fields must support doc values; standard `text` fields do not work with `docvalue_fields`.

If you need a few JSON fields or nested objects, `_source` filtering may be better suited. Choose the retrieval method based on field types and actual payload needs.

## 19. Global Ordinals: Balancing Refresh and Search

With `eager_global_ordinals=true`, Elasticsearch builds global ordinals during refresh before exposing new changes to search. This can reduce first-query latency while increasing refresh duration and write-path work.

| Workload | Consideration |
|---|---|
| Heavy indexing, rare aggregations | Lazy loading is usually better |
| Frequent search aggregations, moderate refresh | Measure eager loading on heavily used fields |
| Very high field cardinality | Monitor heap and build times; may need a different aggregation model |
| Many small segments from frequent refreshes | Review `refresh_interval` and ingest patterns |
| `join` fields or parent-child | Monitor global ordinals and rebuild cost |

Do not enable eager global ordinals to patch an inappropriate aggregation query. Check mappings, cardinality, shard size, and refresh frequency first.

## 20. Workflow for Investigating High Heap Usage

When a node experiences heap pressure or fielddata breaker trips, follow this workflow:

1. **Identify the node:** which node has high heap, and which shards does it hold?
2. **Read the breaker:** did the error come from the fielddata, request, or parent breaker?
3. **Inspect the fielddata cache:** which fields consume the most memory?
4. **Check mappings:** is the field `text`, `keyword`, `join`, or something else?
5. **Check cardinality:** does the field have a huge number of unique values?
6. **Find the heavy query:** which `terms` aggregation, sort, script, or join uses that field?
7. **Check concurrency:** are multiple heavy dashboards/queries running simultaneously?
8. **Pick a small fix:** switch to a `keyword` multi-field, restrict queries, adjust execution strategy, or tune eager loading.
9. **Re-measure:** check heap, breakers, latency, refreshes, and aggregation results.
10. **Verify after changes:** ensure business results lost no required tokens or values.

Do not increase JVM heap or breaker limits before identifying which structure consumes the memory. A larger heap delays the symptom while lengthening garbage collection pauses if heap usage continues climbing.

## 21. Complete Investigation Example

Suppose a dashboard aggregating on `message` fails with a `fielddata is disabled` error. An engineer sets `fielddata=true` to make the query run; afterward, heap spikes and the fielddata breaker trips.

Investigation:

- `message` is a `text` field holding free-form log lines.
- The analyzer produces many tokens and vast numbers of unique values.
- The aggregation wants to group by original message strings, yet fielddata returns tokens rather than original sentences.
- Enabling fielddata drives up heap while failing to deliver the desired semantics.

Fix:

1. Clarify whether the dashboard genuinely wants to group by exact message, message template, or token.
2. If message templates are needed, generate a normalized `keyword` field at ingest time.
3. If full-text search is needed, keep `message` as `text` for searching.
4. Use a `keyword` multi-field or derived field with controlled cardinality.
5. Backfill older documents if adding a new field.
6. Point the aggregation to the new field.
7. Disable fielddata on `message` once no queries depend on it.
8. Monitor cache and heap as old cache entries age out or are cleared cleanly.

Do not aggregate on raw `message` strings if nearly every log line is unique; create a template key such as `"GET /orders/{id}"` or an event type matching statistical goals.

## 22. Java API Client and Spring Data Elasticsearch

### 22.1. Keep Mappings Explicit

In Java applications, define schemas via versioned index templates or managed mappings. When the same attribute needs searching and aggregating, map it as `text` with a `keyword` subfield. Never rely on dynamic mapping to infer `text` for every business string.

Example REST mapping managed alongside migrations:

~~~http
PUT catalog-v1/_mapping
{
  "properties": {
    "name": {
      "type": "text",
      "fields": {
        "keyword": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  }
}
~~~

### 22.2. Querying With the Java API Client

Example `terms` aggregation on a `keyword` field:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

public class CatalogSearchService {
    private final ElasticsearchClient client;

    public CatalogSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> aggregateByBrand()
            throws Exception {
        return client.search(s -> s
                .index("catalog-v1")
                .size(0)
                .aggregations("brands", a -> a
                    .terms(t -> t
                        .field("brand")
                        .size(20)
                    )
                ),
            ProductDocument.class
        );
    }
}
~~~

In this example, `brand` is `keyword`, so the `terms` aggregation uses doc values and global ordinals. If the field is `text`, point to `brand.keyword` rather than blindly enabling fielddata.

Specific builders may vary across `elasticsearch-java` versions; check your project's dependency version.

### 22.3. Spring Data Elasticsearch

With Spring Data Elasticsearch:
- Use `@Field(type = FieldType.Text)` for full-text content.
- Use a `keyword` subfield or dedicated `keyword` field for sorting/aggregations.
- Use explicit mappings/index templates for semantically critical fields.
- Target `keyword` or numeric fields with doc values in queries/aggregations.
- Avoid setting `fielddata = true` in annotations/mappings without a clear token-aggregation use case.
- Manage mapping changes and backfill existing documents via controlled migrations.

Repository abstractions do not alter Elasticsearch's memory model. An aggregation executed through Spring Data consumes the same fielddata/global ordinals and request memory as sending raw Query DSL directly.

## 23. Common Optimization Mistakes

| Bad Choice | Consequence | Fix |
|---|---|---|
| Enabling fielddata on every `text` field | Steep heap growth | Use a `keyword` multi-field |
| Aggregating raw log messages | High cardinality and excessive buckets | Create a normalized/template field |
| Using `text` when exact values are needed | Aggregating by token | Use `keyword` |
| Disabling doc values without checking workload | Sorting/scripts/aggregations fail or break | Keep doc values on fields read per document |
| Enabling eager ordinals everywhere | Slow refreshes and higher heap usage | Enable only on frequently bucketed fields |
| Leaving lazy ordinals on P99-sensitive workloads without warm-up | First-query latency spikes | Evaluate eager loading |
| Setting fielddata cache too low | Continuous eviction and rebuilds | Fix mappings/queries first, then consider cache limits |
| Raising breaker limits to stop errors | Increased OOM risk | Reduce memory demand and concurrency |
| Clearing cache repeatedly | Next query must rebuild everything | Fix root cause of cache bloat |
| Reading `_source` for millions of docs in scripts | High CPU/IO and latency | Prefer doc values |
| Using doc-value-only for hot filters | Slower than inverted index | Enable `index` for frequently filtered fields |
| Adding a multi-field but forgetting backfill | Old docs lack the subfield | Run `update_by_query` or reindex |
| Looking only at `heap.percent` | Unknown which structure consumes heap | Read fielddata, breaker, and query metrics |

## 24. Checklist Before Enabling Fielddata or Tuning Caches

Before enabling fielddata, answer these questions:

- Do I need analyzed tokens or exact original strings?
- Can I use a `keyword` subfield instead?
- Roughly what is the field's cardinality and document count?
- Does the aggregation run over the whole index or a filtered subset?
- Across how many shard copies will fielddata be loaded?
- How much heap remains after accounting for other workloads?
- Can a normalized field be generated at ingest time?
- Can aggregation results tolerate dropping terms via frequency filtering?
- Have initial load latency spikes and breaker behavior been tested?
- Is there a rollback plan for the mapping or query?

Before configuring fielddata cache size or breaker limits:

- Measure current cache memory and breaker usage.
- Check eviction and rebuild counts.
- Test under multiple concurrent requests.
- Treat cache limits as guardrails, not substitutes for proper mappings.
- Apply changes in staging first and monitor restarts if the setting is static.

## 25. Practice Exercises

### Exercise 1 — Comparing Inverted Index and Doc Values

Create an index with `keyword`, `text`, numeric, and `date` fields. Run a `term` query, sort, and aggregation; describe which structure serves each operation.

### Exercise 2 — Multi-Field

Create `name` as `text` with a `keyword` subfield. Use `match` on `name` and a `terms` aggregation on `name.keyword`. Compare the results.

### Exercise 3 — Fielddata on `text`

In a lab environment, enable fielddata on `body`. Run a `terms` aggregation and observe the analyzer-generated tokens. Disable fielddata once finished.

### Exercise 4 — Measuring Cardinality

Create two fields: `category` with few unique values and `request_id` with many unique values. Compare fielddata/global ordinals memory when aggregating.

### Exercise 5 — Eager Global Ordinals

Run an aggregation workload with lazy vs. `eager_global_ordinals`. Measure first-query latency, refresh time, and heap.

### Exercise 6 — Frequency Filter

Test `fielddata_frequency_filter` with different `min`/`max` values. Record which terms are excluded and verify whether analytical results remain valid.

### Exercise 7 — Circuit Breakers

In a lab, run a high-cardinality aggregation and inspect `_nodes/stats/breaker`. Distinguish the fielddata breaker from the request breaker.

### Exercise 8 — Backfilling a Multi-Field

Add a `keyword` subfield to an existing index with data. Inspect older documents before and after `update_by_query` or reindexing.

### Exercise 9 — `docvalue_fields`

Use `docvalue_fields` to fetch `brand`, `price`, and `created_at` with `_source: false`. Compare payload sizes against `_source` filtering.

### Exercise 10 — Heap Investigation

Simulate heap growth caused by `text` fielddata or global ordinals. Write a report covering metrics, mapping, offending query, fix, and benchmark results.

## 26. Key Takeaways

- The inverted index maps terms to documents; doc values map documents to field values.
- Doc values are an on-disk columnar structure optimized for sorting, aggregations, and script access.
- Most field types supporting doc values enable them by default; `text` and `match_only_text` do not.
- Doc-value-only fields save inverted index space but query slower than indexed structures.
- Fielddata holds analyzed tokens of `text` fields inside the JVM heap.
- Enabling fielddata on `text` can cause heap pressure and latency spikes; a `keyword` multi-field is usually preferred.
- Global ordinals unify per-segment ordinals across a shard and also consume heap in the field data cache.
- High cardinality, many segments, many shard copies, and high aggregation concurrency drive up memory usage.
- `eager_global_ordinals` shifts build cost to refresh, reducing first-query spikes while increasing refresh time and heap pressure.
- `fielddata_frequency_filter` filters terms by per-segment document frequency; it can change aggregation results.
- By default, the field data cache has no separate cap and grows up to the fielddata breaker; its size setting is static.
- The fielddata breaker differs from the request breaker; identify the exact breaker before acting.
- Use CAT fielddata, Nodes Stats, index stats, and breaker stats to pinpoint pressure-inducing fields and nodes.
- Clearing caches frees memory temporarily; subsequent queries may trigger rebuilds.
- Adding a multi-field later does not backfill old documents automatically; run `update_by_query` or reindex.
- Mappings, cardinality, and query scope must be designed together.

Doc values let Elasticsearch read field values efficiently for document-to-field operations. Fielddata and global ordinals solve specialized needs using the JVM heap, so they can impact an entire node as data or aggregations scale. Proper mappings and inspecting caches/breakers before changing configuration are foundational for stable search optimization.

## 27. References

- [Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)
- [Text field type and fielddata](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text)
- [Field data cache settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/field-data-cache-settings)
- [Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
- [Eager global ordinals](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/eager-global-ordinals)
- [Accessing document fields in scripts](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-fields)
- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation)
- [Get field data cache information](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-fielddata)
- [Clear cache API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-clear-cache)
- [Circuit breaker errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors)