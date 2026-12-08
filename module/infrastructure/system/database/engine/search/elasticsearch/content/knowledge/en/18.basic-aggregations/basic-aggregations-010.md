# Post Filter and Distinguishing Result Filters from Aggregation Filters

## 1. The Problem: Product Listings and Faceted Filters

An e-commerce search page typically displays a product list alongside sidebar filters:

- Category: Phones, Tablets, Headphones.
- Brand: Samsung, Apple, Xiaomi.
- Color: Black, White, Blue.
- Price range: Under 1M, 1–5M, Over 5M.

When a user selects **Category = Phones** and **Color = Black**, the product list must contain only documents satisfying both conditions. Yet the facets may need to show counts differently: the brand list should still show how many Apple, Samsung, or Xiaomi products exist among Black Phones; the color list should still show how many White Samsung Phones exist if the user has Samsung selected.

If all conditions are placed into a single filter in the top-level query, aggregations will also see only the document set filtered by every condition. Other facet choices can disappear or collapse to a single value, making it difficult for users to change filters.

Elasticsearch provides **`post_filter`** to solve this: the query and aggregations process a base document set, while `post_filter` filters only the search hits after aggregations have been computed. When each facet needs to ignore its own current selection while still respecting all other facets, you can combine `post_filter` with a dedicated **`filter` aggregation** per facet.

This lesson belongs to the **Basic Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Its content connects Query DSL, filter context, `terms`/`filter` aggregations, nested documents, response semantics, shards, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Distinguish `query.bool.filter`, `post_filter`, and aggregation filters.
2. Explain why `post_filter` filters hits without filtering top-level aggregations.
3. Design faceted navigation where each facet excludes its own selection.
4. Use `filter` aggregation and `filters` aggregation to compute conditional buckets.
5. Recognize when `global` aggregation is needed and why base conditions must be reapplied.
6. Read `hits.total`, `doc_count`, `sum_other_doc_count`, and `terms` aggregation errors.
7. Handle facets on `nested` fields with the right nested scope.
8. Verify hit IDs and bucket counts via the REST API.
9. Return facet responses and search results with clear semantics in Java/Spring Data.

**Core principle:** place conditions that must always apply to both hits and facets in the top-level query; place facet selections that should narrow only the hits list in `post_filter`; then use dedicated `filter` aggregations so each facet computes its buckets using the selections of the remaining facets.

## 2. Three Filter Layers with Different Scopes

### 2.1. Top-Level Query

The top-level query determines the base document set for a search request. It affects:

- Search hits.
- `hits.total`.
- Top-level aggregations.
- Document scores if the query includes scoring clauses.

Example:

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } },
        { "term": { "tenant_id": "tenant-a" } }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
~~~

The `by_category` aggregation counts only documents that pass the query: matching the keywords, published, and belonging to `tenant-a`.

Security or data-scope conditions such as tenant, access permissions, and allowed statuses must normally be applied by the backend in the base query. Never move authorization checks into `post_filter` if doing so allows aggregations to see data the user is not permitted to access.

### 2.2. `post_filter`

`post_filter` is applied to **search hits after aggregations have been computed**. It does not narrow the document set seen by top-level aggregations.

~~~json
{
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "post_filter": {
    "term": {
      "brand": "Samsung"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    }
  }
}
~~~

Meaning:

- The query finds documents relevant to "tai nghe bluetooth".
- The aggregation counts brands across all documents matching the query.
- Hits return only documents with `brand = Samsung`.
- `hits.total` reflects the hit count after `post_filter` when the request finishes and total-hit tracking is sufficiently enabled.

This is the core difference: **`post_filter` does not change aggregation buckets**.

`post_filter` is a search-request-level filter, not an aggregation, and creates no bucket of its own. It does not alter document query scores; it simply removes documents from the returned hits.

### 2.3. Filter Aggregation

An aggregation `filter` creates a narrower scope inside the aggregation tree. It affects only its child aggregations, leaving search hits and sibling aggregations unchanged.

~~~json
{
  "query": {
    "term": {
      "status": "published"
    }
  },
  "aggs": {
    "published_audio": {
      "filter": {
        "term": {
          "category": "audio"
        }
      },
      "aggs": {
        "by_brand": {
          "terms": {
            "field": "brand"
          }
        }
      }
    }
  }
}
~~~

`published_audio` counts documents belonging to the base query and category `audio`. `by_brand` counts only within that filter scope.

Filter aggregations are useful when you need multiple conditional statistics over the same base query set.

### 2.4. Comparison Table

| Mechanism | Applied where? | Affects hits? | Affects aggregations? |
|---|---|---:|---:|
| `query.bool.filter` | Before hits and aggregations | Yes | Yes |
| `post_filter` | After aggregations are computed | Yes | No |
| `aggs.<name>.filter` | Inside one aggregation branch | No | Only child aggregations |
| `global` aggregation | Expands outside top-level query | No | Yes, starts from all documents in index scope |

Do not use `post_filter` to replace every `bool.filter`. If a condition must restrict both hits and facets, it belongs in the base query. If a condition should restrict only hits, `post_filter` fits. If a condition restricts only one statistic, use a `filter` aggregation.

## 3. Conceptual Processing Sequence

A search request with `query`, `aggs`, and `post_filter` can be understood as this flow:

~~~mermaid
flowchart TD
    A["Search request"] --> B["Top-level query"]
    B --> C["Base document set"]
    C --> D["Compute top-level aggregations"]
    C --> E["Apply post_filter"]
    E --> F["Select and return search hits"]
    D --> G["Return aggregation buckets"]
    F --> H["Search response"]
    G --> H
~~~

Both aggregations and hits start from the base document set after the query. Aggregations are computed without being narrowed by `post_filter`; hits then have `post_filter` applied.

In practice, Elasticsearch has more detailed query/aggregation phases and shard-level execution than this conceptual diagram. The diagram illustrates the semantics needed when designing requests.

## 4. Simple Example: Hits Filtered by Brand, Facet Still Sees All Brands

Suppose four products match the query:

| ID | title | category | brand |
|---|---|---|---|
| p-01 | Tai nghe Bluetooth | audio | Samsung |
| p-02 | Tai nghe không dây | audio | Apple |
| p-03 | Tai nghe chống ồn | audio | Samsung |
| p-04 | Tai nghe gaming | audio | Xiaomi |

Request:

~~~json
{
  "size": 10,
  "query": {
    "match": {
      "title": "tai nghe"
    }
  },
  "post_filter": {
    "term": {
      "brand": "Samsung"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    }
  }
}
~~~

Expected hits:

- `p-01`
- `p-03`

The `brands` aggregation still shows:

| Brand | doc_count |
|---|---:|
| Samsung | 2 |
| Apple | 1 |
| Xiaomi | 1 |

If you replace `post_filter` with `query.bool.filter` on `brand = Samsung`, hits remain `p-01` and `p-03`, yet the aggregation sees only Samsung. Both requests return the same hits but different facets.

This is why `post_filter` is useful for faceted search UIs.

## 5. Faceted Navigation: Each Facet Excludes Its Own Selection

### 5.1. The Challenge with Multiple Selected Facets

Suppose the user selects:

- `category = phones`
- `brand = Samsung`
- `color = black`

The hits list must satisfy all three selections.

Yet each facet needs its own scope:

- **Category facet:** respects `brand=Samsung` and `color=black`, while excluding `category=phones` to show alternative categories.
- **Brand facet:** respects `category=phones` and `color=black`, while excluding `brand=Samsung` to show other brands.
- **Color facet:** respects `category=phones` and `brand=Samsung`, while excluding `color=black` to show other colors.

This is the **self-excluding facet** pattern. You cannot use a single shared aggregation applying every facet selection, because each facet must exclude a different condition.

### 5.2. Illustrative Dataset

| ID | category | brand | color |
|---|---|---|---|
| p-01 | phones | Samsung | black |
| p-02 | phones | Samsung | white |
| p-03 | phones | Apple | black |
| p-04 | tablets | Samsung | black |
| p-05 | tablets | Apple | white |
| p-06 | phones | Xiaomi | black |
| p-07 | phones | Samsung | black |
| p-08 | headphones | Samsung | black |

Current selections: `phones` + `Samsung` + `black`.

Hits become only:

- `p-01`
- `p-07`

Meanwhile, facets should compute:

**Category facet** applying `brand=Samsung` + `color=black`:

| Category | Count |
|---|---:|
| phones | 2 |
| tablets | 1 |
| headphones | 1 |

**Brand facet** applying `category=phones` + `color=black`:

| Brand | Count |
|---|---:|
| Samsung | 2 |
| Apple | 1 |
| Xiaomi | 1 |

**Color facet** applying `category=phones` + `brand=Samsung`:

| Color | Count |
|---|---:|
| black | 2 |
| white | 1 |

This lets users see alternative choices along with their corresponding counts.

### 5.3. Query DSL for Self-Excluding Facets

Place base conditions in `query`; place all facet selections in `post_filter`; each aggregation branch applies the remaining selections.

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "published" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "term": { "category": "phones" } },
        { "term": { "brand": "Samsung" } },
        { "term": { "color": "black" } }
      ]
    }
  },
  "aggs": {
    "categories": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "brand": "Samsung" } },
            { "term": { "color": "black" } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "category",
            "size": 20
          }
        }
      }
    },
    "brands": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "phones" } },
            { "term": { "color": "black" } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "brand",
            "size": 20
          }
        }
      }
    },
    "colors": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "phones" } },
            { "term": { "brand": "Samsung" } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "color",
            "size": 20
          }
        }
      }
    }
  }
}
~~~

Reading the request in three parts:

1. `query.bool.filter` always applies: `tenant-a` and `published`. Both hits and facets must obey these.
2. `post_filter` applies all current selections to narrow hits: `phones` + `Samsung` + `black`.
3. Each `aggs.<facet>.filter` applies every facet selection except the selection of the facet currently being computed.

With the illustrative dataset, hits are `p-01` and `p-07`; buckets have the counts shown in the tables above.

In real applications, construct these filters from authenticated state on the backend. Never allow clients to strip tenant, authorization, soft-delete, or security conditions by tampering with an aggregation payload.

### 5.4. Multi-Value Facet Selections

If users can select multiple brands, use a `terms` query:

~~~json
{
  "terms": {
    "brand": ["Samsung", "Apple"]
  }
}
~~~

Inside each facet aggregation, exclude that facet's entire current selection, not just a single value. For example, the category facet still applies all selected brands and other facets; the brand facet drops the entire current brand list.

Clarify multi-select semantics:

- **OR within the same facet:** brand `Samsung` or `Apple`.
- **AND across facets:** category `phones` and color `black`.
- **AND across values within the same facet:** appropriate only when data and UI have explicit intersection semantics; not the typical behavior of a `terms` query.

If users select multiple values within the same facet and the backend uses `terms`, a document only needs to match one of the values (OR). Make this clear in the API contract.

## 6. Filter Aggregation and Filters Aggregation

### 6.1. Filter Aggregation for a Single Scope

A `filter` aggregation takes a query and computes child aggregations over documents matching that condition:

~~~json
{
  "aggs": {
    "published_products": {
      "filter": {
        "term": {
          "status": "published"
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_minor"
          }
        }
      }
    }
  }
}
~~~

The response may contain:

~~~json
{
  "aggregations": {
    "published_products": {
      "doc_count": 120,
      "average_price": {
        "value": 1250000.0
      }
    }
  }
}
~~~

`doc_count` is the number of documents in the `filter` aggregation's scope; `average_price.value` is computed over valid values within that scope.

### 6.2. Filters Aggregation for Multiple Named Scopes

When you need multiple fixed-condition buckets, use `filters` aggregation:

~~~json
{
  "aggs": {
    "price_segments": {
      "filters": {
        "filters": {
          "under_1m": {
            "range": {
              "price_minor": {
                "lt": 1000000
              }
            }
          },
          "1m_to_5m": {
            "range": {
              "price_minor": {
                "gte": 1000000,
                "lt": 5000000
              }
            }
          },
          "5m_plus": {
            "range": {
              "price_minor": {
                "gte": 5000000
              }
            }
          }
        }
      }
    }
  }
}
~~~

Each bucket counts documents matching that bucket's query. The price ranges use half-open intervals so they do not overlap at boundaries.

`filters` aggregation is well suited for predefined business groups such as order statuses, price tiers, or time classifications.

### 6.3. When to Use `terms` vs. `filters`?

| Aggregation | When to use | Example |
|---|---|---|
| `terms` | Want popular field values | Brand, category, tag |
| `filter` | One conditional scope and child aggregations | Average price for published items |
| `filters` | Multiple buckets with custom-defined queries | Price tiers, statuses |
| `global` | Need to ignore the top-level query and rebuild scope manually | Index-wide metric or baseline comparison |

Do not use `filters` merely to replace `terms` when the value list is dynamic and large; `terms` aggregation is better suited for facets retrieving top values.

## 7. `global` Aggregation: Expanding Beyond the Top-Level Query

### 7.1. What Does `global` Do?

The `global` aggregation ignores the top-level query and starts from all documents in the search request's index scope. It can only be used as a top-level aggregation.

~~~json
{
  "query": {
    "term": {
      "category": "phones"
    }
  },
  "aggs": {
    "all_documents": {
      "global": {},
      "aggs": {
        "all_brands": {
          "terms": {
            "field": "brand"
          }
        }
      }
    }
  }
}
~~~

Hits only belong to category `phones`. The `all_brands` aggregation counts brands across all documents in index scope, including other categories.

### 7.2. `global` Does Not Automatically Preserve Base Filters

Because `global` ignores the query, it also ignores base query conditions such as:

- `tenant_id`.
- `status`.
- Access permissions.
- `language`.
- Soft-delete.
- Global date/price conditions.

If you use `global` to compute facets, you must reapply all mandatory conditions inside a child `filter` aggregation:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "published" } }
      ]
    }
  },
  "aggs": {
    "all_tenant_facets": {
      "global": {},
      "aggs": {
        "authorized_scope": {
          "filter": {
            "bool": {
              "filter": [
                { "term": { "tenant_id": "tenant-a" } },
                { "term": { "status": "published" } }
              ]
            }
          },
          "aggs": {
            "brands": {
              "terms": {
                "field": "brand"
              }
            }
          }
        }
      }
    }
  }
}
~~~

This example repeats the base filters to demonstrate semantics; in a multi-tenant application, rebuild authorization conditions from server-side context rather than trusting the client. If you forget to reapply tenant/security filters, the aggregation can leak counts or metadata of unauthorized documents.

### 7.3. Comparing `global` and `post_filter`

| Need | Mechanism |
|---|---|
| Hits filtered, aggregations still follow base query | `post_filter` |
| One aggregation branch needs an extra condition | `filter` aggregation |
| Aggregation needs to ignore the entire top-level query | `global` aggregation, then manually reapply required scope |
| All hits and aggregations must share the exact same scope | Top-level `query`/filter |

Normally, faceted navigation only needs `post_filter` + `filter` aggregations; `global` is unnecessary when the base query already holds the right shared conditions.

## 8. Post Filter and Relevance Score

`post_filter` filters hits only after the query has determined matching documents and scores. It does not add points, subtract points, or alter BM25.

Example:

~~~json
{
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "post_filter": {
    "term": {
      "brand": "Samsung"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Documents must match both the `match` query and the `brand` filter to be returned. Scores still come from the `match` query. If the `brand` condition needs to influence ranking or also filter aggregations, place it in `query.bool.filter` or an appropriate scoring/query structure.

Clauses in `post_filter` are not scoring clauses. Do not put a `match` query in `post_filter` expecting it to boost relevance scores.

## 9. Post Filter with Nested Documents

If a facet resides in a `nested` field, distinguish:

- A `nested` query selects parent documents that have matching nested children.
- A `nested` aggregation steps into the nested child document set.
- `post_filter` can filter parent hits after the query.
- A nested `filter` aggregation can constrain child documents for a facet.

Example mapping:

~~~json
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller": { "type": "keyword" },
          "region": { "type": "keyword" },
          "active": { "type": "boolean" }
        }
      }
    }
  }
}
~~~

Query parent products with active offers:

~~~json
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.active": true
        }
      }
    }
  },
  "aggs": {
    "offers_scope": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "active_offers": {
          "filter": {
            "term": {
              "offers.active": true
            }
          },
          "aggs": {
            "regions": {
              "terms": {
                "field": "offers.region"
              }
            }
          }
        }
      }
    }
  }
}
~~~

A `nested` aggregation counts nested child documents, not parent products. If you need to count unique parent products per nested bucket, you may need `reverse_nested` to return to parent scope. Verify carefully which document type `doc_count` is counting.

For self-excluding facets on nested data, build a nested filter branch for each facet and ensure `nested` path, `filter`, and `reverse_nested` are placed at the right levels. Do not copy flat-field examples verbatim onto nested arrays.

## 10. Terms Aggregation and Bucket Count Accuracy

### 10.1. Distributed Terms Aggregation

`terms` aggregation typically collects candidate buckets from each shard and reduces them on the coordinating node. With multiple shards, locally chosen top buckets can leave global bucket counts slightly understated if some shards did not send enough candidates.

Common fields:

- `doc_count`: document count reported for the bucket.
- `sum_other_doc_count`: document count belonging to buckets not returned in the top list.
- `doc_count_error_upper_bound`: estimated upper bound on bucket count error when Elasticsearch can compute it.
- `show_term_doc_count_error`: requests per-bucket error info where supported.

Example:

~~~json
{
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20,
        "shard_size": 100,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

A larger `shard_size` can improve top-bucket accuracy by asking each shard for more candidate buckets, though it increases memory, network, and reduce cost. It does not guarantee exact counts in every configuration.

If the business requires exact counts for a known list of values, use a `filters` aggregation with explicit terms or design an appropriate query/count workflow. When paginating a large number of unique values, consider `composite` aggregation rather than raising `terms.size` unboundedly.

### 10.2. `doc_count` of Terms on Multi-Valued Fields

If a document holds multiple values in a field, it can belong to multiple buckets. For instance, a product with tags `audio` and `sale` can be counted once in the `audio` bucket and once in the `sale` bucket.

Therefore, the sum of `doc_count` across all buckets can exceed the total documents in the base query. Do not sum bucket counts and treat them as unique documents when a field is multi-valued.

### 10.3. Facet Counts and Hit Counts Have Different Scopes

In the `post_filter` pattern:

- `hits.total` counts hits after `post_filter` according to total-hit tracking.
- Top-level aggregations count documents under the base query.
- `filter` aggregations count documents under the base query plus that branch's filter condition.
- `nested` aggregations count nested child documents in the nested scope.

An API can return `hits.total = 2` while a category facet has bucket counts summing to more than 2. That is not a bug when the facet intentionally excludes its own current selection.

## 11. REST Lab: Post Filter and Self-Excluding Facets

This lab uses a dedicated index and synthetic data. You need an HTTPS Elasticsearch endpoint and an API key permitted to create indices, write documents, and search.

### 11.1. Preparation

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_post_filter_facets_010"
~~~

These values are placeholders. Do not commit API keys or put secrets into URLs or logs. If an index with the same name already exists, choose another lab name; do not delete data whose ownership is unclear.

### 11.2. Create the Mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "brand": { "type": "keyword" },
        "color": { "type": "keyword" },
        "status": { "type": "keyword" },
        "tenant_id": { "type": "keyword" }
      }
    }
  }'
~~~

### 11.3. Index Eight Documents

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-01"}}
{"product_id":"p-01","title":"Samsung phone black","category":"phones","brand":"Samsung","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-02"}}
{"product_id":"p-02","title":"Samsung phone white","category":"phones","brand":"Samsung","color":"white","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-03"}}
{"product_id":"p-03","title":"Apple phone black","category":"phones","brand":"Apple","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-04"}}
{"product_id":"p-04","title":"Samsung tablet black","category":"tablets","brand":"Samsung","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-05"}}
{"product_id":"p-05","title":"Apple tablet white","category":"tablets","brand":"Apple","color":"white","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-06"}}
{"product_id":"p-06","title":"Xiaomi phone black","category":"phones","brand":"Xiaomi","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-07"}}
{"product_id":"p-07","title":"Samsung phone black pro","category":"phones","brand":"Samsung","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-08"}}
{"product_id":"p-08","title":"Samsung headphones black","category":"headphones","brand":"Samsung","color":"black","status":"published","tenant_id":"tenant-a"}
NDJSON
~~~

If the bulk response reports no errors and all eight operations succeed, `_count` is expected to be 8. All documents in the corpus belong to `tenant-a` and `published` to focus on facet semantics.

### 11.4. Run a Request with `post_filter` and Self-Excluding Facets

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 20,
    "track_total_hits": true,
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "published" } }
        ]
      }
    },
    "post_filter": {
      "bool": {
        "filter": [
          { "term": { "category": "phones" } },
          { "term": { "brand": "Samsung" } },
          { "term": { "color": "black" } }
        ]
      }
    },
    "aggs": {
      "categories": {
        "filter": {
          "bool": {
            "filter": [
              { "term": { "brand": "Samsung" } },
              { "term": { "color": "black" } }
            ]
          }
        },
        "aggs": {
          "values": {
            "terms": {
              "field": "category",
              "size": 20
            }
          }
        }
      },
      "brands": {
        "filter": {
          "bool": {
            "filter": [
              { "term": { "category": "phones" } },
              { "term": { "color": "black" } }
            ]
          }
        },
        "aggs": {
          "values": {
            "terms": {
              "field": "brand",
              "size": 20
            }
          }
        }
      },
      "colors": {
        "filter": {
          "bool": {
            "filter": [
              { "term": { "category": "phones" } },
              { "term": { "brand": "Samsung" } }
            ]
          }
        },
        "aggs": {
          "values": {
            "terms": {
              "field": "color",
              "size": 20
            }
          }
        }
      }
    }
  }'
~~~

Expected results:

**Hits and total:**

- `p-01`
- `p-07`
- `hits.total.value = 2`, `relation = eq` if the request completed normally.

**Category facet:**

| Bucket | doc_count |
|---|---:|
| phones | 2 |
| tablets | 1 |
| headphones | 1 |

**Brand facet:**

| Bucket | doc_count |
|---|---:|
| Samsung | 2 |
| Apple | 1 |
| Xiaomi | 1 |

**Color facet:**

| Bucket | doc_count |
|---|---:|
| black | 2 |
| white | 1 |

If hits contain 2 documents while facets have multiple buckets summing to more than 2, that is expected by design: each facet excludes its own current selection.

### 11.5. Comparison: Putting All Conditions into the Query

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 20,
    "track_total_hits": true,
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "published" } },
          { "term": { "category": "phones" } },
          { "term": { "brand": "Samsung" } },
          { "term": { "color": "black" } }
        ]
      }
    },
    "aggs": {
      "brands": {
        "terms": {
          "field": "brand",
          "size": 20
        }
      }
    }
  }'
~~~

Hits remain `p-01` and `p-07`. However, the `brands` aggregation now shows only `Samsung` with `doc_count = 2`, because all conditions narrowed the base document set.

This directly demonstrates why query filters and `post_filter` are not interchangeable when designing facets.

### 11.6. Comparison: Filter Aggregation for a Single Statistic

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "aggs": {
      "published_only": {
        "filter": {
          "term": {
            "status": "published"
          }
        },
        "aggs": {
          "by_category": {
            "terms": {
              "field": "category",
              "size": 20
            }
          }
        }
      }
    }
  }'
~~~

No hits are returned because `size=0`. The `published_only` aggregation counts only published documents belonging to `tenant-a`. This illustrates a `filter` aggregation constraining a statistical branch rather than `post_filter`.

### 11.7. Checking Count Separately

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_count" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "published" } },
          { "term": { "category": "phones" } },
          { "term": { "brand": "Samsung" } },
          { "term": { "color": "black" } }
        ]
      }
    }
  }'
~~~

The Count API in this example corresponds to the hit count after applying all conditions, expected to be 2. The Count API has no `post_filter` component like the Search API; when using Count API, place every condition to be counted into the request's `query`.

### 11.8. Clean Up the Lab Index

Delete only after confirming you created the index and no longer need it:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

This command deletes the entire index. Do not run it against business or shared indices.

## 12. Java and Spring Data Elasticsearch Integration

### 12.1. Separating Base Query, Selected Facets, and Facet Definitions

In the application layer, model three independent groups:

- **Base constraints:** tenant, access permissions, status, general time range.
- **Selected facets:** category, brand, color chosen by the user.
- **Facet definitions:** each facet has a set of selected filters excluding itself.

Example models:

~~~java
public record SelectedFacets(
    List<String> categories,
    List<String> brands,
    List<String> colors
) {}

public record FacetCount(
    String value,
    long count
) {}
~~~

These are illustrative DTOs. The query builder should construct:

- Base query from base constraints.
- `post_filter` from all `SelectedFacets`.
- Category aggregation from base constraints + brands + colors.
- Brand aggregation from base constraints + categories + colors.
- Color aggregation from base constraints + categories + brands.

Never accept base constraints from the client as authoritative; tenant and authorization must come from the server-side security context.

### 12.2. Query JSON the Java Client Should Generate

Request equivalent to the lab example:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "published" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "term": { "category": "phones" } },
        { "term": { "brand": "Samsung" } },
        { "term": { "color": "black" } }
      ]
    }
  },
  "aggs": {
    "brands": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "phones" } },
            { "term": { "color": "black" } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "brand",
            "size": 20
          }
        }
      }
    }
  }
}
~~~

This abbreviated JSON shows only the brand facet. Production needs the remaining facets and must ensure they share the same base constraints.

### 12.3. Spring Data Elasticsearch

Spring Data Elasticsearch offers query and aggregation abstractions, though builder APIs change across versions. If your current abstraction cannot fully express `post_filter` or the required aggregation tree, use a compatible native query/API or the Elasticsearch Java API Client inside a repository adapter.

Verify the actual JSON request sent to the cluster:

- Does `query` contain only base constraints?
- Does `post_filter` contain all selected facets?
- Does each facet aggregation exclude its own selection properly?
- Are tenant/authorization filters applied in every scope?
- Is `doc_count` counting parent or nested child documents?
- Are bucket ordering/size and `terms` aggregation errors acceptable?

Do not assume `Pageable` or `CriteriaQuery` automatically creates self-excluding facet semantics.

### 12.4. API Response for Facets

The backend can normalize the response:

~~~json
{
  "items": [
    { "productId": "p-01" },
    { "productId": "p-07" }
  ],
  "total": {
    "value": 2,
    "relation": "eq"
  },
  "facets": {
    "categories": [
      { "value": "phones", "count": 2 },
      { "value": "tablets", "count": 1 },
      { "value": "headphones", "count": 1 }
    ],
    "brands": [
      { "value": "Samsung", "count": 2 },
      { "value": "Apple", "count": 1 },
      { "value": "Xiaomi", "count": 1 }
    ],
    "colors": [
      { "value": "black", "count": 2 },
      { "value": "white", "count": 1 }
    ]
  }
}
~~~

This is an illustrative application API contract, not raw Elasticsearch response JSON. The backend is responsible for mapping bucket aggregations into a stable structure for the frontend.

## 13. Performance and Operations

### 13.1. `post_filter` Is Not Free

`post_filter` alters the returned hits set, yet Elasticsearch still has to compute aggregations over the base document set. If the base query is overly broad, aggregations may process many more documents than if every filter were placed in the query.

This is an intentional trade-off: facets need to show alternative options, so aggregations must compute over a broader scope than hits.

### 13.2. Put Base Conditions as Early as Possible

Conditions applying to all facets belong in the top-level query:

- Tenant and authorization.
- Allowed statuses.
- Document type.
- General data scope.
- Relevant full-text or vector retrieval query.

This narrows the base set for both hits and aggregations. Never place security conditions inside a single aggregation branch or only in `post_filter`.

### 13.3. Keep Facet Aggregations Lean

- Create only facets actually displayed.
- Set `terms.size` to match the number of options needed by the UI.
- Consider `shard_size` when top-bucket accuracy needs improvement.
- Do not create hundreds of similar aggregation branches that the UI does not use.
- Use `filters` aggregation for fixed groups.
- Use `composite` aggregation when paginating many buckets instead of requesting a huge `terms` size.
- Monitor bucket counts, memory, reduce time, and response bytes.

### 13.4. Query Filters and Request Cache

Filter context can leverage the query cache under suitable conditions, though not every filter is always cached. The request cache has different semantics and is generally useful for repeated aggregation-only requests, such as `size: 0`.

`post_filter` does not automatically make aggregations a cache hit. When selected filters vary constantly, requests may see lower cache reuse. Benchmark with realistic query patterns.

### 13.5. Shards and Distributed Aggregations

`terms` aggregation is distributed across shards. When cardinality is high or shard data distribution is skewed, top buckets and `doc_count` can have errors. Check:

- `doc_count_error_upper_bound`.
- `sum_other_doc_count`.
- `shard_size`.
- Participating shard count.
- Shard skew.
- Reduce-phase latency.

Do not assume every bucket count is exact simply because the response returned no HTTP error.

### 13.6. Avoid Repeating the Same Filters Too Often

In self-excluding facets, each facet has its own filter. With many facets, the request repeats conditions. This is required for semantics, though the number of aggregation branches grows with the number of facets.

Design your query builder to reuse filter definitions in application code, keep JSON clean, and unit-test each branch. Never write script scoring to replace a simple `filter` aggregation.

## 14. Common Issues

| Symptom | Possible cause | Fix |
|---|---|---|
| Selecting brand Samsung leaves only Samsung in the brand facet | Brand filter placed in top-level query | Move selected brand to `post_filter` and exclude it from brand facet filter |
| Facets remain narrowed by every selection | Aggregation filter branch mistakenly includes the facet itself | Check the self-excluded filters list |
| Hits are not filtered by selected facets | Declared `filter` aggregations without `post_filter` | Add `post_filter` containing all selections |
| Aggregation sees another tenant's data | Used `global` and forgot to reapply tenant filter | Reapply authorization scope inside the `global` branch |
| Hits total differs from bucket counts | Two intentionally different scopes | Document semantics in API/UI |
| `filter` aggregation changes hits | Mistaking aggregation filter for query filter | Remember aggregation branches affect only child buckets |
| `doc_count` exceeds parent product count | `nested` aggregation counts child documents | Use `reverse_nested` when parent count is needed |
| Top buckets missing or counts skewed | Distributed `terms` aggregation with low `shard_size` | Check error bounds, raise `shard_size`, or use an exact method |
| Sum of bucket counts exceeds total hits | Multi-valued field or differing facet scopes | Do not sum buckets as unique documents |
| `post_filter` slows down queries | Aggregations must scan a wide base set | Narrow base query, optimize aggregations and shards |
| `global` aggregation leaks metrics | Security filters not reapplied | Build authorized scope from server-side context |
| Multi-select facet returns wrong counts | Confusing OR within a facet with AND across facets | Finalize semantics and use `terms`/`bool` properly |
| Count API does not reflect `post_filter` | Count API has no `post_filter` | Place all conditions to be counted into `query` |

### 14.1. Diagnostic Sequence

1. Identify the base document set of the top-level query.
2. Identify the hits set after `post_filter`.
3. For each facet, list the filter branch applied and the condition excluded.
4. Check bucket `doc_count` in the right aggregation scope.
5. Verify tenant/authorization filters in `query` and every `global` branch.
6. Verify the `nested` path if facets sit in nested fields.
7. Read `terms` error bounds and `sum_other_doc_count`.
8. Compare hit IDs and bucket counts against a small fixture dataset.
9. Profile/benchmark when base queries or aggregation branches are too broad.

## 15. Self-Check Exercises

1. How does `query.bool.filter` differ from `post_filter`?
2. Why does `post_filter` not alter top-level aggregations?
3. If `brand=Samsung` is in the top-level query, will the `brand` facet still display `Apple`?
4. Design self-excluding facets for `category`, `brand`, and `color` when all three are selected.
5. In the `p-01` to `p-08` example, why do hits have only two documents while the `category` facet has three buckets?
6. How does a `filter` aggregation differ from a `filters` aggregation?
7. When is a `global` aggregation needed?
8. Why can a `global` aggregation leak tenant data if you forget to reapply filters?
9. Must `hits.total` and an aggregation's `doc_count` always be equal?
10. How can `terms` aggregation suffer distributed count errors?
11. How does `shard_size` affect accuracy and cost?
12. Why can the sum of `doc_count` on a multi-valued field exceed total documents?
13. Does a `nested` aggregation count nested child documents or parent documents?
14. When is `reverse_nested` needed?
15. Why cannot the Count API adopt `post_filter` semantics?
16. Design a query with a tenant/status base query, `post_filter` with three facets, and three self-excluding `filter` aggregations.
17. Write a test verifying hits `p-01`/`p-07` and `category`/`brand`/`color` bucket counts.
18. Propose how to measure latency and memory when the number of facets grows from 3 to 12.

## 16. Pre-Release Faceted Search Checklist

- [ ] Distinguished base query, `post_filter`, and aggregation filters.
- [ ] Tenant, authorization, status, and soft-delete live in the trusted base query.
- [ ] Selected facets filter hits via `post_filter`.
- [ ] Each facet aggregation excludes its own current selection.
- [ ] Other facets remain applied inside each corresponding aggregation branch.
- [ ] Multi-select within one facet has clear OR/AND semantics.
- [ ] `post_filter` is not used expecting it to alter aggregation buckets.
- [ ] `filter` aggregation is not used expecting it to filter search hits.
- [ ] `global` aggregation is used only when truly necessary and reapplies authorized scope.
- [ ] Nested facets use the right `nested` path and understand `doc_count` scope.
- [ ] `terms` aggregations have suitable `size`/`shard_size`.
- [ ] `doc_count_error_upper_bound` and `sum_other_doc_count` are inspected when needed.
- [ ] Not every `terms` bucket count is assumed exact by default.
- [ ] API response distinguishes `hits.total` from facet counts.
- [ ] Fixture tests cover expected hit IDs and bucket counts.
- [ ] Benchmarked base query, individual aggregation branches, and shard counts.
- [ ] Response returns only facets and buckets used by the UI.
- [ ] Tenant isolation is tested for every facet, including `global` aggregations.

## 17. Official References

- [Elasticsearch — Post filter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results): filtering search hits after aggregations are computed.
- [Elasticsearch — Filter aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filter-aggregation): restricting the scope of one aggregation branch.
- [Elasticsearch — Filters aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filters-aggregation): multiple buckets with custom-defined filters.
- [Elasticsearch — Global aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-global-aggregation): ignoring the top-level query.
- [Elasticsearch — Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): top buckets, `shard_size`, and `doc_count` errors.
- [Elasticsearch — Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): aggregating over nested documents.
- [Elasticsearch — Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation): returning from nested scope to parent scope.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): queries, `post_filter`, aggregations, and responses.
- [Elasticsearch — Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): paginating buckets.

**Takeaway:** The base query restricts both hits and aggregations; `post_filter` narrows only hits after aggregations have been computed; a `filter` aggregation restricts only its own statistical branch. For faceted navigation, place current selections in `post_filter` and build each facet aggregation with the remaining selections, while always keeping tenant and authorization constraints inside the trusted query scope.
