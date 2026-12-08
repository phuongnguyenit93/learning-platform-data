# Value Arrays and Objects: How Elasticsearch Represents Data

## 1. Context and Objectives

In the **Document Modeling** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we explore how Elasticsearch represents **value arrays** and **objects** inside JSON documents. This knowledge is essential for indexing and full-text search, designing mappings and analyzers, writing Query DSL, computing relevance scoring, building aggregations, working with vector search, and integrating Java or Spring Data Elasticsearch. An incorrect mapping can yield wrong search results even when the raw data in `_source` looks completely accurate.

Suppose a store saves products with multiple search tags, technical specifications, and variants:

```json
{
  "product_id": "p001",
  "name": "Sports Jacket",
  "tags": ["sport", "outdoor", "sale"],
  "specs": {
    "material": "polyester",
    "waterproof": true
  },
  "variants": [
    { "color": "red",  "size": "M", "stock": 0 },
    { "color": "blue", "size": "L", "stock": 12 }
  ]
}
```

Reading the JSON, we see `tags` is an array of strings; `specs` is an object; `variants` is an array of two objects. However, Elasticsearch does not always preserve the relationship between child fields of each array element when building search structures. **The difference between source JSON, mappings, and indexed data** is the core focus of this lesson.

After this lesson, you will be able to:

1. Explain why Elasticsearch **does not have a dedicated `array` mapping type** for standard multi-valued fields.
2. Distinguish `object`, `nested`, and `flattened` by how they are indexed and queried.
3. Identify **cross-object match** bugs when querying object arrays mapped as `object`.
4. Write Query DSL, nested queries, and nested aggregations aligned with business requirements.
5. Handle `null`, empty arrays, value types, and limits of nested structures.

## 2. Value Arrays: No Dedicated `array` Mapping Type

In Elasticsearch, a field of type `keyword`, `long`, `date`, or other multi-value-capable types can accept **one or multiple values**. The mapping defines the **element type**, while the JSON sent at index time can be either a scalar or an array.

Mapping example:

```http
PUT /lab-doc-model-002-values
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "tags":       { "type": "keyword" },
      "scores":     { "type": "integer" },
      "published":  { "type": "date" }
    }
  }
}
```

The mapping specifies `tags: keyword`, not `tags: array<keyword>`. Both of the following documents fit the `keyword` field `tags`:

```json
{ "product_id": "p001", "tags": "sale" }
```

```json
{ "product_id": "p002", "tags": ["sale", "outdoor", "sport"] }
```

A multi-valued field can also accept `scores: [10, 20, 35]` when `scores` is mapped as `integer`, or `published` containing multiple timestamps when mapped as `date`. Values inside the array must be compatible with that mapping type; if coercion is enabled, some numeric strings may be converted, but data design should not rely on implicit type coercion.

### 2.1. What Do Queries on Scalar Arrays Mean?

With `tags: ["sale", "outdoor", "sport"]`, the following `term` query matches the document because **one value** equals `outdoor`:

```http
GET /lab-doc-model-002-values/_search
{
  "query": {
    "term": {
      "tags": "outdoor"
    }
  }
}
```

If you need at least one tag from an allowed list, use `terms`:

```http
GET /lab-doc-model-002-values/_search
{
  "query": {
    "terms": {
      "tags": ["outdoor", "travel"]
    }
  }
}
```

If you need documents containing **both** tags simultaneously, use two `term` clauses inside `bool.filter`:

```http
GET /lab-doc-model-002-values/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tags": "sale" } },
        { "term": { "tags": "outdoor" } }
      ]
    }
  }
}
```

Both values can sit in **the same multi-valued field** of the document. This is desired for tags, but when moving to multiple fields inside **different objects**, the semantics become more complex.

### 2.2. Array Order and Structure

`_source` normally preserves the JSON as sent by the application, including element order in arrays. However, inverted index structures and `doc_values` are not designed to preserve JSON array order as a general query contract; some storage structures deduplicate or sort values.

Do not rely on array order in `_source` to infer order for **sorting**, aggregations, scoring, or scripts reading `doc_values`. For fields with multiple numbers, sorting typically uses `mode: min`, `max`, `avg`, `sum`, or `median` where supported by the type and API. For example, sorting by the smallest `scores` value:

```http
GET /lab-doc-model-002-values/_search
{
  "sort": [
    { "scores": { "order": "asc", "mode": "min", "missing": "_last" } }
  ],
  "query": { "match_all": {} }
}
```

This controls how Elasticsearch picks a representative value per document for sorting; it **does not re-sort elements inside `_source`**.

## 3. JSON Objects and Elasticsearch's `object` Type

Objects group related data: `specs.material`, `specs.waterproof`, or `seller.address.city`. With a regular `object` mapping, Elasticsearch creates subfields using **dotted field paths**. The source structure remains nested JSON objects, while in the index the child values are processed by field path.

Example:

```json
{
  "specs": {
    "material": "polyester",
    "waterproof": true
  }
}
```

Conceptual view at the indexing layer:

```text
specs.material   -> "polyester"
specs.waterproof -> true
```

Explicit mapping example:

```http
PUT /lab-doc-model-002-object
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "specs": {
        "type": "object",
        "properties": {
          "material": { "type": "keyword" },
          "waterproof": { "type": "boolean" }
        }
      },
      "variants": {
        "type": "object",
        "properties": {
          "color": { "type": "keyword" },
          "size":  { "type": "keyword" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
```

The path `variants.color` is mapped as `keyword`; `variants.stock` is mapped as `integer`. Each object does not require a separate index. If mappings are generated dynamically (*dynamic mapping*), Elasticsearch infers child fields when it first sees data, but **inferred types do not always match business expectations**.

### 3.1. When Is a Single `object` Usually Sufficient?

A single object, such as `specs` containing one set of specifications for a product, is usually fine with `object`. You can filter:

```http
GET /lab-doc-model-002-object/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "specs.material": "polyester" } },
        { "term": { "specs.waterproof": true } }
      ]
    }
  }
}
```

When there is only one `specs` per document, both conditions belong to that document's specs. Problems arise when **an object path holds an array of multiple objects** and the application needs conditions to match **the same element**.

## 4. Object Arrays and Cross-Field Matching Bugs

Index the following product document into `lab-doc-model-002-object`:

```http
PUT /lab-doc-model-002-object/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "specs": {
    "material": "polyester",
    "waterproof": true
  },
  "variants": [
    { "color": "red",  "size": "M", "stock": 0 },
    { "color": "blue", "size": "L", "stock": 12 }
  ]
}
```

In `_source`, `red` is paired with `M` and `blue` with `L`. But mapping `variants` as `object` causes the child values of the array to behave conceptually like:

```text
variants.color -> ["red", "blue"]
variants.size  -> ["M", "L"]
variants.stock -> [0, 12]
```

This illustration shows **the loss of linkage between child objects at the search layer**; it is not the exact physical format of a Lucene segment. The fields remain queryable, yet **the per-object color/size/stock pairing is lost**.

Consider the query:

```http
GET /lab-doc-model-002-object/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "variants.color": "red" } },
        { "term": { "variants.size": "L" } }
      ]
    }
  }
}
```

Elasticsearch **returns `p001`**. Why? It sees `red` among the values of `variants.color` and `L` in `variants.size`, even though **no variant is simultaneously red and size L**.

This is a *cross-object match* bug if the business requirement is "need an actual variant that is red and size L." It can also appear with pairs like `sellerId + price`, `studentId + score`, `from + to`, `language + translation`, or `warehouseId + quantity`.

| Business Requirement | Can Regular `object` Satisfy It? |
|---|---|
| Product has at least one red variant, regardless of size | Yes, using `term` on `variants.color`. |
| Product has at least one size L variant, regardless of color | Yes, using `term` on `variants.size`. |
| Product has **the same variant** in both red and size L | **Not guaranteed** with a regular `object` array. |
| Product has **the same variant** in blue, size L, and in stock | Requires `nested` or another data design that preserves element boundaries. |

Do not try to fix this bug merely by switching to `bool.must` at the root query: `must` cannot reconstruct object boundaries that were lost in the index structure.

## 5. `nested`: Preserving Boundaries of Each Object Element

The `nested` mapping is a variant of `object` designed for **arrays of objects that must be queried on the same element**. Elasticsearch stores each nested element as a **separate hidden Lucene document** linked to the parent document. A `nested` query checks conditions **inside a single nested document** and returns the matching parent document.

```mermaid
flowchart TD
    subgraph S["Product p001 (root document)"]
        R["product_id = p001"]
        N1["nested #1: color=red, size=M, stock=0"]
        N2["nested #2: color=blue, size=L, stock=12"]
    end
    Q["Nested query: color=blue AND size=L AND stock>0"] --> N2
    N2 --> R
```

This is a logical diagram. Nested documents are not exposed as standalone documents in normal search results. Index-level `_count` counts root documents, whereas certain segment-level Lucene stats may include internal nested documents.

### 5.1. Creating an Index with a Nested Mapping

```http
PUT /lab-doc-model-002-nested
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "variants": {
        "type": "nested",
        "properties": {
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "stock": { "type": "integer" },
          "price_vnd": { "type": "long" }
        }
      }
    }
  }
}
```

Index a sample document:

```http
PUT /lab-doc-model-002-nested/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "name": "Sports Jacket",
  "variants": [
    {
      "color": "red",
      "size": "M",
      "stock": 0,
      "price_vnd": 599000
    },
    {
      "color": "blue",
      "size": "L",
      "stock": 12,
      "price_vnd": 649000
    }
  ]
}
```

### 5.2. Nested Query: A Single Variant Must Satisfy All Conditions

Find products with a **red, size L** variant:

```http
GET /lab-doc-model-002-nested/_search
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "red" } },
            { "term": { "variants.size": "L" } }
          ]
        }
      }
    }
  }
}
```

With the sample data, this query yields **0 hits**: no variant is both red and size L.

Find products with a **blue, size L, stock > 0** variant:

```http
GET /lab-doc-model-002-nested/_search
{
  "query": {
    "nested": {
      "path": "variants",
      "score_mode": "none",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "blue" } },
            { "term": { "variants.size": "L" } },
            { "range": { "variants.stock": { "gt": 0 } } }
          ]
        }
      },
      "inner_hits": {
        "size": 5
      }
    }
  }
}
```

The result returns **one root hit `p001`**; `inner_hits` lists the matching nested object, here the `blue/L/12` variant. `score_mode: none` fits when you only filter and do not need scores from nested children. When running full-text search on nested fields, the `score_mode` choice determines how scores from matching nested documents are aggregated.

**Key point:** two separate `nested` queries on the same path inside the root `bool.must` **can still be satisfied by two different nested objects**. To require conditions on **the same variant**, place them inside **a single `nested.query.bool`** as shown above.

### 5.3. Aggregations and Sorting on Nested Fields

To group by color for variants with stock greater than 0, enter the nested context first and then filter:

```http
GET /lab-doc-model-002-nested/_search
{
  "size": 0,
  "aggs": {
    "variants_scope": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "in_stock": {
          "filter": {
            "range": {
              "variants.stock": { "gt": 0 }
            }
          },
          "aggs": {
            "colors": {
              "terms": {
                "field": "variants.color"
              }
            }
          }
        }
      }
    }
  }
}
```

With the sample data, `variants_scope.doc_count` is **2 nested variants**; `in_stock.doc_count` is **1**, and the `blue` color bucket has `doc_count: 1`. Each `doc_count` inside a nested aggregation counts **nested objects**, not unique root products. To return to the set of root documents, use a `reverse_nested` aggregation.

Sorting based on a nested field also requires passing `nested.path` and, when needed, `nested.filter` so only eligible variants are compared:

```http
GET /lab-doc-model-002-nested/_search
{
  "query": { "match_all": {} },
  "sort": [
    {
      "variants.price_vnd": {
        "order": "asc",
        "mode": "min",
        "nested": {
          "path": "variants",
          "filter": {
            "range": {
              "variants.stock": { "gt": 0 }
            }
          }
        }
      }
    }
  ]
}
```

In this example, sorting considers prices of in-stock variants rather than the lowest price across all variants. The `nested` model is appropriate when **correct element-level correlation** outweighs indexing and query costs.

## 6. `flattened`: When an Object Has Many Dynamic Keys

Not every object should be `nested`. Suppose a system stores technical attributes named by thousands of suppliers:

```json
{
  "attributes": {
    "color": "blue",
    "manufacturerCode": "A-712",
    "batteryType": "Li-ion",
    "connector": "USB-C"
  }
}
```

If every dynamic key is mapped as a new field via `object` and dynamic mapping, field counts can grow rapidly (*mapping explosion*), straining cluster state and resources. The `flattened` type indexes the entire object under a single field mapping, suitable for **key-value data with an unstable structure** that mainly requires exact lookups.

```http
PUT /lab-doc-model-002-flattened
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "attributes": { "type": "flattened" }
    }
  }
}

PUT /lab-doc-model-002-flattened/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "attributes": {
    "color": "blue",
    "connector": "USB-C",
    "batteryType": "Li-ion"
  }
}
```

Look up by a specific key:

```http
GET /lab-doc-model-002-flattened/_search
{
  "query": {
    "term": {
      "attributes.color": "blue"
    }
  }
}
```

Unlike `object` with typed subfields, values in `flattened` are fundamentally indexed as **keywords**. Therefore, do not use `flattened` as the primary source for typed numeric comparisons, date queries, full-text analysis, or aggregations requiring numeric semantics. For instance, the strings `"100"` and `"20"` do not sort numerically like an `integer` field.

**`flattened` also does not automatically preserve relationships between objects inside an array** the way `nested` does. If the business case requires matching a specific variant, use `nested`; if you have thousands of flexible attribute keys mainly used for exact filtering, consider `flattened`.

## 7. Comparing `object`, `nested`, and `flattened`

| Criterion | `object` | `nested` | `flattened` |
|---|---|---|---|
| Suitable data | A single object or group of fields without needing correlation between array elements. | An array of objects where all conditions must match the same element. | An object containing many non-fixed keys, primarily for key-value lookups. |
| Subfield mapping | Each subfield is mapped individually. | Each subfield is mapped individually under the nested path. | The entire object is mapped as a single field. |
| Indexing behavior | Subfields are flattened along dotted paths. | Each nested element becomes a hidden Lucene document linked to the root. | Key-values are indexed in a special field, basically with keyword semantics. |
| Preserves correlation across array objects | **No** in standard subfield queries. | **Yes** when using a `nested` query properly. | **Not** guaranteed like `nested`. |
| Query DSL | `term`, `range`, `bool` on dotted fields. | `nested` query; supports `inner_hits`. | `term`, `terms`, `exists`, and certain keyword-style queries. |
| Aggregation | On subfields according to their mappings. | `nested` aggregation, with `reverse_nested` when needed. | Operations on keyword values within `flattened` limits. |
| Cost and limits | Risk of excessive fields when dynamic keys proliferate. | Extra Lucene documents; more complex queries and aggregations; subject to nested limits. | Reduces field mapping pressure in exchange for value-type and query limitations. |

**Quick rules of thumb:**

- Only one shipping address per order and searching by `address.city`: `object` is usually enough.
- One order has multiple line items, needing to find an item where **the same SKU** has **quantity >= 5**: consider `nested`.
- An event has a custom label map with thousands of key types and you only filter `labels.team = search`: consider `flattened`.
- If you must join data at large scale or update individual elements independently and frequently, consider **splitting into multiple documents/indices**, as `nested` is not a relational table system.

## 8. `null`, Empty Arrays, and Missing Fields

Elasticsearch distinguishes input JSON from values that can actually be indexed. For regular fields, the following cases typically **produce no indexed value** for the field:

```json
{ "tags": null }
```

```json
{ "tags": [] }
```

```json
{ "tags": [null] }
```

```json
{ "product_id": "p009" }
```

Conversely, `tags: ["sale", null]` still has the value `sale` indexed. For `keyword`, the empty string `""` is an indexable value and can be counted as existing; this differs from `null`.

To check whether a document has an indexed value for `tags`, use:

```http
GET /lab-doc-model-002-values/_search
{
  "query": {
    "exists": {
      "field": "tags"
    }
  }
}
```

**`exists` is not equivalent to checking whether a key appears in `_source`.** It depends on indexed values as well as mapping/settings; for example, a value may not be indexed if it exceeds `ignore_above`, or may be skipped due to `ignore_malformed`.

A mapping can declare `null_value` on certain field types to substitute an **explicit** `null` with a special sentinel value at index time. For example:

```http
PUT /lab-doc-model-002-null
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "status": {
        "type": "keyword",
        "null_value": "UNKNOWN"
      }
    }
  }
}
```

If you send `{"status": null}`, the field can be queried via `term: {"status": "UNKNOWN"}`; however, `_source` still retains the original `null`. `null_value` **does not apply to empty arrays** `[]`, because an empty array contains no explicit `null` value. Clearly define the semantics of "unknown," "not applicable," and "not provided" in the application's data contract.

## 9. Object Depth, Dynamic Structures, and Mapping Quality

JSON can be nested across many levels:

```json
{
  "seller": {
    "profile": {
      "address": {
        "city": "Hanoi",
        "country": "VN"
      }
    }
  }
}
```

With `object`, search paths like `seller.profile.address.city` are generated from the mapping. Excessive nesting depth or generating too many fields from dynamic JSON can cause query complexity, large mappings, and cluster resource consumption.

Recommended strategies:

1. **Declare explicit mappings** for important fields; assign proper `text`, `keyword`, `integer`, `date`, `boolean`, and `nested` types.
2. **Restrict dynamic mapping** where inputs are untrusted or have unbounded keys; use `dynamic: strict` to reject new fields, or configure ignoring/mapping policies as needed.
3. **Use `flattened`** for dynamic attribute sets suitable for keyword-like semantics.
4. **Limit nesting depth** and nested element counts based on actual document size/load; Elasticsearch enforces mapping limits to prevent excessive resource usage.
5. **Keep field names consistent**: `product_id` must always be `keyword`; never let one document send an object and another send a string at the same path.

A field already mapped as regular `object` **cannot be changed directly to `nested` on an existing index**. If you mistakenly picked the wrong type and must preserve element correlation, the standard approach is to create a new index with a `nested` mapping, use the Reindex API to migrate documents, and swap aliases after verification. Reindex **does not automatically copy mappings** to the destination index.

### 9.1. Arrays of Arrays and Special Data Types

For regular multi-valued fields, Elasticsearch handles nested arrays by **flattening values** at index time; do not assume boundaries in `[[1,2],[3,4]]` remain queryable like a two-dimensional matrix.

Furthermore, **not every JSON array is an array of independent values**. For example, `dense_vector` uses a numeric array to represent **a single vector**, and `geo_point` can accept a coordinate pair as an array with specific conventions. These types must be understood according to their specialized mappings rather than mechanically applying `keyword[]` or `integer[]` rules to every array.

If you need to preserve element order and position as a business structure, design an explicit `position` field or a `nested`/separate document model; do not rely on array order that an inverted index does not guarantee to preserve.

## 10. Operational Cost of `nested` and Limits to Evaluate

`nested` solves same-element matching accurately, but comes with costs:

- **Higher Lucene document count**: one root document with 100 nested elements can be represented by 101 internal Lucene documents (root + nested), depending on structure and mapping.
- **Heavier indexing/updates**: updating part of a nested array typically rewrites the root document along with its corresponding nested set at the Lucene layer, unlike updating a single row in SQL.
- **More complex queries and aggregations**: requires `nested`, `reverse_nested`, nested sorting, and sometimes `inner_hits`, adding CPU and memory overhead.
- **Limits on nested fields/objects** exist to prevent overly large document structures; limits and settings may vary by version.
- **Large data volumes**: very high numbers of nested elements per document can make sharding, refresh, merge, and queries resource-intensive.

`nested` makes sense when the number of elements per root is bounded and **results must be returned per root document**. If each element needs its own lifecycle, continuous updates, separate security, independent pagination, or hundreds of thousands of elements, a multi-document model linked by ID at the application layer may fit better. Elasticsearch does not automatically provide full relational joins across indices like a SQL database.

## 11. Java and Spring Data Elasticsearch Considerations

In Java, a product often has `List<String> tags`, `Specs specs`, and `List<Variant> variants`. Merely declaring `List<Variant>` in Java **does not guarantee** that Elasticsearch maps `variants` as `nested`: always inspect the actual index mapping.

With Spring Data Elasticsearch, you can explicitly declare field types using annotations, for example:

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "catalog-products-dev")
public class ProductDocument {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private List<String> tags;

    @Field(type = FieldType.Nested)
    private List<Variant> variants;

    // Constructors/getters/setters omitted.
}

class Variant {
    @Field(type = FieldType.Keyword)
    private String color;

    @Field(type = FieldType.Keyword)
    private String size;

    @Field(type = FieldType.Integer)
    private Integer stock;
}
```

This snippet illustrates mapping intent and is not a standalone runnable Java project. Annotations and mapping generation depend on the Spring Data Elasticsearch version and how the application initializes indices; if an index already exists with `variants: object`, changing annotations in code **does not alter the existing mapping**. Verify with:

```http
GET /catalog-products-dev/_mapping
```

At the repository layer, any query requiring "the same variant satisfies all conditions" must be built using a **nested query**, even though the Java client or Spring Data Elasticsearch syntax differs from raw JSON Query DSL.

## 12. Hands-On Verification Workflow for `object` and `nested`

Execute in order inside Kibana Dev Tools Console. You need a cluster with permissions to create indices and write documents; index names prefixed with `lab-doc-model-002-` are strictly for the lab environment. Configuring one primary and zero replicas simplifies a single-node lab and is **not a production design**.

| Step | Action | What to Observe |
|---|---|---|
| 1 | Create `lab-doc-model-002-object` and index `p001` per sections 3–4. | `variants` mapping is `object`. |
| 2 | Query `variants.color=red` and `variants.size=L` via `bool.filter`. | **Returns `p001`** even though no red/L variant exists. |
| 3 | Create `lab-doc-model-002-nested` and index the same product per section 5. | `variants` mapping is `nested`. |
| 4 | Run a `nested` query containing both `red` and `L`. | **0 hits** on the sample data. |
| 5 | Run a `nested` query for `blue`, `L`, `stock > 0` with `inner_hits`. | Root hit `p001`, nested hit is the blue/L variant. |
| 6 | Run the nested aggregation from section 5.3. | Two nested variants, only one in stock. |
| 7 | Create the `flattened` index from section 6 and filter `attributes.color`. | Exact key-value lookup with a single mapped field. |

Commands to verify mappings and root document counts:

```http
GET /lab-doc-model-002-object/_mapping
GET /lab-doc-model-002-nested/_mapping
GET /lab-doc-model-002-flattened/_mapping

GET /lab-doc-model-002-object/_count
GET /lab-doc-model-002-nested/_count
```

With the sample data having only `p001` in each index, both `_count` calls return **1 root document**. Internal Lucene document counts will be higher for the nested index; do not compare `_count` directly against segment-level document counts.

Only clean up lab indices once you confirm they are strictly your practice data. Never use production index names or broad wildcards in delete requests.

## 13. Common Modeling Mistakes

| Misconception or Bad Design | Consequence | Fix |
|---|---|---|
| "Elasticsearch has a dedicated `array` type, so `tags` must be declared as array." | Invalid or incorrect mapping. | Declare the element type (`keyword`, `integer`, etc.); send a JSON array as needed. |
| Using `object` for variants and querying multiple fields as if they were a row. | **Cross-object match**. | Use `nested` and place conditions inside the same `nested` query. |
| Using two independent `nested` queries to force two conditions onto the same element. | Two different nested objects can still match the root. | Combine conditions inside one `nested.query.bool`. |
| Using a `terms` aggregation directly on a nested field in the root context. | Incorrect results or unexpected field context behavior. | Enter a `nested` aggregation first, and use `reverse_nested` when root counts are needed. |
| Treating `[]`, `null`, missing, and `""` as identical. | Wrong `exists` logic and missing-data filtering. | Define a field contract and inspect indexed values. |
| Using `flattened` for numeric range filtering. | Values are evaluated with keyword-like semantics. | Use an explicit numeric field for comparisons/ranges. |
| Allowing dynamic mapping to generate tens of thousands of arbitrary fields. | Mapping explosion, heavy cluster state. | Fix mappings for key fields; consider `flattened` for dynamic keys. |
| Assuming `List<Variant>` in Java automatically creates a `nested` mapping. | Queries may cross-match objects. | Inspect `_mapping` and configure `FieldType.Nested` properly. |
| Trying to convert `object` to `nested` in place on a live index. | Mapping conflict. | Create a target index, reindex, and swap aliases with verification. |

## 14. Self-Check Questions

**1. The field `tags` is mapped as `keyword`. Does sending `["a", "b"]` require changing the mapping to `array`?**

No. Elasticsearch supports multiple values on a field of an appropriate type and does not have a generic `array` type for this case.

**2. Given two variants `red/M` and `blue/L`, why can `object` return a match for `red/L`?**

Because subfields `variants.color` and `variants.size` are indexed as multi-valued fields by path, so a root `bool` query no longer preserves per-variant boundaries.

**3. When should you use `nested`?**

When a document contains multiple child objects and conditions must match **on the same child object**, such as color/size/stock of a single variant.

**4. Why not use `nested` for every object?**

Because `nested` creates extra Lucene documents, increases write amplification, raises query/aggregation costs, and is subject to resource limits; a single object or dynamic key-value field may be a better fit.

**5. Does `_count` on an index with one root document containing 100 nested variants return 101?**

No. Search/index-level `_count` returns the number of matching **root documents**; nested Lucene documents are managed internally.

**6. If `tags` has the value `[]`, does `exists` consider it present?**

Typically no: an empty array produces no indexed value. This differs from `tags: ["x"]` or an indexed empty string.

**7. For attributes with unpredictable key counts where only exact lookups are needed, which type is worth considering?**

`flattened`. If true full-text search or numeric/date range queries are needed, create explicitly mapped fields for those requirements.

**8. Can you change a mapping from `object` to `nested` using `PUT _mapping` on an existing field?**

Generally no. You must create a new index with the right mapping, migrate the data, and update access via an alias or equivalent deployment mechanism.

## 15. References

- [Elastic — Arrays](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/array): multi-valued fields, object arrays, and nested.
- [Elastic — Object field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/object): objects and subfield flattening.
- [Elastic — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested): nested documents, limits, and differences from `object`.
- [Elastic — Flattened field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/flattened): dynamic key-value pairs and keyword-style indexing limits.
- [Elastic — Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query): querying on the same nested object and `inner_hits`.
- [Elastic — Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): aggregations in nested context.
- [Elastic — Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query): indexable values and non-existent cases.
- [Elastic — Null value parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-null-value): replacing explicit `null` at index time.

**Takeaway:** Source JSON can express an array of objects very clearly, but the default `object` mapping does not preserve element correlation during queries. Choose `object` for ordinary field groups, `nested` when conditions must hold on the same element, and `flattened` when handling large numbers of dynamic key-value attributes. Defining accurate query semantics **before creating an index** is the way to avoid expensive reindexing later.
