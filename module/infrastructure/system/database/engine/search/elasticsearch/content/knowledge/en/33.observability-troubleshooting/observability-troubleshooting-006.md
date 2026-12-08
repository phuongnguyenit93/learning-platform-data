# Diagnosing query_shard_exception and Unexpected Search Results

## 1. Objectives and Scope

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch queries are distributed to the shards of the specified indices, data streams, or aliases. Each shard executes its portion of the query, and then the coordinating node merges the results and returns the response. Consequently, a search issue can stem from Query DSL syntax, mappings, data, shard state, index configuration, or how Elasticsearch analyzes and scores documents.

Two categories of incidents must be distinguished:

- **Queries failing during execution:** the request returns errors such as `query_shard_exception`, `search_phase_execution_exception`, or `all shards failed`. Some shard could not run its assigned query portion.
- **Queries succeeding with unexpected results:** the request succeeds yet returns zero hits, missing documents, extra documents, wrong sort order, incorrect aggregations, or unreasonable scores.

`query_shard_exception` is a shard-layer symptom, not a single root cause. Read `reason`, `caused_by`, `root_cause`, the index, and the specific shard. Common causes include sorting/aggregating on a `text` field without fielddata, querying numeric values against an incompatible field type, using an invalid `nested` query path, or targeting multiple indices with differing mappings.

This lesson uses a product index and a log data stream as examples. You will progress from error responses to mappings, field capabilities, analyzers, query validation, explain, and profile, then fix the query or redesign mappings in a controlled manner.

After this lesson, you will be able to:

1. Distinguish request parsing errors, shard execution errors, and valid responses with unexpected results.
2. Read `failed_shards`, `root_cause`, `caused_by`, and `_shards` in search responses.
3. Inspect indices, data streams, aliases, document counts, and shard states.
4. Use the Field Capabilities API and Get Mapping API to detect mapping mismatches.
5. Choose the right `term`, `match`, `range`, `nested`, sort, and aggregation for each field type.
6. Compare index analyzers and search analyzers using the Analyze API.
7. Use Validate Query, the Explain API, and the Profile API for their intended purposes.
8. Distinguish query semantics, filter context, `bool` clauses, and relevance scoring.
9. Resolve mapping conflicts across multiple indices without hiding errors behind `lenient` options.
10. Write a runbook that can reproduce, verify, and prevent search incidents.

## 2. Understanding Search Error Types

### 2.1. Errors at Different Stages

A search request passes through multiple stages:

```mermaid
flowchart TD
    A["Client sends Search request"] --> B["Parse request and Query DSL"]
    B -->|Syntax error| C["Parsing / validation error"]
    B -->|Valid| D["Resolve index, alias, data stream"]
    D --> E["Fan out to shard copies"]
    E -->|Shard cannot execute query| F["query_shard_exception"]
    E -->|Shard unavailable / timeout| G["Shard failure or timeout"]
    E -->|Execution succeeds| H["Collect hits and aggregations"]
    H --> I["Reduce, sort, score, and respond"]
    I --> J["Valid result but possibly unexpected"]
```

Not every search error is a `query_shard_exception`:

| Symptom | Meaning | First Step |
| --- | --- | --- |
| `parsing_exception` | Request body or Query DSL has invalid structure/syntax | Check JSON and query/aggregation placement. |
| `query_shard_exception` | A shard could not build or execute the query | Read `reason`, `caused_by`, field, and shard. |
| `search_phase_execution_exception` | Search phase failed; may wrap underlying shard errors | Read `root_cause` and `failed_shards`. |
| `all shards failed` | No queried shard returned a successful result | Identify common query/mapping error or shard availability issue. |
| `index_not_found_exception` | Target index, alias, or data stream does not exist | Verify target and ingestion destination. |
| `illegal_argument_exception` | Invalid parameter or setting in the request context | Read detailed message and check field/query options. |
| HTTP 200 with `_shards.failed > 0` | Request may have returned partial results | Do not treat response as complete; inspect shard failures. |
| HTTP 200, zero hits | Query is valid but no documents match, or target/range/field is wrong | Check target, count, mapping, field values, and query semantics. |

### 2.2. `query_shard_exception` and `all shards failed`

`query_shard_exception` describes an error where a shard cannot execute the query portion. Common cases:

- Sorting or `terms` aggregation on a `text` field without fielddata.
- Metric aggregation on a `text` field instead of numeric.
- Range query passing a value that cannot be converted to the field type.
- Query referencing a non-existent `nested` path or a field not mapped as `nested`.
- An index inside a wildcard/alias having an incompatible mapping compared to other indices.
- An aggregation placed in the wrong context, e.g., `reverse_nested` outside a `nested` aggregation.

`all shards failed` is a summary message indicating no shard in the request succeeded. Causes include queries incompatible with mappings, inactive shards, failed recoveries, or insufficient resources. Never assume the cluster is broken just from seeing `all shards failed`.

A search response may contain:

- `_shards.total`, `_shards.successful`, `_shards.skipped`, `_shards.failed`.
- `_shards.failures[]`: index, shard, node, and `reason`.
- `error.type`, `error.reason`, `error.root_cause[]`.
- `caused_by`: lower-level exception explaining the direct cause.

Truncated example response:

```json
{
  "error": {
    "type": "search_phase_execution_exception",
    "reason": "all shards failed",
    "root_cause": [
      {
        "type": "query_shard_exception",
        "reason": "Fielddata is disabled on [product_name]",
        "index": "products-000001",
        "shard": "0"
      }
    ]
  },
  "status": 400
}
```

This example illustrates structure and is not a fixed response across all versions. Exact messages and exception wrappers depend on operation, shard, and version.

### 2.3. Partial Results Do Not Mean a Correct Query

By default, the Search API allows returning partial results when shard requests time out or fail. When `allow_partial_search_results=true`, the response can contain hits from successful shards alongside a list of failed shards. When set to `false`, the request fails if any shard fails.

You can proactively require complete results during testing:

```http
GET /products/_search?allow_partial_search_results=false
{
  "query": {
    "match_all": {}
  }
}
```

This catches shard failures early in a test request. It does not fix mappings, recover shards, or make queries more compatible. In production, this choice depends on application requirements: whether the system tolerates partial results or must fail explicitly.

If deep debugging is needed, pass `error_trace=true` to inspect stack traces:

```http
GET /products/_search?error_trace=true
{
  "query": {
    "match_all": {}
  }
}
```

Enable stack traces only when debugging and protect responses/logs because they can expose class names, nodes, or internal details. Never use `error_trace` as a fix.

## 3. Isolation Workflow Before Modifying Queries

### 3.1. Capture the Original Request and Response

When encountering an issue from an application or Kibana:

1. Capture the exact request body sent by the client, not just the query string in source code.
2. Record the target index/data stream/alias, query parameters, routing, and execution timestamp.
3. Save the HTTP status, response body, `_shards`, and all `failed_shards`.
4. Note the Elasticsearch version, environment, and executing user/role.
5. If the request came from Kibana, use **Inspect → Request** to copy the actual request.

Do not modify the query before saving the original request. Changing multiple conditions simultaneously makes it hard to tell which change caused or fixed the issue.

### 3.2. Confirm the Target Exists

Verify that the index, alias, or data stream exists and points where data is stored:

```http
HEAD /products
GET /_resolve/index/products*
GET /_cat/indices/products*?v=true
GET /_data_stream
GET /_cat/aliases?v=true
```

If the target does not exist, check typos, wildcards, alias filters, data stream names, and where pipelines/ingest write documents. `ignore_unavailable=true` can ignore missing targets, but can also mask misconfigured targets; do not use it to assume complete data.

### 3.3. Confirm Data Exists

Zero hits can simply mean the index is empty or documents were written to a different index:

```http
GET /products/_count

GET /products/_search
{
  "size": 5,
  "sort": [
    {
      "_doc": "asc"
    }
  ],
  "query": {
    "match_all": {}
  }
}
```

If count is 0, check ingestion, write aliases, data streams, pipeline failures, and submission timestamps. If count is greater than 0 yet the query returns empty, proceed to checking fields and filter conditions.

### 3.4. Check Shard Status

```http
GET /_cluster/health?level=indices
GET /_cat/shards/products?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cluster/pending_tasks
```

An inactive primary shard prevents searches from running on that shard. If shards are `UNASSIGNED`, `INITIALIZING`, or failing recovery, address cluster/shard state separately. Use Allocation Explain when finding unassigned reasons:

```http
GET /_cluster/allocation/explain
{
  "index": "products",
  "shard": 0,
  "primary": true
}
```

A correctly mapped query still cannot return complete results if shards are unavailable. Conversely, a `green` cluster does not guarantee query semantics are right.

### 3.5. Check Logs and Resources When Errors Are Intermittent

If a query fails intermittently or only certain shards fail:

- Check Elasticsearch logs on the nodes executing those shards.
- Check heap pressure, circuit breakers, CPU, disk, and thread pool rejections.
- Compare errors by index, shard, node, and timestamp.
- Check concurrent recoveries, relocations, or node restarts.
- Check client, coordinating node, and shard request timeouts.

Do not increase timeouts or resource limits before identifying the bottleneck. Longer timeouts may just prolong failing requests and increase load.

## 4. Inspecting Mappings and Field Capabilities

### 4.1. Reading Field Mappings

```http
GET /products/_mapping
GET /products/_mapping/field/product_name
GET /products/_mapping/field/price
```

Mappings show whether a field is `text`, `keyword`, numeric, `date`, `object`, `nested`, geo, or another type. Queries must match the actual mapping, not just the data types in application DTOs or sent JSON.

Examples:

| Field Type | Common Use | Typical Queries/Operations |
| --- | --- | --- |
| `text` | Full-text search | `match`, `match_phrase`, `multi_match` |
| `keyword` | Exact match, filter, sort, terms aggregation | `term`, `terms`, `sort`, `terms` aggregation |
| `long`, `integer`, `double`, `scaled_float` | Numbers and metrics | `term`, `range`, `sum`, `avg`, `stats` |
| `date` | Timestamps and time ranges | `range`, date histogram, sort |
| `boolean` | True/false flags | `term`, filter |
| `object` | Standard JSON objects | Query by subfield; does not preserve relationships between array elements |
| `nested` | Arrays of objects preserving per-element field relationships | `nested` query/aggregation |
| `ip`, `geo_point`, `geo_shape` | IP addresses and spatial data | Type-specific queries |

### 4.2. Using the Field Capabilities API When Targeting Multiple Indices

An alias, wildcard, or data stream may span backing indices created at different times. A field with the same name may have different mappings across indices. Use the Field Capabilities API:

```http
GET /products-*/_field_caps?fields=product_name,price,created_at
GET /logs-app-*/_field_caps?fields=host.name,event.duration,@timestamp
```

Read:

- The type families appearing for the same field.
- `searchable`: whether the field is searchable in the corresponding indices.
- `aggregatable`: whether the field is aggregatable in the corresponding indices.
- `indices`: list of indices with a specific type family when conflicts exist.

If `price` is `long` in older indices but `keyword` in newer indices, a wildcard query may not execute uniformly. Updating the template for new data does not automatically alter mappings on older indices.

### 4.3. Existing Field Types Cannot Be Changed Arbitrarily

Elasticsearch does not allow changing the field type of an already mapped field directly, except for certain supported mapping parameters. For example, you cannot convert `text` to `keyword` or `keyword` to `long` with a simple mapping update.

Standard workflow:

1. Determine the correct type and identify invalid data.
2. Create a new index with the proper mapping.
3. Normalize data if needed.
4. Reindex data into the new index.
5. Verify counts, sample documents, queries, and aggregations.
6. Switch aliases/write aliases or data streams per your migration plan.

For data streams, follow proper backing-index/mapping migration procedures. Never directly edit backing indices or delete old indices just to silence exceptions.

### 4.4. Multi-fields and Keyword Limits

One field can be indexed simultaneously in multiple ways:

```json
{
  "mappings": {
    "properties": {
      "product_name": {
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
}
```

`product_name` serves full-text search; `product_name.keyword` serves exact matching, sorting, and aggregations. For strings exceeding `ignore_above`, values are not indexed into the `keyword` subfield, so sorting/aggregating may omit values even though `_source` retains the string.

If you add a multi-field after documents already exist, old documents will not automatically gain values in the new multi-field. Use update-by-query or reindex to backfill if required by the use case.

## 5. Query DSL Mistakes That Commonly Cause query_shard_exception

### 5.1. Sorting or Aggregating on a text Field

A `text` field is designed for full-text analysis. By default, it is not suited for exact-value sorting or `terms` aggregations. The following example can cause `all shards failed` with `Fielddata is disabled`:

```http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "products_by_name": {
      "terms": {
        "field": "product_name"
      }
    }
  }
}
```

If the mapping has a multi-field, use `product_name.keyword`:

```http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "products_by_name": {
      "terms": {
        "field": "product_name.keyword",
        "size": 20
      }
    }
  }
}

GET /products/_search
{
  "sort": [
    {
      "product_name.keyword": {
        "order": "asc"
      }
    }
  ]
}
```

Do not enable `fielddata: true` on a `text` field just to make a query run without evaluating memory impact. Fielddata can consume heavy heap. For sorting/aggregating on whole values, a `keyword` multi-field is usually the proper design.

### 5.2. Metric Aggregations on Non-Numeric Fields

`sum`, `avg`, `min`, `max`, and `stats` require appropriate numeric fields. If `price` is mapped as `text` or `keyword`, aggregations may fail or fail to produce numeric results as expected.

Inspect mapping and data first:

```http
GET /products/_mapping/field/price
GET /products/_field_caps?fields=price
GET /products/_search
{
  "size": 5,
  "_source": [
    "price"
  ],
  "query": {
    "exists": {
      "field": "price"
    }
  }
}
```

If the data represents numbers, the mapping should use an appropriate numeric type such as `long` or `scaled_float`. If the source sends numbers as strings, normalize at ingest/application and inspect failing documents. Query-time scripts converting strings to numbers can help during temporary investigations, but are costly and do not replace proper mappings.

### 5.3. Querying Values Incompatible with the Field Type

For example, `price` is mapped as `long` but the query sends a non-numeric string:

```http
GET /products/_search
{
  "query": {
    "range": {
      "price": {
        "gte": "not-a-number"
      }
    }
  }
}
```

The query can fail when the shard tries to convert the value to a numeric type. Fix the value to match the type instead of relying on `lenient` to hide bad inputs. For numeric fields, send JSON numbers:

```http
GET /products/_search
{
  "query": {
    "range": {
      "price": {
        "gte": 100,
        "lt": 500
      }
    }
  }
}
```

### 5.4. Confusing object with nested

An array of objects mapped as `object` flattens fields and loses per-element field relationships at index time. When conditions must match within the same array element, the mapping must be `nested` and the query must use `nested` context.

Example mapping:

```json
{
  "mappings": {
    "properties": {
      "items": {
        "type": "nested",
        "properties": {
          "sku": {
            "type": "keyword"
          },
          "quantity": {
            "type": "integer"
          }
        }
      }
    }
  }
}
```

Correct query:

```http
GET /orders/_search
{
  "query": {
    "nested": {
      "path": "items",
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "items.sku": "SKU-100"
              }
            },
            {
              "range": {
                "items.quantity": {
                  "gte": 2
                }
              }
            }
          ]
        }
      }
    }
  }
}
```

If the field is not mapped as `nested` yet the query specifies a `nested` path, Elasticsearch may report that the nested path does not exist. If the mapping is `nested` yet the query omits the `nested` context, results may not match as expected. Inspect mappings before editing the query.

### 5.5. Date Range Queries and Timezones

Inspect date mappings and formats:

```http
GET /logs-app-*/_mapping/field/@timestamp
GET /logs-app-*/_field_caps?fields=@timestamp
```

Range queries should use ISO-8601 timestamps with explicit timezones:

```http
GET /logs-app-*/_search
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-28T00:00:00Z",
        "lt": "2026-11-29T00:00:00Z"
      }
    }
  }
}
```

Using `lt` at the start of the next day avoids end-of-day millisecond ambiguities. When using dates without timezones, verify the timezones of the application, Kibana data view, and query. Elasticsearch stores dates as epoch values; differing displays often stem from timezone offsets rather than corrupted data.

With date math like `now-7d/d`, verify the request timestamp and applied timezone. When comparing against Kibana charts, check the time picker, data view time field, and additional filters.

### 5.6. Mapping Conflicts Across Multiple Indices

Suppose `events-000001` maps `event.duration` as `long` while `events-000002` maps the same field as `keyword`. Searching one index may succeed, while searching via wildcard may fail or skip data depending on the operation.

```http
GET /events-*/_field_caps?fields=event.duration
GET /events-*/_mapping/field/event.duration
```

Do not inspect only the newest index mapping. Check every backing index expanded by the alias, data stream, or wildcard. Standardize templates for new indices, then plan reindexing or alias cutovers for older indices.

## 6. Valid Queries Returning Incorrect Results

### 6.1. Using a term Query on text

`term` queries look up exact indexed terms without analyzing the query string. Searching a multi-word phrase on a `text` field with `term` can return zero hits even when those words appear in the text.

Not appropriate:

```http
GET /products/_search
{
  "query": {
    "term": {
      "product_name": "Wireless Keyboard"
    }
  }
}
```

For full-text search, use `match`:

```http
GET /products/_search
{
  "query": {
    "match": {
      "product_name": "Wireless Keyboard"
    }
  }
}
```

For exact matching on the `keyword` subfield, use `term`:

```http
GET /products/_search
{
  "query": {
    "term": {
      "product_name.keyword": "Wireless Keyboard"
    }
  }
}
```

### 6.2. Understanding operator and minimum_should_match

`match` defaults to the `OR` operator: matching any single query token allows a document to match. If all tokens must match, set `operator` to `and`:

```http
GET /products/_search
{
  "query": {
    "match": {
      "description": {
        "query": "wireless mechanical keyboard",
        "operator": "and"
      }
    }
  }
}
```

In a `bool` query, the default for `minimum_should_match` depends on whether `must` or `filter` clauses are present. When `bool` has `should` and no `must`/`filter`, at least one `should` clause must match by default. When `must` or `filter` is present, `should` acts only to boost scores and is not required to match. When business rules require a match, explicitly specify `minimum_should_match`.

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ],
      "should": [
        {
          "match": {
            "description": "wireless"
          }
        },
        {
          "match": {
            "description": "mechanical"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

### 6.3. Querying the Wrong Field

A document may hold the search term in a different field than the query targets. Use the Explain API to verify whether the query actually checks the intended field. For multi-field searches, verify `multi_match` fields, wildcard fields, and mappings:

```http
GET /products/_search
{
  "query": {
    "multi_match": {
      "query": "wireless keyboard",
      "fields": [
        "product_name^3",
        "description"
      ],
      "type": "best_fields"
    }
  }
}
```

A `^3` boost affects score only when the field matches; it cannot make a field searchable if the mapping/analyzer lacks matching tokens.

### 6.4. Filter Context vs. Score

`filter` restricts matching documents without computing relevance scores. `must` and `should` in query context contribute to scores. If results contain the expected documents in an unexpected order, check whether clauses are in `filter` vs. query context, along with boosts and sorts.

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "published"
          }
        },
        {
          "range": {
            "price": {
              "lte": 500
            }
          }
        }
      ],
      "must": [
        {
          "match": {
            "description": "wireless keyboard"
          }
        }
      ]
    }
  }
}
```

### 6.5. Sorting by Score vs. Field

If a request specifies sorting by `created_at`, Elasticsearch orders by timestamp; `_score` is no longer the primary sort key. If you want relevance score first with timestamp as a tie-breaker, specify both:

```http
GET /products/_search
{
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "created_at": "desc"
    }
  ]
}
```

If you strictly want the newest results, sort by date and do not interpret that order as relevance ranking.

## 7. Diagnosing Analyzers and Token Mismatches

### 7.1. Index Analyzer and Search Analyzer

For `text` fields, Elasticsearch analyzes content at index time and analyzes query text at search time. If the two flows emit different tokens, documents may fail to match even though `_source` contains the searched words.

Inspect the analyzer attached to a field:

```http
GET /products/_mapping/field/product_name
```

Run the Analyze API against a specific field:

```http
POST /products/_analyze
{
  "field": "product_name",
  "text": "Wireless KEYBOARDs"
}
```

You can also test a specified analyzer:

```http
POST /products/_analyze
{
  "analyzer": "standard",
  "text": "Wireless KEYBOARDs"
}
```

Compare tokens, positions, and offsets. Inspect lowercasing, stemming, stop-word filters, synonym filters, tokenizers, and `search_analyzer`. An analyzer might drop stop words or stem terms; overriding a query with a different analyzer can produce tokens that do not match indexed tokens.

### 7.2. Checking Synonyms and Phrases

If synonyms are not applying, verify the synonym set/analyzer is bound to the right field and loaded at the proper time. If `match_phrase` returns nothing, inspect token positions and word order after analysis; phrase queries require compatible token positions.

```http
POST /products/_analyze
{
  "field": "description",
  "text": "wireless keyboard"
}

GET /products/_search
{
  "query": {
    "match_phrase": {
      "description": {
        "query": "wireless keyboard",
        "slop": 0
      }
    }
  }
}
```

If gaps between words should be permitted, adjust `slop` per business needs. Do not increase `slop` arbitrarily, as doing so broadens matching results.

### 7.3. Checking Keyword Normalization

`keyword` fields are generally not tokenized into multiple terms. However, mappings can specify a normalizer to lowercase or standardize strings. `term` queries must match the indexed value after normalization. Use the Analyze API with the normalizer if you need to confirm normalization output.

## 8. Validate, Explain, and Profile Queries

### 8.1. Validate Query API

The Validate API checks whether a query is valid against target indices. Passing `rewrite=true` displays how the query rewrites into Lucene form:

```http
GET /products/_validate/query?rewrite=true&explain=true
{
  "query": {
    "match": {
      "product_name": {
        "query": "wireless keyboard",
        "operator": "and"
      }
    }
  }
}
```

This API helps detect query rewrites or structural errors before running full searches. Successful validation does not guarantee documents exist, contain matching tokens, or rank as expected.

### 8.2. Explain API for a Single Document

When you know the `_id` of a document that should match or is ranking strangely, call the Explain API with the same query:

```http
GET /products/_explain/product-1001
{
  "query": {
    "match": {
      "product_name": "wireless keyboard"
    }
  }
}
```

Read:

- `matched`: whether the document matches.
- `description`: summary explanation.
- `details`: clauses/terms contributing or failing to contribute to score.
- `value`: score or intermediate value.

If `matched=false` with `No matching clauses`, inspect tokenization, target search field, analyzer, and document contents. If `matched=true` yet score is low, inspect term frequency, inverse document frequency, field length, and boosts.

### 8.3. Profile API for Execution Timing

The Profile API provides detailed timing breakdowns for query components on each shard:

```http
GET /products/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "description": "wireless keyboard"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        }
      ]
    }
  }
}
```

Profile is a debugging tool that adds significant overhead and produces very large responses. It does not measure total network latency, queue wait time, or coordinating node shard-merge time. Use it to compare execution components, not as a final production latency measurement.

### 8.4. Explain and Profile Answer Different Questions

| Tool | Question Answered | Do Not Use To |
| --- | --- | --- |
| Validate Query | Is the query valid and what does it rewrite to? | Prove matching documents exist. |
| Explain | Why did a document match or fail to match, and how was its score computed? | Measure overall system latency. |
| Profile | Which query components spent time on shards? | Measure complete network/queue/coordinator latency. |
| `_field_caps` | Are field types and capabilities consistent across indices? | Inspect actual values in every document. |
| `_analyze` | What tokens does text produce? | Verify whether data was indexed into the right field. |

## 9. Checking Data and Ingestion When Hits Are Missing

### 9.1. Does the Field Exist and Hold Values?

A field appearing in a mapping does not mean every document has a value for it. Use an `exists` query:

```http
GET /products/_count
{
  "query": {
    "exists": {
      "field": "product_name"
    }
  }
}
```

If a field exists in the mapping yet no documents contain values, check ingestion pipelines, field renames, null handling, dynamic templates, and upstream data producers.

### 9.2. Inspecting Actual Values

For `keyword` fields, use a `terms` aggregation to inspect common values; for numeric fields, use `stats`:

```http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "top_status": {
      "terms": {
        "field": "status",
        "size": 20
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

If aggregations fail, check field types and `aggregatable` first. Do not run aggregations on unsuitable fields solely to inspect data.

### 9.3. Checking the Latest Document and Time Range

For logs/time-series data, a query may be empty because the time picker or range excludes the newest documents:

```http
GET /logs-app-*/_search
{
  "size": 1,
  "sort": [
    {
      "@timestamp": "desc"
    }
  ],
  "_source": [
    "@timestamp",
    "message",
    "service.name"
  ],
  "query": {
    "match_all": {}
  }
}
```

Compare the latest timestamp against the user's selected window. Check timezones, the Kibana data view time field, and late-arriving data.

### 9.4. Checking Ingestion Pipelines and Dynamic Mapping

If a field type was inferred incorrectly, the first document may have caused dynamic mapping to pick an unsuitable type. Inspect mappings of backing indices, component/index templates, and raw data before ingest.

When investigating pipelines:

```http
GET /_ingest/pipeline
GET /_index_template
```

In a lab environment or using sanitized fixtures, run ingest `_simulate` to inspect documents after each processor. Never put real secrets or PII payloads into logs or sharing tools outside data policies.

## 10. Relevance and Result Ordering

### 10.1. Separating Matching Issues from Ranking Issues

If expected documents do not appear, check:

- Whether target indices and shards are being searched.
- Whether the query targets the right field.
- Whether the field is indexed/searchable.
- Whether the analyzer emits expected tokens.
- Whether `bool` clauses, filters, and `minimum_should_match` exclude documents.

If documents appear but are ranked poorly, check:

- Whether a sort field overrides relevance scores.
- Whether field/query boosts are configured accurately.
- Whether `must`, `should`, and `filter` are used as intended.
- Whether a stable tie-breaker exists for equal scores.
- Whether document length and term frequency shift scores.

### 10.2. Using Explain to Understand Scores

BM25 scores can be influenced by boosts, term rarity (IDF), term frequency (TF), and field length. Do not compare raw scores across different queries as if they were probabilities.

Run the Explain API on unexpectedly high- or low-ranking documents and compare `details`. If a term is missing from the breakdown, the query may not be searching that field or the term may be absent from the index after analysis.

### 10.3. When to Use dfs_query_then_fetch?

By default, `query_then_fetch` computes scores using shard-local term/document frequencies. `dfs_query_then_fetch` gathers global term statistics before scoring, which can yield more consistent scores across shards at the cost of an extra network round-trip.

Try `dfs_query_then_fetch` only after confirming ranking is skewed by uneven term distributions across shards. It will not fix analyzer mismatches, wrong fields, mapping conflicts, or query logic bugs.

## 11. Hands-On: Reproducing and Fixing query_shard_exception

The lab uses dedicated indices without touching business data. Failing queries are intentionally created to inspect responses, then fixed by choosing the right field/query or confirming mappings.

### 11.1. Creating the Index and Mapping

```http
PUT /query-debug-lab-006
{
  "mappings": {
    "properties": {
      "product_name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "status": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "created_at": {
        "type": "date"
      },
      "items": {
        "type": "nested",
        "properties": {
          "sku": {
            "type": "keyword"
          },
          "quantity": {
            "type": "integer"
          }
        }
      }
    }
  }
}
```

Index two documents:

```http
PUT /query-debug-lab-006/_doc/p-1001
{
  "product_name": "Wireless Keyboard",
  "description": "Wireless mechanical keyboard with quiet switches",
  "status": "published",
  "price": 129.99,
  "created_at": "2026-11-28T10:00:00Z",
  "items": [
    {
      "sku": "SKU-100",
      "quantity": 3
    },
    {
      "sku": "SKU-200",
      "quantity": 1
    }
  ]
}

PUT /query-debug-lab-006/_doc/p-1002
{
  "product_name": "USB-C Hub",
  "description": "Compact adapter for laptop connectivity",
  "status": "draft",
  "price": 49.50,
  "created_at": "2026-11-27T08:30:00Z",
  "items": [
    {
      "sku": "SKU-300",
      "quantity": 2
    }
  ]
}

POST /query-debug-lab-006/_refresh
```

Verify baseline:

```http
GET /query-debug-lab-006/_count
GET /query-debug-lab-006/_mapping
GET /query-debug-lab-006/_field_caps?fields=product_name,product_name.keyword,status,price,created_at,items.sku
```

### 11.2. Reproducing Aggregation Errors on text

Intentionally failing query:

```http
GET /query-debug-lab-006/_search
{
  "size": 0,
  "aggs": {
    "names": {
      "terms": {
        "field": "product_name"
      }
    }
  }
}
```

Inspect `error.root_cause` or `failed_shards`. The expected cause is fielddata being disabled on the `text` field. Fix using the `keyword` subfield:

```http
GET /query-debug-lab-006/_search
{
  "size": 0,
  "aggs": {
    "names": {
      "terms": {
        "field": "product_name.keyword",
        "size": 10
      }
    }
  }
}
```

If older documents lack values in the `keyword` multi-field, backfill/reindex is needed. In this lab, the mapping was created upfront so both documents populate the subfield.

### 11.3. Distinguishing term and match

Try exact `term` on the `text` field:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "term": {
      "product_name": "Wireless Keyboard"
    }
  }
}
```

Results may be empty because `term` does not analyze the string into tokens like the analyzer did. Try `match`:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "match": {
      "product_name": "Wireless Keyboard"
    }
  }
}
```

And exact match on `keyword`:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "term": {
      "product_name.keyword": "Wireless Keyboard"
    }
  }
}
```

Compare `hits.total` and returned documents to observe the difference between full-text search and exact-value search.

### 11.4. Testing Numeric Fields

Try a `range` query with a non-numeric string:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "range": {
      "price": {
        "gte": "expensive"
      }
    }
  }
}
```

The request fails with a shard-level conversion error. Fix with numeric values:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "range": {
      "price": {
        "gte": 50,
        "lt": 150
      }
    }
  }
}
```

### 11.5. Querying Nested Fields with the Right Path

Find documents containing a single item that has both a specific SKU and quantity at least 2:

```http
GET /query-debug-lab-006/_search
{
  "query": {
    "nested": {
      "path": "items",
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "items.sku": "SKU-100"
              }
            },
            {
              "range": {
                "items.quantity": {
                  "gte": 2
                }
              }
            }
          ]
        }
      }
    }
  }
}
```

Then try changing `path` to `line_items` to observe the nested path error. Compare paths against the mapping before fixing.

### 11.6. Using Validate, Analyze, and Explain

```http
GET /query-debug-lab-006/_validate/query?rewrite=true&explain=true
{
  "query": {
    "match": {
      "description": {
        "query": "wireless keyboard",
        "operator": "and"
      }
    }
  }
}

POST /query-debug-lab-006/_analyze
{
  "field": "description",
  "text": "Wireless mechanical keyboard"
}

GET /query-debug-lab-006/_explain/p-1001
{
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  }
}
```

Record query tokens, `matched`, `description`, and score breakdown. Reuse the same query to compare across iterations.

### 11.7. Reproducing Cross-Index Mapping Conflicts

Create two indices sharing a field name with differing types:

```http
PUT /query-debug-events-000001
{
  "mappings": {
    "properties": {
      "event": {
        "properties": {
          "duration": {
            "type": "long"
          }
        }
      }
    }
  }
}

PUT /query-debug-events-000002
{
  "mappings": {
    "properties": {
      "event": {
        "properties": {
          "duration": {
            "type": "keyword"
          }
        }
      }
    }
  }
}

GET /query-debug-events-*/_field_caps?fields=event.duration
```

The Field Capabilities API reveals differing type families. This signals that templates and migrations must be standardized; it cannot be fixed by rewriting queries to accommodate every type across all indices.

### 11.8. Lab Pass Criteria

- Identify the cause of aggregation failures on `text` fields.
- Distinguish results between `term` and `match` queries.
- Fix `range` queries so values match numeric mappings.
- Write `nested` queries matching the mapped path and fields.
- Use Analyze, Validate, and Explain to verify results.
- Detect mapping conflicts via the Field Capabilities API.
- Explain why changing mappings on older indices typically requires reindexing.

## 12. Quick Troubleshooting Matrix

| Symptom/Exception | Common Cause | Checks | Remedy |
| --- | --- | --- | --- |
| `all shards failed` | Query incompatible with mapping, shard error, or missing resources | `failed_shards`, `root_cause`, CAT Shards, logs | Identify root error per shard; fix query/mapping or resolve shard issues. |
| `Fielddata is disabled` | Sort/aggregation on `text` | `_mapping`, `_field_caps` | Use `keyword` multi-field; enable fielddata only after evaluating heap impact. |
| Metric aggregation failure | `sum`/`avg` on `text`/`keyword` | Mapping and field capabilities | Use numeric mapping or normalize data/reindex. |
| `failed to create query` / format error | Query value incompatible with field type | Query body, mapping, `caused_by` | Send proper numeric/date/IP values; fix data source if input is malformed. |
| Nested path error | Query path missing or field not mapped `nested` | `_mapping` | Fix nested path or update mapping/reindex appropriately. |
| Wildcard search fails while single-index succeeds | Mapping conflict across indices | `_field_caps` across all targets | Standardize templates and reindex older indices. |
| `parsing_exception` | Invalid JSON/DSL structure | Request body and error location | Fix query/aggregation structure before inspecting data. |
| `index_not_found_exception` | Wrong target or data written elsewhere | `HEAD`, Resolve Index, aliases, data streams | Fix target or ingestion destination. |
| HTTP 200 with `_shards.failed > 0` | Partial results | `_shards.failures` | Do not treat as complete; inspect shard failures and partial results policy. |
| Zero hits | Empty index, wrong field, query semantics, or time range | `_count`, `exists`, `_mapping`, `_analyze` | Narrow down target → data → field → query. |
| `term` query returns empty on `text` | `term` does not analyze strings | Mapping and Analyze API | Use `match` for full-text or `keyword` subfield for exact match. |
| Missing documents in time range | Timezone, wrong timestamp, or time picker | Date mapping, latest document, data view | Use explicit timezone ranges and verify time field. |
| Right sort field, strange order | Wrong field type or sort overriding score | Mapping and request sort | Use proper `keyword`/numeric/date type; specify `_score` if needed. |
| Results present, wrong ranking | Analyzer, boost, `bool` logic, or BM25 | Explain API, query body | Fix fields/boosts/clauses; do not compare scores across different queries. |
| Slow query | Query plan, many shards, expensive clauses, or queue pressure | Profile, logs, node stats | Optimize query and separate execution time from queue/network time. |
| `too_many_buckets_exception` | Aggregation generates too many buckets | Aggregation tree and bucket limits | Lower cardinality/size, use composite aggregation, or paginate buckets. |
| `circuit_breaking_exception` | Request exceeds memory breaker | Logs, heap, request size, aggregations | Shrink memory footprint, split requests, and address capacity. |

Do not rely on `ignore_unavailable`, `lenient`, or partial results as permanent fixes. They can be helpful for diagnostics or intentional use cases, but can also silently hide skipped data.

## 13. Search Incident Runbook

### 13.1. When Receiving query_shard_exception

Follow in order:

1. **Preserve the request:** capture the raw request/response, target, timestamp, client, and version.
2. **Read root exception:** inspect `error.type`, `reason`, `root_cause`, `caused_by`, and `failed_shards`.
3. **Verify target:** `HEAD`/Resolve Index, aliases, data streams, and wildcard expansions.
4. **Check shards:** cluster health, CAT Shards, node logs, and recovery.
5. **Check mappings:** Get Mapping and Field Capabilities across all targets.
6. **Isolate the query:** simplify to `match_all`, then re-add clauses/aggregations/sorts incrementally to locate the failing part.
7. **Validate and Analyze:** verify query rewrites and tokenization.
8. **Fix at the right layer:** fix the query, normalize data, or migrate/reindex if mappings are wrong.
9. **Verify all shards:** re-run with `allow_partial_search_results=false` during testing.
10. **Regression test:** test other indices/backing indices in the same alias/data stream.

### 13.2. When the Request Succeeds with Wrong Results

1. Verify target and document count.
2. Use an `exists` query to verify fields hold values.
3. Inspect mappings and `searchable`/`aggregatable` flags.
4. Check index/search analyzers via the Analyze API.
5. Run the Explain API on a concrete document.
6. Verify `bool` clauses, `operator`, `minimum_should_match`, and `filter`.
7. Verify sort fields, `_score`, date ranges, and timezones.
8. Inspect ingestion pipelines, field renames, and data quality.
9. Use the Profile API only when locating execution bottlenecks.
10. Save the fixed request as a regression fixture.

### 13.3. Isolating Queries via Binary Search

For a long query with many clauses, narrow down the culprit step by step:

- Run `match_all` on the exact target to verify shards and target.
- Add the core query without aggregations/sorts.
- Add each `filter` or `must` clause.
- Add `should`/`minimum_should_match`.
- Add `sort`.
- Add aggregations one group at a time.
- Finally add highlighting, rescoring, runtime fields, or scripts if used.

If the query breaks immediately after adding a component, compare that component's field types and context. With multiple aggregations, test one aggregation at a time to identify the exact failing aggregation.

Never change mappings, index settings, and queries simultaneously during investigation. Each change should have clear before/after requests and verification results.

## 14. Prevention Checklist and Practice Exercises

### 14.1. Pre-Release Query Checklist

**Target and Shards**

1. Is the target index/alias/data stream correct?
2. Can wildcards expand to legacy or out-of-scope indices?
3. Are required primary shards active?
4. Does the application detect `_shards.failed` and partial results?

**Mapping and Data**

1. Are fields explicitly mapped before production indexing?
2. Are field types consistent across all backing indices?
3. Are `text`/`keyword`, numeric/`date`, and `nested`/`object` chosen properly?
4. Have multi-fields been backfilled for older documents if needed?
5. Do ingestion pipelines write expected fields and types?

**Query Semantics**

1. Are `term` (exact) and `match` (full-text) used appropriately?
2. Are `bool` `should`/`minimum_should_match` explicit?
3. Do `nested` queries specify valid paths?
4. Do date ranges include proper timezones and upper bounds?
5. Does `sort` unintentionally override relevance scores?

**Observability and Testing**

1. Are there test fixtures covering realistic data and edge cases?
2. Have Validate/Analyze/Explain been checked for critical queries?
3. Are shard failures, timeouts, and query latencies monitored?
4. Is Profile enabled only during debugging?
5. Are there regression tests for aliases/data streams spanning multiple generations?

### 14.2. Reinforcement Exercises

1. **Error taxonomy:** differentiate `parsing_exception`, `query_shard_exception`, `search_phase_execution_exception`, and `all shards failed` using sample responses.
2. **Partial results:** execute searches with `allow_partial_search_results` set to `true`/`false` and explain the difference.
3. **Text aggregation:** reproduce `Fielddata is disabled` and fix it with a `keyword` multi-field.
4. **Numeric mismatch:** construct a type-mismatched range query, read `caused_by`, and fix the input.
5. **Mapping conflict:** create two indices with `event.duration` in different types and use `_field_caps` to pinpoint the conflicting index.
6. **Analyzer:** compare index analyzer and search analyzer tokens when lowercasing/stemming/stop words are active.
7. **Nested:** index an object array, compare `object` vs. `nested` mappings, and write a query preserving SKU/quantity pairing.
8. **Bool semantics:** test `should` alongside `must`/`filter` with and without `minimum_should_match`.
9. **Explain:** inspect an unmatched document and a low-scoring document; explain the `details`.
10. **Profile:** compare a query before and after adding aggregations and identify time-consuming components.
11. **Date range:** query one day's data in UTC vs. business timezone and explain the discrepancy.
12. **Runbook:** write an incident report detailing symptom, request, root cause, fix, verification, and regression prevention.

**Completion criteria:** the learner can read root causes in shard failures, spot mapping/query mismatches, explain missing hits or incorrect ordering, and properly use Validate, Analyze, Explain, and Profile to verify fixes.

## 15. Official References

- [Elastic — Troubleshoot searches](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-searches)
- [Elastic — Fix error: All shards failed](https://www.elastic.co/docs/troubleshoot/elasticsearch/all-shards-failed)
- [Elastic — Fix error: Failed to parse field](https://www.elastic.co/docs/troubleshoot/elasticsearch/failed-to-parse-field-of-type)
- [Elastic — Run a search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search)
- [Elastic — Get field capabilities API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-field-caps)
- [Elastic — Mapping in Elasticsearch](https://www.elastic.co/docs/manage-data/data-store/mapping)
- [Elastic — Update field mappings API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-mapping)
- [Elastic — Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis)
- [Elastic — Troubleshoot search relevance](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-search-relevance)
- [Elastic — Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)

Responses, exception types, and API options may vary by version. Verify documentation for your running Elasticsearch version and retain actual responses in incident reports. A query is considered fixed only when it executes cleanly across all intended targets without unexpected shard failures and results are verified against sample data.
