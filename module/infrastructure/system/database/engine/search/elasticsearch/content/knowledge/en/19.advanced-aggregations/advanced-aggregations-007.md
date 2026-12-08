# Sampler and Controlling Analytics Cost on Large Datasets

When a query matches millions of documents, aggregations like `terms`, `significant_terms`, histograms, or multi-level sub-aggregations may have to process a huge dataset. Some analytical tasks do not need to scan the entire result set to find an initial signal—for instance, discovering notable keywords among the documents most relevant to a query. The **Sampler aggregation** restricts the scope of sub-aggregations to a sample of top-scoring documents per shard, thereby reducing the volume of data analyzed.

This lesson belongs to the **Advanced Aggregations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It explains how to use `sampler` and `diversified_sampler`, how to control `shard_size`, how to read `doc_count` inside a sample, the effects of relevance scoring and shard distribution, and the limitations of sampling when analyzing large datasets. The practice lab uses a catalog and articles dataset to compare full aggregations with sampled aggregations, followed by Java API Client and Spring Data Elasticsearch integration.

Keep this core point in mind from the start: **sampler takes a top-scoring sample, not a random sample representative of the whole index**. It is designed to focus analysis on the most relevant results; it is not suitable for deriving exact totals, proportions, or averages across the entire dataset.

## 1. Why are aggregations on large datasets resource-intensive?

Aggregations typically run over all documents matching the query. Cost scales with the number of documents collected, fields read, buckets created, and sub-aggregations computed.

Example search dashboard:

- A user searches for `elasticsearch`.
- The query matches 8 million articles.
- Aggregations group by `tags`, `author`, and `category`.
- Each bucket also computes `avg`, `percentiles`, and a `terms` sub-aggregation.

Even if the response only returns 20 buckets, Elasticsearch still has to collect and process a vast number of documents to build those buckets.

| Factor | Why it increases cost |
|---|---|
| Large document set | Many documents must be examined during aggregation |
| High field cardinality | Many distinct values easily create many buckets |
| Deep sub-aggregation nesting | Each bucket incurs additional computation |
| Scripted aggregations | Extra logic runs per collected document |
| Percentiles and complex metrics | Require maintaining or merging computation state |
| Many shards | Each shard collects candidates independently; coordinator must reduce |
| Large `size`/`shard_size` | Increases buckets, candidates, memory, and inter-shard transfer |

Not all aggregations have the same complexity. A `value_count` on a field with doc values is usually much lighter than a multi-level `terms` tree with scripts. Identify expensive components using the Profile API, slow logs, and benchmarks on production-like data.

### 1.1. Sampler limits the scope of sub-aggregations

Sampler is a **filtering bucket aggregation**. It picks a number of high-scoring documents from each shard and runs sub-aggregations only over those selected documents.

~~~mermaid
flowchart TD
    A["Top-level query"] --> B["Shards receive query"]
    B --> C["Compute relevance score"]
    C --> D["Each shard picks up to shard_size documents"]
    D --> E["Sampler bucket"]
    E --> F["Sub-aggregations"]
    F --> G["Buckets / metrics / significant terms"]
    G --> H["Coordinating node reduces"]
~~~

For example, instead of analyzing all 8 million matching articles, configuring `shard_size: 200` across 8 shards bounds the sample to roughly 1,600 documents before sub-aggregations run. The actual count may be lower if some shards do not have enough matching documents.

This is a per-shard limit, **not a cluster-wide limit**. With N shards and `shard_size = S`, the maximum sample size is approximately N × S.

## 2. How does the sampler aggregation work?

Basic structure:

~~~json
{
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "by_tag": {
          "terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Components:

- `sample`: application-chosen aggregation name.
- `sampler`: declares the sampling aggregation type.
- `shard_size`: number of top-scoring documents collected per shard.
- `aggs`: child aggregations executed over the sample.

If `shard_size` is omitted, the current default is 100. Check the documentation for your Elasticsearch version before relying on defaults.

### 2.1. Sampler relies on relevance scores

Sampler selects documents using the scores produced by the top-level query. Therefore, the query should express the relevance criteria you want the analysis to focus on.

Example:

~~~http
POST /articles/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "tags": {
          "terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

The `match` query produces scores based on how well content matches the search terms. Sampler prioritizes high-scoring articles, and then the `tags` aggregation analyzes tags within that group of articles.

If the top-level query only uses filter context or gives all documents the same score, scores do not distinguish relevance. Sampler still caps the document count, but the sample no longer represents "the most relevant results" as expected.

**Design the query first, choose the sampler second.** Sampler does not inherently know which documents matter to the business; it only uses the scores produced by the query.

### 2.2. Sampler is a top-score sample, not a random sample

This property governs how results must be interpreted:

| Property | Sampler |
|---|---|
| Selection method | Highest-scoring documents per shard |
| Goal | Focus analysis on the most relevant results |
| Representative of entire index? | Not guaranteed |
| Can estimate total document count? | No |
| Good for discovering related keywords? | Yes, if query score reflects relevance |
| Can compute exact overall proportions? | No |

A keyword that is common across the entire index but appears mostly in low-scoring documents may barely show up in the sample. Conversely, a rare keyword across the index that concentrates in high-scoring documents may stand out strongly in the sample.

That is the deliberate design of sampler: narrow analysis to high-relevance results rather than reproducing the distribution of the whole index.

## 3. Reading sampler results and doc_count

An aggregation response may look like:

~~~json
{
  "aggregations": {
    "sample": {
      "doc_count": 200,
      "tags": {
        "doc_count_error_upper_bound": 0,
        "sum_other_doc_count": 0,
        "buckets": [
          {
            "key": "elasticsearch",
            "doc_count": 150
          },
          {
            "key": "logstash",
            "doc_count": 50
          }
        ]
      }
    }
  }
}
~~~

Meaning:

- `sample.doc_count`: number of documents included in the sample.
- `tags.doc_count`: total documents in the `tags` aggregation scope, within the sample.
- `buckets[*].doc_count`: number of sampled documents containing the corresponding bucket value.

If `sample.doc_count = 200`, that does not mean the entire index only has 200 matching documents. It means the sub-aggregations ran over 200 sampled documents.

Do not multiply `doc_count` by a scaling factor to infer index-wide counts. Sampler does not sample randomly with fixed probability; documents are picked by relevance score.

### 3.1. Sub-aggregations only see the sample

Example:

~~~json
{
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 100
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price"
          }
        },
        "categories": {
          "terms": {
            "field": "category",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

`average_price.value` is the average price over the sampled documents that have a `price` field, not the average across all matching documents. The `categories` buckets likewise reflect only the sample.

Even seemingly straightforward metrics such as `sum`, `avg`, `min`, `max`, `value_count`, or `cardinality` do not automatically produce global statistics when nested under `sampler`.

### 3.2. Distinguishing sampled document count from bucket counts

A document can contain multiple values in an array field. Therefore, the sum of `doc_count` across `terms` buckets can exceed `sample.doc_count` if a single document appears in multiple buckets.

Example:

| Sampled document | Tags |
| --- | --- |
| D1 | elasticsearch, search |
| D2 | elasticsearch, java |
| D3 | java, spring |

`sample.doc_count = 3`, while the bucket counts are:

| Tag | doc_count |
| --- | ---: |
| elasticsearch | 2 |
| search | 1 |
| java | 2 |
| spring | 1 |

The total bucket count is 6 because a single document can contribute to multiple buckets.

## 4. Tuning shard_size to balance cost and sample quality

`shard_size` is the main parameter controlling how many documents the sampler collects on each shard.

| shard_size | Typical impact |
| ---: | --- |
| Small | Fewer documents analyzed, lower cost, higher risk of missing less common topics |
| Medium | Balances focus and diversity among relevant results |
| Large | More documents, heavier aggregation cost, sample captures broader signals |

There is no single optimal value for all indices. Test several levels on real queries and data.

### 4.1. shard_size is not the response size

These parameters operate at different scopes:

| Parameter | Scope |
|---|---|
| Search `size` | Number of hits returned in `hits.hits` |
| Sampler `shard_size` | Number of sample documents per shard passed to sub-aggregations |
| `terms.size` | Maximum number of `terms` buckets returned |
| `terms.shard_size` | Number of candidate buckets each shard sends to the coordinator |

Example:

~~~json
{
  "size": 0,
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 300
      },
      "aggs": {
        "top_tags": {
          "terms": {
            "field": "tags",
            "size": 10,
            "shard_size": 30
          }
        }
      }
    }
  }
}
~~~

Here:

- `size: 0` returns no hits to the client.
- `sampler.shard_size: 300` caps sampled documents per shard.
- `top_tags.size: 10` returns at most 10 final buckets.
- `top_tags.shard_size: 30` controls how many candidate terms each shard sends for reduction.

These two `shard_size` settings do not replace one another: one bounds sampled documents, the other bounds candidate buckets.

### 4.2. Estimating cluster-wide sample size

Suppose:

- The index has 6 primary shards searched.
- `sampler.shard_size = 250`.
- Each shard has at least 250 matching documents.

Maximum sample size is approximately:

\[
6 \times 250 = 1.500 \text{ documents}
\]

If only 4 shards have 250 matching documents and two shards have fewer, the total sample will be below 1,500. Because sampler runs per shard, the sample size is not necessarily a fixed cluster-wide number.

When shard count, routing, or document distribution changes, sample composition can also change even with `shard_size` held constant.

### 4.3. How to benchmark shard_size

A practical workflow:

1. Select a query suite representative of real traffic.
2. Run the aggregation without sampler on a smaller dataset or benchmark environment for a baseline.
3. Run sampler at `shard_size` levels such as 50, 100, 250, and 500.
4. Record `took`, CPU, heap, bucket counts, and discovery quality.
5. Assess which level is sufficient for the use case.
6. Set a default cap per endpoint and allow controlled internal tuning.

Do not compare runtime alone. A fast sample that stops detecting the signals the product relies on is not useful.

## 5. Diversified sampler: preventing one value from dominating the sample

Regular sampler picks high-scoring documents. If one author, customer, or product generates many high-scoring documents, the sample can become dominated by those few entities.

`diversified_sampler` adds a limit on how many documents are selected per value of a field or script. The goal is to increase sample diversity.

Example:

- A query searches for `elasticsearch`.
- One author has 500 relevant articles that occupy most top-scoring positions.
- With plain `sampler`, that author's articles can dominate the sample.
- With `diversified_sampler` on `author_id`, each author contributes at most a configured number of documents.

~~~json
{
  "aggs": {
    "diverse_sample": {
      "diversified_sampler": {
        "field": "author_id",
        "shard_size": 200,
        "max_docs_per_value": 2
      },
      "aggs": {
        "topics": {
          "significant_terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

`max_docs_per_value: 2` allows at most two documents per `author_id` value in each shard's sample.

If `max_docs_per_value` is omitted, the current default is 1. Check your version's documentation to confirm the default.

### 5.1. Choosing the right diversification field

The field used for diversification should represent the entity whose repetition you want to curb.

| Goal | Suitable field |
|---|---|
| Prevent one author from dominating | `author_id` |
| Prevent one product from dominating | `product_id` |
| Prevent one tenant from dominating | `tenant_id` |
| Prevent one news source from dominating | `source_id` |
| Prevent one content group from dominating | `category` |

Choosing the wrong field can make the sample unhelpful:

- A field that is nearly unique per document: diversification has little effect.
- A field with only a few values: the sample may be overly constrained to a handful of groups.
- An unstable or frequently missing field: diversification behavior becomes unpredictable.

If you need to diversify on a composite key, you can use a script to generate the combined value, but scripts add cost and must be carefully tested.

### 5.2. Diversification applies only per shard

This is a critical limitation. The deduplication logic of `diversified_sampler` applies **at the shard level**, not via a cluster-wide counter.

Suppose `author_id = A17` has documents on 4 shards and `max_docs_per_value = 1`. Each shard can contribute one document for author A17. Consequently, the final sample can still contain multiple documents from the same author once shard results are reduced.

Do not interpret `max_docs_per_value` as a cluster-wide limit. If strict global diversification is required, adjust the data design or add an appropriate post-processing step.

### 5.3. execution_hint

`execution_hint` affects how deduplication values are tracked:

| Hint | How values are stored | Notes |
|---|---|---|
| `map` | Stores field values directly | Can fit when the number of tracked values is small |
| `global_ordinals` | Stores ordinals from the Lucene index | Usually the default when available |
| `bytes_hash` | Stores hashes of field values | Risk of hash collisions, which can cause false-positive deduplication |

Each option holds up to a number of values bounded by `shard_size` in memory. Elasticsearch may ignore a hint when inapplicable; backward compatibility of hints across all versions is not guaranteed.

Only set `execution_hint` after benchmarking with real workloads. Do not choose `bytes_hash` just because it sounds lighter if deduplication accuracy matters.

## 6. Combining sampler with significant_terms

A classic use case for `sampler` is discovering meaningful terms among documents relevant to a query.

`significant_terms` finds terms that appear notably in a foreground set compared to a background set. When the foreground has millions of documents, bounding the foreground with `sampler` focuses analysis on high-scoring documents.

~~~http
POST /articles/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "javascript kibana"
    }
  },
  "aggs": {
    "relevant_sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "interesting_tags": {
          "significant_terms": {
            "field": "tags",
            "size": 10,
            "exclude": ["javascript", "kibana"]
          }
        }
      }
    }
  }
}
~~~

How to read it:

- The top-level query defines foreground documents matching `javascript kibana`.
- `sampler` picks top-scoring documents on each shard.
- `significant_terms` finds notable tags within the sample.
- Background statistics are used to compare term prevalence outside the foreground per the aggregation's semantics.

This helps discover tags associated with the most relevant articles. It does not tell you the most popular tags across the whole index.

### 6.1. Comparing with and without sampler

Without sampler:

~~~json
{
  "aggs": {
    "interesting_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  }
}
~~~

With sampler:

~~~json
{
  "aggs": {
    "relevant_sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "interesting_tags": {
          "significant_terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

The two queries can return different notable terms because the foreground sets differ. Do not treat this difference as a bug; it reflects two different analytical questions:

- Without sampler: terms notable across all matching documents.
- With sampler: terms notable among the top-scoring documents selected from each shard.

### 6.2. Background filter and comparison scope

`significant_terms` supports `background_filter` in some use cases to change the comparison background set. When combining with `sampler`, clarify:

- Which documents form the foreground after the top-level query and sampler?
- Is the background the entire index or a filtered subset?
- Which terms should be excluded because they already appear in the query?
- Are you looking for related keywords or unusually distinct keywords?

If foreground and background are poorly chosen, `significant_terms` results can be hard to interpret even when the query is valid.

## 7. Restrictions on placing sampler in the aggregation tree

Sampler needs relevance scores to select documents. Consequently, there is an important restriction:

**Do not place `sampler` or `diversified_sampler` beneath a `terms` aggregation using `collect_mode: breadth_first`.**

Under `breadth_first`, Elasticsearch may not retain scores in the way `sampler` requires. In that case, the query throws an error instead of running as intended.

Structure to avoid:

~~~json
{
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "collect_mode": "breadth_first"
      },
      "aggs": {
        "sample": {
          "sampler": {
            "shard_size": 100
          }
        }
      }
    }
  }
}
~~~

If you need `sampler`, keep it at a level compatible with query scoring and aggregation structure. Typically, place `sampler` as a top-level aggregation and put the analytical sub-aggregations beneath it.

### 7.1. Query scope vs. global scope

The `global` aggregation switches scope to all documents in the index and ignores the top-level query. Because `sampler` picks documents using query relevance scores, do not place it inside a `global` aggregation expecting the sample to still represent the top-level filtered results.

If the goal is analyzing documents most relevant to a query, place `sampler` in the aggregation tree within query scope as shown earlier. If the goal is index-wide statistics, use `global` and appropriate sub-aggregations without interpreting the result as a relevance sample. `global` can only appear at the top level; it cannot be nested inside another bucket aggregation.

### 7.2. Aggregation placement guidelines

| Structure | Recommendation |
|---|---|
| Top-level query → `sampler` → `terms` | Suitable for analyzing buckets within the top-score sample |
| Top-level query → `diversified_sampler` → `significant_terms` | Suitable when needing an entity-diversified top-score sample |
| `terms` (`breadth_first`) → `sampler` | Not supported |
| `sampler` → multiple sub-aggregations | Structurally valid, but bound bucket counts and sub-aggregation costs |
| `sampler` → exact index-wide metrics | Inappropriate, as metrics only run on the sample |

## 8. Sampler and other cost-control mechanisms

Sampler is not the only tool. Choose the mechanism that matches the required output.

| Mechanism | Goal | Result characteristics |
|---|---|---|
| Top-level query/filter | Narrow documents before aggregating | Exact over the filtered document set |
| `sampler` | Analyze top-scoring document group | Intentionally relevance-biased |
| `diversified_sampler` | Top-score sample reducing per-field repetition | Intentionally relevance-biased with shard-local dedup |
| `terms` with `shard_size` | Improve candidate bucket quality across shards | Counts may still be approximate depending on distribution |
| `composite` aggregation | Paginate buckets page by page | Suitable when needing to read all buckets |
| Pre-aggregation / Transform | Build pre-computed summaries | Good for repeated dashboards, depends on refresh schedule |
| `size: 0` | Omit hits when only aggregations are needed | Reduces hit payload, does not reduce documents scanned by aggregations |
| Limiting `size`, buckets, and sub-aggregations | Cap output and memory | Does not replace filtering the input document set |

### 8.1. Filtering before sampling

If users only need to analyze active products in one category, place the filters in the top-level query before `sampler`:

~~~json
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
        { "term": { "status": "active" } },
        { "term": { "category": "audio" } }
      ]
    }
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 150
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
  }
}
~~~

`filter` narrows the candidate set before `sampler` and does not contribute to scores. `match` produces relevance scores so `sampler` picks top-scoring documents within the filtered group.

### 8.2. When exact results are required

Do not use `sampler` for:

- Reconcilable total revenue.
- Exact order counts.
- Guaranteed inventory counts.
- Error rates used as official KPIs.
- Complete distribution across every bucket.
- Financial or compliance reporting.

For those workloads:

1. Use top-level queries to define the exact dataset.
2. Choose appropriate aggregations.
3. Bound buckets by business requirements.
4. Use `composite` aggregation if you need to scan all buckets.
5. Consider Transforms or materialized summaries for repeated dashboards.
6. Benchmark and monitor latency, heap, shards, and response size.

### 8.3. Random sampling is a different problem

`sampler` and random sampling are not synonymous:

- `sampler`: selects high-scoring documents to focus on relevance.
- Random sampling: selects documents probabilistically to obtain a random subset.

Elasticsearch includes `random_sampler` in Technical Preview in its documentation; capabilities and support policies may change. Do not confuse it with `sampler`, and do not adopt preview features for production workloads without evaluating the support status of your deployed version.

Even with random sampling, metrics remain estimates and require understanding how to scale results—especially for cardinality. With top-score `sampler`, never apply a random scaling factor to infer population totals.

## 9. Controlling costs in the aggregation layer

Sampler bounds the number of documents processed by sub-aggregations. However, the aggregation tree itself can still consume significant resources if overly wide.

### 9.1. Limiting buckets

For `terms` aggregations:

- Set `size` to the number of buckets the UI actually needs.
- Set `shard_size` deliberately when higher candidate quality is required.
- Monitor `sum_other_doc_count`.
- Read `doc_count_error_upper_bound` when supported.
- Do not raise `size` just to mask an unclear facet design.

Sampler does not automatically cap how many buckets a sub-aggregation can create. For instance, a 500-document sample where each document has thousands of distinct tags can still produce high cardinality.

### 9.2. Trimming unnecessary sub-aggregations

Before adding a metric to every bucket, ask:

- Does the UI actually display that metric?
- Is the metric needed for all buckets or only top buckets?
- Can it be computed in a separate query step?
- Can a summary be pre-stored?
- Can the number of buckets or nesting depth be reduced?

For example, `terms` by `brand` followed by `terms` by `sku` inside each brand can generate huge bucket counts. If you only need the top 10 SKUs per brand, apply explicit bounds at each level.

### 9.3. Restricting scripts and field cardinality

- Prefer fields with suitable doc values instead of recomputing via script per document.
- Use `keyword` or numeric fields for bucket keys.
- Do not run `terms` aggregations on `text` fields without a `keyword` sub-field.
- If a script is needed for a diversification key, keep it simple and benchmark it.
- Check for missing fields; documents lacking values may be excluded from buckets or deduplication differently than expected.

### 9.4. Measuring with Profile API and slow logs

The Profile API shows execution time of query and aggregation components:

~~~http
POST /articles/_search
Content-Type: application/json

{
  "size": 0,
  "profile": true,
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 200
      },
      "aggs": {
        "tags": {
          "terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Profiling has overhead, so enable it only during diagnostics. Combine with:

- Shard-level search slow logs.
- `took` and client-side elapsed time.
- CPU, heap, GC, and circuit breakers.
- Search thread pool queue/rejections.
- Shard count, sampled document count, and bucket count.

Do not rely only on `took`; an aggregation that is fast on a small dataset can spike dramatically as cardinality or shard count grows.

## 10. Lab: comparing full aggregation and sampler

This lab uses article data with `body`, `tags`, `author_id`, `category`, and `published_at`. The goal is to find tags associated with articles matching a query.

### Step 1. Create the index and mapping

~~~http
PUT /articles-sampler-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "body": { "type": "text" },
      "tags": { "type": "keyword" },
      "author_id": { "type": "keyword" },
      "category": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

### Step 2. Index sample data

~~~http
POST /articles-sampler-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"a-1"}}
{"title":"Elasticsearch aggregation guide","body":"Learn Elasticsearch aggregation and search performance","tags":["elasticsearch","aggregation","search"],"author_id":"author-1","category":"engineering","published_at":"2026-11-01"}
{"index":{"_id":"a-2"}}
{"title":"Elasticsearch query tuning","body":"Improve Elasticsearch query and aggregation latency","tags":["elasticsearch","query","performance"],"author_id":"author-1","category":"engineering","published_at":"2026-11-02"}
{"index":{"_id":"a-3"}}
{"title":"Kibana analytics","body":"Explore Kibana dashboards with Elasticsearch data","tags":["kibana","analytics","elasticsearch"],"author_id":"author-2","category":"analytics","published_at":"2026-11-03"}
{"index":{"_id":"a-4"}}
{"title":"Java service patterns","body":"Build a Java service with Spring and REST APIs","tags":["java","spring","backend"],"author_id":"author-3","category":"engineering","published_at":"2026-11-04"}
{"index":{"_id":"a-5"}}
{"title":"Search relevance","body":"Tune search relevance and Elasticsearch scoring","tags":["search","relevance","elasticsearch"],"author_id":"author-4","category":"analytics","published_at":"2026-11-05"}
{"index":{"_id":"a-6"}}
{"title":"Aggregation at scale","body":"Aggregation performance at scale with Elasticsearch","tags":["aggregation","performance","distributed"],"author_id":"author-5","category":"engineering","published_at":"2026-11-06"}
~~~

With this small dataset, `shard_size` may exceed the actual number of documents per shard. The lab demonstrates response structure and scope; to benchmark performance or see sampling drop documents, you need a larger dataset and appropriate shard counts.

### Step 3. Run significant_terms over all matching documents

~~~http
POST /articles-sampler-lab/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "tags_full": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  }
}
~~~

Record `tags_full.doc_count`, `bg_count`, each bucket, and `score`. This is the baseline across all query-matched documents.

### Step 4. Run the same query with sampler

~~~http
POST /articles-sampler-lab/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "relevant_sample": {
      "sampler": {
        "shard_size": 3
      },
      "aggs": {
        "tags_sample": {
          "significant_terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Observe:

- `relevant_sample.doc_count`: number of sampled documents.
- `tags_sample.buckets`: notable tags in the sample.
- Results may differ from `tags_full` because the foreground set changed.

With small data and default shard counts, `shard_size: 3` does not guarantee the cluster-wide sample is exactly 3; each shard can contribute up to three documents.

### Step 5. Try diversified_sampler

~~~http
POST /articles-sampler-lab/_search?size=0
Content-Type: application/json

{
  "query": {
    "match": {
      "body": "elasticsearch aggregation"
    }
  },
  "aggs": {
    "diverse_sample": {
      "diversified_sampler": {
        "field": "author_id",
        "shard_size": 10,
        "max_docs_per_value": 1
      },
      "aggs": {
        "tags": {
          "terms": {
            "field": "tags",
            "size": 10
          }
        }
      }
    }
  }
}
~~~

Verify that the sample allows at most one document per `author_id` on each shard. If the same author appears across multiple shards, the overall sample can still contain multiple documents by that author.

### Step 6. Vary shard_size

Re-run sampler with values:

- `shard_size: 1`
- `shard_size: 3`
- `shard_size: 10`

Compare `doc_count`, buckets, and `took`. On a tiny dataset, timings may look identical; when benchmarking, scale up the dataset sufficiently and record metrics on the same query.

### Step 7. Try a query without differentiating relevance

~~~http
POST /articles-sampler-lab/_search?size=0
Content-Type: application/json

{
  "query": {
    "match_all": {}
  },
  "aggs": {
    "sample": {
      "sampler": {
        "shard_size": 3
      },
      "aggs": {
        "categories": {
          "terms": {
            "field": "category"
          }
        }
      }
    }
  }
}
~~~

`match_all` assigns the same baseline score to all documents. Sampler still bounds the number of documents passed to sub-aggregations, but the sample no longer prioritizes specific content by relevance. Compare with the `match` queries from earlier steps to see the role of scoring.

### Step 8. Test the incompatible breadth_first structure

In the lab environment, try placing `sampler` under `terms` with `collect_mode: breadth_first`:

~~~json
{
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "collect_mode": "breadth_first"
      },
      "aggs": {
        "sample": {
          "sampler": {
            "shard_size": 10
          }
        }
      }
    }
  }
}
~~~

Observe the error and explain why `sampler` requires scores whereas breadth-first collection does not retain scores in the required way. Then move `sampler` up to the top-level aggregation.

## 11. Java API Client integration

With the Elasticsearch Java API Client, `sampler` is expressed in the aggregation tree just like REST. Builder skeleton:

~~~java
Aggregation tagsInSample = Aggregation.of(a -> a
    .sampler(s -> s.shardSize(200))
    .aggregations("tags", Aggregation.of(tags -> tags
        .terms(t -> t
            .field("tags")
            .size(10)
        )
    ))
);

SearchRequest request = new SearchRequest.Builder()
    .index("articles-sampler-lab")
    .size(0)
    .query(q -> q.match(m -> m
        .field("body")
        .query("elasticsearch aggregation")
    ))
    .aggregations("relevant_sample", tagsInSample)
    .build();

SearchResponse<Void> response = client.search(request, Void.class);
~~~

This is a builder skeleton for modern Java API Client versions. Imports, accessor names, and overloads may vary by dependency version; verify against the compiler and generated client API in use.

### 11.1. Diversified sampler in Java

The aggregation builder can configure `field`, `shardSize`, and `maxDocsPerValue`:

~~~java
Aggregation diverseSample = Aggregation.of(a -> a
    .diversifiedSampler(d -> d
        .field("author_id")
        .shardSize(200)
        .maxDocsPerValue(2)
    )
    .aggregations("tags", Aggregation.of(tags -> tags
        .terms(t -> t
            .field("tags")
            .size(10)
        )
    ))
);
~~~

This builder example illustrates modern Java API Client versions. Ensure `author_id` has an appropriate mapping, has values on documents to be sampled, and has cardinality suited to the diversification goal.

## 12. Spring Data Elasticsearch

Spring Data Elasticsearch can run aggregations through `NativeQuery` and `ElasticsearchOperations`. For `sampler` and `diversified_sampler`, the typical approach is constructing a native aggregation tree using the API of your Spring Data version.

Guiding example:

~~~java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.match(m -> m
        .field("body")
        .query("elasticsearch aggregation")
    ))
    .withMaxResults(0)
    .withAggregation("relevant_sample", samplerAggregation)
    .build();

SearchHits<Article> result =
    operations.search(query, Article.class);
~~~

`samplerAggregation` is an aggregation constructed with the aggregation API matching your Spring Data / Elasticsearch client version. This is an illustrative variable name, not a built-in class.

If the current abstraction cannot fully express `sampler` or `diversified_sampler`, you can use the Java API Client directly inside a repository adapter. Keep the query, mapping, and result-interpretation policy in one place so one endpoint does not treat sampled numbers as exact index-wide figures.

## 13. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `sampler` as a random sample | Wrong conclusions about representativeness | Clearly state sampler picks top-score per shard |
| Using `sampler` to compute exact total revenue | Metric only reflects the sample | Use full aggregations or exact summaries |
| Thinking `shard_size` is the cluster-wide sample size | Actual sample can approach shard count × `shard_size` | Account for shard count and read `sample.doc_count` |
| Using a query without useful scoring | Sample does not focus on target content | Use query context that reflects relevance |
| Increasing `shard_size` without benchmarking | Cost rises without guaranteed proportional quality gains | Test multiple levels on real workloads |
| Using `diversified_sampler` expecting cluster-wide dedup | Same entity can appear from multiple shards | Remember dedup is shard-level only |
| Choosing a diversification field with unsuitable cardinality | Sample is undiversified or overly restricted | Pick a field representing the entity to balance |
| Using `bytes_hash` ignoring collisions | Can cause false-positive deduplication | Choose an appropriate hint and measure acceptable error |
| Placing `sampler` under `breadth_first` `terms` | Aggregation fails due to missing scores | Place `sampler` at a compatible level |
| Placing `sampler` under `global` scope | Loses the desired relevance-sample semantics | Redesign aggregation scope |
| Reading bucket counts while ignoring `sample.doc_count` | Unclear how much the sample was narrowed | Read both parent and child buckets |
| Summing bucket counts to infer document count | One document can belong to multiple buckets | Understand multi-value field semantics |
| Using samples for official KPIs | Biased and potentially unrepresentative results | Use exact queries/aggregations |
| Looking only at `took` while ignoring heap/buckets | Misses resource pressure | Combine profiling, metrics, and benchmarks |

## 14. Checklist for deploying sampler to production

Before deploying:

- [ ] Use case targets relevant result exploration, not index-wide statistics.
- [ ] Top-level query generates meaningful relevance scores.
- [ ] `shard_size` is benchmarked on production-like shard counts and data.
- [ ] Actual sample size is checked via `sample.doc_count`.
- [ ] Users and dashboards know results are sampled, not exact totals.
- [ ] `diversified_sampler` uses a field representing the entity to balance.
- [ ] Shard-level-only deduplication behavior is understood.
- [ ] `sampler` is not placed under `breadth_first` `terms`.
- [ ] Sub-aggregations have reasonable bucket limits and nesting depth.
- [ ] Impact of missing values and multi-value fields is evaluated.
- [ ] `took`, CPU, heap, GC, queues, and bucket counts are measured.
- [ ] Separate full-query path exists for reports requiring exact numbers.
- [ ] Behavior is verified after changes to shard count or routing.

## 15. Self-check exercises

1. By what criterion does `sampler` select documents? Why is it not a random sample?
2. At what scope does `shard_size` apply? With 8 shards and `shard_size = 200`, approximately how many documents is the maximum sample?
3. How does `sample.doc_count` differ from `terms.buckets[*].doc_count`?
4. Why can't `avg`, `sum`, or `cardinality` placed under `sampler` be treated by default as full-dataset statistics?
5. When should `sampler` be combined with `significant_terms`?
6. A query contains only filters and every document has the same score. What does the sample mean in terms of relevance?
7. What problem does `diversified_sampler` solve when one author has too many top-scoring documents?
8. Why does `max_docs_per_value` not guarantee a value appears only once across the entire cluster?
9. Which field should you choose to diversify when analyzing articles by author, products by vendor, and events by tenant?
10. What are the options for `execution_hint`? What is the risk of `bytes_hash`?
11. Why is `sampler` incompatible with `terms` aggregations using `collect_mode: breadth_first`?
12. When exact daily revenue statistics are needed, should you use `sampler` or a full aggregation? Explain.
13. Compare `sampler`, `diversified_sampler`, `composite` aggregation, and pre-aggregation.
14. Design a benchmark to choose `shard_size` for a topic-discovery endpoint in an article system.

## 16. Summary

`sampler` restricts sub-aggregations to high-scoring documents on each shard; `diversified_sampler` adds a per-value limit on a field or script so the sample is less dominated by a single entity. `shard_size` is a per-shard cap, with a current default of 100 for `sampler`; total cluster-wide sample size depends on shard count and matching documents.

Aggregation results beneath `sampler` reflect the **selected sample**, not all matching documents. Because the sample is chosen by relevance score rather than random probability, never scale bucket counts or metrics by a multiplier to infer population totals. `diversified_sampler` also deduplicates only at the shard level; the same entity can still appear from multiple shards.

Use `sampler` for exploration and analysis focused on relevant results, especially alongside `significant_terms`. For KPIs, reporting, reconciliation, or figures requiring exactness, use full aggregations, `composite` aggregation, or pre-built summaries. Combine query budgets, bucket limits, the Profile API, and benchmarks to keep analytics costs predictable.

### References

- [Elasticsearch – Sampler aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-sampler-aggregation)
- [Elasticsearch – Diversified sampler aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-diversified-sampler-aggregation)
- [Elasticsearch – Significant terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-significantterms-aggregation)
- [Elasticsearch – Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation)
- [Elasticsearch – Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation)
- [Elasticsearch – Random sampler aggregation (Technical Preview)](https://www.elastic.co/docs/reference/aggregations/search-aggregations-random-sampler-aggregation)
- [Elasticsearch – Search profiling](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Elasticsearch Java API Client – Aggregations](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/aggregations)
- [Spring Data Elasticsearch – NativeQuery](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
