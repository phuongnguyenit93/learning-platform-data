# Evaluating Suggestion Latency and Quality with Vietnamese

## 1. Goals and Context

This lesson belongs to the **Search Suggestions** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Search suggestions appear when a user has entered only part of a query. The application must return candidates fast enough for the UI to feel responsive while placing relevant suggestions at the top of the list.

For Vietnamese, suggestion quality is affected by tone marks, accented letters, unaccented typing habits, Unicode representations, multi-syllable compound words, and mobile typing errors. A low-latency system that suggests wrong meanings still frustrates users; a high-quality suggester that responds too slowly breaks the interactive flow.

This lesson focuses on how to **simultaneously measure and improve latency and quality**, covering evaluation dataset design, Vietnamese normalization, suggester selection, benchmarking, and production monitoring.

After this lesson, you will be able to:

1. Distinguish autocomplete, search-as-you-type, and spelling suggestions.
2. Choose `completion`, `search_as_you_type`, `term`, or `phrase` suggesters for your goals.
3. Handle Unicode, Vietnamese diacritics, accented/unaccented queries, and word segmentation.
4. Build a prefix test suite with relevance judgments for suggestions.
5. Measure Coverage@k, Precision@k, Recall@k, MRR, and NDCG.
6. Measure end-to-end latency, P50, P95, P99, throughput, and error rates.
7. Understand the impact of analyzers, fuzzy matching, duplicate filtering, source fetches, and shard topology.
8. Use `_rank_eval` within its proper scope and build a dedicated evaluator for suggestion responses.
9. Design A/B tests and interpret user behavior metrics.
10. Integrate benchmarks and Vietnamese suggestions into Java/Spring Boot applications.

> **Principle:** Suggestion quality and latency must be measured on the same representative query set. Every change to analyzers, candidate generators, ranking weights, or shard topology must be compared against a baseline using identical data and load conditions.

## 2. Suggestion Types and Evaluation Goals

Not everything displayed beneath a search box is the same problem.

| Feature | Goal | Common API/solution |
|---|---|---|
| Prefix autocomplete | Complete product, place, or query names from a prefix | Completion suggester |
| Search-as-you-type | Find results incrementally, including mid-phrase word matches | `search_as_you_type` and `bool_prefix` |
| Spelling correction | Suggest proper spellings for mistyped tokens | Term suggester |
| Phrase correction | Suggest an entire corrected phrase using co-occurrence | Phrase suggester |
| Query suggestion | Suggest popular or previously chosen queries | Dedicated suggestion index, completion, or aggregated query logs |
| Personalized suggestion | Prioritize by user context | Contexts, application-layer features/ranking, and controlled filters |

### 2.1. Two Metric Groups

**Quality** answers: do candidates match user intent, offer sufficient diversity, and appear in the right order?

**Latency** answers: how long does the user wait from typing to seeing the suggestion list?

These two groups can conflict. For instance, fuzzy matching can raise recall while increasing CPU usage and introducing less relevant candidates. `skip_duplicates` reduces duplicates, yet the completion suggester may have to inspect additional candidates to reach the requested count.

Therefore, never optimize a single metric alone. Set minimum quality thresholds and latency SLOs, then pick configurations that satisfy both bounds.

## 3. Vietnamese Characteristics to Handle

### 3.1. Tone Marks Change Meaning

In Vietnamese, strings like `ma`, `má`, `mà`, `mã`, and `mạ` are completely different words. Stripping diacritics helps match queries when users omit accents, yet it also collapses distinct words into the same string.

Do not strip diacritics on the primary field and display that stripped text to users. Preserve the canonical accented value and treat the unaccented version as a supplemental matching signal.

A practical strategy:

- Canonical field stores accurately accented names and phrases for display.
- Normalized field handles letter-case differences and Unicode normalization forms.
- Folded or unaccented alias field serves matching only when users type without diacritics.
- The application returns canonical suggestions or entity IDs, never displaying transformed strings unnecessarily.

### 3.2. Unicode NFC and NFD

An accented Vietnamese character can be represented as a precomposed code point or as a base letter followed by combining marks. Two strings may look identical visually while differing in bytes/code points.

Conceptually:

- NFC: base letter and diacritics are composed into canonical precomposed form.
- NFD: base letter and diacritics are represented as separate combining code points.

If indexed data uses one form and queries use another, matching can fail unexpectedly. Normalize Unicode consistently across ingest and search inputs, then test with real NFC and NFD strings.

The ICU Analysis plugin provides Unicode normalization, Unicode-aware case folding, collation, and transliteration. The plugin must be installed on appropriate nodes and checked for compatibility on upgrades. ICU does not automatically solve all Vietnamese word-segmentation challenges.

Reference: [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu).

### 3.3. Word Segmentation and Syllables

Vietnamese writes syllables separated by spaces; whitespace boundaries do not always correspond to lexical word boundaries. For example, a multi-syllable phrase may represent a single concept or proper name.

The `standard` tokenizer splits on whitespace and punctuation, but it does not automatically perform Vietnamese lexical word segmentation like a dedicated word segmenter.

If your use case requires compound-word matching, evaluate:

- Keeping the canonical phrase intact for prefix completion.
- Creating a word-segmented field at ingest using an appropriate Vietnamese tokenizer/segmenter.
- Storing both the original field and the segmented field so verbatim display is preserved.
- Checking community plugin compatibility if adopting a Vietnamese analysis plugin; confirm exact Elasticsearch version support, cluster-wide installation procedures, and operational overhead.

Do not enable a segmentation plugin merely because its name includes “Vietnamese”. Inspect the token stream with `_analyze` and test on compound words, proper nouns, abbreviations, and real queries.

### 3.4. Casing, Special Characters, and Spelling Variants

Define policies for:

- Letter casing: `ĐIỆN THOẠI` and `điện thoại`.
- Hyphens: `wi-fi`, `wifi`.
- Brand capitalization: `iPhone`, `iPhone 15 Pro`.
- Extra whitespace: leading/trailing and consecutive spaces.
- Digits and units: `s24 ultra`, `S24 Ultra`, `24 inch`.
- Abbreviations: `TP HCM`, `TP. Hồ Chí Minh`, `Sài Gòn`.

Do not normalize every punctuation character into spaces if doing so alters model codes or brand names. Base normalization rules on catalog data and query logs.

## 4. Building an Evaluation Dataset

Suggestion quality cannot be assessed using only a handful of ad-hoc examples. You need a test suite representative of how users actually type.

### 4.1. What Should a Test Case Contain?

| Field | Meaning |
|---|---|
| `case_id` | Stable identifier of the test case |
| `prefix` | String typed by the user at suggestion time |
| `canonical_query` | Identified full query intent |
| `expected_suggestions` | List of acceptable suggestion IDs or texts |
| `relevance_grade` | Relevance grade of each suggestion |
| `input_mode` | Accented, unaccented, wrong tone mark, typo, abbreviation |
| `prefix_length` | Prefix length under chosen character convention |
| `locale/device` | Language and device type if segmented analysis is needed |
| `segment` | Business category such as product, place, brand |
| `source_version` | Catalog/query log version used to build the suite |

Example:

~~~json
{
  "case_id": "vi-audio-001",
  "prefix": "tai nghe chong",
  "canonical_query": "tai nghe chống ồn",
  "input_mode": "no_diacritics",
  "expected_suggestions": [
    { "id": "product-001", "grade": 3 },
    { "id": "product-019", "grade": 2 },
    { "id": "query-004", "grade": 1 }
  ]
}
~~~

Use entity IDs instead of relying purely on display-string comparisons. Two suggestions may be different aliases of the same product; the evaluator needs to know whether they point to one entity or two distinct results.

### 4.2. Sourcing Data from Query Logs

Prefixes can be extracted from user typing and suggestion-selection events, while respecting personal data and retention policies:

- Strip or mask PII inside queries.
- Never retain raw queries longer than policy allows.
- Filter out internal queries, test traffic, and bot traffic.
- Preserve distributions across time of day, device, category, and prefix length.
- Log displayed suggestions alongside the chosen suggestion, not solely the final query.

User selections are useful signals but suffer from position bias: top-ranked candidates receive more clicks. Combine click logs with human judgments and controlled experiments.

### 4.3. Time-Based Train/Dev/Test Splits

If query logs are used to build dictionaries or tune ranking weights, prevent the same intent/data snapshot from leaking across train and test sets.

One splitting approach:

- Train: historical data for building candidate dictionaries or initial tuning.
- Dev: used to tune analyzers, ranking, and thresholds.
- Test: held out for final evaluation, never tuned against repeatedly.
- Temporal holdout: reserve a more recent period to test robustness as the catalog and query trends shift.

Ensure the test set covers both head (popular) queries and tail queries. Measuring only top queries can hide failures on newly launched items, new models, or niche place names.

### 4.4. Vietnamese Scenario Matrix

The test suite should cover at least these groups:

| Group | Example | What to check |
|---|---|---|
| Standard accented | `điện thoại samsung` | Canonical matching |
| Unaccented | `dien thoai samsung` | Alias/folded matching |
| Differing Unicode forms | NFC and NFD of the same string | Consistent normalization |
| Wrong tone mark | `điên thoai` | Controlled tolerant matching |
| Character typos | `samsnug` | Fuzzy candidates |
| Short prefixes | `đi`, `sam` | Noise and candidate count |
| Multi-word prefixes | `tai nghe chong` | Prefix phrase handling |
| Missing spaces | `tainghe` | Separator policy |
| Model names/numbers | `iphone 15 pro` | Preserve digits and model tokens |
| Proper nouns/places | `ho chi minh` | Aliases and canonical entities |
| Zero-result queries | Valid random strings | Empty-result rate |
| Sensitive/multi-tenant queries | Per-tenant prefixes | No cross-permission candidate leaks |

## 5. Normalization and Analyzer Inspection

### 5.1. Baseline Analyzer for Suggestions

Start with a baseline analyzer that normalizes Unicode consistently and lowercases text:

~~~http
PUT /suggestions-vi-lab
{
  "settings": {
    "analysis": {
      "analyzer": {
        "vi_suggest": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "vi_suggest"
      },
      "title_completion": {
        "type": "completion",
        "analyzer": "vi_suggest",
        "search_analyzer": "vi_suggest",
        "preserve_separators": true,
        "preserve_position_increments": true
      },
      "title_sayt": {
        "type": "search_as_you_type",
        "analyzer": "vi_suggest"
      }
    }
  }
}
~~~

This is a baseline, not a full Vietnamese analyzer. If NFC/NFKC normalization via ICU is required, configure the char filter/token filter per the plugin docs and test before indexing large datasets. Install the ICU plugin on all Elasticsearch nodes before creating an index referencing that analyzer.

### 5.2. Using `_analyze` to Inspect Actual Tokens

~~~http
POST /suggestions-vi-lab/_analyze
{
  "analyzer": "vi_suggest",
  "text": [
    "ĐIỆN THOẠI Samsung",
    "điện thoại samsung",
    "tai nghe chống ồn",
    "tai nghe chong on"
  ]
}
~~~

Verify:

- Do tokens preserve Vietnamese diacritics?
- Is letter casing normalized consistently?
- Are punctuation and model numbers split unexpectedly?
- Do NFC and NFD produce identical tokens after normalization?
- Does the word segmenter produce tokens suited to multi-syllable queries?

Do not look solely at `_source`. Always inspect the token stream because the analyzer feeds the inverted index and suggesters directly.

### 5.3. Unaccented Field as a Separate Matching Channel

If the product must support users typing without diacritics, add an auxiliary field using diacritic folding or unaccented aliases. Example:

~~~json
{
  "title": "Tai nghe chống ồn",
  "title_no_diacritics": "tai nghe chong on"
}
~~~

The application can search both the canonical field and the unaccented field, then merge by product ID and render the canonical `title`. When using `asciifolding`, inspect the output for Vietnamese letters such as `đ`, `ă`, `â`, `ơ`, `ư`; do not assume every character folds as desired.

Do not collapse accented variants into a single shared field if doing so erases word distinctions. For example, `ma`, `má`, and `mà` fold to the same form; measure precision when unaccented matching is active.

## 6. Completion Suggester for Prefix Autocomplete

The completion suggester is optimized for fast prefix lookups. A `completion` field builds a dedicated suggestion data structure that consumes memory and adds build cost during indexing/refresh.

### 6.1. Indexing Suggestions with `input` and `weight`

~~~http
PUT /suggestions-vi-lab/_doc/product-001?refresh=wait_for
{
  "product_id": "product-001",
  "title": "Tai nghe chống ồn không dây",
  "category": "audio",
  "title_completion": {
    "input": [
      "Tai nghe chống ồn không dây",
      "Tai nghe chống ồn",
      "tai nghe Bluetooth"
    ],
    "weight": 95
  }
}
~~~

Multiple aliases can go into `input`. `weight` is a positive integer influencing suggestion order. Derive `weight` from meaningful signals such as normalized popularity, business priority, or data confidence.

Do not use raw revenue or absolute click counts without normalization, as legacy items can overshadow new products even when query intent matches poorly.

### 6.2. Querying Completion

~~~http
POST /suggestions-vi-lab/_search
{
  "_source": [
    "product_id",
    "title",
    "category"
  ],
  "suggest": {
    "product-suggest": {
      "prefix": "tai nghe chong",
      "completion": {
        "field": "title_completion",
        "size": 8,
        "skip_duplicates": true
      }
    }
  }
}
~~~

Key points:

- `prefix` is the string typed by the user.
- `field` points to the `completion` field.
- `size` caps the number of returned suggestions.
- `skip_duplicates` deduplicates suggestions across documents, though it can slow queries by inspecting more candidates.
- Suggestion responses can fetch `_source`; source filtering reduces payload and fetch overhead when only a few fields are needed.

The completion suggester is not a general spelling corrector. Use term/phrase suggesters or fuzzy completion when handling typos.

### 6.3. Contexts for Filtering or Boosting

Completion contexts support `category` and `geo` contexts. Example `category` context mapping:

~~~http
PUT /place-suggestions
{
  "mappings": {
    "properties": {
      "place_type": {
        "type": "keyword"
      },
      "suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "place_type",
            "type": "category",
            "path": "place_type"
          }
        ]
      }
    }
  }
}
~~~

Queries can filter or boost using declared contexts:

~~~http
POST /place-suggestions/_search
{
  "suggest": {
    "place-suggest": {
      "prefix": "ben thanh",
      "completion": {
        "field": "suggest",
        "size": 8,
        "contexts": {
          "place_type": [
            {
              "context": "market",
              "boost": 3
            },
            {
              "context": "landmark",
              "boost": 1
            }
          ]
        }
      }
    }
  }
}
~~~

Context mappings enlarge the completion index and require supplying contexts at index and query time per configuration. Use them for contextual categorization or ranking. Never treat client-supplied contexts as an authorization boundary; the backend must determine tenant and permissions independently.

### 6.4. Fuzzy Completion

Fuzziness can be enabled to handle typos:

~~~http
POST /suggestions-vi-lab/_search
{
  "suggest": {
    "product-suggest": {
      "prefix": "samsnug",
      "completion": {
        "field": "title_completion",
        "size": 5,
        "fuzzy": {
          "fuzziness": 1,
          "min_length": 3,
          "prefix_length": 1,
          "unicode_aware": true
        }
      }
    }
  }
}
~~~

Fuzziness can improve recall but expands candidates and increases cost. Enable it only once prefixes are long enough, cap edit distance, and benchmark typo queries separately. `unicode_aware` measures distance in Unicode code points rather than bytes; this helps with Unicode text at additional cost.

In Vietnamese, wrong tone marks behave differently from consonant/vowel typos. Do not assume edit distance understands linguistic intent. Measure precision per error category and keep exact/prefix mode as your baseline.

## 7. `search_as_you_type` for Prefix and Infix Matching

A `search_as_you_type` field builds shingle and prefix subfields to match as users type incrementally. It can match prefixes at the beginning or middle of indexed text, fitting cases where users begin typing a word other than the first word in a title.

Mapping:

~~~http
PUT /products-sayt-vi
{
  "mappings": {
    "properties": {
      "title": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      },
      "product_id": {
        "type": "keyword"
      }
    }
  }
}
~~~

Querying via `bool_prefix`:

~~~http
GET /products-sayt-vi/_search
{
  "size": 8,
  "query": {
    "multi_match": {
      "query": "tai nghe ch",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
~~~

`search_as_you_type` fits when you want Query DSL, relevance scoring, and token matching across titles. It typically consumes more index storage than a plain `text` field due to the extra subfields.

### 7.1. Choosing Completion vs. `search_as_you_type`

| Need | Completion | `search_as_you_type` |
|---|---|---|
| Very fast prefix autocomplete | Suitable | Usable |
| Suggestions from a prepared input list | Very suitable | Needs text query/indexing |
| Matching tokens mid-phrase | More limited | Supports infix |
| Ranking via Query DSL/BM25 | Uses weights/contexts | Leverages query scoring |
| Index memory/storage | Completion index uses heap | Extra subfields increase index size |
| Complex query filters | Contexts support limited filtering/boosting | Query DSL is more flexible |

No single option fits every application. You can use completion for popular queries/products and `search_as_you_type` for multi-token product title search.

## 8. Term and Phrase Suggesters for Error Correction

### 8.1. Term Suggester

The Term suggester proposes replacements per token using edit distance and term frequency. It does not inspect the main `query` clause in the same search request when computing corrections.

~~~http
POST /products-sayt-vi/_search
{
  "suggest": {
    "text": "samsnug",
    "brand-correction": {
      "term": {
        "field": "title",
        "size": 3,
        "suggest_mode": "popular"
      }
    }
  }
}
~~~

The Term suggester suits simple spelling suggestions, though token-by-token fixes can yield unnatural phrases. For brand names or Vietnamese words, maintain domain dictionaries and manual evaluation to avoid recommending a character-close word with the wrong meaning.

### 8.2. Phrase Suggester

The Phrase suggester ranks candidates using token co-occurrence context, choosing whole phrases instead of fixing words independently. It usually requires a field indexed with appropriate shingles/n-grams.

Example mapping:

~~~http
PUT /query-phrases-vi
{
  "settings": {
    "analysis": {
      "filter": {
        "vi_shingles": {
          "type": "shingle",
          "min_shingle_size": 2,
          "max_shingle_size": 3,
          "output_unigrams": true
        }
      },
      "analyzer": {
        "vi_phrase_analyzer": {
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "vi_shingles"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "query_text": {
        "type": "text",
        "fields": {
          "trigram": {
            "type": "text",
            "analyzer": "vi_phrase_analyzer"
          }
        }
      }
    }
  }
}
~~~

Phrase suggester query:

~~~http
POST /query-phrases-vi/_search
{
  "suggest": {
    "text": "tai nghe chong on",
    "query-correction": {
      "phrase": {
        "field": "query_text.trigram",
        "size": 5,
        "gram_size": 3,
        "direct_generator": [
          {
            "field": "query_text.trigram",
            "suggest_mode": "always"
          }
        ]
      }
    }
  }
}
~~~

The Phrase suggester uses an n-gram language model to rank candidates. It does not inherently comprehend Vietnamese semantics or guarantee the corrected phrase matches user intent. Evaluate on a labeled query set covering both accented and unaccented phrases.

## 9. Designing a Vietnamese Suggestion Pipeline

A practical pipeline can be structured as follows:

~~~mermaid
flowchart TD
    INPUT["User enters prefix"] --> NORMALIZE["Normalize Unicode, whitespace, case"]
    NORMALIZE --> ROUTE{"Query type"}
    ROUTE -->|Prefix| COMPLETION["Completion suggester"]
    ROUTE -->|Infix| SAYT["Search-as-you-type"]
    ROUTE -->|Typo| FUZZY["Fuzzy / term / phrase"]
    COMPLETION --> MERGE["Merge by entity ID"]
    SAYT --> MERGE
    FUZZY --> MERGE
    MERGE --> RANK["Business ranking + relevance"]
    RANK --> FILTER["Authorization, locale, availability"]
    FILTER --> RESPONSE["Canonical suggestions"]
~~~

### 9.1. Normalize Before Querying

The backend should apply the exact normalization policy used during indexing. Avoid normalizing queries one way and indexed data another.

Example flow:

1. Trim leading and trailing whitespace.
2. Collapse consecutive spaces if business rules permit.
3. Normalize Unicode.
4. Apply letter-case transformation matching the analyzer.
5. Preserve Vietnamese diacritics in the canonical channel.
6. Query the unaccented channel only when the input warrants it or the exact channel lacks enough candidates.
7. Attach locale and tenant from the security context.

### 9.2. Merging and Deduplicating

The same product may be returned simultaneously from completion, `search_as_you_type`, and a folded field. Merge by `product_id` or a stable entity ID rather than solely by display string.

Ranking can combine:

- Completion `weight`.
- Text relevance score.
- Normalized popularity.
- Availability/active status.
- Recency or time-bounded campaign boosts.
- Locale, category, and access rights.

Log ranking explanations as safe feature metadata so top placements remain debuggable. Never allow a large popularity boost to drown out relevance.

### 9.3. Candidate Caps and Fallbacks

Start with small candidate counts per source. If the primary source yields insufficient suggestions, expand to folded/fuzzy channels according to policy.

Fallbacks need explicit ordering and latency budgets. Do not execute every suggester on every prefix if they add no value.

## 10. Offline Suggestion Quality Evaluation

### 10.1. Relevance Judgments

For each prefix, annotators assign relevance grades to suggestions:

| Grade | Meaning |
|---:|---|
| 3 | Exact user intent or exact target entity |
| 2 | Very close, acceptable |
| 1 | Related but less relevant |
| 0 | Irrelevant or misleading |

Use at least two annotators for ambiguous or high-value queries. Align annotation guidelines beforehand and track disagreements.

### 10.2. Precision@k

Precision@k measures the proportion of relevant candidates in the top k:

\[
P@k = \frac{\text{number of relevant suggestions in top k}}{k}
\]

If the UI shows at most 5 suggestions and 4 meet the relevance threshold, `P@5 = 0.8`.

When a list returns fewer than `k` candidates, define clearly whether the denominator is `k` or the actual candidate count. Keep that convention consistent when comparing systems.

### 10.3. Recall@k

Recall@k measures the proportion of known relevant suggestions found in the top k:

\[
R@k = \frac{\text{number of relevant suggestions in top k}}{\text{total labeled relevant suggestions}}
\]

High recall prevents missing valid candidates. However, since the UI cannot display every candidate, pair Recall@k with Precision@k.

### 10.4. Mean Reciprocal Rank

MRR emphasizes the position of the first relevant candidate:

\[
MRR@k = \frac{1}{N}\sum_{i=1}^{N}\frac{1}{rank_i}
\]

Here `rank_i` is the position of the first relevant suggestion for test case `i`; if no relevant candidate appears in the top k, reciprocal rank is `0`.

MRR fits when users typically pick the first good suggestion. When a prefix has multiple valid targets, also inspect Recall@k and NDCG.

### 10.5. NDCG@k

NDCG supports graded relevance levels and rewards placing highly relevant candidates first:

\[
DCG@k = \sum_{i=1}^{k}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
NDCG@k = \frac{DCG@k}{IDCG@k}
\]

Here `rel_i` is the grade of the suggestion at position `i`; `IDCG` is the ideal DCG obtained by sorting candidates in descending order of grade.

NDCG helps when a grade-3 candidate must rank ahead of a grade-1 candidate even though both are considered relevant.

### 10.6. Autocomplete-Specific Metrics

Alongside ranking metrics, measure:

- **Coverage@k:** fraction of prefixes with at least one relevant suggestion in top k.
- **Top-1 accuracy:** fraction of prefixes whose top suggestion is correct.
- **Exact target hit:** fraction of prefixes where the canonical target appears in the list.
- **Duplicate rate:** fraction of candidates duplicating an entity or display string.
- **Empty suggestion rate:** fraction of prefixes yielding zero candidates.
- **Invalid suggestion rate:** candidates that are out of stock, deleted, or ineligible for display.
- **Accent recovery rate:** fraction of unaccented queries returning the properly accented canonical suggestion.
- **Typo recovery rate:** fraction of misspelled prefixes finding the relevant target.

Define these metrics clearly by entity ID, canonical text, and data state. Never count two aliases of the same product as two distinct diverse suggestions.

## 11. Using Elasticsearch `_rank_eval` Within Its Proper Scope

Elasticsearch provides the Ranking Evaluation API (`_rank_eval`) to evaluate search result quality over sample queries and document relevance ratings. Depending on configuration, it supports Precision, Recall, Mean Reciprocal Rank, DCG/NDCG, and Expected Reciprocal Rank.

Example evaluating the search query executed after a user selects a suggestion:

~~~http
POST /products-sayt-vi/_rank_eval
{
  "requests": [
    {
      "id": "vi-query-001",
      "request": {
        "query": {
          "multi_match": {
            "query": "tai nghe chống ồn",
            "type": "bool_prefix",
            "fields": [
              "title",
              "title._2gram",
              "title._3gram"
            ]
          }
        }
      },
      "ratings": [
        {
          "_index": "products-sayt-vi",
          "_id": "product-001",
          "rating": 3
        },
        {
          "_index": "products-sayt-vi",
          "_id": "product-019",
          "rating": 2
        }
      ]
    }
  ],
  "metric": {
    "mean_reciprocal_rank": {
      "k": 10,
      "relevant_rating_threshold": 2
    }
  }
}
~~~

The API returns `metric_score`, per-request details, `took`, `hits`, and unrated documents. This is useful for evaluating search result ranking after a suggestion is selected.

**Important limitation:** `_rank_eval` evaluates search requests with document relevance ratings; it does not directly score the `suggest.options` array returned by completion/term/phrase suggesters. For suggestion responses, build a dedicated evaluator over prefixes and expected suggestion IDs, and compute Precision@k, Recall@k, MRR, and NDCG using the rules in Section 10.

Reference: [Ranking evaluation API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval).

## 12. Measuring Latency Properly

### 12.1. End-to-End Latency

Users experience the delay from typing a character until the suggestion list renders. It breaks down as:

\[
L_{e2e} = L_{debounce} + L_{network} + L_{queue} + L_{ES} + L_{render}
\]

Where:

- `L_debounce`: client wait time to batch rapid keystrokes.
- `L_network`: request/response transport time.
- `L_queue`: queuing time in gateways, thread pools, or connection pools.
- `L_ES`: Elasticsearch execution time.
- `L_render`: application processing and UI rendering time.

`response.took` reports Elasticsearch's search execution time, not the total time the user waits. Measure both client-side elapsed time and server-side `took`.

### 12.2. Percentiles Matter More Than Averages

Monitor at least:

- P50: typical request experience.
- P95: noticeably slow requests.
- P99: tail latency affecting users most severely.
- Throughput: requests/sec under realistic load.
- Error/timeout rate: fraction of requests failing or exceeding deadlines.
- Queue/rejection: requests queued or rejected.

Averages can look healthy while a small fraction of requests stall badly. In autocomplete, tail latency makes the UI feel jittery.

### 12.3. Initial SLO Example

A team might start with targets such as:

| Metric | Illustrative target |
|---|---:|
| P50 end-to-end | under 50 ms |
| P95 end-to-end | under 150 ms |
| P99 end-to-end | under 300 ms |
| Error/timeout | under 0.1% |
| Suggestion coverage@5 | over 90% |
| MRR@5 | over 0.75 |

These are merely discussion starters, not mandatory standards for every system. Real SLOs must reflect devices, networks, index scale, candidate counts, deployment region, and product expectations.

### 12.4. Debounce Is Part of Latency

Debouncing avoids firing a request on every keystroke, yet adds waiting time before the request begins. For example, a 200 ms debounce significantly reduces load during fast typing while adding 200 ms to end-to-end latency.

Measure:
- Time from first keypress to request.
- Time from last keypress to request.
- Fraction of requests superseded/cancelled.
- Requests per search session.
- Rate of stale responses arriving after newer responses.

The frontend should tag requests with sequence/request IDs so responses for older prefixes never overwrite newer suggestions.

## 13. Designing Repeatable Latency Benchmarks

A valid benchmark must be reproducible. Never compare configuration A during off-peak hours with configuration B during peak load and blame the difference on the analyzer.

### 13.1. Fix the Workload

Document explicitly:

- Index snapshot and document count.
- Shard/replica count and node topology.
- Prefix distribution by length and frequency.
- Mix of accented, unaccented, and typo queries.
- Mix of `completion`, `search_as_you_type`, and fuzzy queries.
- `size`, contexts, source filtering, and query filters.
- Concurrent indexing/refresh rate.
- Concurrency level and request arrival pattern.

Use the identical request corpus across every benchmark run. Keep a separate test set that is never used for ranking tuning.

### 13.2. Warm-Up and Cold Behavior

Run a warm-up phase before measuring steady state. Completion structures live in memory; initial queries, post-refresh queries, or cold caches behave differently from steady state.

Measure separately:
- After restart or cold start.
- After refresh/index updates.
- Steady state post-warm-up.
- Under concurrent indexing workload.
- Under ramping concurrency.

Do not ignore cold starts if the application autoscales or restarts nodes frequently.

### 13.3. Benchmark Matrix

| Axis | Values to test |
|---|---|
| Prefix length | 1–2, 3–5, 6+ characters |
| Input mode | Accented, unaccented, typo, NFC/NFD |
| Suggester | Completion, `search_as_you_type`, phrase |
| Fuzzy | Disabled, enabled with bounds |
| Result size | 5, 8, 10 |
| Concurrency | 1, 10, 50, 100 or matching real traffic |
| Source | Full source, filtered source, no source fetch if unneeded |
| Shards | Single shard and production topology |
| Data updates | Static, periodic refresh, concurrent indexing |

Run multiple iterations per scenario and report percentiles rather than a single scalar number.

### 13.4. Measure Client and Elasticsearch Separately

On the client, use a monotonic clock to measure request duration including network and app processing. Log `took`, `timed_out`, `_shards.failed`, request type, and correlation ID.

In Elasticsearch, you can use:
- Query logging to observe end-to-end search request duration as measured by Elasticsearch; this is the consistent choice for search requests.
- Search slow logs to inspect shard-level execution time; these exclude full network/queue delays seen by clients.
- Search Profile API to investigate query execution breakdown.
- Node/Index stats to monitor heap, CPU, search thread pools, and completion field size.

The Profile API is a debugging tool carrying substantial overhead; never enable it on all production traffic as a latency benchmark.

References: [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) and [Search query logging/slow logs](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs).

## 14. Factors Affecting Latency

### 14.1. Completion Index Resides in Memory

The completion suggester uses a lookup-optimized structure and keeps the completion index in memory. Consequently:

- More suggestion inputs and aliases enlarge the memory footprint.
- Context mappings can enlarge the completion index.
- Completion requests spanning many shards require a shard fetch phase, adding overhead. For a small suggestion index, a single primary shard is often a good benchmark baseline; if the completion structure consumes too much heap, split by index or domain rather than forcing a single shard at all costs.
- A single shard can be faster for completion in some workloads, yet never sacrifice heap safety and load distribution solely to minimize shard count.

Monitor completion field size via index stats and check heap headroom. For large datasets, partitioning indices by domain or maintaining a dedicated suggestion index may be cleaner.

### 14.2. `_source` Fetch and Response Size

Completion suggestions can return document `_source`. When `_source` is large, disk fetches and network transport raise latency. Use source filtering to return only ID, title, category, or UI-needed fields.

Never return long descriptions, base64 images, or entire nested documents in suggestion responses.

### 14.3. Fuzziness and `skip_duplicates`

Fuzziness widens the candidate pool and increases work. `skip_duplicates: true` may inspect additional candidates to obtain top N distinct items.

Evaluate these options on real query sets, especially short prefixes. Do not enable fuzziness on one- or two-character prefixes where results turn noisy and expensive.

### 14.4. Shards and Replicas

Shard topology affects work units, network hops, and reduce/fetch phases. The completion suggester incurs overhead across many shards; `search_as_you_type` also pays query fan-out costs.

Do not assume “more shards is always faster”. Choose shard counts based on data size, heap, ingest rate, availability, and workload. Benchmark using a production-like topology.

### 14.5. Indexing and Refresh

New suggestions appear only after a refresh makes data searchable. Refreshing too often increases segment overhead and hurts indexing/search performance. Pick a refresh interval matching freshness needs rather than forcing refresh after every production document write.

If suggestions come from popular queries, update them in batches or periodic pipelines. Measure index-to-visible latency from source change to candidate visibility.

## 15. Optimizing Ranking Quality

### 15.1. Weight and Popularity

Completion weights bring important candidates to the top. Normalize signals:

- Use log-transformed/windowed counts instead of lifetime cumulative counts.
- Separate popularity by category or locale when distributions differ.
- Cap maximum boosts so relevance retains influence.
- Reduce weights for out-of-stock or inactive candidates.
- Support temporary campaign boosts that automatically expire.

### 15.2. Freshness

New product names lack click history. Relying solely on popularity buries new candidates. Combine a freshness boost or baseline weight for vetted new items.

Avoid excessive freshness boosts that push irrelevant new items to the top.

### 15.3. Diversity and Deduplication

If multiple aliases point to one product, merge by entity ID before returning to the UI. If the top 8 all belong to one brand/category, consider controlled diversity constraints or quotas.

Diversity must serve user intent. Never force artificial diversity when a specific query naturally has only one valid group of results.

### 15.4. Exact Match and Prefix Match

A query containing the full product name should prioritize exact/strong prefix matches. Candidates matching only via fuzziness or unaccented aliases can rank lower once the exact channel returns strong matches.

You can tier channels:
1. Exact canonical.
2. Prefix canonical.
3. Alias/unaccented.
4. Fuzzy/spelling correction.

If earlier tiers return enough high-quality results meeting thresholds, skip calling later tiers.

## 16. A/B Testing and Online Metrics

Offline metrics compare ranking on test suites; online metrics reveal whether users genuinely find suggestions useful.

### 16.1. Online Metrics

| Metric | Interpretation |
|---|---|
| Suggestion CTR | Suggestion clicks / suggestion impressions |
| Acceptance rate | Sessions selecting a suggestion / sessions shown suggestions |
| Time to selection | Elapsed time from typing start to selection |
| Query reformulation | Rate of users editing/retyping after seeing suggestions |
| Zero-result after selection | Rate of selecting a suggestion yet getting zero search results |
| Downstream conversion | Conversion rate following suggestion selection, where aligned with goals |
| Abandonment | Rate of leaving search without selecting or submitting |

Define denominators per session or impression cleanly. Never compare CTR across variants if impression logging differs between them.

### 16.2. Designing A/B Tests

- Randomize traffic deterministically by stable user/session ID.
- Run variants over identical time windows and traffic conditions.
- Prevent a single user from flipping repeatedly between variants.
- Set guardrails on latency, error rate, zero-result rate, and abandonment.
- Check sample size and uncertainty before drawing conclusions.
- Analyze accented/unaccented queries, mobile/desktop, and key categories separately.

Never ship to 100% traffic just because CTR rose. If P99 latency or zero-result rate climbs noticeably, evaluate the trade-off and inspect segments.

### 16.3. Avoiding Position Bias

Suggestions at rank 1 naturally receive more clicks. A ranking tweak may lift CTR simply because it moved an item to rank 1, not because it is more relevant.

Combine relevance judgments, small controlled randomization where appropriate, and secondary metrics like reformulation/zero-result rates. Never treat clicks as absolute relevance ground truth.

## 17. Java and Spring Boot

### 17.1. Measuring Application-Layer Latency

Example using Java `System.nanoTime()` to measure client request duration:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SuggestionLatencyClient {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

    public TimedResponse execute(HttpRequest request) throws Exception {
        long start = System.nanoTime();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        long elapsedNanos = System.nanoTime() - start;
        double elapsedMillis = elapsedNanos / 1_000_000.0;

        return new TimedResponse(
            response.statusCode(),
            elapsedMillis,
            response.body()
        );
    }

    public record TimedResponse(
        int statusCode,
        double elapsedMillis,
        String body
    ) {}
}
~~~

In real services, use HTTP connection pooling, SLO-aligned timeouts, and a metrics library to record latency histograms. Never construct a new `HttpClient` per keystroke.

### 17.2. Sending Completion Requests with the Elasticsearch Java API Client

Example request structure with the Java API Client:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

public class ProductSuggestionService {
    private final ElasticsearchClient client;

    public ProductSuggestionService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> suggest(String prefix)
            throws Exception {
        return client.search(s -> s
            .index("suggestions-vi-lab")
            .source(src -> src.filter(f -> f
                .includes("product_id", "title", "category")
            ))
            .suggest(suggest -> suggest
                .suggesters("product-suggest", entry -> entry
                    .completion(c -> c
                        .field("title_completion")
                        .size(8)
                        .skipDuplicates(true)
                    )
                    .prefix(prefix)
                )
            ),
            ProductDocument.class
        );
    }
}
~~~

Builder names and response types can vary across Java API Client versions. Check your dependency and generated APIs for your active version. For suggest responses, parse the completion option type properly and map to a DTO; do not assume it matches a standard `SearchHit`.

### 17.3. Recording Metrics and Percentiles

In Spring Boot, use Micrometer `Timer`/`DistributionSummary` or your existing telemetry stack to record:

- `suggestion.request.duration`
- `suggestion.elasticsearch.took`
- `suggestion.result.count`
- `suggestion.empty`
- `suggestion.error`
- `suggestion.fuzzy.used`
- `suggestion.input.mode`

Metric tags should use only low-cardinality values such as suggester type, locale, result channel, or device class. Never use raw queries, user IDs, or product IDs as metric tags, as they cause cardinality explosion and risk data leaks.

### 17.4. Separating Offline Evaluators from Production APIs

Build an evaluation job that reads the prefix test suite, runs the suggestion pipeline in staging or against an index snapshot, and outputs:

- Prefix and test case ID.
- Candidate IDs/ranks.
- Relevance grades.
- Precision/Recall/MRR/NDCG/Coverage.
- Per-request latency.
- Error/empty results.
- Analyzer/ranking configuration version.

Keep the same data snapshot when comparing two versions. If the index changes, log the snapshot/version so catalog changes are not mistaken for ranking gains.

## 18. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Measuring only average latency | Misses tail latency | Monitor P50/P95/P99 |
| Testing only accented Vietnamese queries | Blind to unaccented input quality | Create accented and unaccented test segments |
| Stripping diacritics on canonical field | Loses Vietnamese word distinctions | Keep canonical field and add auxiliary field |
| Skipping Unicode normalization | Visually identical strings fail to match | Normalize consistently and test NFC/NFD |
| Assuming `standard` tokenizer segments Vietnamese words | Multi-syllable words split inconsistently | Evaluate a word segmenter in an auxiliary field |
| Enabling fuzziness on short prefixes | Noisy candidates and higher latency | Enforce `min_length` and cap `fuzziness` |
| Using completion for every use case | Lacks desired ranking/query semantics | Consider `search_as_you_type` or phrase suggester |
| Omitting source filtering on completion responses | Heavy payload fetches | Return only necessary fields |
| Enabling `skip_duplicates` without benchmarking | Can slow finding top N | Measure relative to alias duplication rate |
| Raising `shard_size`/`size` unbounded | Inflates memory, network, and response size | Cap according to UI and SLO |
| Treating clicks as absolute relevance | Position bias skews evaluation | Combine human judgments with A/B tests |
| Using `_rank_eval` to score suggest options | Evaluates the wrong API | Write a custom evaluator for suggestion candidates |
| Using contexts as authorization | Can expose unauthorized candidates | Enforce backend tenant/security filters |
| Ignoring freshness after refresh | Delayed visibility of new suggestions | Measure index-to-visible latency |
| Comparing benchmarks across different snapshots | Unfair conclusions | Fix data snapshot and workload |
| Logging raw prefixes containing PII | Privacy risk | Mask/anonymize and enforce retention |

## 19. Iterative Evaluation and Improvement Loop

An improvement cycle should follow these steps:

1. **Lock baseline:** archive index snapshot, analyzers, suggester config, ranking weights, and query corpus.
2. **Measure offline quality:** compute Coverage@k, Precision@k, Recall@k, MRR@k, NDCG@k, and Vietnamese metrics.
3. **Measure latency:** run fixed workload, warm-up, concurrency ramp, and record P50/P95/P99.
4. **Analyze segments:** split by accented/unaccented, typos, short/long prefixes, mobile/desktop, and categories.
5. **Change one variable group:** analyzer, fuzziness, source filtering, shard topology, or ranking weights.
6. **Check guardrails:** quality does not regress past thresholds; latency/error/empty rates stay within SLO.
7. **A/B test:** validate against real user behavior while accounting for position bias.
8. **Controlled release:** roll out gradually, watch metrics, and roll back if guardrails degrade.
9. **Update test set:** add newly emerging queries, failing queries, and Vietnamese variants to the next suite.

Avoid changing multiple variables simultaneously without justification. Changing both the analyzer and ranking weights at once makes it hard to isolate what drove quality changes.

## 20. Practice Exercises

### Exercise 1 — Build a Vietnamese Prefix Test Set

Create at least 500 prefixes covering accented queries, unaccented queries, typos, NFC/NFD forms, brand names, place names, and product models. Assign expected entity IDs with relevance grades.

### Exercise 2 — Compare `completion` and `search_as_you_type`

Run the same prefix suite through both options. Measure Coverage@5, MRR@5, NDCG@5, P50/P95/P99, and index size. Explain which use cases fit each approach.

### Exercise 3 — Evaluate Normalization

Run `_analyze` on NFC/NFD, casing, accented/unaccented text, and punctuation. Build a canonical field and an auxiliary unaccented field. Measure precision/recall before and after normalization.

### Exercise 4 — Fuzzy Matching

Compare fuzzy disabled, `fuzziness: 1`, and `fuzziness: 2` across prefix lengths. Measure typo recovery, false suggestion rate, and P99 latency. Select a `min_length` threshold.

### Exercise 5 — Ranking Metrics

Implement an evaluator computing Precision@5, Recall@5, MRR@5, and NDCG@5. Use grades 0–3 and verify results against a small hand-calculated test set.

### Exercise 6 — Concurrency Benchmark

Run concurrency levels 1, 10, 50, and 100. Measure throughput, P50/P95/P99, error rate, heap, and search queues. Compare steady-state against cold-start behavior.

### Exercise 7 — Source Filtering and Duplicates

Compare full `_source`, filtered `_source`, and `skip_duplicates` on/off. Measure payload bytes, latency, and duplicate rates.

### Exercise 8 — A/B Test

Design an A/B test modifying ranking weights or analyzers. Define guardrails for latency, zero-results, and abandonment; analyze unaccented queries and mobile segments separately.

### Exercise 9 — Spring Boot Metrics

Build a suggestion endpoint with timeouts, debounce-friendly responses, request sequence IDs, and Micrometer metrics. Ensure raw prefixes never become metric tags or unredacted logs.

## 21. Key Takeaways

- Completion suggester suits high-speed prefix autocomplete; `search_as_you_type` supports prefix/infix queries with Query DSL.
- Term suggester fixes individual tokens; phrase suggester ranks whole phrases via an n-gram language model.
- Completion indices consume memory; source filtering, contexts, shard topology, and alias counts all impact resources.
- For Vietnamese, preserve canonical accented text; normalize Unicode consistently and evaluate unaccented channels separately.
- The `standard` tokenizer is not Vietnamese lexical word segmentation; use a suitable segmenter if your use case requires it.
- Never strip diacritics on canonical fields; folded/alias fields are supplemental matching channels whose false positives must be measured.
- Offline quality should track Coverage@k, Precision@k, Recall@k, MRR@k, NDCG@k, duplicates, and typo recovery.
- `_rank_eval` evaluates search result ranking; suggestion options require a custom evaluator over prefixes and expected suggestion IDs.
- Measure end-to-end latency alongside Elasticsearch `took`; monitor P50/P95/P99, throughput, and error rates.
- The Profile API carries overhead and is meant for debugging; never use it for normal traffic benchmarking.
- Fuzziness, `skip_duplicates`, shard fan-out, and `_source` fetches can raise latency; benchmark each factor individually.
- Clicks/CTR exhibit position bias; pair relevance judgments with A/B tests and guardrails.
- Freeze data snapshots and workloads when comparing configurations; version analyzer/ranking configs for reproducibility.
- Protect tenants, query logs, and personal data; Context Suggester does not replace authorization.

A strong Vietnamese suggestion system surfaces the right candidates early, handles diacritic and typing variants gracefully, and maintains stable latency under load. Measure both quality and performance on a unified test suite, then iterate component by component from data rather than guesswork.

## 22. References

- [Elasticsearch Suggesters](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters)
- [Completion field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/completion)
- [Search-as-you-type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type)
- [Ranking evaluation API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu)
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Search query logging and slow logs](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs)
