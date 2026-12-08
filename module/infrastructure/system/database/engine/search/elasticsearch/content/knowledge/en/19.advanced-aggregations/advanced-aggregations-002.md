# Nested and Reverse Nested Aggregation

When a document contains an array of objects with relationships between attributes within the same element, regular aggregations can miscount because Elasticsearch flattens object arrays by default. A `nested` mapping stores each element as a separate nested document, allowing queries and aggregations to preserve that relationship. A **nested aggregation** steps from the parent document into the nested document scope; a **reverse_nested aggregation** steps back from nested documents to the parent document or a nested ancestor to count and analyze data at the parent level.

This lesson belongs to the **Advanced Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It uses an example of products with multiple variants (color, size, price, stock availability) to explain nested mappings, aggregation data scopes, and how to combine `nested`, `filter`, `terms`, metric aggregations, and `reverse_nested`. It also highlights common mistakes such as counting nested documents as products, how to re-filter nested children inside aggregations, performance limits, and integration with the Java API Client and Spring Data Elasticsearch.

## 1. Why is nested needed?

Suppose a product has two variants:

~~~json
{
  "product_id": "p-1001",
  "name": "Áo khoác",
  "variants": [
    { "color": "black", "size": "S", "price": 500000 },
    { "color": "red", "size": "L", "price": 650000 }
  ]
}
~~~

A business query might ask: **are there any products that have a variant that is both black and size L?** With an array of objects mapped as a regular `object` type, Elasticsearch flattens the values of each field. The black color condition can match the first element while size L matches the second element; the query can return the product even though no single variant satisfies both conditions simultaneously.

This is the problem of losing relationships between attributes belonging to the same object in an array.

### 1.1. Regular object arrays get flattened

With the default mapping:

~~~json
{
  "properties": {
    "variants": {
      "properties": {
        "color": { "type": "keyword" },
        "size": { "type": "keyword" }
      }
    }
  }
}
~~~

Elasticsearch indexes the values as independent sets:

~~~text
variants.color = [black, red]
variants.size  = [S, L]
~~~

The relationships "black goes with size S" and "red goes with size L" are no longer preserved in regular object querying. A `bool` query combining `color=black` and `size=L` can match the parent document because both values exist, even though they come from different objects.

### 1.2. Nested preserves relationships between elements

When `variants` is declared with type `nested`:

~~~json
{
  "properties": {
    "variants": {
      "type": "nested",
      "properties": {
        "color": { "type": "keyword" },
        "size": { "type": "keyword" },
        "price": { "type": "long" }
      }
    }
  }
}
~~~

Each element in the array is indexed as a separate nested document with an internal link to its parent document. Now, the color and size conditions are evaluated on the same nested document when placed inside the same `nested` query.

~~~mermaid
flowchart TB
    P["Parent product p-1001"]
    P --> V1["Nested variant 1"]
    P --> V2["Nested variant 2"]
    V1 --> A["color=black, size=S"]
    V2 --> B["color=red, size=L"]
~~~

A nested document is an internal Lucene document, not an independent Elasticsearch document that can be searched directly by its own ID. Regular search results still return the parent document; `nested` queries and aggregations operate on the associated nested documents.

## 2. Nested query and nested aggregation solve two different problems

A `nested` query selects **parent documents** based on conditions inside nested objects. A `nested` aggregation shifts the aggregation scope from the parent documents to the nested documents belonging to those selected parents.

Example query to find products with at least one red variant:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "term": {
          "variants.color": "red"
        }
      }
    }
  }
}
~~~

The request returns parent products if they have at least one nested variant matching `color=red`.

An aggregation stepping into the nested path:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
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
~~~

In this example:

1. The root-level query selects products in the `audio` category.
2. The nested aggregation enters `variants`.
3. `terms` groups the nested documents by `variants.color`.

Key point: **a nested aggregation sees all nested variants belonging to the parents that passed the root-level query**. If the root query contains a nested query filtering for red variants, that only selects parent products that have at least one red variant; when the aggregation enters `variants`, it can still see the black, blue, or other color sibling variants of those parents.

If you only want to aggregate the nested children that match a specific condition, you must add a `filter` sub-aggregation inside the nested aggregation. Section 6 demonstrates this common mistake.

## 3. Reverse nested aggregation: returning to the parent document

After grouping nested documents, many reports need the count of **unique parent products** that have a variant in each bucket. `reverse_nested` switches the aggregation from the nested scope back to the parent scope.

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color"
          },
          "aggs": {
            "products": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
~~~

~~~mermaid
flowchart TD
    A["Root scope: products"] -->|nested path=variants| B["Nested scope: variants"]
    B --> C["terms: by_color"]
    C -->|reverse_nested| D["Return to parent product"]
    D --> E["Count unique products by color"]
~~~

In each color bucket:

- `by_color.doc_count` counts the number of nested variants with that color.
- `products.doc_count` counts the number of unique parent products that have at least one variant in that bucket.

The two numbers can differ. A product with three black variants contributes three nested documents to the `black` bucket, but contributes only one parent product to `products.doc_count`.

### 3.1. Reverse nested defaults to the root

When declared as:

~~~json
{
  "reverse_nested": {}
}
~~~

Elasticsearch returns to the root document scope (the root parent document of the current nested path). This is the common case when the nested object sits directly under the root, such as `variants`.

### 3.2. Reverse nested to a nested ancestor

With multi-level nested mappings, `reverse_nested` can specify a `path` to return to a valid nested ancestor. The path must be an ancestor nested object of the current nested scope; you cannot jump to a nested sibling or a non-ancestor branch.

Example mapping:

~~~json
{
  "properties": {
    "reviews": {
      "type": "nested",
      "properties": {
        "reviewer": { "type": "keyword" },
        "rating": { "type": "integer" },
        "comments": {
          "type": "nested",
          "properties": {
            "sentiment": { "type": "keyword" },
            "text": { "type": "text" }
          }
        }
      }
    }
  }
}
~~~

If the aggregation is currently at path `reviews.comments`, you can use:

~~~json
{
  "reverse_nested": {
    "path": "reviews"
  }
}
~~~

to return to the corresponding nested review. If `path` is omitted, the aggregation returns to the root document. You cannot specify an arbitrary nested path; it must lie on the ancestor chain of the current nested scope.

## 4. Reading doc_count correctly in nested aggregations

`doc_count` must always be read according to the **scope of the aggregation containing the bucket**.

Suppose the data is:

| Product | Variants |
| --- | --- |
| P1 | black/S, black/M, red/L |
| P2 | black/S, blue/M |
| P3 | red/S |

A nested aggregation by color returns:

| Bucket | `doc_count` at nested scope | `reverse_nested.doc_count` |
| --- | ---: | ---: |
| black | 3 variants | 2 products |
| red | 2 variants | 2 products |
| blue | 1 variant | 1 product |

You cannot call `by_color.doc_count` "the number of black products" because it counts nested variants. To count parent products, read `products.doc_count` after `reverse_nested`.

### 4.1. Reverse nested deduplicates parents within a bucket

A parent can have multiple nested children matching the condition. When reversing to the parent scope, Elasticsearch counts each parent document only once in that scope. Therefore:

- A product with 5 black variants increases the nested count by 5.
- The parent product count in the `black` bucket increases by 1.
- If a product has both black and red variants, it is counted once in the `black` bucket and once in the `red` bucket.

This is the count of unique parents **within each bucket**, not the total number of unique products across all buckets combined. The sum of `reverse_nested.doc_count` across buckets can exceed the number of root products because a single product can appear in multiple buckets.

### 4.2. Nested counts and metrics at the root scope

After `reverse_nested`, child aggregations operate on the parent documents. For example:

~~~json
{
  "products": {
    "reverse_nested": {},
    "aggs": {
      "by_brand": {
        "terms": {
          "field": "brand"
        }
      },
      "avg_product_rating": {
        "avg": {
          "field": "rating"
        }
      }
    }
  }
}
~~~

Here `brand` and `rating` are fields on the root product. They can be aggregated because the scope has returned to the root.

Conversely, if you want to compute the average variant price, place `avg` before `reverse_nested`, while the aggregation is still in the nested scope:

~~~json
{
  "avg_variant_price": {
    "avg": {
      "field": "variants.price"
    }
  }
}
~~~

The field must belong to the right scope and have an appropriate numeric mapping.

## 5. Nested aggregation with multiple sub-aggregation levels

A real-world report might need:

- The number of variants per color.
- The average price of variants in each color.
- The number of unique parent products with a variant of that color.
- The brand distribution of those parent products.

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color",
            "size": 20
          },
          "aggs": {
            "avg_variant_price": {
              "avg": {
                "field": "variants.price"
              }
            },
            "products": {
              "reverse_nested": {},
              "aggs": {
                "by_brand": {
                  "terms": {
                    "field": "brand",
                    "size": 10
                  }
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

How to read it:

1. `variants.doc_count`: total nested variants belonging to the parents selected by the query.
2. `by_color.buckets[*].doc_count`: number of variants in each color.
3. `avg_variant_price.value`: average price of variants in the color bucket.
4. `products.doc_count`: number of unique parent products that have a variant in the color bucket.
5. `products.by_brand.buckets`: brand distribution across those parent products.

This is an example of **switching scopes back and forth**: root → nested → nested bucket → root → root bucket.

## 6. Filtering nested children inside an aggregation

This is the most error-prone area when combining nested queries and nested aggregations.

Suppose the top-level query finds products that have at least one red variant:

~~~json
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "term": {
          "variants.color": "red"
        }
      }
    }
  }
}
~~~

This query selects parent products that have at least one red nested child. However, when the aggregation enters `variants`, it sees **all variants of the selected parents**, not just the red ones.

If the aggregation should only count red variants, you must filter inside the nested scope:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "term": {
          "variants.color": "red"
        }
      }
    }
  },
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "red_variants": {
          "filter": {
            "term": {
              "variants.color": "red"
            }
          },
          "aggs": {
            "by_size": {
              "terms": {
                "field": "variants.size"
              },
              "aggs": {
                "products": {
                  "reverse_nested": {}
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

The two filters serve distinct roles:

- The top-level `nested` query selects which parent products appear in the results.
- The `filter` aggregation inside `variants` selects the specific nested children to include in statistics.

If you only need aggregations and not hits, you can sometimes omit the top-level nested query and filter all conditions inside the nested aggregation. The choice depends on whether the API needs to return hits, total, and aggregations over the same dataset.

### 6.1. Mistake: filtering parents while aggregating all children

For example, product P1 has:

~~~json
{
  "variants": [
    { "color": "red", "size": "M" },
    { "color": "black", "size": "S" }
  ]
}
~~~

The top-level nested query `color=red` selects P1. If the subsequent nested aggregation groups by color without a `filter` sub-aggregation, both `red` and `black` appear because the aggregation collects all nested variants of P1. This is correct according to scope semantics, though often different from what the query author intended.

### 6.2. Filtering parents and filtering children are two different conditions

| Goal | Condition placement |
| --- | --- |
| Only return parent products with at least one red variant | Top-level `nested` query |
| Only count red variants | `filter` sub-aggregation inside the nested aggregation |
| Both return matching parents and aggregate only matching children | Use both |
| Only aggregate red variants across the index without hits | Can use nested aggregation + filter alone |

Do not place nested filters into top-level `bool.filter` using direct field paths. Conditions on nested objects require a `nested` query in the root scope or a `filter` aggregation after entering the nested scope.

## 7. Complete example: products and variants

We build a catalog index with root and nested fields:

~~~http
PUT /catalog-nested-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "rating": { "type": "float" },
      "variants": {
        "type": "nested",
        "properties": {
          "sku": { "type": "keyword" },
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "price": { "type": "long" },
          "available": { "type": "boolean" }
        }
      }
    }
  }
}
~~~

Index three products:

~~~http
POST /catalog-nested-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"product_id":"p-1","name":"Áo khoác Urban","brand":"acme","category":"fashion","rating":4.6,"variants":[{"sku":"U-BLK-S","color":"black","size":"S","price":500000,"available":true},{"sku":"U-BLK-M","color":"black","size":"M","price":520000,"available":true},{"sku":"U-RED-L","color":"red","size":"L","price":650000,"available":false}]}
{"index":{"_id":"p-2"}}
{"product_id":"p-2","name":"Áo khoác Trail","brand":"nova","category":"fashion","rating":4.4,"variants":[{"sku":"T-RED-M","color":"red","size":"M","price":590000,"available":true},{"sku":"T-BLK-S","color":"black","size":"S","price":570000,"available":true}]}
{"index":{"_id":"p-3"}}
{"product_id":"p-3","name":"Balo City","brand":"acme","category":"accessory","rating":4.8,"variants":[{"sku":"C-BLK-20","color":"black","size":"20L","price":450000,"available":true},{"sku":"C-GRN-20","color":"green","size":"20L","price":470000,"available":true}]}
~~~

### 7.1. Count variants by color and unique products

~~~http
GET /catalog-nested-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color",
            "size": 10
          },
          "aggs": {
            "products": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
~~~

Expected results from the lab data:

| Color | Nested variants (`by_color.doc_count`) | Unique products (`products.doc_count`) |
| --- | ---: | ---: |
| black | 4 | 3 |
| red | 2 | 2 |
| green | 1 | 1 |

P1 has two black variants but counts as only one product in the `black` bucket. P2 has one black variant; P3 has one black variant. Thus the `black` bucket counts 4 nested documents and 3 parent products.

### 7.2. Aggregate only in-stock variants

~~~http
GET /catalog-nested-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "available_only": {
          "filter": {
            "term": {
              "variants.available": true
            }
          },
          "aggs": {
            "by_color": {
              "terms": {
                "field": "variants.color"
              },
              "aggs": {
                "products": {
                  "reverse_nested": {}
                },
                "avg_price": {
                  "avg": {
                    "field": "variants.price"
                  }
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

Results:

- In-stock black: 4 nested variants, 3 parent products.
- In-stock red: 1 nested variant, 1 parent product.
- In-stock green: 1 nested variant, 1 parent product.

P1's red variant is excluded because `available=false`.

### 7.3. Select products with an in-stock red variant and aggregate only matching variants

~~~http
GET /catalog-nested-lab/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "fashion"
          }
        },
        {
          "nested": {
            "path": "variants",
            "query": {
              "bool": {
                "filter": [
                  { "term": { "variants.color": "red" } },
                  { "term": { "variants.available": true } }
                ]
              }
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "red_available": {
          "filter": {
            "bool": {
              "filter": [
                { "term": { "variants.color": "red" } },
                { "term": { "variants.available": true } }
              ]
            }
          },
          "aggs": {
            "by_size": {
              "terms": {
                "field": "variants.size"
              },
              "aggs": {
                "products": {
                  "reverse_nested": {},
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
          }
        }
      }
    }
  }
}
~~~

Only P2 is returned because P1 has a red variant that is out of stock. The aggregation also filters nested children to count only in-stock red variants. The size `M` bucket has one nested variant; `reverse_nested` returns to P2; the corresponding brand is `nova`.

## 8. Multi-level nested aggregations

Some models have nested objects inside other nested objects, such as reviews containing multiple comments:

~~~json
{
  "properties": {
    "product_id": { "type": "keyword" },
    "reviews": {
      "type": "nested",
      "properties": {
        "reviewer": { "type": "keyword" },
        "rating": { "type": "integer" },
        "comments": {
          "type": "nested",
          "properties": {
            "author": { "type": "keyword" },
            "sentiment": { "type": "keyword" }
          }
        }
      }
    }
  }
}
~~~

Scope traversal path:

~~~mermaid
flowchart TD
    P["Root product"] --> R["Nested reviews"]
    R --> C["Nested reviews.comments"]
    C -->|reverse_nested path=reviews| R
    C -->|reverse_nested without path| P
~~~

Example aggregation:

~~~json
{
  "aggs": {
    "reviews": {
      "nested": {
        "path": "reviews"
      },
      "aggs": {
        "comments": {
          "nested": {
            "path": "reviews.comments"
          },
          "aggs": {
            "by_sentiment": {
              "terms": {
                "field": "reviews.comments.sentiment"
              },
              "aggs": {
                "review_level": {
                  "reverse_nested": {
                    "path": "reviews"
                  },
                  "aggs": {
                    "ratings": {
                      "avg": {
                        "field": "reviews.rating"
                      }
                    }
                  }
                },
                "product_level": {
                  "reverse_nested": {}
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

In this example:

- `comments` steps from nested `reviews` into nested `reviews.comments`.
- `review_level` returns to the nested `reviews` ancestor to aggregate `reviews.rating`.
- `product_level` returns to the root product.

To use `reverse_nested.path`, the path must be a nested ancestor of the current scope. You cannot use `path: "reviews"` if the current aggregation is not inside `reviews.comments`.

Deeply nested structures increase the complexity of mappings, queries, and aggregations. Only use them when the data genuinely needs to preserve nested relationships; if reports frequently traverse multiple levels, consider a flat document design or an appropriate materialized view.

## 9. Nested aggregations with metric aggregations

Metric aggregations can be placed in the appropriate scope:

| Requirement | Scope | Aggregation |
| --- | --- | --- |
| Average price across variants | Nested | `avg` on `variants.price` |
| Minimum price among variants | Nested | `min` on `variants.price` |
| Total stock across variants | Nested | `sum` on `variants.stock` |
| Average rating of products | Root | `avg` on `rating` after `reverse_nested` |
| Unique products per color | Root after `reverse_nested` | `reverse_nested.doc_count` |
| Brand distribution among those products | Root after `reverse_nested` | `terms` on `brand` |

Example combining min/max/avg variant price and product rating:

~~~json
{
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color"
          },
          "aggs": {
            "price_stats": {
              "stats": {
                "field": "variants.price"
              }
            },
            "products": {
              "reverse_nested": {},
              "aggs": {
                "avg_product_rating": {
                  "avg": {
                    "field": "rating"
                  }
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

`price_stats` is computed over the nested variants in the color bucket; `avg_product_rating` is computed over the unique parent products after `reverse_nested`. Do not place metrics in the wrong scope if you want business-meaningful results.

## 10. Nested terms aggregation and bucket accuracy

A `terms` aggregation on a nested field has the same distributed bucket issues as a regular `terms` aggregation:

- `size` determines the maximum number of buckets returned.
- `shard_size` affects how many candidate buckets each shard sends to the coordinating node.
- `sum_other_doc_count` indicates how many documents belong to buckets not returned in the top buckets.
- `doc_count_error_upper_bound` helps assess count approximation error in certain terms aggregation configurations.

When data is distributed across multiple shards with high cardinality, the top buckets on each shard may not match the global top buckets across the cluster. If high count accuracy is needed, consider increasing `shard_size` carefully, choosing an appropriate aggregation strategy, or using a `composite` aggregation to paginate through all buckets.

`reverse_nested.doc_count` also lives inside each bucket's aggregation tree; read the right node and scope. Do not sum parent counts across multiple buckets and treat that as the global unique root document count, because a single parent can appear in multiple buckets.

## 11. Combining nested queries with aggregations and post_filter

A catalog page might need:

- Hits containing only products with an in-stock variant.
- A color facet counting in-stock variants of those products.
- A brand facet counting parent products.

You can place root-level conditions in `query`, a nested condition to select parents, and a `filter` aggregation to restrict children. `post_filter` should only be used when you want to filter hits after aggregations have already been computed—for example, when facets need to show color choices independent of the currently selected color.

Distinguish the three scopes:

1. `query`: selects the input document set for both hits and aggregations.
2. `nested` + `filter` aggregation: switches scope and restricts which nested children are aggregated.
3. `post_filter`: filters hits after aggregations, without changing aggregation buckets.

Putting a filter in the wrong layer can result in correct hits with wrong facets, or correct facets with unwanted hit filtering. Explicitly specify whether each condition applies to parents or children.

## 12. Performance and limitations of nested

Nested preserves relationships at a cost:

- Each nested object is indexed as an additional Lucene document linked to its parent.
- A parent containing many nested objects can greatly increase the total Lucene document count.
- Nested queries and aggregations must switch between parent and child scopes.
- Deeply nested aggregations can create many buckets and increase heap usage.
- Updating a parent can require reindexing all nested documents belonging to that parent.

### 12.1. Controlling the number of nested fields and nested objects

Elasticsearch has index settings related to nested mappings, such as:

- `index.mapping.nested_fields.limit`: limits the number of distinct nested field mappings.
- `index.mapping.nested_objects.limit`: limits the number of nested objects in a single document.

Default values and adjustability depend on the version. Check your cluster/index settings before changing them; do not raise limits to hide a data model with too many nested objects.

### 12.2. When should you use nested?

Consider nested when:

- Attributes within each object array element must be queried together.
- You need to aggregate over individual array elements while keeping the link to the parent.
- Array sizes are bounded and updates are not overly frequent.

Nested is not strictly necessary when:

- Each field only needs to be searched independently without element-level correlation.
- Object arrays are very large or change continuously.
- Each element can be modeled as an independent document in a separate index.
- A denormalized table/collection already serves the query patterns well.

### 12.3. Optimizing aggregations

- Use a top-level query to limit root documents before aggregating.
- Use a `filter` aggregation to limit nested children in the right scope.
- Only request as many buckets as the UI needs; do not set `size` excessively high.
- Use `size: 0` when you only need aggregations and not hits.
- Avoid multi-level nested → terms → nested → terms chains when data can be pre-aggregated.
- Monitor `search.max_buckets` and field cardinality.
- Use the Profile API selectively for measurement; profiling has overhead.
- Benchmark with production-like counts of nested objects per parent.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `object` instead of `nested` when intra-array correlation is needed | Conditions can cross-match two different objects | Use `nested` mapping and a `nested` query |
| Using a `nested` query without re-filtering children inside the aggregation | Parents match, but unrelated sibling children are still aggregated | Add a `filter` sub-aggregation inside the nested scope |
| Reading `terms.doc_count` as the parent product count | Counts nested documents, inflating product counts | Use `reverse_nested.doc_count` |
| Using `reverse_nested` outside a nested scope | Invalid query | Place `reverse_nested` inside a `nested` aggregation |
| Specifying the wrong `path` | Does not return to a valid nested ancestor | Use the default root or a valid nested ancestor path |
| Aggregating a root field while still in nested scope | Missing values or empty aggregation | Reverse to root first |
| Aggregating a nested field after reversing to root | Wrong scope | Place the metric before `reverse_nested` |
| Summing parent counts across buckets | Double-counts products appearing in multiple buckets | Treat counts as unique per bucket |
| Increasing `terms.size` indefinitely | Increases bucket/heap usage and response size | Limit `size`, tune `shard_size`, or use `composite` |
| Nesting too deeply or having too many nested objects | Increases Lucene document count and query cost | Review the data model and mapping limits |
| Using `nested` for every object array | Unnecessary overhead | Only use when element-level correlation is required |

## 14. Lab: practicing Nested and Reverse Nested aggregations

Run this on a lab cluster where you have permission to create indices. The lab uses the mapping and data from Section 7.

### Step 1. Verify the mapping

~~~http
GET /catalog-nested-lab/_mapping
~~~

Verify that `variants.type` is `nested`. If the field was already created as `object`, you cannot directly change an existing field's type to `nested`; create a new index with the right mapping and reindex the data.

### Step 2. Check the number of nested variants

~~~http
GET /catalog-nested-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      }
    }
  }
}
~~~

With the lab data, `variants.doc_count` is 7 because the three products have a total of seven variants. This is the nested document count, not the product count.

### Step 3. Group by color and count parent products

Run the query from Section 7.1. Verify that the `black` bucket has 4 variants and 3 products; `red` has 2 variants and 2 products; `green` has 1 variant and 1 product.

### Step 4. Filter in-stock variants

Run the query from Section 7.2. Verify that P1's out-of-stock red variant is excluded from the statistics, even though parent P1 still exists in the index.

### Step 5. Filter both parent and child

Run the query from Section 7.3. Verify that only P2 is returned and the `by_size` aggregation counts only in-stock red nested variants.

### Step 6. Try removing the filter sub-aggregation

Create a variant of the lab query without the `red_available` filter while keeping the top-level nested query. Observe how the buckets now include sibling variants of the selected parent. Explain why a parent-level query does not automatically restrict a nested aggregation.

### Step 7. Test reverse_nested to root and reading a root field

Add `by_brand` under `reverse_nested`. Verify that the brand buckets come from the root products, not from nested variants.

### Step 8. Modify the data yourself

Add a product that has three black variants. Compare:

- The nested `black` bucket increases by three.
- The `reverse_nested` parent count increases by only one.

Then add a red variant to the same product and observe that the parent appears in both the `black` and `red` buckets.

## 15. Integration with Java API Client and Spring Data Elasticsearch

When using the Java API Client, build the aggregation tree following the same structure as REST:

1. Create a `nested` aggregation with path `variants`.
2. Add a `filter` aggregation if children need to be restricted.
3. Add `terms` on `variants.color`.
4. Add `reverse_nested` inside the bucket.
5. Add aggregations on root fields such as `brand` after returning to root.

Example builder skeleton with the Elasticsearch Java API Client:

~~~java
Aggregation productsByColor = Aggregation.of(a -> a
    .nested(n -> n.path("variants"))
    .aggregations("available_only", Aggregation.of(available -> available
        .filter(f -> f.term(t -> t
            .field("variants.available")
            .value(FieldValue.of(true))
        ))
        .aggregations("by_color", Aggregation.of(colors -> colors
            .terms(t -> t
                .field("variants.color")
                .size(20)
            )
            .aggregations("products", Aggregation.of(parents -> parents
                .reverseNested(r -> r)
                .aggregations("by_brand", Aggregation.of(brands -> brands
                    .terms(t -> t
                        .field("brand")
                        .size(10)
                    )
                ))
            ))
        ))
    ))
);

SearchRequest request = new SearchRequest.Builder()
    .index("catalog-nested-lab")
    .size(0)
    .aggregations("variants", productsByColor)
    .build();

SearchResponse<Void> response = client.search(request, Void.class);
~~~

This builder example illustrates modern Java API Client versions; imports and overload details may vary by version. Check compilation against your actual dependency. The aggregation tree must preserve the exact same scope as the JSON REST structure; reordering builder calls does not alter scope semantics.

### 15.1. Reading results

Aggregation responses in the Java API Client are represented as tagged unions. Extract the appropriate result variant matching the declared aggregation type:

- `nested()` to read a nested aggregation.
- `filter()` to read a filter aggregation.
- `sterms()` to read a keyword terms aggregation.
- `reverseNested()` to read a reverse nested result.
- `avg()`/`stats()` to read metric results.

Exact accessor names and result types depend on the version. Inspect the generated client API and handle null or missing aggregations when queries branch conditionally.

### 15.2. Spring Data Elasticsearch

Spring Data Elasticsearch supports native Elasticsearch queries and aggregations via `NativeQuery` and `ElasticsearchOperations`. For complex `nested`/`reverse_nested` trees, the clearest approach is to express the aggregation tree in Elasticsearch DSL and map the response according to your Spring Data version.

Do not assume `CriteriaQuery` can express every nested aggregation structure. If the abstraction does not fully support `reverse_nested` or requires specialized metadata extraction, use `NativeQuery` or the Java API Client directly in a repository adapter.

## 16. Self-check exercises

1. Why can a regular object array match `color=black` and `size=L` even when the two values belong to different elements?
2. How does `nested` mapping differ from `object` mapping in storage and querying?
3. Does a `nested` query select parent documents or return individual nested children as standalone hits?
4. Which nested children does a nested aggregation operate on if the top-level query has a nested condition?
5. Why is a `filter` sub-aggregation needed to count only matching children?
6. Inside a nested `terms` bucket, how do `doc_count` and `reverse_nested.doc_count` differ?
7. A product has three black variants. How much does it contribute to the nested count and to the parent count?
8. Which scope does `reverse_nested: {}` return to? When is `reverse_nested.path` used?
9. Why can `reverse_nested.path` only point to a nested ancestor?
10. To compute average variant price and average product rating, which metric goes before `reverse_nested` and which goes after?
11. Why can't you sum the parent counts of all color buckets to deduce the number of unique products?
12. When should you consider avoiding `nested` and using separate documents or denormalization instead?

## 17. Summary

**Nested mapping** preserves relationships between objects inside an array by indexing each element as a separate nested document. **Nested aggregation** steps from the root scope into the nested scope to aggregate those elements. **Reverse nested aggregation** returns to the parent or a nested ancestor, enabling unique parent document counts and aggregations over parent-scope fields.

When reading results, always identify the scope of each `doc_count`: `terms` buckets in a nested scope count nested documents; `reverse_nested.doc_count` counts unique parent documents within each bucket. If a top-level `nested` query selects parents, a nested aggregation can still see sibling children; use a `filter` sub-aggregation to restrict which nested documents are aggregated.

Nested and reverse nested aggregations are very useful for catalogs, orders, reviews, and models with object arrays that must preserve element correlation. In return, they increase Lucene document counts and query complexity. Designing mappings properly from the start, bounding nested objects, filtering early, and benchmarking aggregations against realistic data will keep reports accurate and stable in production.

### References

- [Elasticsearch – Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested)
- [Elasticsearch – Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query)
- [Elasticsearch – Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation)
- [Elasticsearch – Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation)
- [Elasticsearch – Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation)
- [Elasticsearch – Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elasticsearch Java API Client – Aggregations](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/aggregations)
- [Spring Data Elasticsearch – Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
