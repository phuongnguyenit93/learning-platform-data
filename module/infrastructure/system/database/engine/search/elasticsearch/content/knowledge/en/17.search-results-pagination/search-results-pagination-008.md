# Field collapsing and grouping matching results

## 1. Why group results together?

In the **Search Results and Pagination** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we explored how to query, sort, and paginate documents. A real result page sometimes contains multiple documents representing the same business entity.

For example, a store sells the same headphone model in multiple variants:

- Black, white, and blue colors.
- Different sizes or editions.
- Multiple sellers offering the same product.
- One product having multiple inventory records across warehouses.

If each variant is a separate document, a search query can return 10 variants of the exact same product in the top 20 results. Users see a repetitive list and struggle to discover other products.

Similarly, a news system may store multiple article versions, translations, or duplicates ingested from different sources. The UI may want to display only one representative result per original article.

Elasticsearch provides **field collapsing** to group hits sharing the same value of a field. For each group value, Elasticsearch picks one representative document based on sort order and returns a single hit for that group.

You can additionally use `inner_hits` to fetch the remaining documents in the same group—for instance, displaying the other colors or editions when a user expands a product.

### Learning objectives

After this lesson, you can:

1. Explain field collapsing and how a representative document is chosen for each group.
2. Distinguish `collapse` from `terms` aggregations, `composite` aggregations, and `top_hits`.
3. Design grouping fields with `keyword` or numeric types and doc values enabled.
4. Use `collapse` in the Search API to group product variants.
5. Choose an appropriate sort to determine the representative document.
6. Use `inner_hits` to expand documents within a group.
7. Understand the impact of `collapse` on total hits, aggregations, and pagination.
8. Recognize the limitations when combining `search_after` with `collapse`.
9. Control costs when there are many groups and inner hits.
10. Integrate field collapsing in Java or Spring Data Elasticsearch.

## 2. How does field collapsing work?

Field collapsing is a mechanism that groups search hits by the value of a field. Within each group, Elasticsearch returns only the top document according to the request's sort order.

Suppose an index has the documents:

| Document | product_id | variant_id | color | price |
| --- | --- | --- | --- | ---: |
| p-101-black | P-101 | V-101-B | black | 1.490.000 |
| p-101-white | P-101 | V-101-W | white | 1.590.000 |
| p-102-black | P-102 | V-102-B | black | 1.290.000 |
| p-102-blue | P-102 | V-102-U | blue | 1.250.000 |
| p-103-white | P-103 | V-103-W | white | 1.890.000 |

If collapsing by `product_id`, documents are divided into three groups:

- Group P-101: two variants, black and white.
- Group P-102: two variants, black and blue.
- Group P-103: one variant, white.

The Search API result contains at most three representative hits, one per group. Which document is selected depends on sorting.

```mermaid
flowchart TD
    Q["Search query"] --> D["Matching documents"]
    D --> G["Group by product_id"]
    G --> A["Group P-101"]
    G --> B["Group P-102"]
    G --> C["Group P-103"]
    A --> A1["Pick representative hit by sort"]
    B --> B1["Pick representative hit by sort"]
    C --> C1["Pick representative hit by sort"]
    A1 --> R["Collapsed hit list"]
    B1 --> R
    C1 --> R
```

### 2.1. Collapse does not merge data into a new document

Field collapsing does not create an aggregated document and does not merge fields from multiple documents. It selects one representative hit from each group.

If the representative document has `color = black`, the response does not automatically add the white color from the remaining document. To retrieve other variants, use `inner_hits`.

### 2.2. Group values must be clearly defined

The field used for collapsing should be a key representing the business entity:

- `product_id` to group variants of a product.
- `article_id` to group versions of an article.
- `canonical_url` to group duplicate content.
- `customer_id` to group orders by customer.
- `manufacturer_id` to group products by manufacturer.

Do not pick a field merely because it has many duplicate values. Clearly identify which entity the UI wants one result per item for.

### 2.3. Each document belongs to only one collapse value

Collapse is designed around a single-valued field. If a document has multiple values in the grouping field, you cannot use collapse as a mechanism to distribute the document across multiple independent groups. Normalize the data model or create an appropriate grouping field before indexing.

## 3. Mapping requirements for the collapse field

Field collapsing requires a field of type **keyword or numeric** with **doc values**. The field must be single-valued.

Suitable mapping:

```http
PUT /products-collapse-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "variant_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "color": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "updated_at": {
        "type": "date"
      },
      "available": {
        "type": "boolean"
      }
    }
  }
}
```

`product_id` is a `keyword` and has doc values enabled by default. This field is suitable for grouping variants by product.

### 3.1. Do not collapse directly on a text field

The `name` field above has type `text`, is tokenized, and lacks doc values by default. Therefore, do not use `name` directly as a collapse field.

If business logic genuinely needs to group by an intact string, declare a `keyword` subfield:

```json
{
  "name": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
```

You can then collapse by `name.keyword` if that value is single-valued and properly mapped. However, for business entities, a stable ID such as `product_id` is usually clearer than a display name.

### 3.2. What role do doc values play?

Doc values are a per-document data structure used by Elasticsearch/Lucene for operations such as sorting, aggregations, and certain field-value queries. Collapse uses field values indexed via doc values to determine groups.

Do not disable doc values on fields intended for collapsing. For `keyword` and numeric fields, doc values are usually enabled by default; check mappings if fields are customized.

### 3.3. Grouping fields must be single-valued

Unsuitable example:

```json
{
  "product_ids": ["P-101", "P-102"]
}
```

A document with multiple product IDs does not have single-group semantics. If a document needs to appear in multiple groups, redesign the data model or create separate join documents for each relationship.

### 3.4. Normalized values and case sensitivity

For a `keyword` field with a normalizer, the value used for collapsing is the value indexed per normalization rules. For example, `Acme` and `ACME` may collapse into the same group if the normalizer lowercases text.

For business IDs, enforce a consistent canonical rule at write time. Do not let the same entity carry varying letter casing or whitespace if they must belong to one group.

## 4. Preparing lab data: products and variants

We created the `products-collapse-lab` index in the previous section. Load data representing products with different colors and prices.

```http
PUT /products-collapse-lab/_doc/p-101-black?refresh=wait_for
{
  "product_id": "P-101",
  "variant_id": "V-101-B",
  "name": "Tai nghe Bluetooth chống ồn",
  "color": "black",
  "price": 1490000,
  "updated_at": "2026-11-10T08:00:00Z",
  "available": true
}

PUT /products-collapse-lab/_doc/p-101-white?refresh=wait_for
{
  "product_id": "P-101",
  "variant_id": "V-101-W",
  "name": "Tai nghe Bluetooth chống ồn",
  "color": "white",
  "price": 1590000,
  "updated_at": "2026-11-12T08:00:00Z",
  "available": true
}

PUT /products-collapse-lab/_doc/p-102-black?refresh=wait_for
{
  "product_id": "P-102",
  "variant_id": "V-102-B",
  "name": "Tai nghe Bluetooth thể thao",
  "color": "black",
  "price": 1290000,
  "updated_at": "2026-11-11T08:00:00Z",
  "available": true
}

PUT /products-collapse-lab/_doc/p-102-blue?refresh=wait_for
{
  "product_id": "P-102",
  "variant_id": "V-102-U",
  "name": "Tai nghe Bluetooth thể thao",
  "color": "blue",
  "price": 1250000,
  "updated_at": "2026-11-13T08:00:00Z",
  "available": false
}

PUT /products-collapse-lab/_doc/p-103-white?refresh=wait_for
{
  "product_id": "P-103",
  "variant_id": "V-103-W",
  "name": "Tai nghe chụp tai cao cấp",
  "color": "white",
  "price": 1890000,
  "updated_at": "2026-11-14T08:00:00Z",
  "available": true
}

PUT /products-collapse-lab/_doc/p-104-black?refresh=wait_for
{
  "product_id": "P-104",
  "variant_id": "V-104-B",
  "name": "Bàn phím cơ không dây",
  "color": "black",
  "price": 890000,
  "updated_at": "2026-11-15T08:00:00Z",
  "available": true
}
```

Verify data:

```http
GET /products-collapse-lab/_count
GET /products-collapse-lab/_mapping
```

If the index holds only the six sample documents and all writes succeeded, the expected count is 6.

The dataset includes one notable case: the blue variant of `P-102` is newer and cheaper, yet currently out of stock. We will use a filter to decide whether this variant participates in results.

## 5. Basic collapse by product_id

Query searching for headphone products and returning only one variant per product:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "size": 10
}
```

In the lab dataset:

- `P-101` has two variants but only one representative hit.
- `P-102` has two variants but only one representative hit.
- `P-103` has one variant and appears once.
- `P-104` does not match the headphone query so it does not appear.

The result contains at most three hits, corresponding to three product IDs. The representative document is chosen by default according to the search request's sort order; if no sort is declared, relevance score is the primary ranking criterion.

### 5.1. Collapse does not alter the query

`collapse` is applied after determining the set of documents matching the query. It does not change `match`, `filter`, or analyzers.

If a query matches no variants of `P-102`, the entire `P-102` group is absent. If one variant matches, the group can appear with its representative document chosen from the matching documents of that group.

### 5.2. A group can have multiple matching documents

Collapse does not mean indexing only one document per product. All variants remain separate documents that can be searched and filtered independently. Collapse only adjusts how the Search API presents hits.

## 6. Choosing the representative document via sort

Sorting determines which document is selected as representative within each group as well as the ordering between groups.

For example, favoring the most recently updated variant:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "updated_at": {
        "order": "desc"
      }
    },
    {
      "variant_id": {
        "order": "asc"
      }
    }
  ],
  "size": 10
}
```

For `P-101`, the white variant has a newer update date so it is chosen. For `P-102`, the blue variant is newer yet out of stock; because the query has not filtered availability yet, it can still be chosen as representative.

### 6.1. Sorting by relevance

If the goal is picking the variant best matching the query, sort by `_score`:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "updated_at": "desc"
    },
    {
      "variant_id": "asc"
    }
  ]
}
```

Score is the primary criterion; update date and variant ID break ties on equal scores.

### 6.2. Sorting by lowest price

If you want each group represented by its cheapest variant:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "price": {
        "order": "asc"
      }
    },
    {
      "variant_id": {
        "order": "asc"
      }
    }
  ]
}
```

This choice targets displaying the lowest price. It can pick out-of-stock variants unless an availability filter is present.

### 6.3. Tie-breaker sorting makes ordering more stable

If multiple documents in a group share the same score, price, or timestamp, add a secondary field with deterministic ordering such as `variant_id`. The secondary field should have stable values and a mapping suitable for sorting.

A sort tie-breaker makes representative selection more deterministic. It does not replace the collapse field; it only breaks ties among documents whose preceding sort values are equal.

## 7. Combining collapse with business filters

If you only want to display in-stock variants, put availability in `filter`:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "price": {
        "order": "asc"
      }
    }
  ]
}
```

For `P-102`, the blue variant is excluded from the document set because `available=false`. The black variant is the sole remaining representative.

### 7.1. What does filtering before collapse mean?

Collapse selects representatives from documents **already matching the query and filters**. Thus, filters directly affect which variants can represent a group.

For example:

- No filter: `P-102` may be represented by the blue variant.
- Filter `available=true`: blue is excluded, black becomes representative.
- Filter by color black: only black variants are considered.
- Filter by price range: only variants within the range participate in the group.

### 7.2. Do not use collapse to exclude ineligible documents

Collapse is not an eligibility mechanism. If a group has both valid and invalid variants, sorting might mistakenly pick an invalid variant if the query fails to filter properly.

Place mandatory conditions such as active status, tenant, access rights, and price ranges inside the query/filter before collapsing.

## 8. Reading the response and understanding total hits

An abbreviated response might look like:

```json
{
  "took": 5,
  "timed_out": false,
  "hits": {
    "total": {
      "value": 5,
      "relation": "eq"
    },
    "hits": [
      {
        "_id": "p-101-black",
        "_score": 1.8,
        "_source": {
          "product_id": "P-101",
          "variant_id": "V-101-B",
          "color": "black"
        },
        "sort": [1.8, "V-101-B"]
      },
      {
        "_id": "p-102-black",
        "_score": 1.5,
        "_source": {
          "product_id": "P-102",
          "variant_id": "V-102-B",
          "color": "black"
        },
        "sort": [1.5, "V-102-B"]
      }
    ]
  }
}
```

This is an illustrative response, not fixed lab scores.

Key point: `hits.total.value` is the number of documents matching the query before collapsing, not the number of unique groups. `hits.hits` is the collapsed list.

For example, if five documents match across only three distinct product IDs:

- `hits.total.value` can be 5.
- `hits.hits` may contain only 3 representative hits if `size` is large enough.

### 8.1. Do not infer total group count from total hits

Collapse does not return the total number of unique groups. If the UI needs to display "120 products", you cannot use `hits.total.value` for that figure when each product has multiple variants.

You can use an appropriate aggregation to count groups, while understanding the cost and accuracy of that aggregation.

### 8.2. track_total_hits still counts documents

`track_total_hits` controls counting matching documents. It does not convert total hits into the post-collapse group count.

If the UI only needs a "Show more" button, consider `track_total_hits: false` to reduce exact counting overhead. If matching document counts are needed, enable suitable tracking; if group counts are needed, use a dedicated aggregation.

## 9. Using inner_hits to retrieve documents within a group

Collapse returns only the representative document. If the UI needs to display remaining variants, declare `inner_hits`:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id",
    "inner_hits": {
      "name": "variants",
      "size": 5,
      "sort": [
        {
          "price": {
            "order": "asc"
          }
        }
      ]
    }
  },
  "size": 10
}
```

Inside each representative hit, the response includes an `inner_hits.variants` section containing the other documents sharing the same product ID and matching the query.

### 9.1. Response shape

A hit may have the abbreviated structure:

```json
{
  "_id": "p-101-black",
  "_source": {
    "product_id": "P-101",
    "variant_id": "V-101-B",
    "color": "black"
  },
  "inner_hits": {
    "variants": {
      "hits": {
        "total": {
          "value": 2,
          "relation": "eq"
        },
        "hits": [
          {
            "_id": "p-101-black",
            "_source": {
              "variant_id": "V-101-B",
              "color": "black",
              "price": 1490000
            }
          },
          {
            "_id": "p-101-white",
            "_source": {
              "variant_id": "V-101-W",
              "color": "white",
              "price": 1590000
            }
          }
        ]
      }
    }
  }
}
```

Actual response structures also contain metadata like `_index`, `_score`, and sort values depending on the request. The inner hits array is capped by `size` in the configuration.

### 9.2. Inner hits are not all documents in the index

Inner hits return documents within the group that satisfy the search request's query scope. If a variant is excluded by the query or filter, it will not appear in `inner_hits`.

If the UI needs to show every variant including ones that did not match the search query, consider querying separately by product ID or designing the query/filter accordingly. Do not assume inner hits automatically bypass the parent query conditions.

### 9.3. Naming inner_hits

The name `variants` helps clients distinguish inner hit sets when a response has multiple expansion types. Pick meaningful business names like `offers`, `versions`, or `variants` rather than relying on default names.

## 10. Controlling inner_hits cost

`inner_hits` can generate extra search work for each returned group. If a page returns 50 groups and each group expands many variants, the number of sub-queries can be substantial.

Example:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id",
    "inner_hits": {
      "name": "top_variants",
      "size": 3,
      "sort": [
        {
          "price": {
            "order": "asc"
          }
        }
      ]
    },
    "max_concurrent_group_searches": 4
  },
  "size": 20
}
```

`max_concurrent_group_searches` caps the number of concurrent per-group inner-hit searches executed simultaneously. Tune this value to balance throughput, latency, and cluster load.

### 10.1. Limit inner hits size

Do not set inner hits `size` too high if the UI only shows a few variants. If each group has hundreds of documents, loading all of them bloats the response and increases fetch work.

A reasonable pattern:

- Result list page: one representative per group.
- Product card: at most 2–3 featured variants.
- Product detail page: separate query for all variants if needed.

### 10.2. Many groups multiplied by many inner hits

Cost scales with the number of groups returned and the number of inner hits expanded. For example, 30 groups × 10 variants can generate far more data and work than 10 groups × 2 variants.

Measure latency when varying outer `size` and `inner_hits` `size`. Monitor CPU, search thread pool, response bytes, and fetch duration.

### 10.3. Inner hits do not replace every detail query

If a user clicks a product to view all variants, a dedicated endpoint by `product_id` is usually easier to cache, authorize, and paginate. Use inner hits for small inline expansions on the search page itself.

## 11. Collapse combined with aggregations

Collapse only alters the hits list; aggregations in the same Search API request are still computed over the set of documents matching the query, before hits are collapsed.

Example:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "aggs": {
    "by_color": {
      "terms": {
        "field": "color",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  },
  "size": 10
}
```

`hits.hits` has only one representative per product ID, yet `aggregations.by_color` and `average_price` still compute over every document matching the query.

This is critical: if a product has three color variants, aggregations may count all three documents even though hits display only one product.

### 11.1. When do aggregations need to compute at the group level?

If business logic needs statistics per product rather than per variant, collapse does not automatically convert aggregations to group-level. Use an aggregation on the grouping field, optionally paired with metrics or `top_hits` to fetch a representative per bucket.

Example:

```http
POST /products-collapse-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "aggs": {
    "products": {
      "terms": {
        "field": "product_id",
        "size": 100
      },
      "aggs": {
        "cheapest_variant": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "price": {
                  "order": "asc"
                }
              }
            ]
          }
        },
        "lowest_price": {
          "min": {
            "field": "price"
          }
        }
      }
    }
  }
}
```

Here, each bucket represents one product ID. The `top_hits` sub-aggregation fetches the cheapest variant and `min` calculates the lowest price.

### 11.2. Collapse or terms + top_hits?

| Need | Choice |
| --- | --- |
| Search page needing one representative hit per group | Collapse |
| Need bucket metrics per group | Terms aggregation |
| Need representative document and metrics within each group | Terms + `top_hits` |
| Need to traverse all groups with bucket pagination | Composite aggregation |
| Need approximate unique group count on large sets | Cardinality aggregation |
| Need a list of groups ranked by representative document relevance | Collapse is usually more suitable |

Collapse is a hits-oriented feature. Aggregations are analysis/bucketing tools. Choose based on the response shape the application needs.

## 12. Counting unique groups

Collapse does not return the total number of groups. If the UI needs the unique group count, there are a few options.

### 12.1. Cardinality aggregation

`cardinality` estimates the number of distinct values:

```http
POST /products-collapse-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "aggs": {
    "unique_products": {
      "cardinality": {
        "field": "product_id"
      }
    }
  }
}
```

Cardinality aggregation uses an approximate algorithm and can have error margins. `precision_threshold` lets you tune the accuracy-vs-memory trade-off within supported limits:

```json
{
  "cardinality": {
    "field": "product_id",
    "precision_threshold": 3000
  }
}
```

Do not treat cardinality results as strictly exact counts when business logic requires exact numbers.

### 12.2. Terms aggregation

`terms` returns buckets for the most common values, capped by `size`. With data spread across multiple shards, bucket counts and document counts can be affected by shard candidate selection and parameters such as `shard_size`.

Terms suits top categories/brands/products by bucket, not sequential pagination through every bucket.

### 12.3. Composite aggregation

If you need to traverse unique groups batch by batch, `composite` aggregation supports bucket pagination via `after_key`:

```http
POST /products-collapse-lab/_search
{
  "size": 0,
  "aggs": {
    "products": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "product_id": {
              "terms": {
                "field": "product_id"
              }
            }
          }
        ]
      }
    }
  }
}
```

Take `after_key` from the response and pass it back in the next request. Composite aggregation serves bucket pagination; it differs from hits `search_after` and differs from PIT + Search After.

## 13. Collapse with from/size pagination

You can use `from` and `size` alongside `collapse` for shallow pagination:

```http
POST /products-collapse-lab/_search
{
  "from": 0,
  "size": 2,
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "_score": "desc"
    }
  ]
}
```

The next page can use `from: 2` with the same query and sort. `from` and `size` apply to the collapsed result list.

### 13.1. Deep pagination limits still apply

Collapse does not eliminate result window limits. Deep pagination with `from/size` still has to process results preceding the target position and remains constrained by `index.max_result_window`.

For very large lists, review the constraints of `search_after` with `collapse` before selecting cursor pagination.

### 13.2. Data changing between pages

If using `from/size` without a snapshot view, added or updated documents can shift group order between two requests. Users may encounter duplicate or skipped groups.

If consistency is required, design appropriate snapshot/pagination and check `collapse` compatibility with `search_after` for your version. Do not assume `collapse` supports every combination of PIT, sort, and cursor like a regular search.

## 14. search_after with collapse has important restrictions

Elasticsearch imposes specific constraints when combining `collapse` with `search_after`:

- The collapse field must match the sort field.
- That field must be the primary sort field.
- No secondary sort fields may be added.

Supported structure example:

```http
POST /products-collapse-lab/_search
{
  "size": 20,
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "sort": [
    {
      "product_id": "asc"
    }
  ],
  "search_after": [
    "P-120"
  ]
}
```

The next request uses the `product_id` sort value from the previous page's last hit.

### 14.1. Implications for relevance ranking

If collapsing by `product_id` and sorting also by `product_id`, results are paginated by product ID rather than by relevance score.

This may not suit search pages requiring groups ranked by relevance. You cannot arbitrarily sort by `_score` and append `product_id` as a tie-breaker in this `search_after` + `collapse` configuration.

### 14.2. Alternatives when deep pagination by relevance is needed

If requirements simultaneously demand:

- One representative hit per product ID.
- Ranking groups by score or update date.
- Deep, consistent cursor pagination.

then consider a different model—such as indexing at the product level with one document per product ID, or using aggregations/composite with an appropriate ranking strategy.

Another option is shallow pagination with collapse if scale and result window allow. Evaluate trade-offs before designing the API.

## 15. Collapse across multiple indices and aliases

You can search across an alias or multiple indices and collapse on a field:

```http
POST /products-read/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  }
}
```

When an alias points to multiple indices, the collapse field must have compatible mappings across every participating index:

- Same `keyword` or numeric type.
- Doc values enabled.
- Same ID semantics.
- Same value normalization rules if applicable.

If one index uses `product_id` as `keyword` while another uses numeric or `text`, requests may error or produce unexpected semantics.

### 15.1. IDs must be unique within the grouping scope

If `product_id` is only unique per tenant, two tenants could share the same ID and get collapsed together during a system-wide search.

In that case, create a composite group key such as `tenant_product_key`, or restrict the query with a tenant filter before collapsing. Do not rely on ID uniqueness assumptions if the schema does not guarantee them.

### 15.2. Routing does not replace a group key

Routing determines which shard receives a document; the collapse field determines logical grouping in results. These are two distinct concepts.

Multiple documents sharing a product ID could be written with different routing if the design permits, yet collapse still groups by field value when searching across the corresponding shard scope. To avoid fan-out or skewed data, design routing and group keys consistently.

## 16. Missing field values and non-standard data

A grouping field should have clear values. If documents lack `product_id`, do not let missing-key documents slip into results without a policy.

You can exclude documents lacking a group key:

```http
POST /products-collapse-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe"
          }
        }
      ],
      "filter": [
        {
          "exists": {
            "field": "product_id"
          }
        }
      ]
    }
  },
  "collapse": {
    "field": "product_id"
  }
}
```

If business logic wants to keep documents lacking an ID, normalize them with a distinct key carrying explicit semantics. Do not assign a single generic default value to every document missing an ID if doing so lumps unrelated entities into one group.

### 16.1. Validating group key quality at ingest time

At the application layer or ingest pipeline:

- Ensure product ID is non-empty.
- Normalize whitespace and letter casing per convention.
- Ensure all variants of the same product share the exact same ID.
- Do not reuse IDs for different products.
- Keep the field single-valued.
- Test for duplicate or missing data.

Collapse reflects indexed data; it does not repair bad group keys.

## 17. Key limitations and interactions to know

Before choosing collapse, keep these points in mind:

| Feature | Behavior / note |
| --- | --- |
| Field type | `keyword` or numeric with doc values |
| Cardinality | Grouping field should be single-valued |
| Hit results | One representative document per group value |
| Sort | Determines representative document and group ordering |
| Total hits | Counts matching documents before collapse, not group count |
| Aggregations | Run on matching document set, not collapsed hits |
| `inner_hits` | Expands documents within groups, carries extra cost |
| `from/size` | Can be used for shallow pagination |
| `search_after` | Constrained so collapse field must be the sole/primary sort field |
| `scroll` | Not supported in combination with collapse |
| Multiple indices | Collapse field mappings must be compatible |
| Missing key | Needs an explicit data policy |

### 17.1. Collapse is not a general-purpose group-by

If you need to sum revenue per product, count variants, or compute minimum prices, use aggregations. Collapse only selects a representative hit per group.

### 17.2. Collapse does not reduce indexed document counts

All variants remain stored in the index. Collapse does not reduce storage, deduplicate data, or modify stored records.

### 17.3. Scroll does not work with collapse

If you need to scan millions of documents in batches, choose scroll or PIT + `search_after` based on the use case and API constraints. Collapse is not supported with scroll. To export one row per group, consider `composite` aggregation or building an entity-level index.

## 18. Performance and workload design

Collapse is usually appropriate when the UI needs one representative hit per group. However, cost still depends on cardinality, sorting, and inner hits.

### 18.1. Cardinality of the grouping field

If one million documents have only 10,000 product IDs, collapse consolidates many documents into relatively large groups. If nearly every document has a unique ID, group count approaches document count and hit reduction benefits may be small.

### 18.2. Sort fields and doc values

Sorting on `keyword`, numeric, or `date` fields with proper doc values is usually a good choice. Avoid designs requiring fielddata on `text` fields or complex per-hit scripts.

### 18.3. Reduce documents before collapsing

Filter by category, tenant, availability, or price range to narrow eligible documents before collapsing. This both aligns with business logic and reduces work.

Never omit security filters to gain speed. Authorization must be enforced at the server layer and via Elasticsearch security.

### 18.4. Keep inner_hits small

Expand only the number of variants the UI genuinely needs. Separate product detail queries from the search endpoint if many variants must be returned.

### 18.5. Benchmark on representative data

Benchmarks should reflect:

- Total document count.
- Number of unique group values.
- Group size distribution.
- Sort fields and frequency of tied values.
- Groups per page.
- Inner hits per group.
- Shard count and concurrent load.
- Response size.

Measure latency p50/p95/p99, CPU, heap, search thread pool, and response bytes. A six-document lab index verifies semantics only and is insufficient for production performance conclusions.

## 19. Java and Spring Data Elasticsearch integration

In Java, the Search API can express collapse via query builders or native search requests depending on the Elasticsearch Java API Client and Spring Data Elasticsearch versions.

Pseudocode illustrating structure:

```java
// Pseudocode: builder/API names depend on library version.
SearchRequest request = SearchRequest.of(s -> s
    .index("products-collapse-lab")
    .query(q -> q
        .match(m -> m
            .field("name")
            .query("tai nghe bluetooth")
        )
    )
    .collapse(c -> c
        .field("product_id")
        .innerHits(i -> i
            .name("variants")
            .size(3)
        )
    )
    .size(20)
);

// Send request via Elasticsearch Java API Client.
```

This is pseudocode and is not guaranteed to compile verbatim across all versions. Some builder versions represent inner hits and sorts with different types.

### 19.1. What should the service layer own?

- Choose the collapse field from server-side configuration.
- Validate queries and filters by tenant.
- Keep sort aligned with representative semantics.
- Cap `size` and `inner_hits` `size`.
- Verify the field mapping has doc values.
- Interpret total hits as document counts, not group counts.
- Process `inner_hits` responses when present.
- Do not let the frontend supply arbitrary field names to collapse on.

### 19.2. Spring Data Elasticsearch

Spring Data Elasticsearch supports building Search Queries via abstractions like `NativeQuery`/`ElasticsearchOperations` depending on version. Support for expressing `collapse` and `inner_hits` depends on the Spring Data version and underlying client.

If your current abstraction does not expose full collapse options, use the corresponding native request/builder or specialized client API. Verify actual dependencies and response mapping before writing an adapter.

Never concatenate Query DSL JSON from user input. Use builders or controlled serializers.

## 20. Comprehensive lab

The lab uses the `products-collapse-lab` index created in section 4.

### Exercise A — Fetch one hit per product

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id"
  },
  "size": 10
}
```

Record the hit count after collapse and the document count in `hits.total`. Explain why the two numbers can differ.

### Exercise B — Changing sort

Run three times:

1. Sort by `_score desc`.
2. Sort by `updated_at desc`.
3. Sort by `price asc`.

For each product ID, record which variant was picked as representative and explain based on sort.

### Exercise C — Filtering availability

Add `available=true` to the filter. Verify the blue variant of `P-102` is no longer picked. Compare the representative of `P-102` before and after filtering.

### Exercise D — Expanding inner hits

```http
POST /products-collapse-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "collapse": {
    "field": "product_id",
    "inner_hits": {
      "name": "variants",
      "size": 3,
      "sort": [
        {
          "price": "asc"
        }
      ]
    },
    "max_concurrent_group_searches": 2
  }
}
```

Observe the representative document and the variants inside `inner_hits.variants`. Try reducing `size` to 1 and raising it to 5.

### Exercise E — Comparing with terms + top_hits

```http
POST /products-collapse-lab/_search
{
  "size": 0,
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "aggs": {
    "products": {
      "terms": {
        "field": "product_id",
        "size": 20
      },
      "aggs": {
        "representative": {
          "top_hits": {
            "size": 1,
            "sort": [
              {
                "price": "asc"
              }
            ]
          }
        }
      }
    }
  }
}
```

Compare the response shape and usage goals with `collapse`. Explain why aggregations are more convenient when bucket metrics are needed.

### Exercise F — Counting unique groups

Run a `cardinality` aggregation on `product_id`. Compare the estimated number against the real number of groups in the lab dataset. Note that cardinality can have approximation errors on large datasets.

### Exercise G — Checking pagination

Try `from/size` with `collapse`. Then review the constraint for using `search_after`: the collapse field must match the sort field with no secondary sort. Explain why this constraint does not fit every relevance-ranked search page.

### Exercise H — Recording results

| Query | Document total | Representative hits | Observed groups | Notes |
| --- | ---: | ---: | ---: | --- |
| Collapse by `product_id` | … | … | … | … |
| Collapse + availability | … | … | … | … |
| Collapse + `inner_hits` | … | … | … | … |
| Terms + `top_hits` | … | … | … | … |
| Cardinality | … | … | … | … |

Fill in actual cluster responses. Do not use predicted scores or group counts.

## 21. Pre-production checklist for field collapsing

- [ ] Correctly identified the entity to group.
- [ ] Selected a `keyword` or numeric field with doc values.
- [ ] Ensured the grouping field is single-valued.
- [ ] Normalized group keys during ingest.
- [ ] Handled documents missing the group key.
- [ ] Placed hard filters before collapse.
- [ ] Chosen a sort defining the business-correct representative.
- [ ] Added a stable tie-breaker sort if needed.
- [ ] Understood `hits.total` is matching document count.
- [ ] Used separate aggregations if group counts or per-group metrics are required.
- [ ] Bounded `inner_hits` `size` and concurrent group searches.
- [ ] Verified compatible mappings when searching across aliases/multiple indices.
- [ ] Verified `search_after` constraints if deep pagination is required.
- [ ] Avoided combining collapse with scroll.
- [ ] Benchmarked under realistic group distributions and load.
- [ ] Restricted field/query options on the backend and enforced authorization.

## 22. Self-check questions

1. What problem does field collapsing solve in result pages?
2. Based on what factor does collapse select the representative document within each group?
3. Why must the collapse field be `keyword` or numeric with doc values?
4. Can you collapse directly on a `text` field?
5. Why should the group key be single-valued?
6. Does collapse create a new document containing merged data?
7. How does sorting affect representative selection?
8. Where should availability filters be placed?
9. What is `inner_hits` used for?
10. Why can `inner_hits` make queries expensive?
11. What does `max_concurrent_group_searches` control?
12. Does `hits.total.value` after collapse count documents or groups?
13. Do aggregations run on the collapsed hits?
14. When should you use `terms` + `top_hits` instead of `collapse`?
15. Does `cardinality` aggregation return a strictly exact group count?
16. What does `composite` aggregation use `after_key` for?
17. What is the constraint on `search_after` with `collapse`?
18. Why does `collapse` not support `scroll`?
19. What happens if product IDs are not unique across tenants?
20. Which metrics should be checked when benchmarking `inner_hits`?

**Takeaway:** Field collapsing groups matching documents by a `keyword` or numeric field with doc values and returns one representative document per group according to sort order. Use `inner_hits` when variants need expanding; use aggregations when buckets, metrics, or group counts are needed. `hits.total` still reflects matching document count, not group count. Normalize group keys, filter mandatory conditions before collapsing, limit inner hits, and check pagination constraints before deploying to production.
