# Inverted Index, Term Dictionary, Posting List, and Token Positions

## Objectives and Context

When a user types `"brown fox"`, Elasticsearch does not need to open every document and scan character strings from start to finish. It uses an **inverted index** built by Lucene to quickly locate documents containing the relevant *terms*, then combines the result lists, checks token positions, and computes relevance scores.

This lesson belongs to the **Lucene and Storage** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers using Elasticsearch for indexing and full-text search, working with mappings, analyzers, Query DSL, relevance scoring, aggregations, and vector search, as well as practicing shard management, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. This lesson dives into the core structures behind **lexical search**: `term dictionary`, `posting list`, and `token position`. These structures explain much of the behavior of `match`, `term`, `match_phrase`, and how `index_options` is configured.

After this lesson, you will be able to:

1. Describe how an analyzer turns text into tokens and how Lucene creates terms per field.
2. Manually construct a small inverted index, including a term dictionary, document lists, frequencies, and token positions.
3. Explain how AND/OR queries and phrase/proximity searches work using postings and positions.
4. Distinguish `positions` from `offsets`, `term vectors`, `_source`, and `doc_values`.
5. Use `_analyze`, `_termvectors`, and `_search` queries to observe behavior in Elasticsearch.
6. Understand the impact of segments, mappings, and storage choices on disk usage, accuracy, and performance.

> **Scope:** The examples illustrate the inverted index for standard text fields. Elasticsearch also supports many other indexing mechanisms such as BKD trees for certain numeric/geo types, doc values for column-oriented access, and vector structures for kNN. You should not assume every data type in Elasticsearch is stored as an identical text posting list.

## 1. From Document-Oriented Lookup to Term-Oriented Lookup

### 1.1. Two Ways of Organizing Data

Suppose there are three documents:

| Illustrative Label | `body` Field Content |
|---|---|
| A | `Quick brown fox jumps` |
| B | `Quick blue fox runs` |
| C | `Brown fox sleeps` |

A document-oriented organization can be imagined as follows:

~~~text
A -> "Quick brown fox jumps"
B -> "Quick blue fox runs"
C -> "Brown fox sleeps"
~~~

With only this structure, answering “which documents contain `fox`?” may force the system to inspect the text of each document. At large scale and high query volume, such scanning is very expensive.

An **inverted index** flips the direction of the relationship: from “document → terms” to “term → documents containing the term”.

~~~text
body:blue  -> [B]
body:brown -> [A, C]
body:fox   -> [A, B, C]
body:jumps -> [A]
body:quick -> [A, B]
body:runs  -> [B]
body:sleeps-> [C]
~~~

This is a **logical model**, not Lucene's actual byte format. Inside a Lucene index, the dictionary and postings are organized per field and per segment, using compression, skip data, and metadata management techniques. A/B/C are just labels used in this lesson; they are **not** the `_id` or internal doc ID that Lucene actually assigns to a document.

### 1.2. What Is a Term?

A **term** can be understood as an indexed lexical unit within **a specific field**. For example:

~~~text
body:fox
title:fox
category:book
~~~

These three entries are distinct terms because the lookup path also includes the **field name**. Having `fox` appear in `body` does not automatically make `title:fox` match.

For a `text` field, terms are typically formed after an analyzer processes the text. For a `keyword` field, the entire value can be used as a single exact unit (after normalizer processing if configured). Therefore, the same input JSON string with different mappings or analyzers can produce different sets of terms.

In Lucene, storing fields, terms, and postings is the foundation that enables queries to retrieve documents without scanning the entire original content.

## 2. Tokenization: The Step Before Building the Inverted Index

### 2.1. The Analyzer Pipeline

At a conceptual level, the analysis pipeline for a `text` field may consist of:

~~~mermaid
flowchart LR
    I["Input string"] --> C["Char filters<br/>optional"]
    C --> T["Tokenizer"]
    T --> F["Token filters<br/>lowercase, stop, synonym..."]
    F --> O["Token stream<br/>term + position + offset"]
    O --> D["Term dictionary"]
    O --> P["Posting lists<br/>and position data"]
~~~

- **Char filter** processes input characters, for example transforming character patterns or normalizing certain text forms.
- **Tokenizer** splits text into tokens.
- **Token filter** can change uppercase/lowercase, keep/remove tokens, stem words, generate synonyms, or modify other attributes of the token stream.
- **Token stream** carries information including term characters, relative position, character offsets in the string, and several other attributes; not every attribute is necessarily written to postings.

Example using the `standard` tokenizer and `lowercase` filter:

~~~text
Input: "Quick brown fox jumps"

Token     Position             Offset [start, end)
quick     0                    [0, 5)
brown     1                    [6, 11)
fox       2                    [12, 15)
jumps     3                    [16, 21)
~~~

**Position** represents the order of a token in the stream. **Offset** indicates the start/end character positions in the string; `[start, end)` means inclusive of the start index and exclusive of the end index.

With the ASCII example above, character counting is straightforward. With complex Unicode, the way Elasticsearch/Lucene reports offsets is typically based on **UTF-16 code units**, and should not be assumed equal to UTF-8 bytes or the number of user-perceived characters.

### 2.2. Tokens Are Not Synonymous with Natural Language Words

A tokenizer based on punctuation/whitespace boundaries may treat components of a Vietnamese phrase as separate tokens even though they belong to the same multi-syllable word. For example, `"công nghệ thông tin"` may be split syllable by syllable if an appropriate Vietnamese analyzer is not used.

Therefore, the effectiveness of an inverted index depends heavily on **input text analysis**, especially regarding:

- Vietnamese with/without diacritics, compound words, abbreviations, and spelling variants.
- Synonyms or different product naming conventions.
- Typos, proper nouns, and technical terminology.
- Index-time analyzer configuration versus search-time analyzer during queries.

**Example:** if indexing produces the terms `elastic` and `search`, but the user's input query is not processed compatibly, the query may fail to find the expected documents. In that case, the issue lies in the mapping/analyzer or query logic, not necessarily missing data.

### 2.3. Token Positions Do Not Always Increment by Exactly 1

In a simple pipeline, positions are typically `0, 1, 2...`. However, when a filter removes stopwords, the position gap between remaining tokens can be greater than 1. Some filters handling synonyms or token graphs can also produce **multiple tokens at the same position**, or a single token spanning multiple positions.

Illustrative example assuming the analyzer removes `the` while preserving the position gap:

~~~text
Original string: "the quick fox"
the: position 0  -> removed
quick: position 1
fox: position 2
~~~

The result is not necessarily re-normalized to `quick@0`, `fox@1`. This position gap itself can affect phrase queries when the search-side analyzer is also involved in processing.

Do not infer positions from a token's display sequence number: observe the actual `position` attribute via `_analyze` or `_termvectors`.

## 3. Term Dictionary: From Term to Posting List Metadata

### 3.1. What Does the Term Dictionary Contain?

The **term dictionary** provides a way to look up terms within each field: which terms exist, statistics such as `docFreq`/`totalTermFreq` when supported by the codec, and information to access the corresponding postings data.

In the three-document model:

~~~text
Term dictionary for field body (lexicographical order)

blue
brown
fox
jumps
quick
runs
sleeps
~~~

Looking up `body:fox` starts from the dictionary, without needing to scan the original `body` strings again.

The term dictionary is typically organized to support efficient term lookup, leveraging prefixes and compression. Lucene uses a block-based term dictionary structure and a **term index** to locate blocks; exact details can vary by **Lucene version and codec**. For example, some versions use an FST structure for part of the term index, while newer codecs may use a specialized trie structure. When learning the concept, focus on the role of term lookup; do not treat one specific file or tree structure as invariant across all versions.

### 3.2. Distinguishing Document Frequency and Total Term Frequency

Two common statistics:

- **Document frequency (df):** the number of documents containing the term at least once.
- **Total term frequency (ttf):** the total number of times the term appears across the considered documents.

Example from the initial three documents:

| Term | Document List | `df` | `ttf` |
|---|---|---:|---:|
| blue | B | 1 | 1 |
| brown | A, C | 2 | 2 |
| fox | A, B, C | 3 | 3 |
| quick | A, B | 2 | 2 |
| runs | B | 1 | 1 |

In this example, each term appears at most once per document, so many rows have `df = ttf`.

If we change document A's content to `"Quick quick fox"`, then for `quick`:

~~~text
Posting quick:
  A -> freq=2, positions=[0, 1]
  B -> freq=1, positions=[0]

df(quick)  = 2  (present in A and B)
ttf(quick) = 3  (twice in A, once in B)
~~~

**Note:** Lucene statistics are computed in the context of a segment/shard and may reflect characteristics of deleted documents not yet cleaned up by merges. You should not treat `df` obtained from a shard-local API as an exact cluster-wide business count.

### 3.3. Prefix, Wildcard, and the Term Dictionary

A prefix query can match many terms starting with a given string. However, “finding terms in the dictionary” and “finding documents in postings” are two distinct phases. An overly broad prefix can expand into many terms, leading to high query cost even though the dictionary allows efficient term lookup.

Therefore, do not default to leading wildcards or very broad fuzzy queries on high-cardinality term fields without benchmarking. Depending on autocomplete goals, you can use `search_as_you_type`, n-grams, prefix, or specialized configurations; each option changes the number of terms and index size.

## 4. Posting List: Which Documents Does a Term Appear In?

### 4.1. What Is a Posting?

Each term has a **posting list**, which is a sequence of **postings**. Conceptually, a posting can contain:

~~~text
(term = body:fox)
  -> (docID, frequency, positions, [offsets/payloads if indexed])
~~~

Lucene's internal document ID differs from the public `_id` in the REST API. It can change when segments are merged and documents are rewritten. Never store Lucene doc IDs as durable business keys in an external system.

Lucene typically organizes postings in ascending doc ID order to advance quickly through lists, intersect/union results, and leverage compression/skip techniques. The specific binary format depends on the codec and version; Lucene does not store literal JSON strings like the table below.

### 4.2. Full Posting List for the Small Dataset

With an analyzer that lowercases and preserves tokens in order:

| Term | Logical Posting List |
|---|---|
| `blue` | B: freq 1, positions [1] |
| `brown` | A: freq 1, positions [1]; C: freq 1, positions [0] |
| `fox` | A: freq 1, positions [2]; B: freq 1, positions [2]; C: freq 1, positions [1] |
| `jumps` | A: freq 1, positions [3] |
| `quick` | A: freq 1, positions [0]; B: freq 1, positions [0] |
| `runs` | B: freq 1, positions [3] |
| `sleeps` | C: freq 1, positions [2] |

For `body:fox`:

~~~text
             term dictionary              posting list

body:fox ---------------------------> [A, f=1, pos=[2]]
                                        [B, f=1, pos=[2]]
                                        [C, f=1, pos=[1]]
~~~

The table only displays the data needed for the problem. Actual postings may separate doc IDs/frequencies from positions and other metadata for efficient compression, storage, and decoding.

### 4.3. AND: Intersecting Posting Lists

Suppose a query requires documents containing **both** `quick` and `fox`:

~~~text
P(quick) = [A, B]
P(fox)   = [A, B, C]
             |
             +----> Intersection = [A, B]
~~~

Conceptually, Lucene can traverse sorted posting lists, keeping only doc IDs that appear together. For long lists, skip/block-max techniques and query structures help optimize skipping or scoring unpromising documents, depending on the case.

**You cannot conclude which documents contain the phrase `"quick fox"` from the intersection alone**; A and B contain both terms, but they have a word in between.

### 4.4. OR: Unioning Posting Lists

For `brown OR blue`:

~~~text
P(brown) = [A, C]
P(blue)  = [B]
Union    = [A, B, C]
~~~

In Elasticsearch, AND/OR behavior at the `match` level depends on `operator`, while a `bool` query coordinates `must`, `should`, `filter`, and `must_not` with their own rules. Posting lists provide the foundation for execution, while Query DSL logic determines how they are combined.

### 4.5. How Does Frequency Affect Relevance Scoring?

When a term appears multiple times in a document, its frequency can contribute to **BM25** or another similarity algorithm. However, a document having high frequency **does not guarantee** it ranks first:

- Rare terms and common terms have different discriminative power, related to inverse document frequency.
- Field length and normalization mechanisms affect the score.
- Field boosts, query composition, filters, and score calculation methods can change ordering.
- Some field/index configurations do not store frequencies or norms, resulting in different scoring information.

For `fox`, which appears in all of A/B/C, the term itself is less discriminative than `jumps`, which only appears in A in the sample dataset. This is the intuition behind IDF, not a specific scoring formula.

## 5. Token Positions: Why Do Phrase Queries Need Order Information?

### 5.1. Position Is an Index in the Token Stream

Token positions for each document:

~~~text
A: quick@0  brown@1  fox@2  jumps@3
B: quick@0  blue@1   fox@2  runs@3
C: brown@0  fox@1   sleeps@2
~~~

A posting list containing only doc IDs tells you which documents have a term. But to know whether two terms are **adjacent in order**, the search engine also needs **position**.

For the phrase `"brown fox"` with an allowed gap of 0:

- A: `brown@1`, `fox@2` → adjacent, **match**.
- B: no `brown` → **no match**.
- C: `brown@0`, `fox@1` → adjacent, **match**.

For the phrase `"quick fox"`:

- A: `quick@0`, `fox@2` → one token in between, does not match exact phrase.
- B: `quick@0`, `fox@2` → does not match exact phrase.
- C: no `quick` → no match.

With `slop=1`, a one-token gap can be accepted, so A/B become candidate matches. Slop also has rules for order, transpositions, and token graphs; you should not generalize it to “skip at most N words” for all cases.

### 5.2. Distinguishing Phrase Queries and Boolean Queries

Two queries that look similar in text but differ in semantics:

~~~json
{
  "query": {
    "match": {
      "body": {
        "query": "brown fox",
        "operator": "and"
      }
    }
  }
}
~~~

The query above requires both terms to be present in the field; it **does not require them to be adjacent**. In the sample set, both A and C match; if there is a document containing `"brown dog fox"`, that document can still match the AND query.

~~~json
{
  "query": {
    "match_phrase": {
      "body": {
        "query": "brown fox",
        "slop": 0
      }
    }
  }
}
~~~

A phrase query checks ordered positions, so a document containing `"brown dog fox"` does not match when `slop=0`.

### 5.3. Position vs. Offset

Two attributes that often accompany each other but serve different purposes:

| Attribute | Example for token `fox` in A | Purpose |
|---|---|---|
| **Position** | 2 | Phrase search, relative distance, and token order |
| **Start offset** | 12 | Start position in the string |
| **End offset** | 15 | End position in the string |
| **Frequency** | 1 | Count of how many times the term appears in the document |

**Positions** answer “which token number in the token stream?”. **Offsets** answer “which character span produced this token?”. Highlighting may need offsets to extract the right snippet; phrase queries primarily rely on positions.

If an analyzer transforms text, offsets must be interpreted according to the analyzer's rules and encoding characteristics. You should not use positions to slice substrings of `_source`.

### 5.4. Positions Across Multiple Values of a Field

Elasticsearch allows a field to have multiple values:

~~~json
{
  "body": ["quick brown", "fox jumps"]
}
~~~

When values are analyzed within a field, Elasticsearch can insert a **position gap** between them (`position_increment_gap`). This prevents a phrase query from accidentally bridging the end of the first value with the start of the second value as if they were one contiguous sentence.

Gap configuration, analyzer, and field type affect actual behavior. If data consists of multiple independent parts, examine whether allowing phrase search to cross boundaries between parts truly matches business semantics.

### 5.5. Synonyms and Token Graphs: You Cannot Simply Store One Sequence of Positions

For example, `"nyc"` may be equivalent to `"new york city"`, yet the two expressions have different numbers of tokens. With graph-based synonym filters and phrase queries, the token stream can contain multiple valid paths. Elasticsearch/Lucene uses position information, position length, and appropriate query rewrites rather than simply matching a sequence incrementing by 1.

This is why you must test analyzers with real data—especially Vietnamese, place names, proper nouns, and synonymous phrases; do not pick a synonym filter just because single-word queries worked.

## 6. What Is Stored in the Inverted Index?

### 6.1. `index_options`

For term-based field types that support this setting, `index_options` determines how much information is recorded in the inverted index.

| `index_options` | Data Included in Postings | Primary Consequence |
|---|---|---|
| `docs` | Which documents contain the term | Supports checking term existence; no term frequency/position per configuration |
| `freqs` | Doc IDs and term frequency | Provides frequencies for scoring when similarity requires them |
| `positions` | Doc IDs, frequencies, positions | Foundation for phrase and proximity queries |
| `offsets` | Doc IDs, frequencies, positions, offsets | Adds character positions, useful for some highlighting mechanisms |

Higher levels include the information of previous levels. In **standard indices**, `text` typically defaults to `positions`; however, **some special index modes** may have different defaults. Check the documentation and mapping of your running Elasticsearch version, especially when working with column-oriented storage modes or specialized field types.

Example explicitly declaring position data:

~~~json
{
  "mappings": {
    "properties": {
      "body": {
        "type": "text",
        "index_options": "positions"
      }
    }
  }
}
~~~

Reducing indexed information can save some disk space, at the cost that certain query types or score calculations no longer work as before. For instance, you cannot require standard phrase search on a field without positions and expect Elasticsearch to infer term order from doc IDs alone.

### 6.2. `term_vector` Is Not “Enabling the Posting List”

**Postings with positions** are the structure serving search queries. **Term vectors** are a **document → term information** structure; Elasticsearch can store them separately to conveniently retrieve a document's terms, frequencies, positions, or offsets, depending on configuration.

Some options:

~~~text
term_vector: no                       # Default: do not store separate term vectors
term_vector: yes                      # Store per-document term list
term_vector: with_positions           # Add positions
term_vector: with_offsets             # Add offsets
term_vector: with_positions_offsets   # Add both positions and offsets
~~~

If `term_vector: no` is set, postings can still contain positions because `index_options` is configured independently. A phrase query does not require you to store term vectors. The `_termvectors` API can **generate information dynamically from the source and analyzer when possible**, even when term vectors were not previously stored; therefore, an API result does not by itself prove the field has stored term vectors.

Storing term vectors incurs extra disk overhead; enable it only when genuinely needed for a chosen feature or highlighter type and after measuring the benefit.

### 6.3. Distinguishing Structures Serving Different Read Patterns

| Structure | Primary Access Direction | Used For |
|---|---|---|
| **Inverted index / postings** | Field + term → document list | Match/term, lexical conditions, phrase/proximity |
| **Term vectors** | Document + field → terms and metadata | Term/document analysis, some highlighting methods |
| **Doc values** | Document + field → column-oriented values | Sorting, aggregations, scripts, and certain retrieval methods |
| **`_source` / stored fields** | Document → data to display/return | Fetching documents, displaying original data per configuration |
| **Norms** | Field/document-related metadata | Length/field-weight similarity calculations where applicable |

A single field can participate in multiple storage structures simultaneously. For example, `title` can be indexed into tokens for full-text search, returned in `_source`, and have a `title.keyword` subfield for sorting/aggregations. Consequently, index size **does not equal** the original JSON size plus a simple list of terms.

**In particular:** structures for vector search or numeric/geo values can differ from term postings; those capabilities exist within the same Elasticsearch product, but their physical layouts should not be conflated.

## 7. Segments, Shards, and How Lucene Organizes Data

### 7.1. A Primary Shard Is a Lucene Index

At the search storage layer, an Elasticsearch shard is backed by a Lucene index. A Lucene index consists of multiple **segments**. Each segment contains indexed data for a subset of documents, including the term dictionary and associated postings.

~~~mermaid
flowchart TB
    E["Elasticsearch index"] --> S1["Primary shard 0<br/>Lucene index"]
    E --> S2["Primary shard 1<br/>Lucene index"]
    S1 --> A["Segment A<br/>term dictionary + postings"]
    S1 --> B["Segment B<br/>term dictionary + postings"]
    S2 --> C["Segment C<br/>term dictionary + postings"]
    S2 --> D["Segment D<br/>term dictionary + postings"]
~~~

The diagram only illustrates an index with two primary shards and does not show replicas. Replica shards also hold indexed data to serve search and redundancy, rather than having “one shared posting list across the entire cluster”.

### 7.2. Term Dictionaries Are Per-Segment, Not One Cluster-Wide Table

Imagine segment A has `fox -> [doc 1, doc 3]` and segment B has `fox -> [doc 2]`. When searching for `fox` in a shard, Lucene must coordinate results across the segments being read, accounting for deleted/invalid documents.

From this:

- **Internal doc IDs belong to the segment/reader context.** After a merge, IDs can be reassigned.
- Updating a document usually corresponds to replacing the old version with a new one via the internal indexing mechanism; the old version may not disappear physically right away.
- **Search refresh** opens a new search view for recent changes.
- **Segment merge** combines eligible segments, discards dead data, and optimizes layout according to Lucene/Elasticsearch policies.
- **Flush/translog** relates to checkpoints and durability, and is not synonymous with refresh or merge.

Because segments are **immutable** in the core model, updates generally do not modify a posting directly inside an already-written segment like editing a cell in a table. This explains why segment count, merge cost, and uncollected deletions affect disk space, I/O, and performance.

### 7.3. Physical Formats Depend on Codec and Version

In a specific Lucene codec, data may be split across files such as:

~~~text
.tim   term dictionary
.tip   term index
.doc   doc IDs, frequencies, and skip data
.pos   token positions
.pay   payloads and some offset data
~~~

This is an **example of a Lucene codec format**, not a public API for applications to open/write, and file names/contents are not guaranteed to stay unchanged across all Lucene releases. Lucene may use block packing, doc ID delta compression, and other techniques to save space. When learning the architecture, understanding that **the dictionary points to postings** is more important than memorizing individual file extensions.

**Never manually edit or delete segment files in the data path** to “optimize the dictionary” or “delete postings” in Elasticsearch. Managing indices, shards, snapshot/restore, and storage lifecycle must go through supported APIs and mechanisms.

## 8. REST API Lab: Seeing Tokens, Terms, and Positions Yourself

The lab uses a new index in a practice environment. The commands below follow standard Elasticsearch **Kibana Dev Tools Console** syntax. The lab account needs permissions to manage indices, write, and read data. Do not run against production indices.

### 8.1. Create the Mapping

For predictable results, the lab uses the `standard` tokenizer and `lowercase` filter, keeping stopwords rather than removing them. The `body` field is configured to store positions in postings, and also stores term vectors with positions and offsets for easy inspection. The term vectors configuration is **for this lab**, not a prerequisite for phrase search.

~~~http
PUT /lucene_postings_demo
{
  "settings": {
    "analysis": {
      "analyzer": {
        "demo_lowercase": {
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "body": {
        "type": "text",
        "analyzer": "demo_lowercase",
        "index_options": "positions",
        "term_vector": "with_positions_offsets"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

On a cluster that already has an index with the same name, the creation request will fail. Use a new lab index or work in an environment where you are allowed to manage data. Changing the analyzer or `index_options` of an already indexed field may require creating a new index and reindexing.

### 8.2. Use `_analyze` to Observe the Token Stream

~~~http
POST /lucene_postings_demo/_analyze
{
  "field": "body",
  "text": "Quick brown fox jumps"
}
~~~

Illustrative abbreviated response:

~~~json
{
  "tokens": [
    {"token": "quick", "start_offset": 0, "end_offset": 5, "type": "<ALPHANUM>", "position": 0},
    {"token": "brown", "start_offset": 6, "end_offset": 11, "type": "<ALPHANUM>", "position": 1},
    {"token": "fox", "start_offset": 12, "end_offset": 15, "type": "<ALPHANUM>", "position": 2},
    {"token": "jumps", "start_offset": 16, "end_offset": 21, "type": "<ALPHANUM>", "position": 3}
  ]
}
~~~

The `type` name or metadata depends on the tokenizer/version, but the ASCII tokens and positions in the example are designed for easy comparison. If you see different results, inspect the actual mapping/analyzer before drawing conclusions.

### 8.3. Index Three Documents

~~~http
PUT /lucene_postings_demo/_doc/1?refresh=true
{
  "body": "Quick brown fox jumps",
  "category": "story"
}
~~~

~~~http
PUT /lucene_postings_demo/_doc/2?refresh=true
{
  "body": "Quick blue fox runs",
  "category": "story"
}
~~~

~~~http
PUT /lucene_postings_demo/_doc/3?refresh=true
{
  "body": "Brown fox sleeps",
  "category": "story"
}
~~~

Here `_id` is `1`, `2`, `3` for readability. **They are not necessarily Lucene doc IDs.** `refresh=true` makes the documents searchable immediately after the write command in the lab, but increases overhead if used heavily in real systems. In production, prefer a refresh strategy suited to the workload.

### 8.4. Inspect Term Vectors and Positions

~~~http
POST /lucene_postings_demo/_termvectors/1
{
  "fields": ["body"],
  "positions": true,
  "offsets": true,
  "term_statistics": true,
  "field_statistics": true
}
~~~

In the response, look for data shaped like the following (abbreviated and illustrative):

~~~json
{
  "term_vectors": {
    "body": {
      "terms": {
        "brown": {
          "term_freq": 1,
          "tokens": [
            {"position": 1, "start_offset": 6, "end_offset": 11}
          ]
        },
        "fox": {
          "term_freq": 1,
          "tokens": [
            {"position": 2, "start_offset": 12, "end_offset": 15}
          ]
        }
      }
    }
  }
}
~~~

You will see data for other terms besides the two excerpted in the example. When `term_statistics` is enabled, the API may return `doc_freq` and `ttf`; these statistics are **shard-scoped and approximate**, and should not be used in place of exact cluster-wide counts. Deleted documents not yet cleaned up and shard selection can also make numbers differ from intuition.

Try additionally:

~~~http
POST /lucene_postings_demo/_termvectors/2
{
  "fields": ["body"],
  "positions": true,
  "offsets": true
}
~~~

Document 2 will have `quick@0`, `blue@1`, and `fox@2`. Cross-check with the posting list table in the earlier section.

### 8.5. AND vs. Phrase

**AND query:**

~~~http
GET /lucene_postings_demo/_search
{
  "_source": ["body"],
  "query": {
    "match": {
      "body": {
        "query": "quick fox",
        "operator": "and"
      }
    }
  }
}
~~~

Expect to find documents `1` and `2` because both contain `quick` and `fox`.

**Exact phrase:**

~~~http
GET /lucene_postings_demo/_search
{
  "_source": ["body"],
  "query": {
    "match_phrase": {
      "body": {
        "query": "quick fox",
        "slop": 0
      }
    }
  }
}
~~~

Expect **no hits** because `quick@0` and `fox@2` are not adjacent in either document.

**Phrase allowing a one-position gap:**

~~~http
GET /lucene_postings_demo/_search
{
  "_source": ["body"],
  "query": {
    "match_phrase": {
      "body": {
        "query": "quick fox",
        "slop": 1
      }
    }
  }
}
~~~

Expect documents `1` and `2` to be able to match because there is exactly one token between the two terms. Ordering and scores between the two hits are not the focus of this example.

**Phrase `brown fox`:**

~~~http
GET /lucene_postings_demo/_search
{
  "_source": ["body"],
  "query": {
    "match_phrase": {
      "body": "brown fox"
    }
  }
}
~~~

Expect `1` and `3`. This case shows that phrase queries use positions rather than only a document's set of terms.

### 8.6. Distinguishing `term` and `match` Queries

~~~http
GET /lucene_postings_demo/_search
{
  "query": {
    "term": {
      "body": "quick"
    }
  }
}
~~~

With the lab's analyzer, the stored term is lowercase `quick`. A `term` query on a `text` field uses the exact term value provided and **does not perform full-text analysis on the input like `match`**.

~~~http
GET /lucene_postings_demo/_search
{
  "query": {
    "term": {
      "body": "Quick"
    }
  }
}
~~~

With the index and indexing setup created here, uppercase `"Quick"` usually does not match the lowercase `quick` term in the example. Meanwhile:

~~~http
GET /lucene_postings_demo/_search
{
  "query": {
    "match": {
      "body": "Quick"
    }
  }
}
~~~

`match` analyzes the query string using the appropriate analyzer, so it can find documents containing `quick`. This is an important distinction when choosing Query DSL constructs.

### 8.7. Checking Mapping Version and Configuration

~~~http
GET /lucene_postings_demo/_mapping
~~~

In the output, locate `body.index_options` and `body.term_vector`. If you test another index with `index_options: docs`, understand that you have omitted frequencies and positions at the postings level; phrase queries using positions will no longer have enough data. You do not have to create that index to complete the lab.

## 9. Common Misconceptions

**Misconception 1 — “A posting list is always a list of external API `_id`s.”**  
Incorrect. Lucene uses internal doc IDs within a segment/reader. Elasticsearch's `_id` is an application-level identifier used in API calls; updates/merges can cause internal doc IDs to change.

**Misconception 2 — “The term dictionary stores the entire original text.”**  
Incorrect. The dictionary serves term lookup and points to postings. To display original text, Elasticsearch uses appropriate stored data such as `_source` or stored fields per configuration. From tokenized terms alone, you cannot always faithfully reconstruct the original spaces, casing, and character order.

**Misconception 3 — “Having postings with doc IDs is enough for phrase search.”**  
Incorrect. Phrase/proximity queries require positions or a suitable equivalent mechanism. Knowing two terms co-occur does not tell you whether they are adjacent.

**Misconception 4 — “Position is a character offset.”**  
Incorrect. Position represents token position; offset is the character span. With synonyms, stopwords, multi-value fields, and complex analyzers, the relationship between tokens, positions, and offsets may not be linear as in simple examples.

**Misconception 5 — “Phrase search requires enabling `term_vector`.”**  
Incorrect. `index_options: positions` in postings and separately storing term vectors are two different decisions. Stored term vectors mainly help retrieve per-document term metadata for specific use cases.

**Misconception 6 — “Each Elasticsearch index has a single term dictionary.”**  
Incorrect at the physical level. Elasticsearch splits an index into shards; each shard uses a Lucene index consisting of multiple segments. Dictionaries and postings are organized per segment and per field, and results are coordinated at query time.

**Misconception 7 — “Repeating a term many times always makes a document win.”**  
Incorrect. BM25 also accounts for document frequency, field length, and other factors. There may also be boosts, filters, and alternative similarity settings in the mapping/query.

**Misconception 8 — “Changing an analyzer immediately fixes the old term dictionary.”**  
Incorrect. Already-indexed data has terms generated by the analyzer at write time. Changing the analyzer for existing data typically requires creating an appropriate new index and reindexing; changing search-time analysis does not rewrite existing postings.

## 10. Implications for Elasticsearch Design and Operations

### 10.1. Choose Mappings Based on How Users Search

| Requirement | Recommendation |
|---|---|
| Full-text search by name/description | `text` field with an appropriate analyzer |
| Exact filtering on product codes/statuses | `keyword` field or specialized data type |
| Ordered phrase search | Ensure positions are available and use a language-appropriate analyzer |
| Sorting/aggregating by exact values | Appropriate `doc_values`/multi-field, do not rely on `text` tokens |
| Analyzing individual tokens in a document | `_analyze` and `_termvectors` when needed; consider storing term vectors |
| Highlighting by word position in text | Check highlighter mechanism and corresponding offsets/term vectors requirements |
| Multi-word synonym queries | Design a synonym graph and search analyzer, and test phrase queries |
| Frequent prefix suggestions | Benchmark prefix, n-gram, or controlled `search_as_you_type` |

### 10.2. More Terms and More Positions Mean More Index Data

An analyzer that generates very many tokens (such as dense n-grams) can increase the size of the term dictionary and postings. Keeping positions, offsets, or stored term vectors can all increase storage costs. Conversely, trimming postings data to save space can break phrase features and reduce scoring information.

Measure on a realistic workload:

- Number of documents and field length distribution.
- Number of distinct terms and repetition levels.
- Proportion of single-term, phrase, fuzzy, prefix, and multi-field queries.
- Write throughput and update/delete ratio.
- Segment count, merge rate, CPU/I/O load, memory, and search latency.
- Disk cost under the active mapping and analyzer.

No single configuration is simultaneously the “smallest” and “fastest” for every application.

### 10.3. Shards and Segments Affect Both Queries and Operations

Postings for a term reside in per-segment structures; the system must coordinate results across segments and shards. More shards/segments do not unconditionally mean faster queries. Too many or overly small shards add overhead; overly large shards pose challenges for recovery and data movement. Merging controls segment count but consumes resources.

Monitor indexing, search, merge, segment count, and resource metrics, and evaluate shard/mapping changes on production-like datasets. Do not run force merge frequently on actively written indices just to “consolidate postings”; understand its impact and recommendations for each scenario.

### 10.4. Do Not Turn Lucene Structures into a Business Integration API

Stable application identifiers should be `_id` or an explicitly stored business key, not doc IDs inside postings. Java/Spring Data Elasticsearch applications should use REST/Java clients or appropriate abstractions to search and retrieve documents; opening `.tim`, `.doc`, or `.pos` files directly from the data path is not a valid integration approach.

Security and snapshots also apply at the supported cluster/index level. Concepts like `term`/`posting` explain search behavior; they do not replace access-control design, refresh/recovery planning, or backup policies.

## 11. Comprehension Exercises

### Exercise 1 — Build an Inverted Index by Hand

Given three documents:

~~~text
D1: "red green red"
D2: "green blue"
D3: "red blue blue"
~~~

Assume a lowercase, whitespace-splitting analyzer with positions starting at 0. Write the posting list for each term, including frequency and positions; compute `df` and `ttf`.

**Reference Answer:**

| Term | Postings | `df` | `ttf` |
|---|---|---:|---:|
| `red` | D1: freq 2, pos [0,2]; D3: freq 1, pos [0] | 2 | 3 |
| `green` | D1: freq 1, pos [1]; D2: freq 1, pos [0] | 2 | 2 |
| `blue` | D2: freq 1, pos [1]; D3: freq 2, pos [1,2] | 2 | 3 |

### Exercise 2 — AND/OR and Phrase

Still using D1–D3 above, find:

1. Documents matching `red AND green`.
2. Documents matching `red OR green`.
3. Documents matching the phrase `"green red"` with slop 0.
4. Documents matching the phrase `"red green"` with slop 0.

**Answer:** (1) D1; (2) D1, D2, D3; (3) D1 because `green@1` immediately precedes `red@2`; (4) D1 because `red@0` immediately precedes `green@1`. This example shows that a single document can contain both phrases at different positions.

### Exercise 3 — Why Did the Query Fail?

A `body` field is configured with `index_options: docs` and you send a `match_phrase` query for a two-word phrase. Explain what data is missing and two ways to handle it.

**Hint:** Postings are missing positions. If phrase search is a product requirement, create an appropriate index/mapping with positions and reindex the data. If you only need both words to co-occur, consider combining term/`match` queries with AND, though that has different semantics from a phrase query.

### Exercise 4 — Verifiable Hands-On Practice

On `lucene_postings_demo`, perform in order:

1. Run `_analyze` with `"Quick brown fox jumps"`.
2. Call `_termvectors/1` to inspect positions and offsets of `brown` and `fox`.
3. Run `match_phrase` for `"brown fox"` and then `"quick fox"`.
4. Change `slop` from 0 to 1 for `"quick fox"`.
5. Explain the results using the posting table you built, rather than just naming the returned documents.

If results differ from expectations, record the mapping, analyzer, data, Elasticsearch version, and full request. These inputs are needed to explain discrepancies.

## 12. Key Takeaways

- **Analyzers** determine which tokens/terms are created at index time and used at query time.
- **The term dictionary** lets you look up a term within a field and locate its metadata/posting list.
- **A posting list** identifies documents containing a term; it may include frequencies, positions, and offsets depending on the mapping.
- **Positions** indicate token order/distance, forming the basis for phrase and proximity queries.
- **Offsets** describe character spans, useful for certain highlighting modes.
- **Segments** are immutable Lucene storage units; a shard can contain multiple segments, and merges/refreshes affect searchability and operations.
- **`index_options` and `term_vector`** control different data layers; do not confuse them with `_source` and `doc_values`.

With these concepts, you can move from “tweaking Query DSL until it works” to **explaining why a document matches or does not match**, choosing suitable mappings/analyzers, and recognizing when index optimizations alter search semantics.

## References

1. [Elastic — `index_options` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/index-options): `docs`, `freqs`, `positions`, and `offsets` levels in the inverted index.
2. [Elastic — `term_vector` mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/term-vector): per-document stored term vector options.
3. [Elastic — Get term vector information API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-termvectors): positions, offsets, term statistics, and statistical accuracy limitations.
4. [Elastic — `doc_values`](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values): distinguishing the inverted index for term lookup from column-oriented structures for sorting/aggregations.
5. [Elastic — Merge settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/merge): relationship between shards, Lucene indices, segments, and merges.
6. [Apache Lucene — Lucene103PostingsFormat](https://lucene.apache.org/core/10_3_1/core/org/apache/lucene/codecs/lucene103/Lucene103PostingsFormat.html): example codec documentation describing the term dictionary, term index, postings, and token positions. Details vary by Lucene version.
