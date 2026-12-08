# Context Suggester by Category and Location in Elasticsearch

## 1. The Context-Aware Search Suggestion Problem

A location search box often needs to respond immediately when the user has typed only a few characters. If a user types `ca`, the application might suggest coffee shops, convenience stores, ATMs, or tourist attractions. The appropriate list also depends on the user's current location: someone in District 1 needs to see nearby places first, whereas someone in Thu Duc needs a different list.

Standard autocomplete only evaluates the text prefix. It does not inherently understand business categories or the user's location. Elasticsearch provides the **Context Suggester**, an extension of the `completion` suggester, to attach context to each suggestion and then filter or boost suggestions based on the context sent at query time.

This lesson focuses on two context types:

- **Category context**: associates suggestions with categories such as `cafe`, `restaurant`, `hospital`, `atm`.
- **Geo context**: associates suggestions with one or more geographic locations, then queries by geohash area around a point.

This content belongs to the **Search Suggestions** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers full-text indexing and document search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. The Context Suggester is a technique for context-aware autocomplete within that search flow.

After this lesson, you will be able to declare context mappings, index suggestion data, query by category and location, tune boosts, read responses, and decide when to use regular search queries instead of the completion suggester.

## 2. Completion Suggester and Context Suggester

The `completion` suggester is designed for autocomplete and search-as-you-type functionality. It optimizes prefix lookups using a specialized in-memory data structure. This structure enables fast lookups but requires resources to build and retain.

For example, a document can supply these inputs:

```json
{
  "suggest": {
    "input": [
      "Coffee House",
      "Coffee House Nguyen Hue",
      "Cafe Nguyen Hue"
    ],
    "weight": 12
  }
}
```

When a user types `cof`, the completion suggester can return inputs starting with that prefix. `weight` helps prioritize higher-value suggestions in the result order.

The Context Suggester adds context conditions to a `completion` field:

| Capability | Completion suggester | Context Suggester |
|---|---|---|
| Prefix-based suggestions | Yes | Yes |
| Input weight score | Yes | Yes |
| Category filtering | No contexts | Yes, via `category` |
| Location filtering/boosting | No contexts | Yes, via `geo` |
| Data structure | `completion` | `completion` with context mapping |

The Context Suggester is not a standalone field type. You still declare a field of type `completion`, and then configure context mappings under the `contexts` property.

Do not confuse the completion suggester with term or phrase suggesters. Completion serves navigation and prefix autocomplete. Term and phrase suggesters are better suited for spell-correction suggestions or similar phrases.

## 3. Operational Model

A category- and location-aware suggestion flow has four steps:

1. The application stores suggestion inputs alongside the document's category and location.
2. Elasticsearch builds the completion index and associates the declared contexts with each input.
3. When the user types a prefix, the application sends the prefix along with the contexts to apply.
4. Elasticsearch returns options matching the prefix and contexts, accompanied by suggestion scores.

```mermaid
flowchart TD
    A["Place document"] --> B["Completion input"]
    A --> C["Category context"]
    A --> D["Geo context"]
    B --> E["Completion index"]
    C --> E
    D --> E
    F["Prefix from user"] --> H["Context suggester"]
    G["Current category and location"] --> H
    E --> H
    H --> I["Suggestion list"]
```

For example, a coffee shop document has input `Coffee House`, category `cafe`, and the shop's coordinates. When a user types `cof`, the application can request suggestions belonging to the cafe category near the user's location.

Contexts are attached to completion inputs at index time. If a place's category or location changes, the document must be updated so the completion index reflects the new context.

## 4. Two Supported Context Types

Each context mapping has a unique name and a type:

| Type | Context value | Purpose |
|---|---|---|
| `category` | String or list of strings | Classifies suggestions by place type, tag, brand, or business group. |
| `geo` | Geo point or geohash | Associates suggestions with locations and queries by geohash cell around a coordinate. |

A `completion` field can declare multiple context mappings. Elasticsearch limits a single `completion` field to at most 10 context mappings. Each mapping needs a distinct name so corresponding values can be passed at index and query time.

For a context-enabled `completion` field, contexts are mandatory in index and query operations. Design your schema and payloads up front to avoid documents lacking required context data.

## 5. Declaring Mappings for Category and Geo Contexts

The example below creates the `places-suggest-003` index. Each place has a name, category, location, and `completion` field `suggest`.

```http
PUT /places-suggest-003
{
  "mappings": {
    "properties": {
      "place_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "location": {
        "type": "geo_point"
      },
      "suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "place_type",
            "type": "category",
            "path": "category"
          },
          {
            "name": "location",
            "type": "geo",
            "path": "location",
            "precision": "5km"
          }
        ]
      }
    }
  }
}
```

Explanation:

- `suggest` is the `completion` field used to generate autocomplete inputs.
- Context `place_type` reads its values from the `category` field.
- Context `location` reads coordinates from the `location` field.
- `location` has type `geo_point`, matching the geo context.
- `precision` configures the index-time geohash resolution.

When `path` is declared, Elasticsearch reads contexts from the corresponding document fields. This avoids repeating categories and coordinates inside every `suggest` object.

Inspect the mapping after creation:

```http
GET /places-suggest-003/_mapping
```

Note: an existing field's mapping cannot be arbitrarily changed from an old data type to a different context configuration. If you need to change context declarations, create a new index, reindex the data, and switch aliases following your application's deployment process.

## 6. Indexing Documents with Category and Location

With a mapping using `path`, documents can be indexed as follows:

```http
PUT /places-suggest-003/_doc/cafe-001?refresh=wait_for
{
  "place_id": "cafe-001",
  "name": "Coffee House Nguyen Hue",
  "category": ["cafe", "food"],
  "location": {
    "lat": 10.7732,
    "lon": 106.7031
  },
  "suggest": {
    "input": [
      "Coffee House Nguyen Hue",
      "Coffee House",
      "Cafe Nguyen Hue"
    ],
    "weight": 15
  }
}
```

A restaurant document:

```http
PUT /places-suggest-003/_doc/restaurant-001?refresh=wait_for
{
  "place_id": "restaurant-001",
  "name": "Saigon Kitchen",
  "category": ["restaurant", "food"],
  "location": {
    "lat": 10.7750,
    "lon": 106.7018
  },
  "suggest": {
    "input": [
      "Saigon Kitchen",
      "Kitchen Saigon"
    ],
    "weight": 10
  }
}
```

A hospital document:

```http
PUT /places-suggest-003/_doc/hospital-001?refresh=wait_for
{
  "place_id": "hospital-001",
  "name": "City Medical Center",
  "category": ["hospital", "health"],
  "location": {
    "lat": 10.7800,
    "lon": 106.6950
  },
  "suggest": {
    "input": [
      "City Medical Center",
      "Medical Center"
    ],
    "weight": 20
  }
}
```

These coordinates are solely illustrative lab data and do not represent official boundaries or addresses.

Because the mapping specifies `path`, Elasticsearch pulls `category` and `location` to attach contexts to the suggest inputs. When a document has multiple categories, all of those values are associated with the suggestion.

Verify indexed documents:

```http
GET /places-suggest-003/_search
{
  "query": {
    "match_all": {}
  }
}
```

## 7. Category Context: Filtering by Category

Category context associates one or more category strings with a suggestion. At query time, you can request suggestions belonging to one or more categories.

Example finding places with prefix `cof` in the `cafe` group:

```http
POST /places-suggest-003/_search
{
  "_source": ["place_id", "name", "category", "location"],
  "suggest": {
    "place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "place_type": ["cafe"]
        }
      }
    }
  }
}
```

In the query:

- `prefix` is the text fragment the user entered.
- `field` specifies the `completion` field.
- `size` is the maximum number of suggestions.
- `contexts.place_type` provides the category used for filtering or boosting.

Multiple categories can be passed:

```json
{
  "place_type": ["cafe", "restaurant"]
}
```

Categories passed within the same category context are combined with OR (disjunction). This means a suggestion with at least one matching category value can be considered. If you want suggestions belonging to either `cafe` or `restaurant`, this declaration fits.

### 7.1. Category Prefix

Category context supports the `prefix` option inside a context clause. When enabled, the category value is treated as a prefix. Example:

```http
POST /places-suggest-003/_search
{
  "suggest": {
    "place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "place_type": [
            {
              "context": "rest",
              "prefix": true
            }
          ]
        }
      }
    }
  }
}
```

This option is useful when a taxonomy shares prefixes across labels. Do not use category prefix as a substitute for normalizing categories; context values should still be managed consistently.

## 8. Geo Context: Filtering by Location

Geo context links suggestions with one or more locations. Elasticsearch encodes coordinates into geohashes at the configured precision. At query time, the user's coordinates are similarly encoded to locate suggestions falling within the corresponding geohash region.

Example finding places with prefix `cof` near the user's location:

```http
POST /places-suggest-003/_search
{
  "_source": ["place_id", "name", "category", "location"],
  "suggest": {
    "nearby-place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "location": {
            "lat": 10.7769,
            "lon": 106.7009
          }
        }
      }
    }
  }
}
```

The `location` context takes the user's current coordinates. Elasticsearch uses geohashes to determine the target region rather than computing exact distances from each place to the user.

Geo context can accept a geo point or a geohash string. For geo points, the typical structure uses `lat` and `lon`. This order differs from GeoJSON arrays, which use `[longitude, latitude]`; pay close attention to each API's format.

### 8.1. Indexing Multiple Locations for One Suggestion

A single suggestion can be associated with multiple locations—for instance, a service with multiple branches or a brand with multiple outlets:

```json
{
  "suggest": {
    "input": "Coffee House",
    "contexts": {
      "location": [
        {
          "lat": 10.7732,
          "lon": 106.7031
        },
        {
          "lat": 10.7800,
          "lon": 106.6950
        }
      ]
    }
  }
}
```

When indexing contexts explicitly like this, the mapping does not declare `path` for the `location` context. If `path` is configured, Elasticsearch can pull contexts from the source field; avoid accidentally passing duplicate explicit contexts without understanding how they combine.

## 9. Combining Category and Geo Contexts

A `completion` field can have both category and geo contexts. Illustrative query:

```http
POST /places-suggest-003/_search
{
  "_source": ["place_id", "name", "category", "location"],
  "suggest": {
    "nearby-cafe-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "place_type": ["cafe"],
          "location": {
            "lat": 10.7769,
            "lon": 106.7009,
            "precision": "10km"
          }
        }
      }
    }
  }
}
```

The query supplies both contexts under their declared mapping names. This integrates category and geo contexts in a single completion request.

**Design point requiring care:** the Context Suggester is not a general-purpose `bool.filter` expression. Multiple categories within one context combine via OR; contexts added to a completion index are also additive. Do not assume that sending two differently named context mappings always expresses a strict AND condition such as “must both belong to category `cafe` AND lie within the geographic area”. Verify behavior with a small dataset on your exact Elasticsearch version.

If the business logic requires all conditions to hold simultaneously, choose one of these approaches:

- Create a composite category context at index time, such as `cafe|district-1`, and query by that composite key. This works well when category and region combinations are known in advance.
- Use the completion suggester to retrieve a candidate pool, then enforce business checks at the application layer. Fetch enough candidates and accept that post-filtering may yield fewer than `size` final items.
- Use a standard `_search` query with `bool.filter` combining prefix search and `geo_distance` when exact AND semantics or true radius checks are required.

For “coffee shops near the user”, if you only need autocomplete prioritized by geohash region, Context Suggester fits well. If the requirement is “category must be `cafe` AND distance at most 2 km AND tenant must match”, model strict conditions with appropriate queries/filters.

## 10. Boosting Suggestions by Category and Geo Context

Context queries can use `boost` to raise the score of matching suggestions. The final score is calculated from the suggestion's `weight` and the matching context's `boost`. The default boost is `1`.

Example prioritizing coffee shops over restaurants:

```http
POST /places-suggest-003/_search
{
  "suggest": {
    "place-suggestion": {
      "prefix": "sa",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "place_type": [
            {
              "context": "cafe",
              "boost": 2
            },
            {
              "context": "restaurant",
              "boost": 1
            }
          ]
        }
      }
    }
  }
}
```

A geo context example using boost:

```http
POST /places-suggest-003/_search
{
  "suggest": {
    "nearby-place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "location": [
            {
              "context": {
                "lat": 10.7769,
                "lon": 106.7009
              },
              "boost": 2
            }
          ]
        }
      }
    }
  }
}
```

Boost is a score multiplier, not a distance. If a suggestion matches multiple contexts, the final score uses the maximum score produced by any matching context; do not assume boosts add together.

You can use `weight` at index time to represent baseline priority, and `boost` at query time to adjust priority per user or search session context.

## 11. Composite Category Contexts When AND Semantics Are Needed

If business logic requires a specific combination, you can construct a composite category context. For instance, instead of storing category `cafe` and area `district-1` separately, the application builds a key like `cafe|district-1`.

Mapping:

```http
PUT /places-composite-suggest
{
  "mappings": {
    "properties": {
      "category_area": {
        "type": "keyword"
      },
      "suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "category_area",
            "type": "category",
            "path": "category_area"
          }
        ]
      }
    }
  }
}
```

Document:

```http
PUT /places-composite-suggest/_doc/1?refresh=wait_for
{
  "category_area": [
    "cafe|district-1",
    "food|district-1"
  ],
  "suggest": {
    "input": ["Coffee House Nguyen Hue"],
    "weight": 10
  }
}
```

Query:

```http
POST /places-composite-suggest/_search
{
  "suggest": {
    "place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "category_area": ["cafe|district-1"]
        }
      }
    }
  }
}
```

This turns multiple known conditions into a single category key. However, if locations change continuously and regions are computed dynamically by geohash, the number of combinations can grow rapidly. Weigh cardinality, index cost, and update frequency before adopting a composite model.

## 12. Geo Precision and Geohash Limitations

The `precision` parameter defines geohash resolution. It can be configured as:

- An integer from `1` to `12` representing geohash length.
- A distance such as `5m`, `1km`, or `10km`, converted into the corresponding precision level.

Higher precision produces smaller geohash cells. Lower precision creates larger cells covering wider areas.

Precision can be configured in two places:

- **Index-time precision** in the context mapping: caps the maximum precision a query can use.
- **Query-time precision** in the geo context clause: chooses the precision to encode the query point.

Query-time precision cannot exceed the maximum declared at index time. If precision is omitted at query time, Elasticsearch uses the index-time mapping precision.

Crucially, `precision: "10km"` does not mean “filter strictly for places within 10 km of the query point”. It selects the geohash cell resolution corresponding roughly to that scale. A place outside the cell yet very close to the query point can still miss the match; a place inside the cell can be farther from the query point than the radius a user imagines.

Therefore:

- Use geo context to filter/boost suggestions by approximate geographic region.
- Use `geo_distance` when true radius checks are needed.
- Tune precision and test along cell boundaries.
- Do not present `precision` as an exact distance guarantee to users.

### 12.1. Neighbour Geohashes

Geo context supports `neighbours` to examine adjacent geohash cells at specified precisions. This reduces the edge case where two nearby points lie on opposite sides of a geohash boundary.

Example:

```json
{
  "location": [
    {
      "context": {
        "lat": 10.7769,
        "lon": 106.7009
      },
      "precision": "5km",
      "neighbours": ["5km", "10km"]
    }
  ]
}
```

Neighbours widen the match area and increase candidate counts. Balance coverage, perceived accuracy, and result volume. Avoid adding all neighbours at every precision without measuring impact.

## 13. Reading Context from a Field vs. Sending Context Explicitly

There are two ways to attach contexts to suggestions.

| Approach | Mapping | Document indexing | Suitable when |
|---|---|---|---|
| Using `path` | Context declares `path` pointing to source field | Send only input/weight; context is read from the document | Category and location already exist in the document. |
| Explicit contexts | Context omits `path` | Send `contexts` inside the `suggest` object | Context is metadata specific to individual suggestion inputs. |

Explicit mapping example:

```json
{
  "suggest": {
    "type": "completion",
    "contexts": [
      {
        "name": "place_type",
        "type": "category"
      },
      {
        "name": "location",
        "type": "geo",
        "precision": "5km"
      }
    ]
  }
}
```

Explicit indexing example:

```json
{
  "suggest": {
    "input": "Coffee House",
    "weight": 15,
    "contexts": {
      "place_type": ["cafe", "food"],
      "location": [
        {
          "lat": 10.7732,
          "lon": 106.7031
        }
      ]
    }
  }
}
```

If a context mapping references a field via `path` and the indexing request also passes explicit contexts, Elasticsearch can index the suggestion with both sets of values. Use this combination only when you intentionally want that behavior.

## 14. Reading Responses and Optimizing Payloads

The completion suggester response sits under the `suggest` key. Each suggestion entry contains the prefix text, offset, length, and an `options` array.

Abbreviated response example:

```json
{
  "suggest": {
    "nearby-cafe-suggestion": [
      {
        "text": "cof",
        "offset": 0,
        "length": 3,
        "options": [
          {
            "text": "Coffee House Nguyen Hue",
            "_index": "places-suggest-003",
            "_id": "cafe-001",
            "_score": 30.0
          }
        ]
      }
    ]
  }
}
```

Notable fields:

- `text`: the matched suggestion input.
- `_index`, `_id`: the index and document producing the option.
- `_score`: suggestion score after applying `weight` and context `boost`.
- `_source`: document data, which may be returned by default.

When using `_search`, filter `_source` to shrink returned payloads:

```http
POST /places-suggest-003/_search
{
  "_source": ["place_id", "name", "category", "location"],
  "suggest": {
    "place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 5,
        "skip_duplicates": true,
        "contexts": {
          "place_type": ["cafe"]
        }
      }
    }
  }
}
```

`skip_duplicates` removes suggestions with duplicate text from the results. This option helps when multiple documents share an input. If using the `_suggest` endpoint, source filtering is not supported the same way as `_search`; use `suggest` inside the Search API when controlling source payloads.

## 15. Distinguishing Geo Suggestions from Distance Queries

Geo context operates on geohashes and encoded cells. It is not an exact meter-based distance calculation. When business requirements mandate a radius limit, use regular geo queries.

Example finding places within a 2 km radius in category `cafe`:

```http
POST /places-suggest-003/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "cafe"
          }
        },
        {
          "geo_distance": {
            "distance": "2km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  }
}
```

This query has clearer semantics for `category AND radius` requirements. To build autocomplete with regular queries, you can combine a prefix query on an appropriate field, `search_as_you_type`, or `match_phrase_prefix` depending on data structure and quality requirements.

| Need | Implementation approach |
|---|---|
| Very fast prefix autocomplete | Completion suggester |
| Autocomplete by category or geohash region | Context Suggester |
| Exact distance within a radius | `geo_distance` |
| Multiple complex AND/OR conditions | `bool.filter` and regular search queries |
| Spell correction | Term or phrase suggester |
| Relevance-ranked full-text search | Query DSL on `text` fields |

## 16. Performance and Data Design

The completion index is stored in memory for fast lookups. Consequently, input count, context mapping count, context cardinality, and shard count all affect resource costs.

Key principles:

- **Index only valuable inputs**: avoid dumping long descriptions, SEO text, or exhaustive address variants into `completion` fields unnecessarily.
- **Limit input counts**: each extra input enlarges the completion structure.
- **Normalize categories**: use stable category codes like `cafe`, `restaurant`, avoiding casing or spelling variants.
- **Control cardinality**: contexts with too many unique values bloat the index.
- **Choose precision deliberately**: overly fine geohashes create many contexts; overly coarse geohashes return overly broad regions.
- **Measure heap and index stats**: monitor completion index resources after loading real data.
- **Optimize shard count based on load**: completion queries across many shards add a gather and fetch phase. A single shard can be faster for completion, though if per-shard heap grows too high you must split shards based on index scale.
- **Set an adequate `size`**: returning hundreds of suggestions per keystroke inflates server and client processing costs.

Inspect index stats with:

```http
GET /places-suggest-003/_stats/completion
```

Measure latency on short, common prefixes, because prefixes like `a` or `ca` match far more candidates than longer prefixes. Benchmark with category context, geo context, and combined contexts.

## 17. Security and Data Partitioning

The Context Suggester filters or boosts suggestions by metadata, but it does not replace application authorization and access control.

For multi-tenant systems:

- Authenticate users before issuing suggest requests.
- Derive the tenant from the server-side session or token; never trust a client-supplied tenant.
- If using tenant as a context, design mandatory context mappings and queries carefully.
- Do not return `_source` containing sensitive fields if the UI only needs place name and ID.
- Test missing context, wrong context, and cross-tenant access cases.
- Restrict index read permissions by application role.

Do not treat contexts as your sole security boundary. If strict data isolation is required, consider per-tenant indices/aliases or regular queries with server-enforced filters and permissions.

## 18. Updating and Deleting Suggestions

Completion suggestions update in near real-time. New or modified documents must be refreshed before updated suggestions appear in search.

Updating category or location:

```http
POST /places-suggest-003/_update/cafe-001?refresh=wait_for
{
  "doc": {
    "category": ["cafe", "food", "bakery"],
    "location": {
      "lat": 10.7740,
      "lon": 106.7040
    }
  }
}
```

If a context pulls from `path`, updating the source field rebuilds the document's contexts when the document is reindexed by the update.

Deleting a place:

```http
DELETE /places-suggest-003/_doc/cafe-001?refresh=wait_for
```

Once deleted, the document's suggestions disappear after the completion index refreshes. If another document indexes the same input, it may still appear.

## 19. Common Errors and Troubleshooting

| Symptom | Possible cause | Fix |
|---|---|---|
| Suggest query reports missing context | `completion` field has context mapping, but index/query omits required context | Verify every context name in mapping and payload. |
| No suggestions despite matching prefix | Mismatched query context, wrong mapping name, or unrefreshed document | Check mapping, indexed contexts, and refresh state. |
| Suggestions not filtered by expected category | Wrong category value or mistaking OR for AND | Normalize taxonomy; use composite context or `bool` filter when AND is needed. |
| Geo suggestions miss a very close point | Two points fall in adjacent geohash cells | Adjust `precision` or `neighbours` and test cell boundaries. |
| Geo suggestions include points outside desired radius | `precision` represents a geohash cell, not exact distance | Use `geo_distance` for radius requirements. |
| Heap grows after adding contexts | Context mappings enlarge the completion index | Reduce inputs, cardinality, context mappings, and re-measure. |
| Duplicate names in results | Multiple documents share an input | Enable `skip_duplicates` or deduplicate in the application. |
| Source response too large | Suggestions return full `_source` by default | Use `_search` with source filtering. |
| Old place still appears | Document not refreshed or another document holds the same input | Refresh, inspect documents, and update/delete affected records. |

## 20. Practice Exercises

Use the `places-suggest-003` index from the lab.

**Exercise 1 — Mapping.** Why must the `suggest` field use type `completion`?

*Answer:* The Context Suggester extends the completion suggester. The `completion` field builds the data structure for fast prefix lookups.

**Exercise 2 — Category context.** A document has `category: ["cafe", "food"]`. The query passes only `place_type: ["cafe"]`. Can the document be suggested?

*Answer:* Yes, if the prefix matches and other conditions fit, because the document is tagged with category `cafe`.

**Exercise 3 — Geo context.** A context mapping uses `path: "location"`. What type should the `location` field have?

*Answer:* `geo_point`.

**Exercise 4 — Precision.** Does `precision: "10km"` guarantee results are at most 10 km from the user?

*Answer:* No. It sets a geohash resolution corresponding to cells roughly around that size, not an exact radius measurement.

**Exercise 5 — Boost.** A context query specifies `boost: 3`. What does this mean?

*Answer:* The score of suggestions matching that context is multiplied by the boost factor per the suggester's scoring mechanism; it is neither distance nor result count.

**Exercise 6 — AND.** Business logic requires a document to belong to category `cafe` AND be within a 2 km radius. Should two context mappings be treated as an arbitrary AND expression?

*Answer:* No. The Context Suggester is not a general `bool` query. Use a composite context if combinations are predefined, or `bool.filter` with `geo_distance` when exact AND semantics are required.

**Exercise 7 — Multiple branches.** A brand has three branches and wants suggestions near any branch. What should you do?

*Answer:* Attach multiple `location` geo contexts to the suggestion or model each branch as a separate document depending on how results are managed and displayed.

**Exercise 8 — Duplicate suggestions.** Multiple documents share input `Coffee House`. Which option removes duplicate suggestion text in the response?

*Answer:* `skip_duplicates: true`.

**Exercise 9 — Resources.** Why can adding many contexts increase heap usage?

*Answer:* The completion index and context variants are stored in in-memory lookup structures; more inputs and contexts enlarge those structures.

**Exercise 10 — Choosing a technique.** When you need autocomplete near the user's location with a strict 500 m radius, what should you use?

*Answer:* A regular search query combining prefix search and `geo_distance`; do not rely on geo context as an exact radius guarantee.

## 21. References

- [Elastic — Suggester examples, Context suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters): context mappings, category context, geo context, queries, boost, precision, and neighbours.
- [Elastic — Completion suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters#completion-suggester): `completion` field, input, weight, querying, response, and `skip_duplicates`.
- [Elastic — Geo-point field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point): `geo_point` mapping and coordinate formats.
- [Elastic — Geo-distance query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query): exact geographic distance queries in declared distance units.

**Takeaway:** The Context Suggester is the completion suggester extended with context mappings. Use `category` to filter or boost by category and `geo` to filter or boost by geohash cell. Contexts make autocomplete adapt to users, but geo `precision` is not an exact radius and contexts do not replace `bool.filter` when business logic requires strict multi-condition AND filtering.
