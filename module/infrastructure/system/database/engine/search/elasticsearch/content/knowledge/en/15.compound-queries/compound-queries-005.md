# Nested query, score_mode, and inner_hits

When a document contains an array of objects, search conditions sometimes must be satisfied **by the exact same element in the array**. The **`nested`** mapping type preserves the boundary of each object. A **`nested` query** searches inside those objects while returning the parent document. **`score_mode`** combines the scores of matching child objects; **`inner_hits`** reveals exactly which child objects caused the parent document to match.

This lesson belongs to the **Compound Queries** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects mappings, Query DSL, full-text search, relevance scoring, aggregations, query optimization, shard administration, and Java/Spring Data Elasticsearch.

After this lesson, you will be able to:
1. Distinguish between `object` and `nested` when querying arrays of objects.
2. Write queries where multiple conditions must match on the same element.
3. Use `score_mode` and `inner_hits` for their intended purposes.
4. Evaluate the cost of hidden Lucene documents and nested mapping limits.
5. Integrate nested models into Java/Spring Data Elasticsearch.

> Examples use Elasticsearch 8.19/9.x. Nested kNN queries have a specific limitation: only `score_mode: max` is supported per current documentation.

## 1. The problem: multiple objects where conditions must match the same object

A product has multiple seller offers:

```json
{
  "product_id": "camera-1",
  "title": "Máy ảnh du lịch",
  "offers": [
    {"seller": "alice", "region": "VN", "price": 500, "in_stock": false},
    {"seller": "bob", "region": "US", "price": 100, "in_stock": true}
  ]
}
```

A user wants to find an offer from Alice that is both in stock and priced under 400. **No offer satisfies these conditions.** Alice's offer costs 500 and is out of stock; Bob's offer is in stock, but the seller is not Alice.

If `offers` is mapped as a regular `object`, values can be indexed as independent sets:

```text
offers.seller   = ["alice", "bob"]
offers.price    = [500, 100]
offers.in_stock = [false, true]
```

A query for `seller=alice` AND `in_stock=true` AND `price<=400` can still match this document because each individual value exists somewhere in the array, even though they come from **two different offers**. This is a false positive.

### 1.1. Second document with a valid offer

```json
{
  "product_id": "camera-2",
  "title": "Máy ảnh mirrorless",
  "offers": [
    {"seller": "alice", "region": "VN", "price": 300, "in_stock": true},
    {"seller": "bob", "region": "US", "price": 450, "in_stock": false}
  ]
}
```

This document must be returned because the first offer satisfies all conditions within the same object.

### 1.2. Choosing a model

| Model | Behavior | Best suited for |
|---|---|---|
| `object` | Fields of an object array are indexed as independent values | Single objects or arrays not needing same-element constraints |
| `nested` | Each object is indexed as a separate hidden document, preserving boundaries | Object arrays requiring multi-attribute queries on the same element |
| `flattened` | The entire object uses a single field mapping with keyword semantics | Metadata with many dynamic keys and simple key/value queries |

`nested` increases the number of Lucene documents and query cost; use it only when element-level correlation must be preserved.

## 2. How nested works

With `object`, Elasticsearch indexes object array fields as multivalued fields. With `nested`, each nested object is indexed as a **separate hidden Lucene document** linked to the root document. The root document remains the unit returned in search hits.

For example, a product with three offers:

```text
Root document: camera-2
  |
  +-- nested offer #0: seller=alice, price=300
  +-- nested offer #1: seller=bob,   price=450
  +-- nested offer #2: seller=mai,   price=380

Lucene document count: 1 root + 3 nested = 4
```

A `nested` query has three main components:

- `path`: mapping path with type `nested`.
- `query`: Query DSL executed within the scope of the nested objects at that path.
- `score_mode`: how scores of matching nested objects are combined into the root score.

If at least one nested object matches, the query returns the root parent document. To inspect which child objects matched, use `inner_hits`.

## 3. Declaring the mapping

```http
PUT /catalog_nested_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": {"type": "keyword"},
      "title": {"type": "text"},
      "category": {"type": "keyword"},
      "offers": {
        "type": "nested",
        "properties": {
          "seller": {"type": "keyword"},
          "region": {"type": "keyword"},
          "price": {"type": "integer"},
          "in_stock": {"type": "boolean"},
          "description": {"type": "text"},
          "rating": {"type": "float"}
        }
      }
    }
  }
}
```

`offers` must be declared `type: nested` before indexing documents. `seller`/`region` use `keyword`, `price` uses a numeric type, `in_stock` uses `boolean`, and `description` uses `text`. You cannot change a mapping directly from `object` to `nested` on an active index; you must create a new index and reindex.

### 3.1. Checking the mapping

```http
GET /catalog_nested_lab/_mapping
```

The response should show `offers: {"type": "nested", ...}`. If `offers` is mapped as `object`, a `nested` query against this path will throw an error; create a new index with the right mapping and reindex the data.

## 4. Lab data: multiple offers on the same product

Index three products to verify element-level correlation:

```http
PUT /catalog_nested_lab/_doc/1?refresh=wait_for
{
  "product_id": "camera-1",
  "title": "Máy ảnh du lịch",
  "category": "camera",
  "offers": [
    {
      "seller": "alice",
      "region": "VN",
      "price": 500,
      "in_stock": false,
      "description": "Máy ảnh compact phổ thông",
      "rating": 4.1
    },
    {
      "seller": "bob",
      "region": "US",
      "price": 100,
      "in_stock": true,
      "description": "Máy ảnh mirrorless giá rẻ",
      "rating": 4.8
    }
  ]
}

PUT /catalog_nested_lab/_doc/2?refresh=wait_for
{
  "product_id": "camera-2",
  "title": "Máy ảnh mirrorless",
  "category": "camera",
  "offers": [
    {
      "seller": "alice",
      "region": "VN",
      "price": 300,
      "in_stock": true,
      "description": "Máy ảnh mirrorless dành cho du lịch",
      "rating": 4.7
    },
    {
      "seller": "bob",
      "region": "US",
      "price": 450,
      "in_stock": false,
      "description": "Máy ảnh compact chuyên nghiệp",
      "rating": 4.2
    }
  ]
}

PUT /catalog_nested_lab/_doc/3?refresh=wait_for
{
  "product_id": "lens-1",
  "title": "Ống kính chân dung",
  "category": "lens",
  "offers": [
    {
      "seller": "alice",
      "region": "VN",
      "price": 800,
      "in_stock": true,
      "description": "Ống kính chân dung khẩu lớn",
      "rating": 4.9
    },
    {
      "seller": "mai",
      "region": "VN",
      "price": 380,
      "in_stock": true,
      "description": "Ống kính zoom du lịch",
      "rating": 4.5
    }
  ]
}
```

`refresh=wait_for` makes documents immediately searchable after refresh in the lab. In high-throughput ingestion systems, avoid forcing a refresh on every document; use bulk ingestion and an appropriate refresh interval.

## 5. Nested query: conditions must hold on the same element

### 5.1. Find Alice's offers that are in stock and priced at most 400

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
          ]
        }
      }
    }
  }
}
```

**Expected result:** only product `camera-2`.

- `camera-1` does not match because Alice's offer costs 500 and is out of stock. Bob's offer is cheap and in stock, but the seller is not Alice.
- `camera-2` matches because Alice's offer costs 300 and is in stock.
- `lens-1` does not match because Alice's offer costs 800; Mai's offer costs 380, but the seller is not Alice.

All conditions sit inside **the same nested query** with `path: offers`. Therefore, Elasticsearch evaluates them against the same nested object.

### 5.2. Two separate nested queries can match two different elements

Do not write two independent `nested` clauses if the intent is that both conditions must apply to the same offer:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "nested": {
            "path": "offers",
            "query": {
              "term": {
                "offers.seller": "alice"
              }
            }
          }
        },
        {
          "nested": {
            "path": "offers",
            "query": {
              "term": {
                "offers.in_stock": true
              }
            }
          }
        }
      ]
    }
  }
}
```

This structure only requires at least one offer from Alice and at least one offer in stock. The two conditions can be satisfied by **two different offers**. Thus `camera-1` can still match: Alice has an offer (out of stock), and Bob has an offer (in stock).

If the same offer is required, place all conditions inside a single `nested` query as in section 5.1. Two independent `nested` queries are only right when the business rule genuinely allows conditions to span different elements.

### 5.3. Combining query and filter inside a nested scope

You can use `must` for relevance-scored conditions and `filter` for structural conditions:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "must": [
            {"match": {"offers.description": "mirrorless camera"}}
          ],
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
          ]
        }
      }
    }
  }
}
```

`must` runs a full-text query on each nested offer's description and contributes score. `filter` applies seller/stock/price constraints without contributing relevance score. Only offers satisfying both `match` and all `filter` clauses count as matching nested objects.

## 6. `inner_hits`: seeing which nested objects matched

A `nested` query returns only the root document by default. If the UI needs to display "why this product appeared" or show only the offers matching the filters, add `inner_hits`.

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
          ]
        }
      },
      "inner_hits": {
        "name": "matching_offers",
        "size": 5,
        "sort": [
          {"offers.price": {"order": "asc"}}
        ]
      }
    }
  }
}
```

The response has the following general structure:

```json
{
  "hits": {
    "hits": [
      {
        "_index": "catalog_nested_lab",
        "_id": "2",
        "_score": 0.0,
        "_source": {
          "product_id": "camera-2",
          "title": "Máy ảnh mirrorless",
          "offers": ["... all offers of the root document ..."]
        },
        "inner_hits": {
          "matching_offers": {
            "hits": {
              "total": {"value": 1, "relation": "eq"},
              "hits": [
                {
                  "_nested": {
                    "field": "offers",
                    "offset": 0
                  },
                  "_source": {
                    "seller": "alice",
                    "region": "VN",
                    "price": 300,
                    "in_stock": true,
                    "description": "Máy ảnh mirrorless dành cho du lịch"
                  }
                }
              ]
            }
          }
        }
      }
    ]
  }
}
```

This is a condensed response to illustrate the structure; metadata such as `_score`, `_nested`, and `total` depend on the query and version.

**Distinguish the two layers of data:**

- Outer `hits.hits` are the **root product documents**.
- Results inside `inner_hits.matching_offers.hits.hits` are the **nested offer objects** that matched the query.

`_nested.offset` indicates the object's position in the original array. With multi-level nesting, `_nested` metadata can be nested to describe the path and offset at each level.

### 6.1. Why do we need inner hits?

A product may contain 20 offers while only 2 offers satisfy the conditions. If only the root `_source` is returned, the frontend must re-filter the array itself, easily introducing discrepancies between search logic and display logic. Inner hits pinpoint the exact elements that caused the root document to match while letting you sort and limit them right in the search API.

Some use cases:

- Product pages: display only in-stock offers within budget.
- Recruiting profiles: return candidates along with job experiences matching filters.
- Review systems: return articles along with comments matching keywords.
- Catalogs: return products along with variants (color/size) meeting criteria.

## 7. Customizing inner hits

### 7.1. Main parameters

| Parameter | Effect |
|---|---|
| `name` | Name of the inner hit block in the response; useful when one query has multiple inner-hit definitions |
| `from` | Starting offset for retrieving inner hits per root hit |
| `size` | Maximum number of nested hits per root hit; defaults to 3 |
| `sort` | Sort order for nested hits; defaults to score |
| `_source` | Filters which fields are returned from the nested source |
| `highlight` | Highlights matching text snippets inside nested fields |
| `explain` | Returns detailed scoring breakdown for each inner hit |
| `fields` / `docvalue_fields` | Fetches fields suited for display or processing |
| `stored_fields` / `script_fields` | Additional data retrieval mechanisms when supported by mapping/use case |

### 7.2. Paginating inner hits

Root search `size` and `inner_hits` `size` are **two independent limits**:

```http
GET /catalog_nested_lab/_search
{
  "size": 10,
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.in_stock": true
        }
      },
      "inner_hits": {
        "name": "available_offers",
        "from": 0,
        "size": 2
      }
    }
  }
}
```

In this example:

- Root `size: 10` limits the response to at most 10 products.
- `inner_hits.size: 2` limits matching offers to at most 2 **per product**.
- `inner_hits.from` is the offer offset within each root hit, not the root product offset.

If there are many root hits, the total number of returned inner hits can be far larger than root `size`. Limit both `inner_hits.size` and root `size` to avoid huge responses.

### 7.3. Sorting nested hits

By default, inner hits are sorted by score. For filter-only queries, nested hits may lack meaningful scores; sort by a business field instead:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.in_stock": true
        }
      },
      "inner_hits": {
        "name": "cheapest_available",
        "size": 3,
        "sort": [
          {
            "offers.price": {
              "order": "asc"
            }
          },
          {
            "offers.rating": {
              "order": "desc"
            }
          }
        ]
      }
    }
  }
}
```

This sorts the **nested offers** inside each product hit. To sort the root products themselves by a nested field, configure a nested sort in the root `sort` block; inner-hit sorting does not change root hit order.

### 7.4. Source filtering and extraction cost

Nested documents do not have an independent `_source`. `_source` is stored on the root document; to return `_source` for each inner hit, Elasticsearch must read/parse the root source and extract the corresponding nested slice.

Consequently, many nested hits with large sources can slow down search latency. Follow these practices:

- Request only the fields actually needed.
- Cap `inner_hits.size`.
- Where suitable, disable inner-hit `_source` and use `docvalue_fields` for fields that have doc values.
- Avoid `highlight`/`explain` on all inner hits in high-traffic production queries unless necessary.
- Measure latency and response sizes using real data.

Example fetching only doc values without source extraction:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.seller": "alice"
        }
      },
      "inner_hits": {
        "name": "alice_offers",
        "size": 5,
        "_source": false,
        "docvalue_fields": [
          "offers.seller",
          "offers.region",
          "offers.price",
          "offers.in_stock"
        ]
      }
    }
  }
}
```

This approach requires fields that support doc values. Standard `text` fields do not have doc values by default; if full-text snippets are needed, use `highlight` or `_source` filtering as required.

### 7.5. Highlighting inside nested objects

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "match": {
          "offers.description": "mirrorless du lịch"
        }
      },
      "inner_hits": {
        "name": "matching_descriptions",
        "size": 3,
        "highlight": {
          "fields": {
            "offers.description": {}
          }
        }
      }
    }
  }
}
```

Highlights appear inside the inner hit corresponding to the nested description. Verify field/path names and highlighter settings when using Vietnamese analyzers or synonyms. The frontend must still escape HTML and treat highlighted fragments as untrusted content.

## 8. `score_mode`: combining scores from nested objects

A root document can have multiple matching nested objects. Each nested object gets its own score from the inner query. `score_mode` decides how those scores combine into the root document's `_score`.

Supported values:

| `score_mode` | How root score is computed from matching nested objects | Suitable meaning |
|---|---|---|
| `avg` (default) | Average score of all matching nested objects | Balances quality across matching child items |
| `max` | Highest score among matching nested objects | Only one really strong matching offer/comment/variant is needed |
| `min` | Lowest score among matching nested objects | Wants to reflect the weakest match among matched objects |
| `sum` | Sum of scores of matching nested objects | Multiple matching objects can boost the root higher |
| `none` | Ignores nested object scores; root gets 0 from the nested clause | Only cares about match condition, not child relevance |

Example full-text query on `description`:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "match": {
          "offers.description": "mirrorless camera"
        }
      },
      "score_mode": "max"
    }
  }
}
```

With `max`, the product is scored by its highest-scoring offer. This fits when user experience cares about the **best available offer**. With `sum`, a product with many matching offers can receive a larger score merely due to offer count, even if each individual offer is less relevant than the best offer on another product.

### 8.1. Illustrating score modes

Suppose the inner nested query produces these scores:

```text
Product A:
  offer 1 score = 2.0
  offer 2 score = 4.0
  offer 3 score = 1.0

Product B:
  offer 1 score = 3.0
```

| Mode | Product A | Product B |
|---|---:|---:|
| `avg` | 2.33 | 3.00 |
| `max` | 4.00 | 3.00 |
| `min` | 1.00 | 3.00 |
| `sum` | 7.00 | 3.00 |
| `none` | 0 (nested clause) | 0 (nested clause) |

These are synthetic numbers illustrating the aggregation math. Real scores are computed by the query engine, analyzers, term statistics, and similarity. Do not predict root document ordering solely from nested object counts.

### 8.2. Choosing score_mode by business logic

- **`avg`:** reasonable when you want the score to represent average quality across matching nested records. However, a single high-scoring nested object can be dragged down by several low-scoring matches.
- **`max`:** well suited for finding products with at least one highly relevant offer, articles with a top-matching comment, or profiles with a standout experience.
- **`sum`:** can reward documents with many matching nested records. Be cautious since documents with many elements gain a quantity advantage.
- **`min`:** used when the lowest score among matching records matters; uncommon for standard search ranking.
- **`none`:** when the nested query is purely a filter condition and child scores are unwanted. You can also place the nested query in `bool.filter` to express filter-only intent clearly.

If the nested query consists solely of `term`, `range`, and filter clauses, scores carry no ranking meaning. Don't waste effort tuning `score_mode`; use filter context and sort by business fields.

**Exception:** nested kNN queries only support `score_mode: max` per current documentation. When using vector search on nested vectors, check the exact API and version.

## 9. `must_not` and nested scope: a common trap

A common logical mistake is placing `must_not` **inside** a `nested` query and expecting it to exclude the entire root document if any nested object contains the forbidden value.

Suppose a document has comments:

```json
{
  "comments": [
    {"author": "kimchy"},
    {"author": "nik9000"}
  ]
}
```

The following nested query:

```http
GET /comments_lab/_search
{
  "query": {
    "nested": {
      "path": "comments",
      "query": {
        "bool": {
          "must_not": [
            {
              "term": {
                "comments.author": "nik9000"
              }
            }
          ]
        }
      }
    }
  }
}
```

can still return the root document because `kimchy`'s nested object satisfies the condition "author is not nik9000". The existence of another nested object by `nik9000` does not disqualify the root because another valid nested object matched.

If the goal is to **exclude root documents that have any comment by nik9000**, put the `nested` query inside `must_not` at the **root bool**:

```http
GET /comments_lab/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "nested": {
            "path": "comments",
            "query": {
              "term": {
                "comments.author": "nik9000"
              }
            }
          }
        }
      ]
    }
  }
}
```

Logic:

- The inner `nested` query finds root documents having at least one comment by `nik9000`.
- Root-level `must_not` excludes all of those root documents.
- Only root documents with zero comments by `nik9000` remain.

This rule is critical for comment moderation, blocklists, member-based access permissions, and any case requiring negation across **an entire array**.

## 10. Multi-level nesting

Elasticsearch supports nested fields inside nested fields. When querying a deeply nested path, wrap nested queries according to the mapping hierarchy.

Example mapping:

```http
PUT /drivers_nested_lab
{
  "mappings": {
    "properties": {
      "driver": {
        "type": "nested",
        "properties": {
          "last_name": {
            "type": "keyword"
          },
          "vehicles": {
            "type": "nested",
            "properties": {
              "make": {
                "type": "keyword"
              },
              "model": {
                "type": "keyword"
              }
            }
          }
        }
      }
    }
  }
}
```

Index a document:

```http
PUT /drivers_nested_lab/_doc/1?refresh=wait_for
{
  "driver": [
    {
      "last_name": "McQueen",
      "vehicles": [
        {"make": "Powell Motors", "model": "Canyonero"},
        {"make": "Miller-Meteor", "model": "Ecto-1"}
      ]
    },
    {
      "last_name": "Hudson",
      "vehicles": [
        {"make": "Mifune", "model": "Mach Five"}
      ]
    }
  ]
}
```

Find drivers who have a Powell Motors vehicle of model Canyonero:

```http
GET /drivers_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "driver",
      "query": {
        "nested": {
          "path": "driver.vehicles",
          "query": {
            "bool": {
              "filter": [
                {"term": {"driver.vehicles.make": "Powell Motors"}},
                {"term": {"driver.vehicles.model": "Canyonero"}}
              ]
            }
          },
          "inner_hits": {
            "name": "matching_vehicles"
          }
        }
      },
      "inner_hits": {
        "name": "matching_drivers"
      }
    }
  }
}
```

The outer query enters `driver`; the inner query enters `driver.vehicles`. Each level preserves the scope of its respective nested object. With multi-level mappings, do not skip the parent-level query when you must ensure a vehicle belongs to the selected driver.

## 11. Querying across multiple indices and `ignore_unmapped`

When searching across an alias spanning multiple indices, an older index might lack the `offers` nested path. By default, a `nested` query targeting a path not mapped as `nested` can return an error.

You can use:

```http
GET /catalog-all/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "ignore_unmapped": true,
      "query": {
        "term": {
          "offers.seller": "alice"
        }
      }
    }
  }
}
```

`ignore_unmapped: true` causes indices lacking that mapping path to be skipped—returning no documents from those indices for the nested clause—instead of throwing an error. This helps when querying across different index versions during migrations.

Do not enable it to mask unintended schema errors. If every index is supposed to have the nested path, an unmapped error is a signal to fix your templates/mappings. Silently ignoring it can lead to missing data in results.

## 12. Nested query, nested sort, and aggregations

This lesson focuses on nested queries and inner hits, though nested mappings frequently go hand-in-hand with sorting and aggregations on nested fields.

### 12.1. Sorting root documents by a nested field

To sort products by the **lowest price of an in-stock offer**, configure a nested sort path and filter:

```http
GET /catalog_nested_lab/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "offers.price": {
        "order": "asc",
        "mode": "min",
        "nested": {
          "path": "offers",
          "filter": {
            "term": {
              "offers.in_stock": true
            }
          }
        }
      }
    }
  ]
}
```

Without a nested sort context, Elasticsearch does not know which nested values to extract to sort the root documents. `mode: min` selects the lowest price among nested objects matching the nested filter. Cross-check with business logic; products with no in-stock offers may need special handling via missing sort value settings.

### 12.2. Aggregations in nested scope

To count offers per seller, switch the aggregation into the nested scope:

```http
GET /catalog_nested_lab/_search
{
  "size": 0,
  "aggs": {
    "offers_scope": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_seller": {
          "terms": {
            "field": "offers.seller"
          }
        }
      }
    }
  }
}
```

Nested aggregations count nested documents, not root products. If you need to step back up to the parent scope to count root products, you can use a `reverse_nested` aggregation. Clearly distinguish `doc_count` in nested scope from unique product counts.

## 13. Limits and operational cost of nested

### 13.1. Every nested object is a hidden Lucene document

One root document with 100 nested objects creates roughly 101 Lucene documents. Consequently:

- Index size and indexing cost grow with the number of nested objects.
- Updating a document may require reindexing the root along with its associated nested objects.
- Nested queries require internal joins between hidden docs and parent docs.
- Inner hits add work to locate and extract matched nested data.
- Too many nested objects on a single document can strain heap, memory, and query latency.

`nested` is suitable when the number of elements per root document is reasonably bounded and the application genuinely needs per-element correlation. If arrays contain tens or hundreds of thousands of records, consider splitting into separate indices with parent-child or a flat document design suited to the use case; parent-child also carries overhead and is not a default choice.

### 13.2. Mapping limits to monitor

Relevant settings:

| Setting | Meaning | Reference default |
|---|---|---|
| `index.mapping.nested_fields.limit` | Number of distinct nested mappings in an index | Version-dependent: 8.19 docs typically list 50; newer docs may list 100 |
| `index.mapping.nested_objects.limit` | Total nested JSON objects on a single root document across all nested fields | Usually 10000 |
| `index.mapping.nested_parents.limit` | Number of nested fields acting as parents of other nested fields | Version-dependent; check actual docs/settings |
| `index.mapping.depth.limit` | Object mapping depth | Usually 20 |

Do not rely on numbers from documentation for a different version. Check your index settings:

```http
GET /catalog_nested_lab/_settings?include_defaults=true
```

The nested fields limit counts **the number of nested mapping definitions**, not the number of nested objects per document. The nested objects limit caps how many child objects a single document can hold.

### 13.3. Kibana and visualization support

Nested fields can be searched via Elasticsearch Query DSL. Per current Elastic documentation, they are visible and searchable in Discover but cannot be used to build visualizations in Lens. If dashboards are a primary requirement, verify actual compatibility or create dedicated fields/aggregations for dashboards.

## 14. Optimizing nested queries and inner hits

1. **Map as nested only when correlation is needed.** If fields do not need to match the same element, regular `object` is lighter.
2. **Keep nested arrays bounded.** Validate payloads in the application and enforce caps on offers/comments/variants per document.
3. **Use `filter` for exact conditions.** `term`, `range`, and `exists` in filter context avoid unnecessary scoring.
4. **Choose `score_mode` intentionally.** If filtering only, put the nested query in `bool.filter` or set `score_mode: none`.
5. **Limit `inner_hits`.** The default of 3 is often enough for previews; set an appropriate size and avoid returning hundreds of objects per root hit.
6. **Filter `_source`.** Retrieve only the child fields needed for display; consider doc values where possible.
7. **Avoid bulk `highlight`/`explain`.** Enable them only when UX requires it.
8. **Cap root hits and page size.** Total inner hits can equal root hits multiplied by inner-hit size.
9. **Filter root documents first where applicable.** Use root `bool.filter` for category/status/tenant, then the nested clause for nested conditions.
10. **Measure with real data.** Track p95/p99 latency, CPU, heap, GC, index size, query profile, and average/max nested object counts.
11. **Do not use nested queries as general-purpose joins.** Elasticsearch does not offer arbitrary SQL joins; `nested` is a specialized model for objects embedded within the same root document.
12. **Re-evaluate the design if individual nested objects are updated constantly.** Because root `_source` is stored together, updating one part of a nested array still updates the root document.

### 14.1. Profiling a nested query

```http
GET /catalog_nested_lab/_search
{
  "profile": true,
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
          ]
        }
      },
      "inner_hits": {
        "size": 3
      }
    }
  }
}
```

Profile provides a breakdown of query time per shard. It adds overhead and produces large output, so use it only for controlled diagnostics or benchmarking rather than enabling it on every request.

## 15. Java and Spring Data Elasticsearch integration

### 15.1. Java model

You can represent the root document and nested offers with DTOs/records:

```java
import java.util.List;

public record ProductDocument(
    String productId,
    String title,
    String category,
    List<Offer> offers
) {}

public record Offer(
    String seller,
    String region,
    int price,
    boolean inStock,
    String description,
    float rating
) {}
```

Java types mirror the JSON shape; for Elasticsearch to treat `offers` as nested, the mapping still must be declared properly. Simply using `List<Offer>` in Java **does not automatically ensure** the Elasticsearch mapping is `nested`.

### 15.2. Spring Data Elasticsearch mapping

Example entity with annotations:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import java.util.List;

@Document(indexName = "catalog_nested_lab")
public class ProductDocument {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String productId;

    @Field(type = FieldType.Text)
    private String title;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Nested)
    private List<Offer> offers;

    // constructors, getters, setters
}

public class Offer {
    @Field(type = FieldType.Keyword)
    private String seller;

    @Field(type = FieldType.Keyword)
    private String region;

    @Field(type = FieldType.Integer)
    private Integer price;

    @Field(type = FieldType.Boolean)
    private Boolean inStock;

    @Field(type = FieldType.Text)
    private String description;

    @Field(type = FieldType.Float)
    private Float rating;

    // constructors, getters, setters
}
```

This is a simplified example. JSON field names and mappings must align with query paths (`offers.seller`, `offers.price`). If using records, naming strategies, or custom converters, verify the actual generated JSON before creating the index.

### 15.3. Query DSL in the application

The corresponding REST query is:

```json
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            {"term": {"offers.seller": "alice"}},
            {"term": {"offers.in_stock": true}},
            {"range": {"offers.price": {"lte": 400}}}
          ]
        }
      },
      "score_mode": "none",
      "inner_hits": {
        "name": "matching_offers",
        "size": 5
      }
    }
  }
}
```

The Java API Client provides builders for nested queries and inner hits; Spring Data Elasticsearch can use `NativeQuery`/`ElasticsearchOperations` depending on the release train. Since DSL builders vary across library versions:

- Keep sample JSON queries as integration test contracts.
- Verify that the builder used passes `path`, `query`, `score_mode`, and `inner_hits` accurately.
- Verify that responses contain both root hits and inner hits as expected.
- Do not filter arrays manually in Java and treat that as a nested query: application-side filtering cannot substitute for server-side conditions when accurate pagination, scoring, and totals are needed.

### 15.4. API response for the frontend

The backend can return a normalized structure:

```json
{
  "productId": "camera-2",
  "title": "Máy ảnh mirrorless",
  "matchingOffers": [
    {
      "seller": "alice",
      "region": "VN",
      "price": 300,
      "inStock": true
    }
  ]
}
```

The backend should map data from `inner_hits` into a dedicated DTO, avoiding forcing the frontend to parse the entire raw Elasticsearch response. Return only fields the user is authorized to view; nested data may contain supplier details or internal pricing.

## 16. Common pitfalls and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Nested query reports path is not nested | Mapping path is `object` or field is unmapped | Check `GET /{index}/_mapping`; create a new index with `type: nested` if needed |
| Query returns products even when conditions span different offers | Using regular `object` or splitting into separate `nested` clauses | Put all conditions targeting the same element into a single `nested` query |
| Root hit is right, but frontend shows all offers | Reading only root `_source` instead of `inner_hits` | Read `hits.hits[*].inner_hits` and map by the configured name |
| `inner_hits` is empty | No nested object satisfied the inner query | Check `path`, field names, data types, and query logic |
| `inner_hits` returns at most 3 objects | Default inner hit size is 3 | Increase `inner_hits.size` within controlled bounds |
| Parent score is always 0 | Using `score_mode: none` or filter-only query | Add scoring clauses if relevance is needed; if filtering only, sort by a business field |
| Parent ranking shifts when more nested objects are added | Using `sum` lets child scores accumulate | Try `max` or `avg`, and evaluate relevance on a test set |
| Nested query across multi-index alias reports unmapped path | Some index lacks the nested mapping | Standardize mappings or use `ignore_unmapped: true` if omission is intentional |
| `must_not` still returns roots containing a forbidden element | `must_not` is inside the nested query, allowing another nested object to match | Move the `nested` query into root-level `bool.must_not` |
| Multi-level nested matches wrong scope | Missing `nested` query at one level | Nest queries along each nested path in the mapping |
| Search is slow with many inner hits | Too many nested objects, source extraction, or large inner-hit size | Cap nested counts/inner hits, use source filtering, profile the query |
| Nested mapping limit exceeded | Too many distinct nested mappings | Consolidate/redesign schema; check version-specific limits |
| Document rejected due to nested object limit | Array has too many nested objects | Validate payloads, split documents, or rethink data model |
| Kibana Lens does not display nested fields as expected | Tool/version nested support limitations | Check Lens capabilities, create dedicated aggregations or denormalized fields |

### 16.1. Verification API set

```http
GET /catalog_nested_lab/_mapping
GET /catalog_nested_lab/_settings?include_defaults=true
GET /catalog_nested_lab/_count

GET /catalog_nested_lab/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.seller": "alice"
        }
      },
      "inner_hits": {
        "name": "alice_offers",
        "size": 5
      }
    }
  }
}
```

If mappings and queries look right yet results are wrong, check raw `_source`, data types, routing, aliases, and which indices an alias points to. With multiple indices having differing mappings, test each index individually before running alias-wide searches.

## 17. Self-check questions

**Question 1.** Why can a regular object array produce false positives when querying `seller=alice` and `in_stock=true`?  
*Answer:* Values can come from two different objects because object arrays are indexed as independent value sets.

**Question 2.** What problem does nested mapping solve?  
*Answer:* It preserves boundaries between individual objects in an array so multiple conditions can match on the same nested object.

**Question 3.** Which document type does a nested query return?  
*Answer:* The root parent document. To inspect matching nested objects, use `inner_hits`.

**Question 4.** What is the default `score_mode`?  
*Answer:* `avg`, the average score of matching nested objects.

**Question 5.** When should `score_mode: max` be used?  
*Answer:* When the quality of the single best-matching nested object determines parent relevance, such as the best offer or most relevant comment.

**Question 6.** What risk does `score_mode: sum` carry?  
*Answer:* Documents with many matching nested objects can gain higher scores simply due to object count.

**Question 7.** What is the default `inner_hits.size`?  
*Answer:* 3 nested/inner hits per root hit.

**Question 8.** Does `inner_hits.from` paginate root hits or nested hits?  
*Answer:* Nested hits within each root hit; root pagination is controlled separately by `from`/`size` on the search request.

**Question 9.** Why can source extraction for inner hits be expensive?  
*Answer:* Nested objects have no independent `_source`; Elasticsearch must read the root `_source` and extract the corresponding slice.

**Question 10.** To exclude all root documents containing at least one comment by a banned author, where should `must_not` be placed?  
*Answer:* At root `bool.must_not`, wrapping a `nested` query that searches for the banned author.

**Question 11.** If a field is currently `object`, can it be changed to `nested` on a live index?  
*Answer:* Types cannot be changed directly in place; create a new index with a nested mapping and reindex.

**Question 12.** What does a multi-level nested query require?  
*Answer:* Nested queries wrapped along each nested path, preserving parent/child object scopes.

**Question 13.** Should `ignore_unmapped: true` be enabled by default?  
*Answer:* No. Enable it only when querying across multiple indices where missing a nested path is intentional; otherwise, mapping errors should surface.

**Question 14.** What costs do nested mappings carry?  
*Answer:* Each nested object is a hidden Lucene document, increasing index size, indexing cost, and query cost.

## 18. Official references

1. [Nested field type — mapping and hidden Lucene documents](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested).
2. [Nested query — path, query, score_mode, ignore_unmapped](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query).
3. [Retrieve inner hits — options, pagination, sorting, and source](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-inner-hits).
4. [Nested in Elasticsearch 8.19 — version-specific limits](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/nested.html).
5. [Mapping limit settings — nested_fields and nested_objects limits](https://www.elastic.co/docs/reference/elasticsearch/index-settings/mapping-limit).
6. [Bool query — must, filter, must_not, should](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query).
7. [Joining queries — nested and parent/child](https://www.elastic.co/docs/reference/query-languages/query-dsl/joining-queries).
8. [Nested sorting — sort root by nested values](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results).
9. [Nested aggregations — aggregate within nested scope](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation).
10. [Reverse nested aggregation — step back to parent scope](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation).
11. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java).
12. [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Current Elastic documentation may vary across versions. Specifically verify nested mapping limits, nested kNN support, Kibana capabilities, and Java/Spring Data builders for your exact running release.

## 19. Cleaning up lab data

Run the following commands only in a lab environment you manage and after you no longer need the data:

```http
DELETE /catalog_nested_lab
DELETE /drivers_nested_lab
DELETE /comments_lab
```

These commands delete the indices and all documents inside them. Do not run them in production or on shared indices.
