# Designing Multi-Dimensional Filters for Search Pages

## 1. What problem does faceted search solve?

A product search page usually has a keyword input box and a list of results. When a catalog is large, users need to narrow results across multiple criteria:

- Category: keyboard, mouse, monitor.
- Brand: Logitech, Keychron, Dell.
- Price range: under 1M, 1–3M, over 3M.
- Status: in stock, out of stock.
- Delivery region or store.
- Creation or update time.

The UI can display counts next to each option:

```text
Category
  Keyboard (124)
  Mouse (86)
  Monitor (42)

Brand
  Logitech (70)
  Keychron (35)
  Dell (21)

Price
  Under 1,000,000 VND (18)
  1,000,000–3,000,000 VND (96)
  Over 3,000,000 VND (138)
```

This UI pattern is called **faceted search**: users combine a text query with facets to explore and filter the result set. Elasticsearch can return both hits and facet statistics in a single Search request using Query DSL and aggregations.

The main challenge lies in filter semantics. When a user selects "Keyboard" and "Logitech", hits must satisfy both selections. However, the Category facet should still show counts per category within the Logitech brand context; the Brand facet should still show counts per brand within the Keyboard context. If every facet were restricted by all selected filters, alternative options could disappear or leave only the single currently selected bucket.

This lesson belongs to the **Advanced Aggregations** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module covers indexing, full-text search, and document analytics—from mapping, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shards, query optimization, security, and Java/Spring Data Elasticsearch integration.

### Learning objectives

After this lesson, you will be able to:

1. Design a faceted search flow consisting of query, mandatory filters, selected filters, and aggregations.
2. Distinguish query filters, `post_filter`, `filter` aggregation, and `filters` aggregation.
3. Build self-excluding facet counts so each facet ignores its own current selection.
4. Design OR semantics within the same facet and AND semantics across different facets.
5. Build facets for keyword, numeric range, date, and nested fields.
6. Handle selected values, bucket counts, approximation errors, and cardinality.
7. Bound bucket counts and optimize performance.
8. Integrate queries into Java/Spring APIs and manage filter state in the frontend.

## 2. Data model and document grain

The primary example uses a product catalog. One document represents one product, with these attributes:

| Field | Mapping type | Role |
|---|---|---|
| `product_id` | `keyword` | Product ID |
| `tenant_id` | `keyword` | Tenant-level data scope |
| `name` | `text` | Full-text search |
| `description` | `text` | Full-text search |
| `category` | `keyword` | Category facet |
| `brand` | `keyword` | Brand facet |
| `region` | `keyword` | Region facet |
| `status` | `keyword` | Product status |
| `price` | `long` or `scaled_float` | Price facet and sorting |
| `available` | `boolean` | In-stock filter |
| `created_at` | `date` | Time facet |
| `variants` | `nested` | Correlated variant attributes |

Facets typically use `keyword`, numeric, or `date` fields. Never aggregate directly on a default `text` field just to retrieve option lists; declare a multi-field when both full-text search and exact-value grouping are required:

```json
{
  "name": {
    "type": "text",
    "fields": {
      "raw": {
        "type": "keyword"
      }
    }
  }
}
```

Search on `name`; run `terms` aggregation on `name.raw` if you actually need a facet on exact names.

### 2.1. One document represents one product

In this example, the `doc_count` of the `category` facet is the number of products in that category. If an index stored one document per SKU/variant or one document per order line, the meaning of `doc_count` would change. Clarify document grain before labeling counts in the UI.

### 2.2. Create the lab index

```http
PUT /catalog-facets-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "region": { "type": "keyword" },
      "status": { "type": "keyword" },
      "price": { "type": "long" },
      "available": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
```

`number_of_replicas: 0` is for a single-node lab only. Production requires replicas matching availability and cluster topology needs.

### 2.3. Index sample data

```http
POST /catalog-facets-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-001"}}
{"product_id":"p-001","tenant_id":"tenant-a","name":"Logitech wireless keyboard","description":"Compact wireless keyboard for office","category":"keyboard","brand":"Logitech","region":"south","status":"active","price":1290000,"available":true,"created_at":"2026-01-05T10:00:00+07:00"}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","tenant_id":"tenant-a","name":"Keychron mechanical keyboard","description":"Mechanical keyboard with hot swap switches","category":"keyboard","brand":"Keychron","region":"north","status":"active","price":2890000,"available":true,"created_at":"2026-02-10T10:00:00+07:00"}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","tenant_id":"tenant-a","name":"Dell office monitor","description":"Monitor for productivity and office use","category":"monitor","brand":"Dell","region":"south","status":"active","price":4290000,"available":true,"created_at":"2026-02-15T10:00:00+07:00"}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","tenant_id":"tenant-a","name":"Logitech gaming mouse","description":"Wireless gaming mouse with optical sensor","category":"mouse","brand":"Logitech","region":"south","status":"active","price":890000,"available":true,"created_at":"2026-03-01T10:00:00+07:00"}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","tenant_id":"tenant-a","name":"Keychron compact keyboard","description":"Compact mechanical keyboard for travel","category":"keyboard","brand":"Keychron","region":"central","status":"active","price":1990000,"available":false,"created_at":"2026-03-12T10:00:00+07:00"}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","tenant_id":"tenant-a","name":"Dell ultrawide monitor","description":"Wide display for design and productivity","category":"monitor","brand":"Dell","region":"north","status":"active","price":7990000,"available":true,"created_at":"2026-04-01T10:00:00+07:00"}
{"index":{"_id":"p-007"}}
{"product_id":"p-007","tenant_id":"tenant-a","name":"Logitech office mouse","description":"Ergonomic mouse for office work","category":"mouse","brand":"Logitech","region":"north","status":"inactive","price":650000,"available":false,"created_at":"2026-04-10T10:00:00+07:00"}
{"index":{"_id":"p-008"}}
{"product_id":"p-008","tenant_id":"tenant-b","name":"Logitech keyboard","description":"Wireless keyboard","category":"keyboard","brand":"Logitech","region":"south","status":"active","price":1190000,"available":true,"created_at":"2026-04-12T10:00:00+07:00"}
{"index":{"_id":"p-009"}}
{"product_id":"p-009","tenant_id":"tenant-a","name":"Generic USB hub","description":"USB hub for laptop accessories","category":"accessory","brand":"Generic","region":"central","status":"active","price":390000,"available":true,"created_at":"2026-05-02T10:00:00+07:00"}
```

The bulk body uses NDJSON, not a JSON array. Each action and source is on its own line; real requests require a trailing newline. Check `errors` and each item in `items`.

## 3. Processing flow of a faceted search request

A request typically consists of four parts:

1. **Text query:** keywords entered by the user, e.g., `wireless keyboard`.
2. **Mandatory filters:** system-enforced conditions such as tenant, access permissions, and allowed statuses.
3. **Selected facet filters:** options currently enabled by the user, such as category, brand, region, and price range.
4. **Facet aggregations:** statistics for displayable options along with their counts.

Data flow:

```text
Text query + mandatory filters
              |
              v
       Search query scope
              |
       +------+------------------------+
       |                               |
       v                               v
  post_filter                    aggregations
  selected facets                facet-specific filters
       |                         (exclude own dimension)
       v                               |
   Search hits                         v
   after all selections           Facet buckets + counts
       |                               |
       +---------------+---------------+
                       v
             Search response
                       |
                       v
             Faceted search UI
```

Key points:

- Query filters apply to both hits and aggregations.
- `post_filter` applies to hits after aggregations have been computed.
- `filter` aggregation applies conditions to a single aggregation branch.
- To make each facet reflect other facets' selections while ignoring its own, build a separate filter for each facet.

## 4. Query filter, post_filter, and filter aggregation

These three mechanisms are easily confused, yet they operate at different scopes.

| Mechanism | Affects hits | Affects aggregations | Purpose |
|---|---|---|---|
| `query.bool.filter` | Yes | Yes | Mandatory baseline conditions and shared data scope |
| `post_filter` | Yes | No | Applies selected facets to hits while keeping aggregations at query scope |
| `filter` aggregation | Does not filter hits directly | Filters only the branch containing it | Computes a facet over a dedicated subset |
| `filters` aggregation | Does not filter hits directly | Creates multiple buckets for multiple filters | Aggregates predefined condition groups |

### 4.1. Place mandatory filters in query

Tenant and access control must be enforced server-side:

```json
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless keyboard",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

All hits and aggregations below are scoped to `tenant-a` and `status=active`. Never put security conditions in `post_filter` controlled by clients.

### 4.2. Place selected facets in post_filter

Suppose the user selects `category=keyboard` and `brand=Logitech`:

```http
GET /catalog-facets-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "term": { "category": "keyboard" } },
        { "term": { "brand": "Logitech" } }
      ]
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 20
      }
    }
  }
}
```

Hits only include Logitech keyboards in `tenant-a` that are `active`. The `categories` aggregation is unaffected by `post_filter`; it aggregates categories across the query scope (`tenant-a` and `active`).

This behavior is helpful when you want facets not to shrink due to user selections. However, if you want category counts to still reflect selected brand/region filters while ignoring the category selection itself, use self-excluding filter aggregations as shown in the next section.

## 5. OR within one facet, AND across facets

Common semantics in faceted search:

- Selecting multiple values within the same facet is typically OR.
- Selecting values across different facets is typically AND.

Example:

```text
category = keyboard OR mouse
brand = Logitech OR Keychron
region = south

Result:
(keyboard OR mouse)
AND (Logitech OR Keychron)
AND south
```

### 5.1. Terms query expresses OR

```json
{
  "terms": {
    "brand": ["Logitech", "Keychron"]
  }
}
```

A document matches if `brand` has any of the listed values. With multi-valued fields, it only needs at least one value intersecting the terms list.

### 5.2. Bool filter expresses AND

```json
{
  "bool": {
    "filter": [
      { "terms": { "category": ["keyboard", "mouse"] } },
      { "terms": { "brand": ["Logitech", "Keychron"] } },
      { "term": { "region": "south" } }
    ]
  }
}
```

Every filter in `bool.filter` must be satisfied. Inside each `terms` query, the listed values still carry OR semantics.

### 5.3. When AND is needed within the same facet

For example, a Tags facet requires products to have both `wireless` and `office`. A single `terms` query only requires at least one value. Use multiple `term` clauses:

```json
{
  "bool": {
    "filter": [
      { "term": { "tags": "wireless" } },
      { "term": { "tags": "office" } }
    ]
  }
}
```

If the field is a keyword array, two `term` filters require the document to contain both tags. Define this semantics clearly in the API and UI, as users may expect OR or AND depending on the facet type.

## 6. Self-excluding facets: each facet ignores its own selection

This is an essential design pattern for multi-dimensional search pages.

Suppose the user currently selects:

- Category: `keyboard`.
- Brand: `Logitech`.
- Region: `south`.

Hits must satisfy all three conditions. However, facet counts should be computed as follows:

| Displayed facet | Selections applied to compute counts |
|---|---|
| Category | Brand + Region |
| Brand | Category + Region |
| Region | Category + Brand |

For example, the Category facet answers: "Among Logitech products in the south region, how many keyboards, mice, and monitors are there?" It ignores the current `keyboard` category selection so the user can see alternative categories.

### 6.1. Full query with post_filter and filter aggregations

```http
GET /catalog-facets-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "wireless",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "terms": { "category": ["keyboard"] } },
        { "terms": { "brand": ["Logitech"] } },
        { "terms": { "region": ["south"] } }
      ]
    }
  },
  "aggs": {
    "category_facet": {
      "filter": {
        "bool": {
          "filter": [
            { "terms": { "brand": ["Logitech"] } },
            { "terms": { "region": ["south"] } }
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
    "brand_facet": {
      "filter": {
        "bool": {
          "filter": [
            { "terms": { "category": ["keyboard"] } },
            { "terms": { "region": ["south"] } }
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
    "region_facet": {
      "filter": {
        "bool": {
          "filter": [
            { "terms": { "category": ["keyboard"] } },
            { "terms": { "brand": ["Logitech"] } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "region",
            "size": 20
          }
        }
      }
    }
  }
}
```

Each facet has its own `filter` bucket. Shared conditions (`tenant_id`/`status`) sit in the top-level query, so they apply to all facets. Each filter bucket adds the other selected dimensions while excluding the dimension being aggregated.

### 6.2. Reading the response

Abbreviated response structure:

```json
{
  "hits": {
    "total": { "value": 1, "relation": "eq" },
    "hits": [
      { "_id": "p-001" }
    ]
  },
  "aggregations": {
    "category_facet": {
      "doc_count": 2,
      "values": {
        "buckets": [
          { "key": "keyboard", "doc_count": 1 },
          { "key": "mouse", "doc_count": 1 }
        ]
      }
    },
    "brand_facet": {
      "doc_count": 1,
      "values": {
        "buckets": [
          { "key": "Logitech", "doc_count": 1 }
        ]
      }
    },
    "region_facet": {
      "doc_count": 1,
      "values": {
        "buckets": [
          { "key": "south", "doc_count": 1 }
        ]
      }
    }
  }
}
```

This is an illustrative response to demonstrate structure, not guaranteed output for arbitrary data. The parent filter bucket's `doc_count` is the number of documents remaining after the other facet conditions; `values.buckets` holds the facet's options and counts.

### 6.3. Why not use post_filter alone?

If you only use `post_filter` with all selected facets, aggregations never see any selected filters. That can suit a "always show facet counts across the whole query scope" UX, but it cannot produce self-excluding counts that respond to other active facets.

`filter` aggregations fill the gap by applying the needed selections per dimension.

## 7. Price range facets

Price facets typically display fixed brackets:

- Under 1,000,000.
- 1,000,000 to under 3,000,000.
- 3,000,000 to under 8,000,000.
- 8,000,000 and above.

You can use a `range` aggregation:

```http
GET /catalog-facets-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "price_facet": {
      "range": {
        "field": "price",
        "keyed": true,
        "ranges": [
          { "key": "under_1m", "to": 1000000 },
          { "key": "1m_3m", "from": 1000000, "to": 3000000 },
          { "key": "3m_8m", "from": 3000000, "to": 8000000 },
          { "key": "8m_plus", "from": 8000000 }
        ]
      }
    }
  }
}
```

### 7.1. Range boundaries

`range` aggregation uses half-open intervals:

- `from` is inclusive.
- `to` is exclusive.

Adjacent ranges therefore never double-count boundary values. A price of exactly 1,000,000 falls into `1m_3m`, not `under_1m`.

### 7.2. Self-excluding price facet

If the user has selected a price range, hits must respect that range. However, the price facet should be computed with the other facets applied while omitting the selected price range. Put the range selection in `post_filter`; inside `price_facet`, use a `filter` bucket applying `category`/`brand`/`region` without adding the price range.

Example:

```http
GET /catalog-facets-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "term": { "category": "keyboard" } },
        { "term": { "brand": "Logitech" } },
        {
          "range": {
            "price": {
              "gte": 1000000,
              "lt": 3000000
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "price_facet": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "keyboard" } },
            { "term": { "brand": "Logitech" } }
          ]
        }
      },
      "aggs": {
        "ranges": {
          "range": {
            "field": "price",
            "keyed": true,
            "ranges": [
              { "key": "under_1m", "to": 1000000 },
              { "key": "1m_3m", "from": 1000000, "to": 3000000 },
              { "key": "3m_8m", "from": 3000000, "to": 8000000 },
              { "key": "8m_plus", "from": 8000000 }
            ]
          }
        }
      }
    }
  }
}
```

## 8. Time-based facets

Time facets can show result counts by day, week, or month. Use `date_histogram` when timeline buckets are needed:

```http
GET /catalog-facets-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "created_by_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "month",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-01-01",
          "max": "2026-06-30"
        }
      }
    }
  }
}
```

- `calendar_interval: month` follows calendar months.
- `fixed_interval: 30d` uses fixed 30-day spans, not calendar months.
- `time_zone` aligns buckets to the business time zone.
- `min_doc_count: 0` with appropriate bounds shows buckets that have no documents.

If the user picks a date range, apply that range to hits via `post_filter` and compute the timeline facet in a `filter` bucket that omits the time selection while retaining the other facets. Top-level query ranges are for mandatory report scopes, such as restricting data to a single fiscal year.

## 9. Filters aggregation for fixed options

When buckets represent predefined business groups, use `filters` aggregation instead of `terms`.

Example for in-stock and out-of-stock status:

```http
GET /catalog-facets-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "availability_facet": {
      "filters": {
        "filters": {
          "in_stock": {
            "term": {
              "available": true
            }
          },
          "out_of_stock": {
            "term": {
              "available": false
            }
          }
        }
      }
    }
  }
}
```

Each filter creates a bucket with an application-defined key. Filters can overlap; a single document can contribute to multiple buckets if it satisfies multiple conditions.

### 9.1. When to use filters aggregation

- Facets with a fixed set of options, such as in stock / out of stock.
- Wanting UI-friendly bucket keys.
- Aggregating complex conditions that do not map to a single field.
- Creating several distinct condition branches in one request.

For dynamic brand or category lists not known in advance, `terms` is usually a better fit.

## 10. Nested facets for product variants

A product may have multiple variants with color and size. If attributes within each element must stay correlated, map `variants` as `nested`.

### 10.1. Mapping

```http
PUT /catalog-variants-lab
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "name": { "type": "text" },
      "variants": {
        "type": "nested",
        "properties": {
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "sku": { "type": "keyword" },
          "available": { "type": "boolean" }
        }
      }
    }
  }
}
```

### 10.2. Querying and aggregating in nested scope

To find products with a black variant, use a `nested` query. To display a color facet, enter the nested scope using a `nested` aggregation:

```http
GET /catalog-variants-lab/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        {
          "nested": {
            "path": "variants",
            "query": {
              "term": {
                "variants.available": true
              }
            }
          }
        }
      ]
    }
  },
  "post_filter": {
    "nested": {
      "path": "variants",
      "query": {
        "term": {
          "variants.color": "black"
        }
      }
    }
  },
  "aggs": {
    "variant_scope": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "available_variants": {
          "filter": {
            "term": {
              "variants.available": true
            }
          },
          "aggs": {
            "colors": {
              "terms": {
                "field": "variants.color",
                "size": 20
              },
              "aggs": {
                "parent_products": {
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
```

In this example:

- The nested query requires products to have at least one available variant.
- `post_filter` requires products to have a black variant.
- `variant_scope` enters the nested scope; `available_variants` keeps only in-stock variants before grouping colors. This branch is unaffected by the `post_filter` for black.
- `colors.buckets[].doc_count` counts nested variant documents.
- `parent_products.doc_count` counts parent product documents associated with each color bucket.

If the color facet must self-exclude the color selection while still reflecting a selected size, add the nested `size` filter inside the color facet branch and omit the selected color. When multiple nested dimensions must belong to the same variant, place those conditions inside a single `nested` query to preserve correlation on the same nested object. Two separate `nested` queries could match two different variants of the same parent.

## 11. Selected values and options missing from top buckets

`terms` aggregation usually returns only the top N buckets according to its ordering. An actively selected option can disappear from `buckets` if its count is low or `size` is too small.

This causes UI bugs:

- The user cannot see the checked checkbox.
- The selection cannot be easily unchecked.
- Facet counts shift when an option is selected and cause that very option to vanish from the response.

### 11.1. Ways to handle this

1. Ensure the UI always retains selected values from the current filter state even if missing from response buckets.
2. Increase `terms.size` reasonably to return more options.
3. Use `include` if only a specific set of values is needed; note that `include` restricts results to those values and does not automatically combine with other top N terms.
4. Create dedicated `filter` buckets for selected values to obtain their exact counts, then merge with top terms at the application layer.
5. Return selected values in a separate API response section rather than relying exclusively on the top terms list.

### 11.2. Keeping filter state in the URL

A URL can represent the state:

```text
/search?q=wireless
  &category=keyboard,mouse
  &brand=Logitech
  &price_min=500000
  &price_max=3000000
  &region=south
```

Benefits:

- Users can bookmark and share results.
- Browser back/forward restores selections.
- The backend can reconstruct requests from explicit state.
- Analytics can track how users combine facets.

The backend must parse and validate every value; never trust URL parameters as a source of authorization.

## 12. Sorting, pagination, and facet counts

Hits and facet buckets follow two separate pagination rules:

- Hits use `from`/`size` or `search_after`/PIT for deep pagination.
- `terms` aggregation uses `size` to return top buckets, not to paginate all buckets.
- `composite` aggregation uses `after`/`after_key` to paginate through buckets page by page.

If the UI only displays the top 10 brands, `terms` aggregation fits. If you need to scan thousands of categories or tags for export or batch processing, consider `composite` aggregation instead of raising `terms.size` too high.

### 12.1. Counts and distributed approximation error

A `terms` aggregation across multiple shards can yield slightly approximate counts if shards do not send enough candidates. For facets requiring reliable counts:

- Choose appropriate ordering, usually `_count: desc` for popular items.
- Increase `shard_size` in a controlled manner.
- Use `show_term_doc_count_error` when ordering supports it.
- Read `doc_count_error_upper_bound`.
- Do not treat `sum_other_doc_count` as the count of unique documents outside the top buckets.

If a facet must list every value by key, consider `composite` aggregation. Switching to `composite` does not give top-N semantics automatically; design the traversal and aggregation logic accordingly.

## 13. Designing the API response for the UI

You do not need to expose the raw Elasticsearch response structure to the frontend. The service can map results into a stable DTO:

```json
{
  "query": "wireless keyboard",
  "total": 24,
  "items": [
    {
      "id": "p-001",
      "name": "Logitech wireless keyboard",
      "price": 1290000
    }
  ],
  "facets": {
    "category": [
      {
        "value": "keyboard",
        "count": 8,
        "selected": true
      },
      {
        "value": "mouse",
        "count": 3,
        "selected": false
      }
    ],
    "brand": [
      {
        "value": "Logitech",
        "count": 6,
        "selected": true
      }
    ],
    "price": [
      {
        "key": "under_1m",
        "from": null,
        "to": 1000000,
        "count": 4
      }
    ]
  },
  "appliedFilters": {
    "category": ["keyboard"],
    "brand": ["Logitech"]
  }
}
```

This is an illustrative schema. DTOs should standardize:

- `value` or `key`: machine-readable value.
- `label`: display label managed by the application.
- `count`: document count according to defined semantics.
- `selected`: current selection state.
- `from`/`to`: range boundaries with consistent inclusive/exclusive semantics.
- `errorUpperBound`: optionally returned when `terms` counts have approximation bounds.

### 13.1. Counting results

Search responses include `hits.total.value` and `hits.total.relation`. When `track_total_hits` is capped or left at default, `total` may be a lower bound rather than an exact count. The UI should treat `relation: "gte"` differently from `relation: "eq"` and avoid displaying an exact total when the backend only guarantees a lower bound.

## 14. Optimizing faceted search performance

A Search request with many facets can produce numerous buckets and sub-aggregations. Key principles:

1. Use `size: 0` if an endpoint returns only facet counts; if hits are needed, set Search `size` to match actual needs.
2. Put mandatory filters in the top-level `query` to shrink the input document set.
3. Only build facets that the UI currently displays or needs next.
4. Keep `terms.size` small to match UI choices.
5. Tune `shard_size` based on measured error bounds and latency.
6. Avoid `terms` on very high-cardinality fields unless necessary.
7. Limit the number of facets and nesting depth.
8. Use proper `keyword`, numeric, and `date` mappings; avoid `fielddata` on `text`.
9. Monitor heap, latency, response size, and aggregation circuit breakers.
10. For repetitive facets over large datasets, consider pre-aggregation or Transforms.

### 14.1. Bucket explosion

If a request spans 20 categories × 30 brands × 12 months, the aggregation tree can build thousands of intermediate buckets. Self-excluding facets can also repeat filter conditions and add extra work.

Elasticsearch enforces `search.max_buckets`. Do not increase this limit simply to hide a query producing too many buckets; reduce cardinality, dimensions, or `size`, or switch to an appropriate `composite`/pipeline approach.

### 14.2. Caching and request stability

Filter context can leverage Elasticsearch caching mechanisms, though not every filter is cached and you should not design around the assumption that every request hits cache. Stable URL/state conventions and consistent query structures make operations easier to observe; measure on real workloads.

## 15. Security and multi-tenancy

Faceted search exposes counts and names of categories, brands, or regions. Those numbers can leak tenant information if security filters are missing.

- Tenant ID must come from server-side identity/security context.
- Every aggregation branch must run beneath a top-level query enforcing the mandatory tenant filter.
- Never let clients submit arbitrary raw Query DSL or field names.
- Whitelist supported facet fields, ranges, and sorts.
- Bound `size`, `shard_size`, time spans, and dimension counts.
- Enforce authorization on debug/aggregation endpoints and audit when needed.

`post_filter` is solely a mechanism for filtering search results by UI selections. It is not a security boundary replacing top-level authorization filters.

## 16. Java API Client integration

Example service building a Search request with a text query, mandatory tenant filter, selected facets in `post_filter`, and `terms` aggregations:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch._types.FieldValue;
import java.io.IOException;
import java.util.List;

public class ProductSearchService {
    private final ElasticsearchClient client;

    public ProductSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Product> search(
            String text,
            String tenantId,
            List<String> selectedCategories,
            List<String> selectedBrands) throws IOException {

        return client.search(s -> s
            .index("catalog-facets-lab")
            .size(20)
            .query(q -> q.bool(b -> {
                b.filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value(tenantId)
                ));
                b.filter(f -> f.term(t -> t
                    .field("status")
                    .value("active")
                ));
                if (text != null && !text.isBlank()) {
                    b.must(m -> m.multiMatch(mm -> mm
                        .query(text)
                        .fields("name^3", "description")
                    ));
                }
                return b;
            }))
            .postFilter(q -> q.bool(b -> {
                if (!selectedCategories.isEmpty()) {
                    b.filter(f -> f.terms(t -> t
                        .field("category")
                        .terms(v -> v.value(selectedCategories.stream()
                            .map(FieldValue::of)
                            .toList()))
                    ));
                }
                if (!selectedBrands.isEmpty()) {
                    b.filter(f -> f.terms(t -> t
                        .field("brand")
                        .terms(v -> v.value(selectedBrands.stream()
                            .map(FieldValue::of)
                            .toList()))
                    ));
                }
                return b;
            }))
            .aggregations("categories", a -> a
                .terms(t -> t.field("category").size(20))
            )
            .aggregations("brands", a -> a
                .terms(t -> t.field("brand").size(20))
            ),
            Product.class
        );
    }
}
```

This snippet illustrates the query and `post_filter`; the `categories` and `brands` aggregations here are not yet self-excluding. To obtain self-excluding counts, wrap each aggregation inside a `filter` bucket as shown in the REST request in Section 6, repeating the selected dimensions except the one being aggregated. Builder names and generated types may differ across Java API Client versions.

### 16.1. Spring Data Elasticsearch

In Spring Boot applications, you can inject `ElasticsearchClient` or `ElasticsearchOperations` into a service. One way to structure it:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.stereotype.Service;

@Service
public class FacetedCatalogService {
    private final ElasticsearchClient client;

    public FacetedCatalogService(ElasticsearchClient client) {
        this.client = client;
    }

    // 1. Read authenticated tenant from the security context.
    // 2. Validate text, selected facet values and range boundaries.
    // 3. Build query + post_filter + self-excluding aggregations.
    // 4. Execute one search request.
    // 5. Map hits and aggregation buckets to a stable response DTO.
}
```

Separate filter parsing, Query DSL building, and response mapping into distinct components for easier testing. Do not place all filter logic inside controllers.

## 17. Designing filter state on the frontend

The frontend should manage structured state:

```json
{
  "q": "wireless keyboard",
  "category": ["keyboard", "mouse"],
  "brand": ["Logitech"],
  "region": ["south"],
  "price": {
    "min": 500000,
    "max": 3000000
  },
  "available": true
}
```

Common interactions:

- Checking/unchecking an option in a facet.
- Selecting multiple options in the same facet.
- Clearing a single facet or a filter chip.
- Clear all.
- Updating URL query parameters.
- Sending a new request and resetting pagination to page 1.

When a selection changes, the backend must recompute hits and facet counts using the agreed semantics. The UI should not try to derive counts by adding or subtracting from an old response, because facet counts depend on the remaining dimensions.

### 17.1. Debouncing and request races

For text inputs, debounce to avoid firing a request on every keystroke. When users toggle facets rapidly, an older request can finish after a newer one. The frontend should attach request sequence numbers or cancellation tokens so stale responses never overwrite newer results.

### 17.2. Do not confuse zero count with an absent bucket

A bucket can be absent because:

- No documents match the conditions.
- `terms.size` is too small or the bucket fell outside the top N.
- Selected filters on other dimensions excluded all documents.
- Selected values were not merged back into the selected options list.

If the UI needs to show zero-count options, the backend must maintain a facet vocabulary or fixed `filters` buckets; `terms` aggregation only creates buckets for values present in matching documents.

## 18. Common mistakes and fixes

| Symptom | Cause | Fix |
|---|---|---|
| Facet only shows the selected value | Aggregation is filtered by its own selected facet | Use a self-excluding `filter` aggregation per dimension |
| Hits ignore UI selections | Selected filters are missing from `post_filter` or `query` | Build selected filters consistently and inspect the actual request |
| Facet counts ignore all selected dimensions | Only `post_filter` is used; aggregations are unaffected by it | Add a dedicated `filter` bucket per facet applying the other dimensions |
| Selecting two brands requires both | Used multiple `term` filters instead of one `terms` query | Use `terms` for OR within the same facet |
| Tags must match all values but hits match just one | Used `terms` query with OR semantics | Use multiple `term` clauses inside `bool.filter` for AND |
| Boundary prices are double-counted | Overlapping range boundaries defined | Use half-open ranges with consistent inclusive/exclusive bounds |
| Selected value disappears from the list | Bucket fell outside `terms` top N | Retain selected values separately, raise `size` reasonably, or fetch dedicated bucket counts |
| Nested facet counts more than total products | `doc_count` counts nested documents | Use `reverse_nested` to count parent documents |
| Nested color and size match two different variants | Conditions placed in two separate `nested` queries | Put conditions targeting the same variant inside one `nested` query |
| Counts vary across shards | Terms candidate selection and `shard_size` | Inspect error bounds, ordering, and raise `shard_size` with measurement |
| Faceted query is slow | Too many facets/cardinality/buckets or large nested aggregations | Reduce dimensions and sizes, filter early, and profile each branch |
| Another tenant appears in counts | Missing mandatory tenant filter in query scope | Read tenant from security context and enforce a top-level filter for all aggregations |
| UI displays exact total despite backend returning lower bound | Ignored `hits.total.relation` | Show an approximate indicator or enable `track_total_hits` appropriately |

## 19. Pre-release faceted search checklist

**Semantics**

- Is selecting multiple values in the same facet OR or AND?
- Do different facets combine with AND or have exceptions?
- Are facet counts self-excluding or always at query scope?
- Do counts represent products, SKUs, orders, or nested variants?

**Queries and aggregations**

- Are mandatory filters in the top-level `query`?
- Are selected facets applied to hits?
- Does each facet ignore its own selected dimension?
- Are range boundaries and time zones consistent?
- Do nested filters enforce correlation on the same object?
- Are selected values retained when they fall outside top terms?

**Accuracy**

- Are `terms` ordering and `shard_size` appropriate?
- Are error bounds checked when needed?
- Is `hits.total.relation` handled?
- Is `cardinality` explicitly documented as an estimate?

**Performance**

- Are facet and bucket counts bounded?
- Are unnecessary high-cardinality `terms` avoided?
- Is `composite` used when scanning all buckets?
- Have latency, heap, and response size been measured on production-like data?

**Security and UX**

- Are tenant/authorization filters enforced server-side?
- Can clients only submit whitelisted facet values?
- Can the URL reconstruct filter state?
- Are request races and pagination resets handled?
- Does the API response have a stable DTO with clear labels and selection states?

## 20. Practice exercises and self-check questions

### Exercise 1 — Category and brand facets

In `catalog-facets-lab`:

1. Create a text query `wireless`.
2. Select category `keyboard` and brand `Logitech`.
3. Place selected filters in `post_filter`.
4. Build self-excluding aggregations for `category` and `brand`.
5. Explain why the category facet ignores the category selection while still reflecting the brand filter.

### Exercise 2 — OR and AND

Build a request selecting `keyboard` or `mouse`, `Logitech` or `Keychron`, and region `south`. Then change tag semantics from OR to AND. Compare the hit sets.

### Exercise 3 — Price facet

Define ranges for under 1M, 1–3M, 3–8M, and over 8M. Select one range and verify whether the price facet continues showing the remaining ranges filtered by category/brand.

### Exercise 4 — Nested variant facets

Create products with multiple color and size variants. Write a `nested` query requiring the same variant to be both `black` and size `M`. Use `nested` aggregation and `reverse_nested` to aggregate variants and parent products.

### Exercise 5 — Selected values and top terms

Create many brands with high cardinality. Set a small `terms.size` so a selected brand drops out of the top list. Design a way to merge selected values with top buckets without losing active selections.

### Exercise 6 — Performance evaluation

Add more facet dimensions and increase bucket counts. Measure latency and response size, then trim dimensions and sizes. Document appropriate limits for the endpoint.

### Questions

1. How does faceted search differ from a Search request that returns only hits?
2. How does `query.bool.filter` differ from `post_filter` regarding aggregation scope?
3. Why does a self-excluding facet require a `filter` aggregation per dimension?
4. How does a `terms` query represent OR?
5. How do you represent AND across multiple tags on the same field?
6. When should `filters` aggregation be used instead of `terms`?
7. Why can selected values disappear from `terms` top N?
8. How does nested `doc_count` differ from parent product count?
9. When must multiple conditions be placed inside the same `nested` query?
10. Why must a tenant filter never be placed solely in `post_filter`?
11. When should `composite` aggregation be used instead of `terms`?
12. How should the UI handle `hits.total.relation = gte`?

## 21. Official references

- [Filter search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results): query filters and post-filter.
- [Post filter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results#post-filter): filtering hits after aggregations are computed.
- [Filter aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filter-aggregation): restricting a single aggregation branch.
- [Filters aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filters-aggregation): multiple buckets by condition.
- [Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): top terms, `size`, `shard_size`, and count error.
- [Range aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-range-aggregation): numeric range facets.
- [Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation): time buckets and time zones.
- [Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query): querying nested documents.
- [Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): aggregations in nested scope.
- [Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation): returning to parent scope.
- [Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): paginating across buckets.
- [Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java): integrating Elasticsearch from Java.

**Takeaway:** Faceted search requires clearly separating query scope, mandatory filters, selected filters, and facet aggregations. `post_filter` applies selections to hits without filtering aggregations. To make each facet reflect the other dimensions' counts, create a separate `filter` aggregation that omits its own selected filter. Use `terms` for value groups, `range` for prices, `date_histogram` for time, `filters` for fixed condition groups, and `nested`/`reverse_nested` for correlated object arrays. Define OR/AND semantics explicitly, preserve selected values, bound buckets, and always enforce tenant authorization in the top-level query.
