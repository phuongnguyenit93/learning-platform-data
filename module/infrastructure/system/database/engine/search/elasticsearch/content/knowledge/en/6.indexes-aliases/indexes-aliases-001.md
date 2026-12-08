# Creating an Index with Explicit Settings and Mappings

## 1. Why Declare an Index Before Writing Documents?

Suppose a Spring Boot application stores products in Elasticsearch to search product names, filter by price, aggregate categories, and later add vector search. If the application indexes documents right away without designing the structure beforehand, Elasticsearch may auto-create the index and infer field types from the first document. This is convenient for experimentation, but it can let accidental incoming data dictate your schema.

For example, the first document sending `"price": "1290000"` as a string can produce unintended mapping results; a `name` field intended for full-text search might be misused for exact filtering or sorting; nested objects might not preserve relationships between attribute pairs; and many dynamically generated field names can lead to **mapping explosion**.

Therefore, for business-serving indices, you should create the index using a **Create Index API** request with explicit `settings` and `mappings`. This puts decisions about data structure, shard operations, and search behavior into a contract that can be inspected, reviewed, and deployed consistently.

This lesson belongs to the **Indexes and Aliases** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The examples connect directly to learning document indexing, full-text search, Query DSL, relevance scoring, aggregations, extending to vector search, shard management, and Java/Spring Data Elasticsearch integration.

### What Will You Be Able to Do After This Lesson?

1. Distinguish `settings`, `mappings`, and `aliases` in an index creation request.
2. Choose appropriate field types for full-text search, filtering, sorting, aggregations, and nested data.
3. Configure analyzers and normalizers deliberately and understand their impact on already-indexed data.
4. Create an index, ingest documents, query, and verify the schema via the REST API.
5. Identify which settings can be adjusted after index creation and which mapping changes require creating a new index/reindexing.
6. Apply read/write aliases to decouple physical index names from Java/Spring applications.

## 2. Three Important Components When Creating an Index

Basic structure:

```http
PUT /<index-name>
{
  "settings": {
    "...": "..."
  },
  "mappings": {
    "...": "..."
  },
  "aliases": {
    "...": {}
  }
}
```

`<index-name>` is a placeholder and must be replaced with an actual index name when executing. In Kibana Dev Tools, the `PUT /...` statement already carries the HTTP method and path; when using curl or a Java client, the request must be sent to a cluster endpoint with appropriate authentication.

| Component | Question Answered | Examples |
|---|---|---|
| `settings` | With what operational configuration does the index store and process data? | Number of primary shards, number of replicas, refresh interval, analyzer/normalizer definitions. |
| `mappings` | What type, indexing method, and query behavior does each field have? | `name: text`, `sku: keyword`, `price: long`, `created_at: date`. |
| `aliases` | Which logical names does the application use to read/write the index? | `catalog-products-read`, `catalog-products-write`. |

These parts are related but do not replace one another. Increasing replicas does not fix a field type; changing `keyword` to `text` does not change the shard count; creating an alias does not automatically copy documents. The index actually holds data in its primary shards and replica copies.

**Rule of thumb:** choose your schema based on expected read/write behavior. Ask whether users will query a field with `term`, `match`, `range`, `sort`, `aggregation`, or `knn` before choosing its mapping.

## 3. Settings: Determining the Operational Configuration of an Index

### 3.1. Primary Shards and Replicas

`number_of_shards` specifies the number of **primary shards** when creating an index. Each primary shard is an independent Lucene index; a multi-shard index can distribute data and process queries across multiple nodes. `number_of_replicas` specifies the number of copies of **each** primary shard to increase availability and read query capacity.

Example:

```json
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1
  }
}
```

Logically, this configuration requests **2 primary + 2 replica = 4 shard copies**. The cluster needs enough nodes and allocation conditions for the replicas to be assigned; a primary and a replica of the same shard cannot be placed on the same node.

- For a **single-node learning cluster**, `number_of_replicas: 0` allows the index to stay in a green state if all primaries are ready. Do not treat this choice as a standard for production environments that require node fault tolerance.
- For **production**, choose replicas based on fault-tolerance requirements, read load, node count, and storage capacity. Replicas do not replace backups/snapshots.
- There is no "more shards always equals faster" rule: shards that are too small cause metadata, coordination, and segment overhead; shards that are too large create I/O, recovery, and parallelization bottlenecks.

`number_of_shards` is an important choice at index creation time and usually cannot be modified directly via the Update Settings API. If you need a different shard layout, look into split/shrink mechanisms under their respective preconditions, or create a new index and reindex. `number_of_replicas` can be updated dynamically.

### 3.2. Refresh Interval and Near Real-Time

`index.refresh_interval` controls how often Elasticsearch makes indexing changes visible to searchers. Example:

```json
{
  "settings": {
    "refresh_interval": "1s"
  }
}
```

Refresh is not synonymous with flush/translog fsync. After a successful write, `GET` by ID may see the change before `_search` does. When a document needs to be searchable immediately after a write operation, consider `refresh=wait_for` for that specific request; avoid forcing `refresh=true` after every document in a high-throughput write stream.

Default refresh values and behaviors may vary by version or deployment environment. Explicitly declare a value suited to your workload if the project needs consistent results across environments, and measure the impact on a real cluster.

### 3.3. Analyzers and Normalizers Also Live in Settings

Some fields in mappings only **reference an analyzer/normalizer name**, while their definitions belong in `settings.analysis`:

- **Analyzer** turns text into tokens at index time and usually at search time as well; it can include char filters, a tokenizer, and token filters. Used for `text`.
- **Normalizer** normalizes a `keyword` value into a single token, suited for exact terms, sorting, and aggregations that need case or diacritic normalization.

Example:

```json
{
  "settings": {
    "analysis": {
      "analyzer": {
        "product_name_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "sku_lowercase": {
          "type": "custom",
          "filter": ["lowercase"]
        }
      }
    }
  }
}
```

Here `asciifolding` helps match accentless queries against accented words, but it does not replace a dedicated Vietnamese word segmentation algorithm. For example, "bàn phím" can be normalized to its accentless form; actual relevance accuracy still depends on the tokenizer, compound words, synonyms, and data language.

Do not arbitrarily attach a `normalizer` to a `text` field or an `analyzer` to a `keyword` field. Each field type has its own valid parameters. Test analyzers via `_analyze` before ingesting large datasets.

## 4. Mappings: Defining the Data Queries Will See

### 4.1. Choosing Field Types from Business Needs

| Data | Typical Mapping | Common Queries | Points to Note |
|---|---|---|---|
| Product name/description | `text` | `match`, `multi_match`, full-text relevance | Text is analyzed into tokens; cannot be sorted or terms-aggregated directly in the usual way. |
| SKU, order code, status | `keyword` | `term`, `terms`, filter, sort, aggregation | Preserves the value for exact matching; can be combined with a normalizer. |
| Integer price | `long` or suitable numeric type | `range`, sort, sum/avg | Avoid float for monetary amounts requiring exact representation; choose the smallest unit if appropriate. |
| Stock quantity | `integer` or `long` | `range`, filter | Choose a type covering the required value range. |
| Visibility/sales flag | `boolean` | `term` | JSON values `true`/`false`. |
| Created/updated timestamp | `date` | `range`, date histogram | Standardize data format and time zone. |
| Labels/tags | `keyword` | `terms`, aggregation | A field can hold an array of strings without declaring a separate array type. |
| Coordinates | `geo_point` | Geo distance/bounding box | Used when the problem involves location-based search. |
| List of object pairs that must stay linked | `nested` | `nested` query | Higher cost than `object`, but prevents incorrect cross-object matches. |
| Vector embedding | `dense_vector` | kNN/vector similarity | Must specify dimensions, indexing capability, metric, and limits by version/provider. |

In Elasticsearch, a JSON field can be a single value or an array of multiple values of the same type; there is usually **no separate `array` mapping type**. If the data is an array of objects and two conditions must match on *the same element*, use `nested` instead of `object`.

### 4.2. One Field May Need Two Indexing Methods

A product name needs `match` by phrase, yet the UI also needs sorting or exact aggregation by name. You can declare **multi-fields**:

```json
{
  "name": {
    "type": "text",
    "analyzer": "product_name_folded",
    "fields": {
      "raw": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
```

- `name` is analyzed for full-text search.
- `name.raw` is a `keyword` subfield for sorting and exact filtering/aggregation when the value is not excluded by `ignore_above`.
- `ignore_above` here limits indexing long values for the keyword subfield; `_source.name` still stores the original content if `_source` is enabled.

Do not enable `fielddata` on a `text` field just to sort/aggregate when a `keyword` subfield meets the need. Doing so can put heavy pressure on the heap.

### 4.3. Controlling Dynamic Mapping

`mappings.dynamic` determines how Elasticsearch handles **new fields** that have not been declared:

| Value | Meaning | When to Consider |
|---|---|---|
| `true` | Can automatically add mappings for new fields via type inference | Prototyping, open-schema data under controlled input. |
| `false` | Does not automatically add new fields to mapping; values may still remain in `_source` but are not indexed/searchable via that field | Accepting open payloads while bounding the searchable schema. |
| `strict` | Rejects documents containing undeclared new fields at the applied level | Clear schema contract, catching producer errors early. |

**`dynamic: "strict"` does not mean a document must contain only non-null values or must include every field.** It mainly blocks *unknown field names*. Validating required fields, lengths, enum values, and business rules still belongs in the application or an appropriate ingest pipeline.

## 5. Hands-on: Creating a Complete Product Index via REST

The following example uses a self-managed Elasticsearch cluster or a deployment supporting the corresponding settings. Run it in Kibana Dev Tools in a learning environment; the index `catalog-products-v1` should not exist yet. The example intentionally chooses 2 primaries and 0 replicas so it can run on a single-node cluster; production must consider increasing replicas according to fault-tolerance goals.

### Step 1 — Send the Create Index API Request

```http
PUT /catalog-products-v1
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0,
    "refresh_interval": "1s",
    "analysis": {
      "analyzer": {
        "product_name_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "sku_lowercase": {
          "type": "custom",
          "filter": ["lowercase"]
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
      "sku": {
        "type": "keyword",
        "normalizer": "sku_lowercase"
      },
      "name": {
        "type": "text",
        "analyzer": "product_name_folded",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "product_name_folded"
      },
      "category": {
        "type": "keyword"
      },
      "price_vnd": {
        "type": "long"
      },
      "stock": {
        "type": "integer"
      },
      "active": {
        "type": "boolean"
      },
      "created_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "tags": {
        "type": "keyword"
      },
      "attributes": {
        "type": "nested",
        "properties": {
          "key": {
            "type": "keyword"
          },
          "value": {
            "type": "keyword"
          }
        }
      }
    }
  },
  "aliases": {
    "catalog-products-read": {},
    "catalog-products-write": {
      "is_write_index": true
    }
  }
}
```

Explanation of key decisions:

1. **Physical index has version `v1`:** decouples the schema version from the application's request path.
2. **2 primaries, 0 replicas:** only for a single-node lab, not an HA configuration.
3. **`refresh_interval=1s`:** requests periodic refresh; this is not a guarantee that search results appear in exactly 1 second.
4. **`sku` has a lowercase normalizer:** matches product codes case-insensitively; choosing the document ID is an independent decision from mapping the `sku` field.
5. **`name` has `text` and `name.raw`:** supports both relevance scoring and exact sorting/aggregation.
6. **`price_vnd: long`:** stores prices as integer VND to avoid floating-point rounding issues; if storing currencies with fractional parts, choose the smallest unit or an appropriate numeric model.
7. **`attributes: nested`:** keeps key/value pairs belonging to the same element together during queries.
8. **`dynamic: strict`:** clients sending unknown fields are rejected to catch schema drift.
9. **Two aliases:** the application searches via `catalog-products-read` and writes via `catalog-products-write`.

A successful index creation response may contain:

```json
{
  "acknowledged": true,
  "shards_acknowledged": true,
  "index": "catalog-products-v1"
}
```

`acknowledged` relates to the cluster accepting the metadata change; `shards_acknowledged` reflects whether the required shard copies were started according to the semantics of the Create Index API. Do not infer that documents already exist or that all replicas at every future point in time are ready solely from the index creation response.

### Step 2 — Inspect the Index and Stored Configuration

```http
HEAD /catalog-products-v1

GET /catalog-products-v1

GET /catalog-products-v1/_settings

GET /catalog-products-v1/_mapping

GET /_alias/catalog-products-read

GET /_alias/catalog-products-write

GET /_cat/shards/catalog-products-v1?v
```

`HEAD` is useful to check whether a resource exists (via HTTP status). `_settings` shows the actual settings, including defaults added by Elasticsearch; `_mapping` lets you compare the created schema against the design. `_cat/shards` shows the current shard distribution.

### Step 3 — Test the Analyzer Before Indexing

```http
POST /catalog-products-v1/_analyze
{
  "analyzer": "product_name_folded",
  "text": "Bàn phím cơ không dây"
}
```

Observe the token list. With the standard tokenizer and the filters above, simple tokens such as `ban`, `phim`, `co`, `khong`, `day` can appear. This analyzer **does not understand Vietnamese phrases as specialized compound words**; if a project needs compound words, synonyms, or advanced linguistic analysis, you must test other analyzer solutions and evaluate real-world relevance.

For a field with a normalizer, you can use:

```http
POST /catalog-products-v1/_analyze
{
  "field": "sku",
  "text": "KB-1001"
}
```

The illustrative result should show the value normalized to lowercase, without being split into multiple tokens just because of the hyphen.

### Step 4 — Write a Document via the Write Alias

```http
PUT /catalog-products-write/_doc/p-1001?refresh=wait_for
{
  "product_id": "p-1001",
  "sku": "KB-1001",
  "name": "Bàn phím cơ không dây",
  "description": "Bàn phím gọn nhẹ dành cho làm việc và chơi game",
  "category": "keyboards",
  "price_vnd": 1290000,
  "stock": 25,
  "active": true,
  "created_at": "2026-11-29T09:00:00Z",
  "tags": ["mechanical", "wireless"],
  "attributes": [
    {"key": "switch", "value": "brown"},
    {"key": "layout", "value": "tkl"}
  ]
}
```

Here:

- `p-1001` in the path is the document's `_id` metadata. The `product_id` field in the JSON is indexed separately according to the mapping; Elasticsearch does not automatically synchronize these two values.
- `refresh=wait_for` makes the request wait until the operation becomes visible to search. It is suitable for labs; when ingesting large volumes, consider Bulk and periodic refresh.
- Because `dynamic=strict`, the document only uses declared fields. The `attributes` field accepts an array of two nested objects.

### Step 5 — Retrieve the Document via the Read Alias

```http
GET /catalog-products-read/_doc/p-1001
```

The response has `_index` pointing to the concrete index `catalog-products-v1`, `_id` as `p-1001`, and `_source` containing the product JSON. The alias currently points to one index, so GET by ID can resolve a target; if the read alias later points to multiple indices, use search or specify the physical index for GET.

### Step 6 — Full-Text Search, Filter, and Sort

```http
GET /catalog-products-read/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "ban phim co"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "active": true
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 1500000
            }
          }
        }
      ]
    }
  },
  "sort": [
    {"_score": "desc"},
    {"price_vnd": "asc"}
  ],
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    }
  }
}
```

`match` on `name` is analyzed using the analyzer. `term` on `active` and `range` on `price_vnd` check indexed values. The `terms` aggregation on `category` works because the field is `keyword`, while `name.raw` can be used for sorting/exact matching when needed.

**Key takeaway:** mappings serve the Query DSL. A schema that declares proper field types avoids heap-heavy workarounds or semantic errors at query time.

### Step 7 — Querying Nested Objects for Exact Key/Value Pairs

```http
GET /catalog-products-read/_search
{
  "query": {
    "nested": {
      "path": "attributes",
      "query": {
        "bool": {
          "filter": [
            {"term": {"attributes.key": "switch"}},
            {"term": {"attributes.value": "brown"}}
          ]
        }
      }
    }
  }
}
```

Both conditions sit inside the same `nested` query, so they must match **the same nested object**. If `attributes` were only a regular `object` type, array-of-objects data could be flattened per field and produce false matches where "key" comes from element A and "value" comes from element B.

### Step 8 — Testing Out-of-Schema Field Detection

```http
PUT /catalog-products-write/_doc/p-1002
{
  "product_id": "p-1002",
  "sku": "KB-1002",
  "name": "Bàn phím mini",
  "price_vnd": 490000,
  "unexpected_color": "red"
}
```

Because the root mapping declares `dynamic: strict`, the operation above is rejected since the `unexpected_color` field is not permitted. If this is a business attribute that needs to be searched, intentionally add the field to the mapping or revise the data model; do not blindly switch `dynamic` back to `true` to hide producer bugs.

## 6. Mapping Decisions That Often Cause Application Bugs

### 6.1. Using `text` for All Strings

A `text` field is analyzed into tokens. It is great for full-text search, but unsuitable if the goal is exact matching on a code or running a `terms` aggregation over the whole string. Use `keyword` for SKU, status, country code, category, and certain ID fields; use multi-fields when both needs exist.

### 6.2. Using `keyword` for Long Descriptions

`keyword` treats the entire string as a single value. A `term` query requires a value matching the field type semantics and does not automatically match individual words within a sentence like `match` on `text`. Long product descriptions usually need `text` with a verified analyzer.

### 6.3. Storing Numbers as Strings

If `price_vnd` is `keyword`, `gte/lte` price filters or sorting can operate lexicographically instead of numerically. This causes subtle bugs: the string `"100"` sorts before `"20"` lexicographically. Declare an appropriate numeric field, send JSON numbers, and validate source data before indexing.

### 6.4. Misunderstanding `object`, `nested`, and `flattened`

Regular object arrays do not preserve per-element field relationships in queries. `nested` preserves that relationship, but each nested element can require an internal Lucene document, increasing storage and query cost. For key-value maps with highly variable keys, you can consider `flattened` when search needs are mostly simple key/value lookups; this is a schema trade-off affecting data types and queries.

### 6.5. Letting Dynamic Data Create Too Many Fields

If payloads contain thousands of variable attribute names such as `event.property_123`, `event.property_124`, dynamic mapping can increase field counts and metadata memory usage. Model dynamic fields carefully, set appropriate mapping limits, consider `flattened`, or index only the attributes that actually need querying.

### 6.6. Confusing `_source` with Mapping

`_source` is the stored source JSON according to configuration; mapping determines how fields are indexed and queried. A field present in `_source` is not necessarily indexed—for example when `dynamic=false`. Conversely, the `name.raw` subfield is indexed but is not a standalone JSON key in `_source`.

## 7. How Far Can Settings and Mappings Be Changed?

Not every change can be applied directly to an active index.

| Change Needed | Typical Approach | Reason |
|---|---|---|
| Change replica count | Update Index Settings | `number_of_replicas` is a dynamic setting. |
| Change refresh interval | Update Index Settings | `refresh_interval` can generally be updated dynamically. |
| Add a new field that does not exist yet | Update Mapping API | Allows valid mapping expansion without requiring a new index. |
| Change `price_vnd` field from `keyword` to `long` | Create new index, reindex data | Already-indexed field types cannot be changed arbitrarily in place. |
| Change analyzer of an already-indexed `name` field | Create new index, reindex | Tokens of existing documents are not re-indexed just by editing a setting. |
| Change primary shard count | Consider split/shrink when eligible, or create/reindex | Primary shard count cannot be updated directly with regular settings commands. |
| Change nested/object structure | Usually create new index, reindex | Lucene storage and query structures differ. |

### Changing Dynamic Settings

```http
PUT /catalog-products-v1/_settings
{
  "index": {
    "number_of_replicas": 1,
    "refresh_interval": "2s"
  }
}
```

If running on a **single-node** cluster, increasing replicas to 1 prevents the replica from being allocated on the same node as the primary; the cluster/index may turn yellow due to unassigned replicas. For a single-node lab, you can adjust only `refresh_interval` and keep replicas at 0.

### Deliberately Adding a New Field

```http
PUT /catalog-products-v1/_mapping
{
  "properties": {
    "brand": {
      "type": "keyword"
    }
  }
}
```

This command adds a mapping for a new field; it **does not automatically populate `brand` values for existing documents**. If you want to search by brand on existing data, you must update/reindex documents from an appropriate data source. You cannot use this method to change an existing `name` field from `text` to `keyword`.

### Switching Schemas with a New Index and Aliases

When you must change a field type or analyzer, the safer workflow is **index versioning**:

1. Create `catalog-products-v2` with the desired settings/mappings, verifying analyzers and shard count.
2. Load data from the source system or use the Reindex API when an Elasticsearch source is appropriate.
3. Handle data changes occurring during migration via a brief write freeze, catch-up from an event log, or a designed synchronization strategy.
4. Reconcile documents, key queries, aggregations, and latency.
5. Switch read/write aliases using `POST /_aliases`, verify status, and only then consider deleting v1.

Reindex example in a test environment once v2 exists and has its schema declared:

```http
POST /_reindex
{
  "source": {
    "index": "catalog-products-v1"
  },
  "dest": {
    "index": "catalog-products-v2"
  }
}
```

`_reindex` does not automatically copy settings/mappings from source to destination, so v2 must be created first. The command also does not automatically guarantee capturing records that continue changing on the source during the copy.

Once v2 is ready, you can switch aliases:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-read"
      }
    },
    {
      "remove": {
        "index": "catalog-products-v1",
        "alias": "catalog-products-write"
      }
    },
    {
      "add": {
        "index": "catalog-products-v2",
        "alias": "catalog-products-write",
        "is_write_index": true
      }
    }
  ]
}
```

Alias updates are submitted together to change metadata consistently at the API level; you still must inspect the response and alias state, as well as ensure data synchronization is properly completed. **Switching aliases does not move data and does not turn Elasticsearch into a cross-system transaction.**

## 8. Index Templates: Applying a Schema to Multiple Indices

If an application needs to create multiple indices across generations or environments, hand-writing JSON for every index easily leads to configuration drift. A **composable index template** lets you define settings/mappings/aliases for new indices matching a name pattern.

Example of a minimal template for a separate index series; in a real project, align it with the complete analyzer/mapping configuration:

```http
PUT /_index_template/catalog-products-template
{
  "index_patterns": ["catalog-products-v*"],
  "priority": 200,
  "template": {
    "settings": {
      "number_of_shards": 2,
      "number_of_replicas": 0
    },
    "mappings": {
      "dynamic": "strict",
      "properties": {
        "product_id": {"type": "keyword"},
        "sku": {"type": "keyword"},
        "name": {"type": "text"},
        "price_vnd": {"type": "long"}
      }
    }
  }
}
```

The template above illustrates the declaration syntax. It **does not retroactively modify** the already-created `catalog-products-v1`; it is only evaluated when creating a new index matching the pattern. If you create `catalog-products-v2` and need the full mapping from the lab, provide the complete schema via the template or Create Index API—do not assume the shortened template example is equivalent to v1.

Check which template would apply to a hypothetical index name:

```http
POST /_index_template/_simulate_index/catalog-products-v3
```

When multiple templates match an index, priority and component template composition rules determine the effective configuration. In projects with built-in system templates (logs, metrics, data streams), avoid overly broad index patterns or priorities that cause unintended overrides. Understand clearly how a physical index name differs from an **alias** and a **data stream**; data streams have their own template and lifecycle requirements.

## 9. Configurations Related to Vector Search and Special Data Types

A product index model can be extended with vector embeddings to support semantic search. A vector field must be designed upfront in terms of **dimensions** and **similarity metric**. Conceptual declaration example:

```json
{
  "mappings": {
    "properties": {
      "name_embedding": {
        "type": "dense_vector",
        "dims": 384,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

The snippet above is a **mapping example for a separate index**, not a complete body to add directly into the lab index that already has a strict schema. It assumes an embedding model producing 384 dimensions. Index options, quantization, dimension limits, and vector handling depend on the Elasticsearch version and deployment type; verify support before creating a production index.

Switching to an embedding model with a different dimensionality usually requires **a new field/vector index and regenerating embeddings**. Do not try to force 768-dimensional vectors into a field declared with 384 dimensions. Vector search quality also depends on data, the model, metadata filter combinations, and choosing approximate vs. exact search.

Needs such as `geo_point`, `join`, `flattened`, or custom similarity also require deliberate mapping choices based on real queries. Only add structures the application will actually use, as every choice carries indexing/storage/search cost.

## 10. Integration in Java and Spring Data Elasticsearch

A Java application should generally manage index creation as a controlled provisioning/migration step, rather than having every instance attempt to create the same index on startup. This makes schema error checking and deploying consistent index versions transparent.

### Java API Client: Creating an Index with Basic Field Types

This condensed example illustrates the typed API of the Elasticsearch Java API Client. The REST hands-on section above remains the fuller reference for analyzers, nested mappings, and aliases:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.mapping.DynamicMapping;
import co.elastic.clients.elasticsearch.indices.CreateIndexResponse;

// client is an ElasticsearchClient configured for the cluster.
CreateIndexResponse result = client.indices().create(c -> c
    .index("catalog-products-java-v1")
    .settings(s -> s
        .numberOfShards("2")
        .numberOfReplicas("0"))
    .mappings(m -> m
        .dynamic(DynamicMapping.Strict)
        .properties("product_id", p -> p.keyword(k -> k))
        .properties("name", p -> p.text(t -> t))
        .properties("price_vnd", p -> p.long_(n -> n))
    )
);

System.out.println(result.acknowledged());
```

Specific API names can change when upgrading the client, so use a Java API Client version compatible with the server and check that version's documentation. The example index name `catalog-products-java-v1` is chosen separately to avoid colliding with the lab index already created.

For large mappings configurations, you can feed reviewed JSON into a migration/deployment pipeline rather than repeating the entire schema via builders across multiple services. What matters is that every environment applies the same version-controlled source schema.

### Spring Data Elasticsearch and Schema Management

Spring Data Elasticsearch supports mapping annotations on entities, such as `@Document`, `@Field`, and index management APIs. However, auto-generating mappings from Java classes does not always fully express custom analyzers, normalizers, nested fields, custom settings, or production alias strategies.

In a multi-service system:

- Pick **a single point responsible for creating/migrating indices**.
- Keep the schema in reviewed, version-controlled config files or migrations.
- Map Java fields to Elasticsearch types deliberately, aligning JSON naming conventions.
- Read/write through logical aliases when schema switches are needed without changing client code.
- If framework auto-index creation is enabled, explicitly define when it runs, what permissions it uses, and what happens if the index already exists.

Example application configuration:

```yaml
search:
  products:
    read-alias: catalog-products-read
    write-alias: catalog-products-write
```

These are **application-defined** configuration properties, not default Spring Boot keys. The application binds these values into the corresponding services/repositories itself.

## 11. Common Errors When Creating an Index

| Symptom/Error | Cause to Check | Resolution |
|---|---|---|
| `resource_already_exists_exception` | Index already exists | Check with `HEAD`/`GET`, compare existing schema; do not delete an index containing data just to rerun a script. |
| `invalid_index_name_exception` | Name violates rules: uppercase letters, invalid characters, special prefixes | Pick a stable lowercase name, e.g., `catalog-products-v1`. |
| `mapper_parsing_exception` | Invalid JSON/mapping, mismatched field type or option | Check settings/mappings paths and parameter names; test Create Index on a new lab index. |
| `strict_dynamic_mapping_exception` | Document contains an undeclared field under `dynamic: strict` | Fix the producer or update the schema deliberately. |
| `document_parsing_exception` | Document value cannot be parsed as the field type | Check JSON types, date formats, numbers, and source data. |
| Accented/accentless text does not match as expected | Analyzer/tokenization does not fit | Use `_analyze`, compare index-time and search-time analyzers. |
| Cannot sort/aggregate on `text` | Field lacks a keyword multi-field | Use `name.raw`/`keyword` appropriately; reindex when historical values are needed for a new subfield. |
| Index is yellow after creation | Replicas are unassigned, often due to having only one node | Check `_cat/shards` and HA goals; do not assume yellow means primary loss. |
| Writing via alias fails | Alias lacks an unambiguous write index when pointing to multiple indices | Use `is_write_index` and check `GET /_alias/...`. |
| Changed mapping, but old searches are still wrong | Earlier documents lack the new tokens/fields | Reindex or update data to rebuild the inverted index. |

When index creation fails, read the **error type and reason** in the JSON response rather than looking only at the HTTP status. To verify whether the cluster/index is healthy, use:

```http
GET /_cluster/health/catalog-products-v1

GET /_cat/indices/catalog-products-v1?v

GET /_cat/shards/catalog-products-v1?v
```

The account needs permissions to create and manage the corresponding indices. In production systems, runtime service permissions are usually separate from provisioning accounts; restrict create/delete index permissions for applications when unnecessary. Aliases or `dynamic=strict` do not replace authorization.

## 12. Integrating Schemas into Development and Testing Workflows

A good index definition is not just valid JSON. It should answer the following questions:

1. **Workload:** how many documents, how fast does storage grow, what is the write/search ratio, and what are the latency and availability requirements?
2. **Shards:** are primary/replica counts based on actual scale or copied from another example? Is there a plan for when data grows?
3. **Field types:** which fields are for full-text, which for filtering/sorting/aggregations, and which need nested or vector types?
4. **Analysis:** do the analyzer/normalizer handle Vietnamese data and SKUs properly? Are there input/output examples verified with `_analyze`?
5. **Schema evolution:** who is allowed to add fields? How will incompatible changes create v2/reindex?
6. **Aliases:** do services only know logical aliases or are they hard-coding physical indices? Is there a clearly defined write index?
7. **Durability:** have replicas, snapshots, and failure recovery been designed? Replicas are not backups.
8. **Observability:** have refresh, search latency, shard size, field count, and mapping/ingest errors been measured?

In development environments, you can perform manual verification before integration:

- Create a new index with the intended configuration.
- Call `GET /<index>/_mapping` and `GET /<index>/_settings` to confirm.
- Send a valid sample document and a document with an invalid field to verify `dynamic=strict`.
- Test full-text match, exact term, range, sort, aggregation, and nested queries matching real use cases.
- Test refresh/search after writing, and check read/write aliases.
- Test adding a field and switching index versions on simulated data.

Only after the schema behaves reliably should a large ingest pipeline write data into a real index.

## 13. Self-Check Questions

1. When should `number_of_shards` and `number_of_replicas` be declared upfront in the Create Index API? Which setting can be changed dynamically?
2. Why should the `sku` field be `keyword`, while `name` is usually `text`? When is `name.raw` needed?
3. How do analyzers and normalizers differ? Where are they declared in the Create Index API?
4. Does `dynamic: strict` reject a document missing the `price_vnd` field? Does it reject an undeclared field?
5. Why does the `attributes` object array require `nested` if queries must match `key/value` pairs on the same element?
6. After creating an index, the application wants to switch `name` to a completely different analyzer. Can you just call Update Settings and have all old documents automatically re-tokenize?
7. Why can replica 1 make an index yellow on a single-node cluster? Does that mean primary data is lost?
8. Can the Create Index API declare read/write aliases from the start? Why is `is_write_index` needed when an alias has multiple targets?
9. Does reindexing data from v1 to v2 automatically transfer mappings/settings and new documents arriving while reindexing runs?
10. If adding `dense_vector` for semantic search, why must dimensions align with the embedding model and compatibility be checked before deployment?

## 14. References

- [Create index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-create) — structure of `settings`, `mappings`, and `aliases` when creating an index.
- [Index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules) — shard, refresh, and related settings configuration.
- [Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping) — field types, dynamic mapping, and schema updates.
- [Analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/anatomy-of-an-analyzer) — tokenizer/filter components and text analysis mechanism.
- [Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases) — read/write aliases and switching index targets.
- [Index templates](https://www.elastic.co/docs/manage-data/data-store/templates) — applying configurations to future indices.
- [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex) — copying data into an index with a new schema.

**Conclusion:** creating an index with explicit `settings` and `mappings` lets development teams control **how data is stored, analyzed, indexed, and queried** from the start. `settings` governs operational characteristics; `mappings` governs field semantics; `aliases` provides a stable naming contract for applications. When incompatible changes are required, create a new index version, ingest and reconcile data, and then switch aliases in a controlled manner. This provides a reliable foundation for full-text search, aggregations, vector search, and Elasticsearch integration in Java/Spring Boot.
