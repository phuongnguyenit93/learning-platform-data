# N-gram, Edge N-gram, and Index Size Trade-Offs

Elasticsearch uses Apache Lucene to build **inverted indexes** and search `text` fields. Before data is stored in the inverted index, content is transformed into tokens by an **analyzer**. Two text analysis techniques frequently discussed when building search-as-you-type suggestions or partial-word matching are **n-gram** and **edge n-gram**.

What they have in common is generating **multiple tokens from a single original word**, while differing in which character positions are extracted, which query patterns they fit, and their storage cost. If configured too broadly, even a short text field can emit dozens of tokens; across millions of documents and multiple fields, index size grows substantially, writes and merges slow down, and relevance scoring becomes harder to control.

This lesson belongs to the **Text Analysis** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, connecting to mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, and Java/Spring Data Elasticsearch integration. The goal is to **know when to choose n-gram, edge n-gram, or an alternative**, configure and test it yourself, and evaluate trade-offs with real metrics.

## 1. Summary of Differences

| Criterion | N-gram | Edge n-gram |
| --- | --- | --- |
| How tokens are generated | **Contiguous substrings at multiple positions** within a word | **Prefix slices** anchored at the start edge of a word |
| Example with `"search"`, gram 2–3 | `se`, `ea`, `ar`, `rc`, `ch`, `sea`, `ear`, `arc`, `rch` | `se`, `sea` |
| Suitable use case | Matching a substring **in the middle of a word** (*infix/substring*) | Matching **word prefixes**, autocomplete |
| Token count on long words | Typically significantly higher | Typically much lower |
| Weaknesses | Large index, noisy results, complex scoring | Does not match mid-word substrings; bounded by `max_gram` |
| Is it fuzzy search? | **No** | **No** |
| Is it semantic/vector search? | **No** | **No** |

Example `"bluetooth"`:

- User types `"blu"`: **edge n-gram** can help find `"bluetooth"` because `blu` is a prefix.
- User types `"tooth"`: **n-gram** can help find `"bluetooth"` if the gram range covers `tooth` (5 characters).
- User types `"blutooth"` (a typo): do not assume n-grams reliably solve spelling errors; **fuzzy queries** are a separate mechanism.
- User wants `"tai nghe không dây"` to match semantically similar `"Bluetooth headset"`: explore language/domain analyzers, synonyms, or semantic/vector search rather than increasing gram sizes.

## 2. Where Do N-grams Fit in Text Analysis?

An **analyzer** typically has three stages:

1. **Character filters** (optional): transform the input string before tokenization, such as handling special characters or markup.
2. **Tokenizer** (required): splits the string into initial tokens.
3. **Token filters** (zero or more): modify, remove, or emit additional tokens, such as `lowercase`, `asciifolding`, `ngram`, and `edge_ngram`.

~~~mermaid
flowchart LR
    A["Text: Tai nghe Bluetooth"] --> B["Character filters (optional)"]
    B --> C["Tokenizer: standard"]
    C --> D["Tai | nghe | Bluetooth"]
    D --> E["Token filter: lowercase"]
    E --> F["tai | nghe | bluetooth"]
    F --> G{"Final token filter?"}
    G -->|"edge_ngram"| H["ta, tai | ng, ngh, ... | bl, blu, ..."]
    G -->|"ngram"| I["ta, ai, tai | ng, gh, ... | bl, lu, ue, ..."]
    H --> J["Inverted index"]
    I --> J
~~~

**Important:** Lucene indexes **tokens**, rather than storing "all substrings of every document" in a separate lookup table. Tokens enter the inverted index along with metadata required for querying. The more tokens and unique terms created, the more resources the term dictionary, postings, and positions consume.

### 2.1. Tokenizer vs. Token Filter: Two Configuration Styles

Elasticsearch supports both:

- **`ngram` tokenizer** and **`edge_ngram` tokenizer**: split the string directly into grams, with options like `token_chars` to specify which characters belong inside tokens.
- **`ngram` token filter** and **`edge_ngram` token filter**: generate grams from tokens already produced by an earlier tokenizer.

For example, using the `standard` tokenizer followed by an `edge_ngram` filter generates a prefix sequence for each **word** (`"tai"`, `"nghe"`, `"bluetooth"`). This setup is usually easier to reason about while keeping standard `text` field behavior for full-word search.

Do not assume the tokenizer and token filter are equivalent in all situations: **token boundaries, positions, punctuation, and character rules** can differ. Choose based on your data and verify actual output with the **Analyze API**.

## 3. Token Generation Mechanics and Cost Formulas

Suppose a token has length \(L\) and we generate grams of length from \(m\) to \(M\), where \(1 \le m \le M\).

### 3.1. Edge N-gram

Edge n-gram produces one prefix for each valid length:

~~~text
Original word:  search
min_gram = 2, max_gram = 5

se
sea
sear
searc
~~~

Number of prefixes generated (without an option keeping the original token):

\[
E(L,m,M)=\max\left(0,\min(M,L)-m+1\right)
\]

For a **10-character** word with `min_gram=2` and `max_gram=5`, this produces \(E=4\) grams.

### 3.2. N-gram

N-gram extracts every contiguous slice within the length range:

~~~text
Original word:  search
min_gram = 2, max_gram = 3

Length 2: se  ea  ar  rc  ch
Length 3: sea ear arc rch
~~~

Number of grams under a simple model (before considering duplicate tokens, positions, and implementation details):

\[
N(L,m,M)=\sum_{k=m}^{\min(M,L)}(L-k+1)
\]

For a **10-character** word with `min_gram=2` and `max_gram=5`:

\[
N=(10-2+1)+(10-3+1)+(10-4+1)+(10-5+1)
=9+8+7+6=30
\]

**Illustrative comparison:** for the same 10-character token, edge n-gram emits **4** grams while n-gram emits **30** grams — **7.5x** as many tokens in this example.

| Token Length | `min_gram` | `max_gram` | Edge n-gram | N-gram |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 2 | 5 | 4 | 10 |
| 10 | 2 | 5 | 4 | 30 |
| 20 | 2 | 5 | 4 | 70 |
| 10 | 3 | 5 | 3 | 21 |

**Do not conclude directly that the index becomes 7.5x larger.** Disk footprint also depends on duplicate grams, postings compression, document counts, term distribution, positions, doc values, `_source`, segment merges, replica counts, and Lucene metadata. The formula shows **token expansion growth**, not an exact byte-level predictor.

### 3.3. Why Is `min_gram=1` Often Too Noisy?

Single-character n-grams emit terms like `a`, `b`, and `c`. These terms appear across huge numbers of documents, carry very low discrimination, and match far too broadly. For autocomplete, it is usually better to start at `min_gram=2` or higher **when business requirements allow**; languages, abbreviations, short brand names, or product codes should be evaluated on real data.

Increasing `max_gram` supports longer queries, at the cost of more tokens and indexing work. With very long words and wide gram ranges, overhead can grow substantially.

## 4. Separating Index Analyzer and Search Analyzer

A common design is:

- **At index time:** emit prefix/substring tokens using n-gram or edge n-gram.
- **At search time:** analyze input with a standard tokenizer and normalization, **without** chopping the entire query into dozens of grams.

Why: if both documents and queries expand into huge numbers of tokens, a simple query can match scattered grams, creating noisy results and making Boolean logic, phrase semantics, and `_score` hard to control.

Elasticsearch allows specifying **`analyzer`** for indexing and **`search_analyzer`** for searching on a `text` field.

~~~json
{
  "type": "text",
  "analyzer": "title_edge_index",
  "search_analyzer": "title_search"
}
~~~

This pattern is **not mandatory** for every system. To match mid-word substrings longer than `max_gram`, you may sometimes need a query-time n-gram analyzer, another strategy, or multiple fields, tested carefully for accuracy and cost. Do not assume a non-n-gram `search_analyzer` will automatically match arbitrarily long substrings inside an n-gram field.

### 4.1. Normalization Must Be Consistent

If indexing uses `lowercase`, search must also use `lowercase`. If Vietnamese diacritic stripping is needed, evaluate `asciifolding` on both analysis paths and against business data. Stripping diacritics increases recall while merging words with distinct meanings; not every Vietnamese search product should strip diacritics across the board.

For Vietnamese Unicode strings such as `"điện thoại"`, tokenization, tone marks, NFC/NFD normalization, and normalizer rules can all influence output. **Never predict exact tokens by eye**; inspect real inputs with the Analyze API, including diacritics, digits, hyphens, and abbreviations.

## 5. Lab: Creating Three Fields for Three Search Needs

Practice on a test index named `catalog-grams-lab`. We maintain:

1. `title`: normal text for full-text search and scoring.
2. `title.prefix`: multi-field using **edge n-gram** for word-prefix autocomplete.
3. `title.contains`: multi-field using **n-gram** for matching substrings inside words.

This lets the application choose a field according to **the searcher's intent** rather than replacing all `title` analysis with n-grams.

### Step 1. Create the Index with Custom Analyzers

~~~http
PUT /catalog-grams-lab
Content-Type: application/json

{
  "settings": {
    "index": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "max_ngram_diff": 8
    },
    "analysis": {
      "filter": {
        "title_edge_filter": {
          "type": "edge_ngram",
          "min_gram": 2,
          "max_gram": 10
        },
        "title_middle_filter": {
          "type": "ngram",
          "min_gram": 3,
          "max_gram": 5
        }
      },
      "analyzer": {
        "title_search": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "title_edge_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "title_edge_filter"]
        },
        "title_ngram_index": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "title_middle_filter"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "title_search",
        "fields": {
          "prefix": {
            "type": "text",
            "analyzer": "title_edge_index",
            "search_analyzer": "title_search"
          },
          "contains": {
            "type": "text",
            "analyzer": "title_ngram_index",
            "search_analyzer": "title_search"
          }
        }
      },
      "category": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

**Configuration explanation:**

- `title_edge_filter`: generates 2-to-10-character prefixes for **each token split by the `standard` tokenizer**.
- `title_middle_filter`: generates 3-to-5-character n-grams on tokens, enabling matches inside words.
- `title_search`: normalizes search terms at whole-word level and lowercases.
- `title.prefix` and `title.contains`: **two multi-fields of the same `title` value**, each with its own inverted index; they do not require separate JSON fields in the document.
- `number_of_replicas: 0`: suitable only for a single-node lab, **not a production default**.
- `index.max_ngram_diff: 8`: permits the `10 - 2 = 8` span on the edge n-gram filter. Omitting it when the span exceeds the version's default limit causes index creation to fail.

Avoid cranking `max_ngram_diff` up very high just to silence validation errors: wider gram ranges drive up tokens and resource costs. In real systems, benchmark on small datasets before rolling out to large indexes.

### Step 2. Inspect Live Tokens with the Analyze API

~~~http
POST /catalog-grams-lab/_analyze
Content-Type: application/json

{
  "analyzer": "title_edge_index",
  "text": "Tai nghe Bluetooth"
}
~~~

Expected prefixes for `Tai`, `nghe`, and `Bluetooth`:

~~~text
tai       -> ta, tai
nghe      -> ng, ngh, nghe
bluetooth -> bl, blu, blue, bluet, blueto, ...
~~~

For n-gram:

~~~http
POST /catalog-grams-lab/_analyze
Content-Type: application/json

{
  "analyzer": "title_ngram_index",
  "text": "Bluetooth"
}
~~~

Generated slices include `blu`, `lue`, `uet`, `eto`, `too`, `oot`, `oth`, `blue`, `toot`, `tooth`, and more. They may not appear in the exact human-listed order; inspect `token`, `position`, `start_offset`, and `end_offset` from the API to understand them accurately.

Check the search analyzer:

~~~http
POST /catalog-grams-lab/_analyze
Content-Type: application/json

{
  "analyzer": "title_search",
  "text": "Tai ng"
}
~~~

Expected output is `tai` and `ng`, rather than a full set of query grams. This is why a `match` query can look up the indexed prefixes directly.

### Step 3. Index Sample Documents

~~~http
PUT /catalog-grams-lab/_doc/p-1?refresh=wait_for
Content-Type: application/json

{
  "title": "Tai nghe Bluetooth",
  "category": "audio",
  "updated_at": "2026-11-29T10:00:00Z"
}
~~~

~~~http
PUT /catalog-grams-lab/_doc/p-2?refresh=wait_for
Content-Type: application/json

{
  "title": "Bàn phím không dây",
  "category": "accessory",
  "updated_at": "2026-11-29T10:01:00Z"
}
~~~

~~~http
PUT /catalog-grams-lab/_doc/p-3?refresh=wait_for
Content-Type: application/json

{
  "title": "Loa Bluetooth mini",
  "category": "audio",
  "updated_at": "2026-11-29T10:02:00Z"
}
~~~

`refresh=wait_for` makes writes searchable immediately for the lab. For large bulk indexing, do not wait for refresh on each document; tune to your workload.

### Step 4. Autocomplete with Edge N-gram

~~~http
GET /catalog-grams-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title.prefix": {
        "query": "tai ng",
        "operator": "and"
      }
    }
  }
}
~~~

On the sample data, the result is expected to include `p-1` because the search analyzer produces `tai` and `ng`, both present in the indexed prefix tokens.

**Known limitation:** `match` with `operator: "and"` only requires all terms to appear; **it does not enforce word order or a contiguous phrase**. If autocomplete must match the start of the whole phrase or enforce multi-word order, test `match_phrase_prefix`, `search_as_you_type`, or a custom query design.

### Step 5. Mid-Word Substring Search with N-gram

~~~http
GET /catalog-grams-lab/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title.contains": {
        "query": "tooth"
      }
    }
  }
}
~~~

Since `tooth` is a 5-character slice of `Bluetooth` and the index stores n-grams up to 5 characters, this query returns `p-1` and `p-3`.

**Counter-example:** querying `"etooth"` (6 characters) while `max_gram=5`. With `search_analyzer: title_search`, the term `etooth` does not exist in the n-gram inverted index, so a simple `match` query on `title.contains` **cannot find it**, even though the original string contains that substring.

This is a key trade-off: supporting arbitrary-length substrings requires rethinking the analyzer/query, using another strategy, or combining additional fields. Raising `max_gram` without limit is not a scalable performance solution.

### Step 6. Combining Full-Text and Autocomplete to Control Scoring

Usually, documents matching complete full-text terms should rank above partial prefix matches used for recall:

~~~http
GET /catalog-grams-lab/_search
Content-Type: application/json

{
  "query": {
    "multi_match": {
      "query": "bluetooth",
      "fields": [
        "title^4",
        "title.prefix"
      ],
      "type": "best_fields"
    }
  }
}
~~~

This is only an **initial boosting pattern**: `^4` is an illustrative weight, not a universal optimum. Because n-grams and edge n-grams alter term statistics and field lengths, BM25 scores across multi-fields **do not map directly to business relevance**. Evaluate with query suites, click/relevance labels, top-k quality, and live latency.

## 6. Why Do Many Grams Increase Index Size?

Each gram adds overhead to one or more structures:

- **Term dictionary:** more distinct terms to track.
- **Postings:** which documents contain each term, potentially along with frequencies, positions, and offsets depending on field settings.
- **Segment files:** more data for Lucene to write, refresh, read, and merge.
- **Memory/caches:** large queries, searchers, segment structures, and metadata can raise heap and OS page-cache pressure.
- **Indexing CPU and I/O:** turning few input tokens into many output tokens multiplies analysis and inverted-index write work.

~~~mermaid
flowchart TD
    A["Many documents with title"] --> B["ngram / edge_ngram analyzer"]
    B --> C["Many tokens per title"]
    C --> D["Larger term dictionary + postings"]
    D --> E["Larger segments, disk, snapshots, and merges"]
    C --> F["Higher indexing / refresh CPU"]
    D --> G["Changed search / cache / relevance costs"]
~~~

Final byte size does not grow strictly proportionally with token count because Lucene compresses and shares structures across terms and postings. On the other hand, n-grams of the same product name can add **many positions, duplicate tokens, and subfields**, so actual growth depends on data distribution. **Always measure rather than predicting production storage costs solely from a token formula.**

### 6.1. Multi-Fields Carry Real Cost

In the lab, `title`, `title.prefix`, and `title.contains` are three **distinct indexing paths** for the same JSON value. Even though documents send `title` once, Elasticsearch builds three separate token sets and index structures according to their respective analyzers.

Multi-fields are powerful for supporting multiple search modes, but **they are not free in disk or CPU**. If the business only needs prefix autocomplete, do not blindly add `title.contains` to every index.

### 6.2. Why Can N-grams Create Noisy Results?

For instance, `"camera"` and `"camper"` share several short grams despite having completely different meanings. Matching a couple of grams does not guarantee a relevant result. If the search analyzer also emits many grams and the query uses OR semantics, documents can match scattered short slices, driving precision down.

Other ranking pitfalls:

1. Common grams have **low IDF**, reducing term discrimination.
2. Long words emit many tokens, distorting field length/frequency and BM25 compared to normal `text` fields.
3. Grams at unrelated positions can match without guaranteeing a **contiguous substring** if the query generates multiple tokens.
4. Top-k results can be crowded out by documents containing many overlapping slices that do not match user intent.

Therefore, separate **retrieval** (candidate generation) from **ranking** (picking useful results). Use prefix/n-gram fields for recall, combined with standard full-text fields and business signals for ranking.

## 7. Measuring Cost: Comparing Standard, Edge, and N-gram Indexes

For reliable evaluation, run three configurations against **the exact same document set and query workload**:

| Config A | Config B | Config C |
| --- | --- | --- |
| `title` with normal analyzer | `title` + `title.prefix` edge n-gram | `title` + `title.contains` n-gram |
| Baseline for index size, search latency, and relevance | Measures incremental cost of autocomplete | Measures incremental cost of infix search |

Keep the experiment controlled:

- Same Elasticsearch/Lucene version, hardware, shard count, replicas, environment, and dataset.
- Same `_source` fields and unrelated settings; avoid mixing compression or replica differences into the comparison.
- Same Bulk API pipeline, batch size, refresh interval, and measurement timing.
- Same representative query set: short words, long prefixes, mid-word substrings, accented/unaccented Vietnamese, popular and rare products.
- Same measurement methodology for p50, p95, p99 latency, indexing throughput, heap, CPU, disk, and top-k accuracy.

### 7.1. Inspection APIs

~~~http
# Primary store size (excluding replicas)
GET /_cat/indices/catalog-grams-lab?v&h=index,docs.count,pri.store.size,store.size

# Segment, index, and store stats
GET /catalog-grams-lab/_stats/store,segments,indexing,merge,refresh

# Inspect declared fields and analyzers
GET /catalog-grams-lab/_mapping
GET /catalog-grams-lab/_settings?filter_path=*.settings.index.analysis,*.settings.index.max_ngram_diff

# Analyze tokens for a sample phrase
POST /catalog-grams-lab/_analyze
Content-Type: application/json

{
  "analyzer": "title_edge_index",
  "text": "Tai nghe Bluetooth"
}
~~~

`pri.store.size` is useful when comparing one primary copy of the data; `store.size` includes replicas if configured. The lab sets `number_of_replicas=0`, whereas production typically has replicas and different storage footprints. Metrics shift while background segment merges run, so take measurements after bulk ingestion and merges settle into a relatively steady state.

### 7.2. Reading Measurements Properly

Do not look at a single MB figure:

1. **Storage:** calculate `primary_store_bytes / document`, comparing against the baseline and subfields.
2. **Write throughput:** documents/second and CPU/disk load during ingestion.
3. **Search latency:** p95/p99 for prefix, substring, and full-text queries.
4. **Quality:** how many queries surface relevant results in top 5 / top 10.
5. **Background operations:** refresh, merge, shard recovery, and snapshot duration.
6. **Operations:** shard count, replicas, retention, and monthly data growth.

Seeing a handful of queries respond quickly on 10 documents is **nowhere near enough** to conclude n-grams will scale to tens of millions of documents.

## 8. Tuning Configuration to Reduce Costs

| Decision | Positive Effect | Risk / Trade-Off |
| --- | --- | --- |
| Use **edge n-gram** when only prefix matching is needed | Far fewer grams than full n-grams | Cannot match arbitrary mid-word infixes |
| Increase `min_gram` | Fewer short tokens, less noise | Misses 1–2 character queries |
| Decrease `max_gram` | Fewer long tokens and lower indexing cost | Query tokens longer than `max_gram` may miss the gram field |
| Add grams only to required fields | Reduces overall storage and CPU | Requires field-aware query routing |
| Keep the original `text` field | Preserves standard full-text/relevance scoring | Adds multi-field storage cost |
| Use a non-gram search analyzer | Fewer query tokens, easier to control | Does not automatically match arbitrary long slices on bounded n-gram fields |
| Constrain queries and user input | Avoids overly broad/expensive queries | Must balance UX against search requirements |
| Measure on real data | Data-driven decisions | Effort to build benchmarks |

### 8.1. `max_gram` and Queries Longer Than the Limit

A common trap: indexing emits grams up to 5 characters, while the search analyzer sends the 9-character token `"bluetooth"`. If the field stores only 3–5 grams and **does not retain the full original term**, a standard `match` query for the 9-character token **has no matching term** in the gram field.

Options to evaluate:

- Retain a **standard `text` multi-field** to match complete long words.
- Increase `max_gram` within bounds and re-measure storage.
- Consider a search-side slicing/semantic mechanism, while avoiding false positives and validating ranking.
- Use `prefix`, `match_phrase_prefix`, or specialized field types if only prefix matching is truly needed.

**Do not treat `max_gram` simply as "the maximum query length" in all cases:** matching also depends on the tokenizer, analyzer, query type, and other participating fields.

### 8.2. Normalization and Vietnamese Diacritics

Users may type `"dien thoai"` while indexed data has `"điện thoại"`. To support unaccented matching, you can test a multi-field analyzed with consistent steps such as `lowercase` and `asciifolding`. However:

- Diacritic folding can cause **semantic collisions**: words differing only by tone marks merge into the same term.
- Abbreviations, brand names, SKUs, version numbers, and hyphens follow different rules.
- N-grams generated **after normalization** differ from n-grams generated before it; filter order must be intentional.
- Test suites must cover accented, unaccented, mis-accented, uppercase, distinct Unicode normal forms, and multi-syllable compound words.

Inspect every case with `_analyze` and consider retaining both an exact-analysis field and a recall-oriented field.

### 8.3. When Should N-grams Be Added to a Field?

Add them only after clearly answering:

1. Do users need to match **word starts**, **phrase starts**, **mid-word substrings**, or **suggestions from a curated list**?
2. Can standard full-text / `match_phrase_prefix` or `search_as_you_type` handle it first?
3. Must 1-character queries be supported? Can the UI enforce a minimum input length before sending requests?
4. Which exact fields must be grammed? Does every field of every index actually need it?
5. What percentage increase in disk usage and indexing latency above baseline is acceptable?

Pragmatic rule: **choose the approach that generates the fewest tokens while still meeting search goals**.

## 9. Alternative Solutions

N-gram and edge n-gram are not the only tools for autocomplete or substring retrieval.

| Need | Consider Before or Alongside N-grams | Notes |
| --- | --- | --- |
| Typing start of word / phrase | `search_as_you_type`, `match_phrase_prefix`, edge n-gram | Differ in index structure, word order, and cost |
| Suggesting curated phrases | **Completion suggester** | Suited for weighted suggestions, not general substring search |
| Prefix match on a short keyword | `prefix` query, `index_prefixes` where appropriate | Requires benchmarking; does not handle multi-word analysis |
| Wildcard queries on logs / machine codes | `wildcard` field or bounded wildcard queries | Cost varies by pattern, data distribution, and mapping |
| Typos of a few characters | **Fuzzy query** or `match` with `fuzziness` | N-grams are not edit distance |
| Synonyms / semantic matching | Synonyms, semantic/vector search, or hybrid | Not the primary job of n-grams |
| Exact SKU / ID lookup | `keyword`, normalizer, or dedicated branch | Avoid shredding identifiers into grams unnecessarily |

### 9.1. `search_as_you_type` for Multi-Word Queries

The **`search_as_you_type`** mapping type automatically creates subfields supporting partial-phrase typing. Example:

~~~http
PUT /catalog-sayt-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "title": {
        "type": "search_as_you_type"
      }
    }
  }
}
~~~

After indexing documents into `title`, you can query using `bool_prefix`:

~~~http
GET /catalog-sayt-lab/_search
Content-Type: application/json

{
  "query": {
    "multi_match": {
      "query": "tai ng",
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

Here `_2gram` and `_3gram` are subfields storing **word shingles** (token n-grams), not 2/3-character substrings. `search_as_you_type` also maintains an index-prefix structure for compatible queries. Test against real data and word-order requirements rather than assuming it behaves identically to a custom edge n-gram analyzer.

### 9.2. `match_phrase_prefix` Without Pre-Generating Lots of Grams

With `title` analyzed by a normal analyzer:

~~~http
GET /catalog-grams-lab/_search
Content-Type: application/json

{
  "query": {
    "match_phrase_prefix": {
      "title": {
        "query": "tai ng"
      }
    }
  }
}
~~~

This query applies prefix matching to the last token in the phrase using `title`'s existing term dictionary. It enforces word order and expands prefixes at query time; it is **not automatically** faster than edge n-gram under every workload, but it is a useful baseline before paying high index-time storage costs.

## 10. Operations, Tuning, and Java/Spring Data Integration

### 10.1. Analyzers Are Part of the Schema

Mappings and analyzers are versioned design choices. Once data is indexed, **changing the index analyzer of an existing field usually cannot rewrite old tokens in place**. Whenever changing `min_gram`, `max_gram`, filter order, or normalization, the safe approach is usually:

~~~mermaid
flowchart LR
    A["Index v1: old analyzer"] --> B["Create index v2 with new analyzer"]
    B --> C["Reindex data and verify _analyze"]
    C --> D["Compare relevance, store size, latency"]
    D --> E["Sync write deltas during reindex"]
    E --> F["Controlled read/write alias cutover"]
~~~

Remember that `_reindex` **does not automatically copy full settings, mappings, or aliases** from source to destination; create the new index with the right schema first. Aliases switch the logical target atomically, **but do not automatically synchronize concurrent document updates**. Plan a brief write pause, CDC/outbox replay, or controlled dual-writes to avoid lost updates.

### 10.2. Tuning Goes Beyond Index Size

When introducing n-grams, monitor:

- **Indexing throughput** and bulk request latency.
- **Refresh/merge** duration, segment count, and I/O pressure.
- **Primary/replica size**, snapshot duration, and shard recovery time.
- **Heap, CPU, filesystem cache**, query speed, and queued requests.
- **User query characteristics:** length, query rate, p95/p99 latency, errors/timeouts.
- **Relevance:** precision/recall, click-through, or human relevance evaluations.

If heavy gram counts bloat shards, do not simply add more shards to mask the issue. Fix the root cause in analyzers and fields first; adding shards adds cluster metadata and query coordination overhead.

### 10.3. Express Clear Semantics in Java/Spring Applications

Java or Spring Data Elasticsearch applications should separate APIs by intent:

- **Full-text search:** target `title` with standard text-analyzed queries.
- **Autocomplete:** target `title.prefix` or a `search_as_you_type` field as designed.
- **Substring search:** target `title.contains` only when genuinely required and with length/quality guardrails.
- **Filtering/aggregation:** use `keyword`, numeric, or date fields; never blindly aggregate on n-gram fields.

Example using the **Elasticsearch Java API Client** (assuming `client` and DTO `ProductDoc` exist):

~~~java
var result = client.search(s -> s
        .index("catalog-grams-lab")
        .query(q -> q.match(m -> m
            .field("title.prefix")
            .query("tai ng")
            .operator(co.elastic.clients.elasticsearch._types.query_dsl.Operator.And)
        )),
    ProductDoc.class
);
~~~

This snippet illustrates a `match` query on a multi-field; exact imports depend on your Java API Client version. With Spring Data Elasticsearch, build the equivalent Query DSL via your version's API and execute it through `ElasticsearchOperations` or the client. **Never rename a field in the mapping while forgetting to update dependent queries, DTOs, or reports.**

UI inputs should enforce minimum query length, debouncing, cancellation of stale in-flight requests as the user types, and sensible caching. These reduce query load, **not substitute** for proper analyzer and index structure choices.

## 11. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Index creation fails on gram range | `max_gram - min_gram` exceeds `index.max_ngram_diff` | Narrow the gram range or adjust the setting deliberately |
| Long single-word query misses edge/n-gram field | Index only stores grams up to `max_gram`; query analyzer keeps full token | Retain a full-text field or redesign query/analyzer |
| Typing one character returns too many hits | `min_gram=1`, overly frequent terms | Raise UI min length and `min_gram` if appropriate |
| Index size explodes after adding autocomplete | Grams enabled on too many fields or overly wide gram range | Limit fields, lower `max_gram`, re-measure |
| Mid-word substring query fails | Using `edge_ngram` instead of `ngram` | Use a dedicated infix field or another strategy |
| Unaccented query misses accented words | Inconsistent index/search normalization | Check `_analyze`, test controlled folded field |
| Many irrelevant documents returned | Short grams; query tokenized into unrelated loose terms | Tune query, raise min length, boost full-text field |
| Autocomplete ignores word order | Using `match` with `operator: and` | Use an approach with phrase/order semantics |
| Search slow despite modest document count | Many multi-fields/grams, merges, or expanded queries | Inspect segment stats, query profile, and primary store size |
| New analyzer does not apply to old docs | Mapping/analyzer changed without reindexing | Create a new index, reindex, and switch alias |

### 11.1. Short Debugging Workflow

1. **Check mapping:** which `analyzer` and `search_analyzer` are configured on the field?
2. **Run `_analyze`:** what are the actual index-time and search-time tokens?
3. **Check query type:** `match`, `term`, `prefix`, `bool_prefix`, or `match_phrase_prefix`?
4. **Check gram limits:** is the query token longer than `max_gram`?
5. **Inspect system metrics:** store size, segments, index/search latency, and CPU load.
6. **Review relevance:** which real examples dropped out of top-k, and why?

Avoid piling on new grams before pinpointing whether the bug lies in **index analysis**, **query analysis**, source data, or relevance evaluation.

## 12. Self-Check Exercises

1. For the token `"search"` with `min_gram=2` and `max_gram=3`, list all n-grams and edge n-grams. Why do their counts differ?
2. Calculate the gram count using the formula for a 12-character token with `min_gram=3` and `max_gram=6`. Compare with edge n-gram over the same range.
3. A store app only needs typing `"blu"` to find `"bluetooth"`. Should you start with edge n-gram or n-gram? What options require no custom gram config?
4. Why can `"tooth"` on `title.contains` match `"Bluetooth"`, while `"etooth"` fails to match when `max_gram=5` and a normal search analyzer is used?
5. Run the Analyze API on `"Điện thoại"`, `"dien thoai"`, `"USB-C"`, and `"X100"`. Comment on tokenization, Vietnamese diacritics, and normalization choices.
6. Why can configuring n-grams at both index time and search time raise false positives? Find two unrelated words that share multiple grams.
7. A 20-million-product index balloons in size after adding three n-gram multi-fields. Propose a benchmark plan isolating `_source`, shards/replicas, segment merges, and inverted index costs.
8. When changing `min_gram`/`max_gram` in production, why aren't editing a settings file and calling refresh enough to rewrite old tokens?
9. Compare `match_phrase_prefix`, `search_as_you_type`, edge n-gram, and completion suggester in terms of query semantics, index size, and practical usage.
10. A search page needs full-text search, autocomplete, and exact SKU lookup simultaneously. Design separate field mappings and queries instead of applying n-grams everywhere.

## 13. Summary

**N-gram** generates contiguous character slices at multiple positions, fitting certain **mid-word substring** tasks while rapidly increasing token counts. **Edge n-gram** generates only token prefixes, making it usually far more efficient for **word-prefix autocomplete**. Both impact indexing throughput, inverted index size, merges, search performance, and relevance scoring.

Good design separates the **index analyzer** from the **search analyzer**, verifies tokens with `_analyze`, sets `min_gram`/`max_gram` deliberately, retains a standard full-text field when needed, and benchmarks against `search_as_you_type`, `match_phrase_prefix`, or completion suggesters. Base final decisions on **result quality, p95/p99 latency, and measured storage growth**, not merely whether a single lab query returns hits.

### References

- [Elasticsearch – N-gram tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-ngram-tokenizer)
- [Elasticsearch – Edge n-gram tokenizer](https://www.elastic.co/docs/reference/text-analysis/analysis-edgengram-tokenizer)
- [Elasticsearch – N-gram token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-ngram-tokenfilter)
- [Elasticsearch – Edge n-gram token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-edgengram-tokenfilter)
- [Elasticsearch – Index and search analysis](https://www.elastic.co/docs/manage-data/data-store/text-analysis/index-search-analysis)
- [Elasticsearch – Search-as-you-type field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type)
- [Elasticsearch – Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)
