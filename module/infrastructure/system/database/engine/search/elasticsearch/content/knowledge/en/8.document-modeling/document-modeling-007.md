# Mapping Explosion, Field Limits, and Dynamic Templates

In Elasticsearch, a **document** is typically JSON, while a **mapping** defines field names, data types, and how they are indexed. A single document adding a few new attributes looks harmless, yet if millions of documents continuously introduce **different field names**, the number of fields in the mapping grows rapidly and becomes a cluster-wide problem. This phenomenon is known as **mapping explosion**.

This lesson belongs to the **Document Modeling** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. This knowledge helps stabilize data design before optimizing analyzers, Query DSL, relevance scoring, aggregations, and vector search; it also reduces incidents in shard management, backups, and Java or Spring Data Elasticsearch application integration.

The goal is to understand **why mapping explosion happens**, how to use **field limits** as guardrails, how to pick **dynamic mapping** modes, and how to define **dynamic templates** so new fields receive the right data types. The REST API examples can be executed in Kibana Dev Tools or an authorized HTTP client against a test cluster.

## 1. What Is Mapping Explosion?

**Mapping explosion** occurs when the number of fields defined in an index's mapping grows excessively large—usually because applications continuously ingest objects with **unstable key names** and Elasticsearch automatically generates mappings for every new key.

For example, a log collector sends:

~~~json
{
  "event_id": "e-1001",
  "service": "gateway",
  "labels": {
    "request_83f1": "blocked",
    "trace_7ab2": "sampled"
  }
}
~~~

Another event contains:

~~~json
{
  "event_id": "e-1002",
  "service": "gateway",
  "labels": {
    "request_17cc": "allowed",
    "trace_991d": "sampled"
  }
}
~~~

If `labels` is an `object` with standard **dynamic mapping**, Elasticsearch creates fields `labels.request_83f1`, `labels.trace_7ab2`, `labels.request_17cc`, and `labels.trace_991d`. Over millions of requests, every new key expands the mapping, even though the underlying values are simply `blocked` or `allowed`.

Key distinctions:

- **Many documents** do not cause mapping explosion by themselves if they share the same set of field names.
- **One field having many distinct values** (high cardinality) does not increase the mapped field count. For instance, a `keyword` `request_id` field with millions of distinct values is still a single mapped field.
- **Many distinct keys inside objects** increase the field count; a single field with many **multi-fields** also adds to the total mapping count.
- Nested objects, runtime fields, and field aliases have distinct characteristics; examine how each contributes to mapping limits and cost.

Therefore, the first thing to inspect is **whether key names in your data are bounded**, before deciding how to store them.

## 2. Why Does an Oversized Mapping Affect the Entire System?

A mapping is not local to one document. It is **index metadata** managed inside **cluster state** that must be propagated to, parsed, and updated across all relevant nodes.

~~~mermaid
flowchart TD
    A["Data source with many dynamic keys"] --> B["Dynamic mapping creates new fields"]
    B --> C["Index mapping grows rapidly"]
    C --> D["Heavier cluster state and metadata"]
    C --> E["Every node needs extra resources to track fields"]
    D --> F["Mapping updates / node restarts / dashboards slow down"]
    E --> G["Heap, CPU, startup, and queries under pressure"]
    G --> H["High latency or failures when hitting limits"]
~~~

Common consequences:

| Symptom | Likely Cause | Practical Impact |
|---|---|---|
| Indexing fails with `Limit of total fields ... has been exceeded` | New fields push total fields past `index.mapping.total_fields.limit` | Some documents fail to index |
| Bloated mapping and cluster state | Vast numbers of declared field and object names | Heap consumption, slow metadata updates and state recovery |
| Queries spanning too many fields | Query DSL expands field wildcards or evaluates many clauses | Higher CPU, heap, and query planning/execution time |
| Field discovery UIs respond slowly | Overly long field list | Harder administration, exploration, and dashboard authoring |
| Wrong field types inferred | First document tricks dynamic mapping into picking a bad type | Later documents fail or queries/aggregations break |
| Constant mapping updates | Source emits new keys on every request | Extra cluster coordination work and unstable performance |

Field limits are **guardrails**, not an automatic data-cleaning fix. Raising the limit from 1,000 to 20,000 without fixing the key-generating source simply allows the mapping to keep growing until the problem returns worse than before.

## 3. Distinguishing Field Count, Value Count, and Object Depth

Example:

~~~json
{
  "user_id": "u-1",
  "tags": ["hot", "sale", "new"],
  "specifications": {
    "color": "black",
    "weight_grams": 220
  }
}
~~~

With a proper mapping, `tags` remains **one field** despite holding three values. The `specifications` object produces subfields `specifications.color` and `specifications.weight_grams`; the object mapper itself can also count toward mapping limits.

| Quantity | Meaning | How to Handle When Too Large |
|---|---|---|
| **Document count** | How many records exist in the index | Manage shards, retention, data tiers, indexing throughput |
| **Field count** | How many fields/objects/related definitions exist in the mapping | Schema governance, dynamic modes, templates, `flattened`, limits |
| **Cardinality** | How many distinct values appear in one field | Design aggregations, memory sizing, workload analysis |
| **Object depth** | How many levels of nested objects/fields exist | JSON design and depth limits |
| **Nested object count** | How many nested objects appear inside one document | Evaluate nested model, limits, and query cost |

These metrics are related but **not interchangeable**. For example, moving a 100,000-key map into `flattened` lowers the field count, yet the data does not vanish; `_source` size and query cost must still be measured.

## 4. How Does Dynamic Mapping Work?

When Elasticsearch receives a document containing a field name absent from the mapping, **dynamic mapping** decides whether to register a new field. By default, objects and standard fields allow dynamic mapping creation, and Elasticsearch infers field types from JSON values or recognizable strings.

Example:

~~~http
PUT /events-dynamic-lab
Content-Type: application/json

{
  "mappings": {
    "dynamic": true,
    "properties": {
      "event_id": { "type": "keyword" }
    }
  }
}
~~~

Index a document:

~~~http
PUT /events-dynamic-lab/_doc/1?refresh=wait_for
Content-Type: application/json

{
  "event_id": "e-1",
  "labels": {
    "request_abc": "ok",
    "request_xyz": "blocked"
  }
}
~~~

Inspect:

~~~http
GET /events-dynamic-lab/_mapping
~~~

Because dynamic mapping is enabled, the mapping gains definitions for `labels` and its subfields. Subsequent documents introducing new keys continue growing the mapping.

### 4.1. Four `dynamic` Modes to Know

| `dynamic` Value | Behavior on Undeclared Field | Typical Use Case |
|---|---|---|
| `true` | Creates a new mapped field via inference or templates | Convenient for exploration; requires key discipline |
| `false` | Creates no mapping for new fields; data may remain in `_source` | Retaining flexible metadata that does not need search |
| `strict` | Rejects documents containing undeclared fields in that scope | Enforcing an explicit schema contract |
| `runtime` | Creates dynamic runtime fields instead of indexed fields where supported | Useful when trading query-time compute for smaller indices |

`dynamic` can be set at the **root mapping** or on an **individual `object` field**. An object can override the root setting; if omitted, it inherits from its parent mapping.

**Do not misunderstand `dynamic: false`:** unknown field data is typically still preserved inside `_source`, yet has no mapping for direct search. It does not strip fields before storing `_source`. Conversely, `dynamic: strict` causes writes to fail, so plan schema migrations before shipping new fields.

### 4.2. Illustrating `false` and `strict`

~~~http
PUT /events-controlled-lab
Content-Type: application/json

{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "event_id": { "type": "keyword" },
      "diagnostics": {
        "type": "object",
        "dynamic": false
      }
    }
  }
}
~~~

The following document is **valid** because `diagnostics` accepts undeclared subkeys without creating mappings for them:

~~~http
PUT /events-controlled-lab/_doc/1
Content-Type: application/json

{
  "event_id": "e-1",
  "diagnostics": {
    "debug_step_8a": "parsed",
    "unknown_flag": true
  }
}
~~~

Whereas this document is **rejected** because `unknown_top_level` sits at the `strict` root mapping:

~~~http
PUT /events-controlled-lab/_doc/2
Content-Type: application/json

{
  "event_id": "e-2",
  "unknown_top_level": "unexpected"
}
~~~

Try `GET /events-controlled-lab/_doc/1` and `GET /events-controlled-lab/_mapping` to verify: `diagnostics.debug_step_8a` appears in `_source`, yet no separate field mapping exists for it.

### 4.3. Dynamic `runtime` Does Not Eliminate All Costs

`dynamic: "runtime"` turns dynamically discovered fields into **runtime fields** where supported. Querying runtime fields evaluates values at read time rather than using prebuilt inverted indices or `doc_values`; performance depends on query type and dataset size.

It is **not a default cure for mapping explosion**: large numbers of runtime field names still bloat metadata and count against field limits. Use it only when schema flexibility is required and query cost has been measured.

## 5. `index.mapping.total_fields.limit`: The Index Safety Guardrail

The most critical setting:

~~~json
{
  "index.mapping.total_fields.limit": 1000
}
~~~

Across many traditional Elasticsearch versions, the default cap is **1,000 fields per index**. Exact defaults and behavior can vary by version and deployment tier; verify your cluster's active configuration.

This limit counts mapping definitions such as **standard fields, object mappings, multi-fields, field aliases, and runtime fields** according to version rules. It applies **per index**, not across the sum of all indices in the cluster.

Example creating a test index with a cap of 200:

~~~http
PUT /events-limited-lab
Content-Type: application/json

{
  "settings": {
    "index.mapping.total_fields.limit": 200
  },
  "mappings": {
    "dynamic": true,
    "properties": {
      "event_id": { "type": "keyword" },
      "event_time": { "type": "date" }
    }
  }
}
~~~

To adjust the limit on an existing index, use the index settings API where supported:

~~~http
PUT /events-limited-lab/_settings
Content-Type: application/json

{
  "index.mapping.total_fields.limit": 300
}
~~~

**Raising the limit does not shrink an existing mapping**, fix randomly generated keys, or magically restore performance. If you raise it temporarily to unblock ingestion, set a review milestone, monitor heap/cluster state, and execute a schema fix plan.

### 5.1. When the Limit Is Exceeded

If a document introduces a new field pushing the mapping past the cap, the write fails with an error like:

~~~text
Limit of total fields [N] has been exceeded
~~~

The error triggers when adding a new definition; documents **using only already-mapped fields** still succeed unless another error occurs.

Track down the key-generating source instead of just raising `N`. A classic anti-pattern is turning `request_id`, `session_id`, `user_id`, device names, or timestamps into **field names** instead of **values of a fixed field**.

For example, change:

~~~json
{
  "requests": {
    "req-9812": "ok",
    "req-7721": "failed"
  }
}
~~~

into a stable schema structure such as:

~~~json
{
  "request_results": [
    { "request_id": "req-9812", "status": "ok" },
    { "request_id": "req-7721", "status": "failed" }
  ]
}
~~~

In this case, choose **`nested`** if queries must verify `request_id` and `status` belong to **the same element**; or consider a separate event index where each request is its own document. Using a regular object array without accounting for cross-object matches can introduce business logic bugs.

### 5.2. `ignore_dynamic_beyond_limit`: Ignoring New Fields Instead of Failing

Some Elasticsearch versions support:

~~~http
PUT /events-limited-lab/_settings
Content-Type: application/json

{
  "index.mapping.total_fields.ignore_dynamic_beyond_limit": true
}
~~~

When enabled, **new dynamic fields** exceeding the limit are omitted from the mapping while the document write still succeeds; ignored field names are typically recorded in **`_ignored`** metadata for inspection. Values may still appear in `_source`, yet **are not indexed for search like mapped fields**.

This trades **ingest availability** against **search completeness**. Never assume this solves mapping explosion. A pipeline that accepts every payload while silently dropping searchability on critical fields can cause subtler bugs than rejecting bad documents.

If enabled, add metrics/alerts on ignored fields and clearly document which business fields must always be indexed.

### 5.3. Related Limits

Beyond total field count, other settings guard mapping and document structure:

| Setting | Problem Guarded Against | Notes |
|---|---|---|
| `index.mapping.total_fields.limit` | Total mapping definitions too large | Guardrail for field count per index |
| `index.mapping.total_fields.ignore_dynamic_beyond_limit` | Behavior when dynamic fields exceed the cap | Can accept document while skipping new fields |
| `index.mapping.depth.limit` | Deeply nested JSON objects | Does not replace the field-count limit |
| `index.mapping.nested_fields.limit` | Too many distinct `nested` fields in a mapping | Distinct from total nested elements inside a document |
| `index.mapping.nested_objects.limit` | Too many nested objects inside one document | Impacts document size and processing cost |

Each limit has version-dependent defaults and scopes. Never raise them all blindly without pinpointing which structure is growing. For queries with many auto-generated clauses, also evaluate Boolean query clause limits and costs in your version.

## 6. What Is a Dynamic Template?

A **dynamic template** is a rule set that **selects a mapping for newly discovered fields** based on field name, field path, or the JSON value type detected by Elasticsearch. When a dynamic field appears, Elasticsearch evaluates matching templates and uses the template's mapping definition to create the field.

For example, a log sends `labels.region: "vn"`. By default, strings map as `text` with a `keyword` multi-field; yet we only need **exact filtering**. A dynamic template can force every string under `labels.*` to map strictly as `keyword`, eliminating extra multi-fields and unnecessary text analysis.

### 6.1. Basic Syntax

~~~json
{
  "dynamic_templates": [
    {
      "labels_as_keyword": {
        "path_match": "labels.*",
        "match_mapping_type": "string",
        "mapping": {
          "type": "keyword",
          "ignore_above": 256
        }
      }
    }
  ]
}
~~~

- **`dynamic_templates`**: an ordered list of rules.
- **Template name** such as `labels_as_keyword`: identifies and documents the rule.
- **`match`**: matches field name patterns, e.g., `*_id`.
- **`path_match`**: matches full dotted field paths, e.g., `labels.region`.
- **`unmatch`**, **`path_unmatch`**: excludes specific field names or paths.
- **`match_mapping_type`**: matches the type Elasticsearch inferred from JSON (`string`, `long`, `double`, `boolean`, `date`, `object`).
- **`mapping`**: mapping definition applied when the template matches. Depending on requirements, some templates can define `runtime` instead of `mapping`.

**Order matters:** when multiple templates match, **the first matching template** wins. Place specific rules ahead of general rules, and test against real JSON samples.

### 6.2. Dynamic Templates Do Not Limit Key Count

Dynamic templates control **the type assigned to created fields**, not **how many new field names** can be created. If `labels` still receives one million distinct keys, each key is still mapped as a separate `keyword` field; only multi-fields and analyzer overhead are avoided—mapping explosion still happens.

Therefore, templates must pair with **data contracts**, field limits, and `flattened` or `dynamic: false` for objects holding truly open-ended keys.

## 7. Lab: Combining Strict Mapping, Dynamic Templates, and Flattened

We design an index for a product search page. Core fields like ID, title, and timestamp need strict schemas; labels and metrics have application-controlled names; open-ended attributes go into a `flattened` field.

~~~mermaid
flowchart LR
    A["Product JSON document"] --> B{"Field name?"}
    B -->|"product_id, title, created_at"| C["Explicit mapping"]
    B -->|"labels.*, metrics.*"| D["Dynamic templates: keyword / numeric"]
    B -->|"attrs: free-form keys"| E["flattened: single mapped field"]
    B -->|"raw_debug.*"| F["dynamic:false, kept in _source"]
    B -->|"Undeclared root field"| G["dynamic:strict, rejected"]
~~~

### Step 1. Create the Index and Mapping

~~~http
PUT /products-modeling-lab
Content-Type: application/json

{
  "settings": {
    "index.mapping.total_fields.limit": 200
  },
  "mappings": {
    "dynamic": "strict",
    "date_detection": false,
    "dynamic_templates": [
      {
        "label_keywords": {
          "path_match": "labels.*",
          "match_mapping_type": "string",
          "mapping": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      {
        "metric_integers": {
          "path_match": "metrics.*",
          "match_mapping_type": "long",
          "mapping": {
            "type": "long"
          }
        }
      },
      {
        "metric_decimals": {
          "path_match": "metrics.*",
          "match_mapping_type": "double",
          "mapping": {
            "type": "double"
          }
        }
      }
    ],
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "created_at": { "type": "date" },
      "attrs": { "type": "flattened" },
      "raw_debug": {
        "type": "object",
        "dynamic": false
      },
      "labels": {
        "type": "object",
        "dynamic": true
      },
      "metrics": {
        "type": "object",
        "dynamic": true
      }
    }
  }
}
~~~

This design intentionally assigns clear roles:

1. **Root `dynamic: strict`** blocks unexpected top-level fields.
2. **`attrs` as `flattened`** holds colors, options, and extra specs with variable key names requiring only keyword filters.
3. **`raw_debug.dynamic: false`** retains debug payloads in `_source` without indexing child keys.
4. **`labels.dynamic: true`** creates new fields under `labels` via the `keyword` template.
5. **`metrics.dynamic: true`** creates `long` or `double` fields matching the incoming JSON number type.
6. **Field limit 200** caps unchecked growth. You must still whitelist or bound `labels`/`metrics` names at ingestion.

This example teaches the mechanics and is **not a production-ready schema**. If `labels` or `metrics` also have completely unbounded keys, choose another model rather than letting dynamic templates generate unlimited fields.

### Step 2. Index a Sample Document

~~~http
PUT /products-modeling-lab/_doc/p-1001?refresh=wait_for
Content-Type: application/json

{
  "product_id": "p-1001",
  "title": "Bluetooth Headphones",
  "created_at": "2026-11-29T09:00:00Z",
  "attrs": {
    "color": "black",
    "features": {
      "wireless": "yes",
      "noise_cancelling": "yes"
    }
  },
  "raw_debug": {
    "request_9f1": "sample-a",
    "collector": "ingest-node"
  },
  "labels": {
    "region": "vn",
    "tier": "standard"
  },
  "metrics": {
    "views": 120,
    "click_rate": 0.25
  }
}
~~~

After indexing, `labels.region`, `labels.tier`, `metrics.views`, and `metrics.click_rate` are mapped by the templates. Child keys inside `attrs` and `raw_debug` **do not add individual mapped fields** the way standard dynamic objects do.

Verify:

~~~http
GET /products-modeling-lab/_mapping
GET /products-modeling-lab/_doc/p-1001
GET /products-modeling-lab/_field_caps?fields=labels.*,metrics.*,attrs
~~~

In `_mapping`, confirm `labels.region` is `keyword`, `metrics.views` is `long`, and `metrics.click_rate` is `double`. `raw_debug.request_9f1` appears in `_source` yet has no individual indexed field.

### Step 3. Query Combining Typed Fields and `flattened`

~~~http
GET /products-modeling-lab/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "headphones" } }
      ],
      "filter": [
        { "term": { "labels.region": "vn" } },
        { "term": { "attrs.color": "black" } },
        { "range": { "metrics.views": { "gte": 100 } } }
      ]
    }
  }
}
~~~

On the sample document, `labels.region`, `attrs.color`, and `metrics.views` all match. Note: **`flattened` treats leaf values as keywords** for most queries even when the source held numbers. Whenever you need numeric `range`, `sum`, or `avg`, create dedicated numeric fields rather than placing `attrs.price` or `attrs.views` inside `flattened` and expecting numeric behavior.

### Step 4. Send an Unexpected Root Field and Check the Error

The following request is **expected to fail** because `unexpected_flag` is undeclared at the root:

~~~http
PUT /products-modeling-lab/_doc/p-invalid
Content-Type: application/json

{
  "product_id": "p-invalid",
  "title": "Invalid Product",
  "unexpected_flag": true
}
~~~

The error belongs to `strict_dynamic_mapping_exception`. To add a new business field, update mappings deliberately or prepare a new index version, update producers/consumers, and test before rollout.

### Step 5. Test Flexible Keys and Inspect Field Counts

Adding `attrs.serial_2026_001` does not force Elasticsearch to create a new individual mapper under `attrs`, because `attrs` is `flattened`. By contrast, adding new keys under `labels` causes the dynamic template to create a new mapped field per key, eventually hitting the limit.

Inspect with:

~~~http
GET /products-modeling-lab/_mapping
GET /products-modeling-lab/_settings?filter_path=*.settings.index.mapping.total_fields
~~~

Never estimate field count by counting only root `properties`: nested objects, multi-fields, runtime fields, and related definitions also count.

## 8. Design Techniques to Prevent Mapping Explosion

No single technique fits every workload. Choose based on key behavior and query needs:

| Strategy | Use When | Benefits | Limitations |
|---|---|---|---|
| **Explicit mapping + `dynamic: strict`** | Core business data has a stable schema | Catches stray fields, enforces contracts | Producers must coordinate schema changes |
| **`dynamic: false`** on an object | Need to retain debug payloads without per-key search | Prevents creating mapped fields | New fields are unsearchable |
| **`flattened`** | Free-form JSON maps mainly filtered as keywords | Stops mapped-field explosion | Limited typed/numeric range queries |
| **Dynamic templates** | Groups of new fields follow clear naming/type rules and bounded key counts | Standardizes types, avoids unwanted multi-fields | Does not cap total key names |
| **Schema normalization at ingest** | Untrusted sources or multiple payload versions | Drops/renames junk keys before indexing | Adds processing logic and pipeline management |
| **Split indices/documents by domain** | One document holds unrelated branches | Lowers coupling, fits distinct queries | Adds sync and multi-index query complexity |
| **Index templates / component templates** | Many indices of the same kind, rollover, or data streams | Standardizes mappings and limits at creation time | Requires managing template order and precedence |

### 8.1. Turn Dynamic Keys into Values

**Never use unique values as key names.** For example:

~~~json
{
  "sessions": {
    "session-100": 12,
    "session-101": 23
  }
}
~~~

If you only need to look up individual sessions, model them as:

~~~json
{
  "session_id": "session-100",
  "event_count": 12
}
~~~

and store each session as a separate document. If you must retain a map solely for exact lookups like `session-100`, consider `flattened` alongside document-size controls.

### 8.2. Prefer Explicit Types for Frequently Used Fields

Fields used in numeric/date ranges, aggregations, or sorting deserve semantically accurate `long`, `double`, or `date` mappings. Do not dump all metadata into `flattened` just out of convenience. Pick proper types and precision for money, `ip` for network filtering, and `text` with analyzers for full-text search.

Fields powering ranking signals, vector embeddings, or geo-search require specialized mappings; using dynamic object keys to store thousands of vector components is no substitute for `dense_vector`.

### 8.3. Control Dynamic Templates with Paths and Ordering

To map every field ending in `_id` as `keyword`:

~~~json
{
  "dynamic_templates": [
    {
      "ids": {
        "match": "*_id",
        "match_mapping_type": "string",
        "mapping": { "type": "keyword" }
      }
    }
  ]
}
~~~

If you also have a catch-all string rule, place **the `ids` rule first** so it takes priority. Avoid overly broad patterns like `path_match: "*"` that can accidentally capture objects/nested fields or mis-map types. Use `path_unmatch` to exclude branches and `match_pattern: "regex"` when regular expressions are needed; verify exact behavior on your target Elasticsearch version.

### 8.4. Templates Are a Schema Policy, Not Retroactive Cleanup

Dynamic templates apply when **a new field is discovered and added to the mapping**. They do not mutate existing field types, remove old mappings, or reindex already-indexed data.

If `labels.region` was previously mapped as `text`, adding a `keyword` template later does not convert it to `keyword`. Plan a new mapping version and reindex whenever existing field types must change.

## 9. Remediating an Index Already Hit by Mapping Explosion

Suppose a production log index already accumulated tens of thousands of mapped fields because a collector emitted random IDs as keys.

1. **Isolate the key-generating source:** inspect index mappings, sample documents, ingest pipelines, and producer versions. Separate genuinely queried fields from incidental metadata.
2. **Stop new fields from being generated:** patch collectors to normalize names, enforce current field limits, and apply `dynamic: false` or `strict` in the new schema. Never break producers that still rely on legacy fields without coordination.
3. **Design the new index:** declare explicit schemas, move free-form maps to `flattened`, apply templates for bounded field groups, and set total field limits.
4. **Migrate data:** run `_reindex` with appropriate transformations/normalization; remember reindex does not copy all settings, mappings, or aliases automatically.
5. **Handle concurrent updates:** replay deltas via CDC/outbox, controlled dual-writes, or brief write pauses depending on consistency needs.
6. **Verify and cut over:** reconcile document counts, IDs, updates/deletes, Query DSL results, aggregations, and indexing/search rates; swap aliases atomically once ready.
7. **Monitor post-rollout:** track field counts, mapping growth, indexing errors, `_ignored`, heap, and cluster-state update latency.

~~~mermaid
flowchart LR
    Old["Index v1: dynamic keys caused mapping explosion"] --> Diagnose["Identify keys, schema, and sources"]
    Diagnose --> New["Create index v2: explicit + flattened + templates"]
    Old --> Reindex["Reindex and normalize"]
    New --> Reindex
    Reindex --> Delta["Sync final changes"]
    Delta --> Check["Reconcile data and queries"]
    Check --> Switch["Swap read/write aliases"]
    Switch --> Monitor["Monitor field count, indexing/search"]
~~~

**You cannot simply delete an old mapped field from a live index and immediately reclaim all resources.** In most cases, creating a new index and reindexing is required to shed obsolete mappings. Aliases keep API endpoints stable for applications, yet do not fix schemas or data on their own.

## 10. Monitoring and Diagnostics

Useful read-only APIs:

~~~http
# Inspect active mapping
GET /products-modeling-lab/_mapping

# Inspect field limit settings
GET /products-modeling-lab/_settings?include_defaults=true&filter_path=*.settings.index.mapping.total_fields,*.defaults.index.mapping.total_fields

# Inspect field capabilities for search/aggregation
GET /products-modeling-lab/_field_caps?fields=*

# Basic index and cluster health
GET /_cat/indices/products-modeling-lab?v
GET /_cluster/health
~~~

For indices with huge mappings, `_mapping` or `_field_caps?fields=*` can return very large payloads. Scope calls to specific indices or field patterns, or use dedicated inspection tools rather than polling across all production indices.

Metrics to monitor:

- Mapped field counts and daily/weekly growth rates; identify newly appearing fields.
- `Limit of total fields` errors and documents rejected due to mapping failures.
- Counts of documents/fields skipped when `ignore_dynamic_beyond_limit` or `ignore_malformed` is active.
- Node JVM heap, CPU, indexing latency, query latency, pending tasks, and cluster-state update time.
- Latency of metadata/query APIs used by applications and Kibana.

If write errors begin right after an application deployment, inspect changes to **incoming JSON payloads**—especially maps keyed by request IDs, arbitrary HTTP headers, client tags, or unnormalized data.

## 11. Common Design Misconceptions

| Misconception | Why It Is Wrong | Fix |
|---|---|---|
| "Raising `total_fields.limit` solves mapping explosion" | Only delays hitting the ceiling; metadata and resource load keep climbing | Normalize keys, change the model, measure |
| "`dynamic_templates` prevents generating too many fields" | Templates control **types**, not the number of **names** | Bound key names and use `flattened` where appropriate |
| "`dynamic: false` strips unknown fields from the document" | Values can still remain inside `_source` | Understand the distinction between `_source` and index |
| "`dynamic: runtime` has zero cluster-state impact" | Runtime mappings still create field definitions and query costs | Measure field count and real query latency |
| "An array with 10,000 values equals 10,000 fields" | Multiple values in one field are still one mapped field | Distinguish cardinality, document count, and field count |
| "`flattened` automatically treats numbers and dates as typed fields" | Leaf values carry keyword semantics | Separate explicitly typed fields for numeric/date ranges/aggs |
| "If a field is in `_source`, it is searchable" | `_source` stores raw JSON; search needs mapped/indexed or runtime fields | Check `_mapping`, field caps, and queries |
| "A new template immediately converts old mappings" | Applies only when a new dynamic field is discovered | Reindex into a new schema/version |
| "Setting the limit high enough stops all errors" | Can trigger other limits or overload nodes | Keep sensible limits and split workloads |

## 12. Self-Check and Exercises

1. One service collects 1 million documents with fixed fields `event_id`, `user_id`, and `status`. Another collects 10,000 documents where each document generates 20 `header_<random>` keys. Which system has a higher risk of mapping explosion, and why?
2. When should `dynamic: strict` sit at the root while `dynamic: false` sits on an object? Give an example of what goes wrong if you swap them.
3. An index configured with `index.mapping.total_fields.limit: 200` hits the ceiling. Why might raising it to 20,000 make things worse? Propose three measurements before changing the limit.
4. A map contains 500,000 distinct keys, yet queries only do exact lookups on a few keys. Would you pick `object`, `nested`, `flattened`, or a separate index? State both pros and cons.
5. A dynamic template `path_match: "labels.*"` forces strings to `keyword`. If every request generates a new key inside `labels`, can mapping explosion still happen?
6. Two dynamic templates match `order_id`: a general rule for all `string`s and a specific rule for `*_id`. How does the ordering of those two templates affect the outcome?
7. In the lab, why does `metrics.views` support numeric ranges whereas `attrs.features.wireless` uses keyword matching? Why should `attrs.price` be split into a dedicated numeric field if `sum` is required?
8. Try sending `unexpected_flag` at the root of `products-modeling-lab`. Predict the error type and explain why `raw_debug.any_random_key` succeeds without adding a mapped field.
9. If `ignore_dynamic_beyond_limit` is enabled, how does that change write success rates, search result completeness, and `_ignored` monitoring?
10. Design a migration plan from an index with 15,000 bloated fields to a clean index holding only queryable fields. Cover concurrent changes during reindex, quality validation, and alias cutover.

## 13. Takeaway

**Mapping explosion is primarily a problem of unbounded field names and mapping metadata**, not merely having many documents or high value cardinality. **`index.mapping.total_fields.limit`** halts runaway growth, but only fixing the key-generating source resolves the root cause.

For core data with clear schemas, prefer **explicit mappings** and `dynamic: strict`; for diagnostic-only payloads, consider `dynamic: false`; for open-ended key maps needing keyword filtering, consider **`flattened`**; and for new fields following clear naming rules with **bounded counts**, use **dynamic templates** to assign proper types. Always inspect actual mappings, indexing/search latency, and ignored fields before shipping a design to production.

### References

- [Elastic Docs – Mapping explosion](https://www.elastic.co/docs/troubleshoot/elasticsearch/mapping-explosion)
- [Elastic Docs – Mapping limit settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/mapping-limit)
- [Elastic Docs – Dynamic field mapping](https://www.elastic.co/docs/manage-data/data-store/mapping/dynamic-field-mapping)
- [Elastic Docs – Dynamic mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dynamic)
- [Elastic Docs – Dynamic templates](https://www.elastic.co/docs/manage-data/data-store/mapping/dynamic-templates)
- [Elastic Docs – Flattened field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/flattened)
- [Elastic Docs – Reindex documents](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices)
