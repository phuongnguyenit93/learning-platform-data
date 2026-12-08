# Designing Multi-Field Queries for Product or Article Search

## 1. Why Search Across Multiple Fields?

An online store has product documents containing name, brand, description, category, and SKU. Users might enter "bàn phím cơ", "Logitech", or "KB-1001". They expect:

- Products matching well in the name to rank higher than descriptions merely mentioning a keyword.
- Brand and category to still contribute to results.
- Exact SKU matches to be strongly prioritized.
- In-stock / active products to appear while discontinued products are filtered out.
- Near-exact phrases to rank above documents containing scattered words.

An article management system shares similar needs: searching across title, summary, body, author, and tags, where the title typically outweighs the body.

This is the **multi-field full-text search** problem. Rather than issuing `match` on a single field, the application coordinates multiple fields, analyzers, and relevance strategies to boost recall while preserving sensible ranking.

This lesson belongs to the **Full-Text Search** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The content connects mappings, analyzers, Query DSL, relevance scoring, synonyms, exact matches, aggregations, and Java/Spring Data Elasticsearch integration.

### Learning Objectives

After this lesson, you will be able to:

1. Design mappings for products or articles with multiple text fields.
2. Choose among `best_fields`, `most_fields`, `cross_fields`, and phrase queries.
3. Combine full-text queries with `bool`, exact filters, and business rules.
4. Use field boosts, phrase boosts, and exact identifiers to steer relevance.
5. Design typeahead suggestions, fuzzy matching, and highlighting.
6. Analyze rankings via `_explain`, `profile`, and evaluation query sets.
7. Execute queries via REST, Java API Client, and Spring Data Elasticsearch.

## 2. Start from Data Structure and Each Field's Purpose

Never pick a multi-field query before understanding what data each field stores and what role that field serves.

### 2.1. Sample Product Document

```json
{
  "product_id": "p-1001",
  "sku": "KB-1001",
  "name": "Bàn phím cơ không dây Logitech",
  "brand": "Logitech",
  "category": "keyboard",
  "description": "Bàn phím cơ kết nối Bluetooth, thiết kế gọn nhẹ cho văn phòng",
  "tags": ["bluetooth", "mechanical", "wireless"],
  "active": true,
  "price_vnd": 1290000,
  "popularity": 850
}
```

Fields do not play the same role:

| Field | Search Role | Typical Mapping |
|---|---|---|
| `name` | Most important content, full-text | `text`; optionally with a `keyword` subfield |
| `brand` | Full-text searchable or exact filter | `keyword`, or multi-field if both are needed |
| `category` | Category filtering | `keyword` |
| `description` | Full-text, usually weighted lower than name | `text` |
| `tags` | Exact filtering/tagging, or full-text per requirements | `keyword` or dedicated model |
| `sku` | Identifier requiring exact matching | `keyword` |
| `active` | Filter active products | `boolean` |
| `price_vnd` | Ranges, sorting, and aggregations | `long` |
| `popularity` | Secondary ranking signal | `integer`/`long` |

A good query does not necessarily search every field. SKU, status, and price serve different purposes than name/description. Dumping every field into `multi_match` broadens queries indiscriminately, makes scoring hard to control, and yields off-target hits.

### 2.2. Sample Article Document

```json
{
  "article_id": "a-2001",
  "title": "Thiết kế truy vấn nhiều trường trong Elasticsearch",
  "summary": "Kết hợp match, multi_match và bool query để cải thiện tìm kiếm",
  "body": "Elasticsearch hỗ trợ full-text search qua analyzer và Query DSL...",
  "author_name": "Nguyen An",
  "tags": ["elasticsearch", "search", "query-dsl"],
  "status": "published",
  "published_at": "2026-11-20T09:00:00Z"
}
```

For articles:

- `title` usually carries the highest weight.
- `summary` helps identify the high-level topic.
- `body` is broader and usually weighted lower.
- `author_name` can be searched by name, but should not overshadow article content.
- `tags` and `status` are typically exact filters.

Query design must reflect this hierarchy rather than simply tossing all fields into one list.

## 3. Mappings and Analyzers for Multi-Field Search

### 3.1. Creating a Sample Product Index

The example below creates an index with full-text, exact, sort/filter, and typeahead fields:

```http
PUT /products-multifield-search-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "catalog_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      },
      "normalizer": {
        "catalog_keyword_lower": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "sku": {
        "type": "keyword",
        "normalizer": "catalog_keyword_lower"
      },
      "name": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text",
        "fields": {
          "raw": {
            "type": "keyword",
            "normalizer": "catalog_keyword_lower",
            "ignore_above": 256
          }
        },
        "copy_to": "name_suggest"
      },
      "name_suggest": {
        "type": "search_as_you_type"
      },
      "brand": {
        "type": "keyword",
        "normalizer": "catalog_keyword_lower"
      },
      "category": {
        "type": "keyword"
      },
      "description": {
        "type": "text",
        "analyzer": "catalog_text",
        "search_analyzer": "catalog_text"
      },
      "tags": {
        "type": "keyword",
        "normalizer": "catalog_keyword_lower"
      },
      "active": {
        "type": "boolean"
      },
      "price_vnd": {
        "type": "long"
      },
      "popularity": {
        "type": "integer"
      }
    }
  }
}
```

Explanation:

- `name` and `description` are `text` for tokenization and full-text search.
- `name.raw` is a `keyword` multi-field for exact matching, sorting, or aggregating on the full name.
- `sku` is `keyword`; the normalizer allows case-insensitive and diacritic-folded matching per the declared filter chain.
- `brand` and `tags` use `keyword` since this example prioritizes filtering and exact matching.
- `name_suggest` uses `search_as_you_type`; `copy_to` copies `name` content into the suggestion field without duplicating the key in source JSON.
- `dynamic: strict` helps catch unexpected fields outside the schema. It does not enforce access control or business validation.

`number_of_replicas: 0` is only for single-node labs. Production requires replicas sized for fault tolerance and cluster capacity.

### 3.2. Analyzers Affect Results at Both Index and Search Time

The `catalog_text` analyzer uses the standard tokenizer, lowercase, and asciifolding. For example, the name:

```text
Bàn phím cơ không dây Logitech
```

can be analyzed into tokens like:

```text
ban, phim, co, khong, day, logitech
```

This is illustrative; exact tokens depend on analyzer and version. `asciifolding` addresses diacritic differences at the character level; it is **not a deep Vietnamese linguistic analyzer** and does not fully solve compound words, typos, or synonyms.

Inspect via:

```http
POST /products-multifield-search-lab/_analyze
{
  "analyzer": "catalog_text",
  "text": "Bàn phím cơ không dây Logitech"
}
```

For `keyword` fields, a normalizer emits one normalized token value rather than splitting sentences into words like a `text` analyzer.

### 3.3. Indexing Sample Data

```http
POST /products-multifield-search-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-1001"}}
{"product_id":"p-1001","sku":"KB-1001","name":"Bàn phím cơ không dây Logitech","brand":"Logitech","category":"keyboard","description":"Bàn phím cơ kết nối Bluetooth, thiết kế gọn nhẹ cho văn phòng","tags":["bluetooth","mechanical","wireless"],"active":true,"price_vnd":1290000,"popularity":850}
{"index":{"_id":"p-1002"}}
{"product_id":"p-1002","sku":"KB-1002","name":"Bàn phím văn phòng có dây","brand":"Keychron","category":"keyboard","description":"Bàn phím nhỏ gọn phù hợp làm việc tại văn phòng","tags":["office","wired"],"active":true,"price_vnd":590000,"popularity":620}
{"index":{"_id":"p-1003"}}
{"product_id":"p-1003","sku":"MS-1003","name":"Chuột không dây Logitech","brand":"Logitech","category":"mouse","description":"Chuột Bluetooth dùng cho máy tính xách tay và máy tính để bàn","tags":["bluetooth","wireless"],"active":true,"price_vnd":490000,"popularity":910}
{"index":{"_id":"p-1004"}}
{"product_id":"p-1004","sku":"KB-1004","name":"Bàn phím cơ gaming RGB","brand":"HyperX","category":"keyboard","description":"Bàn phím cơ chơi game với đèn RGB và switch tactile","tags":["gaming","mechanical"],"active":false,"price_vnd":1890000,"popularity":780}
{"index":{"_id":"p-1005"}}
{"product_id":"p-1005","sku":"MN-1005","name":"Màn hình 27 inch","brand":"Dell","category":"monitor","description":"Màn hình độ phân giải cao dành cho văn phòng","tags":["display","office"],"active":true,"price_vnd":3690000,"popularity":700}
```

Bulk payloads use NDJSON, not JSON arrays. Every action and source document sits on its own line; real HTTP requests require a trailing newline. Check `errors` and individual `items`. `refresh=wait_for` makes written documents immediately visible to lab search queries.

## 4. Multi-Field Queries with `multi_match`

`multi_match` searches the same query string across multiple fields. It is one of the primary queries when building product or article search.

Basic example:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": [
        "name",
        "description"
      ]
    }
  }
}
```

If `fields` is omitted, the query may fall back to cluster/index default-field settings; never rely on that default for critical business APIs. Explicit declaration gives tighter field control and stabler relevance.

### 4.1. Field Boosting with the `^` Symbol

Example:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": [
        "name^4",
        "description"
      ]
    }
  }
}
```

`name^4` increases the score weight contributed by `name` relative to `description`. A boost factor is one part of scoring—**it does not guarantee a result receives literally four times the score**; final scores also depend on BM25, term frequency, inverse document frequency, field length, and the `multi_match` type.

Typically:

- `name^4`: product name is a strong signal.
- `brand^2`: brand has medium weight if brand search is a common use case.
- `description^1`: description provides supporting signals.

Never pick boosts purely by intuition. Use an evaluation query set, inspect top-k results, and tune based on relevance quality.

### 4.2. Key `multi_match` Types

`multi_match` supports several `type` modes, each combining field scores differently.

| Type | Interpretation | When to Use |
|---|---|---|
| `best_fields` | Finds the best-matching field; other fields can contribute via `tie_breaker` | One field usually holds most of the query phrase, e.g., name or description. |
| `most_fields` | Combines scores across multiple matching fields | Same content indexed in multiple ways, e.g., `title` and alternate analyzer subfields. |
| `cross_fields` | Treats multiple fields as parts of a single logical text; terms can appear across different fields | Data split into components such as first/last name or compatible combined text attributes. |
| `phrase` | Searches for phrases within each field | Want to prioritize consecutive words. |
| `phrase_prefix` | Phrase search where the final token is a prefix | Search-as-you-type phrase suggestions; requires limiting expansion. |
| `bool_prefix` | Combines boolean matching with prefix matching on the final token | Instant typeahead with `search_as_you_type`. |

### 4.3. `best_fields`: Prioritizing the Best-Matching Field

This is the default type for `multi_match`. It combines branches roughly like `dis_max`: the highest-scoring field supplies the main signal, while other fields can add partial weight via `tie_breaker`.

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim co",
      "type": "best_fields",
      "fields": [
        "name^4",
        "description"
      ],
      "tie_breaker": 0.2
    }
  }
}
```

`tie_breaker` from 0 to 1 tunes how much non-winning matching fields contribute. Larger values reward matching across multiple fields more strongly. If you only want the best field, the default of 0 is usually suitable.

Use `best_fields` when a product can be identified by either name or description, yet a strong match in the name outweighs scattered mentions across fields.

### 4.4. `most_fields`: Combining Multiple Representations of the Same Content

For instance, a title with multiple representations:

- `title`: standard analyzer.
- `title.folded`: diacritic-folded.
- `title.stemmed`: language-appropriate stemming analyzer.

Query:

```http
GET /articles/_search
{
  "query": {
    "multi_match": {
      "query": "elasticsearch search",
      "type": "most_fields",
      "fields": [
        "title^3",
        "title.folded^2",
        "title.stemmed"
      ]
    }
  }
}
```

`most_fields` sums/combines signals across matching fields. This can boost confidence when multiple analysis paths support the query, yet risks **double-counting signals** when fields are near-duplicates. Measure results on real data.

### 4.5. `cross_fields`: A Single Query Spanning Multiple Fields

Suppose a product name is stored across two fields:

```json
{
  "brand": "Logitech",
  "name": "Bàn phím cơ không dây"
}
```

A user types `"logitech ban phim"`. With `best_fields`, neither field alone may contain all terms. `cross_fields` fits cases where fields form parts of one logical text that should be evaluated together:

A cleaner example is an author profile with `first_name` and `last_name`, both `text` using the same search analyzer:

```http
GET /authors/_search
{
  "query": {
    "multi_match": {
      "query": "nguyen an",
      "type": "cross_fields",
      "fields": [
        "first_name",
        "last_name"
      ],
      "operator": "and"
    }
  }
}
```

A document with `first_name: "Nguyen"` and `last_name: "An"` can match because terms are searched across the compatible field group. This example assumes both fields share the same analyzer. Do not treat `keyword` `brand` and `text` `name` in the product index as a single uniform `cross_fields` group; differing analyzers cause Elasticsearch to split them into separate groups.

With `cross_fields`:

- Fields sharing the same search analyzer are typically grouped for term-centric processing.
- Each term can match in any field within the group.
- If analyzers differ, fields are split into separate groups, losing unified single-field behavior.
- `operator` and `minimum_should_match` apply per field group; inspect actual execution behavior.

Do not use `cross_fields` merely because multiple fields exist. It works best when fields represent **components of the same logical attribute**. For product names and long descriptions with distinct roles, `best_fields` is usually easier to control.

## 5. Phrase Matching and Prioritizing Exact Phrases

### 5.1. `match_phrase`

`match_phrase` requires tokens to match in order and close proximity per query definition:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "match_phrase": {
      "name": {
        "query": "ban phim co",
        "slop": 0
      }
    }
  }
}
```

`slop: 0` requires tokens to be adjacent in position. Raising `slop` allows limited gaps/transpositions; keep it small when exact phrasing matters.

### 5.2. `multi_match` of Type `phrase`

When searching phrases across multiple fields:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "type": "phrase",
      "fields": [
        "name^4",
        "description"
      ],
      "slop": 0
    }
  }
}
```

Phrase queries are commonly used as a supplementary signal inside `bool.should` to boost documents with matching phrases, while a regular `match` maintains broader recall.

### 5.3. Phrase Prefix

`phrase_prefix` supports queries where the final token is a prefix. Example:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim kh",
      "type": "phrase_prefix",
      "fields": ["name"],
      "max_expansions": 20
    }
  }
}
```

`max_expansions` caps prefix expansion on the final token. This can assist phrase suggestions, provided expansions are bounded and performance is evaluated. For search-as-you-type, `bool_prefix` is usually a better choice.

## 6. Combining Multi-Field Queries with `bool`

A production product query typically includes:

- Mandatory full-text conditions.
- Business filtering conditions.
- Optional boosting signals.
- Optional exact SKU or phrase matches.

### 6.1. Distinguishing `must`, `should`, and `filter`

| Clause | Affects Result Set | Affects Score |
|---|---|---|
| `must` | Document must match | Yes |
| `filter` | Document must match | No |
| `should` | Depends on `minimum_should_match`; typically optional when `must`/`filter` exist | Yes |
| `must_not` | Excludes matching documents | No |

Conditions such as `active=true`, category, price range, or tenant usually belong in `filter`. Text queries belong in `must` or `should` depending on business logic.

### 6.2. Comprehensive Product Query

```http
GET /products-multifield-search-lab/_search
{
  "size": 20,
  "track_total_hits": true,
  "_source": [
    "product_id",
    "sku",
    "name",
    "brand",
    "category",
    "price_vnd",
    "popularity"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "ban phim khong day",
            "type": "best_fields",
            "fields": [
              "name^4",
              "description"
            ],
            "operator": "or",
            "minimum_should_match": "75%"
          }
        }
      ],
      "filter": [
        { "term": { "active": true } },
        { "term": { "category": "keyboard" } },
        {
          "range": {
            "price_vnd": {
              "lte": 2000000
            }
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "name": {
              "query": "ban phim khong day",
              "boost": 3
            }
          }
        },
        {
          "term": {
            "sku": {
              "value": "KB-1001",
              "boost": 8
            }
          }
        },
        {
          "term": {
            "brand": {
              "value": "Logitech",
              "boost": 1.5
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "popularity": "desc" }
  ]
}
```

Breakdown:

1. `must` requires the product to match full-text on name or description.
2. `name^4` prioritizes name over description.
3. `minimum_should_match: "75%"` enforces a matching term ratio per the query type's semantics.
4. `filter` removes inactive products, wrong categories, or out-of-budget items without adding to relevance score.
5. `should` boosts scores for phrase matches in name, exact SKU matches, or brand matches.
6. Sort by `_score` first, then `popularity`; popularity acts as a tie-breaker when preceding sort values are equal.

**Note:** `should` at the `bool` level is optional by default when `must` or `filter` is present. In this example it only boosts scores. If at least one `should` signal must match, add `minimum_should_match: 1` at the `bool` level; doing so changes which documents are returned.

### 6.3. Matching SKUs Without Requiring a Full-Text Match

The query above puts full-text inside `must`, so an exact SKU match that does not match name/description would still be excluded. If business logic dictates an exact SKU match qualifies on its own, move search branches into `should` and require at least one branch:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } }
      ],
      "should": [
        {
          "term": {
            "sku": {
              "value": "KB-1001",
              "boost": 10
            }
          }
        },
        {
          "multi_match": {
            "query": "ban phim khong day",
            "fields": ["name^4", "description"],
            "type": "best_fields"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

This is a key business decision: **is an exact SKU match an independent search path, or merely a boosting signal on full-text results?** Structure the `bool` query according to that answer.

## 7. Designing Multi-Field Queries for Articles

For articles, titles and summaries generally carry higher weight than long bodies.

### 7.1. Illustrative Mapping

```http
PUT /articles-multifield-search-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "article_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "article_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "article_text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "summary": {
        "type": "text",
        "analyzer": "article_text"
      },
      "body": {
        "type": "text",
        "analyzer": "article_text"
      },
      "author_name": {
        "type": "text",
        "analyzer": "article_text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 128 }
        }
      },
      "tags": { "type": "keyword" },
      "status": { "type": "keyword" },
      "published_at": { "type": "date" },
      "view_count": { "type": "long" }
    }
  }
}
```

### 7.2. Query Prioritizing title, summary, and body

```http
GET /articles-multifield-search-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "elasticsearch multi field query",
            "type": "best_fields",
            "fields": [
              "title^5",
              "summary^3",
              "body"
            ],
            "minimum_should_match": "75%"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "elasticsearch multi field",
              "boost": 4
            }
          }
        },
        {
          "term": {
            "tags": {
              "value": "elasticsearch",
              "boost": 1.5
            }
          }
        }
      ]
    }
  }
}
```

Here:

- `title^5` prioritizes the title.
- `summary^3` plays a supporting role.
- `body` provides broad recall.
- `status=published` sits in `filter`, adding no score.
- Phrase matches on title and exact tag matches act as boost signals.

If users search by author, add an intentional query branch for `author_name` or a dedicated search mode. Dumping every field into one `multi_match` can rank articles highly just because an author's name matches a keyword while the content is unrelated.

## 8. Understanding Parameters Affecting Matching Term Count

### 8.1. `operator`

`operator` can be `or` or `and`:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "match": {
      "name": {
        "query": "ban phim khong day",
        "operator": "and"
      }
    }
  }
}
```

- `or` allows documents containing one or more matching terms; higher recall.
- `and` requires all analyzed terms to match; precision can be higher, yet risks missing results when queries are long or users add extra words.

With `best_fields`, `operator` usually applies within each field; do not assume it splits terms arbitrarily across fields. When term-centric matching across fields is needed, evaluate `cross_fields` or `combined_fields` depending on version and use case.

### 8.2. `minimum_should_match`

Allows requiring a minimum count or percentage of matching terms:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "match": {
      "description": {
        "query": "ban phim co khong day logitech",
        "minimum_should_match": "60%"
      }
    }
  }
}
```

Values can be absolute counts, percentages, or complex conditional expressions. Percentages are computed against post-analysis clauses/terms per the query's semantics. Test both short and long queries, as an overly high threshold drops recall while an overly low threshold introduces noise.

### 8.3. Field Boosts Differ from Query Boosts

- **Field boost**: `name^4` prioritizes one field inside `multi_match`.
- **Query boost**: `"boost": 3` increases the weight of a specific query branch.
- **Function score**: combines text scores with external signals such as popularity, freshness, or rating.

Boost is not a probability and has no business unit. Do not interpret `_score=12` as a product being "twice as relevant" as a product with `_score=6`.

## 9. Searching While Users Are Typing

Full-text search for completed strings and typeahead serve different goals. When a user has only typed `ban phi`, the final token is incomplete; queries usually need prefix matching.

### 9.1. `search_as_you_type` and `bool_prefix`

The lab index already includes `name_suggest` mapped as `search_as_you_type`. Query:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phi",
      "type": "bool_prefix",
      "fields": [
        "name_suggest",
        "name_suggest._2gram",
        "name_suggest._3gram"
      ]
    }
  }
}
```

`search_as_you_type` builds subfields for prefixes and shingles. The `bool_prefix` query analyzes the query, applying term matching to preceding tokens and prefix matching to the final token per the query type's mechanics.

Benefits:

- Supports matching before the user finishes typing the last word.
- Leverages shingle subfields to prioritize adjacent phrases.
- Eliminates manually building separate prefix queries for every position.

In exchange, this field incurs additional indexing overhead. Enable it only for fields requiring typeahead rather than applying it across all text fields indiscriminately.

### 9.2. `prefix` and `phrase_prefix`

`prefix` on a `keyword` field fits prefix lookup on codes or keyword values. `phrase_prefix` on text queries fits phrase suggestions, provided expansions are bounded. Never run `*term*` wildcards across all fields on every keystroke; such queries can become very expensive.

### 9.3. Fuzzy Matching for Typos

If a user types `logiteh` instead of `logitech`, fuzzy matching can find nearby terms:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "logiteh",
      "fields": ["name", "description"],
      "fuzziness": "AUTO",
      "prefix_length": 2,
      "max_expansions": 20
    }
  }
}
```

Fuzzy matching relies on character edit distance and increases term expansions. Constrain it:

- Use fuzziness on appropriate text fields, never on SKUs/codes requiring exact matches.
- Set `prefix_length` to keep initial characters exact.
- Cap `max_expansions`.
- Do not assume fuzziness combines with every `multi_match` type; types like `phrase` do not support `fuzziness`.
- Consider enabling fuzziness only when normal queries return zero results or when terms are sufficiently long.

Fuzziness does not understand synonyms. `laptop` and `máy tính xách tay` require synonyms or semantic search, not fuzziness.

## 10. Highlighting Results

Highlighting helps the UI show text snippets containing matched terms:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": ["name^4", "description"]
    }
  },
  "highlight": {
    "pre_tags": ["<mark>"],
    "post_tags": ["</mark>"],
    "fields": {
      "name": {
        "number_of_fragments": 0
      },
      "description": {
        "fragment_size": 120,
        "number_of_fragments": 2
      }
    }
  }
}
```

`number_of_fragments: 0` returns the entire field in the highlight as supported; for long descriptions, fragments cap snippet length. Highlighting:

- Does not change the hit set or relevance scores.
- Can vary depending on highlighter type and analyzer.
- Returns marked-up source text; the UI must safely escape/sanitize output rather than injecting raw HTML into the DOM.
- Is not complete proof that every query word matched in exact positions.

## 11. Combining Relevance with Popularity or Freshness

BM25 is the standard default scoring mechanism for text fields. However, product/article systems often need additional business signals:

- Popularity / view count.
- Publication date or freshness.
- Rating / quality score.
- Stock status or priority flags.

Never sort purely by popularity when relevance is the goal; a popular yet unrelated product could outrank exact matches.

### 11.1. Function Score

Example combining text relevance with a popularity signal:

```http
GET /products-multifield-search-lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "multi_match": {
          "query": "ban phim",
          "fields": ["name^4", "description"]
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "factor": 0.2,
        "missing": 0
      },
      "boost_mode": "sum",
      "score_mode": "sum"
    }
  }
}
```

`log1p` dampens extreme popularity values as counts grow large. `factor` and `boost_mode` control how strongly this signal combines with the text score. Calibrate using offline evaluations and A/B tests; a mathematically clean formula does not automatically improve conversion or user satisfaction.

### 11.2. Sorting and Scoring Serve Different Goals

If a request specifies:

```json
{
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

results are ordered by price, no longer prioritizing `_score` as the primary sort key. If relevance should come first, place `"_score": "desc"` before the field sort. If the true goal is lowest price first, treat it explicitly as a separate business sort mode.

## 12. Debugging Relevance: Explain and Profile

### 12.1. Explain for a Single Document

When a document ranks surprisingly high or low:

```http
GET /products-multifield-search-lab/_explain/p-1001
{
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": ["name^4", "description"],
      "type": "best_fields"
    }
  }
}
```

`_explain` breaks down why a document matched and how components contributed to its score. Use it to see:

- Which fields matched the query.
- Which terms contributed score.
- How boosts took effect.
- Why one document scored higher or lower than another.

Do not enable explain across all production responses due to large payloads and high overhead.

### 12.2. Profile Query

```http
GET /products-multifield-search-lab/_search
{
  "profile": true,
  "query": {
    "multi_match": {
      "query": "ban phim khong day",
      "fields": ["name^4", "description"],
      "type": "best_fields"
    }
  }
}
```

`profile` reports internal shard-level execution timing of query parts. It helps diagnose expensive queries, though profiling adds overhead and verbose output. Never enable `profile: true` by default on user requests.

### 12.3. Relevance Evaluation Query Suite

Maintain a representative query suite:

| Query | Expected Outcome | What to Verify |
|---|---|---|
| `ban phim` | Keyboard products rank near the top | Is name boosted over description? |
| `logitech` | Logitech products | Do exact/brand filters work? |
| `KB-1001` | Matching SKU ranks first | Is exact identifier prioritized? |
| `ban phim khong day` | Exact phrase in name ranks highest | Does phrase boost help? |
| `logiteh` | Approximate matches if fuzziness is on | Does fuzziness produce false positives? |
| `man hinh` | Monitors, not keyboards | Does the query have adequate precision? |

Measure metrics such as Precision@k, Recall@k, MRR, or NDCG when relevance labels exist. If labels do not exist yet, start with structured manual reviews and real query logs.

## 13. Performance Optimization for Multi-Field Search

### 13.1. Do Not Search Every Field

Every extra field adds query and scoring work. Include in `fields` only fields with clear search value. Avoid adding:

- Numeric/boolean fields to text `multi_match`.
- Metadata or exact-match code fields to full-text queries.
- Very long `body` fields with high boosts when title/summary suffice.
- Dozens of near-duplicate subfields merely to inflate match counts.

### 13.2. Use Filters for Non-Scored Conditions

Place active/category/tenant/status/range conditions in `bool.filter` so structural checks skip relevance scoring. Filter contexts can leverage caching mechanisms, though you should not assume every filter is cached or accelerates every query unconditionally.

### 13.3. Limit Results and Payloads

- Choose an appropriate `size`.
- Use `_source` filtering to return only UI-required fields.
- Cap exact total hit tracking when exact totals are unnecessary.
- Use PIT + `search_after` for deep pagination instead of growing `from` indefinitely.
- Avoid highlighting huge body fields with many fragments needlessly.

### 13.4. Optimize Mappings Before Tuning Queries

If queries need exact matching, add a `keyword` subfield rather than enabling `fielddata` on `text`. If autocomplete is needed, use `search_as_you_type` or an evaluated prefix model rather than broad wildcards. If synonyms are needed, consider search-time `synonym_graph` and monitor query expansion.

## 14. Java API Client: Multi-Field Queries

Java API Client example:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;
import java.util.List;

public class ProductSearchService {
    private final ElasticsearchClient client;

    public ProductSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<Product> search(String text)
            throws IOException {
        return client.search(s -> s
            .index("products-multifield-search-lab")
            .size(20)
            .query(q -> q.bool(b -> b
                .must(m -> m.multiMatch(mm -> mm
                    .query(text)
                    .type(TextQueryType.BestFields)
                    .fields(List.of("name^4", "description"))
                ))
                .filter(f -> f.term(t -> t
                    .field("active")
                    .value(true)
                ))
            )),
            Product.class
        );
    }
}
```

The example shows text querying plus an active filter. In production code, validate blank queries, enforce length limits, add tenant filters from authenticated identity, cap `size`, and handle timeouts/partial shard failures.

### 14.1. Exact SKU Alongside Full-Text

You can add a `should` branch in the builder:

```java
.should(sq -> sq.term(t -> t
    .field("sku")
    .value(text)
    .boost(8.0f)
))
```

This builder snippet augments the `bool` lambda above. If an exact SKU match should qualify on its own, put both the full-text and exact branches inside `should` with `minimum_should_match(1)`; otherwise, the full-text `must` clause remains mandatory.

## 15. Spring Data Elasticsearch

Spring Data Elasticsearch provides repositories and `ElasticsearchOperations` for executing searches. You can use `@Query` with JSON Query DSL for simpler queries:

```java
import org.springframework.data.elasticsearch.annotations.Query;
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;
import java.util.List;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    @Query("""
      {
        "bool": {
          "must": [
            {
              "multi_match": {
                "query": "?0",
                "type": "best_fields",
                "fields": ["name^4", "description"]
              }
            }
          ],
          "filter": [
            { "term": { "active": true } }
          ]
        }
      }
      """)
    List<Product> searchCatalog(String text);
}
```

This example illustrates declaring JSON queries inside an annotation. Text block syntax requires a Java version supporting text blocks; parameter binding and annotation constraints must be verified against your project's Spring Data Elasticsearch version.

When queries involve dynamic conditions, sorting, highlighting, aggregations, or multi-tenant filters, construct them in the service layer via `NativeQuery`/`ElasticsearchOperations` or the Java API Client. Never concatenate raw JSON strings from user input, as that invites escaping bugs and unintended query injections.

### 15.1. Separating the Query Builder from the Controller

A clean architecture:

```text
HTTP Controller
     |
     v
Search Service
     |
     +--> Validate query text
     +--> Resolve authorized tenant
     +--> Build multi_match
     +--> Add filters and sort
     +--> Add highlight/source fields
     |
     v
Spring Data Elasticsearch / Java API Client
     |
     v
Elasticsearch index
```

The controller only accepts user parameters and returns responses; the service decides which fields are searched, which tenant is authorized, and how relevance weights apply. This prevents clients from supplying arbitrary field names, indexes, or Painless scripts.

## 16. Common Issues and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Found in description, yet title match is not prominent | Inappropriate field boost or unexpected query type | Measure relevance, adjust field boosts, and inspect with explain. |
| Multi-word query fails when words sit across different fields | Using `best_fields` with `operator: and` forces one field to contain all terms | Evaluate `cross_fields`/`combined_fields` for logically shared fields, or adjust query. |
| Abnormally inflated scores across subfields | `most_fields` sums signals from similar representations | Reduce subfields, tune boosts, or switch to `best_fields`. |
| SKUs are not prioritized | SKU included in text query instead of exact keyword branch | Use a `term` query on a `keyword` field with boost. |
| Older articles outrank newer ones at similar relevance | Freshness omitted from score/sort | Add a controlled freshness signal or sort by score then date. |
| Typeahead is slow | Over-broad prefix expansion, too many fields, or large batch size | Use `search_as_you_type`, limit fields/size, and benchmark. |
| Fuzziness returns too many results | Overly wide fuzziness/`max_expansions` or applied to unsuitable fields | Cap fuzziness, `prefix_length`, and enable only when needed. |
| Highlighting mismatches query results | Highlighter differs from field analyzer/mapping or fragment limits | Verify highlighted fields, analyzers, and highlighter type. |
| Name sorting does not follow expected order | Sorting on `keyword` lacks language collation | Create an appropriate sort key/normalizer and test language data. |
| Query returns active items across wrong tenants | Missing tenant filter or client-supplied tenant ID | Derive tenant filter from authenticated identity; use DLS if applicable. |
| Java query builder fails to compile | Java API Client version differs from example | Use APIs matching your dependency version; check generated builders/enums. |

## 17. Product or Article Query Design Checklist

**Data and Mapping**

- Which fields are full-text? Which are strictly exact/filter?
- Are analyzers suited to language, diacritics, and synonyms?
- Are there `keyword` subfields for sorting/exact match/aggregations?
- Is there a dedicated typeahead field when autocomplete is required?

**Query and Relevance**

- Did you pick `best_fields`, `most_fields`, or `cross_fields` based on data relationships?
- Do field boosts reflect actual business priority?
- Are phrase and exact matches boosting signals or standalone search paths?
- Are non-scored filters separated into `bool.filter`?
- Is `minimum_should_match` sensible for both short and long queries?

**Performance and Operations**

- Are size, fields, highlighting, and fuzzy expansions bounded?
- Have you benchmarked representative queries and relevance sets?
- Are explain/profile used during diagnostics and disabled on normal traffic?
- Is deep pagination handled via PIT + `search_after`?
- Are tenant filters / authorization enforced on the server?

## 18. Practice Exercises and Self-Check Questions

### Exercise 1 — Designing Catalog Search

Using index `products-multifield-search-lab`:

1. Write a query for `logitech ban phim khong day` across name, description, and brand.
2. Prioritize name over description.
3. Return only active products in category `keyboard` priced under 2,000,000.
4. Boost exact SKU matches if the query equals a SKU.
5. Add phrase boosting and highlight name/description.

Explain why each clause belongs in `must`, `should`, or `filter`.

### Exercise 2 — Designing Article Search

Write a query across `title`, `summary`, and `body` with weights 5:3:1. Return only published articles, boosting phrases in `title` and exact `tags`. Evaluate results on at least five representative queries.

### Exercise 3 — Comparing `multi_match` Types

Against the same document set and queries:

- Run `best_fields`.
- Run `most_fields` across subfields with different analyzers.
- Run `cross_fields` across fields representing parts of the same entity.

Record the top 10 hits, scores, and explain ranking shifts.

### Exercise 4 — Typeahead and Fuzziness

Test `bool_prefix` on `name_suggest` with incomplete queries. Compare with fuzzy queries for typos. Measure p95 latency and false-positive counts.

### Questions

1. When should `best_fields` be chosen over `most_fields`?
2. Why does `cross_fields` fit fields representing parts of the same content?
3. Does field boost multiply the final score strictly by the boost factor?
4. Why should active/category conditions be placed inside `filter`?
5. Are `should` clauses required to match by default when a `bool` query already has `must`?
6. When must an exact SKU match be an independent branch rather than just a boost?
7. How does `search_as_you_type` differ from fuzzy matching?
8. Does highlighting alter scores or the matched hit set?
9. Why are `_explain` and a relevance evaluation query suite necessary?
10. When does sorting by popularity/price override relevance priority?

## 19. Official References

- [Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): `best_fields`, `most_fields`, `cross_fields`, phrase, and bool prefix types.
- [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): full-text query, analyzer, operator, and `minimum_should_match`.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query): must, should, filter, and `must_not`.
- [Search as you type field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): mapping and queries for typeahead.
- [Highlighting](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/highlighting): displaying matched text snippets.
- [Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain): analyzing a document's score.
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): investigating query execution cost.
- [Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query): combining text score with business signals.

**Key takeaway:** Multi-field search is more than tossing extra field names into `multi_match`. Pick the right field types and analyzers, decide which fields matter most, choose `best_fields`/`most_fields`/`cross_fields` according to data relationships, and combine full-text with exact queries and filters using `bool`. Evaluate relevance on real queries, apply phrases/boosts intentionally, and track overhead when adding fuzziness, typeahead, or extra subfields. A well-crafted design surfaces relevant products or articles at the right rank while keeping queries understandable, tunable, and maintainable.
