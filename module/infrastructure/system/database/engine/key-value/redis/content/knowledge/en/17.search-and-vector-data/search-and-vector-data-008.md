# Text Analysis, Stop Words, and Language Configuration in Redis Search

## 1. Lesson Objectives and Scope

In a Redis system, looking up a key by name or reading a value with `GET` is very different from **full-text search**. When an application needs to find products by description, articles by keyword, or documents by content, Redis Search can build an **inverted index** from text fields of documents stored in Redis.

Before a search query can find results, the search engine must decide **which tokens text is split into, which words are ignored, and which words are reduced to root forms**. Misconfiguration can cause the system to miss results, return excessive noise, or fail to match phrases users expect.

Within the **Search and Vector** chapter of the Redis module, this lesson focuses on three closely related topics:

1. **Text analysis:** tokenization, case handling, punctuation, and inflected word forms.
2. **Stop words:** common words the index may intentionally discard, plus configuring this list.
3. **Language:** selecting appropriate stemmer and tokenizer processors; distinguishing document language from query language.

After completing this lesson, you will be able to create `TEXT` indexes with `FT.CREATE`, test `FT.SEARCH` and `FT.EXPLAIN`, decide between `STOPWORDS 0` and custom lists, apply `LANGUAGE`/`LANGUAGE_FIELD`/`NOSTEM` properly, and avoid unfounded assumptions about Vietnamese support.

> **Prerequisite to run examples:** Redis must have Redis Search capabilities providing `FT.CREATE` and `FT.SEARCH`. Not all older Redis servers or minimal setups include these features. Check version, ACL permissions, and Search deployment before practicing.

## 2. Processing Flow from Document to Search Results

A simplified model:

```text
                       At document create/update time
Java app       ---->  HASH or JSON in Redis
                                  |
                                  v
                       Redis Search indexer
                                  |
                   +--------------+---------------+
                   |              |               |
              Tokenization    Stop words       Stemming
              split tokens    drop stop words  reduce word forms
                   |              |               |
                   +--------------+---------------+
                                  |
                                  v
                     Inverted index (term -> docs)

                       At query execution time
User     ----> normalize/validate query ----> FT.SEARCH
                                                 |
                                  Analyze query per config
                                                 |
                                  Match terms, filter, and rank results
                                                 |
                                              Response
```

**Core principle:** text at index time and text at query time must be processed compatibly. If documents are indexed with one stemmer while queries use another language, the application can suffer **identical meaning yet mismatched indexed tokens**.

### 2.1. An Index Is Not a Verbatim Copy of the Document

Suppose a document contains:

```text
The runners are running in a quiet park.
```

An English search pipeline may:

- Split words along engine token boundaries.
- Normalize letter casing for matching.
- Discard words like `the`, `are`, `in` per the stop words list.
- Reduce related word forms via the English stemmer.
- Record analyzed terms into the index for lookup.

These transformations **do not modify the original string** stored in the Hash/JSON. Thus `HGET` or `JSON.GET` still reads the saved description intact; what changes is how the index represents text for searching.

Do not use the simplified sketch above to predict every exact token: tokenizers, stemmers, and default stop words depend on version and language.

### 2.2. Three Questions to Separate

| Question | Responsible Component | Example |
| --- | --- | --- |
| Where do spaces/punctuation split text? | **Tokenizer** | `"running, walking"` becomes searchable tokens |
| Are overly common words kept in the index? | **Stop words** | `"the"` may be dropped |
| Are variants of a word treated as related? | **Stemmer** | `run`, `running` may match under a suitable language |

Text analysis is not **vector embedding**. Embeddings encode a passage into a numeric vector via an ML model; stemming/stop words belong to the lexical search path. Both query styles can be combined in hybrid search, yet neither replaces the other.

## 3. Choosing Field Types: TEXT, TAG, NUMERIC, and VECTOR

A Redis Search index can define several field types. For this lesson, `TEXT` is central because it participates in lexical text analysis.

| Field Type | Purpose | Relevance to Text Analysis |
| --- | --- | --- |
| `TEXT` | Search descriptions, titles, content | Tokenization, stemming, stop words, and full-text ranking |
| `TAG` | Filter labels, categories, classification codes | Does not use TEXT stemming semantics; TAG syntax has separate rules |
| `NUMERIC` | Filter numbers, prices, timestamps | Not subject to natural-language tokenization |
| `GEO` | Filter by coordinates | No text analysis |
| `VECTOR` | Search by embedding proximity | Depends on vectors and distance functions, not TEXT stemmers |

Example product:

```text
productId    = "p101"
title        = "Running shoes"
description  = "Lightweight running shoes for the road"
category     = "footwear"
priceVnd     = 850000
```

In a search schema, you can choose `title TEXT`, `description TEXT`, `category TAG`, and `priceVnd NUMERIC`. Never declare `productId` as TEXT just because it is a string: identifiers usually require **exact matching**, not stemming. Choosing TAG or direct key lookups depends on query behavior and data requirements.

### 3.1. Why Are Technical Codes Usually Unsuited for Stemming?

Tokens like `SKU-001`, `OAuth2`, `HTTP-429`, `RedisJSON`, and Java class names carry exact character-by-character meaning. Applying natural-language tokenizers or stemming mechanically can split or alter a code undesirably.

For such fields, consider `TAG`, exact matching, or `TEXT NOSTEM` combined with explicit tokenization/escaping rules.

## 4. Tokenization: Splitting Tokens Before Searching

**Tokenization** determines the lexical units eligible for indexing. In natural text, spaces and punctuation generally mark token boundaries; for languages like Chinese, specialized word segmenters are needed.

```text
Document: "Redis makes searching easier."
                            |
                            v
Logical example: ["Redis", "makes", "searching", "easier"]
                            |
                            v
Check stop words and stemming
                            |
                            v
Terms usable for lookup in index
```

This diagram explains the stages and **does not claim** exact punctuation behavior across every Redis version.

### 4.1. UTF-8 Text Does Not Guarantee Proper Word Segmentation for Every Language

Redis can store Unicode/UTF-8 strings. Yet **storing characters** and **linguistic analysis** are two separate concerns:

- Redis can store accented Vietnamese strings in `HASH`/`JSON`.
- English tokenizers/stemmers do not understand Vietnamese grammar and word boundaries.
- A Vietnamese word may comprise multiple syllables separated by spaces, such as `"điện thoại"`.
- Queries and documents may differ in diacritics, Unicode normalization forms, casing, abbreviations, or product naming.

Therefore, test **directly against real data and languages**. Never infer from matching one single UTF-8 word that the system handles Vietnamese search well.

### 4.2. Queries Also Have Their Own Syntax

`FT.SEARCH` does not treat input as a "plain string" where every symbol is always literal. Search syntax includes query constructs like `@field:term`, parentheses, minus signs, and logical operators.

Examples:

```redis
FT.SEARCH idx:demo:en-default "running"
FT.SEARCH idx:demo:en-default "@body:running"
FT.SEARCH idx:demo:en-default "@title:shoes"
```

When users type free-form text, the application must define **escaping/parameterization** to prevent user text from becoming unintended search operators. Dialect choice and parameter support must match the server version.

## 5. Stop Words: Where Are Stop Words Processed?

**Stop words** are very common words that typically add little discriminative value in many search tasks. English examples include `the`, `and`, `is`, `in`, and `of`.

In Redis Search, stop words are stripped during **indexing** and also ignored during **query parsing**, unless the index is configured to retain them.

### 5.1. Benefits and Trade-offs

Potential benefits:

- Reduces storage of ultra-common terms in the inverted index.
- Reduces processing work for low-discriminative terms.
- Focuses long keyword queries on more content-bearing words.

Trade-offs:

- Queries consisting solely of stop words can become empty or unhelpful.
- Phrases where **a stop word itself carries meaning** become difficult to match accurately.
- The default list may clash with brand names, technical terms, or the data's language.

For example, in English, proper names like `"The Who"` or `"To Be"` may need words that ordinary corpora discard. For English-learning content, words like `the`, `is`, and `to` might be the exact search targets.

### 5.2. The Default List Is Not Automatically Right for Every Language

Redis Search ships a default stop words list. Redis documentation notes that the default list applies across full-text indexes in various languages, and is not a custom-tuned stop words list specifically crafted for Vietnamese, French, or every domain.

Never assume selecting `LANGUAGE french` automatically brings in a dedicated French stop words list. **Language/stemming configuration** and **stop words configuration** must be decided independently.

### 5.3. Stop Words Are Not a Blocklist

Being a stop word does **not** make a word blocked for security reasons. Search is not a profanity filter, access control validator, or data-leak prevention tool.

Users authorized to read a document can still retrieve its contents via other APIs per permissions. Never rely on `STOPWORDS` to hide sensitive fields or protect secrets.

## 6. FT.CREATE and the STOPWORDS Option

This configuration is set **at index creation time**:

```redis
FT.CREATE indexName ON HASH PREFIX 1 keyPrefix STOPWORDS count word1 word2 ... SCHEMA field TEXT
```

Example creating an index with a **custom** stop words list:

```redis
FT.CREATE idx:demo:en-custom ON HASH PREFIX 1 demo:search:custom: LANGUAGE english STOPWORDS 3 the and or SCHEMA title TEXT body TEXT
```

Where:

- `STOPWORDS 3` declares **exactly three** words follow: `the`, `and`, `or`.
- The custom list **replaces** the index's default stop words list; it does not "append three words to the default list."
- `STOPWORDS` sits in the `FT.CREATE` options section, **before `SCHEMA`**.
- `TEXT` fields in the index are governed by this stop words choice.

### 6.1. Disabling Stop Words

```redis
FT.CREATE idx:demo:en-keep ON HASH PREFIX 1 demo:search:en: LANGUAGE english STOPWORDS 0 SCHEMA title TEXT body TEXT
```

`STOPWORDS 0` disables stop-word removal for the index. Use when:

- Common words are integral parts of names, syntax, titles, or questions.
- Queries must match phrases containing words excluded by the default list.
- The domain uses many short tokens or acronyms you must not drop.

In return, the index may consume more storage and contain high-frequency terms appearing in many documents. Measure practically rather than assuming `STOPWORDS 0` is always faster or better.

### 6.2. What Happens If STOPWORDS Is Omitted?

```redis
FT.CREATE idx:demo:en-default ON HASH PREFIX 1 demo:search:en: LANGUAGE english SCHEMA title TEXT body TEXT
```

When `STOPWORDS` is omitted, Redis Search uses the engine's **default list**. Check documentation and behavior on your deployed version instead of maintaining an unverified hardcoded default list in application code.

### 6.3. Why Changing Queries Alone Is Not Enough

If a term was **dropped during indexing**, toggling a query-time option cannot materialize posting lists that were never written.

In some versions, `FT.SEARCH` had a query-time `NOSTOPWORDS` option. However, that option **was marked deprecated starting in Redis 8.0**; do not treat it as a sustainable way to undo index-level stop words settings.

If the application genuinely needs to query words dropped at index time, **create and rebuild a new index with the right stop words policy**, rather than expecting a query-time flag to restore discarded index data.

## 7. Stemming: Word Variants and Root Forms

**Stemming** maps word variants to a common stem according to language-specific rules. For example, English `running`, `runs`, and `run` share morphological roots; a matching stemmer enables querying one form to match related variants.

Stemming **is not**:

- Translation: `phone` is not translated to `điện thoại`.
- Spell correction: `redis` does not turn into `redsi`.
- Semantic synonyms: `car` and `automobile` do not equate via a stemmer alone.
- Semantic embeddings: `"giày chạy bộ"` and `"running shoes"` do not connect semantically via stemming.

### 7.1. NOSTEM at the Field Level

When declaring a `TEXT` field, you can specify `NOSTEM`:

```redis
FT.CREATE idx:demo:nostem ON HASH PREFIX 1 demo:search:nostem: LANGUAGE english STOPWORDS 0 SCHEMA title TEXT description TEXT NOSTEM
```

In this schema:

- `title TEXT` uses stemming for the configured language.
- `description TEXT NOSTEM` **disables stemming** for that field.
- `NOSTEM` does not turn `description` into a `TAG` field or exact full-string match; TEXT tokenization and query syntax still apply.
- `STOPWORDS 0` remains an **index-level** decision acting independently of `NOSTEM`.

When modeling technical codes with character-exact meaning, `NOSTEM` prevents unwanted morphological changes, yet **exact whole-code matching** still points toward `TAG` or dedicated indexing strategies.

### 7.2. VERBATIM at Query Time

`FT.SEARCH` accepts `VERBATIM` to **skip query-side stem expansion**:

```redis
FT.SEARCH idx:demo:en-default "running" NOCONTENT
FT.SEARCH idx:demo:en-default "running" VERBATIM NOCONTENT
```

Results may differ depending on indexed terms and the stemmer. `VERBATIM` affects only query interpretation; it **is not the same** as indexing all fields with `NOSTEM` from the outset and does not undo stems already stored in the index.

### 7.3. Choosing NOSTEM by Domain

| Data | Option to Consider | Why |
| --- | --- | --- |
| Natural English articles | TEXT with matching language | Helpful when words inflect morphologically |
| Product codes, Java classes, API names | TAG or TEXT NOSTEM | Prevents stemming from corrupting identifiers |
| Mixed technical descriptions | Separate full-text and identifier fields | One policy rarely fits all tokens |
| Vietnamese text segmented outside Redis | TEXT NOSTEM, STOPWORDS per design | Avoid applying foreign stemmers to arbitrary data |

## 8. Configuring LANGUAGE at Index Creation

A Search schema can specify a default language for TEXT processing:

```redis
FT.CREATE idx:demo:english ON HASH PREFIX 1 demo:search:english: LANGUAGE english SCHEMA title TEXT description TEXT
```

When omitted, Redis Search defaults to **english** for language processing per documentation.

`LANGUAGE` requires a language name supported by the engine; it is **not** an arbitrary free-text field like `"vi-VN"` where you can pass any string.

### 8.1. Supported Languages Depend on Version

Redis's documented stemmer/language list includes languages such as `english`, `french`, `german`, `spanish`, `portuguese`, `chinese`, and others. This list may expand across Redis Search releases.

**Key point for Vietnamese applications:** official language documentation reviewed for this lesson **does not list `vietnamese` as a supported LANGUAGE/stemmer value**. Therefore, never place:

```redis
FT.CREATE idx:demo:bad ON HASH PREFIX 1 demo:search:bad: LANGUAGE vietnamese SCHEMA body TEXT
```

into deployment guides as a guaranteed working config; it is an **anti-pattern to avoid** on versions lacking support for that language. If future engine releases add new languages, check version-specific documentation before using them.

Do not simply fall back to `LANGUAGE english` and claim Vietnamese is properly analyzed. An English stemmer does not solve Vietnamese syllable grouping, diacritic normalization, or compound words.

### 8.2. LANGUAGE_FIELD for Multilingual Documents

If one index holds documents in multiple languages, you can designate a field holding the language name:

```redis
FT.CREATE idx:demo:multilang ON HASH PREFIX 1 demo:search:ml: LANGUAGE english LANGUAGE_FIELD lang STOPWORDS 0 SCHEMA title TEXT body TEXT
```

Add two documents:

```redis
HSET demo:search:ml:1 lang english title "Running in the park" body "Runners enjoy the morning"
HSET demo:search:ml:2 lang french title "Courir au parc" body "Les coureurs aiment le matin"
```

`LANGUAGE_FIELD lang` tells Search that documents carry a language attribute to select analysis rules at **index time**. Values in `lang` must be Redis-supported language names; invalid values can fail indexing or yield unexpected behavior depending on version.

**Note:** `LANGUAGE_FIELD` is not an automatic language-detection algorithm distinguishing French from English. The application is responsible for supplying accurate language metadata. For documents mixing languages inside a single TEXT field, one document-level language value may not accurately handle every token.

### 8.3. LANGUAGE in FT.SEARCH

Queries can specify a language:

```redis
FT.SEARCH idx:demo:multilang "@body:runners" LANGUAGE english NOCONTENT
FT.SEARCH idx:demo:multilang "@body:coureurs" LANGUAGE french NOCONTENT
```

Index and query sides must use compatible language rules. `LANGUAGE english` on a query governs how the query is analyzed/stemmed; it **does not automatically filter only documents with `lang = english`**. If filtering by language is a business requirement, index language metadata separately as an appropriate field (e.g. `TAG`) and filter explicitly.

### 8.4. Do Not Conflate Language and Stop Words Settings

| Setting | Scope | Role |
| --- | --- | --- |
| `LANGUAGE english` in FT.CREATE | Index default | Chooses language/stemming processor |
| `LANGUAGE_FIELD lang` | Per document | Reads language from a metadata field |
| `LANGUAGE french` in FT.SEARCH | Per query | Analyzes query using specified language |
| `NOSTEM` in TEXT declaration | Per field | Disables stemming on that field |
| `STOPWORDS 0` | Per index | Disables stop-word removal |
| `STOPWORDS n ...` | Per index | Uses custom stop words list |

These are **independent configuration axes**. Changing one does not automatically align the others.

## 9. Lab A: Comparing Default Stop Words vs. No Stop Words Indexes

The example below uses **English** data to observe mechanics verifiably, rather than assuming Redis has a built-in Vietnamese analyzer.

### 9.1. Create Two Indexes Watching the Same Hash Group

```redis
FT.CREATE idx:demo:en-default ON HASH PREFIX 1 demo:search:en: LANGUAGE english SCHEMA title TEXT body TEXT
FT.CREATE idx:demo:en-keep ON HASH PREFIX 1 demo:search:en: LANGUAGE english STOPWORDS 0 SCHEMA title TEXT body TEXT
```

Both indexes watch keys with prefix `demo:search:en:` while applying **different stop words policies**. Separate index names let you compare identical source documents side by side.

> If rerunning `FT.CREATE` when an index already exists, Redis may return "index already exists." Never drop a production index merely to rerun a lab; use a test environment or a different index name.

### 9.2. Add Data

```redis
HSET demo:search:en:1 title "A quick guide" body "The runner is running in the park"
HSET demo:search:en:2 title "Park trails" body "People run through the park"
HSET demo:search:en:3 title "Cooking lessons" body "Baking is different from running"
```

When indexes are created before writing Hashes, Redis Search updates the indexes as Hashes are written. If you create an index after data already exists, initial scan behavior depends on options and version; wait for indexing completion before drawing match-count conclusions.

### 9.3. Test Content Term Queries

```redis
FT.SEARCH idx:demo:en-default "@body:running" NOCONTENT
FT.SEARCH idx:demo:en-keep "@body:running" NOCONTENT
FT.SEARCH idx:demo:en-default "@title:park" NOCONTENT
```

Results reflect stemming and term distribution in the index. Focus on comparing **sets of document IDs**, not guessing absolute scores or order without explicit sorting.

### 9.4. Query a Stop Word

```redis
FT.SEARCH idx:demo:en-default "the" NOCONTENT
FT.SEARCH idx:demo:en-keep "the" NOCONTENT
```

In the default index, `the` belongs to common words dropped from both index and query; searching it alone may return no useful matches depending on your version's parser behavior. The `STOPWORDS 0` index keeps and queries the term.

**Core expectation:** over the exact same Hashes, stop words policy changes which terms enter the inverted index. Do not assert a single exact Redis CLI message across versions and dialects.

### 9.5. FT.EXPLAIN to Observe Query Parsing

```redis
FT.EXPLAIN idx:demo:en-default "running"
FT.EXPLAIN idx:demo:en-default "@body:running"
FT.EXPLAIN idx:demo:en-keep "the"
```

`FT.EXPLAIN` inspects the query tree and how the engine interprets terms; it is a useful diagnostic tool when a word is stemmed or dropped. Exact explain tree formatting varies across versions, so avoid brittle tests asserting fixed `FT.EXPLAIN` strings.

To inspect schema/index configuration, call:

```redis
FT.INFO idx:demo:en-default
FT.INFO idx:demo:en-keep
```

Combine `FT.INFO` with config docs to confirm which indexes are active, indexed doc counts, and engine-reported options.

## 10. Lab B: Stemming and NOSTEM Fields

### 10.1. Create a Schema with Two Differently Handled Fields

```redis
FT.CREATE idx:demo:stemming ON HASH PREFIX 1 demo:search:stem: LANGUAGE english STOPWORDS 0 SCHEMA body TEXT exactText TEXT NOSTEM
```

Write documents:

```redis
HSET demo:search:stem:1 body "The runners were running" exactText "The runners were running"
HSET demo:search:stem:2 body "A person runs every morning" exactText "A person runs every morning"
```

`body` is indexed with English stemming; `exactText` disables stemming while **remaining a TEXT field**.

### 10.2. Compare Queries

```redis
FT.SEARCH idx:demo:stemming "@body:running" NOCONTENT
FT.SEARCH idx:demo:stemming "@exactText:running" NOCONTENT
FT.SEARCH idx:demo:stemming "@body:running" VERBATIM NOCONTENT
```

Observe:

- Results for `body` and `exactText` can differ because the stemmer produces/matches different word forms.
- `VERBATIM` restricts query-side expansion; it does not alter how documents were indexed.
- Some minor word inflection pairs collapse to the same stem; other seemingly related pairs do not. Measure against real vocabulary.

### 10.3. Why Is This Not a Semantic Test?

If a user enters `"exercise"` while the document only contains `"running"`, stemming **is not designed** to infer "exercise" from "running". Synonyms, typos, multilingual matching, or meaning-based search require additional solutions like synonym dictionaries, n-grams, application logic, or vector/hybrid search.

## 11. Lab C: Strategies for Vietnamese Documents

### 11.1. How to Design Without a Vietnamese Stemmer?

On Redis Search versions whose official list **lacks `vietnamese`**, a controlled starting option is:

1. Preserve the **original Vietnamese content** for display and business logic.
2. Maintain a **dedicated search field** preprocessed consistently by the application.
3. Use `TEXT NOSTEM` on the search field to avoid applying foreign-language stemming.
4. Use `STOPWORDS 0` or a stop words list evaluated against real Vietnamese data.
5. Apply the identical normalization pipeline to both **documents and queries**.

Note: `NOSTEM` **is not** a Vietnamese word segmenter. If your pipeline needs Vietnamese word segmentation or NLP, use dedicated segmenters/NLP at the application layer and measure quality on real Vietnamese query sets.

### 11.2. Example Index Over a Normalized Field

```redis
FT.CREATE idx:demo:vi ON HASH PREFIX 1 demo:search:vi: STOPWORDS 0 SCHEMA title TEXT NOSTEM searchText TEXT NOSTEM category TAG
```

Write two documents:

```redis
HSET demo:search:vi:1 title "Điện thoại thông minh" searchText "dien thoai thong minh camera pin" category "electronics"
HSET demo:search:vi:2 title "Máy tính xách tay" searchText "may tinh xach tay pin ban phim" category "electronics"
```

The `searchText` field in the example uses **accent-stripped** text normalized manually for illustration. Never infer from this example that stripping Vietnamese diacritics is always right: removing tones creates homographs with different meanings, loses ranking precision, and causes confusion on proper nouns.

Queries:

```redis
FT.SEARCH idx:demo:vi "@searchText:(dien thoai)" NOCONTENT
FT.SEARCH idx:demo:vi "@searchText:pin" NOCONTENT
FT.SEARCH idx:demo:vi "@category:{electronics}" NOCONTENT
```

Queries match tokens in `searchText` or category, **not** via a nonexistent Vietnamese stemmer in the sample configuration. For real indexes, test exact diacritic matches, accent stripping, typos, multi-syllable word boundaries, and ranking relevance.

### 11.3. Dual-Field Pattern Preserving Original Data

```text
Document
  title       = "Điện thoại thông minh"  (original for display)
  searchText  = "dien thoai thong minh"  (field dedicated to search)
  category    = "electronics"           (TAG for filtering)
```

**Risks to manage:**

- Both fields must be updated consistently whenever the document changes.
- Source indexing and query parsing must run the identical normalization algorithm.
- Tokenization/normalization rules must be versioned when changed so indexes can be rebuilt.
- Unaccented search can produce false positives or miss spelling variations.
- Never use accent-stripped Vietnamese text as normalized user names/addresses for all business purposes.

### 11.4. Vietnamese Stop Words Must Be Measured, Not Guessed

Words that are common filler in one corpus can be high-value keywords in another. In language-learning materials, legal texts, or product names, dropping a short word can break search accuracy.

Sensible workflow:

1. Collect a set of **real user queries** and relevance-labeled documents.
2. Propose stop word candidates via frequency analysis and domain review.
3. Compare `STOPWORDS 0` against the custom policy on **two indexes** over identical data.
4. Measure precision/recall, zero-result query rate, index size, and latency.
5. Choose the policy backed by observed data; version it for reproducibility.

## 12. Multilingual Documents and Limits of LANGUAGE_FIELD

With data spanning English, French, and Vietnamese, do not rely on a single `LANGUAGE_FIELD` to handle all three when the engine does not yet support Vietnamese.

Architectural options:

| Option | Pros | What Must Be Controlled |
| --- | --- | --- |
| Single index, `LANGUAGE_FIELD` for supported languages | Easy management of one corpus | Accurate language metadata; matching query language; mixed-language docs remain tricky |
| Separate indexes per language | Easy per-language stemming/stop words | More indexes, added routing/result-merging logic |
| Normalized field with `NOSTEM` | Full control over preprocessing pipeline | No built-in linguistic analysis; risk of information loss |
| Hybrid lexical + vector | Adds semantic matching | Needs embedding model, quality evals, cost, and data permissions |

If using `LANGUAGE_FIELD`, validate field values before writing documents. Never set `lang=vietnamese` expecting Redis Search to work when unsupported. For mixed-language content within one document, splitting fields or splitting indexes may be required per business needs.

### 12.1. LANGUAGE in FT.SEARCH Is Not a Locale Filter

`FT.SEARCH idx query LANGUAGE french` instructs query parsing to use the French stemmer. It does not implicitly add `@lang:{french}`.

To return only French documents, index the language attribute as a TAG in the schema:

```redis
FT.CREATE idx:demo:ml-filter ON HASH PREFIX 1 demo:search:mlf: LANGUAGE english LANGUAGE_FIELD lang STOPWORDS 0 SCHEMA title TEXT body TEXT lang TAG
```

With that index, a query combining TAG filtering and LANGUAGE is:

```redis
FT.SEARCH idx:demo:ml-filter "@lang:{french} @body:coureurs" LANGUAGE french NOCONTENT
```

Here `@lang:{french}` **filters metadata**, while `LANGUAGE french` **controls query analysis**. The two clauses carry distinct responsibilities.

## 13. Frequently Confused Configurations

| Situation | Mistake | Right Approach |
| --- | --- | --- |
| Need to keep `the` for proper names | Toggling a query option on an index that already dropped `the` | Rebuild index with `STOPWORDS 0` or suitable policy |
| Avoid stemming on codes | Treating `NOSTEM` as whole-code exact match | Consider `TAG` or exact handling; `NOSTEM` only disables stemming |
| Vietnamese data | Passing `LANGUAGE vietnamese` when unsupported | Check supported language list; preprocess externally or use alternatives |
| French/English in one index | Guessing language from document title | Store language metadata and configure `LANGUAGE_FIELD` properly |
| Filter strictly French documents | Adding only `LANGUAGE french` to query | Add a TAG field/filter condition for language |
| Synonyms | Expecting stemmer to equate `car = automobile` | Use synonyms/embeddings or supplemental search logic |
| Accented Unicode | Assuming storing UTF-8 suffices for good NLP | Test tokenization, diacritics, normalization, and word segmentation |
| Vector search | Thinking STOPWORDS alters precomputed vectors | STOPWORDS affects lexical indexes; embeddings are a separate pipeline |
| Unstable results | Inspecting order without explicit sorting | Evaluate ID sets, scores, queries, and engine version |

## 14. Testing and Debugging Queries

When a search unexpectedly misses matches, do not rush to alter data. Follow this order:

1. **Verify index/keys:** `FT.INFO idx`, `TYPE key`, schema fields, and active prefix.
2. **Verify indexed data:** does the Hash/JSON actually hold the `TEXT` field with the exact name? Is it `NOINDEX`, missing, or still indexing?
3. **Check query syntax:** are special characters unescaped, or parsed as operators?
4. **Check stop words:** is the term in the default or custom stop words list?
5. **Check stemming and language:** are index language, document language, and query LANGUAGE compatible?
6. **Compare with VERBATIM/NOSTEM:** determine whether stem expansion is involved.
7. **Use FT.EXPLAIN or FT.PROFILE if needed:** inspect parsing and execution per Redis version capabilities.
8. **Cross-check against a golden dataset:** run known Vietnamese/English/French queries with expected matches.

### 14.1. One Missing Match Can Have Multiple Causes

Suppose a user searches `"điện thoại"` and finds no document:

- `searchText` holds accent-stripped text while the query was not normalized identically.
- The document was saved yet excluded from the index.
- Query syntax contains diacritics/characters tokenized differently than expected.
- Custom stop words inadvertently dropped a token.
- The index was built under an old policy while the client recently changed normalization.
- Tokenization does not segment multi-syllable compounds as expected.

Inspect the **ingestion, index, and query pipelines** rather than concluding "Redis doesn't support Unicode" from a single empty query.

## 15. Java Practice with Spring Data Redis

In Java applications, treat Search as a query API with a **schema and parser**, not merely `jedis.get(key)`. Depending on version, Jedis, Lettuce, and related libraries offer dedicated Search APIs; the example below demonstrates sending raw Redis commands via `StringRedisTemplate` where the driver supports `execute`.

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSearchTextGateway {
    private final StringRedisTemplate redis;

    public RedisSearchTextGateway(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    /**
     * Executes a TEXT query against an indexed field.
     * Query must be built from controlled tokens; never concatenate
     * raw free-form user input directly without escaping.
     */
    public Object searchBody(String index, String safeQuery, String language) {
        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute("FT.SEARCH",
                utf8(index),
                utf8("@body:(" + safeQuery + ")"),
                utf8("LANGUAGE"),
                utf8(language),
                utf8("NOCONTENT"),
                utf8("LIMIT"),
                utf8("0"),
                utf8("10"))
        );
    }
}
```

Usage with a **validated query**:

```java
RedisSearchTextGateway gateway = new RedisSearchTextGateway(stringRedisTemplate);
Object response = gateway.searchBody(
    "idx:demo:multilang",
    "runners",
    "english"
);
```

Here `stringRedisTemplate` is an application-provided Spring bean. Return type `Object` is intentional because `FT.SEARCH` can return RESP2 arrays, RESP3 maps/structures, or driver-converted types. Production systems should use an adapter/DTO layer tested against the specific server and client versions.

### 15.1. Separating Language Selection from User Input

Never let clients submit arbitrary `LANGUAGE` values that crash commands due to unsupported names. Simple validation example:

```java
import java.util.Set;

public final class SearchLanguages {
    private static final Set<String> ENABLED =
        Set.of("english", "french", "german");

    public static String checked(String requested) {
        if (requested == null || !ENABLED.contains(requested)) {
            throw new IllegalArgumentException("Unsupported search language");
        }
        return requested;
    }
}
```

The set above is a **product example allowlist**, not the complete list of Redis-supported languages. For Vietnamese data, the application can route to a preprocessed index rather than attempting to pass `LANGUAGE vietnamese` when unsupported by Redis.

### 15.2. Query Injection and Escaping

The `safeQuery` parameter in the example is assumed **already normalized/escaped**. Never concatenate directly:

```java
// DO NOT use raw user strings directly inside Search syntax.
// String query = "@body:(" + rawUserText + ")";
```

Instead use a query builder API or parameterization supported by your client/version. Cap token counts, query length, and operator depth to avoid costly queries or unauthorized document exposure.

### 15.3. Automating Quality Tests

An integration test suite should include:

- English data containing morphological variants and common stop words.
- Vietnamese data with/without diacritics, multi-syllable compounds, and product names.
- Multilingual documents carrying `lang` metadata.
- Stop-word-only queries and queries with technical identifiers.
- Expected assertions based on **document IDs**, avoiding brittle score/ranking checks when unnecessary.
- Execution against the exact target Redis version, not solely unit tests mocking the parser.

## 16. Changing Text Analysis Policies and Rebuilding Indexes

**Text analysis affects already-indexed data.** If you modify stop word lists, stemmers, normalization rules, or field schemas, updating a config variable inside the Java service is not enough.

A safe rollout procedure:

1. Record current configuration: `FT.INFO`, index definition, stop words list, language, and preprocessing pipeline.
2. Create a **new index with a different name** using the new policy; never delete the live production index without a fallback path.
3. Re-index existing data under the new policy; monitor completion and indexing progress.
4. Compare both indexes across representative sample queries and mirrored traffic.
5. Measure index size, latency, memory, zero-result rates, and precision/recall.
6. Cut the application over to the new index once verified; monitor discrepancies and keep rollback ready.
7. Retire the old index only when no clients depend on it and with proper operational authorization.

**Note:** `FT.DROPINDEX` drops the **index** by default, while the document-deleting option behaves differently and is dangerous. Never embed destructive cleanup commands into labs as mandatory steps on shared environments.

## 17. Full-Text and Vector Search in the Same Application

Redis supports TEXT and VECTOR indexes within the same system, yet they operate at different layers:

```text
             "giày chạy bộ"
                   |
       +-----------+------------+
       |                        |
 Lexical preprocessing      Embedding model
 tokens/stopwords/stemming  numeric vector
       |                        |
     TEXT index              VECTOR index
       |                        |
       +-----------+------------+
                   |
          combine / filter / rank
                   |
             returned results
```

**Stop words and stemming** affect the lexical branch. **Embeddings** are usually computed outside Redis by a separate ML model; Redis stores the vectors and computes distances per the vector schema.

If an embedding model is trained to understand Vietnamese, that **does not suddenly give Redis Search a Vietnamese stemmer**. Conversely, setting `STOPWORDS 0` on TEXT does not alter precomputed vector embeddings.

In product search, a design may combine:

- TAG for category and business-rule filtering.
- TEXT for matching product-name keywords and technical codes.
- VECTOR for semantic recommendations over descriptions.
- A combined ranking policy tuned against evaluated metrics.

Select strategies based on recall, precision, embedding compute cost, latency budgets, and the importance of exact identifier/name matching.

## 18. Design Pitfalls and Remedies

| Misconception | Consequence | Resolution |
| --- | --- | --- |
| Assuming TEXT matches raw strings verbatim | Surprised by punctuation/inflection changes | Understand tokenizers, stemming, stop words |
| Thinking STOPWORDS only applies at query time | Confused why index-dropped words cannot be matched | Configure properly at index creation and rebuild |
| Writing `STOPWORDS 3` yet passing only 2 words | Index creation fails | `count` must equal number of words supplied |
| Thinking custom STOPWORDS appends to default list | Mispredicts which terms are dropped | Custom list replaces the default list |
| Enabling `STOPWORDS 0` in prod unmeasured | Unexpected index resource growth | Benchmark cost/quality beforehand |
| Using `NOSTEM` expecting to disable all TEXT parsing | Tokenization and query parsing still apply | Choose TAG/exact match when appropriate |
| Expecting stemmer to handle synonyms or translation | Misses documents with same meaning, different words | Use synonyms, embeddings, hybrid, or custom logic |
| Passing `LANGUAGE vietnamese` unchecked | Command or indexing error | Check version docs; preprocess outside Redis |
| Passing `LANGUAGE french` expecting French-only filter | Returns documents in other languages | Add a TAG field to filter locale |
| Assigning wrong language to documents | Index/query stemmer mismatch | Validate metadata and `LANGUAGE_FIELD` |
| Assuming accented Unicode always matches perfectly | Vietnamese misses compounds/diacritic variants | Test with Vietnamese corpus; normalize/segment consistently |
| Mixing technical codes into natural-language fields | Stemming/tokenization corrupts identifiers | Index as TAG or dedicated NOSTEM field |
| Changing normalizer without reindexing | Old index incompatible with new queries | Version pipeline and rebuild index |
| Using query-time NOSTOPWORDS instead of STOPWORDS 0 | Cannot recover dropped index terms; option deprecated | Configure index properly and migrate |
| Asserting exact scores in automated tests | Flaky across engine/ranking updates | Assert invariants and expected ID sets |

## 19. Comprehensive Lab Exercises

Run on a Search-enabled Redis instance using prefixes `demo:search:` and `idx:demo:`. Never delete shared indexes when re-running exercises.

### Exercise 1 — Create Two Indexes with Different Stop Words Policies

```redis
FT.CREATE idx:demo:lab-default ON HASH PREFIX 1 demo:search:lab: LANGUAGE english SCHEMA body TEXT
FT.CREATE idx:demo:lab-no-stop ON HASH PREFIX 1 demo:search:lab: LANGUAGE english STOPWORDS 0 SCHEMA body TEXT
```

Write documents:

```redis
HSET demo:search:lab:1 body "The runner and the coach"
HSET demo:search:lab:2 body "A guide to the forest"
```

Compare:

```redis
FT.SEARCH idx:demo:lab-default "the" NOCONTENT
FT.SEARCH idx:demo:lab-no-stop "the" NOCONTENT
```

**Expected verification:** the two indexes enforce different policies for token `the`. Do not rely on rank order; verify term presence on queries and inspect parser output on your Redis build.

### Exercise 2 — Custom Stop Words

```redis
FT.CREATE idx:demo:lab-custom ON HASH PREFIX 1 demo:search:custom-lab: STOPWORDS 2 alpha beta SCHEMA body TEXT
HSET demo:search:custom-lab:1 body "alpha gamma beta"
FT.SEARCH idx:demo:lab-custom "gamma" NOCONTENT
FT.SEARCH idx:demo:lab-custom "alpha" NOCONTENT
```

**Expected:** `gamma` remains searchable; `alpha` is configured to be dropped. Explain why a custom list here does not simply "add alpha and beta to the default list."

### Exercise 3 — NOSTEM Field

```redis
FT.CREATE idx:demo:lab-stem ON HASH PREFIX 1 demo:search:lab-stem: LANGUAGE english STOPWORDS 0 SCHEMA natural TEXT literal TEXT NOSTEM
HSET demo:search:lab-stem:1 natural "runners running" literal "runners running"
FT.SEARCH idx:demo:lab-stem "@natural:running" NOCONTENT
FT.SEARCH idx:demo:lab-stem "@literal:running" NOCONTENT
```

**Expected:** compare matching across both fields. Do not conclude every word form always stems to an identical root.

### Exercise 4 — Checking Languages and Queries

```redis
FT.CREATE idx:demo:lab-ml ON HASH PREFIX 1 demo:search:lab-ml: LANGUAGE english LANGUAGE_FIELD lang STOPWORDS 0 SCHEMA body TEXT
HSET demo:search:lab-ml:en lang english body "Runners run quickly"
HSET demo:search:lab-ml:fr lang french body "Les coureurs courent rapidement"
FT.SEARCH idx:demo:lab-ml "@body:runners" LANGUAGE english NOCONTENT
FT.SEARCH idx:demo:lab-ml "@body:coureurs" LANGUAGE french NOCONTENT
```

**Expected:** queries are analyzed per the client-specified language. `LANGUAGE` is not an automatic `lang` filter.

### Exercise 5 — Preprocessed Vietnamese Text

```redis
FT.CREATE idx:demo:lab-vi ON HASH PREFIX 1 demo:search:lab-vi: STOPWORDS 0 SCHEMA title TEXT NOSTEM searchText TEXT NOSTEM
HSET demo:search:lab-vi:1 title "Giày chạy bộ" searchText "giay chay bo the thao"
HSET demo:search:lab-vi:2 title "Áo khoác" searchText "ao khoac chong mua"
FT.SEARCH idx:demo:lab-vi "@searchText:(giay chay bo)" NOCONTENT
```

**Expected:** queries match against normalized `searchText`, not because Redis uses `LANGUAGE vietnamese`.

### Exercise 6 — Observing Dropped Words

```redis
FT.EXPLAIN idx:demo:lab-default "the"
FT.EXPLAIN idx:demo:lab-no-stop "the"
FT.INFO idx:demo:lab-default
```

**Expected:** use engine output to distinguish index configurations and query analysis. Exact explain tree formatting varies by version, so note differences rather than enforcing one fixed output.

## 20. Design Exercise: Multilingual Product Search

An e-commerce platform sells products in Vietnamese, English, and French. Sample data:

```text
id          = p104
titleVi     = "Giày chạy bộ nam"
titleEn     = "Men's running shoes"
titleFr     = "Chaussures de course pour homme"
sku         = "RUN-2026-104"
category    = "footwear"
```

Requirements:

1. English users searching `"running"` find relevant results.
2. French users search using French words.
3. Vietnamese users search `"giày chạy bộ"` or accent-stripped variants per tested policy.
4. Exact `SKU` lookups are never mangled by stemmers.
5. The system can add vector search to boost semantic recall.

**Design hints:**

- Create `titleEn` and `titleFr` using appropriate language/field configs; separate indexes by language if divergence grows large.
- For `titleVi`, preserve the original and consider a dedicated normalized field, consistent word-segmentation pipeline, `TEXT NOSTEM`, and evaluated stop words.
- Index `sku` using a type or strategy for exact matching, separated from natural-language description search.
- Index `category` as `TAG` for filtering.
- Measure keyword coverage and embedding quality on a real query set; never blend lexical and vector scores with arbitrary weights without evaluation.

### Analysis Questions

1. Why can `STOPWORDS 0` improve proper-name search while increasing index cost?
2. How does `LANGUAGE english` differ from `LANGUAGE_FIELD lang`?
3. Why does setting `LANGUAGE french` on a query not automatically return only French documents?
4. For Vietnamese data, does storing valid UTF-8 suffice to guarantee good search results?
5. If changing the accent-stripping and word-segmentation algorithm in Java, why must you consider reindexing?
6. Does `NOSTEM` convert TEXT into whole-string exact equality?
7. If a query contains only stop words already dropped from the index, at which stage must this be resolved?
8. When should vector search supplement lexical search, and when must exact identifier matching take priority?

## 21. Production Readiness Checklist

1. **Search support verified?** `FT.CREATE`, `FT.SEARCH`, and used options confirmed on target Redis version.
2. **Field types chosen?** TEXT for natural language; TAG for exact filtering/matching; VECTOR for embeddings.
3. **Tokenizer understood?** Word splitting, punctuation, Unicode, and token semantics verified on real corpus.
4. **Intentional stop words?** Keeping defaults, replacing with custom list, or disabling via `STOPWORDS 0` all measured.
5. **Configured before SCHEMA?** `STOPWORDS` placed in index options; count matches supplied words.
6. **Stemming verified?** Supported languages used, `NOSTEM` applied where needed, `VERBATIM` understood for analysis.
7. **Multilingual data handled?** `LANGUAGE_FIELD` used appropriately alongside metadata and query language.
8. **Vietnamese strategy defined?** Never assumed `LANGUAGE vietnamese` is supported; preprocessing/segmentation tested.
9. **Language filter separated from query language?** Locale filtered via indexed metadata field if required by business rules.
10. **No query flags replacing reindex?** Terms dropped during indexing cannot be recovered solely by query flags.
11. **User queries protected?** Escaping/parameterization, ACLs, tenant permissions, complexity bounds enforced.
12. **Quality evaluated?** Labeled query set comparing matched IDs, precision/recall, and latency.
13. **Migration plan ready?** Parallel index build, evaluation, traffic cutover, and rollback before dropping old index.
14. **Lexical and vector not confused?** Stemming/stop words do not create embedding semantics and vice versa.
15. **Observability in place?** Track indexing duration, doc counts, index size, throughput, and zero-result queries.

## 22. Official References

- Redis — [FT.CREATE](https://redis.io/docs/latest/commands/ft.create/): `LANGUAGE`, `LANGUAGE_FIELD`, `STOPWORDS`, and schema syntax.
- Redis — [FT.SEARCH](https://redis.io/docs/latest/commands/ft.search/): `LANGUAGE`, `VERBATIM`, and search syntax.
- Redis — [Stop words](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/stopwords/): default list, customization, and `STOPWORDS 0`.
- Redis — [Stemming](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/stemming/): supported languages and stemming behavior.
- Redis — [Field and type options](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/field-and-type-options/): `TEXT`, `NOSTEM`, and field options.

**Conclusion:** full-text search quality depends not just on `FT.SEARCH`, but begins with **how text is analyzed at index creation time**. Tokenization determines terms; stop words determine dropped terms; language and stemmers determine how word variants are handled. For Vietnamese or multilingual data, verify actual engine support, keep preprocessing consistent, preserve originals, and measure results on labeled query sets. Properly designed across these layers, Redis Search effectively combines keyword search, attribute filtering, and vector search in Java applications.
