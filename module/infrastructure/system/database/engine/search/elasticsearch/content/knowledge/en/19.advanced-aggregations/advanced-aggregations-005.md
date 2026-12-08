# Top Hits, Top Metrics, and Selecting Representatives per Group

**Chapter:** Advanced Aggregations  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Selecting representative documents in each aggregation bucket using `top_hits` or `top_metrics`; understanding sorting, tie-breaking, source filtering, and fetch cost; combining with `terms`, `date_histogram`, and `composite`; distinguishing bucket aggregations from field collapse / inner hits; applying to catalogs, orders, and operational logs via REST API and Java/Spring Data Elasticsearch.

## 1. Problem: each group needs a representative document

A catalog contains thousands of products across many categories. An overview page needs to display:

- How many products are in each category?
- Which product was most recently updated in each category?
- What are the price and rating of that newest product?
- Can we retrieve the top three representative products in each category?

An operations system contains millions of events per service. A dashboard needs:

- How many events does each service have?
- What is the status of each service's latest event?
- When did the service last log an error, and what was the corresponding latency?

We can use `terms` aggregation to split documents into buckets by category or service. However, bucket aggregations by default only return keys, document counts, and sub-aggregations; they do not automatically return a full representative document.

Elasticsearch provides two metric aggregations commonly used for this need:

- **`top_hits`:** returns the top search hits within each bucket. Can retrieve `_source`, highlights, multi-field sorting, script fields, and Search API-like metadata.
- **`top_metrics`:** extracts selected metric/doc-value fields from the top document according to a sort field. Lighter when only a few values are needed without full search hits.

Outside aggregations, the Search API also offers **field collapse** to return one representative hit per field value directly in the top-level hits list. This is an alternative when the goal is deduplicated search results by group rather than bucket counts/metrics.

### Learning objectives

After this lesson, learners can:

- Explain why top documents per bucket are needed.
- Use `top_hits` to retrieve full documents or multiple top documents per group.
- Use `top_metrics` when only a few doc-value fields from the top document are needed.
- Choose sort fields and tie-breakers for deterministic results.
- Combine `top_hits`/`top_metrics` with `terms`, `date_histogram`, and `composite` aggregations.
- Sort buckets by metrics without confusing bucket order with hit order inside a bucket.
- Distinguish aggregations from field collapse and `inner_hits`.
- Control bucket counts, hit counts, source payloads, and fetch costs.
- Integrate queries and responses into Java and Spring Data Elasticsearch.

## 2. Overview: bucket aggregations and representative documents

A bucket aggregation divides matching documents into groups. Each bucket can contain:

- `key`: value representing the group.
- `doc_count`: number of documents in the group.
- Sub-aggregations: child metrics or buckets.

To obtain representative documents, place `top_hits` or `top_metrics` inside the bucket:

~~~mermaid
flowchart TD
    A["Query selects document set"] --> B["Bucket aggregation: terms/date_histogram"]
    B --> C["Bucket category A"]
    B --> D["Bucket category B"]
    B --> E["Bucket category C"]
    C --> F["top_hits or top_metrics"]
    D --> G["top_hits or top_metrics"]
    E --> H["top_hits or top_metrics"]
    F --> I["Representative document/metrics"]
    G --> I
    H --> I
~~~

Example structure:

~~~json
{
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "representative": {
          "top_hits": {
            "size": 1
          }
        }
      }
    }
  }
}
~~~

In this example, each category gets a bucket and each bucket returns one top hit. The default sort in `top_hits` is by `_score` descending; if the goal is the newest document, specify sorting by timestamp.

**Distinguish the two sort levels:**

- The bucket aggregation's sort determines which bucket comes before another bucket.
- The sort inside `top_hits` determines which document ranks first inside each bucket.

These two orderings are independent. If you want high-revenue categories first and the newest product inside each category, configure both parts.

## 3. Preparing lab data

Create a catalog index with category, brand, SKU, update timestamp, price, and rating:

~~~http
PUT /products-top-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "updated_at": {
        "type": "date"
      },
      "price": {
        "type": "double"
      },
      "rating": {
        "type": "float"
      },
      "stock": {
        "type": "integer"
      }
    }
  }
}
~~~

Ingest data:

~~~http
POST /products-top-lab/_bulk
{"index":{"_id":"p-101"}}
{"sku":"SKU-101","name":"Laptop Pro 14","category":"laptop","brand":"Acme","status":"active","updated_at":"2026-11-20T10:00:00Z","price":1899.0,"rating":4.8,"stock":12}
{"index":{"_id":"p-102"}}
{"sku":"SKU-102","name":"Laptop Air 13","category":"laptop","brand":"North","status":"active","updated_at":"2026-11-22T09:00:00Z","price":1299.0,"rating":4.6,"stock":20}
{"index":{"_id":"p-103"}}
{"sku":"SKU-103","name":"Laptop Work 15","category":"laptop","brand":"Acme","status":"draft","updated_at":"2026-11-22T09:00:00Z","price":1599.0,"rating":4.7,"stock":0}
{"index":{"_id":"p-201"}}
{"sku":"SKU-201","name":"Monitor Ultra 27","category":"monitor","brand":"North","status":"active","updated_at":"2026-11-21T08:00:00Z","price":499.0,"rating":4.5,"stock":8}
{"index":{"_id":"p-202"}}
{"sku":"SKU-202","name":"Monitor Office 24","category":"monitor","brand":"Acme","status":"active","updated_at":"2026-11-23T12:00:00Z","price":199.0,"rating":4.2,"stock":35}
{"index":{"_id":"p-301"}}
{"sku":"SKU-301","name":"Keyboard Mechanical","category":"keyboard","brand":"North","status":"active","updated_at":"2026-11-19T07:00:00Z","price":129.0,"rating":4.9,"stock":15}
~~~

Inspect the Bulk response, then refresh:

~~~http
POST /products-top-lab/_refresh
GET /products-top-lab/_count
~~~

Expect six documents if all Bulk items succeeded.

## 4. Top Hits: retrieving full search hits in each bucket

`top_hits` is a metric aggregation returning a set of search hits per bucket. It fits when the application needs rich document details:

- `_source` or partial `_source`.
- Multi-field sorting.
- Highlighting.
- Stored fields, doc-value fields, and script fields.
- Hit metadata such as score or version when requested.

### 4.1. Getting the newest document in each category

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": {
                  "order": "desc"
                }
              },
              {
                "sku": {
                  "order": "asc"
                }
              }
            ],
            "_source": {
              "includes": [
                "sku",
                "name",
                "brand",
                "updated_at",
                "price",
                "rating"
              ]
            }
          }
        }
      }
    }
  }
}
~~~

Explanation:

- `size: 0` at the Search API level omits global hits while aggregations still return results.
- `terms` creates buckets by `category`.
- `top_hits.size: 1` returns one hit per category.
- `sort.updated_at desc` prioritizes the most recently updated document.
- `sku asc` acts as a tie-breaker when two documents share the same timestamp.
- `_source.includes` shrinks the payload by returning only fields needed for display cards.

In the lab data:

- Category `laptop` has both active and draft documents; without a status filter, `p-102` and `p-103` share the same timestamp, so `sku` resolves the tie.
- Category `monitor` picks `p-202` because its update timestamp is newer.
- Category `keyboard` only has `p-301`.

If business rules require showing only active products, add a `status=active` query filter at the request level. Never use sorting as a substitute for status filtering.

### 4.2. Retrieving multiple top documents per group

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "top_products": {
          "top_hits": {
            "size": 3,
            "sort": [
              {
                "rating": {
                  "order": "desc"
                }
              },
              {
                "sku": {
                  "order": "asc"
                }
              }
            ],
            "_source": {
              "includes": [
                "sku",
                "name",
                "rating",
                "price"
              ]
            }
          }
        }
      }
    }
  }
}
~~~

Each category returns up to three products sorted by `rating` descending. This is the top 3 **within each bucket**, not the top 3 across the entire index.

### 4.3. Filtering documents before picking top hits

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "active"
          }
        },
        {
          "range": {
            "stock": {
              "gt": 0
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "latest_available": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ],
            "_source": {
              "includes": [
                "sku",
                "name",
                "updated_at",
                "stock"
              ]
            }
          }
        }
      }
    }
  }
}
~~~

The query filter selects valid documents before aggregations run. Every bucket and top hit is computed over the filtered set. This is how server-side business rules such as status, tenant, or access permissions should be enforced.

### 4.4. Top hits by score

If no `sort` is specified, `top_hits` defaults to `_score` descending. You can also specify it explicitly:

~~~json
{
  "top_hits": {
    "size": 2,
    "sort": [
      {
        "_score": {
          "order": "desc"
        }
      }
    ]
  }
}
~~~

When sorting by a field such as timestamp or price, Elasticsearch does not need relevance scores for primary ordering. If you want to retain scores for display or inspection while sorting by fields, consider `track_scores: true` and evaluate its cost.

### 4.5. Highlighting inside top hits

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "laptop"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      },
      "aggs": {
        "matching_examples": {
          "top_hits": {
            "size": 2,
            "highlight": {
              "fields": {
                "name": {}
              }
            },
            "_source": {
              "includes": ["sku", "name", "category"]
            }
          }
        }
      }
    }
  }
}
~~~

The `match` query selects documents with matching names. `top_hits` returns examples and highlights matched text fragments. Highlighting is only meaningful on supported fields and depends on analyzers and queries; it is not proof that the entire document is relevant.

## 5. Top Metrics: extracting only a few fields from the top document

`top_metrics` fits when you only need values of one or a few fields from the top-sorted document, without needing full search hits.

Examples:

- Price and rating of the most recently updated product.
- Status and latency of the newest event.
- Counter value at the latest write.
- A few doc-value fields from the latest document in each service.

### 5.1. Basic syntax

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "latest_product_metrics": {
          "top_metrics": {
            "metrics": {
              "field": "price"
            },
            "sort": {
              "updated_at": "desc"
            }
          }
        }
      }
    }
  }
}
~~~

In each category, Elasticsearch selects the document with the largest `updated_at` and returns its `price` metric.

### 5.2. Retrieving multiple metric fields

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "latest_product_metrics": {
          "top_metrics": {
            "metrics": [
              {
                "field": "price"
              },
              {
                "field": "rating"
              },
              {
                "field": "stock"
              }
            ],
            "sort": {
              "updated_at": "desc"
            }
          }
        }
      }
    }
  }
}
~~~

A single sort determines the winning document; all `metrics` fields extract values from that same document. They are not three independent calculations across the bucket.

### 5.3. Size and sort limitations

`top_metrics` is optimized for a very small number of top documents:

- Default `size` is 1.
- You can request multiple top metric entries using `size`, though the maximum cap is small (currently typically up to 10; check your running Elasticsearch version).
- Only a single sort value/field is supported in `top_metrics`; if you need multi-field sorting for tie-breaking, use `top_hits`.
- If multiple documents share the same sort value, ordering among them is not guaranteed. Use a unique sort field for deterministic results, or choose `top_hits` to specify multiple sort fields.

Example requesting two entries:

~~~json
{
  "top_metrics": {
    "metrics": {
      "field": "price"
    },
    "sort": {
      "updated_at": "desc"
    },
    "size": 2
  }
}
~~~

If two products share the exact same `updated_at`, `top_metrics` can pick either one non-deterministically. Do not rely on this result to determine the winning SKU when timestamps collide; use `top_hits` with an added `sku` sort.

### 5.4. Sort and metric fields must match mappings

`top_metrics` reads values from doc values. `keyword`, numeric, and `date` fields generally have doc values by default; `text` fields generally do not.

Do not pick a `text` `name` field as a sort or metric field if the mapping does not support it. To sort by name, use a `keyword` multi-field like `name.raw`. To return full text content, use `top_hits` with `_source`.

### 5.5. Top metrics response

An abbreviated response looks like:

~~~json
{
  "aggregations": {
    "by_category": {
      "buckets": [
        {
          "key": "monitor",
          "doc_count": 2,
          "latest_product_metrics": {
            "top": [
              {
                "sort": [
                  1795435200000
                ],
                "metrics": {
                  "price": 199.0,
                  "rating": 4.2,
                  "stock": 35
                }
              }
            ]
          }
        }
      ]
    }
  }
}
~~~

Values are illustrative of response structure. `top` holds the result list; `sort` holds the chosen sort value and `metrics` holds the requested fields. The response has no `_source`, `_id`, or full hit structure like `top_hits`; if the UI needs document IDs or names, include suitable fields in `metrics` if mapping allows, or use `top_hits`.

## 6. Choosing Top Hits or Top Metrics

| Need | Recommended choice | Reason |
|---|---|---|
| Return product cards with name, SKU, image URL, price | `top_hits` | Needs document fields and `_source` |
| Need only the price of the latest product | `top_metrics` | Only extracts doc-value metrics |
| Get the three newest documents per group | `top_hits` or `top_metrics.size` | Choose based on how much detail is needed |
| Sort by timestamp then SKU for determinism | `top_hits` | Supports multiple sort fields |
| Highlight matching content | `top_hits` | Supports Search hit features |
| Extract a few numeric/date/keyword fields from the top document | `top_metrics` | Lighter when full hits are unnecessary |
| Need `_source`, `_id`, `_score`, highlights | `top_hits` | Returns regular search hits |
| Need sorting by relevance score | `top_hits` | `top_metrics` targets field sorting |

Practical rules:

1. If you need full documents or Search API features, use `top_hits`.
2. If you only need a few doc-value fields from the top document, consider `top_metrics`.
3. If you need multi-field tie-breaking, prefer `top_hits`.
4. If you need large lists or pagination of documents inside a group, design separate queries; do not scale `top_hits` endlessly.

## 7. Bucket sorting vs. top document sorting

Suppose you need:

- Categories with the highest total revenue first.
- Within each category, the most recently updated product.

You need two independent configurations:

1. A `sum` sub-aggregation computing revenue, and `terms.order` sorting buckets by that metric.
2. `top_hits.sort` sorting documents inside each bucket by `updated_at`.

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10,
        "order": {
          "category_revenue": "desc"
        }
      },
      "aggs": {
        "category_revenue": {
          "sum": {
            "field": "price"
          }
        },
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ],
            "_source": {
              "includes": ["sku", "name", "updated_at", "price"]
            }
          }
        }
      }
    }
  }
}
~~~

In this example, `category_revenue` sums `price` across documents in each category, which is not necessarily real order revenue if the domain lacks quantity/order amount. In production, use a metric reflecting real revenue, such as `sum(total_amount)` on order documents.

### 7.1. Bucket order does not automatically sort by top hit

Do not assume the category with the newest product will automatically appear first just because a `top_hits` sub-aggregation sorts by timestamp. `top_hits.sort` only determines the representative document inside each bucket.

To sort buckets by newest timestamp, create a `max(updated_at)` metric and reference it in `terms.order`:

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10,
        "order": {
          "latest_update": "desc"
        }
      },
      "aggs": {
        "latest_update": {
          "max": {
            "field": "updated_at"
          }
        },
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ]
          }
        }
      }
    }
  }
}
~~~

For distributed `terms` aggregations, ordering by certain metrics such as `max` descending or `min` ascending has safer properties than other order types; however, you still need to account for shard candidate selection and verify results on distributed data. Do not arbitrarily sort `terms` by any sub-aggregation and assume global top buckets are always exact.

### 7.2. Bucket sort happens after buckets are selected

The `bucket_sort` pipeline aggregation can sort, limit, or paginate the buckets returned by its parent aggregation. It cannot recover buckets that the parent `terms` already excluded from the candidate set due to `size` or shard candidate selection.

When you need to traverse all groups, consider `composite` aggregation instead of setting `terms.size` extremely high.

## 8. Combining with date histograms

You can fetch the latest event in each time interval:

~~~http
POST /events/_search
{
  "size": 0,
  "aggs": {
    "by_hour": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1h",
        "time_zone": "UTC"
      },
      "aggs": {
        "latest_event": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "@timestamp": "desc"
              },
              {
                "event_id": "asc"
              }
            ],
            "_source": {
              "includes": ["event_id", "service", "level", "message", "@timestamp"]
            }
          }
        },
        "latest_event_time": {
          "max": {
            "field": "@timestamp"
          }
        }
      }
    }
  }
}
~~~

Each hourly bucket includes event count, the latest event, and the latest timestamp. For local daily reports, choose an appropriate `calendar_interval` and `time_zone`; during DST transitions, days may be 23 or 25 hours long as covered in the date histogram lesson.

### 8.1. Top hit per day and per category

Aggregations can be nested across multiple levels:

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh"
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category",
            "size": 10
          },
          "aggs": {
            "latest_order": {
              "top_hits": {
                "size": 1,
                "sort": [
                  {
                    "created_at": "desc"
                  },
                  {
                    "order_id": "asc"
                  }
                ],
                "_source": {
                  "includes": ["order_id", "customer_id", "total_amount", "created_at"]
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

The result provides one representative document for each day/category pair. Bucket counts can grow rapidly with the number of days and categories; bound date ranges and bucket sizes.

## 9. Composite aggregation: paginating across many groups

`terms` aggregations typically return top buckets by document count and have size limits. When you need to paginate through all `category`/`service` values page by page, use `composite` aggregation with `after_key`.

Example:

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "category_brand": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand"
              }
            }
          }
        ]
      },
      "aggs": {
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ],
            "_source": {
              "includes": ["sku", "name", "updated_at", "price"]
            }
          }
        }
      }
    }
  }
}
~~~

Response may contain:

~~~json
{
  "aggregations": {
    "category_brand": {
      "after_key": {
        "category": "laptop",
        "brand": "North"
      },
      "buckets": [
        {
          "key": {
            "category": "keyboard",
            "brand": "North"
          },
          "doc_count": 1
        },
        {
          "key": {
            "category": "laptop",
            "brand": "Acme"
          },
          "doc_count": 2
        }
      ]
    }
  }
}
~~~

The keys and `after_key` above are illustrative. To retrieve the next page, pass the exact `after_key` returned by Elasticsearch:

~~~json
{
  "composite": {
    "size": 2,
    "after": {
      "category": "laptop",
      "brand": "North"
    },
    "sources": [
      {
        "category": {
          "terms": {
            "field": "category"
          }
        }
      },
      {
        "brand": {
          "terms": {
            "field": "brand"
          }
        }
      }
    ]
  }
}
~~~

Do not manually build `after` from the last bucket's key when the API provides `after_key`; use the server-provided value to continue cleanly in composite order.

`composite` aggregation is useful for exporting or scanning large groups. It does not replace every aggregation type, and paginating across a continuously changing index requires an appropriate data consistency strategy.

## 10. Field collapse: one hit per field value

If the goal is returning search hits collapsed to one representative hit per field value, use **`collapse`** at the Search API level:

~~~http
POST /products-top-lab/_search
{
  "query": {
    "match": {
      "name": "laptop monitor"
    }
  },
  "collapse": {
    "field": "brand"
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "updated_at": "desc"
    }
  ],
  "size": 10
}
~~~

The search response returns one representative hit per `brand` value following the query sort order. The collapse field must be suitable for grouping—typically a single-valued `keyword` or numeric field with doc values.

### 10.1. Collapse vs. terms + top_hits

| Criterion | `terms` + `top_hits` | Field collapse |
|---|---|---|
| Primary output | Bucket aggregation | Search hits |
| Has `doc_count` per group? | Yes | Not directly in hits |
| Supports per-group sub-aggregations? | Yes | Not via the same bucket model |
| Representative document sort | Inside `top_hits` | Search API `sort` |
| Returns one hit per group? | Possible | Yes |
| Fetch extra hits per group | Increase `top_hits` `size` | `inner_hits` |
| Use when | Dashboards, facets, group metrics | Search results deduplicated by field |

Aggregations are computed over all documents matching the query, not automatically converted into collapsed buckets. Collapse only changes the returned hits list; do not treat it as a replacement for `terms` aggregation when group counts or sub-aggregations are needed.

### 10.2. Fetching additional results per group with inner_hits

~~~http
POST /products-top-lab/_search
{
  "query": {
    "match": {
      "name": "laptop"
    }
  },
  "collapse": {
    "field": "brand",
    "inner_hits": {
      "name": "other_products",
      "size": 2,
      "sort": [
        {
          "updated_at": "desc"
        }
      ]
    },
    "max_concurrent_group_searches": 4
  },
  "sort": [
    {
      "_score": "desc"
    }
  ],
  "size": 10
}
~~~

`inner_hits` issues additional per-group queries to retrieve nested hits; if group counts and inner sizes are large, cost increases considerably. `max_concurrent_group_searches` controls how many group searches run concurrently, without eliminating total work.

### 10.3. Collapse and pagination

Collapse supports hit pagination with specific constraints. When using `search_after`, sorting must follow the collapse field; `search_after` cannot be combined with `inner_hits`. Therefore, if you need both pagination and multiple documents per group, use `composite` aggregation or an appropriate multi-step query flow. Check version documentation before designing deep pagination.

When you need to paginate across all group keys and compute sub-aggregations per group, `composite` aggregation is usually more suitable.

## 11. Top hits inside nested aggregations

For nested data, you can group by a nested field and retrieve representative nested documents:

~~~http
POST /offers/_search
{
  "size": 0,
  "aggs": {
    "offer_documents": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_seller": {
          "terms": {
            "field": "offers.seller_id",
            "size": 20
          },
          "aggs": {
            "latest_offer": {
              "top_hits": {
                "size": 1,
                "sort": [
                  {
                    "offers.updated_at": "desc"
                  }
                ],
                "_source": {
                  "includes": [
                    "offers.seller_id",
                    "offers.price",
                    "offers.updated_at"
                  ]
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

This example assumes `offers` is mapped as `nested`. Inside a nested aggregation context, `top_hits` represents nested documents and the response has a nested hit structure; do not mistake it for the root parent document. If you need to return to the parent, use `reverse_nested` appropriately.

## 12. Performance and payload optimization

### 12.1. Bucket count multiplied by top hits count

Suppose:

- 500 category buckets.
- 5 top hits per bucket.
- 20 KB of `_source` per hit.

The theoretical payload can reach around 50 MB for source hits alone (excluding metadata and JSON overhead). Adding more bucket levels multiplies hit counts across every level.

Do the following:

- Reduce bucket counts using query filters and appropriate `terms.size`.
- Request only as many `top_hits` as the UI displays.
- Use `_source.includes` or `_source.excludes`.
- Use `top_metrics` when only a few doc-value fields are needed.
- Avoid deeply nested `top_hits` unless genuinely required.
- Measure response bytes and latency on production-like data.

### 12.2. Top hits has a fetch phase

`top_hits` returns search hits, which incurs fetch costs for loading document fields/`_source` for each selected hit. With thousands of buckets and multiple hits per bucket, the fetch phase can become expensive.

`top_metrics` is often more efficient when only doc values from the top document are needed because it avoids returning full hits and `_source`. Still, benchmark in practice; mappings, shard counts, bucket counts, and sort fields all affect performance.

### 12.3. Fetch only needed fields

With `top_hits`:

~~~json
{
  "top_hits": {
    "size": 1,
    "_source": {
      "includes": ["sku", "name", "price"]
    }
  }
}
~~~

If fields have doc values and `_source` is not needed, consider `docvalue_fields` to fetch structured data. Not every field has doc values; `text` fields usually lack them by default.

### 12.4. Choose meaningful sort fields

Sorting on `date`, numeric, or `keyword` doc values is generally appropriate. Avoid sorting on `text` fields without a `keyword` subfield. When sorting by fields, include a deterministic tie-breaker such as SKU or a unique ID.

Do not rely on arbitrary ordering when two documents have equal sort values. Results can shift across shards, refreshes, or repeated executions.

### 12.5. Bucket limits and composite

`terms` aggregations typically return top buckets. Do not raise `size` into the hundreds of thousands without evaluating memory and response sizes. When scanning many buckets, use `composite` with `after_key`.

The `bucket_sort` pipeline only sorts buckets already emitted by its parent; it does not turn a capped `terms` aggregation into a full group scan.

### 12.6. Do not use top hits to alter query semantics

`top_hits` only selects documents already belonging to a bucket. It does not:

- Introduce documents that failed the query.
- Replace security filters.
- Automatically filter status or availability.
- Replace ranking metrics or aggregation counts.

Place query filters properly at the request level or in a `filter` aggregation before selecting representatives.

## 13. Java and Spring Data Elasticsearch

### 13.1. Entity and mapping

Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

import java.time.Instant;

@Document(indexName = "products-top-lab")
public class ProductDocument {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Keyword)
    private String brand;

    @Field(type = FieldType.Date)
    private Instant updatedAt;

    @Field(type = FieldType.Double)
    private Double price;

    @Field(type = FieldType.Float)
    private Float rating;

    // constructors/getters/setters omitted
}
~~~

Actual mappings must ensure `category`, `brand`, and `sku` are `keyword` and that sort/metric fields have suitable doc values. Verify mappings on the real index rather than relying solely on annotations.

### 13.2. Query DSL with top_hits

REST JSON is the easiest representation to verify:

~~~json
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      },
      "aggs": {
        "latest_product": {
          "top_hits": {
            "size": 1,
            "sort": [
              { "updated_at": "desc" },
              { "sku": "asc" }
            ],
            "_source": {
              "includes": ["sku", "name", "updated_at", "price"]
            }
          }
        }
      }
    }
  }
}
~~~

With the Elasticsearch Java API Client, builders construct the bucket aggregation and `top_hits` sub-aggregation. Pseudocode:

~~~java
// PSEUDOCODE: builder names and response types depend on the Java API Client version.
TopHitsAggregation latestHit = TopHitsAggregation.of(t -> t
    .size(1)
    .sort(List.of(
        SortOptions.of(o -> o.field(f -> f.field("updated_at").order(SortOrder.Desc))),
        SortOptions.of(o -> o.field(f -> f.field("sku").order(SortOrder.Asc)))
    ))
);

SearchRequest request = SearchRequest.of(s -> s
    .index("products-top-lab")
    .size(0)
    .aggregations("by_category", Aggregation.of(a -> a
        .terms(t -> t.field("category").size(10))
        .aggregations("latest_product", Aggregation.of(x -> x.topHits(latestHit)))
    ))
);
~~~

This pseudocode illustrates structure. Exact generated builder names, `SortOptions` creation, `.aggregations` overloads, and `TopHitsAggregate` extraction vary across client versions. Inspect your dependency and serialized JSON requests.

### 13.3. Top metrics in Java

Pseudocode:

~~~java
// PSEUDOCODE: check exact builder API for your Java API Client version.
TopMetricsAggregation latestMetrics = TopMetricsAggregation.of(t -> t
    .metrics(List.of(
        TopMetricsValue.of(v -> v.field("price")),
        TopMetricsValue.of(v -> v.field("rating"))
    ))
    .sort(SortOptions.of(s -> s.field(f -> f
        .field("updated_at")
        .order(SortOrder.Desc)
    )))
);
~~~

This snippet illustrates the idea: sort by `updated_at`, extract `price` and `rating` from the top document. Generated classes/overloads may differ; if the builder API is inconvenient, send REST JSON through the appropriate Elasticsearch client/transport.

### 13.4. Reading aggregation responses

Aggregation responses are nested structures:

1. Extract the `by_category` aggregation.
2. Read its bucket list.
3. For each bucket, read `key` and `doc_count`.
4. Read `top_hits` or `top_metrics` by sub-aggregation name.
5. Map to a clean DTO for controllers/UI.

Pseudocode:

~~~java
// PSEUDOCODE: Aggregate/TopHitsAggregate types vary by client version.
for (Bucket bucket : categoryBuckets) {
    String category = bucket.key();
    long count = bucket.docCount();
    ProductDocument representative = extractFirstTopHit(
        bucket.aggregations().get("latest_product")
    );
    result.add(new CategorySummary(category, count, representative));
}
~~~

Do not serialize the raw Elasticsearch response directly to public APIs if the UI only needs a subset. Create DTOs to control payload and response contracts.

### 13.5. Spring Data Elasticsearch

Spring Data Elasticsearch offers `ElasticsearchOperations`, `NativeQuery`, and aggregation abstractions. Constructing `top_hits`/`top_metrics` and parsing bucket responses depend on the Spring Data and Java API Client versions.

A clean service layout:

- Repository/operations layer executes queries and aggregations.
- Query builder accepts validated filters, bucket sizes, top sizes, and sorts from the service.
- Response mapper extracts top hits or top metrics.
- DTO layer returns only required fields.

Never accept arbitrary sort field names, index names, bucket sizes, or top hit counts from clients without allowlisting and bounding.

## 14. Practice lab: top document per group

**Environment:** Development/staging Elasticsearch with permissions to create indices and search. Use Kibana Dev Tools or a REST client. Use lab indices only.

### Step 1 — Create and ingest data

Run the mapping and bulk data from Section 3. Verify `_count` returns six documents.

### Step 2 — Get the newest product per category with top_hits

Run the request from Section 4.1. Verify:

- There is one bucket per category.
- Each bucket has at most one hit.
- `monitor` returns `p-202`.
- `keyboard` returns `p-301`.
- `laptop` uses `updated_at` and `sku` to determine the winning document.

### Step 3 — Add availability filtering

Run the request from Section 4.3. Verify `draft` products or products with `stock = 0` are not picked as representatives.

### Step 4 — Retrieve price/rating with top_metrics

Run the request from Section 5.2. Inspect `top`, `sort`, and `metrics`. Compare the selected document against `top_hits` for the same bucket.

### Step 5 — Create a tie to observe differences

Products `p-102` and `p-103` share the same `updated_at`. `top_hits` can also sort by `sku` for deterministic ordering:

~~~http
POST /products-top-lab/_search
{
  "size": 0,
  "aggs": {
    "laptops": {
      "filter": {
        "term": {
          "category": "laptop"
        }
      },
      "aggs": {
        "deterministic_top": {
          "top_hits": {
            "size": 2,
            "sort": [
              {
                "updated_at": "desc"
              },
              {
                "sku": "asc"
              }
            ],
            "_source": ["sku", "updated_at", "status"]
          }
        }
      }
    }
  }
}
~~~

When using `top_metrics` sorted solely by `updated_at`, there is no `sku` tie-breaker; on equal timestamps, the winning document is not guaranteed. Keep this distinction in mind.

### Step 6 — Sort categories by metric

Run the example from Section 7 to sort buckets by total price while fetching the newest product inside each bucket. Observe that bucket order and top-hit order are two separate outcomes.

### Step 7 — Use composite to paginate groups

Run the `composite` aggregation from Section 9 with `size: 2`. Copy the exact returned `after_key` into the next request. Repeat until the response has no `after_key`/next buckets.

### Step 8 — Clean up the lab index

~~~http
DELETE /products-top-lab
~~~

Delete only the test index you created in your development environment after confirming no data needs to be retained.

## 15. Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Top hit is not the newest document | Forgot to sort by timestamp | Declare `sort` explicitly |
| Two runs pick different documents | Multiple documents share the same sort value | Add a unique tie-breaker with `top_hits` |
| Category buckets appear in the wrong order | Sorted only `top_hits`, not the buckets | Add a metric sub-aggregation and `terms.order` |
| Oversized response | Many buckets × `top_hits` size × large `_source` | Reduce bucket/top size, filter `_source`, or use `top_metrics` |
| No name/text in `top_metrics` | `top_metrics` returns doc-value metrics, not full `_source` | Use `top_hits` or store suitable fields |
| `top_metrics` selects unstable documents | Duplicate sort values | Use a unique sort field or `top_hits` multi-sort |
| `top_hits` returns only a few categories | `terms.size` limits bucket count | Raise `size` carefully or use `composite` pagination |
| `bucket_sort` misses groups | Parent `terms` dropped buckets before the pipeline | Use `composite` when scanning all groups |
| Draft products get picked | Missing status filter before aggregation | Add `bool.filter` |
| Collapse lacks `doc_count` | Collapse returns hits, not bucket aggregations | Use `terms` + `top_hits` when counts are needed |
| `inner_hits` slows down queries | Each group runs an extra search | Reduce group count / inner size and concurrency |
| Sorting by `text` field fails or behaves wrongly | Field lacks doc values | Use a `keyword` multi-field or numeric/date field |
| Nested `top_hits` is not the parent doc | Running inside a nested aggregation context | Understand nested responses or use `reverse_nested` |

## 16. Design checklist

- [ ] Determined whether full documents or only a few doc-value fields are required?
- [ ] Using `top_hits` when `_source`, highlights, scores, or multi-field sorting are needed?
- [ ] Using `top_metrics` when only metric fields from the top document are needed?
- [ ] Sort fields have appropriate mappings and doc values?
- [ ] Stable tie-breaker included when deterministic output is required?
- [ ] Query filters exclude invalid documents before aggregating?
- [ ] Bucket order clearly distinguished from document order inside buckets?
- [ ] `terms.size` sized appropriately for the number of groups needed?
- [ ] Using `composite` when paginating across many groups?
- [ ] `_source` filtering and `top_hits` size bounds applied?
- [ ] Evaluated whether collapse actually fits better than bucket aggregations?
- [ ] Checked whether `inner_hits` multiplies cost across group counts?
- [ ] Benchmarked payload, latency, and heap on production-like data?
- [ ] Java/Spring DTOs expose only necessary fields?

## 17. Self-check questions

1. Why doesn't `terms` aggregation automatically return a representative document?
2. How do `top_hits` and `top_metrics` differ in returned data?
3. When is `top_metrics` more resource-efficient than `top_hits`?
4. Why is `top_metrics` unsuitable when multi-field sorting is required?
5. What happens when multiple documents share the same sort value in `top_metrics`?
6. Why should SKU or ID be added as a tie-breaker in `top_hits`?
7. At what levels do bucket sorting and top-hit sorting apply?
8. How do you sort categories by total revenue while picking the newest product in each category?
9. Why can't `bucket_sort` recover buckets dropped by a parent `terms` aggregation?
10. When is `composite` aggregation more appropriate than `terms` aggregation?
11. How does field collapse differ from `terms` + `top_hits`?
12. How does collapse affect aggregations?
13. What does `inner_hits` provide and at what cost?
14. Why can `top_hits` inside a `nested` aggregation return nested hits instead of root documents?
15. When should `_source` filtering be used and when should `docvalue_fields` be considered?
16. Why shouldn't `top_hits.size` be raised high across thousands of buckets?

### Scenario exercise

A marketplace has 20 million listings, thousands of categories, and millions of sellers. The landing page needs the newest listing per category; the search page needs one hit per seller; a dashboard needs listing counts and latest representative prices by category/seller.

Design:

1. Mapping for `category`, `seller_id`, `listing_id`, `updated_at`, `price`, and `status`.
2. `terms` + `top_hits` for the landing page.
3. `terms` + `top_metrics` for the dashboard needing only price and timestamp.
4. Field collapse + `inner_hits` for search results showing one hit per seller.
5. `composite` aggregation for exporting all category/seller groups.
6. Sort tie-breaking and handling listings with identical timestamps.
7. Status/tenant filtering before selecting representatives.
8. Limits on buckets, top size, `inner_hits`, and `_source` payloads.
9. Benchmark plan for latency/heap and verification of Java/Spring DTO responses.

Explain why a single query with thousands of buckets and many top hits may not suit every screen.

## 18. References

- [Top hits aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-top-hits-aggregation) — retrieving top search hits in each bucket.
- [Top metrics aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-top-metrics) — extracting doc-value metrics from the top document.
- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation) — bucketing by values and sorting buckets.
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation) — paginating across many buckets using `after_key`.
- [Collapse search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/collapse-search-results) — one representative hit per field value and `inner_hits`.
- [Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values) — field access structures for sorting and aggregations.

**Completion criteria:** Learners choose `top_hits` when full documents/hits are required and `top_metrics` when only a few doc-value fields are needed; design deterministic sort/tie-break rules; combine representatives with `terms`/`date_histogram`/`composite`; distinguish bucket aggregations from field collapse; and control bucket counts, source payloads, and `inner_hits` costs in both the REST API and Java/Spring Data Elasticsearch.
