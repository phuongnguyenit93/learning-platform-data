# `boolean`, `ip`, `binary`, and Specialized Field Types

When ingesting JSON documents into Elasticsearch, **mapping** determines how each field will be analyzed, indexed, stored, and queried. Choosing the right data type directly impacts Query DSL accuracy, storage cost, search speed, aggregation capabilities, and even relevance scoring quality. Not every value that looks like a JSON string should be mapped as `text` or `keyword`.

This lesson belongs to the **Basic Mappings** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The focus is on three core types—**`boolean`**, **`ip`**, and **`binary`**—followed by specialized types for logs, flexible data, software versions, search suggestions, locations, ranking, and vectors. Hands-on examples use the REST API so they can be re-applied with the Elasticsearch Java API Client or Spring Data Elasticsearch.

## 1. Choosing Field Types From Query Needs

A JSON value can be represented by multiple mapping types, each serving different purposes:

| Data Value | Suitable Type | Required Conditions and Capabilities |
| --- | --- | --- |
| `true`/`false`: blocked, in stock | `boolean` | Exact filtering, counting by status |
| `192.0.2.10`, `2001:db8::7` | `ip` | IPv4/IPv6 matching, CIDR network lookup |
| Signature byte sequence, payload sample | `binary` | Store Base64 data, no full-text search needed |
| `"production"` identical across the entire index | `constant_keyword` | Fixed shared value for every document |
| Long log strings with unpredictable structure | `wildcard` | Character pattern search in machine-generated data |
| JSON map with many changing keys | `flattened` | Avoid excessive mapping field count growth |
| Version `"2.10.0"` | `version` | Compare by version order instead of string order |
| Ranking signal score | `rank_feature` | Influence `_score` using dedicated queries |
| Latitude/longitude coordinates | `geo_point` | Distance filtering, location queries |
| Text embeddings | `dense_vector` | Vector similarity search |

**Principle:** identify the operations to support upfront: `term`, `range`, CIDR filtering, `match`, sorting, aggregations, vector queries, or just reading `_source` back. A type that works well for storing data is not necessarily suitable for filtering, searching, or computation.

### 1.1. Three Commonly Confused Properties

- **`index`**: whether to build structures for querying. Disabling `index` usually reduces searchability/speed; some types support slower queries via `doc_values` even with `index: false`.
- **`doc_values`**: stores data in columnar form to serve sorting, aggregations, or scripts when supported by the field type. Enabled by default for many structured types such as `boolean` and `ip`.
- **`store`**: separately stores a field's value for retrieval via `stored_fields`; distinct from the field existing in **`_source`**, which Elasticsearch generally retains by default configuration.

Choose mappings based on actual operations rather than arbitrarily toggling options to save disk space. Once data is indexed, changing the type of an existing field usually requires creating a new index and **reindexing**.

## 2. The `boolean` Type: True/False States

The **`boolean`** type represents flags with two logical values—for example `blocked`, `published`, `in_stock`, `is_active`.

~~~json
{
  "mappings": {
    "properties": {
      "blocked": {
        "type": "boolean"
      }
    }
  }
}
~~~

Document:

~~~json
{
  "blocked": true
}
~~~

Elasticsearch has rules that accept certain string forms for boolean fields, but **applications should consistently send JSON booleans `true`/`false`**. Do not store arbitrary values like `"yes"`, `"no"`, or `"0"` in the same field and rely on implicit coercion.

### 2.1. Querying Booleans

To filter blocked events, use `term` in a `filter` context:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "blocked": true } }
      ]
    }
  }
}
~~~

Boolean fields can also be used in **terms aggregations** to count documents by status. For filters, whether a document matches or not is what matters; `_score` is not the goal.

### 2.2. `false` Differs From Missing and `null`

Three input states are often conflated:

| Source Data | Meaning | Does a `term` Query With `false` Match? |
| --- | --- | --- |
| `"blocked": false` | Explicit false value | Yes |
| `"blocked": null` | Null value, treated by default as having no indexed value | No |
| Missing `blocked` key | Field absent | No |

By default, `null` is not `false`. Depending on the field type, **`null_value`** can be configured to substitute for *explicit null* at index time, but it **does not automatically supply values for documents missing the field entirely**. When business logic needs to distinguish "unknown" from false, store and query using an explicit three-state model rather than coercing everything to false.

For example, `exists` finds documents with an indexed value in that field:

~~~json
{
  "query": {
    "exists": {
      "field": "blocked"
    }
  }
}
~~~

A `boolean` field fits status filters or aggregations. For multi-label status codes (`"pending"`, `"approved"`, `"rejected"`), use **`keyword`** or an application-layer enum model instead of forcing booleans.

## 3. The `ip` Type: IPv4 and IPv6 Addresses

The **`ip`** field lets Elasticsearch understand values as IPv4 or IPv6 network addresses. This is useful for access logs, security logs, client addresses, server addresses, or network analytics data.

~~~json
{
  "mappings": {
    "properties": {
      "client_ip": {
        "type": "ip"
      }
    }
  }
}
~~~

Examples of valid values:

~~~json
{
  "client_ip": "192.0.2.10"
}
~~~

or:

~~~json
{
  "client_ip": "2001:db8::7"
}
~~~

The two example ranges `192.0.2.0/24` and `2001:db8::/32` are reserved for documentation, not real deployment addresses.

### 3.1. `term` Queries With Addresses or CIDR Blocks

Find an exact address:

~~~json
{
  "query": {
    "term": {
      "client_ip": "192.0.2.10"
    }
  }
}
~~~

Find all IPs within a CIDR network:

~~~json
{
  "query": {
    "term": {
      "client_ip": "192.0.2.0/24"
    }
  }
}
~~~

This condition matches documents whose `client_ip` lies within the range represented by the CIDR block. Similarly, querying `"2001:db8::/32"` applies to IPv6. This is a major advantage over storing IPs solely as `text` and matching strings.

### 3.2. `ip` and `ip_range` Are Not the Same

- **`ip`** stores **one address** per field value, e.g. `"192.0.2.10"`.
- **`ip_range`** represents **a range of addresses** (such as an allowed network), for use with appropriate range queries.

If the problem is "which machine did the event come from," `ip` is usually appropriate. If a document represents "a firewall rule applying to an address block," consider `ip_range`. Querying an `ip` field with a CIDR expression **does not turn that field's stored value into an IP range**.

### 3.3. Handling Invalid IP Data

Elasticsearch can **reject a document** if an `ip` value is malformed. For some field types, `ignore_malformed: true` skips invalid values during indexing; this keeps the pipeline moving but can leave data unsearchable without operators noticing.

Normalize and validate IPs before indexing, monitor ignored fields, and decide how to handle invalid addresses at the ingest pipeline or application layer. Distinguish IPv4/IPv6, private/public addresses, and strings with ports like `"192.0.2.10:443"`: an IP string with a port appended is not a valid `ip` value.

## 4. The `binary` Type: Storing Bytes as Base64

JSON has no native byte array data type. Elasticsearch provides the **`binary`** type to accept a **Base64 string** representing binary data.

~~~json
{
  "mappings": {
    "properties": {
      "payload_sample": {
        "type": "binary"
      }
    }
  }
}
~~~

For example, `"T0s="` is the Base64 encoding of the byte sequence containing ASCII `OK`:

~~~json
{
  "payload_sample": "T0s="
}
~~~

**Important limitations:**

- `binary` fields are **not searchable**; you cannot use `match` or `term` to search byte contents the way you do with `text`/`keyword`.
- Defaults are `store: false` and `doc_values: false`. `store: false` **does not mean** the value is removed from `_source`; with default `_source` settings, the document can still return the original Base64 string.
- Base64 strings passed into the field must not contain embedded newline characters.
- Base64 is an **encoding**, not security encryption or compression. Do not use it to hide sensitive information.

In many systems, images, files, or large binary payloads should reside in **object storage** or a dedicated document store; Elasticsearch stores metadata, checksums, object keys, or protected URLs for search. This keeps `_source` size, bandwidth, and index/snapshot costs under control.

### 4.1. Distinguishing `binary`, `keyword`, and `text`

| Data Needed | Sensible Choice | Expected Query |
| --- | --- | --- |
| Raw bytes to retain, no content search needed | `binary` | Retrieve via `_source` if stored |
| SHA-256 hash represented as hex string | `keyword` | `term` exact hash match |
| Text content needing word search | `text` | `match`, analyzers, relevance |
| File path/URL needing character or pattern match | `keyword` or `wildcard` depending on workload | `term`, `wildcard`, `regexp` |

If you need to look up a payload by checksum, index the **checksum separately as `keyword`** rather than expecting Elasticsearch to decode `binary` and build an inverted index over bytes.

## 5. Hands-On Combining `boolean`, `ip`, `binary`, and Specialized Types

Build a small security log index with the following fields:

- `blocked`: access-blocked flag.
- `client_ip`: client IP address.
- `payload_sample`: a short byte sample from the message.
- `attributes`: flexible metadata for agent, environment, and components.
- `service_version`: service version.
- `environment`: shared value `lab` across the entire index.
- `message_pattern`: machine-generated string that may need pattern queries.
- `risk_rank`: signal boosting result priority.

### Step 1. Create Explicit Mapping

~~~http
PUT /security-events-lab
{
  "mappings": {
    "properties": {
      "event_time":       { "type": "date" },
      "message":          { "type": "text" },
      "blocked":          { "type": "boolean" },
      "client_ip":        { "type": "ip" },
      "payload_sample":   { "type": "binary" },
      "attributes":       { "type": "flattened" },
      "service_version":  { "type": "version" },
      "environment":      { "type": "constant_keyword", "value": "lab" },
      "message_pattern":  { "type": "wildcard" },
      "risk_rank":        { "type": "rank_feature" }
    }
  }
}
~~~

Creating this mapping prevents fields from being misinferred when the first document contains `null`, an unusual string, or incomplete metadata. For instance, `risk_rank` is a positive number used solely for ranking; if you need to compute averages or sort directly by score, keep a separate standard numeric field.

### Step 2. Index Two Documents

~~~http
PUT /security-events-lab/_doc/e-1?refresh=wait_for
{
  "event_time": "2026-11-29T10:00:00Z",
  "message": "Yêu cầu đăng nhập bị chặn",
  "blocked": true,
  "client_ip": "192.0.2.10",
  "payload_sample": "T0s=",
  "attributes": {
    "service": "gateway",
    "zone": "zone-a",
    "attempts": 12
  },
  "service_version": "2.10.0",
  "environment": "lab",
  "message_pattern": "POST /login 401 agent=cli session=demo-1",
  "risk_rank": 8
}
~~~

~~~http
PUT /security-events-lab/_doc/e-2?refresh=wait_for
{
  "event_time": "2026-11-29T10:01:00Z",
  "message": "Yêu cầu truy cập hợp lệ",
  "blocked": false,
  "client_ip": "2001:db8::7",
  "payload_sample": "T0s=",
  "attributes": {
    "service": "gateway",
    "zone": "zone-b",
    "attempts": 2
  },
  "service_version": "2.9.0",
  "environment": "lab",
  "message_pattern": "GET /home 200 agent=web session=demo-2",
  "risk_rank": 2
}
~~~

`refresh=wait_for` makes it easy to test queries right after writing. In high-volume indexing streams, do not attach `refresh=wait_for` to every document by default; choose a refresh strategy and the Bulk API according to throughput goals.

### Step 3. Filter Boolean Combined With IP Range

~~~http
GET /security-events-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "blocked": true } },
        { "term": { "client_ip": "192.0.2.0/24" } }
      ]
    }
  }
}
~~~

In the created dataset, the expected result is document `e-1`: blocked and having an IP within `192.0.2.0/24`. Document `e-2` does not match because `blocked=false` and its IPv6 address is in a different range.

### Step 4. Boolean Aggregation

~~~http
GET /security-events-lab/_search
{
  "size": 0,
  "aggs": {
    "blocked_distribution": {
      "terms": {
        "field": "blocked"
      }
    }
  }
}
~~~

With the sample data, expect two buckets representing `true` and `false`, each with one document. When designing reports, inspect the actual bucket formatting of your Elasticsearch/client version instead of forcing boolean fields into strings inside documents.

### Step 5. Read Back `binary` Values and Mapping

~~~http
GET /security-events-lab/_doc/e-1

GET /security-events-lab/_mapping

GET /security-events-lab/_field_caps?fields=blocked,client_ip,payload_sample
~~~

With default `_source`, `GET` by ID returns `payload_sample` as Base64. That **does not mean the binary field is searchable**. Field capabilities inspect which fields support searching and aggregation across the index; mapping shows the configured types and parameters.

### Step 6. Query by Software Version

~~~http
GET /security-events-lab/_search
{
  "query": {
    "range": {
      "service_version": {
        "gte": "2.9.0",
        "lt": "3.0.0"
      }
    }
  }
}
~~~

The `version` type applies appropriate version ordering rules: `2.10.0` comes **after** `2.9.0`, unlike lexicographical comparison on ordinary strings. The example query can return both documents.

### Step 7. Use Ranking Signals

~~~http
GET /security-events-lab/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "message": "yêu cầu" } }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "risk_rank",
            "boost": 1.5
          }
        }
      ]
    }
  }
}
~~~

`rank_feature` lets the score incorporate the `risk_rank` signal alongside text relevance. **This is not a general-purpose numeric field**: it is meant for ranking queries and does not support sorting/aggregations like normal numeric fields. Values must be **strictly positive**, one value per document; zero or negative numbers are invalid.

## 6. Specialized Types Worth Knowing and When to Choose Them

You cannot lump all "special" fields into one group with identical capabilities. Choose according to the problem and trade-offs:

| Group | Mapping Type | Suitable Data | Limitations / Notes |
| --- | --- | --- | --- |
| Optimized keyword | `constant_keyword` | A single shared value across the entire index | Not for documents with differing values |
| Pattern-optimized keyword | `wildcard` | Long machine-generated strings with high cardinality | Pattern queries still carry cost; benchmark against `keyword` |
| Flexible metadata | `flattened` | Maps with dynamic key counts/names | Leaves default to keyword; numeric/date comparisons behave as strings |
| Software version | `version` | SemVer and version-range queries | Use with suitably formatted versions |
| Relevance signals | `rank_feature`, `rank_features` | Positive numbers for boosting, sparse features | Not for normal sorting/aggregation |
| Input suggestions | `search_as_you_type`, `completion` | Search-as-you-type, autocomplete | Indexing and Query DSL differ from `text` |
| Geographic data | `geo_point`, `geo_shape` | Coordinates, regions/polygons | Requires appropriate geo queries; `geo_point` differs from `ip` |
| Vector data | `dense_vector`, `sparse_vector` | Embeddings, semantic similarity search | Check vector dimensions, index config, and resources |
| Complex objects | `object`, `nested`, `join` | JSON objects, correlated array elements, parent/child | `nested`/`join` increase cost and require matching query types |
| Query index | `percolator` | Store queries to match new documents | Inverted semantics compared to normal document search |
| Pre-aggregated metrics | `histogram`, `aggregate_metric_double` | Pre-aggregated data | Not equivalent to simple numeric fields; needs supporting aggregation APIs |

The subsections below clarify the most commonly mischosen cases.

### 6.1. `constant_keyword`: Shared Value Across the Index

When every document in an index has `environment: "lab"`, a `constant_keyword` field with `value: "lab"` is a sensible choice. A mapping like the lab's can optimize filtering/aggregation for a fixed value.

~~~json
{
  "environment": {
    "type": "constant_keyword",
    "value": "lab"
  }
}
~~~

Do not use this field when the same index mixes `"lab"`, `"staging"`, and `"production"`: a value differing from the defined constant can cause indexing to be rejected. In multi-value scenarios, use `keyword` instead of mismodeling the domain.

### 6.2. `wildcard`: Machine-Generated Strings With Unpredictable Patterns

The `wildcard` field is helpful for data such as paths, user agents, or log lines with high character variability. Example:

~~~http
GET /security-events-lab/_search
{
  "query": {
    "wildcard": {
      "message_pattern": {
        "value": "*agent=cli*"
      }
    }
  }
}
~~~

With the sample data, this expression can match `e-1`. Do not assume `wildcard` is always faster than `keyword` or `text`: efficiency depends on data distribution, patterns, string lengths, and cardinality. Wildcard queries starting with `*` can be expensive; constrain inputs and test with real data.

### 6.3. `flattened`: Maps With Many Flexible Keys

For example, `attributes` holds `service`, `zone`, `attempts`. If each event adds hundreds of arbitrary keys, normal dynamic mapping can cause the field count to balloon. `flattened` groups an object under a single mapping field to reduce **mapping explosion** risk.

~~~http
GET /security-events-lab/_search
{
  "query": {
    "term": {
      "attributes.service": "gateway"
    }
  }
}
~~~

**Important trap:** leaf values inside `flattened` are treated as keywords by default, even when inputs look numeric. A `range` on `attributes.attempts` may compare **lexicographically as strings**: `"12"` does not carry `long` numeric semantics. If you need numeric ranges, sums, or averages, **separate out dedicated typed numeric fields** or use typed subfields if supported by your Elasticsearch version, and test results carefully.

### 6.4. `version`: Avoiding String Version-Comparison Bugs

In standard string comparison, `"2.10.0"` can sort **before** `"2.9.0"` lexicographically because character `1` is less than `9`. The `version` type understands version ordering rules and supports appropriate `range` queries, including prerelease ordering in supported cases. Use it for software versions, not arbitrary quantities or identifiers.

### 6.5. `rank_feature`: Dedicated Ranking Signals

A product search problem might have `popularity`, `sales_score`, or `quality_score`; if the primary goal is to **boost results**, `rank_feature` can fit. When a higher feature value should reduce relevance, mappings support `positive_score_impact: false`, though you must understand the effect on documents missing the feature and design the ranking model carefully.

If many sparse features are needed, `rank_features` supports a map of named features. Values must still be positive; do not treat it as a general numeric object for arbitrary operations. If you want to sort, histogram, or average the score, add a regular numeric field.

### 6.6. `geo_point` and `dense_vector`: Two Fundamentally Different "Coordinates"

`geo_point` describes a **location on Earth**, usually a latitude/longitude pair:

~~~json
{
  "location": {
    "lat": 10.8231,
    "lon": 106.6297
  }
}
~~~

This field type serves `geo_distance`, bounding-box filtering, or geo aggregations; it is **not** an IPv4/IPv6 address. By contrast, `dense_vector` is an array of numbers representing a model-generated embedding:

~~~json
{
  "embedding": [0.12, 0.34, -0.08]
}
~~~

Vectors are used for similarity search or semantic search, with specific requirements for **dimensions**, metric, and index configuration. In practice, dimensions must match the embedding model output. These are two data types with different spaces and query algorithms, even though both might be called "coordinates."

### 6.7. `nested`, `object`, and `join` for Structured Documents

By default, an object is mapped into field paths; with **arrays of objects**, querying multiple conditions simultaneously can accidentally match across **two different elements**. `nested` preserves the correlation between fields within each element so `nested` queries remain accurate. However, nested adds indexing and querying overhead.

The `join` type expresses parent/child relationships within the **same index** when there is a clear justification; it does not replace general relational joins in an RDBMS. When designing search data, controlled document modeling/denormalization should generally be weighed before resorting to complex joins.

## 7. Mapping Strategies to Prevent Data Errors

### 7.1. Define Explicit Types Before Ingest

If dynamic mapping guesses from the first document, a field can receive the wrong type. For example, a first document with `"client_ip": "192.0.2.10"` without explicit mapping can create a string field, leaving CIDR queries without `ip` semantics. Likewise, a `"true"` string can be interpreted differently from JSON `true`.

Clarify the data contract:

- The Java/Spring layer sends proper JSON types: `boolean`, valid IP strings, and Base64 for binary.
- Ingest pipelines clean, transform, or reject invalid values as needed.
- Mapping specifies which fields are `keyword`, `text`, `boolean`, `ip`, `binary`, or specialized types.
- Read/query APIs rely on actual field types, not just field names.

### 7.2. Controlling Nulls, Arrays, and Mistyped Data

Elasticsearch does not require a separate "array type" for most fields: a field can usually hold multiple values **of the same type**, though certain specialized types like `rank_feature` accept only a single value. If a field represents a single flag, do not send `[true, false]` and expect it to pick one business value automatically.

With `ignore_malformed`, do not enable it everywhere by default. Silently skipping corrupted values can cause dashboards and filters to miss documents without users realizing it. Monitor errors, `_ignored` (where available), and choose reject/dead-letter-queue behavior according to data quality requirements.

### 7.3. Can Types Be Changed in Place?

If `client_ip` was mapped as `keyword`, you generally cannot directly update that same field's type to `ip` in an index that already holds data.

Common workflow:

~~~mermaid
flowchart LR
    A["Index v1: unsuitable mapping"] --> B["Create index v2: correct mapping"]
    B --> C["Reindex and normalize data"]
    C --> D["Verify CIDR, bool, binary, ranking"]
    D --> E["Sync ongoing changes"]
    E --> F["Switch read/write alias in a controlled way"]
~~~

When reindexing, watch for documents with invalid values for the new type; creating a new index does not fix bad data by itself. Reconcile IDs, update/delete events, and test query results. Atomic alias switching keeps target names consistent for applications, but **does not automatically sync documents** changing during migration.

### 7.4. Storage and Performance

There is no single "strongest" mapping type for all data. Key trade-offs to know:

| Decision | Benefit | Trade-off |
| --- | --- | --- |
| `ip` instead of `keyword` for addresses | Accurate CIDR and network queries | Must validate input addresses |
| `boolean` instead of `keyword` for flags | Semantically accurate filters/aggregations | Cannot represent multi-label states |
| `binary` for payloads | Represent bytes in JSON via Base64 | Not searchable, increases data size |
| `flattened` for dynamic keys | Reduces mapping explosion risk | Default values have keyword semantics, limited typed operations |
| `wildcard` for log patterns | Optimizes certain machine-string lookups | Index/query cost must be benchmarked |
| `rank_feature` for boosting | Optimized for scoring use cases | Cannot be used as numeric field for sorting/aggregating |

Settings for `index`, `doc_values`, and `store` must be evaluated per type and version. Do not turn off `index` on an IP frequently filtered by CIDR, or turn off `doc_values` on a boolean frequently aggregated, merely for unmeasured disk savings.

## 8. Common Mistakes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| IP query by CIDR returns wrong results | `client_ip` mapped as `text`/`keyword` | Check `_mapping`, create new index with `ip`, reindex |
| Document indexing fails due to IP having `:443` | Mixed IP and port in one string | Split `client_ip` and `client_port`, validate IP |
| `blocked=false` misses documents lacking the field | `false` differs from null/missing | Define data model and handle missing explicitly |
| Cannot `match` binary content | `binary` is not searchable | Create separately indexed metadata/strings |
| Comparisons on `attributes.attempts` return wrong results | `flattened` defaults to keyword treatment | Extract to numeric type or suitable typed subfield |
| Version range returns wrong results | Field uses `keyword` (lexicographical order) | Use `version` type when appropriate |
| Write error with `rank_feature` equal to 0 | This type only accepts positive numbers | Normalize values/missing fields per ranking design |
| Mapping grows by thousands of fields | JSON metadata varies too many keys | Use `flattened`, restrict and manage schema |
| Wildcard queries are too slow | Uncontrolled patterns, high cost | Constrain patterns, choose mapping based on benchmarks |
| Data exists in `_source` but cannot be searched | Field is unindexed or `binary` only | Check searchability and `doc_values` of the field |

## 9. Self-Check Questions and Exercises

1. A system has a `blocked` field with `true`, `false`, and `null`. Why can't `term blocked=false` simultaneously represent events with an undetermined status?
2. A log table stores `client_ip` as `keyword`. Users need to filter all addresses in `2001:db8::/32`. Why is `ip` better suited, and how is an old index's mapping normally changed?
3. A document contains a Base64-encoded PDF file and needs full-text search over the PDF content. Why doesn't mapping the entire Base64 field as `binary` solve full-text search? Propose a text-extraction pipeline and storage location for the original file.
4. An index has `attributes.attempts` mapped as `flattened`, containing values `2`, `12`, `100`. How can range queries on this field differ from numeric comparisons?
5. A team wants to sort products by `risk_rank` and compute its average. Should they only use `rank_feature`? Explain the field type choice.
6. Why are `"2.10.0"` and `"2.9.0"` classic examples for considering `version` instead of `keyword` in range queries?
7. When is `constant_keyword` semantically more economical, and why is it unsuitable if one index mixes multiple environments?
8. Create the lab index, index the two documents from Section 5, run the boolean+CIDR filter and aggregation; inspect the `_mapping` response, `_source`, and queryability of the binary field.

## 10. Knowledge Summary

**`boolean`** serves true/false flags and differs from null/missing; **`ip`** understands IPv4/IPv6 and CIDR networks; **`binary`** stores bytes via Base64 without indexing content for search. Specialized types like **`flattened`**, **`version`**, **`wildcard`**, **`constant_keyword`**, and **`rank_feature`** solve targeted problems and typically come with constraints distinct from basic types.

When designing mappings, start from **how the application searches, filters, aggregates, and retrieves data**. Choosing the right types and verifying with Query DSL reduces business bugs and avoids future reindexing costs. This forms the basis for diving deeper into analyzers, relevance scoring, aggregations, vector search, shard optimization, and integrating Elasticsearch into Java/Spring Data Elasticsearch.

### References

- [Elasticsearch – Boolean field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/boolean)
- [Elasticsearch – IP field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/ip)
- [Elasticsearch – Binary field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/binary)
- [Elasticsearch – Field data types](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/field-data-types)
- [Elasticsearch – Keyword field type family](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword)
- [Elasticsearch – Flattened field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/flattened)
- [Elasticsearch – Version field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/version)
- [Elasticsearch – Rank feature field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/rank-feature)
- [Elasticsearch – Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values)
