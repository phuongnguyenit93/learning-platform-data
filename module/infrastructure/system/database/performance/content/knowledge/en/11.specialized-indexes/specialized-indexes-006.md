# Full-Text Search Indexes and Differences from String Matching with LIKE

Applications frequently need to search content inside titles, descriptions, notes, articles, or user-entered text. Two common approaches exist: using string predicates like `LIKE` for character pattern matching, or using a full-text index to search words and phrases in a natural-language manner.

These two approaches serve different requirements. `LIKE` checks whether a string matches a character pattern; full-text search parses text into tokens or lexemes, applies linguistic rules, and searches by words, phrases, or search operators. Choosing the wrong mechanism can cause queries to scan many rows, return unexpected results, or increase write overhead without improving the search experience.

Within DATABASE_PERFORMANCE, you need to understand how specialized indexes organize data, the conditions under which the optimizer can leverage them, update costs, and how to measure effectiveness on real workloads. This lesson explains full-text indexes, compares them against `LIKE`, presents implementations across major DBMSs, and outlines a verification workflow.

## 1. How Does LIKE Match Character Patterns?

`LIKE` is a string pattern-matching operator. Two common wildcard characters:

- `%` matches zero or more characters.
- `_` matches exactly one character.

Examples:

```sql
-- Find values starting with "Data"
SELECT id, title
FROM articles
WHERE title LIKE 'Data%';

-- Find values ending with "Guide"
SELECT id, title
FROM articles
WHERE title LIKE '%Guide';

-- Find the substring "base" anywhere in the string
SELECT id, title
FROM articles
WHERE title LIKE '%base%';

-- The "_" character represents a single character
SELECT code
FROM products
WHERE code LIKE 'A_7%';
```

`LIKE` compares characters according to the database engine's collation and rules. Collation can affect case sensitivity, accents, character ordering, and comparison behavior. Thus, the exact same `LIKE` pattern can yield different results across two columns or two DBMSs with different collations.

If you need to match literal `%` or `_` characters, you must escape them per the DBMS syntax. Each SQL dialect has its own escape-clause rules and backslash handling; check your DBMS documentation rather than concatenating patterns arbitrarily.

### Can LIKE Use a B-tree Index?

The ability to leverage a B-tree depends on pattern shape, collation, data type, and the DBMS:

- A pattern with a fixed prefix such as `Data%` can be converted into a range search on a B-tree if conditions and collation allow it.
- A pattern starting with a wildcard such as `%Data` or `%Data%` generally cannot determine a starting point in B-tree order, so a standard B-tree index cannot narrow the range by prefix.
- Some DBMSs can further optimize certain pattern forms or use other index types; verify with the execution plan.

For example, an index on `title` can support a prefix `LIKE` query:

```sql
CREATE INDEX idx_articles_title
ON articles (title);

SELECT id, title
FROM articles
WHERE title LIKE 'Data%';
```

However, that B-tree index typically cannot resolve this query:

```sql
SELECT id, title
FROM articles
WHERE title LIKE '%database%';
```

With a leading-wildcard pattern, the DB may have to scan many or all rows and test each string. If the table is small, a sequential scan can still be cheaper than index access; using a scan does not automatically prove an index is missing.

`LIKE` fits when you need to match a character pattern, find a simple prefix or suffix, search a substring, or query a small dataset. `LIKE` does not inherently understand synonyms, word forms, stop words, term weights, or relevance ranking. Nor does it parse sentences into linguistic tokens.

## 2. Full-Text Search Organizes Data Differently from LIKE

A full-text index typically analyzes text into searchable units. The general pipeline includes:

1. Splitting text into tokens using a parser/tokenizer.
2. Normalizing tokens, such as lowercasing or normalizing word forms.
3. Optionally removing stop words, such as overly common words.
4. Optionally applying stemming or lemmatization to group inflected forms under a root or canonical form.
5. Recording token positions in the document and building an inverted index structure.
6. At search time, parsing the query with matching rules and looking up those tokens in the index.

An inverted index maps a token to the list of documents or positions where it appears. This allows the system to locate documents containing a term without comparing the full text of every row.

Depending on the DBMS, full-text search can support matching all or any query words, phrase searches by order and proximity, `AND`/`OR`/`NOT` operators, related word forms, relevance ranking, and different weights for titles, descriptions, and bodies. Not every DBMS offers the same feature set; read the syntax and rules of your specific DBMS.

### Full-Text Search Is Not Arbitrary Substring Matching

Full-text search typically searches by token or lexeme. If a user searches for `base`, results may include documents containing the token `base`, but not necessarily every word containing the substring `base` such as `database`. Results depend on the parser, stemming, dictionary, and query mode.

Conversely, `LIKE '%base%'` can match `database`, `based`, or a substring in the middle of a word. It does not need to understand word boundaries.

| Requirement | LIKE | Full-Text Search |
|---|---|---|
| Match any arbitrary character slice | Possible, with wildcards | Usually not the primary goal |
| Search by word tokens | Possible if string pattern matches, without linguistic understanding | Yes |
| Phrase search | Must craft character patterns manually, brittle to formatting | Usually has phrase syntax |
| Stemming / word variants | Not natively supported | Can be supported via analyzer/dictionary |
| Stop words | Not automatically removed | Can be removed per configuration |
| Relevance ranking | Not built-in | Usually available |
| B-tree with fixed prefix | Can leverage B-tree | Uses dedicated full-text structures |
| Substring search with leading wildcard | B-tree usually ineffective | Does not guarantee substring matching |

## 3. Choosing a Mechanism Based on Search Requirements

Before creating an index, describe precisely what users expect to find:

- **Prefix:** find names starting with the entered string, e.g., `Tran%`.
- **Substring:** find a character sequence anywhere in the string, e.g., `%phan%`.
- **Word:** find documents containing an independent word or matching token.
- **Phrase:** find words appearing consecutively in order.
- **All words / any word:** define logical relationships between tokens.
- **Language and variants:** handle diacritics, case, compound words, inflections, and stop words.
- **Ranking:** which results should appear first when many documents match?

| Scenario | Mechanism to Consider | Reason |
|---|---|---|
| SKU codes starting with user-entered string | B-tree and prefix `LIKE` | Fixed prefix exists |
| Product names containing an arbitrary character slice | Substring mechanism such as trigram or equivalent | Leading wildcard, must match inside words |
| Articles containing terms related to `database tuning` | Full-text index | Requires tokenization and ranking |
| Exact phrase `query plan` | Full-text phrase search or string matching depending on requirements | Must preserve word order and proximity |
| Phone numbers or identifier codes | Exact/prefix matching per data type | Does not need stemming or linguistic ranking |
| Similar names despite typos | Fuzzy search, trigram, or appropriate search engine | Needs similarity scoring, not just tokens |

Do not use full-text search for every text column. Order codes, emails, SKUs, phone numbers, and identifier strings typically need exact or prefix matching rules. Also avoid running `LIKE` over long content simply because the syntax is simple if the real workload must scan millions of documents.

## 4. PostgreSQL: `tsvector`, `tsquery`, and GIN

PostgreSQL provides built-in text search. Text is converted to a `tsvector`, and the search query is converted to a `tsquery`. The `@@` operator checks whether a vector matches a query.

### Creating a Full-Text Index

Suppose the `articles` table has `title` and `body`. You can create a GIN index on the combined expression:

```sql
CREATE INDEX idx_articles_fts
ON articles
USING GIN (
    to_tsvector(
        'simple',
        coalesce(title, '') || ' ' || coalesce(body, '')
    )
);
```

In this example, the `'simple'` configuration normalizes tokens without performing language-specific stemming. If stemming or stop words are needed, choose a text search configuration appropriate for your language and data. Available configuration names depend on the installation.

Queries must use the matching expression and configuration:

```sql
SELECT id, title
FROM articles
WHERE to_tsvector(
    'simple',
    coalesce(title, '') || ' ' || coalesce(body, '')
) @@ plainto_tsquery('simple', 'database optimization');
```

Common query-building functions:

- `plainto_tsquery`: turns plain text into an `AND` condition across parsed words.
- `phraseto_tsquery`: creates a phrase query preserving positional proximity between tokens.
- `websearch_to_tsquery`: supports search syntax similar to what users type in web UIs.
- `to_tsquery`: uses explicit `tsquery` syntax, allowing specialized query operators.

Example phrase search with ranking:

```sql
SELECT
    id,
    title,
    ts_rank(
        to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(body, '')),
        phraseto_tsquery('simple', 'database optimization')
    ) AS rank
FROM articles
WHERE to_tsvector(
    'simple',
    coalesce(title, '') || ' ' || coalesce(body, '')
) @@ phraseto_tsquery('simple', 'database optimization')
ORDER BY rank DESC
LIMIT 20;
```

To avoid repeating the expression in queries and guarantee the query expression matches the index, you can use a generated column storing `tsvector` if your PostgreSQL version and expression satisfy immutability rules:

```sql
ALTER TABLE articles
ADD COLUMN search_document tsvector
GENERATED ALWAYS AS (
    setweight(to_tsvector('simple', coalesce(title, '')), 'A') ||
    setweight(to_tsvector('simple', coalesce(body, '')), 'B')
) STORED;

CREATE INDEX idx_articles_search_document
ON articles
USING GIN (search_document);

SELECT id, title
FROM articles
WHERE search_document @@ plainto_tsquery('simple', 'database optimization');
```

`A`/`B` weights prioritize tokens from the title over the body when ranking with compatible functions. A stored generated column increases row size and write cost because the vector must be updated whenever source columns change.

### Checking Parsers and Language Configurations

PostgreSQL can display how a configuration parses text using `ts_debug`:

```sql
SELECT *
FROM ts_debug('simple', 'Tối ưu hiệu năng cơ sở dữ liệu');
```

For Vietnamese content, do not assume the `english` configuration or any arbitrary configuration will segment words, normalize diacritics, and handle compound words as expected. Inspect the parser, dictionary, stop words, and lexicon of the installed configuration. If the application needs substring or proper-name matching, a parallel mechanism may be required.

### GIN vs. GiST

GIN is generally the common choice for full-text search because it maps tokens to documents containing them. GiST can also support text search in some scenarios, but may use lossy representations requiring candidate row rechecks. Measure index size, query speed, update speed, and build time on real data.

## 5. MySQL: FULLTEXT and MATCH ... AGAINST

MySQL supports `FULLTEXT` indexes on `CHAR`, `VARCHAR`, or `TEXT` columns depending on storage engine and version. With InnoDB, you can create an index:

```sql
ALTER TABLE articles
ADD FULLTEXT INDEX ft_articles_title_body (title, body);
```

Natural language query:

```sql
SELECT
    id,
    title,
    MATCH(title, body)
        AGAINST ('database optimization' IN NATURAL LANGUAGE MODE) AS score
FROM articles
WHERE MATCH(title, body)
        AGAINST ('database optimization' IN NATURAL LANGUAGE MODE)
ORDER BY score DESC
LIMIT 20;
```

The column list in `MATCH()` must correspond to a matching `FULLTEXT` index. Natural language mode tokenizes terms according to MySQL's parser and rules, then computes a relevance score.

Boolean mode allows expressing search conditions with dedicated syntax:

```sql
SELECT id, title
FROM articles
WHERE MATCH(title, body)
      AGAINST ('+database +optimization -deprecated' IN BOOLEAN MODE);
```

Boolean symbols, mandatory/exclusion rules, prefixes, and phrases must follow MySQL syntax. Never treat a Boolean query string as raw SQL; still pass it via parameter binding to prevent SQL injection.

### Factors Affecting MySQL FULLTEXT Results

- **Stopword list:** common words may be excluded from the index or query.
- **Token size:** InnoDB enforces configurable minimum and maximum token lengths.
- **Parser:** the default parser splits tokens per engine rules; the `ngram` parser can suit languages without whitespace word boundaries or special segmentation needs.
- **Collation and charset:** affect normalization and character comparison.
- **Engine/version:** behavior and limits can differ across InnoDB, MyISAM, and versions.

You can inspect InnoDB's full-text parser and statistics via system tables in `INFORMATION_SCHEMA` or `INNODB_FT_*` depending on version and configuration. When changing stopword or token-size settings, plan index rebuilds and test in the target environment.

MySQL `FULLTEXT` searches tokens produced by its parser. It does not automatically turn into arbitrary substring matching like `LIKE '%base%'`. If substring matching is required, evaluate the `ngram` parser or a specialized solution and confirm exact matching behavior.

## 6. SQL Server: Full-Text Catalog and CONTAINS/FREETEXT

SQL Server implements Full-Text Search using a full-text catalog and a full-text index. The index links to a unique key index to identify rows.

Example creating a catalog and index:

```sql
CREATE FULLTEXT CATALOG ArticleCatalog AS DEFAULT;
GO

CREATE FULLTEXT INDEX ON dbo.Articles
(
    Title LANGUAGE 1033,
    Body LANGUAGE 1033
)
KEY INDEX PK_Articles
ON ArticleCatalog
WITH CHANGE_TRACKING AUTO;
GO
```

`1033` is the English LCID in this example. Choose the language matching your actual content and installed word breakers and stemmers. The key name `PK_Articles` must be an existing unique key index on the table.

`CONTAINS` enables explicit full-text condition queries:

```sql
SELECT a.ArticleId, a.Title
FROM dbo.Articles AS a
WHERE CONTAINS((a.Title, a.Body), '"database optimization"');
```

`FREETEXT` accepts a natural phrase for SQL Server to analyze linguistically:

```sql
SELECT a.ArticleId, a.Title
FROM dbo.Articles AS a
WHERE FREETEXT((a.Title, a.Body), 'improve database query performance');
```

You can use `CONTAINSTABLE` or `FREETEXTTABLE` to retrieve row keys and relevance ranks:

```sql
SELECT a.ArticleId, a.Title, ft.RANK
FROM CONTAINSTABLE(
    dbo.Articles,
    (Title, Body),
    '"database optimization"'
) AS ft
JOIN dbo.Articles AS a
    ON a.ArticleId = ft.[KEY]
ORDER BY ft.RANK DESC;
```

Full-text population can be monitored through catalog views and population status. With change tracking, understand how SQL Server propagates updates into the full-text index and how long it takes for new content to become searchable.

SQL Server Full-Text Search uses language-specific word breakers, stemmers, and stoplists. It suits natural-language searching but is not an arbitrary substring match. `LIKE '%term%'` and `CONTAINS` have different semantics; their result sets are not necessarily identical.

## 7. Oracle Text: CONTEXT Index and CONTAINS

Oracle Text provides document and text content search capabilities. With the `CONTEXT` index type, you can index a content column:

```sql
CREATE INDEX idx_articles_text
ON articles(body)
INDEXTYPE IS CTXSYS.CONTEXT;
```

Then query using Oracle Text operators:

```sql
SELECT id, title, SCORE(1) AS score
FROM articles
WHERE CONTAINS(body, 'database AND optimization', 1) > 0
ORDER BY score DESC;
```

Oracle Text includes lexers, stoplists, section groups, and configuration components to analyze content. You can create preferences suited to a format or language and attach them to the index. You must define an index synchronization policy; with a `CONTEXT` index, source data changes may require scheduled or configured synchronization, such as calling `CTX_DDL.SYNC_INDEX`.

Manual sync example:

```sql
BEGIN
  CTX_DDL.SYNC_INDEX('IDX_ARTICLES_TEXT');
END;
/
```

When new data appears in search results depends on the index type and sync policy. If business rules require newly committed data to be searchable immediately, test update latency and select an appropriate configuration.

Oracle Text supports rich query operators and scoring. Syntax, preferences, and execution privileges depend on the Oracle version, schema, and Oracle Text configuration deployed.

## 8. Vietnamese, Diacritics, and Word Segmentation

Vietnamese text introduces specific requirements:

- Accented vs. unaccented text: should `cơ sở dữ liệu` and `co so du lieu` be treated as equivalent?
- Compound words and word boundaries: a single concept can span multiple syllables; splitting on whitespace does not always reflect business search units.
- Writing variants: casing, punctuation, combining Unicode characters, and Unicode normalization forms.
- Stop words: high-frequency words may carry low standalone search value, yet removing them can alter phrase meaning.
- Proper names, codes, and technical terms: may need token preservation or custom dictionaries.

Do not assume every full-text engine handles Vietnamese well just because it supports Unicode. Unicode allows storing and comparing characters, but does not by itself supply a Vietnamese word segmenter or accent-folding rules.

### Defining Search Rules Before Creating an Index

Build a representative test suite:

| Text in Data | Query to Test | Question |
|---|---|---|
| Cơ sở dữ liệu quan hệ | cơ sở dữ liệu | Does it find the full desired phrase? |
| Tối ưu hóa truy vấn | toi uu hoa truy van | Must unaccented queries be supported? |
| Database performance | database | Match standalone tokens or also substrings inside words? |
| Hệ quản trị CSDL | CSDL | Is a synonym or alias dictionary needed? |
| Nguyễn Văn An | nguyen van an | How are diacritic folding and proper names handled? |
| SQL Server 2022 | SQL 2022 | Are codes and numbers preserved as tokens? |

If accent-insensitive search is needed, you can maintain a separate normalized field or configure a suitable analyzer. Keep the original text for display and guarantee consistent normalization rules between indexing and querying. Do not strip accents only on the query side without normalizing indexed content by the same rule.

For critical Vietnamese content, evaluate specialized parsers/dictionaries or language-aware search engines. Measure precision (fraction of returned results that are relevant) and recall (fraction of relevant documents found), not just speed.

## 9. Substring Search with Trigrams or Similar Mechanisms

If the actual requirement is matching a substring at any position, full-text token search may not fit. Some DBMSs provide specialized indexes for substrings.

PostgreSQL offers the `pg_trgm` extension, breaking strings into trigrams (groups of three consecutive characters) and supporting operators such as `LIKE`/`ILIKE` or similarity. Example:

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX idx_articles_title_trgm
ON articles
USING GIN (title gin_trgm_ops);

SELECT id, title
FROM articles
WHERE title ILIKE '%database%';
```

A trigram index can accelerate leading-wildcard queries that a standard B-tree cannot narrow effectively. However, overly short search strings or inputs failing to produce useful trigrams may prevent the index from helping much. Trigram indexes also carry their own storage and update costs.

Other DBMSs or search engines offer `ngram` parsers, reverse indexes, or similar structures. Verify exact semantics, because `ngram` and full-text tokenization are not equivalent. If users need to match partial codes or names, trigram/fuzzy search may fit better than full-text search.

## 10. Storage and Update Costs of Full-Text Indexes

A full-text index builds auxiliary structures alongside the source data. Footprint depends on unique token count, term occurrences, positions, indexed columns, document length, analyzer configuration, and DBMS storage layout.

Costs to account for:

- Index and metadata storage space.
- CPU to tokenize and analyze text during inserts/updates.
- I/O and transaction log volume generated during updates.
- Index build or rebuild duration on large tables.
- Lag between data modification and search visibility for new content.
- Backup, replication, and maintenance overhead.
- Query resources when broad searches match or return excessive results.

If rows with long text are updated frequently, a full-text index can generate heavy maintenance work. Consider separating rarely changing content, limiting indexed fields, or moving search indexing to an asynchronous pipeline if the business tolerates eventual visibility.

For asynchronously updated indexes, monitor backlogs, processing duration, and sync errors. Never assume committed data immediately appears in full-text results if the indexing pipeline has not finished.

## 11. Measuring Performance and Result Quality

A search benchmark needs representative data and realistic query sets. Never run a single common keyword on a small table and declare the full-text index effective.

### Baseline for LIKE

Record p50/p95/p99 latency and queries per second; rows examined and rows returned; logical/physical reads or equivalent metrics; CPU, I/O, and data size; exact patterns tested; and the execution plan showing scan vs. seek and whether an index was used.

### Baseline for Full-Text

Record search and ranking duration; token count in queries and candidate document counts; final rows after additional filters; full-text index size and build time; insert/update/delete overhead; sync lag; and precision/recall over an evaluated query set.

### Fair Comparisons

1. Use the same dataset and representative query set.
2. Define desired semantics upfront: substring, token, phrase, or Boolean.
3. Do not compare two queries with different semantics as if they answer the same question.
4. Measure both warm-cache and cold-cache scenarios if relevant to the workload.
5. Run multiple iterations, separating index build time from query time.
6. Measure both reads and writes to expose index maintenance costs.
7. Check result counts and relevance, not just elapsed time.

An execution plan may show the full-text index is used, yet you still need to inspect candidate counts, remaining filters, and ranking. An overly broad full-text query can match hundreds of thousands of documents; sorting by rank or joining to other tables can still be expensive.

## 12. Combining Full-Text Search with Business Predicates

In real applications, text search commonly accompanies filters by tenant, status, access permissions, dates, or categories. Example:

```sql
SELECT id, title
FROM articles
WHERE tenant_id = ?
  AND status = 'PUBLISHED'
  AND /* full-text predicate appropriate for the DBMS */;
```

The full-text index locates documents by content; a B-tree or another structure can help filter by tenant/status. The optimizer must combine the two candidate sets. Performance depends on selectivity, index combination capabilities, and processing order.

Key principles:

- Always enforce access-control and tenant checks in the database or a trusted guard layer; never rely on ranking to restrict what data a user can see.
- Evaluate candidate document counts before and after filtering.
- If one tenant dominates data volume, consider partitioning or scoped index strategies if supported by the DBMS.
- Avoid returning excessive results; use top-k, pagination, or appropriate cursors.
- Ranking should be evaluated over the necessary candidate set; business filters must be applied properly to prevent data leakage.
- Use parameter binding for search input and validate special syntax of the full-text query language.

Full-text queries may have special syntax for parentheses, plus/minus signs, wildcards, or phrases. Parameter binding protects the SQL layer, but the application must still validate permitted search syntax and bound query complexity.

## 13. Practical Example: Choosing Search Mechanisms for Articles

An application has an `articles` table with `id`, `tenant_id`, `status`, `title`, `body`, and `created_at`. Users can search by article code, title, or body.

### Requirement 1: Article Code Starting with Input String

If `article_code` is searched by prefix, a B-tree with prefix `LIKE` is appropriate:

```sql
CREATE INDEX idx_articles_code
ON articles(article_code);

SELECT id, article_code, title
FROM articles
WHERE article_code LIKE 'DB-20%';
```

### Requirement 2: Searching Words in Title and Body

Use a full-text index with an appropriate analyzer. The query must combine tenant and status predicates, then rank results within the permitted scope.

### Requirement 3: Finding a Substring Inside a Name

If a user types `tabase` and expects to match `database`, full-text token search may not return it. Use a verified substring index such as trigram or `ngram`.

### Requirement 4: Searching an Exact Phrase

Use the full-text engine's phrase query if tokenization and word-proximity rules fit. If business rules demand an exact contiguous character sequence, use string matching with explicit normalization rules.

A single UI search box can route different query types based on input classification or user-selected mode. Do not force every requirement into one `LIKE` query or one full-text query.

## 14. Safe Deployment Workflow

1. **Collect real queries.** Categorize prefix, substring, token, phrase, fuzzy, and identifier lookups.
2. **Define semantics.** Specify case, diacritics, stop words, stemming, compound words, ranking, and data freshness.
3. **Select mechanisms.** B-tree for appropriate exact/prefix lookups; full-text for token/phrase; trigram or ngram for substring/fuzzy where supported.
4. **Test parsers/analyzers.** Use a representative language dataset, including proper names, accents, compound words, and codes.
5. **Create the index in a test environment.** Measure build time, footprint, write impact, and sync behavior.
6. **Inspect execution plans.** Confirm queries use the intended index with reasonable candidate counts.
7. **Evaluate relevance.** Verify precision, recall, phrase matching, and ranking.
8. **Run concurrent load tests.** Combine search queries with inserts/updates and normal transactional workloads.
9. **Deploy with monitoring.** Watch p95/p99 latency, errors, index size, write latency, and sync lag.
10. **Keep a rollback plan.** Know how to drop the index or revert to the prior query path if results fall short.

Never build a full-text index based on a single example search. Use a representative query suite and dataset to avoid tuning for one rare keyword or simplistic linguistic case.

## 15. Common Mistakes

- **Running `LIKE '%term%'` on huge tables without measuring:** standard B-trees usually cannot narrow ranges with a leading wildcard.
- **Using full-text to replace every `LIKE`:** full-text searches tokens and does not guarantee mid-word substring matches.
- **Assuming full-text indexes are always fast:** overly broad queries, ranking, or extra filters can still consume heavy CPU and I/O.
- **Not testing the analyzer:** words split, normalized, or stripped unexpectedly cause missing or wrong results.
- **Ignoring Vietnamese and Unicode nuances:** Unicode support does not imply having a suitable Vietnamese tokenizer.
- **Forgetting write overhead:** every update to indexed text can increase CPU, I/O, logging, and update latency.
- **Ignoring sync lag:** asynchronous indexes may not yet contain recently committed documents.
- **Concatenating user-supplied full-text syntax directly into SQL:** creates injection risks and runaway query complexity.
- **Comparing speed without comparing semantics:** substring `LIKE` and full-text token search can return different result sets.
- **Skipping plan and candidate inspection:** an index may be used while still producing huge intermediate candidate sets.

## 16. Search Index Selection and Verification Checklist

| Question | What to Verify |
|---|---|
| Do users need prefix, substring, token, phrase, or fuzzy search? | Search semantics clearly documented |
| Does current `LIKE` use a leading wildcard? | Checked B-tree capability and execution plan |
| Which full-text index does the DBMS support? | Selected matching feature and version |
| Does the analyzer handle language and diacritics properly? | Representative test query suite exists |
| Are stop words, stemming, and ranking appropriate? | Results evaluated for relevance |
| How soon does new data appear in the index? | Sync policy defined |
| How much do storage and write costs increase? | Measured on near-production data |
| Do queries filter by tenant/permissions? | Data protection predicates preserved |
| Do queries use the right index and yield few candidates? | Execution plan and row counts inspected |
| Do p95/p99 and write workloads meet targets? | Before/after metrics under identical conditions |

## 17. Decision-Making Principles

`LIKE` and full-text search are not two syntactic ways of writing the same search operation. `LIKE` checks character patterns; full-text search parses text into tokens and applies linguistic rules. B-trees typically fit exact matches and certain prefix queries; leading wildcards usually prevent B-trees from narrowing ranges. Full-text indexes fit word, phrase, and relevance-ranked searches; substring or fuzzy searches may require trigrams, ngrams, or dedicated mechanisms.

Start from what users expect in their results, then pick an index structure suited to your DBMS and data language. Measure search latency, relevance, storage footprint, write overhead, and sync lag. A solid solution returns the right kind of results with acceptable latency while preserving the performance of the rest of the database workload.
