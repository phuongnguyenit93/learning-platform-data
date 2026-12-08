# Multi-field sorting, missing values, and stable ordering

## 1. Why do search results need stable ordering?

A product listing page might sort by ascending price, then by descending popularity. If two products have the same price and popularity, the system needs a final rule to decide which product comes first. Without a tie-breaker, the order among documents tied on sort values can change between searches or between pages.

Similarly, some documents lack a publication date, rating value, or popularity field. Without specifying how to handle missing values, results may not match UI or business expectations. When data spans multiple indices, some indices may even lack the sorted field or declare it with a different type.

In Elasticsearch, **sort** is a list of criteria applied in priority order. A **missing value** is the absence of a comparable value in a field. **Stable ordering** requires a consistent way to break ties among documents, especially during pagination.

This lesson belongs to the **Search Results and Pagination** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects mappings, doc values, Query DSL, relevance scoring, shards, deep pagination, and Java/Spring Data Elasticsearch integration.

After this lesson, you can:

1. Sort results across multiple fields and understand the priority order of each key.
2. Choose `asc`/`desc` and handle missing fields using `_first`, `_last`, or a substitute value.
3. Use `mode` for multi-valued fields and nested sort for nested objects.
4. Sort on `keyword`/`numeric`/`date` fields with proper mapping types.
5. Handle unmapped fields or fields with differing types when searching across multiple indices.
6. Create a unique tie-breaker so results do not reorder arbitrarily.
7. Distinguish shallow pagination via `from`/`size` from deep pagination via `search_after`.
8. Use Point in Time (PIT) combined with `search_after` to traverse a stable snapshot.
9. Test sort values, missing values, and consistency across multiple pages.

**Core principle:** each sort key resolves one criterion; the final key must break ties among documents still tied. When traversing multiple pages on a changing index, use PIT to hold a snapshot and pass the last hit's exact sort values to the next request.

## 2. Multi-field sorting

### 2.1. Sort structure

A search request can include a `sort` array:

~~~json
{
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  },
  "sort": [
    { "price_minor": "asc" },
    { "popularity": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Elasticsearch applies sorting **in order from left to right**:

1. Compare `price_minor` ascending.
2. If two documents have the same price, compare `popularity` descending.
3. If both price and popularity are equal, compare `product_id` ascending.

The second sort only matters when the first sort ties; the third sort is only used when both preceding keys tie.

Example:

| Document | price_minor | popularity | product_id |
|---|---:|---:|---|
| A | 500000 | 20 | p-003 |
| B | 500000 | 80 | p-002 |
| C | 500000 | 80 | p-005 |
| D | 700000 | 99 | p-001 |

With sort `price_minor asc`, `popularity desc`, `product_id asc`, the order is **B → C → A → D**.

### 2.2. Each field can have its own direction

~~~json
{
  "sort": [
    { "created_at": { "order": "desc" } },
    { "price_minor": { "order": "asc" } },
    { "product_id": { "order": "asc" } }
  ]
}
~~~

- Newest date first.
- At the same timestamp, lower price first.
- If still tied, ascending product ID.

If `order` is omitted, the default direction for field sorting is typically `asc`; however, declare it explicitly so the query is readable and avoids relying on maintainer assumptions.

### 2.3. Sorting by relevance score

In full-text search, you can sort by `_score`:

~~~json
{
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "created_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Highest relevance score takes precedence. If multiple documents share the same `_score`, `created_at` decides next; if the date also ties, `product_id` acts as the tie-breaker.

When declaring a sort on another field without `_score`, Elasticsearch does not need to rank by relevance score as in standard full-text search. If the product requires relevance first followed by recency/price, `_score` must be included in the sort list.

### 2.4. Sort keys must have an appropriate data type

| Goal | Common mapping | Example |
|---|---|---|
| Price, quantity | `long`, `integer`, `scaled_float` | `price_minor` |
| Timestamp | `date`, `date_nanos` | `created_at` |
| Labels, codes, normalized names | `keyword` | `product_id`, `brand` |
| Full-text | `text` with `keyword` subfield | `title` and `title.raw` |
| Relevance score | `_score` | Score from query |

Do not sort directly on a `text` field by default because `text` fields lack doc values. The standard approach is creating a `keyword` multi-field:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
~~~

Then sort by `title.raw`:

~~~json
{
  "sort": [
    { "title.raw": { "order": "asc" } }
  ]
}
~~~

Do not enable fielddata on `text` just to sort without evaluating heap usage; fielddata can consume significant memory. A `keyword` subfield is generally the right choice for sorting and aggregations.

## 3. Missing values: fields without a value

### 3.1. What counts as missing?

A field may lack a value because:

- The document omitted that field.
- The JSON value is `null` and the mapping does not configure `null_value`.
- The field was not indexed due to `ignore_above`, `ignore_malformed`, or related settings.
- One index in a multi-index search has no mapping for that field.
- A nested object matching the nested filter does not exist.

**Empty strings, the number `0`, and boolean `false` are real values**, not automatically equivalent to missing. For example, `popularity: 0` can still sort as a normal numeric value.

If the mapping sets `null_value`, an explicit `null` can be replaced by the configured value at index time; an omitted field remains missing. Distinguish these two cases when designing sorting.

### 3.2. Using _last and _first

Example: ascending price, products without a price placed last:

~~~json
{
  "sort": [
    {
      "price_minor": {
        "order": "asc",
        "missing": "_last"
      }
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

To put products missing a date first:

~~~json
{
  "sort": [
    {
      "published_at": {
        "order": "desc",
        "missing": "_first"
      }
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

`_first` and `_last` explicitly specify where missing values appear. They retain their respective meanings when toggling `asc` or `desc`; `_last` always pushes missing values to the end for that key.

**Declare `missing` explicitly** for fields that can be absent and affect display order. Do not let missing-value ordering depend on undocumented assumptions in the API contract.

### 3.3. Replacing missing with a custom value

You can pass a value of the same type as the field:

~~~json
{
  "sort": [
    {
      "price_minor": {
        "order": "asc",
        "missing": 999999999
      }
    }
  ]
}
~~~

For a `keyword` field, the missing value must be a compatible string:

~~~json
{
  "sort": [
    {
      "brand": {
        "order": "asc",
        "missing": "zzzz"
      }
    }
  ]
}
~~~

The substitute value is treated as a real sort value. Therefore, it can collide with real data or land in an unintended position if the sort direction changes. `_last` is usually clearer when the requirement is simply "put missing documents at the end".

If using a sentinel like `999999999`, verify the data domain cannot contain that value and document the contract clearly in the API.

### 3.4. Missing and ignore_above

For a `keyword` subfield with `ignore_above`, strings exceeding the limit may not be indexed into that subfield. When sorting by the subfield, the document may be treated as having no value for that sort key even though `_source` still contains `title`.

Example:

~~~json
{
  "title": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword",
        "ignore_above": 256
      }
    }
  }
}
~~~

If `title` exceeds the limit, `title.raw` has no term to sort on. Use `missing: "_last"` if you want those documents at the end, or design a dedicated sort field with suitable length/normalization.

## 4. Sorting on multi-valued fields

A document can contain multiple values in the same field:

~~~json
{
  "product_id": "p-101",
  "price_history": [1200000, 1100000, 1250000],
  "tags": ["audio", "bluetooth", "sale"]
}
~~~

For multi-valued fields, Elasticsearch needs one representative value to sort by. The `mode` property selects how values are aggregated:

| Mode | Meaning | Suitable for |
|---|---|---|
| `min` | Minimum value | Lowest price, earliest date |
| `max` | Maximum value | Highest price, latest date |
| `sum` | Sum of values | Total quantity/score when meaningful |
| `avg` | Average | Average score, measurements |
| `median` | Median | Data with outliers, when field type supports it |

Example sorting by the lowest price in an array:

~~~json
{
  "sort": [
    {
      "price_history": {
        "order": "asc",
        "mode": "min"
      }
    }
  ]
}
~~~

If `mode` is not specified, Elasticsearch typically uses `min` for ascending and `max` for descending. Declare `mode` explicitly when business rules must be clear, rather than relying on defaults.

Not every mode applies to every field type. `sum`, `avg`, and `median` make sense for numeric values; for `keyword`, `min`/`max` by term order are primarily used.

## 5. Nested sort for nested objects

### 5.1. Why do nested objects require separate configuration?

Suppose a product has multiple offers from different sellers:

~~~json
{
  "product_id": "p-101",
  "offers": [
    { "seller": "A", "price_minor": 1200000, "active": true },
    { "seller": "B", "price_minor": 1100000, "active": false },
    { "seller": "C", "price_minor": 1250000, "active": true }
  ]
}
~~~

If `offers` is mapped as `nested`, sorting by `offers.price_minor` needs to specify:

- Which nested path supplies the values.
- Whether a nested filter excludes ineligible offers.
- Whether to use the lowest, highest, or another aggregation mode.

Mapping:

~~~json
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller": { "type": "keyword" },
          "price_minor": { "type": "long" },
          "active": { "type": "boolean" }
        }
      }
    }
  }
}
~~~

### 5.2. Sorting by the cheapest active offer

~~~json
{
  "sort": [
    {
      "offers.price_minor": {
        "order": "asc",
        "mode": "min",
        "nested": {
          "path": "offers",
          "filter": {
            "term": {
              "offers.active": true
            }
          }
        }
      }
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

The nested filter selects only offers with `active=true`; `mode: min` picks the lowest price among those offers. If a product has no matching active offer, the sort value may be missing; combine with `missing: "_last"` if you need to explicitly define its position.

Do not confuse regular objects with `nested`. If the mapping is a regular object, array values are flattened differently and cannot use a `nested` sort path like above. The mapping must be defined before indexing data.

## 6. Sorting across multiple indices

When searching an alias or wildcard targeting multiple indices, two situations can occur.

### 6.1. Field unmapped in some indices

For instance, a newer index has `published_at` while an older index does not. Use `unmapped_type` to specify the sort type for indices lacking the mapping:

~~~json
{
  "sort": [
    {
      "published_at": {
        "order": "desc",
        "unmapped_type": "date",
        "missing": "_last"
      }
    },
    {
      "product_id": "asc"
    }
  ]
}
~~~

`unmapped_type` prevents the query from failing merely because one index lacks the field. It does not fix mappings and does not convert a field mapped with the wrong type.

### 6.2. Field has different types across indices

If the same field name is `date` in one index and `date_nanos` in another, you can use `numeric_type` to normalize the sort type in supported cases:

~~~json
{
  "sort": [
    {
      "event_time": {
        "order": "desc",
        "numeric_type": "date_nanos",
        "format": "strict_date_optional_time_nanos"
      }
    }
  ]
}
~~~

When converting between `date` and `date_nanos`, verify precision and returned sort values. If the client uses `search_after`, pass back the exact sort values returned by Elasticsearch; do not round timestamps yourself.

For differing numeric types, choose a compatible `numeric_type` if supported by the API and check value ranges. The better long-term solution is **standardizing mappings across indices** via index templates and rollover/migration workflows.

### 6.3. Differences between unmapped_type and numeric_type

| Property | Solves | Does not solve |
|---|---|---|
| `unmapped_type` | Field does not exist in an index's mapping | Field exists but is mapped with the wrong type |
| `numeric_type` | Normalizes certain numeric/date types when sorting across indices | Does not replace schema governance |
| `missing` | Determines position of documents lacking a value | Does not fix data or mappings |

Do not use `unmapped_type` to mask schema inconsistencies between old and new indices if the system can fix index templates and reindex.

## 7. Tie-breaker: final key for deterministic ordering

### 7.1. Why might multi-field sorting still be insufficient?

If sorting only by price and date:

~~~json
{
  "sort": [
    { "price_minor": "asc" },
    { "created_at": "desc" }
  ]
}
~~~

Two documents with the same price and date still tie. Elasticsearch does not guarantee a stable business order among documents tied on all sort keys.

The solution is adding a field with unique, stable values:

~~~json
{
  "sort": [
    { "price_minor": "asc" },
    { "created_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

`product_id` should be a `keyword` with doc values and unique across the entire result set. When searching across multiple indices where IDs are only unique per index, use a composite key such as `catalog_id` or `index_key + document_id` to guarantee global uniqueness.

### 7.2. Do not sort directly by _id

The `_id` field is stored by Elasticsearch to identify documents, not as a normal doc-values field for sorting. Copy the business key to a separate `keyword` field, such as `product_id`, when indexing the document.

Example:

~~~json
{
  "product_id": "catalog-a:p-101",
  "title": "Tai nghe Bluetooth"
}
~~~

This field can both be sorted on and serve as a tie-breaker.

### 7.3. Tie-breakers must remain stable over time

A good tie-breaker must:

- Not change on document updates.
- Be unique across the entire result set.
- Have a `keyword`/`numeric` mapping suitable for sorting.
- Not be reused for a different document while old search sessions remain valid.

A tie-breaker creates deterministic order when preceding keys tie. However, if the index changes between pagination requests, a tie-breaker alone **does not create a consistent snapshot**. To hold the same dataset, combine PIT with `search_after`.

## 8. Pagination: from/size and search_after

### 8.1. Shallow pagination with from/size

Example: page 3, 20 results per page:

~~~json
{
  "from": 40,
  "size": 20,
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ]
}
~~~

This approach is simple for the first few pages. However, each shard must retain and process the hits needed for `from + size`, so cost increases as the offset deepens.

By default, Elasticsearch caps `from + size` using `index.max_result_window`, commonly 10,000. Raising this limit is not an optimal deep pagination strategy because it can increase memory and CPU usage on shards and coordinating nodes.

### 8.2. Why can from/size produce duplicates or omissions?

Suppose page 1 returned 20 documents. Before the client requests page 2, a new document is indexed or an existing document is updated, shifting the order. Hits change position:

- A previously seen document may reappear on page 2.
- An unseen document may shift past the boundary and be skipped.
- Changes to scores or sort fields can alter the ordering compared to the previous call.

A tie-breaker handles ties in sort keys on the same data state, but it does not prevent the index from changing. A snapshot is needed if the application wants to traverse a consistent result set.

### 8.3. search_after uses the last hit's sort values

`search_after` does not use page numbers. The client takes the `sort` array of the last hit on the current page and sends that exact array in the next request.

First page:

~~~json
{
  "size": 2,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ]
}
~~~

Suppose the last hit on page 1 returns:

~~~json
{
  "_id": "p-002",
  "sort": [100000, "p-002"]
}
~~~

Next page:

~~~json
{
  "size": 2,
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ],
  "search_after": [100000, "p-002"]
}
~~~

`search_after` values must match the exact order and types of the sort fields. Do not convert strings to numbers, drop `null` values, or pass only part of the array. If the sort includes `_score`, dates, or multiple fields, preserve every value completely.

### 8.4. search_after does not automatically create a snapshot

If the index keeps changing between page 1 and page 2, `search_after` does not guarantee a fixed result set. It only determines the continuation point based on sort values.

To achieve a consistent snapshot, use **Point in Time (PIT)** together with `search_after`.

## 9. PIT + search_after for stable deep pagination

### 9.1. What is PIT?

PIT preserves a consistent view of an index for a period of time. Subsequent search requests using the same PIT ID see the same data state, even if the index continues receiving new writes.

PIT is not a long-lived transaction and should not be kept open indefinitely. `keep_alive` is how long the PIT should remain open after a request; the application can extend it across subsequent pages. When finished traversing, close the PIT to free resources.

### 9.2. Opening a PIT

~~~http
POST /products/_pit?keep_alive=1m
~~~

The response returns a PIT ID. In the following examples, replace `PIT_ID_FROM_RESPONSE` with the actual ID.

### 9.3. First page with PIT

When searching with PIT, send the request to `/_search` without specifying the index in the URL:

~~~http
POST /_search
Content-Type: application/json

{
  "size": 2,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ]
}
~~~

A PIT search automatically includes an internal tie-breaker `_shard_doc` if the request does not declare it. This is a unique value per document within the PIT scope, keeping pagination order consistent at low cost. If a reproducible business order outside PIT is needed, still include a dedicated unique field such as `product_id`.

### 9.4. Next page

Take the `sort` array from the last hit of the previous response. Illustrative example:

~~~json
{
  "_id": "p-002",
  "sort": [100000, "p-002", 4294967298]
}
~~~

In the PIT example, the final element is `_shard_doc` added by Elasticsearch. Send back the **entire array**:

~~~http
POST /_search
Content-Type: application/json

{
  "size": 2,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "match_all": {}
  },
  "sort": [
    { "price_minor": "asc" },
    { "product_id": "asc" }
  ],
  "search_after": [100000, "p-002", 4294967298]
}
~~~

Do not fabricate or increment `_shard_doc`; copy the exact `sort` array. If the response returns a new PIT ID, use the latest ID for the next request.

### 9.5. Closing PIT

When traversal is complete:

~~~http
DELETE /_pit
Content-Type: application/json

{
  "id": "LATEST_PIT_ID"
}
~~~

Closing PIT early releases snapshot resources. If the client fails midway, PIT expires per `keep_alive`, though the application should still perform explicit cleanup.

### 9.6. Stable sorting with _score

Example lexical search by relevance, then date and ID:

~~~json
{
  "size": 20,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "created_at": "desc", "missing": "_last" },
    { "product_id": "asc" }
  ]
}
~~~

If multiple documents have the same `_score` and date, product ID breaks ties. PIT also provides internal `_shard_doc` to handle cases where all declared sort keys still tie.

Note: sorting by `_score` may require computing scores for candidates; if sorting solely by business fields, consider `track_scores: false` when returning scores is unnecessary. Measure on real queries instead of enabling every option by default.

## 10. Important practical sorting rules

### 10.1. track_scores

When sorting by a field, Elasticsearch does not necessarily need to compute and return `_score`. If the response needs scores despite field sorting, you can enable `track_scores: true`. If scores are not needed, avoid requesting unnecessary score computation.

### 10.2. track_total_hits

`track_total_hits` controls exact counting of total hits. It does not make sorting stable and does not replace PIT. For UIs that only need "are there more results?", you can fetch one extra hit or configure counting appropriately rather than always requesting exact totals on large indices.

### 10.3. search_after and the sort array must match

Every request within the same `search_after` session must keep:

- The same query logic.
- The same sort fields and directions.
- The same missing policy.
- The same `mode`, `nested`, `numeric_type`, and related `format`.
- The same PIT snapshot if consistency is required.
- The same parameters affecting scores, such as `now_millis` in script scoring.

If the sort changes between pages, the old `search_after` cursor no longer represents a valid continuation point.

### 10.4. Do not use _doc as a business sort

`_doc` is an internal order useful for tasks like throughput-optimized scrolling, but it does not represent a stable business order. Use explicit sort fields and tie-breakers for paginated UIs.

## 11. REST lab: multi-field sorting, missing values, and PIT

The lab uses a dedicated index, dummy documents, and the REST API. An HTTPS endpoint and API key with permissions to create indices, index documents, search, open/close PIT, and read mappings are required.

### 11.1. Preparation

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_search_sort_003"
~~~

Do not commit real API keys into Git, URLs, or logs. If an index with the same name already exists, choose another lab name instead of deleting unknown data.

### 11.2. Create mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": {
          "type": "text",
          "fields": {
            "raw": { "type": "keyword" }
          }
        },
        "price_minor": { "type": "long" },
        "created_at": { "type": "date" },
        "popularity": { "type": "long" },
        "rating": { "type": "scaled_float", "scaling_factor": 100 },
        "tags": { "type": "keyword" },
        "offers": {
          "type": "nested",
          "properties": {
            "seller": { "type": "keyword" },
            "price_minor": { "type": "long" },
            "active": { "type": "boolean" }
          }
        }
      }
    }
  }'
~~~

### 11.3. Index documents with and without fields

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-001?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-001",
    "title": "Tai nghe có dây",
    "price_minor": 500000,
    "created_at": "2026-11-20T10:00:00Z",
    "popularity": 10,
    "rating": 4.5,
    "tags": ["audio", "wired"],
    "offers": [
      { "seller": "A", "price_minor": 520000, "active": true },
      { "seller": "B", "price_minor": 490000, "active": false }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-002?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-002",
    "title": "Tai nghe Bluetooth cao cấp",
    "price_minor": 500000,
    "created_at": "2026-11-22T10:00:00Z",
    "popularity": 80,
    "rating": 4.8,
    "tags": ["audio", "bluetooth"],
    "offers": [
      { "seller": "A", "price_minor": 510000, "active": true },
      { "seller": "C", "price_minor": 505000, "active": true }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-003?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-003",
    "title": "Tai nghe thể thao",
    "price_minor": 500000,
    "popularity": 30,
    "rating": 4.2,
    "tags": ["audio", "sport"],
    "offers": []
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-004?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-004",
    "title": "Loa Bluetooth mini",
    "price_minor": 300000,
    "created_at": "2026-11-21T10:00:00Z",
    "rating": 4.9,
    "tags": ["audio", "portable"],
    "offers": [
      { "seller": "A", "price_minor": 310000, "active": true }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-005?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-005",
    "title": "Tai nghe gaming",
    "price_minor": 700000,
    "created_at": "2026-11-21T10:00:00Z",
    "popularity": 20,
    "rating": 4.6,
    "tags": ["audio", "gaming"],
    "offers": [
      { "seller": "D", "price_minor": 690000, "active": false }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-006?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-006",
    "title": "Tai nghe Bluetooth phiên bản khác",
    "price_minor": 500000,
    "created_at": "2026-11-22T10:00:00Z",
    "popularity": 80,
    "rating": 4.7,
    "tags": ["audio", "bluetooth"],
    "offers": [
      { "seller": "E", "price_minor": 515000, "active": true }
    ]
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

If all operations succeed, `_count` is expected to be **6**. Document `p-003` lacks `created_at`; `p-004` lacks `popularity`; `p-002` and `p-006` share the same price, date, and popularity to test the tie-breaker.

### 11.4. Sort price ascending, newest date first, ID ascending

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      { "price_minor": { "order": "asc" } },
      {
        "created_at": {
          "order": "desc",
          "missing": "_last"
        }
      },
      { "product_id": { "order": "asc" } }
    ],
    "_source": ["product_id", "price_minor", "created_at"],
    "size": 10
  }'
~~~

Expected order:

1. **p-004** — price 300,000.
2. **p-002** — price 500,000, date Nov 22, smaller product ID.
3. **p-006** — price 500,000, date Nov 22, larger product ID.
4. **p-001** — price 500,000, date Nov 20.
5. **p-003** — price 500,000, missing date so placed last in this price group.
6. **p-005** — price 700,000.

This example illustrates priority order: price decides first, date is compared only when prices tie, and ID resolves cases where both preceding keys tie.

### 11.5. Missing popularity pushed last

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      {
        "popularity": {
          "order": "desc",
          "missing": "_last"
        }
      },
      { "product_id": "asc" }
    ],
    "_source": ["product_id", "popularity"],
    "size": 10
  }'
~~~

`p-004` lacks `popularity` so it stands last. Other documents are ordered by descending popularity; ties are ordered by ascending `product_id`.

### 11.6. Sort by keyword title

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      { "title.raw": { "order": "asc" } },
      { "product_id": "asc" }
    ],
    "_source": ["product_id", "title"],
    "size": 10
  }'
~~~

Sorting on `title.raw` follows keyword term order. This is neither relevance ranking nor locale-aware natural language ordering. If the product requires language-specific collation, use an appropriate collation/sort solution instead of assuming keyword sort matches how humans order words.

### 11.7. Sort by cheapest active offer

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "sort": [
      {
        "offers.price_minor": {
          "order": "asc",
          "mode": "min",
          "missing": "_last",
          "nested": {
            "path": "offers",
            "filter": {
              "term": {
                "offers.active": true
              }
            }
          }
        }
      },
      { "product_id": "asc" }
    ],
    "_source": ["product_id", "offers"],
    "size": 10
  }'
~~~

Nested sort considers only active offers. `p-003` has no offers; `p-005` has only an inactive offer, so neither has an eligible sort value. Both documents are placed last via `missing: _last`; ID breaks ties among missing values.

### 11.8. Shallow pagination with from/size

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "from": 0,
    "size": 2,
    "query": { "match_all": {} },
    "sort": [
      { "price_minor": "asc" },
      { "product_id": "asc" }
    ]
  }'
~~~

Change `from` to 2 to fetch the next page in this static lab. In a changing index, two separate requests can still see different states.

### 11.9. PIT + search_after via REST API

Open PIT:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_pit?keep_alive=1m" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Copy `id` from the response into a variable:

~~~bash
export PIT_ID="PIT_ID_FROM_RESPONSE"
~~~

First page request:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 2,
    "pit": {
      "id": "'"$PIT_ID"'",
      "keep_alive": "1m"
    },
    "query": { "match_all": {} },
    "sort": [
      { "price_minor": "asc" },
      { "product_id": "asc" }
    ]
  }'
~~~

Take the exact `sort` array of the last hit in the response. Illustrative example:

~~~json
{
  "_id": "p-002",
  "sort": [500000, "p-002", 4294967298]
}
~~~

Use the entire array in the next request:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 2,
    "pit": {
      "id": "'"$PIT_ID"'",
      "keep_alive": "1m"
    },
    "query": { "match_all": {} },
    "sort": [
      { "price_minor": "asc" },
      { "product_id": "asc" }
    ],
    "search_after": [500000, "p-002", 4294967298]
  }'
~~~

The `_shard_doc` value in the example is illustrative only; do not invent this number. Copy the real `sort` array from the last hit. If Elasticsearch returns a new PIT ID, use the latest ID for the next request.

Close PIT when finished:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/_pit" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{"id":"'"$PIT_ID"'"}'
~~~

PIT holds snapshot resources in the cluster. Do not keep PITs open longer than needed; close them immediately once the client finishes or cancels traversal.

## 12. Java and Spring Data Elasticsearch integration

### 12.1. Multi-field sorting in Java

In Java, each sort option corresponds to a key in the list, preserving order. With the Elasticsearch Java API Client, requests can be built using the sort options for your client version. Pseudocode:

~~~java
var request = SearchRequest.of(s -> s
    .index("products")
    .query(q -> q.matchAll(m -> m))
    .sort(so -> so.field(f -> f
        .field("price_minor")
        .order(SortOrder.Asc)
    ))
    .sort(so -> so.field(f -> f
        .field("created_at")
        .order(SortOrder.Desc)
        .missing("_last")
    ))
    .sort(so -> so.field(f -> f
        .field("product_id")
        .order(SortOrder.Asc)
    ))
);
~~~

This is an illustrative example; builder overloads may differ across Java API Client versions. The key things to preserve are the order of sort clauses and how `missing` is represented.

### 12.2. search_after in the application

Application flow:

1. Open PIT and store the PIT ID in a server-side pagination context.
2. Send search requests with fixed query/sort.
3. Return results and a cursor built from the last hit's sort values.
4. The next request sends back the PIT ID and cursor.
5. Extend `keep_alive` as needed and update to the latest PIT ID.
6. Close PIT on completion or session expiration.

Do not trust arbitrary cursors from clients if they allow modifying sort values, PIT ID, or query filters. You can sign/encrypt cursors to ensure integrity and bind them to the user/tenant/session.

### 12.3. Spring Data Elasticsearch

Spring Data provides abstractions for `Sort`, `Pageable`, and `SearchHits`, though PIT/`search_after` support depends on the version. When stable deep pagination is required, you can use the Elasticsearch Java API Client directly in a repository adapter or native query APIs supported by your Spring Data version.

Inspect the actual JSON request sent, especially:

- Order of sort fields.
- Missing policy.
- Sort values in the response.
- PIT ID and `keep_alive`.
- `search_after` array.
- Tie-breaker and tenant filters.
- Precision of `date`/`date_nanos`.

Do not assume `Pageable` with `PageRequest.of(page, size)` automatically translates to PIT + `search_after`. Offset pagination and cursor pagination are two different mechanisms.

## 13. Performance and operations

### 13.1. Prefer fields with doc values

Sorting typically reads doc values. Numeric, date, and keyword fields usually enable doc values by default. Disabling doc values to save index space can prevent a field from being used in standard sorting/aggregations.

Do not sort on `text` fields via fielddata if a `keyword` multi-field can solve the problem. Fielddata can load large amounts of data into heap.

### 13.2. Keep the number of sort keys minimal

Each sort key adds comparison work and requires field value lookups. Use only the keys needed for UX:

- One primary key to meet the sorting requirement.
- One or two secondary keys if business rules require them.
- One final tie-breaker.

Avoid adding arbitrary extra sort keys as they complicate the API and increase cost.

### 13.3. Index sorting

Elasticsearch supports index sorting configured at index creation time. If workloads frequently sort in the exact same order, index sorting can help certain top-N queries terminate earlier or reduce sorting work.

However:

- Index sorting must be configured at index creation; it cannot be changed arbitrarily after data exists.
- It increases indexing/flush overhead and can affect write throughput.
- Query sort configurations must align with the index sort to gain the full benefit.
- You must benchmark on realistic read/write workloads.

Do not enable index sorting just because an endpoint offers many different sort options.

### 13.4. Deep pagination and result window limits

Use `from`/`size` for the first page and shallow pages. For deep pagination, prefer `search_after`; if a consistent snapshot is needed, combine with PIT.

Do not raise `index.max_result_window` to a very large number as a default way to handle deep pagination. Doing so forces each shard to retain more results and increases memory/CPU consumption.

### 13.5. Monitor shard and query latency

A sort can be slow if a field has high cardinality, data spans many shards, or the candidate query set is broad. Monitor:

- Search latency p50/p95/p99.
- Shard-level query time.
- Heap and GC.
- Number of hits sorted / candidate count.
- Proportion of deep pagination requests.
- Open PITs and lifetimes.
- Cursor/`search_after` error rates.
- Read load while indexing/merging occurs.

If the same sort query is slow on a single shard, check data distribution, mappings, and shard skew before increasing shard counts.

## 14. Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Sorting on `text` throws an error | Field lacks doc values | Use a `keyword` subfield |
| Documents missing prices unexpectedly appear first | Unspecified missing policy | Declare `missing: _last` or `_first` |
| Two documents swap positions across calls | Sort keys tie without a tie-breaker | Add a stable unique field |
| Duplicate or skipped results across pages | Index changed between requests | PIT + `search_after` |
| `search_after` returns repeated results | Sort array missing/misordered or query changed | Copy exact sort values and keep query/sort fixed |
| Multi-index search reports unmapped field | Some indices lack the field | Use `unmapped_type` and standardize schemas |
| Multi-index search fails on date type | Inconsistent `date`/`date_nanos` | Use `numeric_type` if suitable; fix templates |
| Nested sort picks wrong offer | Missing nested path/filter | Declare nested sort and filter |
| Multi-value price sorts incorrectly | `mode` does not match business rule | Choose appropriate `min`/`max`/`sum`/`avg` |
| Long title sort treated as missing | `keyword` subfield hit `ignore_above` | Adjust mapping or use a dedicated sort field |
| Deep pages are very slow | Large `from`/`size` offset | Switch to `search_after` |
| PIT expires mid-session | `keep_alive` too short or client failed to extend | Extend in time, handle cursor expired |
| Cursor fails when changing sort | Sort values no longer match query | Start a new pagination session |
| Relevance score sort is unstable | Tied scores with no tie-breaker | Add secondary field and use PIT for deep traversal |

### 14.1. Diagnostic sequence

1. Inspect the mapping to confirm the sort field has the right type and doc values.
2. Check whether documents actually have the field or are missing/`ignore_above`.
3. Run the query with one sort key, then add each subsequent key.
4. Verify priority order and missing policy.
5. Add a unique tie-breaker and inspect the returned `sort` array.
6. For deep pagination, switch to PIT + `search_after`.
7. Across multiple indices, verify `unmapped_type`/`numeric_type` and mapping consistency.
8. Use the Profile API when diagnosing, then re-benchmark without profiling enabled.

## 15. Self-check exercises

1. With sort `price asc`, `popularity desc`, `product_id asc`, which document property is compared first and when is the third key used?
2. Why are empty strings, `0`, and `false` not automatically treated as missing?
3. When should you use `missing: _first` versus `missing: _last`?
4. Why can a numeric sentinel such as `999999999` cause ordering bugs?
5. Distinguish `unmapped_type` from `numeric_type`.
6. A field contains multiple numeric values; explain the difference between `mode` `min`, `max`, `avg`, and `sum`.
7. Why does nested sort require `path` and potentially a nested `filter`?
8. Why is `_id` unsuitable as a sort tie-breaker; what field should be created instead?
9. Does a unique tie-breaker solve data changing between pages? Why?
10. When is `from`/`size` appropriate and when should you switch to `search_after`?
11. Why must `search_after` pass all sort values of the last hit?
12. What problem does PIT solve that standalone `search_after` does not?
13. Why does PIT need `keep_alive` and need to be closed when finished?
14. When sorting by `_score`, why should you still have a secondary sort key?
15. Design a sort query for ascending price, newest date first, missing dates at the end, and ascending ID as a tie-breaker.
16. An alias points to an index with `created_at: date` and an index with `created_at: date_nanos`; how do you handle this?
17. When is index sorting useful and what are its costs?
18. Design cursor pagination for a REST API so clients cannot arbitrarily tamper with PIT ID or `search_after` values.

## 16. Pre-release checklist

- [ ] Each sort field has an appropriate `numeric`/`date`/`keyword` mapping.
- [ ] `text` fields use a `keyword` subfield when sorting is required.
- [ ] Order of sort keys is documented per business priority.
- [ ] Every sort key has an explicit `asc`/`desc` direction.
- [ ] Potentially absent fields declare a `missing` policy.
- [ ] Empty strings, `0`, or `false` are not confused with missing.
- [ ] Custom missing values match field type and do not collide with real data ranges.
- [ ] Multi-valued fields use an appropriate `mode`.
- [ ] Nested sorts specify the exact `path`/`filter`.
- [ ] Multi-index searches specify `unmapped_type`/`numeric_type` when needed.
- [ ] Mappings between old/new indices are standardized via templates.
- [ ] A unique, stable `keyword`/`numeric` tie-breaker is present.
- [ ] `_id` is not used directly as a sort key.
- [ ] `from`/`size` is used only for shallow pages within reasonable limits.
- [ ] Deep pagination uses `search_after`.
- [ ] PIT is used when a consistent snapshot is needed.
- [ ] `search_after` copies the exact `sort` array from the last hit.
- [ ] PIT `keep_alive` is extended and closed on completion.
- [ ] Cursors are bound to the query, sort, and tenant/user permissions.
- [ ] Latency, heap, shards, and read/write workloads are benchmarked.
- [ ] Regression tests cover missing fields, tied values, and multi-index data.

## 17. Official references

- [Elasticsearch — Sort search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results): field sort, multi-field sort, missing, mode, nested, and sort values.
- [Elasticsearch — Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results): `from`/`size`, `search_after`, PIT, and deep pagination.
- [Elasticsearch — Point in Time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-open-point-in-time): opening a snapshot for search requests.
- [Elasticsearch — Close Point in Time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-close-point-in-time): releasing PIT.
- [Elasticsearch — Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values): columnar structures for sorting and aggregations.
- [Elasticsearch — Multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields): creating keyword subfields for text.
- [Elasticsearch — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested): mapping and querying nested objects.
- [Elasticsearch — Index sorting](https://www.elastic.co/docs/reference/elasticsearch/index-settings/sorting): optimizing certain sort patterns at index creation.

**Takeaway:** multi-field sorting is applied in priority order from left to right. The missing policy decides where documents without the field appear; a unique tie-breaker handles ties among earlier keys. For deep pagination on mutable data, use PIT + `search_after`, copy the exact sort values, and close PIT when finished.
