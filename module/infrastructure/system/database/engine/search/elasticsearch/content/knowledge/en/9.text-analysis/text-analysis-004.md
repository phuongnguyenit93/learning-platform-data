# Built-In Analyzers and Selection Criteria

## 1. Why Does Analyzer Choice Directly Affect Search Quality?

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch is used to index and search documents, build mappings, execute Query DSL queries, tune relevance scoring, run aggregations, perform vector search, and connect with Java or Spring Data Elasticsearch. When data contains text, the **analyzer** determines which *terms* Elasticsearch turns a character string into for storage in the Lucene inverted index and for processing full-text queries.

For example, a user searches `"running shoes"` while the product title is `"Running Shoes for Women"`. One analyzer may lowercase letters; another also removes stop words or stems `running` to `run`. For a product code `"RUN-2026-A"`, arbitrarily splitting it into `run`, `2026`, and `a` can destroy the semantics of **an intact identifier**. Therefore, choosing an analyzer must be based on **the data type and how users search**, not on which analyzer name sounds more powerful.

After this lesson, you will be able to:

1. Explain the **character filter → tokenizer → token filter** flow and the difference between `text` and `keyword`.
2. Compare built-in analyzers: `standard`, `simple`, `whitespace`, `stop`, `keyword`, `pattern`, `fingerprint`, and **language analyzers**.
3. Use `_analyze` to inspect tokens, offsets, and positions; reason about their impact on `match`, `match_phrase`, and `term` queries.
4. Select analyzers for English, Vietnamese, identifiers, machine-generated data, and near-duplicate record detection.
5. Apply analyzers in mappings, test on a dedicated index, verify both recall and precision, and know when a custom analyzer or reindexing is required.

**Practice scope:** Requires Elasticsearch with REST API access and an account permitted to create, inspect, and delete test indexes. Examples use **Kibana Dev Tools Console** syntax. The lab index is named `lab_text_analysis_004`; do not run write or delete commands against production indexes.

## 2. How Does an Analyzer Work?

An analyzer is built from three types of components:

| Component | Function | Examples |
| --- | --- | --- |
| **Character filter** (0 or more) | Modifies the character stream **before** tokenization; can transform or remove characters. | Strip HTML tags or replace a character pattern. |
| **Tokenizer** (exactly 1) | Splits text into tokens, assigning positions and offsets. | Split on Unicode word boundaries or spaces. |
| **Token filter** (0 or more) | Transforms, drops, or adds tokens in the configured order. | `lowercase`, `stop`, `stemmer`, `asciifolding`. |

```mermaid
flowchart LR
    A["Original string<br/>The QUICK runners!"] --> B["Character filters<br/>(if any)"]
    B --> C["Tokenizer"]
    C --> D["Token filters<br/>lowercase / stop / stemmer..."]
    D --> E["Terms used in Lucene index<br/>or queries"]
```

Analyzers run at **index-time** to generate terms for `text` fields and are normally also used at **search-time** to analyze full-text query strings. If both sides emit incompatible terms, the data may exist in the index while queries still fail to match.

Example:

- Indexing `running` with `standard` → typically produces the term `running`.
- Analyzing the query `running` with `english` → can produce the root term `run`.
- If you change only the query-side analyzer without reindexing content compatibly, querying `run` may **fail to match** the indexed term `running`.

A token in `_analyze` typically contains `token` (value), `position`, `start_offset` and `end_offset` (character boundaries), and `type`. These fields explain how phrase, proximity, and highlighting queries behave. **Token order and position** are not merely display details: removing stop words can leave position gaps that affect phrase queries.

## 3. Overview of Built-In Analyzers

Elasticsearch provides several analyzers ready to use without custom definitions. Key groups include:

| Analyzer | Primary Processing | When to Use | Common Pitfalls |
| --- | --- | --- | --- |
| `standard` | Splits on Unicode word segmentation rules, strips most punctuation, lowercases; **does not remove stop words by default** | Starting point for natural text across many languages | Lacks specialized word-segmentation dictionaries for all languages; does not stem automatically. |
| `simple` | Splits on **non-letter** characters, lowercases | Text where only letters matter and digits can be dropped | Codes with numbers, versions, or phone numbers lose critical parts. |
| `whitespace` | Splits on whitespace, **preserves case** and punctuation inside tokens | Data already separated by spaces where symbols must remain intact | `Quick` differs from `quick`; `error!` differs from `error`. |
| `stop` | Like `simple`, plus stop word removal; defaults to an **English** list | English content where dropping overly common words has been validated with measurements | Can drop important words in proper nouns, short phrases, or questions. |
| `keyword` | Keeps the **entire input string** as a single token, no default lowercasing | Testing whole-string handling inside the analyzer mechanism | For IDs/SKUs/tags, a **`keyword` field type** is usually the better choice. |
| `pattern` | Splits using a Java regular expression; defaults to `\W+` and lowercases | Machine-generated text with predictable delimiters | A bad regex can break codes or burn CPU; `_` is not split by the default `\W+`. |
| `fingerprint` | Normalizes, lowercases, ASCII-folds, sorts, deduplicates terms, and joins into **one token** | Generating fingerprints to group duplicate/similar candidates | Loses word order and term counts; unsuitable for normal full-text relevance. |
| **Language analyzers**, e.g. `english`, `french`, `german` | Language-specific token filter chains, usually with stop words and stemming | Content in a known language needing word-variant matching | Stemming/stop words can hurt precision; choosing the wrong language backfires. |

This built-in list does not mean every language has its own analyzer. **Elasticsearch does not provide a built-in language analyzer named `vietnamese`.** Vietnamese text should be tested carefully with `standard`, then evaluated with specialized word-segmentation/language analyzers or ingest-layer processing if higher accuracy on multi-syllable phrases is needed.

### 3.1. `standard`: The Default Choice for Natural Text

`standard` is the default analyzer for `text` fields when no other analyzer is declared. It uses Unicode word boundaries and lowercasing. For the text:

```text
The 2 QUICK Brown-Foxes
```

you can expect the tokens:

```text
[the, 2, quick, brown, foxes]
```

Key characteristics:

- Keeps `2` because numeric tokens carry meaning; `simple` and `stop` drop numeric characters.
- Keeps `the` because `standard` **does not strip stop words** by default.
- Does not turn `foxes` into `fox`; stemming requires a language analyzer or custom configuration.
- Lowercasing enables case-insensitive matching, **but does not strip Vietnamese diacritics**.

**When to choose:** titles, summaries, news, or mixed-language text needing a safe baseline when there is no evidence yet that a specialized analyzer performs better.

### 3.2. `simple`, `whitespace`, and `stop`: Three Easily Confused Choices

Suppose the input is:

```text
The 2 QUICK Brown-Foxes
```

Typical output:

| Analyzer | Expected Tokens | Why |
| --- | --- | --- |
| `simple` | `the`, `quick`, `brown`, `foxes` | Splits on numbers/hyphens and lowercases. |
| `whitespace` | `The`, `2`, `QUICK`, `Brown-Foxes` | Splits only at spaces; preserves case and `-`. |
| `stop` | `quick`, `brown`, `foxes` | Like `simple`, then removes `the` using the English stop word list. |

`whitespace` is especially misleading: "searchable by word" does not mean "case-insensitive". If a field is indexed with `whitespace` producing `QUICK`, a `quick` query analyzed with the same analyzer produces `quick` and will not match.

`stop` is not a good default for all languages. Song titles, company names, or very short titles can rely on stop words for their core meaning; removing them can produce empty queries or lower accuracy. When managing stop words, measure against real queries and consider domain/language-specific lists.

### 3.3. The `keyword` Analyzer vs. the `keyword` Field Type

The `keyword` analyzer takes `"RUN-2026-A"` and returns **a single token** `"RUN-2026-A"`. However, setting `analyzer: keyword` on a `text` field **does not turn it into a `keyword` field**. The `keyword` mapping type has indexing structures, doc values, and term-level query/aggregation behavior tailored for exact values.

Data examples:

- `sku`, `order_id`, `country_code`, `status`, tags, emails used for exact filtering → consider a `keyword` field.
- `description`, `content`, product names needing word search → `text` field with an appropriate analyzer.
- A single title needing both full-text search and exact sorting/grouping → use a **multi-field**: `title` as `text` and `title.raw` as `keyword`.

To match `keyword` values **case-insensitively** at index level, consider a **normalizer** on the `keyword` field (e.g., lowercase), because a normalizer preserves a single value rather than splitting into multiple tokens. Do not configure `analyzer` directly on a `keyword` field the way you do on `text`.

### 3.4. `pattern`: Flexible When Delimiters Follow Clear Rules

The `pattern` analyzer defaults to splitting on `\W+` (sequences of **non-word** characters in Java regex) and lowercasing. For instance, `"ERROR-404|WARN"` typically becomes `[error, 404, warn]`.

However, `_` is a word character in that regex, so `"trace_id-123"` may become `[trace_id, 123]` instead of `[trace, id, 123]`. To split underscores too, write an explicit regex and **double-escape `\` in JSON**, such as `"\\W+|_"`. For structured IDs, splitting can also be undesirable; do not use `pattern` solely because a string contains delimiters.

Overly complex regular expressions can cause performance issues; constrain input sizes, verify necessity, and test against malformed or pathological data.

### 3.5. `fingerprint`: Specialized for Near-Duplicate Grouping

`fingerprint` normalizes tokens, typically ASCII-folding accented characters, deduplicating, sorting, and joining them into a single term. Two inputs:

```text
Blue red blue
red blue
```

can produce the same fingerprint:

```text
blue red
```

This helps suggest **duplicate candidates** even when word order differs. However, `"red blue"` and `"blue red"` may have different meanings in context; a fingerprint is not proof two records are identical. Furthermore, the analyzer has an output token length limit (`max_output_size`, defaulting to 255), beyond which it **emits no token**. Do not use `fingerprint` as the primary analyzer for fields needing relevance scoring or phrase search.

### 3.6. Language Analyzers: Choosing the Right Language and Assessing Loss

Analyzers such as `english` include stemming (for example, `running` can reduce to `run`) and an English stop word list. That improves matching across morphological variants, but it can also conflate words that should not be treated as equivalent in a given domain.

For multilingual data, options include:

- Clear language metadata exists → index into fields/indexes using the corresponding language analyzer.
- Mixed English/Vietnamese content or unknown language → start with `standard`, measure quality, and consider language detection/separation pipelines.
- Proper nouns, brands, technical codes → often need an additional `keyword` field or an unstemmed copy to avoid losing precision.

**For Vietnamese:** a "word" may consist of multiple space-separated syllables such as `"học máy"` or `"điện thoại"`. `standard` splits on Unicode boundaries but does not understand all Vietnamese compound words; splitting into individual syllables can increase irrelevant matches. Meanwhile, stripping diacritics via ASCII folding can merge `"ma"` and `"má"`, increasing recall while hurting precision. Therefore, build a Vietnamese evaluation query suite before choosing a specialized word segmenter, token synonyms, folding, or plugins.

## 4. Using `_analyze` to Observe Behavior Before Choosing

The `_analyze` API lets you test built-in analyzers **without creating an index**. Each example below is an independent request in Dev Tools Console:

```http
POST /_analyze
{
  "analyzer": "standard",
  "text": "The 2 QUICK Brown-Foxes"
}

POST /_analyze
{
  "analyzer": "simple",
  "text": "The 2 QUICK Brown-Foxes"
}

POST /_analyze
{
  "analyzer": "whitespace",
  "text": "The 2 QUICK Brown-Foxes"
}

POST /_analyze
{
  "analyzer": "stop",
  "text": "The 2 QUICK Brown-Foxes"
}
```

Test special cases:

```http
POST /_analyze
{
  "analyzer": "keyword",
  "text": "RUN-2026-A"
}

POST /_analyze
{
  "analyzer": "pattern",
  "text": "ERROR-404|WARN"
}

POST /_analyze
{
  "analyzer": "fingerprint",
  "text": "Blue red blue"
}

POST /_analyze
{
  "analyzer": "english",
  "text": "The runners are running quickly"
}

POST /_analyze
{
  "analyzer": "standard",
  "text": "Giày chạy bộ nữ cao cấp"
}
```

Inspect the `tokens` array in the response; for each token, check `token`, `position`, `start_offset`, and `end_offset`. Do not assert against the entire JSON response since other metadata can vary by version; in automated tests, assert only on token strings and the attributes actually critical to business logic.

To inspect the **component chain that executed** (tokenizer/token filters), try:

```http
POST /_analyze
{
  "analyzer": "english",
  "text": "The runners are running quickly",
  "explain": true
}
```

`explain: true` makes the response more verbose for pipeline debugging; do not enable it on every request in a live system.

### 4.1. Sample Output for Learner Verification

For the input `"The 2 QUICK Brown-Foxes"`, the basic token sets are typically:

```text
standard   → [the, 2, quick, brown, foxes]
simple     → [the, quick, brown, foxes]
whitespace → [The, 2, QUICK, Brown-Foxes]
stop       → [quick, brown, foxes]
```

These illustrative outputs use default analyzer settings. If an analyzer is reconfigured with custom stop words, patterns, or token filters, tokens will differ. Trust live `_analyze` results on your target cluster over memorizing a table.

### 4.2. Checking with curl from the Terminal

If not using Kibana, the example below sends a request to a **local HTTP** Elasticsearch node with basic auth, where `curl` prompts interactively for the password:

```bash
curl --silent --show-error --fail-with-body \
  -u elastic \
  -X POST "http://127.0.0.1:9200/_analyze" \
  -H "Content-Type: application/json" \
  --data-binary '{"analyzer":"standard","text":"The 2 QUICK Brown-Foxes"}'
```

On PowerShell, use `curl.exe` and adjust quote escaping rules as needed. For TLS-enabled Elasticsearch, use `https://` URLs and a trusted CA; do not skip certificate verification or record real passwords in shell history.

## 5. Selecting an Analyzer by Business Requirements

There is no single best analyzer for all data. Start from **what users search for** and **how right/wrong results are defined**:

| Requirement | Starting Choice | What Else to Test/Measure |
| --- | --- | --- |
| Vietnamese or multilingual product descriptions, articles, notes | `text` + `standard` | Compound words, typos, Vietnamese diacritics, synonyms, phrase search. |
| Long English articles with singular/plural and verb inflection | `text` + `english` | Is stemming/stopword removal wanted? Compare against `standard`. |
| Titles with many English brands and proper nouns | `text` + `standard`, optionally plus an `english` multi-field | Recall/precision balance; does stemming corrupt brand names? |
| SKUs, UUIDs, tags, statuses, category codes | **`keyword` field** | Is a lowercase normalizer or whitespace trimming needed? |
| Both exact match and full-text search on the same value | Multi-field `text` and `keyword` | `ignore_above`, sorting, `terms` aggregations, storage cost. |
| Pre-tokenized data preserving symbols and case | `whitespace` | Is case-sensitivity truly required? Does trailing punctuation cause misses? |
| Logs or machine-generated strings with fixed delimiters | `pattern` or specialized tokenizer | Delimiter rules, regex, `-`/`_` codes, performance. |
| Grouping duplicate candidates ignoring word order | `fingerprint` on a **dedicated field** | False positives, lost order, `max_output_size`, verifying candidates against source data. |
| Removing stop words in a specific language | `stop` or matching language analyzer | Stop word list, empty queries, proper nouns, short questions. |
| Vietnamese needing high-quality compound word segmentation | Try `standard` as baseline; evaluate specialized word segmenter | Multi-syllable words, slang, diacritics, place names, domain vocabulary, latency. |

**Practical selection process:**

1. **Classify the field:** natural language, proper noun, identifier, or machine-generated string. For identifiers, prefer `keyword` instead of trying to "tune" a full-text analyzer.
2. **Identify the language:** fixed language, multilingual, or unknown; identify domain terms that must be preserved intact.
3. **Define success criteria:** do users need exact code matches, fuzzy/near matches, or phrase search?
4. **Run `_analyze` on real data:** test short phrases, punctuation, Unicode characters, numbers, uppercase, accented Vietnamese, and edge cases.
5. **Evaluate on a labeled query set:** compare relevant result counts, ranking (relevance), zero-hit queries, and latency; avoid evaluating with a single sample sentence.
6. **Verify on a test index:** clean tokens in `_analyze` are not enough if Query DSL, mappings, multi-fields, and real scores fall short.

## 6. Hands-On: Different Analyses on the Same Data

This lab uses index `lab_text_analysis_004` with several `text` fields using different analyzers and a `keyword` field for SKU. Ensure this index does not already exist or contains only your own lab data; if the name is already used, choose a separate lab name and update all requests consistently. Run examples only in a learning environment.

### 6.1. Creating the Index with Explicit Mapping

```http
PUT /lab_text_analysis_004
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "title_whitespace": {
        "type": "text",
        "analyzer": "whitespace"
      },
      "title_english": {
        "type": "text",
        "analyzer": "english"
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "sku": {
        "type": "keyword"
      }
    }
  }
}
```

Configuration rationale:

- `title` is analyzed with `standard` for word search, while `title.raw` uses `keyword` for exact matching, sorting, and `terms` aggregations.
- `title_whitespace` intentionally skips lowercasing so we can observe its impact on queries.
- `title_english` handles English text and demonstrates stemming.
- `description` holds Vietnamese text using `standard` as a baseline.
- `sku` is an identifier: Elasticsearch stores it as `keyword` without splitting it into parts.
- `dynamic: strict` causes write requests to fail if payloads include undeclared fields, making typos easy to spot in the lab.

### 6.2. Indexing Two Documents with Fixed IDs

```http
PUT /lab_text_analysis_004/_doc/1?refresh=wait_for
{
  "title": "Quick Shoes 2026",
  "title_whitespace": "Quick Shoes 2026",
  "title_english": "Running shoes for women",
  "description": "Giày chạy bộ nam êm nhẹ",
  "sku": "RUN-2026-A"
}

PUT /lab_text_analysis_004/_doc/2?refresh=wait_for
{
  "title": "Quick Shoes Pro",
  "title_whitespace": "Quick Shoes Pro",
  "title_english": "Walking shoes for women",
  "description": "Giày đi bộ nữ chất lượng cao",
  "sku": "WALK-2026-B"
}
```

`refresh=wait_for` waits for a refresh so the write becomes searchable. If the index already existed with other documents, `_count`/`_search` results may differ from this example; in a freshly created lab, there are two documents with IDs `1` and `2`.

### 6.3. Inspecting Analyzers by Mapped Field

`POST /{index}/_analyze` with `field` runs the analyzer **declared on that field in the mapping**:

```http
POST /lab_text_analysis_004/_analyze
{
  "field": "title",
  "text": "Quick Shoes 2026"
}

POST /lab_text_analysis_004/_analyze
{
  "field": "title_whitespace",
  "text": "Quick Shoes 2026"
}

POST /lab_text_analysis_004/_analyze
{
  "field": "title_english",
  "text": "Running shoes for women"
}
```

Expect `title` to return lowercased tokens, while `title_whitespace` retains uppercase `Quick` and `Shoes`. `title_english` may strip stop word `for` and stem `running` to `run`. Inspect the actual output to see which tokens are present rather than guessing from field names.

### 6.4. Running Queries and Explaining Differences

**A. `standard` is typically case-insensitive:**

```http
GET /lab_text_analysis_004/_search
{
  "query": {
    "match": {
      "title": "QUICK"
    }
  }
}
```

Expected to return **2 documents** because `title` indexed `quick` and the query `QUICK` is also lowercased to `quick`.

**B. `whitespace` preserves case:**

```http
GET /lab_text_analysis_004/_search
{
  "query": {
    "match": {
      "title_whitespace": "quick"
    }
  }
}

GET /lab_text_analysis_004/_search
{
  "query": {
    "match": {
      "title_whitespace": "Quick"
    }
  }
}
```

Without an analyzer override or extra data, querying `quick` is expected to return **0 hits**, whereas `Quick` returns **2 hits**. This shows that analyzer choice affects queries as well as ingestion.

**C. `english` applies stemming:**

```http
GET /lab_text_analysis_004/_search
{
  "query": {
    "match": {
      "title_english": "run"
    }
  }
}
```

With the default `english` language analyzer, document `1` containing `Running` usually matches the query `run` after stemming; document `2` containing `Walking` does not match. This illustrates increasing morphological recall, not a guarantee that all synonyms are found.

**D. SKU requires exact matching with a `term` query:**

```http
GET /lab_text_analysis_004/_search
{
  "query": {
    "term": {
      "sku": "RUN-2026-A"
    }
  }
}

GET /lab_text_analysis_004/_search
{
  "query": {
    "term": {
      "sku": "run-2026-a"
    }
  }
}
```

Without a normalizer or case-insensitive query option configured, the exact-case query returns document `1`, while the lowercase query will not match. Do not use `match` with an arbitrary analyzer to pretend a SKU is natural language text.

**E. Retrieving exact values from a multi-field:**

```http
GET /lab_text_analysis_004/_search
{
  "size": 0,
  "aggs": {
    "by_title": {
      "terms": {
        "field": "title.raw",
        "size": 10
      }
    }
  }
}
```

`title.raw` is not for full-text ranking, but for grouping and sorting on the **verbatim title string**. The two documents are expected to produce two separate buckets. This is why multi-fields are usually more practical than trying to force one analyzer to serve every query pattern.

### 6.5. Checking Results and Mapping APIs

```http
GET /lab_text_analysis_004/_mapping

GET /lab_text_analysis_004/_count

GET /lab_text_analysis_004/_settings?include_defaults=true
```

Verify `mappings.properties.title.analyzer`, `title.fields.raw.type`, and `title_whitespace.analyzer`. Other default settings may appear in the response even if you did not declare them explicitly.

Once you confirm the index **contains only this lab data** and you have finished the exercises:

```http
DELETE /lab_text_analysis_004
```

`DELETE` deletes the entire lab index and its mapping, not just the two documents. Never use wildcards when cleaning up, and never delete node data directories or Docker volumes. To rerun, recreate the index starting from section 6.1.

## 7. Index Analyzers, Search Analyzers, and Configuration Changes

### 7.1. Why Do Both Stages Need to Align?

A `text` field can configure:

- `analyzer`: analyzes content **at index time**.
- `search_analyzer`: analyzes search query strings where supported; if omitted, it usually defaults to the field's `analyzer`.
- `search_quote_analyzer`: certain phrase/quoted-text query contexts can use a separate analyzer.

By default, keep index-time and search-time analyzers token-compatible. They may deliberately differ in special cases (such as synonym or stop-word management), but phrase queries and relevance must be verified. An `analyzer` parameter inside a `match` query overrides the analyzer used to analyze that specific query.

For instance, setting `analyzer: "standard"` and `search_analyzer: "english"` only makes sense if you accept the risk that stemmed query tokens **do not exist** in the older inverted index. Do not configure two different analyzers merely hoping to make queries "smarter".

### 7.2. When Is a New Index Needed?

An analyzer is part of how Lucene generates terms at **index time**. Once a field contains data, changing the field's index-time `analyzer` usually **cannot be done in place** to rewrite already-indexed terms. The standard procedure when a change is needed is:

1. Create a new index with the right mapping and analyzers, including multi-fields and settings.
2. Reindex data from the source (or re-ingest from the source of truth) to generate terms under the new analyzer.
3. Compare data, queries/scores, latency, document counts, and aggregation outputs.
4. Perform a controlled cutover of read/write aliases or application routing; handle concurrent writes during migration.
5. Keep the old index until rollback is no longer needed, then delete it according to plan.

Certain **search-time** parameters can be updated independently according to your Elasticsearch version's rules, but doing so **does not** cause Lucene to regenerate index-time terms. Editing an index template also only affects indexes or backing indexes created afterward, not segments of existing indexes.

### 7.3. When Do You Need a Custom Analyzer?

Built-in analyzers are a starting point. If none meets your needs, you can construct a `custom` analyzer from character filters, a tokenizer, and token filters, such as:

```http
PUT /lab_text_custom_004
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    },
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "folded_text"
      }
    }
  }
}

POST /lab_text_custom_004/_analyze
{
  "analyzer": "folded_text",
  "text": "Điện thoại thông minh"
}
```

**Note:** This example illustrates configuration mechanics; ASCII folding can erase Vietnamese diacritic distinctions, so **use it only after evaluating effectiveness**. It does not automatically segment Vietnamese compound words into optimal semantic units.

If you run this extra example, clean up **that specific index**:

```http
DELETE /lab_text_custom_004
```

To preserve both accented and unaccented search, consider multi-fields or weighted multi-field query strategies rather than forcing folding across all data.

## 8. Quality and Performance Evaluation Criteria

Choose analyzers by measurement, not just by inspecting one token string:

| Criterion | Question to Check | Signs of a Problem |
| --- | --- | --- |
| **Precision** | Are top-ranked results genuinely relevant? | Fingerprint/stopword/folding/stemming pushes too many irrelevant documents to the top. |
| **Recall** | Are documents that should match being missed? | Case mismatch, unexpected Vietnamese compound splitting, query/index analyzer mismatch. |
| **Phrase/proximity** | Do exact-phrase and positional queries work? | Token splitting, stop-word removal, or shifted positions produce surprising phrase results. |
| **Exact match** | Do SKUs, order IDs, and status codes match exactly? | Using `text` with a code-splitting analyzer causes false matches or misses. |
| **Sorting/aggregation** | Do you need exact-value grouping or sorting? | Using `text` without a `keyword` multi-field; wrong data type. |
| **Index size and ingest speed** | How many terms and subfields does the analyzer generate? | Higher CPU/IO and disk usage on fields rarely queried. |
| **Search latency** | Do the query analyzer and Query DSL generate too many terms/candidates? | Slow queries, excessive tokens from synonyms/expansions, unoptimized filters. |
| **Stability** | Do results shift significantly across analyzer/version changes? | Ranking shifts silently without a query evaluation suite to catch regressions. |

For English/Vietnamese corpora, prepare a small labeled set: queries, exact relevant documents, near-relevant documents, and irrelevant documents. Compare top-k, MRR/nDCG, or appropriate metrics while tracking **zero-hit** queries, P95 latency, and index size. An analyzer that improves one query while degrading most others is rarely a good trade-off.

**Relevance scoring** is also affected by analyzers: BM25 relies on term frequency, document frequency, and field length; if an analyzer merges too many words or drops many terms, underlying statistics change. Therefore, analyzer evaluation must accompany real Query DSL results.

## 9. Common Misconceptions

**"`standard` removes all stop words."** False. By default `standard` has no stop words; `stop` and several language analyzers remove stop words.

**"`simple` is simpler so it is always faster and better."** No guarantee. It strips digits, breaking strings like `"iPhone 16"`, `"HTTP 500"`, or version numbers.

**"`whitespace` automatically lowercases."** False. It preserves case and punctuation.

**"The `keyword` analyzer equals the `keyword` field type."** False. Analyzers and mapping types are distinct concepts.

**"All Vietnamese text should use the `english` analyzer for stemming."** False. English stemming is not a Vietnamese word segmenter and can corrupt data and degrade quality.

**"`fingerprint` alone decides whether two records are duplicates."** False. It intentionally discards word order and term counts, and should only serve as a signal or candidate-generation step.

**"Changing a field's analyzer on an existing index updates indexed terms immediately."** False. Most index-time changes require creating a new index and reindexing.

**"A successful `_analyze` test means queries will work well."** Insufficient. You must verify mappings, Query DSL, ranking, real Vietnamese data, and performance.

## 10. Practice Exercises

1. **Token analysis:** Run `_analyze` on `"HTTP 500 - SERVER_ERROR"` through `standard`, `simple`, `whitespace`, `pattern`, and `keyword`. Record which tokens are dropped or split, and explain the risks if this field stores error codes.
2. **Comparing stemming:** Compare `standard` and `english` on `"The runners are running quickly"`. Then search for `run` on `title_english` and explain why it differs from `title` using `standard`.
3. **Testing case sensitivity:** On `title_whitespace`, compare queries `quick` and `Quick`; predict hit counts and verify against the response.
4. **Field design:** Propose mappings for `product_name`, `sku`, `brand`, `description_vi`, `description_en`, and `tags`. Specify analyzers, multi-fields, sorting, and aggregation needs.
5. **Vietnamese:** Test `"học máy"`, `"máy học"`, `"điện thoại thông minh"`, `"Điện thoại"`, and `"điện thoai"`. Explain where `standard` falls short semantically/linguistically.
6. **Fingerprint:** Test `"blue red blue"` and `"red blue"`, comparing tokens; find two inputs with different meanings that share the same fingerprint. Propose a follow-up verification step.
7. **Pre-deployment selection:** Build five queries with labeled relevant documents, run them on two indexes using `standard` and `english` for English text, and compare recall, precision, and score shifts.

**Completion criteria:** Learners can explain the output of each built-in analyzer, avoid using full-text analyzers for exact-match identifiers, select appropriate baselines for Vietnamese/English, validate with `_analyze` and Query DSL, and know when multi-fields, normalizers, custom analyzers, or reindexing are needed.

## 11. Official References

- [Elastic — Built-in analyzer reference](https://www.elastic.co/docs/reference/text-analysis/analyzer-reference)
- [Elastic — Standard analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-standard-analyzer)
- [Elastic — Simple analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-simple-analyzer)
- [Elastic — Stop analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-stop-analyzer)
- [Elastic — Pattern analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-pattern-analyzer)
- [Elastic — Fingerprint analyzer](https://www.elastic.co/docs/reference/text-analysis/analysis-fingerprint-analyzer)
- [Elastic — Language analyzers](https://www.elastic.co/docs/reference/text-analysis/analysis-lang-analyzer)
- [Elastic — Analyzer anatomy](https://www.elastic.co/docs/manage-data/data-store/text-analysis/anatomy-of-an-analyzer)
- [Elastic — Analyze API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-analyze)
- [Elastic — Specify an analyzer](https://www.elastic.co/docs/manage-data/data-store/text-analysis/specify-an-analyzer)

Defaults, analyzer names, and configuration capabilities should be verified against **your running Elasticsearch version**. For production applications, test on representative datasets and queries before switching analyzers, because index-time changes can require reindexing the entire dataset.
