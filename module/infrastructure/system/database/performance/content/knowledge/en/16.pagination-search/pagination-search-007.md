# Full-Text Search: Relevance Scoring, Result Limits, and Cost

Full-text search enables querying natural-language content across long text fields such as titles, descriptions, articles, documents, or notes. DBMSs typically build specialized index structures that map words or tokens to the documents containing them. As a result, queries do not have to scan and match substrings across every row like an ordinary text comparison. However, a common word can match millions of documents; computing relevance scores, sorting results, and counting total matches can still be very expensive even with a full-text index in place.

In the **DATABASE_PERFORMANCE** module, performance tuning must rely on load measurement, execution plans, statistics, and data access mechanisms. The **Pagination and Search** chapter helps learners understand how full-text indexes are structured, how to interpret relevance scores, how to limit results, and how to evaluate the cost of a search query. This lesson focuses on how a DBMS tokenizes text, builds inverted indexes, retrieves candidate sets, scores matches, and selects the top-k; it also examines the impact of language, stopwords, common terms, deep pagination, exact counts, metadata filters, and index maintenance overhead.

After this lesson, you will be able to:

- Explain how full-text search converts text into tokens/terms and uses an inverted index.
- Distinguish full-text indexes from B-tree indexes and `LIKE` substring searches.
- Identify factors affecting relevance, such as term frequency, document length, term positions, and field weights.
- Read execution plans to identify candidate document counts, ranked row counts, and sort costs.
- Understand why a small `LIMIT` does not necessarily make a search query cheap.
- Design result limits, pagination, and appropriate `has-more` indicators.
- Evaluate exact counts, ranking, phrase search, prefix search, and metadata filters.
- Balance read, write, storage, cache, and maintenance costs for full-text indexes.
- Benchmark before/after using representative workloads and verify result quality.

## 1. What Problem Does Full-Text Search Solve?

### 1.1. Substring Matching and Language-Aware Search Are Different Tasks

A conventional string-matching predicate might look like:

~~~sql
SELECT article_id, title
FROM articles
WHERE body LIKE '%database performance%';
~~~

With a leading-wildcard pattern, a standard B-tree index typically cannot seek directly to a matching start position. The DBMS may have to scan many rows and inspect each row's content. If `body` stores long text, the amount of data read and compared can be huge.

Full-text search preprocesses text before querying. The engine typically splits text into tokens, normalizes case, removes common words, applies language rules or stemming, and stores term-to-document mappings in an inverted index.

For example, the document:

~~~text
Database performance depends on indexes and query plans.
~~~

may be analyzed into normalized terms such as `database`, `performance`, `depend`, `index`, and `query plan`, depending on the language configuration. The index stores the list of documents containing each term, sometimes along with positions or weight metadata.

When a user searches for `database`, the DBMS can look up the term in the inverted index to obtain candidate documents instead of scanning all text.

### 1.2. Inverted Index

B-trees typically order keys sequentially to support key lookups, range scans, or ordered scans. An inverted index is organized in the opposite direction: from each term to the list of documents containing that term.

Conceptual model:

~~~text
Documents
  doc-1: "database index performance"
  doc-2: "query plan and database"
  doc-3: "index design for search"

             |
             v
       Text Analysis
             |
             v
       Inverted Index

  database -> [doc-1, doc-2]
  index    -> [doc-1, doc-3]
  performance -> [doc-1]
  query    -> [doc-2]
  search   -> [doc-3]
~~~

This is a simplified model. Production full-text indexes may additionally store term frequencies, token positions, field identifiers, weights, or compressed posting lists. Exact internals depend on the DBMS and index type.

### 1.3. Full-Text Index vs. B-Tree Index

A B-tree fits predicates such as:

- Equality comparisons on values of matching data types.
- Numeric or timestamp range lookups.
- Ordering by key.
- Prefix lookups under suitable collations and query forms.

A full-text index fits:

- Finding one or more words inside long text.
- Finding co-occurring terms.
- Phrase or proximity matching if supported by the engine.
- Relevance scoring.
- Searching by normalized or linguistic word forms.

A full-text index does not replace every other index. A query searching documents by tenant, status, and content may require both a B-tree for metadata and a full-text index for content. The optimizer may combine access paths if supported by the engine and justified by cost estimates.

### 1.4. Full-Text Search vs. Substring Search

A substring search such as `'%perf%'` looks for every occurrence of the character sequence `perf`, even inside a word. Full-text search typically searches analyzed tokens, so it does not necessarily match arbitrary substrings.

For example, searching for `performance` might not match `perform` if stemming, the tokenizer, or language settings do not map them to a shared root. Conversely, searching a single token may match multiple inflections if the engine applies stemming.

If the requirement is matching arbitrary character fragments, evaluate suitable tools such as trigram indexes, n-gram parsers, or a dedicated search engine. Do not force a full-text index to satisfy substring semantics it was not designed for.

## 2. Tokenization, Language, and Index Quality

### 2.1. Tokenization

Tokenization is the process of splitting text into searchable units. Splitting rules depend on language, punctuation, Unicode characters, hyphens, numbers, proper nouns, and the parser.

Example:

~~~text
"high-performance database, SQL Server 2026"
~~~

A parser may produce different tokens depending on configuration: `high`, `performance`, `database`, `SQL`, `Server`, `2026`, or another breakdown. When designing search, define how the parser handles hyphens, emails, URLs, product codes, and proper nouns.

For Vietnamese, word boundaries are not simply whitespace in all cases. Many multisyllabic words contain spaces between syllables, so a whitespace-only tokenizer can break apart intended lexical units. Check your DBMS's Vietnamese parser capabilities or use an appropriate analyzer/word segmenter when high-quality Vietnamese search is required.

### 2.2. Case Folding and Accent Normalization

Full-text engines typically normalize certain text attributes so differently written forms match. However, accent-stripping, Unicode normalization, and ligature handling differ across DBMSs.

For example, users may enter terms with or without Vietnamese diacritics. If the product requires both forms to return equivalent results, design an analyzer, normalized column, or search engine that supports it. Never assume a default full-text index automatically handles unaccented Vietnamese as desired.

### 2.3. Stopwords

Stopwords are common words often excluded from the index or downweighted during search, such as conjunctions or prepositions. Removing stopwords shrinks index size and avoids huge candidate lists for low-discriminating terms.

However, stopwords also affect semantics. If a user searches a phrase containing common words, the engine may apply special rules. A query consisting solely of stopwords may return few results, zero results, or be treated as an empty query depending on the system.

Verify:

- Language-specific stopword lists.
- How the engine handles stopword-only queries.
- Impact on phrase searches.
- Customizability of stopwords and when index rebuilds are needed after changes.
- Consistency between index-time and query-time analyzers.

### 2.4. Stemming and Synonyms

Stemming reduces word variants to an approximate root form. For example, some languages fold singular/plural forms or verb conjugations. Lemmatization uses deeper linguistic analysis to map words to dictionary base forms.

Synonym expansion lets a query match synonymous words or equivalent terms. These mechanisms can improve recall, yet they enlarge term sets and candidate document counts and can alter relevance ranking.

Do not enable stemming or synonyms indiscriminately. Test against real query sets and documents, especially for product names, technical codes, personal names, and domain terminology.

### 2.5. Index and Query Configuration Must Match

If one language configuration is used at index time and another at query time, terms may fail to match as expected. This leads to missing results or erratic ranking quality.

Record analyzer, parser, language, stopword, and synonym configurations alongside data versions. When configurations change, you may need to rebuild indexes or recompute stored vectors. Account for rebuild cost, temporary storage, I/O, and system load windows.

## 3. Full-Text Index Models Across DBMSs

Terminology and implementation of full-text search differ across database engines. Do not transfer syntax or assumptions blindly from one engine to another.

### 3.1. PostgreSQL: tsvector and GIN

PostgreSQL provides the `tsvector` type to store normalized terms and `tsquery` to represent search queries. `to_tsvector` analyzes text; `plainto_tsquery`, `phraseto_tsquery`, and `websearch_to_tsquery` build query expressions in different ways.

Example creating a search column:

~~~sql
ALTER TABLE articles
ADD COLUMN search_vector tsvector
GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(body, '')), 'B')
) STORED;
~~~

Here, `title` is assigned weight `A` and `body` weight `B`. Weights serve as inputs to ranking functions; they do not automatically guarantee every title match ranks above every body match.

Creating a GIN index:

~~~sql
CREATE INDEX idx_articles_search_vector
ON articles
USING GIN (search_vector);
~~~

GIN is generally the preferred choice for full-text search because it efficiently looks up terms and the document lists containing them. PostgreSQL also supports GiST for full-text search, though GiST uses lossy signatures requiring rechecks; GIN usually has better characteristics for workloads querying common terms.

Query:

~~~sql
SELECT article_id, title
FROM articles
WHERE search_vector @@ websearch_to_tsquery('english', 'database performance');
~~~

The `@@` operator checks whether a `tsvector` matches a `tsquery`. The query parser and query syntax determine how terms, phrases, and operators combine.

### 3.2. PostgreSQL: Computing Relevance

You can use `ts_rank` or `ts_rank_cd` to compute a score:

~~~sql
SELECT
    article_id,
    title,
    ts_rank_cd(
        search_vector,
        websearch_to_tsquery('english', 'database performance')
    ) AS relevance
FROM articles
WHERE search_vector @@ websearch_to_tsquery('english', 'database performance')
ORDER BY relevance DESC, article_id
LIMIT 20;
~~~

The rank score is a computed function over the vector and query; do not treat it as a probability or an absolute measure of quality. Weights, document length, term frequency, and normalization flags all affect the score.

A GIN index locates documents matching the terms, yet it does not store entries pre-sorted by `ts_rank_cd`. The DBMS typically still has to score candidate documents and then pick the top results. If a query matches hundreds of thousands of documents, `LIMIT 20` does not mean only 20 documents are evaluated.

### 3.3. PostgreSQL: Expression Indexes and Configuration

If you do not store a `tsvector` column, you can create an expression index:

~~~sql
CREATE INDEX idx_articles_body_fts
ON articles
USING GIN (to_tsvector('english', coalesce(body, '')));
~~~

Queries must use a matching expression so the optimizer can recognize the index. Specifying the language configuration explicitly improves stability and avoids depending on session defaults.

An expression index avoids storing a separate column, though the expression must be recomputed on row updates and index entries must be maintained. A stored `tsvector` column can help when multiple queries reuse the vector or weight multiple fields, at the cost of extra table storage.

### 3.4. MySQL InnoDB: FULLTEXT

MySQL InnoDB supports `FULLTEXT` indexes on text columns of supported types. Queries typically use `MATCH ... AGAINST`.

Example:

~~~sql
CREATE TABLE articles (
    article_id BIGINT PRIMARY KEY,
    title VARCHAR(500),
    body TEXT,
    FULLTEXT KEY ft_articles_title_body (title, body)
) ENGINE = InnoDB;
~~~

Natural language query:

~~~sql
SELECT
    article_id,
    title,
    MATCH(title, body)
        AGAINST ('database performance' IN NATURAL LANGUAGE MODE) AS relevance
FROM articles
WHERE MATCH(title, body)
        AGAINST ('database performance' IN NATURAL LANGUAGE MODE)
ORDER BY relevance DESC
LIMIT 20;
~~~

The column list in `MATCH` must match the `FULLTEXT` index used. MySQL offers different search modes such as natural language mode and boolean mode. Minimum/maximum token size, stopwords, parsers, and collations affect which terms are indexed and matched.

InnoDB has version-specific limits and tokenization rules. For Chinese, Japanese, or Korean and certain segmentation requirements, the `ngram` parser may be needed. Check actual configuration rather than assuming the default parser suits every language.

### 3.5. SQL Server: Full-Text Catalog and CONTAINS

SQL Server uses a full-text catalog and full-text index to index text content. Predicates such as `CONTAINS` and `FREETEXT` match terms, phrases, or linguistic forms depending on syntax.

Query example:

~~~sql
SELECT
    a.ArticleId,
    a.Title
FROM dbo.Articles AS a
WHERE CONTAINS((a.Title, a.Body), '"database performance"');
~~~

To retrieve rank scores, use `CONTAINSTABLE`:

~~~sql
SELECT
    a.ArticleId,
    a.Title,
    ft.[RANK]
FROM CONTAINSTABLE(
    dbo.Articles,
    (Title, Body),
    '"database performance"',
    LANGUAGE 1033,
    100
) AS ft
JOIN dbo.Articles AS a
    ON a.ArticleId = ft.[KEY]
ORDER BY ft.[RANK] DESC, a.ArticleId;
~~~

The `top_n_by_rank` parameter in `CONTAINSTABLE` can cap the number of keys returned by rank. Understand that this is a SQL Server–specific mechanism; do not assume equivalent behavior from `LIMIT` in PostgreSQL or MySQL.

SQL Server uses language-specific word breakers, stemmers, and stoplists. Full-text population can be managed via change tracking or scheduled population. Index update lag must be factored into near-real-time search requirements.

### 3.6. Oracle Text

Oracle Text provides index types such as `CONTEXT` for text searching via the `CONTAINS` operator and scoring via `SCORE`. Lexer, stoplist, section group, and index synchronization settings affect search semantics and update latency.

Conceptual example:

~~~sql
SELECT
    article_id,
    title,
    SCORE(1) AS relevance
FROM articles
WHERE CONTAINS(body, 'database AND performance', 1) > 0
ORDER BY relevance DESC;
~~~

Index synchronization methods, lexer parameters, and feature availability depend on the Oracle Text version. Consult documentation for your running version and licensing policies.

### 3.7. High-Level Comparison

| DBMS | Common Structure/Syntax | Key Points to Watch |
|---|---|---|
| PostgreSQL | `tsvector`, `tsquery`, GIN/GiST, `ts_rank` | GIN locates terms but does not pre-sort by rank; inspect candidate counts and sorting |
| MySQL InnoDB | `FULLTEXT`, `MATCH ... AGAINST` | Token size, stopwords, parser, and search mode affect results |
| SQL Server | Full-Text Catalog, `CONTAINS`, `CONTAINSTABLE` | Top-N by rank has dedicated syntax; monitor population and word breakers |
| Oracle Text | `CONTEXT`, `CONTAINS`, `SCORE` | Lexer, stoplist, and sync mechanism affect searchable content |

Engines differ in ranking formulas and parsers. Never compare raw relevance scores across engines without standardizing the query set, corpus, and evaluation criteria.

## 4. Relevance Scoring and Ranking Cost

### 4.1. Relevance Is a Ranking Score, Not a Probability

A relevance score orders documents by how well they match a query. Formulas may incorporate:

- Term frequency within the document.
- Term rarity/commonness across the corpus.
- Document length.
- Term positions or proximity between terms.
- Field weights such as title, heading, or body.
- Additional engine or application signals.

A score of 0.8 does not mean the document is 80% relevant. Scores are usually meaningful only relatively within the same query, configuration, and engine. Do not hardcode a fixed relevance cutoff across all queries without testing.

### 4.2. Candidate Set vs. Final Result Set

The search pipeline can be broken down into:

1. Parse the query into terms and operators.
2. Consult the inverted index to retrieve a candidate set of documents.
3. Apply additional predicates and verify matches.
4. Compute relevance for candidate documents.
5. Sort or select the top-k.
6. Fetch returned columns and send results to the application.

The candidate set can be orders of magnitude larger than the returned result count. If a very common word appears in 70% of documents, a query containing only that word generates a massive candidate set. If a query combines rare terms with `AND`, the candidate set is usually smaller, depending on semantics and corpus statistics.

### 4.3. Ranking Can Be the Expensive Phase After Index Lookup

A full-text index narrows the search space, yet ranking may still need to read vectors or document metadata and score every candidate. Afterward, the DBMS must select the top-k by score.

For example, suppose a query matches 400,000 documents and returns 20 results. The DBMS may score a large set and maintain a structure to pick the top 20. A top-N sort algorithm reduces memory compared to a full sort, yet it still has to inspect many candidates to determine which documents score highest when the index does not store rank order.

Hence, two queries both returning 20 rows can have vastly different costs if one matches 30 documents and the other matches 400,000 documents.

### 4.4. Field Weighting and Document Length

A system may want titles to outweigh body text. In PostgreSQL, `setweight` assigns different weights to `tsvector` sections, which ranking functions consume. Other engines provide their own field weighting or ranking controls.

Long documents naturally have more chances to contain query terms. Ranking formulas may apply length normalization to prevent long documents from dominating, though normalization methods vary. If the application blends full-text scores with popularity, freshness, or business scores, normalize and test each component carefully.

Illustrative application formula:

\[
Score = w_r \times Relevance
      + w_f \times Freshness
      + w_p \times Popularity
\]

This is an example model. Weights $w_r$, $w_f$, and $w_p$ must be calibrated against an evaluation query set and product goals. Incorporating external signals may force the DBMS to compute expressions and sort across many candidates; the combined ranking cost must also be measured.

### 4.5. Phrase Search and Proximity

Phrase search requires words to appear in sequence or within a specific distance. Proximity search looks for terms located near one another in a document.

These queries typically require token position metadata or an extra verification pass after retrieving candidates. An inverted index storing only document IDs per term is insufficient to verify phrases; the engine needs positional postings or a recheck step.

Phrase queries can shrink final result counts while increasing verification cost per candidate. Measure both candidate counts and how many documents pass the phrase check.

## 5. Why Doesn't a Small LIMIT Always Make Search Cheap?

### 5.1. LIMIT Caps Output, Not Necessarily Input Work

The query:

~~~sql
SELECT article_id, title
FROM articles
WHERE search_vector @@ websearch_to_tsquery('english', 'database')
ORDER BY ts_rank_cd(
    search_vector,
    websearch_to_tsquery('english', 'database')
) DESC
LIMIT 20;
~~~

returns at most 20 rows. Yet to know which 20 rows have the highest rank, the DBMS typically must find all matching documents, score them, and compare candidates. Because the full-text index does not store entries sorted by score, the engine cannot stop as soon as it encounters any 20 matching rows.

`LIMIT` can reduce:

- The final number of rows sent to the client.
- The number of rows held in a top-N structure compared to a full sort, depending on the plan.
- Payload column reads if the query is structured and planned to defer fetching details.

`LIMIT` does not necessarily reduce:

- The number of terms looked up in the inverted index.
- The number of candidate documents that must be intersected or checked.
- The number of documents that must be ranked.
- The number of pages read to identify the top-k.
- Exact count cost if the application requests a total result count.

### 5.2. Top-N Sort vs. Full Sort

When `ORDER BY rank DESC LIMIT 20` is needed, the optimizer can use a top-N heapsort or bounded top-N sort instead of sorting the entire list. This reduces the memory needed to hold results and can reduce comparisons relative to a full sort.

However, if the score is computed per candidate, the DBMS still has to scan the candidate set to find the top 20. Top-N sort does not turn a full-text search into direct access to 20 rows.

In the execution plan, inspect:

- Rows entering the Sort node.
- Rows emitted after Limit.
- Sort Method, memory usage, or disk spills.
- Time spent computing rank versus total elapsed time.
- Buffer reads/hits and temporary I/O.
- Whether metadata filters are applied before ranking.

### 5.3. Counting Total Results Can Be Expensive

UIs often want to show "1,234 results." To obtain an exact count, the DBMS may have to evaluate the entire search predicate and count every matching document. This can cost nearly as much as or more than the top-k query, especially with large candidate sets.

If the product only needs to know whether a next page exists, fetch `limit + 1` rows. For example, if 20 results are needed, request 21; if 21 return, set `has_more = true` and display only 20. This avoids running an exact count on every search.

If the UI genuinely requires an exact total, measure the count query separately and consider caching, approximate counts, or on-demand counting. Do not run an independent `COUNT(*)` on every request without evaluating load.

### 5.4. Metadata Filters and Evaluation Order

Search commonly combines text queries with metadata:

- Tenant or organization.
- Published status.
- Document type.
- Date range.
- Access permissions.
- Language.
- Category or product.

If full-text matching runs first and metadata filters run afterward, the DBMS may generate a far larger candidate set than needed. Some engines can combine a full-text access path with a B-tree or bitmap filter; capability and execution order depend on the optimizer.

PostgreSQL example:

~~~sql
SELECT article_id, title
FROM articles
WHERE tenant_id = 42
  AND status = 'PUBLISHED'
  AND search_vector @@ websearch_to_tsquery('english', 'database performance')
ORDER BY ts_rank_cd(
    search_vector,
    websearch_to_tsquery('english', 'database performance')
) DESC
LIMIT 20;
~~~

A B-tree index on `tenant_id/status` can assist metadata filtering; GIN handles full-text matching. PostgreSQL can combine bitmaps from multiple indexes when cost estimates favor it. Yet there is no guarantee every case uses a bitmap AND; inspect the actual plan and statistics.

Access permissions are a correctness and security requirement. Never fetch a global top-k and filter permissions afterward if doing so could drop valid documents further down or leak information via counts/ranks. Permission predicates must be enforced directly in the query semantics.

## 6. Paginating Search Results

### 6.1. OFFSET/LIMIT

A common pagination query:

~~~sql
SELECT article_id, title
FROM articles
WHERE search_vector @@ websearch_to_tsquery('english', 'database performance')
ORDER BY ts_rank_cd(
    search_vector,
    websearch_to_tsquery('english', 'database performance')
) DESC, article_id
LIMIT 20 OFFSET 1000;
~~~

`OFFSET` tells the DBMS to skip leading rows before returning the current page. When results are ordered by computed rank, the engine may still have to process many or all candidates to score them. Large offsets add skipping work and can make deep pages slower.

When rank is computed from a full-text vector and no index stores pre-sorted rank order per query, switching from `OFFSET` to keyset does not automatically eliminate ranking cost over the candidate set. However, keyset can avoid sorting/skipping leading slices in certain plans or when results are materialized/cached.

### 6.2. Keyset Pagination

Keyset pagination uses the last row's values from the previous page to request subsequent rows. When sorting chronologically, for example:

~~~sql
SELECT article_id, title, created_at
FROM articles
WHERE tenant_id = 42
  AND created_at < TIMESTAMP '2026-10-01 10:00:00'
ORDER BY created_at DESC, article_id DESC
LIMIT 20;
~~~

For the next page, the cursor contains `created_at` and `article_id` of the previous page's last row. A matching index on `(tenant_id, created_at DESC, article_id DESC)` can support continuing from that position.

With a dynamically computed relevance score, the cursor might contain the score and unique key:

~~~sql
WHERE relevance < :last_score
   OR (relevance = :last_score AND article_id > :last_article_id)
ORDER BY relevance DESC, article_id ASC
LIMIT 20;
~~~

This illustrates the logic; most DBMSs do not allow referencing the `relevance` column alias in the same-level `WHERE` clause, and score calculation may have to be wrapped in a CTE/subquery. More importantly, if rank still must be computed for the entire candidate set, keyset does not eliminate that cost. It provides stable pagination and avoids large `OFFSET`s in certain architectures, though it must be measured in practice.

### 6.3. Deterministic Ordering and Tie-Breakers

If you only `ORDER BY relevance DESC`, multiple documents with identical scores can appear in non-deterministic order across runs. During pagination, this can duplicate or drop results.

Add a unique key as a tie-breaker:

~~~sql
ORDER BY relevance DESC, article_id ASC
~~~

The cursor must store both `relevance` and `article_id`. You must also define how to handle document edits that change scores between page loads. If a stable snapshot is needed, you may need to cache the result set or search session for a bounded window.

### 6.4. Capping Pagination Depth

Search rarely needs to let users paginate through millions of results by page number. Options include:

- Capping maximum page count or depth.
- Encouraging narrower filters when the candidate set is very large.
- Using cursors instead of offsets where appropriate.
- Returning `has_more` instead of an exact total.
- Caching results or snapshots for long browsing sessions.
- Requiring more specific keywords when queries are overly broad.

Limits should reflect product needs. Do not set `LIMIT` so low that users miss valid documents, yet do not let broad common queries generate unbounded load.

## 7. Controlling Broad Queries and Common Keywords

### 7.1. Common Terms Create Large Candidate Sets

A word such as `database` or `product` can appear in a large share of documents. A query consisting solely of that word can produce a huge candidate set, increasing:

- Posting lists read.
- Term list intersection work.
- Documents requiring phrase or secondary verification.
- Relevance score calculations.
- Sort/top-N work.

Multi-term queries can narrow results depending on `AND`/`OR` operators and the analyzer. However, do not automatically require every term to match if the product needs flexible search.

### 7.2. Empty or Stopword-Only Queries

Users may submit empty strings, punctuation only, or words stripped by the analyzer. Without application validation, queries can return zero results, errors, or unexpected behavior.

Recommendations:

- Normalize input before sending it to the DBMS.
- Detect queries left with no useful terms after analysis if the API supports it.
- Prompt users to enter more keywords.
- Bound query length and term count.
- Inspect queries with overly broad wildcards or operators.
- Never silently turn an empty query into a full scan.

### 7.3. Boolean Queries and Wildcards

Boolean search may support `AND`, `OR`, `NOT`, prefixes, or advanced operators. An overly broad wildcard/prefix query can match vast numbers of dictionary terms. Cost depends on how the engine expands terms and structures the index.

Bound:

- Operator count and expression nesting depth.
- Overly short prefixes.
- Leading wildcards if the engine must expand many dictionary terms.
- Number of expanded terms.
- Queries with many `OR` branches.
- Invalid or excessively long query syntax.

Do not build query strings via raw input concatenation when full-text syntax interprets operators. Use parameter binding and an appropriate query parser to prevent syntax errors, injection, and unintended queries.

### 7.4. Rate Limiting and Concurrency

A broad search query can consume far more CPU and I/O than a key lookup. When many users send common queries concurrently, the DBMS can saturate even if each request returns only 10 or 20 results.

Controls may include:

- Rate limits per user, tenant, or API key.
- Concurrency caps on search endpoints.
- Appropriate timeouts and query cancellation.
- Caching popular queries when freshness allows.
- Restricting exact counts and deep pagination.
- Monitoring query latency alongside candidate/returned counts.
- Isolating heavy search workloads from critical OLTP transactions when needed.

Rate limits must be fair and aligned with product requirements; timeouts do not substitute for query optimization.

## 8. Full-Text Index Maintenance Overhead

### 8.1. Text INSERTs and UPDATEs

When new content is added, the DBMS must parse the text, generate tokens, and update the inverted index. When `title` or `body` changes, the engine must update affected term postings. A long document with many terms and positions generates far more index work than a short document.

Maintenance cost depends on:

- Text length.
- Number of indexed fields.
- Unique term count and term frequency.
- Parser, stemming, synonyms, and stopwords.
- Number of full-text indexes or columns.
- How the engine synchronizes indexes.
- Write rate and concurrency.

If the application updates `body` frequently yet users mostly search `title`, evaluate whether indexing `body` synchronously makes sense or whether fast-changing content should live in a separate structure.

### 8.2. DELETEs and Background Index Updates

Deleting documents or changing terms triggers posting removals and cleanup work. Some engines use background threads or population queues; depending on update mode, indexes may not reflect writes instantaneously.

SQL Server full-text population can use change tracking and background population. Oracle Text offers explicit sync options. PostgreSQL GIN maintains a pending list when `fastupdate` is enabled. MySQL InnoDB updates full-text indexes using its own engine mechanisms.

Define acceptable lag between document mutation and search visibility. If near-real-time visibility is required, measure index update latency and background load.

### 8.3. PostgreSQL GIN: Pending List and fastupdate

GIN supports `fastupdate` by buffering updates into a pending list and merging them into the main index structure later. This can reduce synchronous write latency on some workloads, yet a large pending list forces queries to scan extra entries or causes cleanup/merge passes to trigger I/O spikes.

Monitor pending list size, cleanup times, autovacuum activity, and read/write latencies. Disabling `fastupdate` is not universally better; configuration changes should reflect actual read/write ratios and load behavior.

### 8.4. Storage Size and Cache Pressure

Inverted indexes can grow large because they store terms, posting lists, positions, and metadata. A large corpus with many unique terms or indexed fields can occupy substantial disk space.

Large indexes increase:

- Storage and backup volume.
- Pages competing for cache.
- Buffer reads during queries.
- Build and rebuild duration.
- Replication and recovery overhead.
- Cache pressure on B-tree indexes and other OLTP data.

Do not index every long text field by default. Index only fields with genuine search value and define appropriate ranking behavior.

### 8.5. Separating Searchable Content from Large Payloads

If `body` is a very large document, search queries often only need ID, title, score, and a snippet. You can find the top-k IDs first and fetch heavy payloads afterward. This reduces large column data flowing through sorts or hashes and cuts network transfer.

However, if the DBMS must fetch `body` for every candidate prior to ranking, query splitting must be carefully verified. Inspect execution plans, projections, and when heap/table fetches occur. Fetch display-only columns after top-k selection whenever possible.

## 9. Combining Full-Text with Metadata and Partitioning

### 9.1. Tenant and Status Filtering

A multi-tenant document table may filter by `tenant_id`, `status`, `language`, and a full-text query. If a query searches terms globally and filters tenant afterward, the candidate set can be huge.

Verify whether the DBMS can combine the full-text index with B-trees or partition pruning. In PostgreSQL, the planner may use bitmap index combinations when appropriate. In SQL Server, full-text keys can join back to the table with metadata filters. In MySQL, plans combining `FULLTEXT` with other predicates vary by version and optimizer.

Never assume the engine pushes every filter into the inverted index. Read the actual plan and row counts after each step.

### 9.2. Partial or Filtered Indexes by Status

If searches only target published documents, a partial/filtered index or separate structure can shrink the search scope, provided the DBMS supports it and the optimizer proves predicate match.

For example, PostgreSQL can create a GIN index only on published rows:

~~~sql
CREATE INDEX idx_published_articles_fts
ON articles
USING GIN (search_vector)
WHERE status = 'PUBLISHED';
~~~

Queries must include matching predicates so the planner uses the index. When `status` transitions into or out of `PUBLISHED`, the index must be updated. Size and candidate-set reductions must be weighed against write overhead and complexity.

### 9.3. Partitioning

Partitioning can shrink search scope when queries include partition-key predicates such as tenant, time, or region. Partition pruning can skip irrelevant partitions before full-text search runs.

Yet partitioning does not automatically make full-text queries fast. Check whether each partition maintains its own full-text index or a global structure, how the optimizer merges results, merge/rank overhead, and how many partitions are touched.

If a query searches all history without a partition-key predicate, the DBMS may touch many partitions and merge results. Evaluate with actual execution plans.

## 10. Reading Execution Plans and Measuring Full-Text Search

### 10.1. PostgreSQL EXPLAIN ANALYZE

Use `EXPLAIN` with `BUFFERS` to inspect access paths and page counts:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    article_id,
    title,
    ts_rank_cd(
        search_vector,
        websearch_to_tsquery('english', 'database performance')
    ) AS relevance
FROM articles
WHERE search_vector @@ websearch_to_tsquery('english', 'database performance')
ORDER BY relevance DESC, article_id
LIMIT 20;
~~~

A plan may contain a Bitmap Index Scan on GIN, Bitmap Heap Scan, Sort, and Limit. Inspect:

- Rows found by the bitmap index scan.
- Actual rows after heap recheck and filtering.
- Shared hit/read and temp read/write counts.
- Rows entering Sort versus 20 rows emitted.
- Sort Method and memory/spill.
- Per-node timing and total elapsed time.

If Sort receives hundreds of thousands of rows while Limit emits only 20, ranking and top-N costs likely dominate the query. If Bitmap Heap Scan reads many blocks or rechecks many rows, examine common terms, selectivity, and metadata filters.

### 10.2. Separating Candidate Count from Returned Count

During testing, record separately:

- Documents matching the full-text predicate before secondary filters if measurable.
- Documents remaining after tenant/status/permission filters.
- Documents scored for rank.
- Documents sorted or considered for top-k.
- Rows returned.
- Pages or blocks read.
- Rows rechecked or discarded.

These figures pinpoint whether cost comes from the inverted index, filtering, ranking, sorting, or payload fetching. Recording only total elapsed time makes it hard to know whether to tune the analyzer, index, predicates, or result limits.

### 10.3. Measuring Latency by Query Type

A search benchmark suite should cover:

- Rare terms matching only a few documents.
- Common terms matching most of the corpus.
- Multi-term `AND` queries.
- Multi-term `OR` queries.
- Phrase/proximity queries.
- Prefix or wildcard queries if supported.
- Queries with tenant/status filters.
- Empty or stopword-only queries.
- Ranked and sorted queries.
- First page, next page, and deep pages.

Record p50, p95, p99, throughput, errors, timeouts, CPU, buffer reads, temp I/O, and candidate counts. Run both warm-cache and cold-cache scenarios where operationally relevant.

### 10.4. Testing Concurrency

Search latency varies dramatically by term. A rare-term query may finish quickly; a common-term query may scan hundreds of thousands of candidates. Single-client benchmarks cannot capture contention when many broad queries run simultaneously.

Ramp client concurrency in steps and record:

- Actual query rate.
- Mean and high-percentile candidate counts.
- p95/p99 by query type.
- CPU and I/O.
- Buffer cache hits/reads.
- Temporary files or spills.
- Connection wait and lock wait times.
- Full-text index update lag.

If broad queries saturate the DBMS, enlarging the connection pool can worsen CPU and cache contention. Enforce concurrency limits or workload isolation when metrics justify it.

## 11. Optimizing Top-K and Result Limits

### 11.1. Return Only Required Columns

Avoid `SELECT *` in search queries. Fetch only ID, title, score, and displayed metadata. Large `body` columns can be retrieved after the top-k has been chosen.

Example:

~~~sql
WITH top_hits AS (
    SELECT
        article_id,
        ts_rank_cd(
            search_vector,
            websearch_to_tsquery('english', 'database performance')
        ) AS relevance
    FROM articles
    WHERE search_vector @@ websearch_to_tsquery('english', 'database performance')
    ORDER BY relevance DESC, article_id
    LIMIT 20
)
SELECT
    a.article_id,
    a.title,
    a.summary,
    h.relevance
FROM top_hits AS h
JOIN articles AS a
    ON a.article_id = h.article_id
ORDER BY h.relevance DESC, a.article_id;
~~~

Depending on the optimizer, a CTE may be inlined or materialized. Inspect the plan to confirm `body` is not read for the entire candidate set before top-k selection. Never rely on CTE syntax alone to assume execution order.

### 11.2. Bound Term Count and Query Length

A search API should set sensible limits on:

- Input character length.
- Term count after analysis.
- Number of Boolean operators.
- Expression nesting depth.
- Number of searched fields.
- Maximum results per request.
- Pagination depth.

Communicate limits clearly and validate inputs properly. If a user submits an overly broad query, suggest adding terms or filters rather than executing an expensive search.

### 11.3. Avoid Exact Count by Default

If the UI does not strictly need an exact total, use `has_more` or an estimate. Requesting 21 rows to display 20 suffices to tell whether a next page exists.

If caching counts, define freshness bounds and invalidation logic. Any approximate or lagged figure must be presented accurately per product requirements.

### 11.4. Caching Popular Queries

Popular queries can have their results cached for a bounded window. Caches can store IDs and scores or full rendered results. Consider:

- Query normalization so equivalent strings share cache entries.
- Including tenant and permissions inside the cache key.
- Cache TTL and invalidation when content changes.
- Whether relevance order is stable across runs.
- Whether results depend on user, language, or time.
- Whether caching creates memory pressure or stale results.

Never cache search results without tenant or permission context. Doing so risks leaking documents across users or organizations.

## 12. Example Analysis of a Slow Search Query

### 12.1. Context

A knowledge portal holds 8 million articles. The search API accepts a query and returns the 20 highest-relevance documents:

~~~sql
SELECT
    article_id,
    title,
    ts_rank_cd(
        search_vector,
        websearch_to_tsquery('english', :query)
    ) AS relevance
FROM articles
WHERE status = 'PUBLISHED'
  AND tenant_id = :tenant_id
  AND search_vector @@ websearch_to_tsquery('english', :query)
ORDER BY relevance DESC, article_id
LIMIT 20;
~~~

Suppose the common query `database` matches 1.2 million documents across the corpus, of which the current tenant has 420,000 published articles. The API returns only 20 rows, yet the DBMS may have to evaluate many candidates to compute rank and select the top results.

### 12.2. Hypothetical Plan

An illustrative PostgreSQL plan:

~~~text
Limit
  -> Sort
       Sort Key: ts_rank_cd(search_vector, query) DESC, article_id
       Sort Method: top-N heapsort
       -> Bitmap Heap Scan on articles
            Recheck Cond: (search_vector @@ query)
            Filter: (status = 'PUBLISHED' AND tenant_id = ...)
            -> Bitmap Index Scan on idx_articles_search_vector
                 Index Cond: (search_vector @@ query)
~~~

This is an illustrative diagram, not measured output from a live system. It shows GIN locating candidates, heap scan reading and filtering metadata, and Sort picking the top 20.

If the bitmap index scan emits a huge number of entries before tenant filtering, you may need to improve how metadata combines with the full-text predicate, use a partial index for the target status, or partition by tenant if workload and scale justify it. Check actual rows at each node to confirm.

### 12.3. Hypotheses to Verify

- The term `database` is too common, creating a large candidate set.
- Tenant/status filters discard most candidates only after the full-text step.
- Rank is computed for hundreds of thousands of documents.
- Top-N sort still inspects every post-filter candidate.
- Large `body` payloads inflate heap fetch costs.
- A large GIN index causes buffer reads and cache pressure.
- A separate count query imposes load equal to or greater than the search query.

### 12.4. Candidate Experiments

1. Check whether tenant/status filters can combine more effectively with the full-text access path.
2. Evaluate a partial GIN index covering only `PUBLISHED` documents if status update frequency allows.
3. Fetch only ID, title, and score during top-k selection; fetch payloads afterward.
4. Cap overly broad queries and prompt for additional terms when candidates exceed a threshold.
5. Drop exact count if the product only needs `has_more`.
6. Cache popular queries scoped by tenant and permissions.
7. Evaluate partitioning if tenant or time predicates enable effective pruning.
8. Re-measure across rare terms, common terms, and multi-term combinations.

Do not apply all changes at once. Test one hypothesis or isolatable change group at a time to attribute impact accurately.

### 12.5. Illustrative Results Table

| Metric | Before | After Experiment | Meaning |
|---|---:|---:|---|
| Post-filter candidates | 420,000 | 95,000 | Scope requiring ranking shrunk |
| Returned rows | 20 | 20 | API limit preserved |
| p95 | 1,450 ms | 390 ms | Latency reduced |
| Shared blocks read | 35,000 | 9,200 | Fewer pages loaded |
| Temp blocks written | 0 | 0 | No spill during test |
| Index size | 18 GB | 19 GB | Slight increase from experimental structure |

Figures are purely illustrative. Identify candidate counts at the exact node in the plan; do not confuse returned rows with ranked rows. When index size grows while latency drops, also evaluate cache footprint and write overhead.

## 13. Common Mistakes When Optimizing Full-Text Search

**Assuming a full-text index makes every query fast.**  
Common terms can still generate huge candidate sets. Always measure candidate counts and ranking cost.

**Assuming LIMIT 20 processes only 20 documents.**  
The DBMS may have to score and inspect many candidates before picking the top 20.

**Using leading-wildcard LIKE on a large corpus.**  
Standard B-trees generally do not support substring search this way. Choose full-text, trigram, or n-gram indexing based on required semantics.

**Using different analyzers at index time and query time.**  
Inconsistent tokenization, stopwords, and stemming can drop matches or distort relevance.

**Failing to test Vietnamese and Unicode text.**  
Whitespace tokenization may fail Vietnamese search quality expectations. Test with real corpora and queries.

**Always requesting an exact count.**  
Counting all matches can be expensive even when the API renders one page. Consider `has_more` or approximate counts.

**Using very deep OFFSET for relevance results.**  
The DBMS may have to process and discard many candidates. Use cursors where appropriate and measure whether ranking remains the dominant cost.

**Applying metadata filters after global top-k selection.**  
This can drop valid tenant results or violate permission guarantees. Filters must be part of the query semantics.

**Indexing every text field.**  
Large indexes inflate storage, cache pressure, and write overhead. Select fields based on actual search needs.

**Ignoring index maintenance overhead.**  
Mutating text drives tokenization, posting updates, population, or cleanup work.

**Comparing relevance scores across DBMSs.**  
Ranking formulas and configurations differ. Evaluate using a unified query set and relevance judgments.

## 14. Testing and Reporting Process

A full-text search benchmark report should document:

### Goals and Corpus

- Document count and text sizes.
- Document length distribution.
- Language, analyzer, parser, stopwords, and synonyms.
- Ratio of published or accessible documents.
- Text `INSERT/UPDATE/DELETE` rates.

### Query Suite

- Common terms and rare terms.
- `AND`/`OR`, phrase, prefix, and boolean queries.
- Queries with metadata filters.
- Empty, stopword-only, and long inputs.
- First page, next page, and deep pages.
- Queries with exact counts vs. `has_more`-only queries.

### Performance Metrics

- p50/p95/p99 latency and throughput.
- Candidate count, filtered count, ranked count, and returned count.
- Buffer hits/reads and logical/physical I/O.
- CPU, memory, temp I/O, and sorts.
- Index size and index update speed.
- Population lag, replication lag, and errors/timeouts.

### Search Quality

- Precision@k: fraction of top-k results judged relevant.
- Recall@k or recall on an evaluation set: ability to find relevant documents.
- NDCG@k if weighted relevance ordering needs evaluation.
- Results broken down by language, tenant, query type, and document group.

Performance optimization must not degrade search quality beyond acceptable bounds. Shrinking candidates by dropping terms or over-filtering can make queries fast while missing relevant documents.

### Experiment Summary

The report should state:

- Environment conditions and DBMS version.
- Full-text index configuration.
- Workload and concurrency level.
- Before/after execution plans.
- Candidate set size and ranking cost.
- Latency, throughput, I/O, caching, and storage.
- Top-k result quality.
- Write impact and index update lag.
- Limitations and unverified assumptions.

## 15. Conclusion

Full-text search uses inverted indexes to match documents by analyzed terms, after which it may filter, score relevance, and select the top-k. Indexes avoid full-text scans in many scenarios, yet do not guarantee cheap queries when terms are common or candidate sets are large. A small `LIMIT` caps returned rows only; ranking, sorting, and exact counts may still process vast numbers of documents.

Tuning requires evaluating analyzers, languages, stopwords, index structures, metadata filters, ranking, pagination, and concurrency together. PostgreSQL GIN, MySQL `FULLTEXT`, SQL Server Full-Text Catalog, and Oracle Text each have distinct semantics, parsers, and update mechanisms. Read execution plans for your specific engine, measure candidate and ranked counts, inspect buffer/I/O, and weigh write cost and storage size.

A solid solution preserves search quality, enforces access permissions, and meets latency targets under realistic load. Relevance metrics should be evaluated on representative query sets, and benchmarks must be repeatable under identical corpora, configurations, and concurrency.

## Self-Check Questions

1. How does an inverted index organize data differently from a B-tree index?
2. Why is full-text search not equivalent to substring matching with `LIKE`?
3. How do tokenization, stopwords, and stemming affect search results?
4. Why does a PostgreSQL GIN index help find terms yet not automatically sort results by `ts_rank_cd`?
5. Is a relevance score the probability that a document is correct? Explain.
6. A query returns 20 rows while matching 400,000 documents. What work might the DBMS still perform?
7. Which costs does a top-N sort reduce, and which costs does it not eliminate?
8. Why can an exact count cost nearly as much as the top-k query?
9. What limitations does keyset pagination by relevance have when scores are computed dynamically?
10. When can a status-based partial/filtered index shrink the candidate set, and when does it increase write cost?
11. Why should you test a Vietnamese analyzer rather than relying solely on whitespace tokenization?
12. Design a measurement plan for a search API covering rare terms, common terms, ranking, `has_more`, and concurrent load.

When evaluating a full-text query, always ask: what terms does the analyzer produce, how many candidates does the inverted index return, how many documents survive filters, how many documents must be ranked, and what must the DBMS do to pick the top-k? Those numbers reveal where the true cost lies.
