# Full-Text Search: Documents, Tokens, Inverted Indexes, and Relevance

## 1. From Substring Matching to Searching by Meaning

Suppose a learning platform has tens of thousands of articles. A learner types:

> how to index for fast text search

The system needs to find the article **“Chỉ mục đảo trong công cụ tìm kiếm”** (“Inverted Index in Search Engines”), even if the title does not contain the exact words the user typed. It should also rank an in-depth article about inverted indexes ahead of a page that only happens to mention “text search” once at the bottom.

This is the **full-text search** problem: transforming text into searchable units, building an index structure over those units, retrieving candidate documents, and **ranking by relevance**.

Unlike looking up a single record by primary key, text search faces several distinct challenges:

- One concept has multiple spellings or abbreviations: “cơ sở dữ liệu”, “CSDL”, “database”.
- Users may omit diacritics, make a typo, or reorder words.
- A word can appear across many documents while carrying vastly different discriminative power.
- Fields such as **title**, **description**, **content**, and **tags** carry different levels of importance.
- Users expect the best matches at the top, typically viewing only the first 10–20 results.
- Documents can be updated, deleted, have visibility restricted, or change publication status.

In the NoSQL landscape, a **search engine / search database** is a specialized storage and query system. Elasticsearch, OpenSearch, Solr, and Lucene (the search library embedded inside many systems) are commonly cited for these workloads. However, full-text search can also be provided by an RDBMS or another managed service; you do not have to deploy a separate NoSQL system if your existing stack already meets requirements.

This lesson focuses on the conceptual chain:

~~~text
Source documents
    ↓
Text analysis into tokens
    ↓
Inverted index (token → documents containing the token)
    ↓
Candidate set retrieval
    ↓
Relevance scoring and filter evaluation
    ↓
Sorting, pagination, and result display
~~~

## 2. Documents: The Fundamental Search Unit

### 2.1. A Document Is Not Necessarily a File

In a search engine, a **document** is the unit of data indexed and returned as a search result. It can represent:

- A lesson or article.
- A product in a catalog.
- A job posting or profile.
- A customer support ticket.
- A technical documentation page.
- An event record searchable in logs.

Example document indexed for a lesson platform:

~~~json
{
  "id": "lesson-104",
  "tenantId": "academy-a",
  "title": "Chỉ mục đảo trong tìm kiếm toàn văn",
  "description": "Giải thích token, posting list và cách xếp hạng kết quả.",
  "content": "Công cụ tìm kiếm thường phân tích văn bản...",
  "tags": ["nosql", "search", "indexing"],
  "language": "vi",
  "status": "PUBLISHED",
  "publishedAt": "2026-10-01T08:00:00Z",
  "popularity": 128
}
~~~

A document contains multiple **fields**, each of which can be processed differently:

| Field | Appropriate processing | Reason |
| --- | --- | --- |
| id | Exact value (keyword/ID) | Locate, update, and delete the exact document |
| tenantId | Exact value | Scope data to the owning tenant |
| title | Analyzed text (text) | Search by words/phrases and compute relevance score |
| description | Analyzed text | Provide additional relevance context |
| content | Analyzed text | Search within the article body |
| tags | Usually exact match/selection | Filter by normalized tags |
| status | Exact value | Show only published articles |
| publishedAt | Date/time | Filter date ranges and sort by recency |
| popularity | Numeric | Serves as a business ranking signal if needed |

**A document is a unit of search, not necessarily the system of record.** A transactional database may store the authoritative articles while the search system holds a read-optimized projection. In that case, synchronization rules between the two stores are required.

### 2.2. Distinguish Source Data, Indexed Data, and Returned Data

Three representations can differ:

1. **Source document:** The content and metadata managed by the system.
2. **Indexed representation:** Tokens, positions, statistics, and structures for fast lookup.
3. **Stored/projected fields:** Fields returned in results or used for highlighting.

Not every search engine stores the full source document in the same way, and not every field needs to go into the inverted index. A good design indexes only the fields needed for querying, while storing fields used for filtering, sorting, or display via the appropriate mechanism.

### 2.3. Choosing Document Boundaries

If a lesson has multiple chapters, you could index:

- **One document per lesson:** Returns one result per lesson, though long documents make pinpointing the matching section harder.
- **One document per section/chapter:** Locates specific passages more accurately, but can return multiple hits from the same lesson that must be grouped in the application layer.
- **One document per related entity:** For example products, categories, and reviews when each has its own lifecycle and search pattern.

Document boundaries affect length, relevance scores, highlighting, updates, and pagination. Do not split or merge documents merely because JSON structure makes it convenient; base boundaries on **the unit users expect to receive as a single result**.

## 3. Tokens: From Text Strings to Searchable Units

A search engine does not simply compare an entire block of text as one monolithic string. It uses an **analyzer** to convert input text into a stream of tokens.

Simple example:

~~~text
Text:  "Tìm kiếm văn bản với chỉ mục đảo!"

Lowercased and punctuation stripped:
       "tìm kiếm văn bản với chỉ mục đảo"

Illustrative tokens:
       [tìm, kiếm, văn, bản, với, chỉ, mục, đảo]
~~~

This example intentionally splits syllables so the process is easy to see. **Vietnamese cannot always be word-segmented accurately by spaces alone**: “cơ sở dữ liệu” or “học máy” consist of multiple syllables forming meaningful compound words. A production analyzer may need a dedicated word segmenter alongside Unicode and Vietnamese diacritic handling.

### 3.1. Common Steps Inside an Analyzer

~~~mermaid
flowchart LR
    A["Raw text"] --> B["Char filters<br/>Normalize characters"]
    B --> C["Tokenizer<br/>Split units"]
    C --> D["Token filters<br/>Transform or drop tokens"]
    D --> E["Token stream<br/>term + position"]
~~~

**Character filters** can modify characters before tokenization, such as normalizing whitespace or handling equivalent character forms. Be cautious with transformations that strip diacritics or alter meaning.

**Tokenizers** determine token boundaries. Tokenizers may split by words, characters, or n-grams. This choice dictates which query types will work well.

**Token filters** can:

- Lowercase text.
- Remove stop words when justified.
- Normalize diacritics or spelling according to rules.
- Stem words to their roots in supported languages.
- Inject synonyms into the token stream.
- Generate variants for autocomplete when required by the design.

An analyzer does not have to include every step above. Each step carries trade-offs and risks collapsing distinctions between different words.

### 3.2. What Information Does a Token Carry?

A token usually contains more than just text characters. Attributes may include:

| Attribute | Meaning |
| --- | --- |
| term | Analyzed token value, e.g., “search” |
| position | Relative position in the token stream, supporting phrase queries |
| startOffset/endOffset | Character offsets in the original text, supporting highlighting |
| positionIncrement | Positional gap between tokens |
| token type/payload | Extra metadata depending on tokenizer and engine |

Not every system stores all of these fields in the inverted index; settings for **positions, offsets, and term vectors** determine which query/highlight capabilities are supported and their storage overhead.

### 3.3. Token Position Example

Text:

~~~text
"chỉ mục đảo giúp tìm kiếm nhanh"
~~~

An illustrative analyzer may emit:

| Token | Position |
| --- | ---: |
| chỉ | 0 |
| mục | 1 |
| đảo | 2 |
| giúp | 3 |
| tìm | 4 |
| kiếm | 5 |
| nhanh | 6 |

To match the phrase **“chỉ mục đảo”**, the engine needs to know not only that the document contains the three tokens **chỉ**, **mục**, and **đảo**, but also that they appear consecutively in that exact order. Position information distinguishes:

~~~text
"chỉ mục đảo"           -> matches the phrase
"đảo thứ tự chỉ mục"    -> contains the syllables but does not match that phrase
~~~

### 3.4. Index-Time vs. Query-Time Analyzers

A user's search input must be transformed into tokens compatible with those stored in the index:

~~~text
Index time:
    "Tìm Kiếm" -> [tìm, kiếm]

Search time:
    "tìm kiếm" -> [tìm, kiếm]
~~~

If indexing strips diacritics while querying keeps them (or vice versa), matches can be missed. Conversely, stripping all diacritics on both sides causes **“ma”**, **“má”**, and **“mã”** to collide, producing false positives.

For Vietnamese, one design maintains both an **accented search field** and an **accent-folded helper field**, boosting accented matches higher. The exact implementation depends on the analyzer and user behavior. Never assume an analyzer named “standard” segments Vietnamese accurately across all content types.

## 4. Inverted Index: The Core Data Structure

### 4.1. Forward Index vs. Inverted Index

When storing data document by document:

~~~text
Doc 1 -> [tìm, kiếm, văn, bản, chỉ, mục, đảo]
Doc 2 -> [chỉ, mục, đảo, tìm, kiếm]
Doc 3 -> [cơ, sở, dữ, liệu, truy, vấn]
~~~

To find the word **“đảo”**, the naive approach reads every document and scans inside each text. As document count grows, full scans become prohibitively expensive.

An **inverted index** reverses the lookup direction:

~~~text
term -> list of documents containing the term
~~~

Example:

| Term | Posting list (doc IDs) |
| --- | --- |
| tìm | [1, 2] |
| kiếm | [1, 2] |
| chỉ | [1, 2] |
| mục | [1, 2] |
| đảo | [1, 2] |
| văn | [1] |
| bản | [1] |
| cơ | [3] |
| sở | [3] |
| dữ | [3] |
| liệu | [3] |

When a user queries **“chỉ mục đảo”**, the engine looks up the posting lists for the three terms and combines them according to query rules instead of scanning every full document.

### 4.2. What Does a Posting Contain?

In a real inverted index, a posting may hold:

~~~text
term = "đảo"
    docId=1, frequency=1, positions=[7]
    docId=2, frequency=1, positions=[2]
~~~

Key fields:

- **document ID:** document containing the token.
- **term frequency (tf):** how many times the token appears in the document or field.
- **positions:** positions of occurrences, supporting phrase/proximity queries.
- **offsets:** depending on storage configuration, maps tokens back to character spans in the source text.
- **field context/norms:** field length statistics or per-field metadata used for scoring.

Posting lists are typically stored in an order suited for efficient intersection, union, and traversal, and compressed to save space. Physical file names and structures depend on the engine; this is a **logical** mental model, not a universal file format.

### 4.3. AND and OR Queries on Posting Lists

Suppose:

~~~text
chỉ    -> [D1, D2, D7, D9]
mục    -> [D1, D2, D8, D9]
đảo    -> [D1, D2, D9]
~~~

A query requiring all three terms uses **intersection**:

~~~text
[D1, D2, D7, D9]
∩ [D1, D2, D8, D9]
∩ [D1, D2, D9]
= [D1, D2, D9]
~~~

A query accepting at least one term uses **union**:

~~~text
[D1, D2, D7, D8, D9]
~~~

AND results are narrower than OR, though they may miss relevant articles using synonyms. OR results have higher recall, yet require **ranking** to push documents matching more terms and higher-weight fields to the top.

**Note:** AND over tokens only proves co-occurrence; it does not prove adjacency. Phrase queries must check positions.

### 4.4. Why Are Inverted Indexes Fast?

Keyword lookup runs against precomputed data structures:

1. Locate the term ID or pointer to its posting list.
2. Read the corresponding candidate document list.
3. Combine posting lists per the Boolean query or optimized execution algorithm.
4. Score matching candidate documents.
5. Return top-K results and display metadata.

Engines may use trie/FST term dictionaries or other structures, posting compression, skip lists, and top-K pruning algorithms to avoid evaluating all candidates unnecessarily. As a result, search engines can return top relevant hits from huge text collections.

However, searching for a very common term, under-selective queries, or broad wildcards can still consume heavy CPU, memory, and I/O. **Having an inverted index does not make every text query cheap.**

## 5. Building an Index from a Small Text Collection

Given three documents:

~~~text
D1: "Tìm kiếm văn bản với chỉ mục đảo"
D2: "Chỉ mục đảo tăng tốc tìm kiếm"
D3: "Cơ sở dữ liệu hỗ trợ truy vấn"
~~~

To keep the math easy to follow, we lowercase and split syllables by spaces; specialized Vietnamese word segmentation, stop words, or synonyms are not applied yet.

### 5.1. Assigning Token Positions

~~~text
D1:
  tìm(0), kiếm(1), văn(2), bản(3),
  với(4), chỉ(5), mục(6), đảo(7)

D2:
  chỉ(0), mục(1), đảo(2), tăng(3),
  tốc(4), tìm(5), kiếm(6)

D3:
  cơ(0), sở(1), dữ(2), liệu(3),
  hỗ(4), trợ(5), truy(6), vấn(7)
~~~

### 5.2. Creating Posting Lists

~~~text
"tìm"  -> (D1, tf=1, pos=[0]), (D2, tf=1, pos=[5])
"kiếm" -> (D1, tf=1, pos=[1]), (D2, tf=1, pos=[6])
"chỉ"  -> (D1, tf=1, pos=[5]), (D2, tf=1, pos=[0])
"mục"  -> (D1, tf=1, pos=[6]), (D2, tf=1, pos=[1])
"đảo"  -> (D1, tf=1, pos=[7]), (D2, tf=1, pos=[2])
"cơ"   -> (D3, tf=1, pos=[0])
~~~

### 5.3. Evaluating a Query

Query **“chỉ mục đảo”**:

1. The query analyzer emits **[chỉ, mục, đảo]**.
2. Each term's posting list contains both **D1** and **D2**.
3. If evaluated as an AND query, both D1 and D2 are candidates.
4. If evaluated as a phrase query, positions show:
   - D1 contains **chỉ(5) mục(6) đảo(7)**.
   - D2 contains **chỉ(0) mục(1) đảo(2)**.
5. Both match the phrase; other signals decide which ranks first, such as field match, field length, popularity, or publication time.

For the query **“cơ sở dữ liệu”**, only D3 has the matching tokens in this example. The system can return D3 quickly without scanning the text of D1 and D2.

### 5.4. How Is the Index Updated?

When D4 is added, posting lists for new or existing terms must be updated. Lucene-based engines typically organize data into immutable **segments**: new documents land in new segments, and small segments merge over time. Deletions and updates are handled by marking old documents as deleted and writing new versions, with merges later reclaiming obsolete data.

This creates operational trade-offs:

- Frequent updates/deletes increase indexing and segment-merge work.
- Refreshing so new documents become searchable does not necessarily mean flush/sync and full durability guarantees have completed.
- Newly written documents may not appear immediately depending on the system's **near real-time** model.
- The index can exceed raw source text size because it stores postings, positions, norms, and metadata.

## 6. Query Syntax: Text Search Is More Than Equality Checks

Search engines commonly support many query types:

| Type | Example | Intent |
| --- | --- | --- |
| Exact term | status = PUBLISHED | Filter normalized values |
| Full-text match | “tìm kiếm văn bản” | Search relevant tokens |
| AND | “chỉ” AND “mục” | Require all terms |
| OR | “chỉ” OR “mục” | Require at least one term |
| Phrase | “chỉ mục đảo” | Tokens adjacent/near in the right order |
| Prefix | “tim*” | Expand by token prefix |
| Fuzzy | “databse” near “database” | Tolerate bounded character edits |
| Range/filter | publishedAt from date A to B | Narrow by metadata |
| Fielded search | title contains “NoSQL” | Prioritize/search within a specific field |
| Boolean combination | required status + relevant text | Combine filter conditions and text search |

These query types are **general concepts**; exact syntax, support level, and algorithms depend on the search engine.

### 6.1. How Does Match Differ from Exact Term?

Suppose the title field is analyzed:

~~~text
original title: "Tìm kiếm văn bản"
tokens:         [tìm, kiếm, văn, bản]
~~~

A **match “tìm kiếm”** query also runs through an analyzer into tokens and searches under the configured semantics. By contrast, a **term** query looks up an exact value in the index dictionary. Running a raw term query with the full string “Tìm kiếm” against an analyzed field may find no exact match at all.

Therefore, a common design is:

~~~text
title          -> text, for full-text search
title.keyword  -> keyword, for exact match / sort / aggregation when needed
~~~

This is a **multi-field** pattern used by some engines; it is not a universal default field name. Exact matches on codes, statuses, tags, and tenant IDs should use fields that are not tokenized as natural language text.

### 6.2. Phrase Queries and Proximity

Phrase queries check whether tokens appear in matching relative positions:

~~~text
Query: "tìm kiếm"

Document A: "công cụ tìm kiếm"          -> adjacent, in order
Document B: "tìm cách tối ưu phép kiếm" -> not a contiguous phrase
~~~

Some systems allow **slop**: the maximum positional distance or transposition permitted between tokens. Larger slop increases recall at the risk of returning less precise hits.

In Vietnamese, if an analyzer merges syllables into compound tokens, phrase semantics depend on the generated token stream and positions. Always inspect analyzer output before relying on phrase queries for organization names, product names, or domain terms.

### 6.3. Prefix, Wildcard, Fuzzy, and Autocomplete

A user types “elas” expecting “Elasticsearch”, or types “databse” expecting “database”. Solutions include prefix queries, fuzzy matching, n-gram/edge n-gram indexing, completion suggesters, or dedicated suggestion indexes.

Do not treat these as interchangeable:

- **Prefix** matches tokens starting with a given prefix.
- **Wildcard** matches character patterns and can be very expensive if patterns are broad or start with a leading wildcard.
- **Fuzzy** uses edit distance or approximate matching to tolerate typos.
- **Edge n-gram** generates prefixes at index time for search-as-you-type, increasing index size.
- **Completion suggester** is typically optimized for short prefix suggestions rather than replacing full search queries.

For autocomplete, use a dedicated field/index and enforce limits on input length, suggestion count, and request rate to protect resources.

## 7. Relevance: Why Do Documents Matching the Same Tokens Rank Differently?

An inverted index identifies **which documents might be relevant**. Yet users want the **most relevant** results at the top. Search engines typically compute a **relevance score** for each candidate document.

Example:

~~~text
Query: "chỉ mục đảo"

Doc A:
  title = "Chỉ mục đảo"
  content = "Giải thích cách tạo inverted index..."

Doc B:
  title = "Tổng quan NoSQL"
  content = "... một số hệ có chỉ mục đảo ..."
~~~

Both A and B contain the searched terms. Yet most applications want A ranked ahead of B because:

- Direct match in **title**.
- The phrase appears accurately and prominently.
- A's content is more focused on the topic.
- Other quality signals may favor A.

There is no single “universally correct” relevance score across all products. It is an **evaluation function** tuned to user behavior and search objectives.

## 8. TF, DF, and IDF: Three Foundational Statistics

### 8.1. Term Frequency (TF)

**TF(t, d)** is how often term **t** appears in document **d** (or in a given field).

Example:

~~~text
Doc A: "NoSQL và tìm kiếm trong NoSQL"
TF("NoSQL", A) = 2
~~~

A term appearing multiple times often indicates topical focus. However, repeating a word 1,000 times should not automatically make a document dominate; practical ranking functions apply **saturation** to limit diminishing returns from high TF.

### 8.2. Document Frequency (DF)

**DF(t)** is the number of documents containing term **t**. If 9,900 out of 10,000 documents contain “bài” (“article”), that word has little value for distinguishing results. If only 30 documents contain “inverted”, it is a much stronger discriminator.

Example:

| Term | N = 10,000 documents | DF | Discriminative power (intuitive) |
| --- | ---: | ---: | --- |
| bài | 10,000 | 9,900 | Low |
| dữ liệu | 10,000 | 6,500 | Moderate or low |
| chỉ mục đảo | 10,000 | 120 | Higher |
| Lucene | 10,000 | 80 | Higher |

These numbers are illustrative; a phrase's DF is not necessarily treated identically to a single term's DF.

### 8.3. Inverse Document Frequency (IDF)

**IDF** increases the weight of rarer terms across the corpus. A simple conceptual form:

\[
\operatorname{IDF}(t) \approx \log \frac{N}{DF(t)}
\]

Where **N** is the total number of documents and **DF(t)** is the number of documents containing term t. Production algorithms use smoothed formulas, adjustments for very small/large DF, and implementation-specific details.

Key takeaways:

- Terms present in nearly every document contribute little discriminative score.
- Rare yet relevant terms help identify on-topic documents.
- TF and IDF alone are insufficient; field length, positions/phrases, and business signals also matter.

**IDF is not true semantic importance.** An ultra-rare random code has high IDF even if it is unhelpful to the user.

## 9. BM25: A Widely Used Text Ranking Model

Many Lucene-based search systems use variants of **BM25 (Best Matching 25)** to rank text queries. BM25 combines term rarity, term frequency, and document length.

A commonly used form:

\[
\operatorname{BM25}(q,d)=
\sum_{t\in q}
\operatorname{IDF}(t)
\cdot
\frac{TF(t,d)(k_1+1)}
{TF(t,d)+k_1\left(1-b+b\frac{|d|}{\mathrm{avgdl}}\right)}
\]

Where:

- **q:** query; **d:** document being scored.
- **TF(t, d):** number of times token t appears in d.
- **IDF(t):** rarity of t across the corpus.
- **|d|:** length of d as defined by the engine.
- **avgdl:** average document/field length across the collection.
- **k₁:** parameter controlling TF saturation.
- **b:** parameter controlling length normalization, typically in 0–1.

A smoothed IDF form used in many BM25 references:

\[
\operatorname{IDF}(t)=
\ln\left(1+
\frac{N-DF(t)+0.5}{DF(t)+0.5}
\right)
\]

Engines and versions may differ in exact formulas, default parameters, field norms, per-shard/segment statistics, and multi-field combination. These equations explain the mechanism; **do not use them to assert exact scores produced by a specific engine**.

### 9.1. TF Increases with Diminishing Returns

An article mentioning “chỉ mục” (“index”) three times is usually more relevant than one mentioning it once. Yet an article repeating the phrase 300 times should not receive 100x the score. The fractional term in BM25 bounds the marginal gain from higher TF.

### 9.2. Document Length Affects Score

Suppose two documents each contain “inverted index” once:

- A short document mostly discussing inverted indexes.
- A 20,000-word document mentioning the phrase once in passing.

BM25 tends to score the shorter document higher via **length normalization**, all else being equal. The exact effect depends on parameter **b** and the scored field.

### 9.3. BM25 Scores Are Not Probabilities

A score of **12.4** does not mean “12.4% match” or “12.4/100 confidence.” Scores are **relative values within the context of one query, one index, and one ranking configuration**. Do not compare raw scores across two different queries or indexes as if they shared an absolute scale without proper normalization.

## 10. Field Boosting and Other Ranking Signals

In an article, a keyword appearing in **title** usually carries stronger meaning than appearing in a minor body sentence.

A conceptual formula:

~~~text
textScore =
    3.0 × relevance(title)
  + 1.5 × relevance(description)
  + 1.0 × relevance(content)
~~~

**Boosts** express product priorities; no fixed set of weights suits every dataset. Additional signals can be combined:

- **Phrase match:** prefer exact phrase occurrences.
- **Freshness:** newer documents, when recency aligns with search intent.
- **Popularity/engagement:** views, helpful votes, click-through rate; guard against signal manipulation.
- **Quality/authority:** review status and source trustworthiness.
- **Business rules:** prefer the user's current language or collection.
- **Semantic similarity:** incorporate embedding-based retrieval when meaning diverges from surface wording.

Ranking example:

~~~text
finalScore =
    textScore
  + boundedFreshnessBoost
  + boundedQualityBoost
~~~

This function is illustrative only. Directly adding components on mismatched scales lets one signal overwhelm all others. Search systems typically offer function scores, rescorers, or dedicated ranking pipelines to control signal combination.

### 10.1. Newer Is Not Always Better

For the query **“API phiên bản mới nhất”** (“latest API version”), recent articles matter. Yet for **“định nghĩa chỉ mục đảo”** (“inverted index definition”), an older foundational article can remain more accurate and helpful than a newer one. Unconditionally boosting freshness can push less relevant content to the top.

### 10.2. Keyword Search vs. Semantic Search

**Lexical search** relies on tokens and inverted indexes; it excels at product codes, proper nouns, technical identifiers, and exact phrases. **Semantic/vector search** relies on embeddings; it can retrieve conceptually related documents despite differing wording. Both complement each other in **hybrid search**.

Example:

~~~text
Query: "đừng để dữ liệu đã ghi bị mất khi máy hỏng" ("do not lose written data when a machine crashes")

Lexical:
  finds documents containing tokens close to the query words

Semantic:
  can retrieve articles on "durability" and "write-ahead log"
  even if the text does not repeat the query's exact words
~~~

Vector search does not fully replace inverted indexes: it can miss exact identifiers, struggle with rare numbers, or return topically similar results that violate required constraints. Combining them requires relevance testing and proper authorization filtering.

## 11. Query Example Combining Search, Filtering, and Boosting

Suppose the lesson system stores:

~~~json
{
  "id": "lesson-104",
  "tenantId": "academy-a",
  "title": "Chỉ mục đảo trong tìm kiếm",
  "description": "Tìm hiểu cách token dẫn tới posting list.",
  "status": "PUBLISHED",
  "language": "vi"
}
~~~

Requirement:

> Find published lessons of academy-a about “chỉ mục đảo”, prioritizing title over description.

The example below uses **Elasticsearch/OpenSearch**-style DSL to illustrate the idea; field names, analyzers, and mappings must be configured accordingly in a real system.

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "academy-a" } },
        { "term": { "status": "PUBLISHED" } }
      ],
      "should": [
        {
          "match": {
            "title": {
              "query": "chỉ mục đảo",
              "boost": 3
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "chỉ mục đảo",
              "boost": 1
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  },
  "size": 20
}
~~~

Explanation:

1. **filter** enforces the exact tenant and status without contributing to text relevance score.
2. **should** provides two relevance clauses: title and description.
3. **boost = 3** gives title matches stronger weight than description matches according to how the engine combines scores.
4. **minimum_should_match = 1** requires at least one text-matching clause to match.
5. **size = 20** limits returned results.

In production, you typically add body fields, phrase boosts, language filters, deterministic tie-breaking sorts, highlights, and pagination. More importantly, **tenant/permission filters must execute server-side in the query path**, not only after results reach the client.

### 11.1. Why Filters Differ from Scores

Status **PUBLISHED** is a **visibility gate**, not evidence that a document says more about “chỉ mục đảo”. Putting status into scoring instead of filtering could let DRAFT documents leak into results.

Similarly:

- **Permission/tenant filters**: mandatory constraints.
- **Date or document-type filters**: mandatory constraints when required.
- **Title keyword match**: relevance signal.
- **Freshness/popularity**: secondary ranking signals when appropriate.

Separating gates from signals preserves correctness and makes rankings explainable.

### 11.2. Verifying Queries with Controlled Test Cases

Prepare test documents:

~~~text
Doc A: title = "Chỉ mục đảo", status = PUBLISHED, tenant = academy-a
Doc B: title = "NoSQL tổng quan", description = "Có nói về chỉ mục đảo",
       status = PUBLISHED, tenant = academy-a
Doc C: title = "Chỉ mục đảo", status = DRAFT, tenant = academy-a
Doc D: title = "Chỉ mục đảo", status = PUBLISHED, tenant = academy-b
~~~

For a user in **academy-a**, valid results include only A and B. A should rank ahead of B due to the title boost. C is excluded by status, and D is excluded by tenant. A sound search engine must get **both filtering logic and relevance ordering** right.

## 12. Vietnamese Search: Design Details to Plan For

Vietnamese is a tonal language with multi-syllable words separated by spaces. An analyzer that merely lowercases and splits on spaces can lose semantic accuracy.

### 12.1. Syllable Splitting vs. Word Segmentation

~~~text
Text: "cơ sở dữ liệu quan hệ"

Whitespace splitting:
  [cơ, sở, dữ, liệu, quan, hệ]

Word/compound segmentation in a segmenter-enabled design:
  [cơ_sở_dữ_liệu, quan_hệ]
~~~

Actual token output depends on the segmentation algorithm. For technical domains, evaluate recognition of compounds like **“học máy”**, **“khóa chính”**, **“chỉ mục đảo”**, **“sơ đồ đồ thị”**, and product names.

Some systems support n-grams, custom dictionaries, or language tokenizer plugins; test real behavior and maintenance cost across engine upgrades.

### 12.2. Accented and Accent-Free Search

~~~text
Query A: "cơ sở dữ liệu"
Query B: "co so du lieu"
~~~

Users often expect both queries to find relevant articles. Yet folding diacritics creates ambiguity:

~~~text
ma, má, mà, mã, mạ -> ma
~~~

One approach maintains two search paths:

~~~text
title.vi_exact  -> preserves diacritics, Vietnamese analyzer
title.vi_folded -> controlled diacritic folding
~~~

When a query includes diacritics, prioritize matches on **vi_exact** and use **vi_folded** to boost recall. When a query omits diacritics, supplement ranking with phrase matches, categories, or search interaction signals. Never equate accent-free matching with “exact matching.”

### 12.3. Synonyms and Domain Terminology

Examples:

~~~text
CSDL ↔ cơ sở dữ liệu
full-text search ↔ tìm kiếm toàn văn
inverted index ↔ chỉ mục đảo
~~~

Synonyms can be expanded at index time, query time, or both. Each choice has trade-offs:

- Index-time expansion may require reindexing when the dictionary changes.
- Query-time expansion eases dictionary updates but can enlarge query clauses.
- Over-broad expansion causes false positives: “Java” is not always synonymous with “JavaScript”, and “graph” is not always synonymous with “chart”.

Scope synonym dictionaries to **the product, domain, and language**; avoid uncontrolled generic synonym lists.

### 12.4. Stop Words

Some systems strip common words to reduce noise. However, removing stop words can invert query meaning:

~~~text
"có quyền" ("has permission")  and  "không có quyền" ("does not have permission")
~~~

Dropping “không” (“not”) as a stop word is dangerous for questions about permissions or policies. Evaluate stop-word lists per field and language, especially when supporting phrase search and negation.

### 12.5. Unicode Normalization and Input Hygiene

Inputs may use different Unicode encodings that look identical, non-standard whitespace, or varying punctuation. You may need Unicode normalization (such as NFC by convention), whitespace cleanup, and encoding checks before indexing/searching.

Normalization must match between writes and queries while keeping **the original text** intact for user display. Never silently mutate or lose information in the source document just because a search field is normalized.

## 13. Highlighting: Why Can Results Bold Matching Passages?

A search results page typically displays:

> **Chỉ mục đảo** trong hệ tìm kiếm  
> Mỗi **token** ánh xạ tới danh sách tài liệu để truy xuất nhanh...

Highlighting helps users see **why** a result was returned. It can rely on:

- Stored source text.
- Indexed offsets/positions.
- Snippet boundary algorithms.
- Query matches after synonym/phrase analysis.

Without preserved offsets—or when highlighting against modified text—bolded spans can misalign. In Vietnamese, differences among accented tokens, folded tokens, and compound tokens make highlighter selection especially important.

Highlighting is a presentation and explanation feature; **it does not prove a result has the highest relevance**. An engine can still highlight a phrase occurring incidentally near the end of a document.

## 14. Content Search and the System of Record

A search index should not always be the **system of record**.

For instance, an e-commerce platform needs:

- Product, price, and inventory management.
- Transactional order placement.
- Product search by name, attributes, and description.

A typical architecture:

~~~mermaid
flowchart LR
    A["Admin API"] --> B[("Operational DB")]
    B --> C["Outbox / CDC / event"]
    C --> D["Indexer"]
    D --> E[("Search index")]
    F["Search API"] --> E
    F --> G["Results + required permission/value checks"]
~~~

The **Operational DB** enforces invariants like inventory, payments, and prices. The **Search index** is a projection optimized for search and ranking. If the index is corrupted, the system can rebuild it from the primary source and reliable event logs.

### 14.1. Consistency States That Can Occur

~~~text
10:00:00  Product price in DB changes from 500,000 to 450,000
10:00:01  Admin API confirms update succeeded
10:00:02  Event reaches indexer
10:00:03  Search index now reflects price 450,000
~~~

Between 10:00:01 and 10:00:03, search results may still show the old price. This is a consequence of **eventual consistency** in an asynchronously updated projection, if the architecture chooses that approach.

For correctness-sensitive data, the application must decide:

- Which data can tolerate slight staleness in display?
- Which data must be re-verified from the source of truth before committing a transaction?
- When revoking access or unpublishing content, is search update lag acceptable?

In particular, **access revocation and sensitive data deletion** should not rely solely on hoping the index syncs soon; enforce authorization at the query/result boundary aligned with your security model.

### 14.2. Dual Writes from the Application Can Drift

If a request writes to the DB and then directly writes to the search index:

~~~text
UPDATE database ...     -> success
INDEX search document   -> timeout
~~~

The two stores temporarily diverge. Reversing the order can also make search return content whose DB transaction never committed.

A common pattern is a **transactional outbox** in the source DB:

1. Write business data and an outbox record in the same transaction.
2. A worker or CDC process reads the outbox and updates the search index.
3. Retry idempotently using document ID/version.
4. Monitor lag, failed records, and replay capability.

An outbox prevents certain classes of lost events between DB and broker, though it does not by itself give “exactly once” delivery end-to-end. The indexer should handle duplicates, out-of-order events, and late arrivals using appropriate versions/sequences.

### 14.3. Deletes and Updates

When an article is deleted or changed from PUBLISHED to PRIVATE, the indexer must:

- Delete/tombstone the document in search or update its status and permissions.
- Prevent an older event from “resurrecting” a deleted document.
- Ensure all aliases and new index versions reflect the current state.
- Account for page caches, autocomplete suggestions, and highlights that might hold stale data.

Thus, **reindexing** is not simply “re-running all INSERTs”; it requires versioning, cutover rules, and deletion handling.

## 15. Reindexing, Aliases, and Analyzer Changes

Changing analyzer rules can alter **the tokens produced for the same document**. For example, switching from syllable splitting to Vietnamese word segmentation, or adding index-time synonyms, generally cannot take effect on existing postings just by editing configuration.

Conceptual workflow:

~~~text
Current index: lessons_v1
  ↓
Create lessons_v2 with the new analyzer/mapping
  ↓
Read source data and index into v2
  ↓
Verify counts, sample queries, permissions, and deletions
  ↓
Switch alias "lessons_search" to v2
  ↓
Monitor and maintain a controlled rollback path
~~~

Alias tooling, atomic swaps, and catching up on changes during reindexing depend on the engine. You may need snapshots/changelogs, dual-writing, and replaying events up to the right version before cutover.

Common mistakes:

- Reindexing only active records while missing recently deleted ones.
- Querying mixed old/new mappings during migration.
- Stale events overwriting newer data.
- Failing to budget temporary disk space when two indexes coexist.
- Changing analyzers without re-testing search-as-you-type and synonyms.

## 16. Performance and Cost: Inverted Indexes Are Not Free

Search systems consume resources for **index writes**, **posting reads**, **scoring**, and **storage/replicas**.

### 16.1. Factors That Inflate Index Size

- Number of documents and indexed fields.
- Unique terms and total term occurrences.
- Positions, offsets, term vectors, and ranking metadata.
- N-grams/edge n-grams and index-time synonym expansions.
- Replica count, stored display fields, and doc values.
- Update/delete churn and unmerged segments.

Indexing full long-form bodies, arbitrary JSON attributes, and multiple n-gram fields can consume substantial disk space and rebuild time.

### 16.2. Resource-Intensive Query Patterns

- Overly broad wildcards, especially leading wildcards.
- Regex/expansions matching huge numbers of terms.
- Fuzzy queries with high edit distance on very short terms.
- OR queries over many high-frequency terms.
- Phrase/proximity queries over large datasets with dense positional postings.
- Sorting/aggregating on fields lacking optimized columnar structures.
- Deep pagination via large offsets.
- Fan-out queries across many shards/tenants that filter only afterward.

### 16.3. Pagination and Total Hit Counts

For page 1, the engine scores candidates and returns the top 20. When a user requests page 10,000, **from + size / offset** pagination forces the engine to track or evaluate vast numbers of preceding hits.

Systems typically provide **search_after**, cursors, point-in-time snapshots, or dedicated pagination APIs. Stable pagination requires a deterministic **tie-breaker** and awareness of mutations occurring while a user pages through results.

Exact total hit counts can also be costly at scale. If the UI only needs “many results,” use approximate counts or capped counts as supported by the engine instead of always demanding exact totals.

### 16.4. Optimization Starts with Representative Data

Benchmarks should include:

| Factor | What to simulate |
| --- | --- |
| Corpus | Realistic document count, length, fields, and languages |
| Query mix | Single-word, multi-word, phrase, typo, filter, and autocomplete queries |
| Field distribution | Short titles, long bodies, tags, metadata |
| Update mix | Inserts, edits, deletes, permission updates, reindexing |
| Tenant skew | Very large tenants alongside small tenants |
| Latency | p50, p95, p99—not averages alone |
| Resources | CPU, RAM, disk, I/O, index size, merge/refresh backlog |
| Search quality | Recall/precision and satisfaction of top-K results |

No single metric like “query takes 20 ms” generalizes across corpora or infrastructures. Measure the right workload at realistic scale and target result quality.

## 17. Evaluating Search Quality with a Sample Query Set

Relevance tuning cannot rely solely on query speed.

Suppose users search for materials on **chỉ mục đảo** (inverted index). Build a manual test suite:

| Query | Expected result | What to check |
| --- | --- | --- |
| chỉ mục đảo | Primary article on inverted indexes ranks first | Phrase/title relevance |
| chi muc dao | Still finds relevant articles | Accent-free search |
| inverted index | Finds Vietnamese articles with the matching term | Synonyms/domain terminology |
| chỉ múc đảo | Handles minor typo | Fuzzy/typo tolerance |
| tìm kiếm văn bản | Overview and deep-dive articles rank sensibly | Multi-concept relevance |
| lesson-104 | Returns exact ID if ID search is supported | Exact lookup |
| "không có quyền" | Does not drop the negation | Stopword/phrase semantics |

A human evaluation panel can grade relevance on a scale:

~~~text
0 = not relevant
1 = marginally relevant
2 = relevant
3 = highly relevant
~~~

Then compute **Precision@K**, **Recall@K**, **MRR**, or **NDCG@K** depending on goals. These measure different properties:

- **Precision@K:** Fraction of relevant results among the top K positions.
- **Recall@K:** Fraction of all relevant documents captured within the top K positions.
- **MRR (Mean Reciprocal Rank):** Emphasizes the rank of the first relevant answer.
- **NDCG@K:** Evaluates ranking quality when graded relevance levels exist.

A search engine can raise Recall through aggressive synonym expansion while hurting Precision by pulling in off-topic articles. Trade-offs depend on context: legal discovery demands high recall, whereas autocomplete demands fast, accurate top hits.

### 17.1. Precision@3 Example

Top 3 results for a query:

~~~text
1. Article on inverted indexes    -> relevant
2. Article on full-text search    -> relevant
3. Article on caching             -> not relevant
~~~

**Precision@3 = 2/3** under binary relevance labels. This number does not tell whether the best article sat at rank 1 or rank 2; use NDCG or a rank-sensitive metric to evaluate ordering detail.

### 17.2. Results Vary Across Domains and User Groups

The query “index” in finance, databases, and document retrieval refers to different concepts. A single global synonym list shared across all tenants or domains can degrade results. If personalizing, avoid uncontrolled behavioral feedback loops and measure fairness/quality across user segments with distinct needs.

## 18. Access Control and Data Safety in Search

A search index may hold unpublished content snippets, user names, sensitive tokens, or personal data. An authorization flaw in search queries can leak restricted data even if detail pages enforce permissions.

### 18.1. Tenant and ACL Protection

Suppose each document has:

~~~json
{
  "id": "doc-12",
  "tenantId": "academy-a",
  "visibility": "PRIVATE",
  "allowedUserIds": ["U01", "U02"]
}
~~~

The search API must derive tenant and user identity from **server-verified authentication**, then apply authorization filters before returning results. Never trust a client-supplied tenantId without authorization checks.

Watch out for:

- Snippets and highlights leaking restricted text right on the results page.
- Autocomplete exposing titles of unpublished documents.
- Facet counts revealing the existence of confidential records.
- Result caches keyed without tenant/permission scope.
- Asynchronously updated indexes retaining stale permissions briefly after access revocation.

When permissions are highly sensitive and volatile, verify access at result retrieval against the source/authorization service alongside early query filters to prevent leaks. The exact mechanism depends on query capabilities and accepted risk.

### 18.2. Constraining User Query Input

Never pass raw user strings straight into an unrestricted query DSL capable of arbitrary operations. Expose a constrained API:

~~~text
POST /search
{
  "query": "chỉ mục đảo",
  "language": "vi",
  "pageSize": 20
}
~~~

On the server:

1. Validate string length, filters, and pageSize limits.
2. Select allowed fields and analyzers.
3. Inject tenant, status, and permission filters automatically.
4. Restrict expensive wildcards/regex/fuzzy operations.
5. Log queries in compliance with data protection policies.

An advanced query parser for power users can be valuable, provided **search intent** remains strictly separated from **access permissions and resource limits**.

## 19. Dedicated Search Engine vs. Built-In Database Search

When requirements involve only simple lookups over a few short fields in a small system, existing database indexes or built-in full-text search may suffice. As demands grow for relevance tuning, autocomplete, typo tolerance, multilingual analysis, highlighting, and high query throughput, a dedicated search engine becomes worth considering.

| Criterion | Built-in search in primary DB | Dedicated search engine |
| --- | --- | --- |
| Operations | Usually fewer components | Extra cluster/service and data pipeline |
| Source consistency | Can be closer to transactional depending on feature | Usually an asynchronous projection when separated |
| Ranking and analyzers | DB-dependent; often meets basic needs | Richer relevance and analyzer options |
| Autocomplete/fuzzy/highlight | Product- and extension-dependent | Usually specialized built-in tooling |
| Independent search scaling | Can be bounded by primary DB | Scales search compute and resources independently |
| Sync cost | Lower when in the same DB | Requires CDC/outbox, reindexing, lag monitoring |
| Transactional fit | Primary DB is chosen for business invariants | Search index is rarely the source for multi-entity transactions |

Do not read this table as “SQL is weak at search” or “NoSQL is always strong at search.” PostgreSQL offers full-text search, trigram extensions, and diverse indexes; several document databases provide native search or integrated search services. Choose based on queries, target quality, cost, and operational capability.

### 19.1. Three Guiding Scenarios

**Scenario A — Admin portal with a few thousand products.** Needs exact SKU lookup, category filtering, and basic name matching. The primary DB with appropriate indexes/full-text extensions is often enough, avoiding two-system overhead.

**Scenario B — Multilingual lesson repository.** Needs topical search, typo correction, accent-free matching, domain synonyms, highlighting, title boosting, and frequent updates. A dedicated search engine delivers clear value when validated against real queries.

**Scenario C — Order and payment management.** Looks up orders by ID/status/customer and protects critical transactions. An RDBMS or primary transactional store remains right for authoritative data; add a search index only if advanced text-search requirements truly demand it.

## 20. Common Misconceptions

| Misconception | More accurate view |
| --- | --- |
| “Full-text search only needs LIKE %keyword%.” | LIKE does substring pattern matching; it lacks tokenization, posting lists, ranking, and full phrase semantics. |
| “A document is a Word/PDF file.” | A document is a logical indexing unit—a product, lesson, or section. |
| “Splitting on spaces is always enough.” | Vietnamese has multi-syllable words, proper nouns, and complex forms needing suitable analyzers. |
| “With an inverted index, every query is fast.” | Broad wildcards, heavy fuzzy queries, very common terms, and deep pagination can still be costly. |
| “AND of words equals a phrase match.” | AND only checks co-occurrence; phrase matching checks positions and order. |
| “Term queries equal full-text match.” | Term looks up exact indexed values; match usually analyzes the query text. |
| “Relevance score is probability of correctness.” | Search scores are relative numbers tied to formula, fields, and corpus. |
| “More term repetitions raise score infinitely.” | BM25 applies saturation and length normalization. |
| “Newer articles should always rank first.” | Freshness helps some intents but can bury evergreen foundational articles. |
| “Three replicas suffice for source data.” | Replication does not replace backups, transactions, or deletion/recovery policies. |
| “Search indexes always reflect writes immediately.” | Many systems have near-real-time refresh delays, sync lag, and distinct visibility semantics. |
| “Filtering permissions in the UI is enough.” | Permissions must be enforced server-side in queries; snippets and suggestions can also leak data. |

## 21. Workflow for Building a Full-Text Search Feature

### Step 1 — Define the Document Corpus and Result Unit

Inventory document types, stable IDs, source of truth, stored display fields, indexed fields, languages, and lifecycles. Decide whether results are whole articles, sections, or entities.

### Step 2 — Collect Realistic Sample Queries

Group queries by intent:

~~~text
Exact code lookup      -> lesson-104
Topic search           -> chỉ mục đảo
Accent-free search     -> chi muc dao
Phrase search          -> "tìm kiếm toàn văn"
Typo search            -> databse
Autocomplete           -> elas...
Filtered search        -> published NoSQL courses
~~~

Prioritize must-pass queries so analyzers and indexes are not designed arbitrarily.

### Step 3 — Design Per-Field Mappings and Analyzers

Separate exact/keyword fields from text fields. For Vietnamese, test appropriate tokenizers, accent preservation/folding rules, synonyms, stop words, and phrases. Inspect token streams on strings with compound words and proper nouns.

### Step 4 — Build the Inverted Index and Load Test Data

Index sample documents with known expected rankings. Verify:

- Single-term queries.
- Multi-term AND/OR queries.
- Positional phrase queries.
- Exact status/tenant filters.
- Title boost over body.
- Highlighting and source retrieval.

### Step 5 — Enforce Permissions and Business Rules in the API

Establish a stable search contract, authenticate users, and enforce tenant/ACL, visibility, and publication-status filters. Protect autocomplete, facet counts, and snippets.

### Step 6 — Design Sync and Rebuild Pipelines

If backed by a primary DB, build a reliable sync path—typically via outbox/CDC or a replayable pipeline. Use stable IDs/versions, and handle deletes, retries, and late events. Prepare a zero-downtime reindex workflow for analyzer/mapping changes.

### Step 7 — Measure Relevance and Performance

Using labeled query sets, measure Precision@K/Recall@K/NDCG where appropriate, comparing before/after changes. Simultaneously measure latency, resource usage, indexing throughput, backlog, refresh intervals, and storage size.

### Step 8 — Monitor Search in Production

Signals to watch:

| Area | Example signals |
| --- | --- |
| Search latency | p50/p95/p99, timeouts, slow queries |
| Quality | Zero-result queries, click-through rate, query reformulations, user feedback |
| Index health | Document count, disk usage, shards/segments, indexing errors |
| Pipeline | Source-to-search lag, retries, dead-letter events |
| Query safety | Heavy wildcards/regex, resource thresholds exceeded, rate-limited requests |
| Security | ACL-filtered hits, leaks detected in snippets |
| Lifecycle | Successful reindexes, deletes/tombstones, rebuild duration |

Tie monitoring to concrete interpretations. For example, “zero results” might indicate missing synonyms—or simply that users are searching for content that does not exist yet.

## 22. Practice Exercises

### Exercise 1: Build an Inverted Index by Hand

Given these three documents, lowercase and split on spaces without dropping tokens:

~~~text
D1: "search index fast"
D2: "index helps search"
D3: "database stores data"
~~~

**Task:** Build posting lists for **search**, **index**, and **database**. Which documents does the AND query **search AND index** return?

**Hint:**

~~~text
search   -> [D1, D2]
index    -> [D1, D2]
database -> [D3]

search AND index -> [D1, D2]
~~~

### Exercise 2: Distinguish AND from Phrase Matching

Given:

~~~text
D1: "chỉ mục đảo"
D2: "đảo thứ tự của chỉ mục"
~~~

**Task:** Do the three-token AND query **chỉ**, **mục**, **đảo** and the phrase query **“chỉ mục đảo”** return the same results?

**Hint:** Both D1 and D2 contain all three tokens under syllable tokenization; only D1 has the three tokens adjacent in order. Positional information is required to evaluate phrase queries.

### Exercise 3: Choose Field Types

An application has fields **productId**, **title**, **description**, **status**, **tenantId**, and **createdAt**.

**Task:** Which fields should be exact/keyword, which text, and which date?

**Hint:** productId/status/tenantId usually require exact matching; title/description need text analyzers; createdAt needs date/range support. Multi-fields can be added if title must also support sorting or exact string matching.

### Exercise 4: Why Can Short Documents Rank Higher?

Two articles each contain the term **“BM25”** once. Article A has 200 tokens, while Article B has 20,000 tokens; other factors are equal.

**Task:** Explain the role of length normalization.

**Hint:** BM25 tends to favor the shorter article because the term represents a higher concentration of the text, with exact impact governed by parameter b and the field. This score is not an independent assessment of content quality.

### Exercise 5: Accent-Free Vietnamese Search

A user types **“co so du lieu”**. The system only indexed the accented form **“cơ sở dữ liệu”** without compatible normalization rules.

**Task:** Propose two ways to increase recall and note their risks.

**Hint:** Use an accent-folded field, an analyzer with appropriate segmentation/normalization, or targeted synonyms. The risk is collapsing distinct words once diacritics are removed, increasing noisy false positives.

### Exercise 6: Multi-Tenant Search

Documents D1 and D2 both have title **“Chỉ mục đảo”**, but D1 belongs to tenant A and D2 belongs to tenant B. A tenant A user sends the query “chỉ mục đảo”.

**Task:** Design the query condition to guarantee D2 is never returned.

**Hint:** Derive the tenant from the authenticated server-side session, then apply tenantId = A and permission filters alongside the full-text query. Never return multi-tenant results to the client for client-side filtering.

### Exercise 7: Search Index Synchronization

The application changes an article from **PUBLISHED** to **PRIVATE** in the source DB, but the search index update fails due to a network error. The article still appears in search for several seconds.

**Task:** Analyze the risk and propose mitigations.

**Hint:** Enforce authorization at the API layer, maintain an idempotent retry pipeline, monitor lag, support replay/rebuilds, and prioritize revocation syncs. Never rely solely on search index state to gate sensitive content.

### Exercise 8: Evaluating Relevance

Top 5 results for a query receive binary relevance labels:

~~~text
relevant = [1, 0, 1, 1, 0]
~~~

**Task:** Compute Precision@5 and state the metric's limitation.

**Hint:** There are 3 relevant results in the top 5 positions, so **Precision@5 = 3/5 = 0.6**. This metric does not distinguish whether a relevant document appeared at rank 1 or rank 4; use NDCG@K when rank order matters.

## 23. Conclusion

Full-text search starts with **documents**, yet its power comes from turning text fields into **tokens** and building an **inverted index** mapping terms to documents and their positions. Inverted indexes narrow candidate sets rapidly; Boolean, phrase, prefix, and fuzzy queries define what counts as a “match.”

**Relevance** solves the next step: which results belong at the top. TF, DF, IDF, and BM25 provide a keyword-based ranking foundation, while field boosting, phrase matching, freshness, quality, and additional signals tailor ranking to product goals.

In production, search quality heavily depends on **language-appropriate analyzers**, document boundaries, access control design, synchronization with the source of truth, and evaluation against representative sample queries. A dedicated search engine is invaluable for complex text workloads, provided it is chosen and operated as a purposeful component with measured quality, latency, and consistency criteria.
