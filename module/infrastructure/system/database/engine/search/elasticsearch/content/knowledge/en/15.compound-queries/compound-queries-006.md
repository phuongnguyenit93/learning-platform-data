# Has Child, Has Parent, and parent-child relationship queries

## 1. When documents need to represent a parent-child relationship

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch is used for document indexing, full-text search, data analysis, building Query DSL, relevance scoring, aggregations, vector search, and Java or Spring Data Elasticsearch integration. Most search models should favor self-contained or denormalized documents so every read query is fast. However, there are cases where a parent entity has very many child entities, the children change independently, and the application needs to find parents based on conditions on children, or find children based on attributes of the parent.

For example, an e-commerce platform has:

- **Product**: item, name, brand, description, status.
- **Offer**: a seller's listing, price, inventory, delivery time.

A single product can have hundreds or thousands of offers. The price and inventory of each offer change constantly; if all offers are stored as an array inside the product, every time a seller updates a price, the large product document would have to be updated. If offers are split into independent documents, we need a way to ask:

- Which products have at least one offer in stock priced under 200,000?
- Which offers belong to products from brand Acme?

Elasticsearch provides **parent-child** relationships via a `join` field type, along with two queries:

- `has_child`: finds **parent documents** whose child documents satisfy a condition.
- `has_parent`: finds **child documents** whose parent document satisfies a condition.

This is a join between documents within **the same index**, not an arbitrary SQL join across multiple indices or tables.

After this lesson, learners will be able to:

1. Design relationship mappings using the `join` field.
2. Index parents and children into the same shard using proper routing.
3. Write `has_child`, `has_parent`, and `parent_id` queries.
4. Use `min_children`, `max_children`, `score_mode`, `score`, and `inner_hits`.
5. Update, read, and delete children without omitting routing.
6. Evaluate when parent-child is appropriate versus `nested` or denormalization.
7. Identify global ordinals cost, join query limitations, and common configuration mistakes.

## 2. The parent-child model in Elasticsearch

### 2.1. The join field declares relationship types

An index can have only **one `join` field mapping**. This field declares the relation names. Example:

```json
{
  "properties": {
    "catalog_relation": {
      "type": "join",
      "relations": {
        "product": "offer"
      }
    }
  }
}
```

Where:

- `catalog_relation` is the join field name.
- `product` is the parent document's relation name.
- `offer` is the child document's relation name.

The names `product` and `offer` are chosen by the application, not table names or mapping types from very old Elasticsearch versions.

A parent document records its relation name directly:

```json
{
  "catalog_relation": "product"
}
```

A child document records its relation name and its parent's ID:

```json
{
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}
```

The `parent` value here is the `_id` of the parent document, not an arbitrary field like `product_id` in `_source`. You can still store `product_id` separately for business logic, but the join field requires `parent` so Elasticsearch understands the relationship.

### 2.2. One-to-many relationship

```mermaid
flowchart TD
    P["Product p-100<br/>catalog_relation = product"]
    P --> O1["Offer o-1001<br/>seller A"]
    P --> O2["Offer o-1002<br/>seller B"]
    P --> O3["Offer o-1003<br/>seller C"]
```

One parent can have many children. Each child has only **one parent** in the declared relationship. You can declare multiple child types for the same parent, for example:

```json
{
  "catalog_relation": {
    "type": "join",
    "relations": {
      "product": ["offer", "review"]
    }
  }
}
```

In this example, `product` is the parent of both `offer` and `review`. All relations still share the same join field.

### 2.3. Parent and child must reside on the same shard

This is a mandatory requirement. Elasticsearch distributes documents across shards; joins can only execute when related parents and children sit on the same shard.

When indexing a child, pass `routing` equal to the parent's ID:

```http
PUT /catalog/_doc/o-1001?routing=p-100
{
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}
```

In this example, the parent has `_id = p-100`, so the child uses `routing=p-100`. Parents are routed by `_id` by default; if a parent uses custom routing different from `_id`, the child must use that exact parent routing rather than inferring from the ID.

When performing GET, UPDATE, or DELETE on a child, you must pass the same routing:

```http
GET /catalog/_doc/o-1001?routing=p-100
POST /catalog/_update/o-1001?routing=p-100
{
  "doc": {
    "price": 180000
  }
}
DELETE /catalog/_doc/o-1001?routing=p-100
```

Forgetting routing can trigger `routing_missing_exception` when the mapping requires routing, or hit the wrong shard and report document not found. Best practice is storing the parent ID/routing key in the application model so all child operations use it consistently.

### 2.4. Constraints to keep in mind

- Parent and child must reside in **the same index** and on the same shard.
- Each index can have only one `join` mapping field.
- A parent can have many children; each child has only one parent.
- New relations can be added to an existing join field if the mapping and data model allow it.
- You can only add a child to an element already declared as a parent.
- Multiple hierarchy levels can be declared, though Elastic advises against modeling a relational database; each level adds memory and computation cost.

## 3. Choosing parent-child or nested?

These two structures fit two different data shapes:

| Criterion | `nested` | Parent-child (`join`) |
| --- | --- | --- |
| Data location | Child objects live inside the same root document as a nested array | Parent and child are separate documents in the same index |
| Purpose | Preserve correlation across fields within an array element | One-to-many relationship across independent documents |
| Updating a child | Usually requires updating/reindexing the root document containing the nested object | Child documents can be updated independently |
| Querying | `nested` query returns root documents | `has_child` returns parents; `has_parent` returns children |
| Cost | Nested objects are stored as internal Lucene docs; updating root affects the whole nested block | Join queries and global ordinals increase query, heap, and refresh costs |
| When suitable | Moderate-sized object arrays typically read together with parent | Many children, changing independently, genuinely needing bidirectional relational queries |

**Denormalization remains the preferred option for performance.** If searchable parent attributes can be copied into children or child attributes aggregated into parents during write pipelines, queries are usually simpler and faster. Only choose parent-child when the benefit of independent updates and large one-to-many cardinality outweighs the join cost.

Examples:

- A product with stable attributes and 5 offers: store offers in the product or denormalize.
- A product with thousands of offers changing constantly that must be queried independently: parent-child may be worth considering.
- Address lines in a profile typically read alongside the profile: `nested` is usually a better fit.

## 4. Two queries returning opposite sides of the relation

### 4.1. has_child: condition on child, result is parent

Logical flow:

```mermaid
flowchart LR
    A["Query on Offer"] --> B["Find matching children"]
    B --> C["Follow join relation to parent Product"]
    C --> D["Return Product documents"]
```

Example: find products with at least one in-stock offer priced at most 200,000:

```http
GET /catalog/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "bool": {
          "filter": [
            { "term": { "available": true } },
            {
              "range": {
                "price": {
                  "lte": 200000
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

`type` is the child relation name in the mapping (`offer`). The inner query runs on offer documents. The parent product is returned if a child matches.

### 4.2. has_parent: condition on parent, result is child

Logical flow:

```mermaid
flowchart LR
    A["Query on Product"] --> B["Find matching parents"]
    B --> C["Follow join relation to child Offers"]
    C --> D["Return Offer documents"]
```

Example: find all offers belonging to active products from brand Acme:

```http
GET /catalog/_search
{
  "query": {
    "has_parent": {
      "parent_type": "product",
      "query": {
        "bool": {
          "filter": [
            { "term": { "brand": "acme" } },
            { "term": { "active": true } }
          ]
        }
      }
    }
  }
}
```

`parent_type` is the parent relation name in the mapping (`product`). The inner query runs on products; offers whose parent matches are returned.

### 4.3. Quick distinction table

| Business question | Query |
| --- | --- |
| Which products have an in-stock offer? | `has_child` |
| Which products have at least three qualifying offers? | `has_child` + `min_children: 3` |
| Which offers belong to brand Acme products? | `has_parent` |
| Which offers belong to products whose name contains "runner"? | `has_parent` with `match` on the product name field |
| Find all children of a specific known parent ID | `parent_id` |

## 5. Parameters of has_child

A `has_child` query looks like:

```json
{
  "has_child": {
    "type": "offer",
    "query": {
      "term": {
        "available": true
      }
    },
    "score_mode": "max",
    "min_children": 1,
    "max_children": 10
  }
}
```

Main parameters:

| Parameter | Meaning |
| --- | --- |
| `type` | Required. Child relation name in the join mapping. |
| `query` | Required. Query executed on child documents. |
| `score_mode` | How scores from matching children are aggregated onto the parent. |
| `min_children` | Minimum number of matching children required for the parent to be returned. |
| `max_children` | Maximum number of matching children permitted for a parent; parents exceeding this are excluded. |
| `ignore_unmapped` | If `true`, ignores unmapped relations instead of erroring when querying across multiple indices with differing schemas. Defaults to `false`. |
| `inner_hits` | Also returns the matching child documents inside each parent hit. |

### 5.1. score_mode

`score_mode` determines how child scores affect the parent:

| Value | Calculation |
| --- | --- |
| `none` (default) | Ignores child scores; parent gets score 0 from this query. |
| `avg` | Average score of matching children. |
| `max` | Highest score among matching children. |
| `min` | Lowest score among matching children. |
| `sum` | Sum of scores of matching children. |

For example, use `max` when products should rank by their best-matching offer. Use `avg` when evaluating average relevance across offers. `sum` can cause products with many matching children to score higher; watch out for bias based on offer count.

### 5.2. min_children and max_children

Example returning a product only if it has at least two in-stock offers:

```http
GET /catalog/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "term": {
          "available": true
        }
      },
      "min_children": 2
    }
  }
}
```

`min_children` and `max_children` count children **matching the inner query**, not total children linked to the parent. If a parent has 100 offers but only 1 is in stock, `min_children: 2` excludes that parent.

## 6. Parameters of has_parent

A `has_parent` query looks like:

```json
{
  "has_parent": {
    "parent_type": "product",
    "query": {
      "term": {
        "brand": "acme"
      }
    },
    "score": true
  }
}
```

Main parameters:

| Parameter | Meaning |
| --- | --- |
| `parent_type` | Required. Parent relation name in the join mapping. |
| `query` | Required. Query executed on parent documents. |
| `score` | Defaults to `false`; if `true`, the parent's score is propagated into the child's score. |
| `ignore_unmapped` | Ignores unmapped parent relations when querying across multiple indices; defaults to `false`. |
| `inner_hits` | Returns the matching parent document inside each child hit. |

When `score: false`, the parent score is ignored; the child receives the `has_parent` query's boost (defaulting to 1). When `score: true`, the parent query's score is passed to the child for ranking.

Choose `score: true` when parent relevance matters to child ranking—such as offers belonging to products whose title matches a query better. If parent conditions are only filters like brand, active, or category, propagating scores is usually unnecessary.

## 7. inner_hits: inspecting matched documents on the other side of the relation

`has_child` returns parents by default. If the UI needs to show the specific offers that qualified the product, use `inner_hits`:

```http
GET /catalog/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "bool": {
          "filter": [
            { "term": { "available": true } },
            {
              "range": {
                "price": {
                  "lte": 200000
                }
              }
            }
          ]
        }
      },
      "inner_hits": {
        "name": "matching_offers",
        "size": 5,
        "sort": [
          { "price": "asc" }
        ],
        "_source": [
          "seller",
          "price",
          "available"
        ]
      }
    }
  }
}
```

Each parent hit includes `inner_hits.matching_offers` containing matching children, which can be capped, sorted, and source-filtered.

With `has_parent`, `inner_hits` lets you inspect the matching parent inside each child hit:

```http
GET /catalog/_search
{
  "query": {
    "has_parent": {
      "parent_type": "product",
      "query": {
        "term": {
          "brand": "acme"
        }
      },
      "inner_hits": {
        "name": "matched_product",
        "_source": [
          "product_name",
          "brand",
          "active"
        ]
      }
    }
  }
}
```

`inner_hits` provides relational context at the cost of larger responses. Cap `size`, `_source`, and parent hit counts according to UI requirements; do not return hundreds of children per parent if only a few representative offers are needed.

## 8. parent_id: finding children by a known parent ID

If you already know the parent ID and only need its children, you do not need `has_parent` with a complex query. Use `parent_id`:

```http
GET /catalog/_search?routing=p-100
{
  "query": {
    "parent_id": {
      "type": "offer",
      "id": "p-100"
    }
  }
}
```

- `type` is the child relation.
- `id` is the parent's `_id`.
- `routing=p-100` restricts the search to the shard holding the parent and its children, assuming the parent was routed by that ID.

`parent_id` returns children attached to a known parent. Unlike `has_child`, it does not find parents based on child conditions.

## 9. Hands-on lab: Product and Offer

This lab uses a dedicated index `lab_parent_child_006`. Before creating it, run the `HEAD` check in step 1 separately. Only run `PUT` if the index does not already exist; if the name is in use, pick another name and update all requests consistently. Create/delete commands are solely for learning environments.

### Step 1 — Check and create the index

Run the check request first:

```http
HEAD /lab_parent_child_006
```

Only if the index does not exist, run:

```http
PUT /lab_parent_child_006
{
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "catalog_relation": {
        "type": "join",
        "relations": {
          "product": "offer"
        }
      },
      "product_name": {
        "type": "text"
      },
      "brand": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      },
      "seller": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "available": {
        "type": "boolean"
      }
    }
  }
}
```

`_routing.required: true` forces every document to specify routing. Thus both parents and children are indexed with explicit routing: parents use their own ID, and children use their parent's ID.

### Step 2 — Index two parent products

```http
PUT /lab_parent_child_006/_doc/p-100?routing=p-100&refresh=wait_for
{
  "product_name": "Trail Runner Pro",
  "brand": "acme",
  "active": true,
  "catalog_relation": "product"
}

PUT /lab_parent_child_006/_doc/p-200?routing=p-200&refresh=wait_for
{
  "product_name": "Urban Walker",
  "brand": "summit",
  "active": true,
  "catalog_relation": "product"
}
```

Both documents have relation `product`. Because the mapping requires routing, each parent is indexed with `routing` equal to its own `_id`.

### Step 3 — Index child offers

Offers `o-1001`, `o-1002`, and `o-1003` belong to product `p-100`, so all three use `routing=p-100`:

```http
PUT /lab_parent_child_006/_doc/o-1001?routing=p-100&refresh=wait_for
{
  "seller": "north-store",
  "price": 175000,
  "available": true,
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}

PUT /lab_parent_child_006/_doc/o-1002?routing=p-100&refresh=wait_for
{
  "seller": "city-store",
  "price": 190000,
  "available": true,
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}

PUT /lab_parent_child_006/_doc/o-1003?routing=p-100&refresh=wait_for
{
  "seller": "clearance-store",
  "price": 165000,
  "available": false,
  "catalog_relation": {
    "name": "offer",
    "parent": "p-100"
  }
}
```

Offer `o-2001` belongs to product `p-200`, so it uses `routing=p-200`:

```http
PUT /lab_parent_child_006/_doc/o-2001?routing=p-200&refresh=wait_for
{
  "seller": "urban-store",
  "price": 145000,
  "available": true,
  "catalog_relation": {
    "name": "offer",
    "parent": "p-200"
  }
}
```

Verify data:

```http
GET /lab_parent_child_006/_search
{
  "query": {
    "match_all": {}
  }
}
```

Expect six documents: two products and four offers. Child responses show `_routing` equal to the parent ID; `_source.catalog_relation` contains `name: offer` and the corresponding `parent`.

### Step 4 — Find products with at least two in-stock offers under 200,000

```http
GET /lab_parent_child_006/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "bool": {
          "filter": [
            { "term": { "available": true } },
            {
              "range": {
                "price": {
                  "lte": 200000
                }
              }
            }
          ]
        }
      },
      "min_children": 2,
      "score_mode": "none",
      "inner_hits": {
        "name": "qualifying_offers",
        "size": 5,
        "sort": [
          { "price": "asc" }
        ]
      }
    }
  }
}
```

Expect only product `p-100` to be returned:

- `o-1001`: in stock, price 175,000.
- `o-1002`: in stock, price 190,000.
- `o-1003`: lower price, but `available=false`, failing the query.
- `p-200` has only one in-stock offer, falling short of `min_children: 2`.

In the results, `inner_hits.qualifying_offers` displays the two offers that qualified the product.

### Step 5 — Find offers belonging to Acme brand products

```http
GET /lab_parent_child_006/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "has_parent": {
            "parent_type": "product",
            "query": {
              "bool": {
                "filter": [
                  { "term": { "brand": "acme" } },
                  { "term": { "active": true } }
                ]
              }
            },
            "score": false,
            "inner_hits": {
              "name": "product_context",
              "_source": [
                "product_name",
                "brand"
              ]
            }
          }
        }
      ],
      "filter": [
        { "term": { "available": true } }
      ]
    }
  }
}
```

Expect two offers, `o-1001` and `o-1002`, to be returned. `o-1003` is excluded because it is out of stock; `o-2001` is excluded because its parent belongs to brand `summit`. `inner_hits.product_context` provides parent product details.

### Step 6 — Retrieve all offers for a known product

```http
GET /lab_parent_child_006/_search?routing=p-100
{
  "query": {
    "parent_id": {
      "type": "offer",
      "id": "p-100"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
```

Expect all three offers of `p-100`, including the out-of-stock offer. This is a direct lookup by parent ID without filtering offer availability.

### Step 7 — Read and update a child with proper routing

```http
GET /lab_parent_child_006/_doc/o-1003?routing=p-100

POST /lab_parent_child_006/_update/o-1003?routing=p-100&refresh=wait_for
{
  "doc": {
    "available": true
  }
}

GET /lab_parent_child_006/_doc/o-1003?routing=p-100
```

The first GET reads the child on the parent's shard. Update modifies only `available` without resending the whole document. The final GET confirms the updated value.

### Step 8 — Check mapping and clean up the lab

```http
GET /lab_parent_child_006/_mapping
GET /lab_parent_child_006/_count
```

Only after confirming the index contains only your own lab data and is no longer needed for verification, delete it:

```http
DELETE /lab_parent_child_006
```

This command deletes the entire index, products, offers, and mapping. Never use wildcards, delete application indices, or delete data directories/Docker volumes to clean up a lab.

## 10. Data lifecycle and operations requiring routing

| Operation | Parent | Child |
| --- | --- | --- |
| Index | Default routing is `_id`; lab can pass `routing=parent_id` explicitly | Must route with parent's ID or the original routing used for the parent |
| GET | Routed by parent | Must pass exact routing |
| Update | Routed by parent | Must pass exact routing |
| Delete | Routed by parent | Must pass exact routing |
| Index-wide search | Routing not required | Routing not required |
| Search a known parent relationship | Can narrow with routing | `parent_id` query can combine `?routing=parent_id` to hit only the relevant shard |

A join field is not a relational database management system. Do not rely on it for foreign key constraints, multi-document transactions, or RDBMS-style cascade deletes. Applications must manage the lifecycle:

- Create the parent first, then create children with the right routing.
- When reassigning a child's parent, run a controlled migration process ensuring the child is deleted/re-written with the new routing.
- When deleting a parent, do not assume Elasticsearch automatically cascade-deletes children. The application must locate and delete/migrate children according to business rules before or after the parent operation.
- When reindexing or creating a new index, preserve `_id`, join metadata, and routing for every document.

## 11. Performance: join queries and global ordinals

### 11.1. Join queries carry significant overhead

`has_child` and `has_parent` must resolve relationships across multiple documents. They are typically slower than standard term/full-text queries; performance degrades as the number of matching children or matching parents grows. Each join query inside a search can noticeably increase query latency.

Do not use parent-child merely because your source data has a parent-child relationship. Before adopting it, compare against:

- Denormalizing searchable attributes into read documents.
- `nested` if children are sub-objects inside one document queried alongside the parent.
- Splitting indices by search purpose and syncing data via ingest/CDC.
- Two-step queries in the application if the intermediate ID set is small and strictly bounded.

### 11.2. Global ordinals

The join field uses **global ordinals** to accelerate joins. By default, Elasticsearch builds global ordinals eagerly whenever a shard refresh sees changes. This can:

- Increase refresh times after indexing/updating many documents.
- Consume additional heap memory.
- Introduce delays when parent ID cardinality is large and ordinals must be rebuilt.

If joins are used frequently, eager loading helps avoid sudden latency spikes on the first query after a refresh. If joins are used rarely while ingestion is continuous, you can configure `eager_global_ordinals: false` on the join field at mapping creation:

```json
{
  "catalog_relation": {
    "type": "join",
    "relations": {
      "product": "offer"
    },
    "eager_global_ordinals": false
  }
}
```

With `eager_global_ordinals: false`, ordinal construction shifts to the first join query or aggregation that needs them. This avoids eager work on refresh, though it can trigger a latency spike on the first query. Measure both ingest/refresh and search latency before deciding.

You can monitor fielddata/global ordinals for a join field with:

```http
GET /_stats/fielddata?human&fields=catalog_relation%23product
GET /_nodes/stats/indices/fielddata?human&fields=catalog_relation%23product
```

### 11.3. Expensive queries and cluster settings

Joining queries will not run if `search.allow_expensive_queries` is set to `false`. If a query is rejected, inspect cluster configuration and operational policy before altering it; do not enable expensive queries simply to mask an unsuitable data model.

### 11.4. Sorting by fields on the other side of the relation

You cannot use standard sort options to directly sort parent hits by a child field or child hits by a parent field through `has_child`/`has_parent`.

Alternatives:

- Use `inner_hits.sort` to sort the children/parents returned inside each hit.
- Use `function_score`/`script_score` to fold relevant values into `_score` and sort by `_score` if appropriate and benchmarked.
- Denormalize the sort field onto the target document if that sort is a common query.

Note that `inner_hits.sort` only sorts the inner hits list; it does not sort the outer parent/child hits by fields from related documents.

## 12. Common pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| `has_child`/`has_parent` reports relation error | Wrong `type` or `parent_type` compared to mapping | Check the join field mapping and use exact relation names. |
| Child not found on GET/UPDATE/DELETE | Missing or wrong `routing` | Use the parent's exact routing; store the routing key in the app. |
| Child fails to join with expected parent | Parent and child on different shards or wrong parent ID | Index the child with the parent's routing and verify join metadata. |
| Query returns parents even with out-of-stock offers | Child query forgot to filter `available` | Place the condition inside the `has_child` inner query. |
| Parent fails `min_children` | Fewer matching children than threshold | Test the inner query first, then count actually matching children. |
| Parent returned without offers to display | `inner_hits` not enabled or `inner_hits.size` too small | Add `inner_hits` with a suitable size cap. |
| Parent score is 0 | Default `score_mode: none` | Pick `avg`, `max`, `min`, or `sum` if child scores are needed. |
| Child lacks parent score | Default `score: false` in `has_parent` | Set `score: true` when parent score matters. |
| Query rejected as expensive | `search.allow_expensive_queries: false` | Re-evaluate data model, cluster policy, and denormalize/`nested` options. |
| Slow refreshes or slow first queries | Global ordinals rebuild | Measure heap/refresh, evaluate eager loading and join frequency. |

`ignore_unmapped: true` is helpful when querying across multiple indices where some lack the target relation. However, it can cause unmapped indices to return empty results without raising an error; enable it only when skipping is intentional.

## 13. Pre-production design checklist

1. Is the relationship genuinely one-to-many with large child counts and independently changing children?
2. Can denormalization or `nested` solve the use case at lower cost?
3. Are parents and children in the same index and on the same shard?
4. Are parent IDs stable and unique, and are routing keys stored consistently?
5. Do all child CRUD operations pass the proper routing?
6. Do queries use the right `type`/`parent_type`, `min_children`, `max_children`, and `score_mode`?
7. Does the UI need `inner_hits`, and are inner-hit counts and `_source` capped?
8. Have parent/child counts, cardinality, global ordinals heap, refresh latency, and search latency been measured?
9. Have `search.allow_expensive_queries` and cluster query policies been verified?
10. Does the application handle creation, parent reassignment, parent deletion, and child cleanup workflows?
11. Do reindex, snapshot/restore, and migration processes preserve routing and join metadata?

## 14. Reinforcement exercises

1. **Mapping:** create a `course` → `enrollment` relation; decide which fields belong to `course`, which belong to `enrollment`, and declare the join field.
2. **Routing:** index one course and three enrollments. Try omitting `routing` when indexing a child in an index with `_routing.required: true`; explain the error and fix the request.
3. **Has child:** find courses with at least two enrollments having `status=active`. Use `min_children` and `inner_hits` to show matching enrollments.
4. **Has parent:** find enrollments belonging to courses with `category=backend` and `published=true`. Compare `score: false` against `score: true`.
5. **Parent ID:** given a known course ID, fetch all enrollments using `parent_id` and appropriate routing.
6. **Nested vs. join:** compare a list of shipping addresses inside a customer against product offers updated independently by many sellers. Choose a structure and explain the costs.
7. **Global ordinals:** observe refresh latency and heap as parent ID count grows; test `eager_global_ordinals: false` in a separate lab index and compare when latency occurs.
8. **Lifecycle:** describe the sequence of operations when deleting a product that has many offers to avoid orphan children.

**Completion criteria:** learners design valid join mappings, route children onto the same shard as their parent, distinguish the result directions of `has_child` and `has_parent`, apply `parent_id`/`inner_hits`, explain score modes, and articulate why denormalization should be considered before joins.

## 15. Official references

- [Elastic — Join field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/parent-join)
- [Elastic — Has child query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-has-child-query)
- [Elastic — Has parent query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-has-parent-query)
- [Elastic — Parent ID query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-parent-id-query)
- [Elastic — Joining queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/joining-queries)
- [Elastic — Retrieve inner hits](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrieve-inner-hits)
- [Elastic — Eager global ordinals](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/eager-global-ordinals)

Query behavior, mappings, routing, and global ordinals should be verified against **the exact Elasticsearch version running**. Benchmark with near-production parent/child counts and update frequencies before committing to parent-child.
