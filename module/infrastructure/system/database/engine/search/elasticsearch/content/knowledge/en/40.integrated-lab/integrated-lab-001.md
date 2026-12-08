# Building Product Search with Vietnamese, Filters, and Aggregations

This hands-on lab builds a product search feature for an online store using Elasticsearch. Users can search by Vietnamese product name or description, enter queries with or without diacritics, use synonyms, filter by category/brand/price range, and view facets to narrow down results.

The lab uses a single product index with deliberate mapping, separate analyzers for index time and search time, multi-fields keeping both accented text and a diacritic-folded version, and aggregations serving filters. At the end of the lab, you will verify results with sample queries and evaluate ranking quality using labeled data.

## 1. Objectives and Architecture

After completing this lab, you can:

- Create an index with explicit mapping for name, description, SKU, brand, category, price, stock status, and rating.
- Tokenize Vietnamese text, normalize lowercase, and support accent-insensitive queries.
- Expand queries with a synonym graph at search time.
- Combine full-text search with filters that do not affect relevance scores.
- Build facets by brand, category, and price range.
- Distinguish query filters from `post_filter` to understand how they affect aggregations.
- Paginate results and use PIT + `search_after` when deep, stable pagination is needed.
- Test ranking quality with `_rank_eval` and a small set of relevance judgments.

Lab data flow:

~~~mermaid
flowchart LR
    U["User"] --> Q["Vietnamese query"]
    Q --> A["Search analyzer"]
    A --> S["Query DSL"]
    D["Catalog JSON"] --> I["Index analyzer"]
    I --> ES[("Elasticsearch products-vi-lab")]
    S --> ES
    ES --> H["Ranked hits"]
    ES --> F["Facets / Aggregations"]
    H --> UI["Results page"]
    F --> UI
~~~

## 2. Scenario and Data

The store has the following product groups: phones, laptops, fashion, and accessories. A product document has the following attributes:

| Field | Meaning | Search Usage |
|---|---|---|
| `sku` | Unique product code | Exact match |
| `name` | Vietnamese product name | Full-text, exact sort |
| `description` | Product description | Full-text |
| `brand` | Brand | Filter, terms aggregation |
| `category_id` | Stable category code | Filter, terms aggregation |
| `category_name` | Category name | Display and analysis |
| `price_vnd` | Selling price in VND | Range filter, range aggregation, sort |
| `rating` | Average review score | Sort or statistics |
| `in_stock` | Whether the item is in stock | Filter |
| `is_active` | Whether the product is allowed to be displayed | Mandatory filter |
| `tags` | Product tags | Filter or terms aggregation |
| `created_at` | Creation/update timestamp | Time-based filter |

Prices are stored as integer VND to avoid floating-point rounding errors when filtering price ranges. If the business uses currency units smaller than VND or multiple currencies, store the amount and currency separately, or use a numeric type with a defined scale.

## 3. Environment Preparation

You need a running Elasticsearch instance and permissions to create indices, write/read documents, search, and call the Rank Evaluation API. You can operate via Kibana Dev Tools or send HTTP requests with curl.

Set the endpoint and API key in terminal environment variables:

~~~bash
export ES_URL="https://localhost:9200"
export ES_API_KEY="REPLACE_WITH_API_KEY"
export ES_CA_CERT="/path/to/http_ca.crt"
~~~

Example API call with TLS verification:

~~~bash
curl --cacert "$ES_CA_CERT" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  "$ES_URL/"
~~~

If using Kibana Dev Tools on an authenticated cluster, you can run the Console requests below directly. Do not put API keys into lab files, source control, or shared command history. Do not disable TLS verification in production environments to work around certificate errors.

The lab uses common Elasticsearch APIs across the 8.x/9.x branches. Use syntax appropriate for your cluster's major version; check the exact version's API documentation when differences arise.

## 4. Designing Analyzers for Vietnamese

Elasticsearch does not automatically understand all lexical characteristics of Vietnamese merely by naming an analyzer `vietnamese`. The lab uses a foundational, easy-to-verify configuration that requires no plugins:

- `standard` tokenizer splits tokens at word boundaries and punctuation.
- `lowercase` normalizes uppercase/lowercase letters.
- `asciifolding` creates accent-stripped variants so users typing without diacritics can still find accented content.
- `synonym_graph` expands multi-word synonyms at search time.

For example, `điện thoại` and `smartphone` are treated as equivalent terms in the synonym list. Synonym graph fits a search analyzer because it handles multi-token synonyms. There is no need to put synonyms into the index analyzer; this approach lets you update synonym rules without reindexing all documents.

### Vietnamese Tokenization Limitations

Vietnamese writes syllables separated by spaces; a single concept can consist of multiple syllables. The standard tokenizer splits on whitespace, so `điện thoại` becomes two tokens. This configuration is sufficient for practicing full-text and phrase synonyms, though it is not a specialized Vietnamese word segmenter.

For real products, test important queries using the Analyze API. If you need compound-word recognition, semantic variants, or domain-specific word segmentation, consider preprocessing with a Vietnamese word segmenter at the ingest/query layer or a verified analyzer/plugin. Keep preprocessing rules consistent between index time and search time.

### Creating the Analyzer and Mapping

Create the `products-vi-lab` index:

~~~http
PUT /products-vi-lab
{
  "settings": {
    "analysis": {
      "filter": {
        "vi_synonyms": {
          "type": "synonym_graph",
          "synonyms": [
            "điện thoại, smartphone",
            "máy tính xách tay, laptop",
            "áo thun, áo phông"
          ]
        }
      },
      "analyzer": {
        "vi_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase"
          ]
        },
        "vi_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "vi_synonyms"
          ]
        },
        "vi_folded_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        },
        "vi_folded_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "asciifolding",
            "vi_synonyms"
          ]
        }
      },
      "normalizer": {
        "vi_keyword": {
          "type": "custom",
          "filter": [
            "lowercase",
            "asciifolding"
          ]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "sku": {
        "type": "keyword",
        "normalizer": "vi_keyword"
      },
      "name": {
        "type": "text",
        "analyzer": "vi_index",
        "search_analyzer": "vi_search",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded_index",
            "search_analyzer": "vi_folded_search"
          },
          "keyword": {
            "type": "keyword",
            "normalizer": "vi_keyword",
            "ignore_above": 256
          }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "vi_index",
        "search_analyzer": "vi_search",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded_index",
            "search_analyzer": "vi_folded_search"
          }
        }
      },
      "brand": {
        "type": "keyword",
        "fields": {
          "normalized": {
            "type": "keyword",
            "normalizer": "vi_keyword"
          }
        }
      },
      "category_id": {
        "type": "keyword"
      },
      "category_name": {
        "type": "text",
        "analyzer": "vi_index",
        "search_analyzer": "vi_search",
        "fields": {
          "keyword": {
            "type": "keyword",
            "normalizer": "vi_keyword"
          }
        }
      },
      "price_vnd": {
        "type": "long"
      },
      "rating": {
        "type": "half_float"
      },
      "in_stock": {
        "type": "boolean"
      },
      "is_active": {
        "type": "boolean"
      },
      "tags": {
        "type": "keyword",
        "fields": {
          "normalized": {
            "type": "keyword",
            "normalizer": "vi_keyword"
          }
        }
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

Explanation of decisions:

- `name` keeps accented tokens; `name.folded` serves accent-insensitive queries.
- `name.keyword` is a subfield for sorting or exact match, not for full-text.
- `description` uses the same index/search analyzer pair as name and has a `description.folded` subfield to search descriptions when users enter text without diacritics.
- `brand` keeps the original display label; subfield `brand.normalized` serves case- and accent-insensitive filtering. Terms aggregation on `brand` preserves the original labels.
- `tags` keeps original labels for facet display; subfield `tags.normalized` is used for case-/accent-insensitive filtering.
- `category_id` uses a stable code independent of how category names are written.
- `price_vnd` is `long` for filtering and computing price bands.
- `dynamic: strict` rejects fields outside the schema, helping detect malformed payloads immediately during ingestion.

`asciifolding` can make differently accented strings look identical. Therefore, keeping the accented `name` field alongside `name.folded` allows queries to prioritize the accented version while still having an unaccented fallback path. For SKU and brand, the normalizer enables case- and accent-insensitive matching in the configured keyword fields.

If a synonym rule has invalid syntax, the analyzer might fail to create or the index might fail to open. Test rules in a staging environment before deploying to a production index. The lab's synonym set is only a small example; real lists need to be managed and reviewed in the context of the product catalog.

## 5. Testing Analyzers Before Ingestion

The Analyze API shows how a string is split into tokens. Test both index and search analyzers:

~~~http
POST /products-vi-lab/_analyze
{
  "analyzer": "vi_index",
  "text": "Điện thoại thông minh Nova X"
}
~~~

~~~http
POST /products-vi-lab/_analyze
{
  "analyzer": "vi_search",
  "text": "smartphone"
}
~~~

Test the unaccented variant:

~~~http
POST /products-vi-lab/_analyze
{
  "analyzer": "vi_folded_search",
  "text": "dien thoai thong minh"
}
~~~

Conceptually expected results:

- Tokens are normalized to lowercase.
- The folded analyzer produces unaccented tokens corresponding to Vietnamese content.
- The search analyzer with synonym graph can generate additional synonym tokens at appropriate positions/token paths.
- Multi-word strings are still analyzed token by token rather than turned into a single token.

Do not hardcode expectations to a specific token output before running on the exact cluster version. When debugging a query that does not match, compare index-time and search-time analyzer outputs before changing boosts or writing complex queries.

## 6. Loading Product Data with the Bulk API

The Bulk API accepts NDJSON: each action metadata object and each source document sits on its own line. The final line of the request must also end with a newline.

~~~http
POST /_bulk?refresh=wait_for
{ "index": { "_index": "products-vi-lab", "_id": "p-001" } }
{ "sku": "NV-X100", "name": "Điện thoại thông minh Nova X100", "description": "Điện thoại 5G màn hình OLED, camera độ phân giải cao và pin dùng cả ngày.", "brand": "Nova", "category_id": "phones", "category_name": "Điện thoại", "price_vnd": 15990000, "rating": 4.7, "in_stock": true, "is_active": true, "tags": ["smartphone", "5g", "android"], "created_at": "2026-10-10T08:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-002" } }
{ "sku": "NV-LITE5", "name": "Điện thoại Nova Lite 5G", "description": "Smartphone phổ thông, hỗ trợ 5G, camera kép và sạc nhanh.", "brand": "Nova", "category_id": "phones", "category_name": "Điện thoại", "price_vnd": 8990000, "rating": 4.4, "in_stock": true, "is_active": true, "tags": ["smartphone", "5g", "budget"], "created_at": "2026-10-15T09:30:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-003" } }
{ "sku": "OR-GAME16", "name": "Laptop Orion Gaming 16", "description": "Máy tính xách tay chơi game, GPU rời, RAM 32GB và màn hình tần số quét cao.", "brand": "Orion", "category_id": "laptops", "category_name": "Laptop", "price_vnd": 32990000, "rating": 4.8, "in_stock": true, "is_active": true, "tags": ["laptop", "gaming", "32gb"], "created_at": "2026-09-21T10:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-004" } }
{ "sku": "OR-AIR14", "name": "Máy tính xách tay Orion Air 14", "description": "Laptop văn phòng mỏng nhẹ, SSD 1TB và pin thời lượng dài.", "brand": "Orion", "category_id": "laptops", "category_name": "Laptop", "price_vnd": 21990000, "rating": 4.6, "in_stock": true, "is_active": true, "tags": ["laptop", "office", "lightweight"], "created_at": "2026-09-25T11:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-005" } }
{ "sku": "MO-TEE01", "name": "Áo thun cotton Basic", "description": "Áo thun cotton mềm, thoáng khí, phù hợp mặc hằng ngày.", "brand": "Mộc", "category_id": "fashion", "category_name": "Thời trang", "price_vnd": 199000, "rating": 4.3, "in_stock": true, "is_active": true, "tags": ["áo thun", "cotton", "basic"], "created_at": "2026-08-12T07:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-006" } }
{ "sku": "RW-SPORT", "name": "Áo phông thể thao Runway", "description": "Áo phông nhẹ, co giãn và thoát mồ hôi cho hoạt động ngoài trời.", "brand": "Runway", "category_id": "fashion", "category_name": "Thời trang", "price_vnd": 349000, "rating": 4.5, "in_stock": true, "is_active": true, "tags": ["áo phông", "sport", "running"], "created_at": "2026-08-20T07:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-007" } }
{ "sku": "WV-BT01", "name": "Tai nghe Bluetooth Wave Pro", "description": "Tai nghe không dây chống ồn, pin 30 giờ và kết nối Bluetooth.", "brand": "Wave", "category_id": "accessories", "category_name": "Phụ kiện", "price_vnd": 1290000, "rating": 4.2, "in_stock": true, "is_active": true, "tags": ["bluetooth", "audio", "wireless"], "created_at": "2026-07-10T06:00:00Z" }
{ "index": { "_index": "products-vi-lab", "_id": "p-008" } }
{ "sku": "NV-X100-BL", "name": "Điện thoại Nova X100 màu xanh", "description": "Phiên bản màu xanh của điện thoại Nova X100, hiện tạm hết hàng.", "brand": "Nova", "category_id": "phones", "category_name": "Điện thoại", "price_vnd": 16190000, "rating": 4.6, "in_stock": false, "is_active": true, "tags": ["smartphone", "5g", "blue"], "created_at": "2026-10-18T12:00:00Z" }
~~~

The dataset has 8 products across 4 categories, including one out-of-stock product to test filters. After running the Bulk API, inspect the response:

- `errors` must be `false`.
- Every item must have a 2xx status.
- If `errors` is `true`, read each item's error; Bulk HTTP 200 does not mean every document was indexed successfully.

The `refresh=wait_for` parameter makes newly written data searchable after the next refresh. Use this only in the lab so query results appear immediately; do not add `refresh=true` to every production ingest batch because frequent refreshes degrade indexing performance.

Check the document count:

~~~http
GET /products-vi-lab/_count
~~~

The expected result is 8 documents. Check the actual mapping:

~~~http
GET /products-vi-lab/_mapping
~~~

If a field is missing from the mapping or the payload contains extra fields, inspect the errors from the Bulk response. Because the index sets `dynamic: strict`, documents with fields outside the schema are rejected rather than having mappings auto-generated.

## 7. Full-Text Search and Synonyms

Start with the query `smartphone`. The search analyzer expands the synonym to the phrase `điện thoại`, helping find documents whose names use the Vietnamese phrasing.

~~~http
POST /products-vi-lab/_search
{
  "size": 10,
  "track_total_hits": true,
  "query": {
    "multi_match": {
      "query": "smartphone",
      "type": "best_fields",
      "fields": [
        "name^4",
        "name.folded^2",
        "description",
        "description.folded"
      ]
    }
  },
  "highlight": {
    "fields": {
      "name": {},
      "description": {}
    }
  }
}
~~~

Explanation:

- `multi_match` searches across multiple text fields.
- `name^4` boosts product name weight over description.
- `name.folded^2` supports users typing without diacritics.
- `description` helps find products when the keyword only appears in the description.
- `highlight` marks matching text snippets for UI display.

Try an accented query:

~~~http
POST /products-vi-lab/_search
{
  "query": {
    "multi_match": {
      "query": "điện thoại",
      "fields": [
        "name^4",
        "name.folded^2",
        "description",
        "description.folded"
      ],
      "type": "best_fields"
    }
  }
}
~~~

Try an unaccented query:

~~~http
POST /products-vi-lab/_search
{
  "query": {
    "multi_match": {
      "query": "dien thoai",
      "fields": [
        "name.folded^2",
        "description.folded"
      ],
      "type": "best_fields"
    }
  }
}
~~~

Both queries can return the same group of phone products. The `_score` values are not necessarily identical because the analyzers, number of matched fields, and term statistics can differ.

### Exact SKU Lookup

SKU is an identifier, so use a term query on the keyword field instead of a match query on text:

~~~http
POST /products-vi-lab/_search
{
  "query": {
    "term": {
      "sku": "nv-x100"
    }
  }
}
~~~

The `vi_keyword` normalizer is applied to the keyword field at both index time and query time, so a lowercase query can match an uppercase indexed SKU. For codes with special character rules, test the normalizer to ensure it does not strip meaningful distinctions.

## 8. Combining Full-Text with Filters

The full-text query determines relevance; filters determine whether a document satisfies business conditions. Conditions like in-stock status, category, and price range should go inside `bool.filter` because they do not require relevance scoring.

Example searching for in-stock phones in the 8–18 million VND range:

~~~http
POST /products-vi-lab/_search
{
  "size": 10,
  "track_total_hits": true,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "điện thoại",
            "fields": [
              "name^4",
              "name.folded^2",
              "description",
              "description.folded"
            ],
            "type": "best_fields"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "is_active": true
          }
        },
        {
          "term": {
            "in_stock": true
          }
        },
        {
          "term": {
            "category_id": "phones"
          }
        },
        {
          "range": {
            "price_vnd": {
              "gte": 8000000,
              "lte": 18000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "rating": "desc" },
    { "price_vnd": "asc" }
  ]
}
~~~

With the lab dataset, the results must exclude the out-of-stock product `NV-X100-BL`, products outside the phones category, and products outside the price range. `is_active` and `in_stock` should be placed in the filter on all shopper-facing product queries if that is the application's visibility rule.

Do not place filter conditions inside `must` if they do not need to contribute to the score. Filter context does not compute relevance scores and can leverage caching when appropriate.

### Multi-Value Filtering

Use `terms` when a user selects multiple categories or brands:

~~~http
POST /products-vi-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "terms": {
            "category_id": ["phones", "laptops"]
          }
        },
        {
          "terms": {
            "brand.normalized": ["nova", "orion"]
          }
        },
        {
          "term": {
            "is_active": true
          }
        }
      ]
    }
  }
}
~~~

`terms` matches if the field contains at least one value from the list. For keyword fields with a normalizer, Elasticsearch normalizes query values according to the field mapping.

## 9. Aggregations for Facets

Facets help users narrow results by brand, category, and price range. Aggregations run over the set of documents determined by the query/filter and return buckets or metrics.

Example fetching counts by brand/category, price distribution, and average rating:

~~~http
POST /products-vi-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "is_active": true } },
        { "term": { "in_stock": true } }
      ]
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    },
    "categories": {
      "terms": {
        "field": "category_id",
        "size": 10
      }
    },
    "price_bands": {
      "range": {
        "field": "price_vnd",
        "ranges": [
          { "to": 1000000 },
          { "from": 1000000, "to": 10000000 },
          { "from": 10000000, "to": 20000000 },
          { "from": 20000000 }
        ]
      }
    },
    "average_rating": {
      "avg": {
        "field": "rating"
      }
    }
  }
}
~~~

`size: 0` requests only aggregations without returning a list of hits. Terms aggregations must run on fields with doc values such as `keyword`, not directly on `text` fields unless fielddata is explicitly enabled. In this lab, use `brand` and `category_id`.

### Query Filter vs. post_filter

An important distinction:

- Filters in `query.bool.filter` apply to both hits and aggregations.
- `post_filter` filters only hits after aggregations have been computed.

Use `post_filter` when you want facets to still display counts for other options after a user selects one facet. For example, a user browsing the catalog selects brand Nova; the hits list only contains Nova, while the brand facet still shows product counts for Orion, Wave, Mộc, and other brands in the base result set.

~~~http
POST /products-vi-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "match_all": {}
        }
      ],
      "filter": [
        { "term": { "is_active": true } },
        { "term": { "in_stock": true } }
      ]
    }
  },
  "post_filter": {
    "term": {
      "brand.normalized": "nova"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    },
    "price_bands": {
      "range": {
        "field": "price_vnd",
        "ranges": [
          { "to": 10000000 },
          { "from": 10000000, "to": 20000000 }
        ]
      }
    }
  }
}
~~~

The hits contain only the Nova brand, whereas the `brands` and `price_bands` aggregations are computed across all products matching the base query and active/in-stock filters. If you put the Nova brand inside `bool.filter`, the aggregations would also contain only Nova's data.

`post_filter` is not a replacement for all filters. Use query filters for conditions that must always apply; use `post_filter` for UI selections where you want to keep broader facets.

## 10. Pagination and Sorting

For the first page and shallow pages, you can use `from` and `size`:

~~~http
POST /products-vi-lab/_search
{
  "from": 0,
  "size": 10,
  "query": {
    "match": {
      "name": "điện thoại"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "rating": "desc" },
    { "sku": "asc" }
  ]
}
~~~

`from` is the starting offset and `size` is the number of hits to return. This is simple for shallow pagination, but cost grows at deep offsets because every shard must retain and process more hits. Elasticsearch defaults the result window limit to 10,000 hits; do not increase this limit to a large value merely to support a "last page" button.

### Deep Pagination with search_after

When you need stable pagination across many pages, use `search_after` with deterministic sorting. The next search request passes the exact `sort` array from the last hit of the previous page.

Example opening a Point in Time:

~~~http
POST /products-vi-lab/_pit?keep_alive=1m
~~~

The response returns a PIT ID. Use that PIT ID in the search request:

~~~http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "PIT_ID_FROM_RESPONSE",
    "keep_alive": "1m"
  },
  "query": {
    "match": {
      "name": "điện thoại"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_shard_doc": "asc" }
  ]
}
~~~

Assuming the last hit of the first page has a `sort` field of `[4.82, 17]`, the next page request adds:

~~~json
{
  "search_after": [4.82, 17]
}
~~~

The illustrative values must be replaced with the exact `sort` array returned from the last hit of the previous page. Do not recompute it or pass only `_score`; the tie-breaker must also be preserved.

When using PIT, do not pass index, routing, or preference in subsequent search requests because this information is already stored in the PIT. Extend `keep_alive` when pagination continues, and close the PIT when done:

~~~http
DELETE /_pit
{
  "id": "PIT_ID_FROM_RESPONSE"
}
~~~

A PIT maintains a consistent view of data for its lifetime. Do not open a PIT and forget it; set a duration sufficient for the operation and close it once finished.

## 11. Testing Ranking Quality with Labels

After queries return technically correct results, you need to evaluate result ordering against user intent. `_rank_eval` takes queries and a list of documents with assigned ratings for each query.

For the phone query, a small label set could be:

| Document | Rating | Explanation |
|---|---:|---|
| `p-001` | 3 | Directly relevant phone product |
| `p-002` | 2 | Suitable mid-range/budget phone |
| `p-008` | 1 | Phone, but currently out of stock, less suitable for immediate purchase intent |

Call the Ranking Evaluation API:

~~~http
POST /products-vi-lab/_rank_eval
{
  "requests": [
    {
      "id": "vi-phone-search",
      "request": {
        "query": {
          "multi_match": {
            "query": "smartphone",
            "fields": [
              "name^4",
              "name.folded^2",
              "description",
              "description.folded"
            ]
          }
        }
      },
      "ratings": [
        {
          "_index": "products-vi-lab",
          "_id": "p-001",
          "rating": 3
        },
        {
          "_index": "products-vi-lab",
          "_id": "p-002",
          "rating": 2
        },
        {
          "_index": "products-vi-lab",
          "_id": "p-008",
          "rating": 1
        }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 5,
      "normalize": true
    }
  }
}
~~~

`dcg.normalize: true` computes NDCG. Higher ratings indicate higher document relevance. If you need binary metrics, use Precision@K or MRR with an appropriate `relevant_rating_threshold`.

Read the key fields:

- `metric_score`: overall score of the evaluation.
- `details`: results per request ID.
- `hits`: retrieved documents along with their ratings if labeled.
- `unrated_docs`: documents appearing in results without a judgment yet.
- `failures`: queries that failed to execute.

An unrated document does not mean rating 0. For Precision, the default `ignore_unlabeled: false` treats unlabeled documents as irrelevant; `true` excludes them from the calculation. Expand qrels if `unrated_docs` is high instead of using the ignore-unlabeled option to mask low coverage.

When changing boosts, analyzers, or synonyms, rerun the same query set and qrels against the same index snapshot. Compare baseline vs. candidate by overall metric and per query. Do not conclude a new query is better solely because `_score` is higher; `_score` is not an independent quality metric.

## 12. Test Matrix and Completion Criteria

Run the following scenarios after creating the index and loading all 8 documents:

| # | Scenario | Request / Action | Expected Result |
|---:|---|---|---|
| 1 | Verify data | `GET /products-vi-lab/_count` | Count equals 8 |
| 2 | Accented search | Search `điện thoại` | Includes documents p-001, p-002, p-008 |
| 3 | Unaccented search | Search `dien thoai` on folded fields | Finds the phone group |
| 4 | Synonym | Search `smartphone` | Finds products named `Điện thoại` |
| 5 | Multi-syllable synonym | Search `laptop` | Can find document `Máy tính xách tay` via synonym |
| 6 | Exact SKU | Term query `nv-x100` | Returns only document p-001 |
| 7 | In-stock filter | `in_stock=true` | Excludes p-008 |
| 8 | Category and price filter | `category_id=phones`, 8–18 million | Leaves p-001 and p-002 |
| 9 | Brand facet | Terms aggregation on `brand` | Buckets retain original labels like Nova, Orion, Mộc |
| 10 | Price facet | Range aggregation on `price_vnd` | Contains buckets by price bands |
| 11 | Facet after selection | Brand in `post_filter` | Hits filtered by brand while aggregations remain broad |
| 12 | Deep pagination | PIT + `search_after` | Pages do not duplicate or skip hits within the same PIT |
| 13 | Ranking evaluation | `POST /products-vi-lab/_rank_eval` | Returns metric score, details, and no failures |

If a result is not as expected, check in this order:

1. Was the document actually indexed, and are `is_active`/`in_stock` set properly?
2. Does the field have the right mapped type?
3. Which tokens does the Analyze API produce at index time and search time?
4. Does the query target the right field (text, folded, keyword, or normalized)?
5. Is a filter unintentionally excluding documents?
6. Are aggregations constrained by a query filter or `post_filter`?
7. Do qrels point to the right index and document IDs?

## 13. Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Accented query matches but unaccented does not | Query does not search `name.folded` or analyzer lacks `asciifolding` | Check mapping and `_analyze` with `vi_folded_search` |
| `smartphone` does not find `điện thoại` | Synonym graph not attached to search analyzer or invalid rule | Check `vi_search` via Analyze API; look for synonym tokens |
| Index creation fails due to synonyms | Invalid rule or unparseable filter | Check each rule and token filter order |
| New field rejected | `dynamic: strict` rejects unmapped fields | Add mapping cleanly or fix payload |
| Terms aggregation errors on text | Aggregation targets a text field | Use a keyword field or subfield |
| Brand facet displays lowercase/unaccented | Aggregation runs on normalized field | Aggregate on original `brand`, filter on `brand.normalized` |
| Selecting a brand makes other facets disappear | Brand filter placed in `query.bool.filter` | Use `post_filter` if you want to keep broad aggregations |
| Out-of-stock items still appear | Missing `in_stock` in filter | Add mandatory business filters |
| Search does not return new documents | Documents not refreshed yet or Bulk item failed | Check item responses and refresh visibility |
| Bulk returns HTTP 200 but data is missing | Some items had errors | Inspect `errors` and per-item errors |
| `search_after` repeats or skips hits | Unstable sort or not using the same PIT | Use PIT, a tie-breaker, and copy `sort` from last hit |
| Low NDCG or Precision | Query, rubric, or qrels mismatched | Inspect `hits`, `unrated_docs`, ratings, and queries per intent |

## 14. Optimizing and Moving the Lab to Production

When moving from the lab to a real system:

- Keep mappings stable and manage changes using versioned indices + aliases. Do not change a field's type directly on an index holding data.
- Evaluate analyzers and synonyms on real query sets; do not over-expand synonyms in a way that increases false positives.
- Keep business filters like active, stock, tenant, or visibility in filter context.
- Only aggregate on appropriate keyword/numeric/date fields; set terms bucket size according to UI needs.
- Use the Bulk API with appropriately sized batches; check item-level errors and retry with limits.
- Use `search_after` + PIT for deep pagination; avoid raising `index.max_result_window` without justification.
- Monitor query latency, rejected requests, heap, refreshes, and aggregation bucket counts.
- Protect endpoints with least-privilege API keys/service accounts; use HTTPS and CA trust.
- When updating synonym sets in production, manage versions, test changes, and use the reload mechanism supported by your cluster version's documentation.
- Combine `_rank_eval` with search analytics or A/B tests; offline metrics do not replace real user behavior.

### Next Improvement Suggestions

After completing the core lab, you can extend it along these directions:

1. **Autocomplete:** add a dedicated edge n-gram subfield for prefix search; keep the regular search analyzer for full queries.
2. **Centrally managed synonyms:** use synonym sets managed via API/Kibana instead of inline lists when the list grows large and needs independent updates.
3. **Vietnamese segmentation:** preprocess Vietnamese compound words with an appropriate segmenter and synchronize the index/query pipelines.
4. **Relevance tuning:** try `minimum_should_match`, phrase boost, function score, or rescore on top N.
5. **Aliases and reindex:** create `products-v2`, reload data, verify mappings/analyzers, then switch the alias.
6. **Java/Spring application:** encapsulate query builders and mappings in repositories/services; keep filters, facets, and sorting within a clear contract.

## 15. Cleaning Up the Lab Environment

After completing the lab and saving any needed results, you can delete the test index:

~~~http
DELETE /products-vi-lab
~~~

Run this command only on the lab index. If you used data or an endpoint for another environment, verify the index name before deleting.

## 16. Completion Checklist

- [ ] Cluster is reachable over HTTPS and credentials have appropriate permissions.
- [ ] Index `products-vi-lab` is created with `dynamic: strict`.
- [ ] Index/search analyzers and normalizer are created successfully.
- [ ] Analyze API verified accented Vietnamese, unaccented, and synonym queries.
- [ ] Bulk API loaded all 8 products with no item errors.
- [ ] Full-text queries find product names and descriptions.
- [ ] Exact SKU match uses the keyword field.
- [ ] Bool filters exclude inactive/out-of-stock products and apply category/price filters.
- [ ] Terms and range aggregations return accurate facets.
- [ ] `post_filter` filters only hits without narrowing aggregations.
- [ ] PIT + `search_after` performs stable deep pagination.
- [ ] `_rank_eval` runs with sample qrels and zero failures.
- [ ] Label coverage, query regressions, and Vietnamese analyzer limitations have been reviewed.
- [ ] Queries, mappings, and needed results were recorded before cleaning up the lab index.

## References

- [Elastic: Text analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis)
- [Elastic: Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis)
- [Elastic: Configure synonyms](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms)
- [Elastic: Synonym graph token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-synonym-graph-tokenfilter)
- [Elastic: ASCII folding token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter)
- [Elastic: Keyword normalizer](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/normalizer)
- [Elastic: Filter search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results)
- [Elastic: Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
- [Elastic: Point in time API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-open-point-in-time)
- [Elastic: Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [Elastic: Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
