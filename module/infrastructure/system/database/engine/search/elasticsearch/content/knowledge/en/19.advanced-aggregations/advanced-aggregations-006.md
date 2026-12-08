# Significant Terms and Detecting Notable Values in Elasticsearch

## 1. Objectives and context

This lesson belongs to the **Advanced Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Elasticsearch indexes documents for full-text search, data analytics, and powering Java/Spring applications. When building reports, a common question is: *which values appear notably more often in a subset of documents compared to the entire dataset?*

Examples:

- Among audio products, which tags are more characteristic compared to the entire catalog?
- Among low-rated customer feedback, which topics appear unusually often compared to all feedback?
- In orders from a campaign, which product labels stand out compared to normal baseline data?
- In a group of error events, which error codes or types are more concentrated than in normal traffic?

A **terms aggregation** returns terms with high document counts. **Significant Terms** goes further: it compares term frequency in the **foreground set** (the document group of interest) with frequency in the **background set** (the reference corpus), then ranks terms with high statistical significance.

After this lesson, you will be able to:

1. Explain the foreground set, background set, and the meaning of significance.
2. Distinguish `significant_terms` from `terms` aggregation.
3. Choose fields with suitable mappings and design queries defining the foreground.
4. Use `background_filter` to select the right reference corpus for the context.
5. Understand the role of heuristics such as JLH, chi-square, and mutual information.
6. Tune `size`, `shard_size`, `min_doc_count`, and `shard_min_doc_count`.
7. Read `doc_count`, `bg_count`, and `score`, and interpret results responsibly.
8. Use sub-aggregations to further analyze notable terms.
9. Distinguish `significant_terms` from `significant_text`.
10. Integrate the aggregation into Java/Spring, optimize performance, and protect data.

> **Principle:** Significant Terms finds terms that are unusually representative of the foreground set compared to the background. A frequent term is not necessarily significant; and a significant term does not prove causation or statistical significance in the sense of a p-value.

## 2. From frequency to significance

Suppose a catalog has 100,000 products, of which 8,000 are in the `audio` category. The tag **bluetooth** appears in 5,000 audio products, but also appears in 40,000 products across the entire catalog. The tag **noise_cancelling** appears in 2,500 audio products and only 3,000 products across the entire catalog.

Looking purely at counts within `audio`, `bluetooth` has more documents. However, `noise_cancelling` is much more characteristic of the `audio` group because it is heavily concentrated in the foreground relative to the background.

### 2.1. Foreground set

The foreground set is the group of documents being analyzed. For aggregations on the Search API, it is usually defined by the top-level query.

Example:

~~~http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  }
}
~~~

In this example, the foreground consists of documents matching `category=audio` and `status=active`. The aggregation finds notable tags within that group.

### 2.2. Background set

The background set is the reference corpus for comparison. By default, it is all documents in the index evaluated by the aggregation. You can narrow this set using `background_filter`.

The background should represent the context you want to compare against. For example:

- Comparing audio products against the entire catalog: background is the whole catalog.
- Comparing active audio products against all active products: background should filter `status=active`.
- Comparing low-rated feedback within one tenant against all feedback of that tenant: background should be scoped to the same tenant.
- Comparing errors of one app version against traffic in the same environment: background should be scoped to the same environment.

Foreground and background should have a sensible relationship. Typically, the foreground is a subset of the background. If the foreground contains documents outside the background, the comparison ratios can be difficult to interpret.

### 2.3. Visualizing the two sets

~~~mermaid
flowchart TD
    ALL["Background set: all active products"] --> SUB["Foreground set: active audio products"]
    SUB --> TERMS["Count tags in foreground"]
    ALL --> BASE["Count tags in background"]
    TERMS --> COMPARE["Compare ratios and heuristic"]
    BASE --> COMPARE
    COMPARE --> RESULT["Notable tags"]
~~~

The background is not always "every document in the cluster." It is the reference corpus for the analysis and must be chosen according to the business question.

## 3. How does Significant Terms differ from Terms?

Both aggregations create buckets by term, but they answer two different questions.

| Criterion | `terms` | `significant_terms` |
|---|---|---|
| Question | Which terms appear most often? | Which terms stand out more in the foreground relative to the background? |
| Ranking basis | Count or specified metric | Significance heuristic |
| Reference set | No separate background corpus needed | Compares foreground with background |
| Output | Buckets and `doc_count` | Buckets, `doc_count`, `bg_count`, `score` |
| Use case | Top categories, top brands, top tags | Group characteristics, unusual topics |
| Interpretation | Popularity | Relative significance |

Example `terms` aggregation:

~~~http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "top_tags": {
      "terms": {
        "field": "tags",
        "size": 10,
        "order": {
          "_count": "desc"
        }
      }
    }
  }
}
~~~

This query finds the 10 tags with the most documents in `audio`. A tag popular across the entire catalog can still top the list.

Switching to `significant_terms`:

~~~http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  }
}
~~~

The aggregation weighs popularity in the foreground against the background. A tag with a smaller absolute count can rank higher if it is particularly concentrated in the `audio` group.

### 3.1. Not replacements for each other

Use `terms` when you need the most popular top values. Use `significant_terms` when the question is "what characterizes this group compared to the general baseline?". In a real dashboard, you can display both: top tags for popularity and significant tags for distinctiveness.

## 4. Field mapping and input data

`significant_terms` requires a field whose term values Elasticsearch can group. For tags, categories, brands, or classification codes, `keyword` is typically the right choice.

Example mapping:

~~~http
PUT /catalog-significance-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "rating": { "type": "half_float" },
      "price_minor": { "type": "long" },
      "tenant_id": { "type": "keyword" }
    }
  }
}
~~~

### 4.1. Why do tags use keyword?

A product can have multiple tags:

~~~json
{
  "product_id": "A001",
  "category": "audio",
  "tags": ["bluetooth", "noise_cancelling", "wireless"]
}
~~~

A `keyword` field preserves each value as an exact term. This fits grouping by tags, categories, and codes.

If the field is `text`, an analyzer splits the content into tokens. When you want to analyze tokens from natural-language descriptions, consider `significant_text` (Section 12) rather than treating an entire description sentence as a single keyword value.

### 4.2. Multi-valued fields

A document can contain multiple values in the same `tags` field. Bucket `doc_count` represents the number of documents containing that term, not the total number of times the string is repeated in `_source`.

If a document contains the same tag repeated multiple times in an array, normalize the data at ingestion time to avoid misinterpreting counts and reduce redundant data.

### 4.3. Unsuitable fields

Do not casually enable `fielddata` on a `text` field just to run aggregations. Fielddata can consume large amounts of heap. For tags, create a `keyword` multi-field when you need both full-text search and exact grouping:

~~~json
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
~~~

Then use `name.keyword` if the goal is analyzing exact name values. For words in descriptive text, `significant_text` is the dedicated aggregation.

## 5. Lab: catalog and notable tags

We create a small dataset to understand query construction. The lab dataset only illustrates structure; a small count is not sufficient to evaluate heuristic quality as on production data.

### 5.1. Create the index

~~~http
PUT /catalog-significance-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "rating": { "type": "half_float" },
      "price_minor": { "type": "long" }
    }
  }
}
~~~

### 5.2. Index sample products

~~~http
POST /catalog-significance-lab/_bulk?refresh=wait_for
{"index":{"_id":"A001"}}
{"product_id":"A001","name":"Tai nghe chống ồn không dây","category":"audio","status":"active","brand":"Acme","tags":["bluetooth","noise_cancelling","wireless"],"rating":4.8,"price_minor":1590000}
{"index":{"_id":"A002"}}
{"product_id":"A002","name":"Tai nghe Bluetooth thể thao","category":"audio","status":"active","brand":"RunSound","tags":["bluetooth","waterproof","wireless","sport"],"rating":4.4,"price_minor":1190000}
{"index":{"_id":"A003"}}
{"product_id":"A003","name":"Tai nghe chụp tai studio","category":"audio","status":"active","brand":"StudioX","tags":["wired","studio","noise_cancelling"],"rating":4.6,"price_minor":2490000}
{"index":{"_id":"A004"}}
{"product_id":"A004","name":"Loa Bluetooth mini","category":"audio","status":"active","brand":"Acme","tags":["bluetooth","portable","wireless"],"rating":4.3,"price_minor":790000}
{"index":{"_id":"A005"}}
{"product_id":"A005","name":"Micro USB thu âm","category":"audio","status":"active","brand":"StudioX","tags":["usb","studio","recording"],"rating":4.5,"price_minor":990000}
{"index":{"_id":"C001"}}
{"product_id":"C001","name":"Bàn phím cơ","category":"computer","status":"active","brand":"KeyPro","tags":["mechanical","gaming","usb"],"rating":4.7,"price_minor":1290000}
{"index":{"_id":"C002"}}
{"product_id":"C002","name":"Chuột không dây Bluetooth","category":"computer","status":"active","brand":"Acme","tags":["bluetooth","wireless","office"],"rating":4.2,"price_minor":590000}
{"index":{"_id":"C003"}}
{"product_id":"C003","name":"Màn hình gaming","category":"computer","status":"active","brand":"ViewMax","tags":["gaming","display","high_refresh"],"rating":4.6,"price_minor":4290000}
{"index":{"_id":"H001"}}
{"product_id":"H001","name":"Camera an ninh Wi-Fi","category":"home","status":"active","brand":"SafeHome","tags":["wifi","security","wireless"],"rating":4.1,"price_minor":1890000}
{"index":{"_id":"H002"}}
{"product_id":"H002","name":"Ổ cắm thông minh","category":"home","status":"active","brand":"SafeHome","tags":["wifi","smart_home","energy"],"rating":4.0,"price_minor":390000}
{"index":{"_id":"X001"}}
{"product_id":"X001","name":"Tai nghe cũ","category":"audio","status":"inactive","brand":"OldBrand","tags":["bluetooth","noise_cancelling"],"rating":3.2,"price_minor":490000}
~~~

Bulk requests use NDJSON: each action line is followed by a source line. In production, never combine multiple JSON lines into a single object; maintain proper newline-delimited formatting and check `errors` along with every item in the response.

### 5.3. Active audio foreground

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "min_doc_count": 2
      }
    }
  }
}
~~~

The foreground consists of active `audio` products. The default background is the index corpus. In this small dataset, tags such as `noise_cancelling`, `studio`, and `sport` may be identified as more characteristic than tags very common across the entire catalog. Exact results depend on counts, heuristics, and shards; do not hard-code assumed rankings.

### 5.4. Restricting the background with background_filter

Suppose we only want to compare active products. The foreground query remains active audio products, while the background filter excludes inactive products from the reference set:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "min_doc_count": 2,
        "background_filter": {
          "term": {
            "status": "active"
          }
        }
      }
    }
  }
}
~~~

`background_filter` changes the reference corpus for the comparison. It is not an extra filter for hits and does not replace the foreground query. If the foreground includes documents that do not satisfy the background filter, the results can be hard to interpret; keep shared conditions aligned between the query and the background.

### 5.5. Comparing two corpora

Run the same query twice:

1. Without `background_filter`: active audio foreground versus the entire index.
2. With `background_filter` `status=active`: active audio foreground versus all active products.

A term's score can change because the background baseline ratio changed. This does not mean the term data in the foreground changed; only the reference corpus is different.

## 6. Reading the Significant Terms response

Response buckets typically include these fields:

- `key`: the analyzed term.
- `doc_count`: number of foreground documents containing the term.
- `bg_count`: number of background documents containing the term.
- `score`: significance score according to the selected heuristic.

Illustrative abbreviated response:

~~~json
{
  "aggregations": {
    "notable_tags": {
      "doc_count": 5,
      "buckets": [
        {
          "key": "noise_cancelling",
          "doc_count": 2,
          "bg_count": 3,
          "score": 0.42
        },
        {
          "key": "studio",
          "doc_count": 2,
          "bg_count": 2,
          "score": 0.31
        }
      ]
    }
  }
}
~~~

The score figures above are illustrative data to explain the response shape, not computed lab results or ranking guarantees. Call the API on a cluster to obtain real numbers.

### 6.1. doc_count and bg_count

`doc_count` is the number of documents in the foreground containing the term. `bg_count` is the number of documents in the background containing the term. Read both values alongside the foreground and background sizes to understand concentration.

For example, suppose the foreground has 1,000 documents and the background has 10,000 documents:

- Term A appears in 500 foreground documents and 5,000 background documents: rates are 50% and 50%, respectively.
- Term B appears in 200 foreground documents and 250 background documents: rates are 20% and 2.5%, respectively.

Term A is more common by absolute foreground count, but Term B is much more concentrated in the foreground relative to the background. That is why you must consider rates across both corpora rather than comparing `doc_count` and `bg_count` in isolation.

### 6.2. score is not a probability

A significance score:

- Is not the probability that a term "belongs to" a group.
- Is not a default p-value.
- Is not a confidence interval.
- Is not the probability that one event causes another.
- Cannot be arbitrarily compared across different heuristics or corpora of different scales.

Use `score` to rank candidate terms within the same context and heuristic. If rigorous statistical hypothesis testing is needed, design a dedicated statistical pipeline outside aggregations and apply appropriate multiple-testing correction.

## 7. Heuristics: how Elasticsearch evaluates significance

`significant_terms` uses a significance heuristic to compare foreground frequency with background frequency. Different heuristics can produce different rankings because they emphasize different statistical properties.

### 7.1. JLH heuristic

JLH is the common default heuristic for `significant_terms`. It favors terms whose occurrence rate increases sharply in the foreground compared to the background, while also factoring in the term's prevalence in the foreground.

Intuitively:

- A term that is frequent in the foreground but also very common in the background may not be significant.
- A term rare in both corpora with only a single foreground hit typically lacks practical evidence.
- A term with a clear concentration spike in the foreground and enough supporting documents will rank high.

Do not interpret a JLH score as a percentage growth or probability. It is a heuristic score for ranking terms.

### 7.2. Chi-square

Chi-square evaluates how much the observed distribution differs from the expected distribution under an independence assumption. It can be useful when measuring association between term occurrence and foreground/background membership.

Illustrative configuration:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "heuristic": {
          "chi_square": {
            "include_negatives": false
          }
        }
      }
    }
  }
}
~~~

`include_negatives` controls whether negative associations are considered where supported by the heuristic. When aiming to find characteristic terms appearing more often in the foreground, you usually only care about positive associations. Check your Elasticsearch version and heuristic schema before using specific parameters.

Chi-square is sensitive to sample size. A small difference can be statistically significant in a very large dataset without having practical business value.

### 7.3. Mutual information

Mutual information measures how much information the occurrence of a term provides about whether a document belongs to the foreground or background. It is useful for examining which terms are tied to group membership.

Example:

~~~json
{
  "heuristic": {
    "mutual_information": {
      "include_negatives": false
    }
  }
}
~~~

Do not confuse mutual information with "the most important term" for every goal. Results still depend on corpus, sample size, filtering, and positive/negative association choices.

### 7.4. Other heuristics

Elasticsearch may provide additional heuristics such as `gnd`, `percentage`, and `script_heuristic` depending on version. They rely on different formulas and assumptions. If using a heuristic other than JLH:

1. Consult the documentation for your exact Elasticsearch version.
2. Run with the same foreground/background and `min_doc_count`.
3. Compare top terms and stability across samples.
4. Evaluate with domain experts or labeled validation sets.
5. Do not transfer score thresholds from one heuristic to another.

### 7.5. Choosing a heuristic by question

| Goal | Approach |
|---|---|
| Find notable terms using default behavior | Start with JLH |
| Analyze association via contingency tables | Try chi-square |
| Measure information about group membership | Try mutual information |
| Need a specialized custom formula | Use `script_heuristic` only with justification and performance checks |

There is no single best heuristic for all data. Treat the heuristic as a statistical modeling choice to be evaluated, not a decorative parameter.

## 8. Tuning size, shard_size, and count thresholds

`significant_terms` is a distributed aggregation. Each shard finds local candidate terms, sends candidates to the coordinating node, and the coordinator merges them and selects the final buckets.

### 8.1. size

`size` is the maximum number of final buckets returned. For example, `size: 10` requests the top 10 most significant terms according to the heuristic.

Do not set `size` excessively large if the dashboard only displays the top 10 or top 20. More buckets increase response size, memory, and merging work.

### 8.2. shard_size

`shard_size` controls how many candidate terms each shard sends to the coordinator. It is usually set larger than `size` to reduce the risk of important terms being pruned during the shard-local phase.

~~~http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "shard_size": 100
      }
    }
  }
}
~~~

Increasing `shard_size` can improve candidate recall, at the cost of more intermediate data and coordinator memory. There is no universal optimal value; measure based on shard count, cardinality, and term distribution.

### 8.3. min_doc_count

`min_doc_count` is the minimum number of foreground documents required for a bucket to be considered/returned. It helps filter out overly rare terms or noise.

Example:

~~~json
{
  "significant_terms": {
    "field": "tags",
    "min_doc_count": 5,
    "size": 20
  }
}
~~~

Setting the threshold too high can miss characteristic terms in small groups. Setting it too low can let results be dominated by terms appearing only a couple of times.

### 8.4. shard_min_doc_count

`shard_min_doc_count` sets the candidate threshold at the shard level. If set too high, a term that is rare on each individual shard can be dropped before the coordinator sums counts, even if its cluster-wide count is substantial.

With unevenly distributed data, start conservatively and only increase it after observing cardinality, shard distribution, and result quality. Do not confuse this parameter with `min_doc_count`, which applies to merged results.

### 8.5. Tuning workflow

1. Choose a meaningful foreground and background.
2. Start with a small `size` matching UI requirements.
3. Set `min_doc_count` high enough to drop noise without dropping important rare terms.
4. Benchmark with progressively larger `shard_size`.
5. Check whether terms are lost due to shard-local pruning.
6. Measure latency, heap, response size, and top-term stability.
7. Record the configuration alongside the Elasticsearch version and evaluation corpus.

## 9. background_filter: choosing the right reference corpus

One of the most common analytical mistakes is using an inappropriate background.

Suppose you analyze negative feedback in `tenant-a`. If the foreground contains only feedback from tenant A, while the background includes all tenants, results may reflect differences between tenants rather than topics specific to negative feedback.

Design:

~~~http
GET /customer-feedback/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "range": { "rating": { "lte": 2 } } }
      ]
    }
  },
  "aggs": {
    "notable_topics": {
      "significant_terms": {
        "field": "topics",
        "size": 15,
        "background_filter": {
          "term": {
            "tenant_id": "tenant-a"
          }
        }
      }
    }
  }
}
~~~

The foreground is low-rated feedback for tenant A. The background is all documents for tenant A. Thus we ask: "Which topics stand out in low-rated feedback compared to all feedback of tenant A?"

### 9.1. Background filter does not replace query filter

- Query filter defines the foreground and also restricts hits.
- `background_filter` defines the reference corpus for the significance calculation.
- `post_filter` only filters hits after aggregations have run.

The three mechanisms have different purposes. Never use `background_filter` to restrict data returned in hits or to enforce authorization.

### 9.2. Corpus selection can change conclusions

A tag that is notable relative to the entire catalog may no longer be notable relative to active products alone. Both results can be valid because they answer two different questions.

In dashboards, explicitly label the corpus: "notable vs. entire catalog", "notable vs. active products", or "notable vs. same-tenant feedback". Never show scores without explaining the reference set.

## 10. Nested sub-aggregations: deeper analysis of notable terms

You can place sub-aggregations under `significant_terms` buckets to further analyze the documents containing each term.

For example, find notable tags in `audio`, then compute average price and brand distribution:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "min_doc_count": 2
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_minor"
          }
        },
        "average_rating": {
          "avg": {
            "field": "rating"
          }
        },
        "brands": {
          "terms": {
            "field": "brand",
            "size": 5
          }
        }
      }
    }
  }
}
~~~

Each significant term creates a bucket containing documents with that term. Sub-aggregations compute metrics and top brands over that document subset.

Note: these sub-aggregations describe documents inside the bucket; they do not automatically compute a second-level significance. `average_price` also does not imply the term causes that price level. It is a correlational description of the document subset.

### 10.1. Nested documents and nested fields

Do not assume `significant_terms` can run directly on every field inside a nested document. Support depends on the aggregation type and Elasticsearch version; check compatibility before designing the query. If you need to analyze topics of individual reviews, a more controllable option is indexing each review as an independent document with `product_id`/`tenant_id` as linking fields. Then foreground/background are cleanly defined at the review level, and `significant_terms` can analyze the review's keyword field.

Regular object arrays also do not automatically have nested semantics. Only declare `nested` mapping when element-level correlation must be preserved. If your current model uses `nested`, consider transforming or denormalizing analytics data into a separate index instead of automatically nesting `significant_terms` inside a `nested` aggregation.

## 11. Include, exclude, and controlling candidate terms

You can restrict considered terms using `include` or `exclude` depending on version and field type support.

Example considering only a predefined set of tags:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "include": [
          "noise_cancelling",
          "wireless",
          "studio",
          "sport",
          "bluetooth"
        ],
        "size": 10
      }
    }
  }
}
~~~

`include`/`exclude` restrict aggregation candidate terms. They are not authorization and do not replace document-level filters. If tenant isolation is required, filter documents in the query/backend and ensure a safe background corpus.

Regex `include`/`exclude` can be used in appropriate cases, though broad regexes on high-cardinality fields can raise costs. Add them only after benchmarking.

## 12. significant_terms and significant_text

Two related aggregations designed for different data types:

| Criterion | `significant_terms` | `significant_text` |
|---|---|---|
| Field | Groupable term/value field, typically `keyword` | Tokenized `text` field |
| Purpose | Tags, categories, codes, labels | Notable words/topics in free-form text |
| Tokenization | Uses indexed terms | Analyzes text into tokens |
| Duplicate text | Does not handle repeated content the same way as `significant_text` | Offers `filter_duplicate_text` in supported versions |
| Cost | Typically suited to controlled-cardinality fields | Can consume more CPU/memory due to text processing |

Example `significant_text`:

~~~http
GET /customer-feedback/_search
{
  "size": 0,
  "query": {
    "range": {
      "rating": {
        "lte": 2
      }
    }
  },
  "aggs": {
    "notable_words": {
      "significant_text": {
        "field": "comment",
        "size": 20,
        "filter_duplicate_text": true
      }
    }
  }
}
~~~

`significant_text` is helpful when looking for notable words in low-rated feedback compared to other feedback. Because it processes text content, its cost can be high. Limit the foreground, choose fields carefully, and evaluate memory/latency.

### 12.1. Duplicate text and boilerplate templates

If thousands of documents contain the same boilerplate phrase such as "Thank you for your purchase", words from the template can dominate statistics. `filter_duplicate_text` helps reduce the impact of duplicate content in `significant_text` according to version semantics.

It does not replace data normalization. If template text can be separated from user-written content, it is better to store it in a separate field and analyze only the meaningful text field.

## 13. post_filter, query scope, and aggregation scope

Aggregations process documents matching the top-level query. `post_filter` only filters hits after aggregations have been computed.

Suppose you want notable tags across all active products, while hits only show the `audio` category:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 10,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  },
  "post_filter": {
    "term": {
      "category": "audio"
    }
  }
}
~~~

Here `significant_terms` is computed over active products across all categories. Only hits are filtered to `audio`.

If the goal is finding notable tags within `audio`, place `category` in the `query`. If you want the aggregation to compare `audio` against the entire active catalog, put active `audio` in the foreground query and set the background to the active catalog via `background_filter` or an appropriate default.

Never use `post_filter` or `background_filter` as security boundaries. Authorization must be enforced server-side for foreground documents, the background corpus, and any data aggregations might expose.

## 14. Interpreting results: significance is not causal inference

`significant_terms` can uncover associations between a term and a document set. It does not prove the term causes the set's characteristics.

Examples:

- The tag `noise_cancelling` standing out in `audio` does not prove that tag makes products sell well.
- The phrase "payment error" standing out in tickets does not prove a specific release caused the error.
- The topic "slow delivery" standing out in low-rated reviews does not prove all orders are delivered slowly.

Consider:

1. **Sample size:** does the foreground have enough documents?
2. **Base rate:** how common is the term in the background?
3. **Selection bias:** did the foreground query accidentally select a special subset?
4. **Confounders:** do category, tenant, region, time, or campaigns influence the result?
5. **Duplicate data:** is repeated content artificially inflating a term's significance?
6. **Multiple comparisons:** testing too many terms/segments can yield notable terms by chance.
7. **Stability:** does the term remain notable when varying time windows or samples?

Use `significant_terms` for hypothesis generation and data exploration. Validate with additional analysis, dashboards, cohorts, or experiments when causal conclusions are needed.

## 15. Performance and operations

### 15.1. Bounding the foreground

An overly broad foreground makes comparisons less meaningful and can be expensive. Filter by category, status, tenant, time range, or event type to match the question.

Do not filter so tightly that the sample drops to just a few documents. A tiny group can produce unstable notable terms.

### 15.2. Field selection and cardinality

- Use `keyword` for standardized tags, categories, and brands.
- Avoid very high-cardinality fields without a clear purpose.
- Use `significant_text` when tokenized text analysis is truly needed.
- Use `include`/`exclude` to constrain the term domain when a business list exists.
- Avoid enabling `fielddata` on `text` just to run aggregations.

### 15.3. Distributed execution and shard size

Each shard generates local candidates. If a term is spread thinly and does not top any individual shard, too small a `shard_size` can keep it from reaching the coordinator.

Tuning `shard_size` balances candidate term recall against intermediate data transfer. A high `shard_min_doc_count` can drop rare terms on each shard. Benchmark on data distributed similarly to production.

### 15.4. Caching and requests

Do not assume `significant_terms` is always cached. Caching depends on queries, segments, request structure, and Elasticsearch cache mechanisms. Queries with changing background corpora, moving time windows, or varying filters can exhibit different caching behavior.

Monitor:

- Search latency P50/P95/P99.
- CPU, heap, GC, and search thread pools.
- Number of shards involved.
- Field cardinality and candidate term counts.
- `size`, `shard_size`, `min_doc_count`.
- Foreground and background document counts.
- Timeouts, shard failures, and response sizes.

Use the Profile API sparingly to investigate queries; profiling incurs overhead and does not replace end-to-end benchmarks.

### 15.5. Limiting bucket counts

Keep `size` aligned with UI needs. Multi-level sub-aggregations multiply bucket counts and memory usage. If you need to paginate through a large number of terms, evaluate `composite` aggregation or an offline analytics pipeline instead of returning tens of thousands of significant buckets in one request.

## 16. Security and multi-tenancy

Significant terms can reveal the content or trends of a document group even without returning `_source`. For example, a very rare foreground term can expose an internal campaign, product, or incident.

For multi-tenant systems:

- The backend retrieves the tenant from an authenticated security context.
- The foreground query always restricts to the right tenant.
- The background corpus must also be restricted to the same tenant when comparing within a tenant.
- Never allow clients to pass arbitrary `background_filter` clauses to broaden the corpus.
- Enforce permissions on aggregation endpoints just like search endpoints.
- Consider a minimum sample threshold before surfacing rare terms.
- Do not log sensitive contents or queries containing personal data.

An aggregation that returns no specific documents can still leak information through counts or rare terms. Assess inference risk based on data sensitivity and access controls.

## 17. Java and Spring Boot

### 17.1. Sending aggregations with Java HttpClient and Jackson

Example using Jackson to serialize Query DSL, avoiding manual JSON string concatenation:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

public class SignificantTermsClient {
    private final HttpClient httpClient = HttpClient.newHttpClient();
    private final ObjectMapper mapper = new ObjectMapper();
    private final String baseUrl;
    private final String apiKey;

    public SignificantTermsClient(String baseUrl, String apiKey) {
        this.baseUrl = baseUrl;
        this.apiKey = apiKey;
    }

    public String findNotableAudioTags() throws Exception {
        Map<String, Object> body = Map.of(
            "size", 0,
            "query", Map.of(
                "bool", Map.of(
                    "filter", List.of(
                        Map.of("term", Map.of("category", "audio")),
                        Map.of("term", Map.of("status", "active"))
                    )
                )
            ),
            "aggs", Map.of(
                "notable_tags", Map.of(
                    "significant_terms", Map.of(
                        "field", "tags",
                        "size", 10,
                        "min_doc_count", 2,
                        "background_filter",
                            Map.of("term", Map.of("status", "active"))
                    )
                )
            )
        );

        String json = mapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                baseUrl + "/catalog-significance-lab/_search"
            ))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Significant terms request failed: HTTP "
                    + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

In production, add TLS, timeouts, credentials from a secret manager, query limits, timeout/shard-failure handling, and metrics. Tenant filters must be constructed from the server-side security context, not taken directly from a user request body.

### 17.2. Reading buckets with Jackson

~~~java
JsonNode root = mapper.readTree(responseBody);
JsonNode buckets = root
    .path("aggregations")
    .path("notable_tags")
    .path("buckets");

for (JsonNode bucket : buckets) {
    String term = bucket.path("key").asText();
    long foregroundCount = bucket.path("doc_count").asLong();
    long backgroundCount = bucket.path("bg_count").asLong();
    double significance = bucket.path("score").asDouble();

    // Map into a DTO for dashboards or downstream analysis.
}
~~~

Do not name the DTO field `probability` for the score. Use a name like `significanceScore` so readers do not mistake it for a probability.

### 17.3. Spring Data Elasticsearch

Spring Data Elasticsearch supports native aggregations via `NativeQuery` and `ElasticsearchOperations`. Illustrative builder structure:

~~~java
NativeQuery query = NativeQuery.builder()
    .withMaxResults(0)
    .withQuery(q -> q
        .bool(b -> b
            .filter(f -> f
                .term(t -> t
                    .field("category")
                    .value(co.elastic.clients.elasticsearch._types.FieldValue.of("audio"))
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("status")
                    .value(co.elastic.clients.elasticsearch._types.FieldValue.of("active"))
                )
            )
        )
    )
    .withAggregation(
        "notable_tags",
        Aggregation.of(a -> a
            .significantTerms(st -> st
                .field("tags")
                .size(10)
                .minDocCount(2)
            )
        )
    )
    .build();

SearchHits<ProductDocument> result =
    operations.search(query, ProductDocument.class);
~~~

Builder names and how aggregation responses are accessed depend on the Spring Data Elasticsearch and Elasticsearch Java API Client versions. Check your actual dependencies; if the DSL needs `background_filter` or advanced heuristics that the builder does not expose cleanly, use raw JSON or the corresponding Java API Client version.

## 18. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `terms` when looking for relatively notable terms | Only surfaces high-count terms | Use `significant_terms` |
| Not understanding foreground/background | Misinterpreting scores against the wrong corpus | Explicitly define both document sets |
| Mismatched background context | Results reflect tenant/status differences instead of the target group | Apply an appropriate `background_filter` |
| Foreground not a subset of background | Hard-to-interpret comparisons | Align shared conditions |
| Treating `doc_count` as string occurrence count | Miscounts multi-valued documents | Interpret count per document |
| Treating `score` as a probability or p-value | Invalid statistical conclusions | Call it a significance score |
| Looking only at `score` and ignoring sample size | Rare terms get inflated | Use `min_doc_count` and assess stability |
| Setting `min_doc_count` too high | Loses characteristic low-frequency terms | Tune relative to foreground size |
| Setting `shard_min_doc_count` too high | Candidates pruned at the shard level | Set conservatively and check shard distribution |
| `shard_size` too small | Misses important candidates | Increase carefully and benchmark |
| Using a `text` field directly for tag aggregation | Inappropriate tokenization/fielddata | Use `keyword` or `significant_text` |
| Enabling `fielddata` casually | High heap consumption | Use a `keyword` multi-field |
| Running `significant_text` on an overly large corpus | High CPU/memory spike | Bound foreground and control duplicates |
| Misunderstanding `background_filter` | Changes reference corpus unintentionally | Document the comparison scope |
| Using `post_filter` to filter aggregations | Aggregations still run on the broader set | Put conditions in `query` |
| Using aggregations instead of authorization | Can leak terms/counts from other tenants | Enforce backend permissions on both foreground and background |
| Inferring causality from a significant term | Unfounded business decisions | Verify with separate analysis or experiments |

## 19. Practice exercises

### Exercise 1 — terms and significant_terms

On a catalog with at least 10,000 products, run both aggregations with foreground `category=audio`. Compare the top 10 tags by count and top 10 tags by significance. Explain why the two lists differ.

### Exercise 2 — Changing the background

Run the active audio foreground against three corpora:
- The entire index.
- Active products only.
- Products belonging to the same tenant only.

Record `term`, `doc_count`, `bg_count`, and `score`, and explain the changes.

### Exercise 3 — Heuristics

Compare default JLH, chi-square, and mutual information on the same dataset. Observe which terms stay stable and which change rank. Do not interpret scores from different heuristics on the same scale.

### Exercise 4 — Sample size and thresholds

Run foregrounds of 20, 100, 1,000, and 10,000 documents. Try `min_doc_count` values of 1, 2, 5, and 10. Identify when results stabilize and which rare terms are filtered out.

### Exercise 5 — Shard candidates

Create indices with 1, 3, and 5 primary shards with uniform and skewed data distributions. Test different `shard_size` values. Measure latency, memory, and top-term stability.

### Exercise 6 — Sub-aggregations

Find notable tags in `audio`, then compute average price, average rating, and top brands for each tag. Explain why metrics inside a bucket do not prove the tag causes the price or rating.

### Exercise 7 — Significant text

Create a feedback dataset with comment text, rating, and tenant. Use `significant_text` on comments to find notable words in low-rated feedback. Compare `filter_duplicate_text` enabled vs. disabled and measure cost.

### Exercise 8 — Multi-tenant

Design a significant terms endpoint for the current tenant. Ensure the backend builds both the foreground query and background filter from the security context; test tampering with the tenant ID in the client request and confirm no other tenant's data can be read.

### Exercise 9 — Dashboard and interpretation

Build a dashboard displaying:
- Foreground document count.
- Background document count.
- Term, `doc_count`, `bg_count`, `score`.
- Reference corpus and heuristic.
- `min_doc_count` threshold.

Write a user note explaining that significance score is neither a probability nor proof of causation.

## 20. Key takeaways

- `significant_terms` finds terms that are notable in the foreground relative to the background; it does not simply pick terms with high counts.
- The foreground is usually defined by the top-level query; the default background is the index corpus and can be narrowed using `background_filter`.
- The foreground should be a reasonable subset of the background so comparisons remain interpretable.
- `terms` returns popular top values; `significant_terms` returns terms with relative significance.
- Buckets typically contain `key`, `doc_count`, `bg_count`, and `score`.
- `score` depends on the heuristic and is not a probability, p-value, or proof of causation.
- JLH is the common default heuristic; chi-square and mutual information are alternatives to evaluate based on your question and data.
- `size` limits final buckets; `shard_size` controls shard candidates; `min_doc_count` and `shard_min_doc_count` act at different stages.
- Use `keyword` for tags/categories/codes; consider `significant_text` for tokenized text content.
- Sub-aggregations describe documents inside each bucket and do not establish causality.
- `post_filter` only filters hits after aggregations; do not use it in place of query filters or authorization.
- Scope the background to the same tenant, status, or time range when the question asks for a comparison within that context.
- Benchmark across shard counts, cardinality, sample sizes, and workloads; protect both foreground and background data in multi-tenant systems.

In Elasticsearch, Significant Terms is a tool for discovering characteristic values in a group of documents. To get useful results, ask the right question, choose the right reference corpus, control sample size, and interpret significance as an exploratory signal to be verified.
