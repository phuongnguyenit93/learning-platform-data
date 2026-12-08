# Flattened Fields and Controlling Data with Unbounded Keys in Elasticsearch

When indexing events, logs, partner documents, or user-generated metadata, an application may receive JSON objects with constantly changing key names. One event carries `channel` and `region`; another introduces `device.os`, `campaign`, or `experiment`. If Elasticsearch automatically creates a mapping for every key, the field count grows rapidly, causing **mapping explosion**. The **`flattened`** type targets cases with many unpredictable keys where the application mainly needs simple searches and aggregations.

This lesson belongs to the **Document Modeling** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. This material complements document indexing, mappings/analyzers, Query DSL, relevance scoring, aggregations, vector search, query optimization, shard management, security, and Java/Spring Data Elasticsearch integration. The focus is **choosing the right model, enforcing bounds on dynamic keys, and understanding search trade-offs**.

After this lesson, you will be able to:

1. Explain why unpredictable key names bloat mappings and impact the cluster.
2. Distinguish `object`, `flattened`, `nested`, and `dynamic` modes.
3. Create an index with a strict root schema while allowing arbitrary-key metadata inside a `flattened` field.
4. Query by specific key or across all leaf values, count and group metadata, and recognize numeric `range` limitations.
5. Enforce limits on field count, object depth, value length, payload key count, and sensitive data controls.
6. Promote a dynamic attribute to a strongly typed field when advanced range/aggregation/query features are needed.

> **Versions:** Core examples use standard APIs in Elasticsearch 8.19/9.x on self-managed or equivalent environments. Newer capabilities such as typed subfields inside `flattened` may not exist on older versions. Always verify against your server version, corresponding docs, and Elastic Cloud Serverless constraints before deployment.

## 1. The Problem: Mapping Explosion from Unbounded JSON Keys

Suppose an online learning platform ingests events from web, mobile apps, and partners:

```json
{
  "event_id": "e-001",
  "title": "Student opened lesson",
  "attrs": {
    "channel": "web",
    "region": "apac",
    "device": {"os": "Android"},
    "campaign": "november"
  }
}
```

Another client sends:

```json
{
  "event_id": "e-002",
  "title": "Student completed lesson",
  "attrs": {
    "channel": "app",
    "retry_count": 9,
    "experiment": "group-B",
    "partner_ext_238917": "extra"
  }
}
```

With `object` and `dynamic: true`, Elasticsearch adds mappers for `attrs.channel`, `attrs.region`, `attrs.device`, `attrs.device.os`, `attrs.retry_count`, `attrs.experiment`, and so on. A system with clients generating keys from user IDs, UUIDs, sessions, or timestamps can create thousands of new fields.

A mapping is cluster-managed metadata. Every time a field is added, the cluster updates cluster state. Huge field counts increase heap usage, slow metadata updates, degrade searches, and clutter field-discovery UIs.

A **common default limit** for `index.mapping.total_fields.limit` is **1000** per index. This caps **mappers**, not document or value counts: object mappers, leaf field mappers, multi-fields, field aliases, and mapped runtime fields can all count toward it. Multi-level paths like `host.os.name` generate multiple mappers. When an index operation attempts to add a field past the limit, Elasticsearch normally rejects the request with a total-fields limit error unless special settings allow ignoring dynamic fields.

Do not treat bumping the limit to 100,000 as a default fix. Inspect data sources and schema design first.

### 1.1. Two Groups of Fields Requiring Different Strategies

| Data | Examples | Search Requirements | Suitable Mapping |
|---|---|---|---|
| Core business fields with stable names/types | `event_id`, `@timestamp`, `amount_vnd`, `title` | Exact filtering, numeric/date ranges, full-text, aggregations | Explicit `keyword`, `date`, `long`, `text` |
| Extra attributes with unpredictable names | `attrs.channel`, `attrs.device.os`, `attrs.experiment`, `attrs.partner_code` | Key/value lookups, `exists`, keyword grouping | One `flattened` field plus clear input rules |

This is a **hybrid mapping**: keep important fields strongly typed and isolate extensible metadata inside `flattened`. Never cram the entire document into `flattened` merely to avoid schema design.

## 2. Comparing `object`, `flattened`, `nested`, and `dynamic`

| Option | How It Works | Best Suited When | Cautions |
|---|---|---|---|
| **`object` + dynamic mapping** | Creates a subfield mapper per new key | Key set is bounded and each field needs its own type | Risk of mapping explosion if keys are unbounded |
| **`flattened`** | Entire object uses one field mapper; leaf values indexed as keywords | Many unpredictable keys with simple lookup queries | No numeric/date semantics or full-text analysis |
| **`nested`** | Each element of an object array is indexed separately to preserve correlation | Conditions must match **the same element** | Higher index/query cost; dynamic key names still need bounds |
| **`dynamic: false`** | Adds no mappings for new fields; values remain in `_source` on standard indices | Only need to store unmapped metadata without querying keys | Unmapped fields cannot be searched/aggregated via the index |
| **`dynamic: strict`** | Rejects undeclared fields within the strict scope | Root schema is tightly governed | Producers must follow the contract |
| **`dynamic: runtime`** | Newly seen fields become runtime fields where supported | Willing to trade query-time CPU for smaller indices | Runtime fields still create metadata and query overhead |

Terminology note: Elasticsearch also uses the verb *flatten* to describe how regular object arrays lose element boundaries at index time. That differs from the **`flattened` field datatype**. To preserve paired values within object array elements, use `nested`.

## 3. How `flattened` Works and Its Limitations

An object:

```json
{
  "attrs": {
    "channel": "web",
    "device": {"os": "Android"},
    "tags": ["promo", "mobile"],
    "retry_count": 9
  }
}
```

is treated as a single field `attrs` holding multiple leaf values. Keys can be queried via dot notation such as `attrs.channel` and `attrs.device.os` **even though they have no individual mappers**. All leaf values are indexed with **keyword string** semantics: the number `9` is queried as the string `"9"`, not as an arithmetic number.

| Question | How to Query | Meaning |
|---|---|---|
| Does `web` appear under any key? | `term` on `attrs` | Searches across all leaf values |
| Is `channel` equal to `web`? | `term` on `attrs.channel` | Checks one specific key |
| Is `device.os` equal to `Android`? | `term` on `attrs.device.os` | Checks one specific nested path |
| Does `tags` contain `promo` or `pilot`? | `terms` on `attrs.tags` | Keyword comparison across array values |
| Does key `experiment` have an indexed value? | `exists` on `attrs.experiment` | Checks for indexed values |

### 3.1. Which Queries Can Be Used?

Elastic documentation lists core queries such as `term`, `terms`, `terms_set`, `prefix`, `range`, `match`, `multi_match`, `query_string`, `simple_query_string`, and `exists` for `flattened`. Complex queries like `wildcard`, `regexp`, and `fuzzy` on **specific keys** vary by version; test on your target server before relying on them.

**Supporting `match` does not mean full-text analysis is active.** `flattened` values are indexed as keywords—no tokenization, stemming, or highlighting like `text`. If you need Vietnamese content search and word-level relevance scoring, use `text` with a proper analyzer.

**You cannot use wildcards to select arbitrary key names.** For instance, `attrs.dev*` does not expand across all `attrs.device.*` keys. Where supported, wildcards match values, not arbitrary subkey names.

### 3.2. `range` on `flattened` Performs String Comparison

`range` on `flattened` compares values as keywords. Ordering:

```text
Numeric:         2 < 9 < 10
Lexicographical: "10" < "2" < "9"
```

Thus, `attrs.retry_count >= "9"` can **miss `"10"`**. Likewise, `avg`/`sum` cannot treat leaf values like a regular `long` field. Sorting on `flattened` is also lexicographical.

| Need | Should You Use `flattened`? | Better Choice When Needed |
|---|---|---|
| Exact key/value filter, `exists` | Yes | — |
| Keyword-style `terms` aggregation | Yes | Explicit `keyword` field if used heavily |
| Numeric `range`, `avg`, `sum` | Not with numeric semantics | `long`, `double`, `scaled_float` |
| `date_histogram`, date math | Not with temporal semantics | `date` or `date_nanos` |
| Full-text search/highlighting | No | `text` + analyzer |
| Vector similarity | No | `dense_vector` |
| Same-element correlation in object arrays | No | `nested` |

### 3.3. What `flattened` Saves and What It Does Not

`flattened` **reduces the number of mappers in cluster state**; it does not reduce document count or eliminate indexed terms. A key holding 100,000 unique session IDs still has high cardinality. Aggregations with huge buckets, expensive value wildcards, or giant metadata objects still consume heavy resources.

A `flattened` mapping also does not enforce type consistency: a key sent once as a boolean and later as a number or string is still searched as a keyword, leaving type enforcement to ingestion boundaries.

## 4. Designing a Hybrid Mapping: Strict Root Schema, Flexible Metadata

```text
LEARNING EVENT
|
+-- event_id      keyword      identifier
+-- event_type    keyword      filtering, terms aggregation
+-- @timestamp    date         ranges, date histogram
+-- title         text         full-text search
+-- amount_vnd    long         numeric ranges, sum
|
+-- attrs         flattened    client/partner-supplied keys
    +-- channel:       "web"
    +-- region:        "apac"
    +-- device.os:     "Android"
    +-- retry_count:   "2"     (keyword semantics)
    +-- tags:          ["promo", "mobile"]
```

Keeping `dynamic: strict` at the root catches typos like `amout_vnd` instead of `amount_vnd`. Because `attrs` is declared `flattened`, it accepts new child keys without forcing the root to pre-declare every subkey.

### 4.1. Boundaries in the Data Contract

- **Root:** fixed field names and types; backs search SLAs and reporting.
- **`attrs`:** secondary key/value map governed by whitelist/prefix rules, size, depth, cardinality, and access policies.
- **Secrets and PII:** never let tokens, passwords, API keys, or personal data slip into metadata automatically. `flattened` is a storage/search type, **not a security boundary**.
- **Numbers/dates:** if frequently range-filtered or aggregated numerically, promote them to strongly typed fields.
- **Arrays of objects:** if conditions must match on the same element, extract to `nested`.

## 5. Lab: Creating an Index with `flattened` and `dynamic: strict`

Commands are written for **Kibana Dev Tools → Console** on a self-managed/hosted lab environment with index creation, write, and read permissions. Never run on production data.

### 5.1. Create the Index

```http
PUT /modeling_flattened_lab
{
  "settings": {
    "index.mapping.total_fields.limit": 100
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "event_id": {"type": "keyword"},
      "event_type": {"type": "keyword"},
      "@timestamp": {"type": "date"},
      "title": {"type": "text"},
      "amount_vnd": {"type": "long"},
      "attrs": {
        "type": "flattened",
        "depth_limit": 6,
        "ignore_above": 256
      }
    }
  }
}
```

| Setting | Meaning | Its Limitation |
|---|---|---|
| `dynamic: strict` | Blocks arbitrary root fields | Child keys inside `flattened` are still allowed |
| `index.mapping.total_fields.limit: 100` | Caps total mappers in the index | **Does not cap the number of keys inside a `flattened` field** |
| `attrs.depth_limit: 6` | Caps object nesting depth inside metadata | `flattened` defaults to 20; exceeding the limit is rejected |
| `attrs.ignore_above: 256` | Skips indexing overly long leaf values | Applies per **leaf value**, not whole object; raw value may remain in `_source` |
| `attrs.doc_values` (default `true`) | Enables sorting/aggregations/scripting | Consider storage and query patterns |

The limit of 100 is illustrative. It does not protect against a single payload carrying thousands of keys inside a `flattened` field.

### 5.2. Index Three Documents with Different Keys

```http
PUT /modeling_flattened_lab/_doc/1?refresh=wait_for
{
  "event_id": "e-001",
  "event_type": "payment",
  "@timestamp": "2026-11-29T01:00:00Z",
  "title": "Tuition payment succeeded",
  "amount_vnd": 120000,
  "attrs": {
    "channel": "web",
    "region": "apac",
    "device": {"os": "Android"},
    "retry_count": 2,
    "latency_ms": 12,
    "tags": ["promo", "mobile"]
  }
}

PUT /modeling_flattened_lab/_doc/2?refresh=wait_for
{
  "event_id": "e-002",
  "event_type": "payment",
  "@timestamp": "2026-11-29T01:05:00Z",
  "title": "Tuition payment processing",
  "amount_vnd": 200000,
  "attrs": {
    "channel": "app",
    "region": "apac",
    "retry_count": 9,
    "latency_ms": 100,
    "experiment": "group-B",
    "tags": ["returning"]
  }
}

PUT /modeling_flattened_lab/_doc/3?refresh=wait_for
{
  "event_id": "e-003",
  "event_type": "search",
  "@timestamp": "2026-11-29T01:10:00Z",
  "title": "Course catalog lookup",
  "amount_vnd": 0,
  "attrs": {
    "channel": "web",
    "region": "eu",
    "retry_count": 10,
    "latency_ms": 7,
    "pilot_feature": "enabled",
    "tags": ["pilot"]
  }
}
```

Inspect the mapping and one document:

```http
GET /modeling_flattened_lab/_mapping
GET /modeling_flattened_lab/_doc/1
```

`_mapping` shows a single `flattened` mapping for `attrs`, with **no** separate field mappers generated for `attrs.device.os`, `attrs.experiment`, or `attrs.pilot_feature`. Default `_source` preserves the submitted JSON metadata structure. If **synthetic `_source`** is enabled, the returned representation may differ, as discussed later.

### 5.3. Exact Key Queries

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "term": {
      "attrs.channel": "web"
    }
  },
  "_source": ["event_id", "attrs"]
}
```

**Expected:** `e-001` and `e-003`. Multi-level key query:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "term": {
      "attrs.device.os": "Android"
    }
  }
}
```

**Expected:** `e-001`. Array keyword query:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "terms": {
      "attrs.tags": ["promo", "pilot"]
    }
  }
}
```

**Expected:** `e-001` and `e-003`.

### 5.4. Querying the `flattened` Root

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "term": {
      "attrs": "Android"
    }
  }
}
```

**Expected:** `e-001` because `Android` appears as a leaf value. Root queries work when searching for an identifier or value regardless of key name, though they can match semantically unrelated keys sharing the same value.

### 5.5. Checking Key Existence

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "exists": {
      "field": "attrs.experiment"
    }
  }
}
```

**Expected:** `e-002`. `exists` checks for **indexed values**: `null`, empty arrays, or values skipped by `ignore_above` will not register as existing even when the key appears in `_source`.

### 5.6. Grouping by a Key Inside Metadata

```http
GET /modeling_flattened_lab/_search
{
  "size": 0,
  "aggs": {
    "by_region": {
      "terms": {
        "field": "attrs.region",
        "size": 10
      }
    }
  }
}
```

**Expected:** bucket `apac` with `doc_count = 2`, bucket `eu` with `doc_count = 1`. This is a **keyword `terms` aggregation**, not evidence that `flattened` supports numeric aggregations or date histograms.

### 5.7. Comparing Wrong vs. Right Range Queries

Suppose you want events with `retry_count >= 9`. The query below is **deliberately wrong** semantically because it performs string comparison:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "range": {
      "attrs.retry_count": {
        "gte": "9"
      }
    }
  }
}
```

Lexicographically, `"10"` is smaller than `"9"`. Hence `e-003` with `retry_count` 10 will be **omitted**. Never use this for numeric thresholds.

In this index, `amount_vnd` is `long`, enabling true numeric ranges:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "range": {
      "amount_vnd": {
        "gte": 100000
      }
    }
  }
}
```

**Expected:** `e-001` and `e-002`. When `retry_count` needs numeric ranges, design a separate typed field or use typed subfields if supported by your server version.

## 6. When You Must Use `nested`: Preserving Correlation Between Elements

Consider a document with multiple seller offers:

```json
{
  "offers": [
    {"seller": "alice", "price": 100},
    {"seller": "bob", "price": 999}
  ]
}
```

Business needs to find **an offer from Alice priced at 900 or higher**. The correct answer is **none**: Alice sells at 100, Bob sells at 999. When an object array is flattened, `seller=alice` and `price>=900` can match **two different elements**, producing a false positive. `flattened` likewise provides no `nested`-style same-element correlation across attributes.

You need a `nested` mapping and a `nested` query:

```http
PUT /offers_nested_lab
{
  "mappings": {
    "properties": {
      "offers": {
        "type": "nested",
        "properties": {
          "seller": {"type": "keyword"},
          "price": {"type": "long"}
        }
      }
    }
  }
}

PUT /offers_nested_lab/_doc/1?refresh=wait_for
{
  "offers": [
    {"seller": "alice", "price": 100},
    {"seller": "bob", "price": 999}
  ]
}

GET /offers_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "must": [
            {"term": {"offers.seller": "alice"}},
            {"range": {"offers.price": {"gte": 900}}}
          ]
        }
      }
    }
  }
}
```

**Expected:** zero hits. Changing `seller` to `bob` matches because both conditions hold on the same element.

| Problem | Suitable Type |
|---|---|
| Metadata object with many key names needing key/value lookups | `flattened` |
| Flexible key/value pairs without cross-field correlation per element | `flattened` is usually simpler than creating nested docs per pair |
| Array of objects where conditions must belong to **the same element** | `nested` |
| Prices requiring numeric comparisons paired with specific sellers | `nested` with `price: long` and `seller: keyword` |
| Large text needing tokenization and relevance scoring | `text` with analyzer |

`nested` consumes extra indexing and query resources. Do not convert all key/value metadata into `nested` merely to reduce field mappers; choose `nested` when **element-level correlation** is a business requirement.

## 7. Limits to Enforce Beyond Field Mappings

`flattened` cuts down **mapped fields**, but does not automatically cap attribute counts, data volume, metric resolution, or how producers name keys. Real protection requires both application boundaries and Elasticsearch settings.

### 7.1. Producer or Ingest Pipeline Checks

1. **Naming and namespaces:** restrict keys or prefixes by contract, such as `client.*` or `partner.*`; cap key name lengths and disallow problematic characters.
2. **Attribute count:** enforce a max number of key/value pairs per document (per product requirements), rather than mistaking `total_fields.limit` for a per-document `flattened` key limit.
3. **Depth and size:** bound object nesting depth, leaf value length, array element count, JSON size, and request byte size.
4. **Data types:** enforce at the source that `retry_count` is a non-negative integer; promote critical values to typed fields.
5. **Key normalization:** unify `Region`, `region`, and `REGION` at the producer to avoid fragmented query paths.
6. **Ban unintended secrets/PII:** tokens, passwords, access keys, health records, ID numbers, and internal metadata must never land in indices just because `attrs` is flexible.
7. **Cardinality:** never embed session IDs, UUIDs, or timestamps inside **key names**; store them under fixed key names as changing values with a suitable retention strategy.

Example of **what not to do**:

```json
{
  "attrs": {
    "session_8f4cc612": "active",
    "session_4a10e1bd": "active",
    "session_24b7a5de": "active"
  }
}
```

Replace with:

```json
{
  "attrs": {
    "session_id": "8f4cc612",
    "session_status": "active"
  }
}
```

The second structure allows querying a stable field path and tracking **value** cardinality. If session IDs are huge and never aggregated, consider disabling indexing or storing them separately with an appropriate policy.

### 7.2. Elasticsearch Mechanisms and Their Boundaries

| Mechanism | What It Protects | What It Does Not Solve |
|---|---|---|
| `index.mapping.total_fields.limit` | Mapper count per index; often defaults to 1000 | Number of keys inside a `flattened` field, or document size |
| `dynamic: strict` | Rejects unknown fields on root/object | Contents inside an already-declared `flattened` area |
| `dynamic: false` | Prevents new mappers for unmapped fields | Unmapped fields cannot be searched via the index |
| `index.mapping.total_fields.ignore_dynamic_beyond_limit` | Skips dynamic fields beyond the cap instead of failing | Ignored values become unsearchable; not a schema design fix |
| `flattened.depth_limit` | Nesting depth inside a `flattened` field | Number of sibling leaf keys at the same level |
| `flattened.ignore_above` | Skips indexing leaf values exceeding the threshold | Total JSON size; secrets may still be stored in `_source` |
| `flattened.doc_values` | Enables sorting, aggregations, scripting when enabled | Does not turn keywords into numeric types |
| `flattened.eager_global_ordinals` | Can optimize frequent `terms` aggregations | Increases refresh cost and memory; benchmark benefit |

**Dynamic modes:** `true` enables standard dynamic field mapping; `false` retains unknown fields in `_source` (on indices not using special storage modes) without indexing them; `strict` rejects them; `runtime` creates runtime fields where supported. Runtime fields still count against mapped field limits and incur query-time compute.

On many standard indices, `index.mapping.total_fields.ignore_dynamic_beyond_limit` defaults to `false`. When set to `true`, skipped field names are recorded in `_ignored`; their data is not indexed as new mappers. Some index modes like `logsdb` have different defaults. Always check your cluster's docs and settings.

### 7.3. Dynamic Templates, Subobjects, and Other Tools

**Dynamic templates** use `match`, `path_match`, and `match_mapping_type` to force certain dynamic fields into `keyword` or `long`. However, every distinct field name mapped still receives its own mapper; dynamic templates do not collapse thousands of keys into one field.

**`subobjects: false`** (on supported versions) reduces intermediate object mappers when keys contain dots, yet leaf fields still exist separately. It is not equivalent to `flattened`.

**Raising field limits** is a capacity-planning knob for large managed schemas, not a cure for unbounded key generation. Once mapping explosion has occurred, plan a new index with corrected mappings and reindex; you cannot simply delete added mappers to shrink an existing index's mapping.

## 8. Retrieving Data and `_source` Caveats

To return specific concrete key paths:

```http
GET /modeling_flattened_lab/_search
{
  "query": {
    "term": {
      "event_id": "e-001"
    }
  },
  "_source": false,
  "fields": [
    "attrs.channel",
    "attrs.device.os"
  ]
}
```

Per documentation, `fields` supports **concrete subfield paths** of `flattened`. Do not assume wildcard field paths always expand every dynamic key. When rendering full metadata on a detail page, you can fetch `_source.attrs` and render under a UI contract validating names, types, and lengths.

**Default `_source`** generally preserves the input JSON structure (depending on mapping/source configuration). With **synthetic `_source`**, Elasticsearch reconstructs objects in a different shape: sorting, deduplicating leaf arrays, or altering arrays of objects. Newer versions offer `preserve_leaf_arrays` to adjust certain array-preservation behaviors. If exact order or duplicates matter for business or audit purposes, verify your mode and run round-trip read/write tests.

Some Kibana views or field stats tools may not list every dynamic subkey inside `flattened` conveniently. Working search APIs do not mean every subkey automatically shows up as an individual field in data views. For critical dashboards, prefer explicitly typed fields.

### 8.1. ES|QL and `FIELD_EXTRACT`

In supported Elasticsearch versions, ES|QL can read a `flattened` field as a column and extract a subpath with `FIELD_EXTRACT`:

```esql
FROM modeling_flattened_lab
| EVAL channel = FIELD_EXTRACT(attrs, "channel")
| KEEP event_id, channel
```

The extracted value has type `keyword`; cast explicitly if numeric behavior is needed. This is **ES|QL syntax**, not JSON Query DSL inside `_search`, and `FIELD_EXTRACT` availability depends on server version. In Kibana Console, execute it inside the appropriate ES|QL context.

## 9. When a Dynamic Key Becomes a Core Business Field

Suppose `attrs.latency_ms` starts purely for debugging. A quarter later, operations needs alerts when latency exceeds 500 ms, `avg` and p95 calculations, time-range filtering, and scheduled dashboards. Now `latency_ms` needs **numeric semantics** and should not live solely inside `flattened`.

Migration workflow:

1. Define standard type and unit—e.g., `latency_ms: long`, non-negative, nullable or required.
2. Emit the numeric field in producers or ingest pipelines; keep `attrs.latency_ms` temporarily during transition if needed for debugging.
3. Add the typed mapping in a new index or add a **new field name** to the existing mapping if permitted; never expect to mutate an existing `flattened` field's type in place.
4. Reindex/update historical data if dashboards require history; handle unparseable values and missing records.
5. Compare filters, aggregations, ordering, and p95/p99 queries in staging; update Java/Spring Data code to the typed field.
6. If using a new index, sync concurrent writes prior to cutover and swap aliases atomically after verification.

Next-generation mapping example:

```http
PUT /modeling_flattened_v2_lab
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "event_id": {"type": "keyword"},
      "event_type": {"type": "keyword"},
      "@timestamp": {"type": "date"},
      "title": {"type": "text"},
      "amount_vnd": {"type": "long"},
      "latency_ms": {"type": "long"},
      "attrs": {"type": "flattened"}
    }
  }
}
```

**Creating a new index does not automatically promote `attrs.latency_ms` into `latency_ms`.** You need transform logic in the producer, an ingest pipeline, or a tested `_reindex` script. `_reindex` does not copy all source mappings/settings, and an atomic alias swap does not catch concurrent writes made to the source during reindex.

### 9.1. Typed Subfields in Newer Versions

Current Elasticsearch documentation describes declaring **`properties` inside `flattened`** to map known keys as `long`, `ip`, `date`, or other leaf types while remaining keys stay keywords. Typed keys are indexed as separate fields and excluded from the base flattened representation. This feature may **not exist in 8.19 or earlier versions**, so our foundational lab uses a typed root field for broad compatibility.

Where typed subfields are supported, they still count toward mapped field limits and cannot contain nested/object/flattened subfields. Version-specific options like `passthrough` also exist. Do not assume an arbitrary 8.x cluster accepts this mapping without checking its version.

## 10. Java, Spring Data, and API Governance

From Java/Spring Boot, payloads can combine typed fields with a `Map<String, Object>` for `attrs`:

```java
import java.time.Instant;
import java.util.Map;

public record LearningEvent(
    String eventId,
    String eventType,
    Instant timestamp,
    String title,
    long amountVnd,
    Map<String, Object> attrs
) {}
```

This is an **illustrative** domain model, not a complete entity with annotations/serializers for `@timestamp`. For real serialization, map field names explicitly—especially with Jackson, the Elasticsearch Java API Client, or Spring Data Elasticsearch.

Recommendations:

- Create Elasticsearch mappings **explicitly** or via migration-managed index templates. Never assume Spring Data maps every `Map<String, Object>` to `flattened` as intended.
- Validate key counts, nesting depth, payload size, and metadata types at the API gateway/service before hitting the cluster.
- Grant search accounts `read`-only permissions on needed indices/aliases; separate write pipelines and admin privileges. Never log or commit API keys.
- Separate search code targeting typed fields (`event_type`, `amount_vnd`, `@timestamp`, `title`) from metadata filters like `attrs.channel`.
- Test serialization and round-trip behavior against the **exact target Elasticsearch server version**, as Spring Boot/Spring Data/Java clients maintain strict compatibility matrices.

### 10.1. Performance Metrics to Watch

Even with fewer mappers, a `flattened` field holding vast numbers of unique values creates term dictionary, disk, refresh, and aggregation costs. Monitor:

| Metric | Question |
|---|---|
| Mapped field count | Are unexpected root fields being created? |
| `_ignored` and indexing errors | Are values skipped due to limits or documents rejected? |
| `_source` size and keys per document | Do payloads carry bloated metadata or huge leaf arrays? |
| Search p95/p99 and `took` | Are wildcard queries or metadata aggregations slowing down? |
| Heap/GC, CPU, disk, merges/refreshes | Does metadata generate excessive terms and I/O? |
| Aggregation cardinality | Do keys like `session_id` or `request_id` have millions of distinct values? |
| Schema hygiene | Does a key alternate between numbers and strings or inconsistent casing? |

## 11. Troubleshooting Guide

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Limit of total fields ... exceeded` | Another object generated too many mappers | Inspect `_mapping` and logs; normalize schema, move dynamic metadata to `flattened` in a new index |
| `strict_dynamic_mapping_exception` | Producer sent an unknown root field under `dynamic: strict` | Fix typo/contract, or move valid metadata inside `attrs` |
| `exists` misses a key even though `_source` has it | Value is `null`, empty array, exceeded `ignore_above`, or unindexed | Check raw JSON, mapping, and `_ignored` if applicable |
| `range` on `attrs.retry_count` returns wrong ordering | String comparison rather than numeric | Promote to `long` and check data |
| `match` on `attrs.description` lacks full-text behavior | `flattened` has no `text` analyzer | Use a `text` field + analyzer |
| `nested` query on `attrs` is rejected | `attrs` is not mapped as `nested` | Use `nested` if element-level correlation is needed |
| `_mapping` does not list `attrs.channel` | Key lives inside one `flattened` mapper | Query using dot notation; do not expect a separate mapper |
| Dashboards fail to list dynamic keys | UI/tooling limitations per version | Use API/ES\|QL or typed fields for dashboards |
| Numeric aggregation on `attrs.latency_ms` fails | Leaf values are keywords | Use an explicit numeric field or supported typed subfield |
| `flattened.properties` rejected | Server version lacks typed subfields | Use typed root fields alongside basic `flattened` |
| Arrays in synthetic `_source` reorder or deduplicate | Elasticsearch reconstructed `_source` | Check config and `preserve_leaf_arrays` for your server version |

### 11.1. Useful Inspection APIs

```http
GET /modeling_flattened_lab/_mapping
GET /modeling_flattened_lab/_settings/index.mapping.total_fields.limit
GET /modeling_flattened_lab/_stats

GET /modeling_flattened_lab/_search
{
  "query": {
    "exists": {
      "field": "_ignored"
    }
  }
}
```

`_ignored` records field names skipped during indexing due to rules such as `ignore_above` or dynamic fields skipped beyond limits when enabled. **Not every failure leaves a queryable document**: a document rejected by `dynamic: strict` never enters `_search`.

## 12. Self-Check Questions

**Question 1.** Why can 1,000 dynamic keys inside `attrs` require only a single `flattened` mapper?  
*Answer:* Because the `flattened` datatype stores the whole object under one field mapping rather than mapping each key individually.

**Question 2.** Does `index.mapping.total_fields.limit = 1000` cap a single document to at most 1,000 keys inside `attrs`?  
*Answer:* No. It limits the number of **mapped fields** in the index, not the number of keys inside a `flattened` JSON object.

**Question 3.** Why does `dynamic: strict` at the root still permit `attrs.some_new_key`?  
*Answer:* `attrs` is already mapped as `flattened`, and its child keys are handled by that datatype.

**Question 4.** When do you query `attrs` vs. `attrs.channel`?  
*Answer:* Querying the root searches for a value under any key; dot path restricts matching to `channel`.

**Question 5.** Why can `range gte "9"` on `attrs.retry_count` miss the value `10`?  
*Answer:* Lexicographical comparison of keyword strings orders `"10" < "9"`.

**Question 6.** A document has `offers=[{seller:alice,price:100},{seller:bob,price:999}]`. To require `seller` and `price` on the same element, which type is needed?  
*Answer:* `nested` and a `nested` query.

**Question 7.** Can `attrs.description` fully replace `title: text` for Vietnamese search?  
*Answer:* No. `flattened` indexes keyword values without full-text analyzers like `text`.

**Question 8.** Why is `ignore_above: 256` not a way to purge long secrets from data?  
*Answer:* The value may be skipped from the index yet still remain stored in `_source` and snapshots.

**Question 9.** When `latency_ms` becomes a metric requiring averages and p95, what should you do?  
*Answer:* Move it to a strongly typed numeric field, migrate/transform source and historical data, and update queries; typed subfields are another option if supported by your version.

## 13. Official References

1. [Flattened field type — semantics, queries, limits, and parameters](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/flattened).
2. [Flattened in Elasticsearch 8.19 — feature reference for older versions](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/flattened.html).
3. [Mapping explosion — causes, symptoms, and solutions](https://www.elastic.co/docs/troubleshoot/elasticsearch/mapping-explosion).
4. [Mapping limit settings — total_fields and ignored fields](https://www.elastic.co/docs/reference/elasticsearch/index-settings/mapping-limit).
5. [Dynamic mapping — true, false, strict, runtime](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dynamic).
6. [Dynamic templates — controlling new fields](https://www.elastic.co/docs/manage-data/data-store/mapping/dynamic-templates).
7. [Nested field type — correlation across elements](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested).
8. [Arrays in Elasticsearch — object arrays and nested](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/array).
9. [Exists query — indexed value conditions](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query).
10. [ES|QL and flattened fields — FIELD_EXTRACT](https://www.elastic.co/docs/reference/query-languages/esql/esql-flattened-fields).
11. [Terms aggregation — buckets and cardinality](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation).
12. [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) and [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Documentation on current reference pages may describe features newer than the Elasticsearch version you run. Specifically check `flattened.properties`, `passthrough`, `preserve_leaf_arrays`, and `FIELD_EXTRACT` against your **actual server version**, and verify APIs in staging.

## 14. Clean Up Lab Data

Run the following commands only in a learning environment you control when you no longer need the data:

```http
DELETE /modeling_flattened_lab
DELETE /modeling_flattened_v2_lab
DELETE /offers_nested_lab
```

These commands delete each index and all its documents. Never apply them to production data or shared indices.
