# Full-Text Search and How It Differs from LIKE

An e-commerce storefront has a search box for "wireless headphones"; a documentation portal needs articles containing the concepts "SQL index"; a forum wants posts matching the word "search" sorted by relevance. You can start with **LIKE**, yet as data grows and search requirements become richer, SQL databases often provide dedicated **full-text search** capabilities.

These two mechanisms do not merely differ in performance. More importantly, they **answer different questions**:

- **LIKE** asks: *Does this character string match a character pattern?*
- **Full-text search (FTS)** asks: *Does this document contain words/lexemes matching a search expression after text tokenization and normalization?*

For instance, the keyword **SQL** can appear as a **substring** inside **PostgreSQL** or **MySQL**. With a `LIKE` pattern such as `'%sql%'`, all of these names match. With full-text search using a standard tokenizer, however, **sql**, **postgresql**, and **mysql** are **three distinct lexemes**, so querying for **sql** does not automatically match those database product names.

That is a **semantic** difference, not an indexing bug. Conversely, if you need to find product SKUs containing `"AB-17"` or locate literal percent signs in a description, `LIKE` may be a better fit than FTS.

This lesson, **"Full-Text Search and How It Differs from LIKE"**, belongs to the **Extended Data Types** chapter of the **Database SQL** module. The primary hands-on portion uses **PostgreSQL 15+** with **tsvector**, **tsquery**, the **@@** operator, **GIN indexes**, relevance scoring, and **pg_trgm**. The closing sections compare **MySQL FULLTEXT**, **SQL Server Full-Text Search**, **SQLite FTS5**, and **Oracle Text**, while also addressing the nuances of searching **Vietnamese** text.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Accurately describe **LIKE**, **ILIKE**, and the **%** and **_** wildcards.
2. Explain why `LIKE` is not a word-level search system and has no built-in relevance ranking.
3. Describe the FTS pipeline: **text → tokens/lexemes → inverted index → tsquery → matches/ranking**.
4. Use **to_tsvector**, **plainto_tsquery**, **phraseto_tsquery**, **websearch_to_tsquery**, and **to_tsquery** in PostgreSQL.
5. Use **@@** to match documents with `AND`, `OR`, `NOT`, phrases, and lexeme prefixes.
6. Create a **generated stored tsvector** column, assign higher weight to titles than bodies, and create a **GIN** index.
7. Rank results with **ts_rank/ts_rank_cd** and generate highlighted snippets with **ts_headline**.
8. Distinguish word-based search from **substring**, **character prefix**, and **fuzzy/trigram** search.
9. Recognize the impact of stop words, stemming, language configurations, and Vietnamese diacritics.
10. Design searches enforcing **tenant** isolation, access permissions, published status, and safe query parameters.
11. Read `EXPLAIN` plans and pick an indexing strategy aligned with query patterns.
12. Translate FTS concepts to other SQL dialects without mixing up engine-specific syntax.

## 2. How Does LIKE Work?

In SQL, **LIKE** compares a string against a **pattern**.

Two common wildcards:

| Wildcard | Meaning | Example |
| --- | --- | --- |
| **%** | Matches **0 or more** characters | `'SQL%'` matches strings starting with `SQL` |
| **_** | Matches **exactly one** character | `'A_1'` matches `'AB1'` but not `'A1'` |

PostgreSQL example:

~~~sql
SELECT
    'SQL tutorial' LIKE 'SQL%' AS starts_with_sql,
    'PostgreSQL' LIKE '%SQL%' AS contains_sql,
    'AB1' LIKE 'A_1' AS three_chars,
    'A1' LIKE 'A_1' AS only_two_chars;
~~~

The results are **TRUE, TRUE, TRUE, FALSE** respectively for character matching on these sample strings.

### 2.1. Is LIKE Case-Sensitive?

In PostgreSQL, standard **LIKE** is generally case-sensitive according to the matching rules and collation in use; **ILIKE** is PostgreSQL-specific syntax for case-insensitive pattern matching under the active locale:

~~~sql
SELECT
    'sql notes' LIKE '%SQL%' AS like_result,
    'sql notes' ILIKE '%SQL%' AS ilike_result;
~~~

For these ASCII strings in a typical PostgreSQL setup:

~~~text
like_result  = FALSE
ilike_result = TRUE
~~~

Do not port **ILIKE** verbatim to every SQL database. MySQL and SQL Server often rely on case-insensitive collations or engine-specific mechanisms depending on configuration; Oracle and SQLite have their own rules as well. **Case-insensitive search** is not exclusive to FTS.

### 2.2. LIKE Knows Characters, Not Word Boundaries

~~~sql
SELECT
    'PostgreSQL' ILIKE '%sql%' AS substring_match,
    'MySQL' ILIKE '%sql%' AS another_substring_match,
    'SQL' ILIKE '%sql%' AS whole_word_match;
~~~

All three match because the pattern only requires the character sequence `"sql"` anywhere inside the string. `LIKE` has no concept of whether `"SQL"` stands alone as a word or sits at the end of a product/technology name.

**When an application needs to match whole words rather than arbitrary substrings, that is a clear reason to consider FTS.**

## 3. Escaping Wildcards and NULL Behavior in LIKE

If users want to search for a literal **percent sign** or **underscore**, those characters cannot appear unescaped as wildcards:

~~~sql
SELECT
    'Save 20%' LIKE '%!%%' ESCAPE '!' AS has_percent,
    'ma_sp_01' LIKE '%!_%' ESCAPE '!' AS has_underscore,
    'A!B' LIKE '%!!%' ESCAPE '!' AS has_bang;
~~~

In these patterns:

- **!%** means a literal **%** character.
- **!_** means a literal **_** character.
- **!!** means a literal **!** character.
- **ESCAPE '!'** sets `!` explicitly as the escape character instead of relying on backslash escape defaults that vary across environments.

**LIKE is also affected by NULL.**

~~~sql
SELECT
    NULL::TEXT LIKE '%sql%' AS null_left,
    'SQL' LIKE NULL::TEXT AS null_pattern;
~~~

Both return **NULL/UNKNOWN**, not `FALSE`. In a `WHERE ... LIKE ...` filter, rows evaluating to `UNKNOWN` are excluded.

### 3.1. Never Concatenate User Input Directly into SQL

A dangerous statement like:

~~~text
sql = "SELECT ... WHERE title LIKE '%" + userInput + "%'"
~~~

can introduce **SQL injection** if built via raw string concatenation. The right way is to use a **bind parameter** for the pattern and escape wildcards whenever the user intends a **literal** string search rather than raw `LIKE` wildcards.

PostgreSQL prepared statement example:

~~~sql
PREPARE demo_title_contains (TEXT) AS
SELECT title
FROM lab369_articles
WHERE title ILIKE '%' || $1 || '%'
ORDER BY title;
~~~

This uses a **SQL parameter that safely separates data from query syntax**, though a user entering **%** or **_** can still trigger wildcard behavior. For literal matching, add an escaping step aligned with your chosen `ESCAPE` character or construct the escaped pattern deliberately in application code or a helper function.

Do not run this `PREPARE` statement before creating the **lab369_articles** table in the hands-on section below.

## 4. When LIKE Starts Falling Short

These requirements quickly outgrow `LIKE`:

1. **Multiple keywords:** Does "SQL indexes" mean both words, either word, or that exact order?
2. **Morphology/language:** Should "running" and "run" be treated as related?
3. **Stop words:** Should ultra-common words like "the" affect ranking?
4. **Ranking:** Which article is more relevant when multiple articles contain the keyword?
5. **Weights:** Should a keyword match in the **title** outrank one in the body?
6. **Performance:** Scanning long text fields with leading wildcards across millions of rows.
7. **Phrases:** "full text" appearing adjacent differs from "full ... text".
8. **Vietnamese word segmentation:** Compound words like "điện thoại" and "cơ sở dữ liệu" are not single whitespace-delimited tokens like English words.
9. **Typos:** Should "postgress" suggest "postgres"?
10. **Security:** Users may search only within documents they are authorized to view.

FTS addresses a **major subset** of these needs, though not all of them automatically. For example, built-in PostgreSQL FTS is **not a spell-checker or a vector-embedding semantic engine**; fuzzy matching usually requires `pg_trgm` or a complementary search engine.

## 5. What Pipeline Does Full-Text Search Follow?

Conceptual pipeline:

~~~text
   INPUT DOCUMENT
  "PostgreSQL full text search"
              |
              v
      Parser / tokenizer
              |
              v
    Configured token stream
              |
              v
  Dictionary / normalization
  lowercasing, stop words, stemming
              |
              v
      Lexemes + positions
              |
              v
   TSVECTOR and GIN index
              |
       TSQUERY input
              |
              v
     @@ match evaluation
              |
              v
      Rank / highlight
~~~

A **token** is a text unit identified by the parser. A **lexeme** is the normalized form produced by dictionaries for indexing and search. In languages with stemming, inflected variants can map to the same lexeme. Under simpler configurations, a lexeme may closely match the lowercased token.

### 5.1. What Is an Inverted Index?

Instead of scanning every document's full text each time you search for "SQL", the system can maintain a structure roughly like:

~~~text
"sql"       → documents 1, 6, 7
"postgresql"→ documents 2, 4, 12
"search"    → documents 2, 5, 8, 11
"indexes"   → documents 1, 7, 8
~~~

This illustrates the logical idea of an **inverted index** for the lesson's dataset, not the exact internal on-disk format of GIN.

Looking up `"sql"` through an index can start directly with documents containing the lexeme `"sql"`. Still, filtering by status, tenant, ranking, and rechecks remains essential; do not assume GIN automatically outputs results sorted by relevance.

## 6. Creating a PostgreSQL Practice Dataset

We will create **12 articles** belonging to **two tenants**. The dataset includes English articles about SQL/PostgreSQL/MySQL, two Vietnamese articles, and one **unpublished** article. Watch closely how the standalone word **SQL** behaves differently from the **SQL** substring inside product names.

### 6.1. Table and tsvector Column

~~~sql
CREATE TEMP TABLE lab369_articles (
    article_id    INTEGER PRIMARY KEY,
    tenant_id     INTEGER NOT NULL,
    title         TEXT NOT NULL,
    body          TEXT,
    published     BOOLEAN NOT NULL DEFAULT FALSE,
    created_at    DATE NOT NULL,
    search_doc    TSVECTOR GENERATED ALWAYS AS (
        setweight(
            to_tsvector(
                'pg_catalog.simple'::REGCONFIG,
                COALESCE(title, '')
            ),
            'A'
        )
        ||
        setweight(
            to_tsvector(
                'pg_catalog.simple'::REGCONFIG,
                COALESCE(body, '')
            ),
            'B'
        )
    ) STORED
);
~~~

Explanation:

- **search_doc** is a **stored generated tsvector** column recomputed automatically whenever `title` or `body` changes.
- **to_tsvector** converts text into positioned lexemes.
- The **pg_catalog.simple** configuration uses a basic dictionary without English stemming.
- **setweight(...,'A')** assigns weight `A` to title terms; **'B'** assigns weight `B` to body terms.
- Here **||** concatenates **tsvector** values, not plain text strings.
- **COALESCE(body,'')** ensures a `NULL` body does not prevent generating the vector from `title`.
- The text search configuration is passed **explicitly** instead of relying on `default_text_search_config`, which can differ across environments.

Modern PostgreSQL versions support stored generated columns. Generated expressions must satisfy engine immutability rules; specifying an explicit `REGCONFIG` selects the appropriate immutable `to_tsvector(regconfig, text)` overload.

### 6.2. Populating Sample Data

~~~sql
INSERT INTO lab369_articles
    (article_id, tenant_id, title, body, published, created_at)
VALUES
    (1, 10,
     'SQL query optimization',
     'Indexes help SQL query performance',
     TRUE, DATE '2026-01-01'),
    (2, 10,
     'PostgreSQL full text search',
     'PostgreSQL uses tsvector and tsquery for search',
     TRUE, DATE '2026-01-02'),
    (3, 10,
     'LIKE pattern matching',
     'LIKE matches character patterns with percent and underscore',
     TRUE, DATE '2026-01-03'),
    (4, 10,
     'Java database access',
     'Java connects to PostgreSQL using JDBC',
     TRUE, DATE '2026-01-04'),
    (5, 10,
     'Search engine ranking',
     'Search ranking and relevance use document terms',
     TRUE, DATE '2026-01-05'),
    (6, 10,
     'Notebook for SQL',
     NULL,
     FALSE, DATE '2026-01-06'),
    (7, 20,
     'SQL indexes',
     'Btree and GIN indexes support different queries',
     TRUE, DATE '2026-02-01'),
    (8, 20,
     'MySQL text search',
     'MySQL offers FULLTEXT indexes and MATCH AGAINST',
     TRUE, DATE '2026-02-02'),
    (9, 20,
     'Coffee in Viet Nam',
     'Cà phê và cà phê sữa được nhiều người yêu thích',
     TRUE, DATE '2026-02-03'),
    (10, 20,
     'Phone review',
     'Điện thoại và tai nghe Bluetooth',
     TRUE, DATE '2026-02-04'),
    (11, 20,
     'Searchable documents',
     'Document search should respect tenant access',
     TRUE, DATE '2026-02-05'),
    (12, 20,
     'PostgreSQL JSONB basics',
     'JSONB indexing with GIN supports containment',
     TRUE, DATE '2026-02-06');
~~~

Verify counts:

~~~sql
SELECT
    COUNT(*) AS articles,
    COUNT(*) FILTER (WHERE published) AS published_articles,
    COUNT(*) FILTER (WHERE tenant_id = 10) AS tenant10_articles,
    COUNT(*) FILTER (WHERE tenant_id = 20) AS tenant20_articles
FROM lab369_articles;
~~~

| articles | published_articles | tenant10_articles | tenant20_articles |
| ---: | ---: | ---: | ---: |
| 12 | 11 | 6 | 6 |

**A `TEMP` table lives only for the current PostgreSQL session.** Do not open a new connection between sections if you want to keep using this same dataset.

## 7. Key Experiment: ILIKE '%sql%' vs. FTS 'sql'

### 7.1. LIKE Matches Substrings

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE title ILIKE '%sql%'
ORDER BY article_id;
~~~

Expected output:

| article_id | title | Why It Matched |
| ---: | --- | --- |
| 1 | SQL query optimization | Title contains standalone `SQL` |
| 2 | PostgreSQL full text search | `PostgreSQL` contains substring `sql` |
| 6 | Notebook for SQL | Title contains standalone `SQL` |
| 7 | SQL indexes | Title contains standalone `SQL` |
| 8 | MySQL text search | `MySQL` contains substring `sql` |
| 12 | PostgreSQL JSONB basics | `PostgreSQL` contains substring `sql` |

**Six rows**, including both PostgreSQL and MySQL titles, because `ILIKE` operates on raw characters.

### 7.2. Full-Text Search Matches Lexemes

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ plainto_tsquery('pg_catalog.simple', 'sql')
ORDER BY article_id;
~~~

Expected output:

| article_id | title |
| ---: | --- |
| 1 | SQL query optimization |
| 6 | Notebook for SQL |
| 7 | SQL indexes |

**Three rows.** The word `"SQL"` is a standalone lexeme in those documents. `"PostgreSQL"` typically tokenizes to the lexeme `"postgresql"` and `"MySQL"` to `"mysql"`, so they **do not automatically match** a query for the lexeme `"sql"`.

Notice article 6 is **unpublished** and article 7 belongs to **tenant 20**. Here we intentionally omitted filters to isolate matching semantics; in real applications, always combine permission and `published` filters as shown in later sections.

### 7.3. Two SQL Queries with Different Meanings

~~~text
ILIKE '%sql%'
    → finds character sequences "sql" anywhere inside title

search_doc @@ plainto_tsquery('simple','sql')
    → finds documents containing lexeme "sql" in title/body
~~~

**FTS is not "faster LIKE."** It is a different indexing and matching model with different semantics.

## 8. Understanding TSVECTOR in PostgreSQL

Inspect the text analysis output directly:

~~~sql
SELECT to_tsvector(
    'pg_catalog.simple',
    'SQL query optimization and PostgreSQL'
) AS lexemes;
~~~

The result is a **tsvector** holding normalized lexemes and positional data. Its printed text resembles:

~~~text
'and':4 'optimization':3 'postgresql':5 'query':2 'sql':1
~~~

Display order of lexemes inside a `tsvector` is not sentence word order; the **positions** beside each lexeme capture original placement for phrase operators. Exact display formatting can vary by version and configuration.

### 8.1. Why pg_catalog.simple?

The **simple** configuration typically:

- Lowercases supported tokens.
- Does not apply English stemming the way the **english** configuration does.
- Does not strip common English stop words the way **english** does.

This makes the `"sql"` vs. `LIKE` comparison clean, though **simple is not necessarily the best configuration for every language or domain**.

### 8.2. Inspecting Stored Vectors for Sample Articles

~~~sql
SELECT article_id, title, search_doc
FROM lab369_articles
WHERE article_id IN (1, 2, 6)
ORDER BY article_id;
~~~

Because `title` has weight `A` and `body` has weight `B`, PostgreSQL displays position/weight markers such as **:1A** or **:5B**. For article 6 whose `body` is `NULL`, `COALESCE` ensures the **vector still captures words from the title**.

### 8.3. A TSVECTOR Is Not a Verbatim Copy

You **cannot reliably reconstruct the original sentence**—punctuation, capitalization, or exact spacing—from normalized lexemes alone. Therefore, keep the original **title/body** columns for display and use `search_doc` for matching and ranking.

## 9. Understanding TSQUERY and the @@ Operator

A **tsquery** expresses search criteria as lexemes combined with logical operators. **@@** returns `TRUE` when a `tsvector` satisfies a `tsquery`:

~~~sql
SELECT
    to_tsvector('pg_catalog.simple', 'SQL query optimization')
    @@
    to_tsquery('pg_catalog.simple', 'sql & query')
    AS matched;
~~~

The result is **TRUE**.

### 9.1. Ways to Build a tsquery

| Function | Sample Input | Typical Behavior |
| --- | --- | --- |
| **to_tsquery** | `'sql & indexes'` | Parses explicit `tsquery` syntax with operators |
| **plainto_tsquery** | `'sql indexes'` | Converts plain text into lexemes joined by `AND` |
| **phraseto_tsquery** | `'full text search'` | Matches terms sequentially in phrase order/proximity |
| **websearch_to_tsquery** | `'"full text" OR mysql'` | Accepts user-friendly web-search syntax |

All of these functions depend on the chosen **text search configuration**. When querying vectors built with **simple**, the examples below also build `tsquery` values with **simple** so tokenization matches.

### 9.2. plainto_tsquery: Defaults to AND Across Words

~~~sql
SELECT plainto_tsquery(
    'pg_catalog.simple',
    'sql indexes'
) AS query_ast;
~~~

Under `simple`, the result is:

~~~text
'sql' & 'indexes'
~~~

That is **AND**, not matching documents with just any single word.

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ plainto_tsquery('pg_catalog.simple', 'sql indexes')
ORDER BY article_id;
~~~

The two matching rows are **article_id 1** and **7**, because both contain lexemes **sql** and **indexes**. Note that `simple` does not stem `"indexes"` to `"index"`.

## 10. to_tsquery Operators

### 10.1. AND: &

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ to_tsquery(
    'pg_catalog.simple',
    'postgresql & search'
)
ORDER BY article_id;
~~~

In the sample dataset, **article_id 2** matches because it contains both `"postgresql"` and `"search"`.

### 10.2. OR: |

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ to_tsquery(
    'pg_catalog.simple',
    'sql | mysql'
)
ORDER BY article_id;
~~~

Expected rows: **1, 6, 7, 8**—three articles with lexeme `"sql"` plus the MySQL article containing `"mysql"`.

### 10.3. NOT: !

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ to_tsquery(
    'pg_catalog.simple',
    'sql & !indexes'
)
ORDER BY article_id;
~~~

In the sample dataset, only **article_id 6** remains: its title has `SQL`, and it lacks `indexes`. Because it is unpublished, a user-facing query must also filter by `published`.

**Never rely on `NOT` alone as a security filter or as the primary predicate over huge tables.** Negated queries often have weaker index selectivity and different semantics than positive term matches; enforce permissions and tenant isolation via reliable predicates.

### 10.4. Phrase: The <-> Operator

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ to_tsquery(
    'pg_catalog.simple',
    'full <-> text'
)
ORDER BY article_id;
~~~

In this dataset, **article_id 2** contains the adjacent phrase `"full text"` in its title. The **<->** operator specifies adjacent lexeme positions.

### 10.5. Lexeme Prefix: :*

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ to_tsquery(
    'pg_catalog.simple',
    'postgre:*'
)
ORDER BY article_id;
~~~

Expected rows: **2, 4, 12**, because the lexeme `"postgresql"` starts with **postgre**.

**This is a lexeme prefix**, not an arbitrary mid-word wildcard like `LIKE '%gre%'`. The `:*` syntax does not turn FTS into an infix substring matcher inside tokens.

### 10.6. Operator Precedence

For compound conditions, always add parentheses where clarity matters:

~~~sql
SELECT to_tsquery(
    'pg_catalog.simple',
    '(sql | mysql) & indexes'
);
~~~

Its meaning differs from:

~~~sql
SELECT to_tsquery(
    'pg_catalog.simple',
    'sql | (mysql & indexes)'
);
~~~

Parentheses make search intent explicit rather than forcing readers to memorize parser precedence rules.

## 11. phraseto_tsquery and websearch_to_tsquery

### 11.1. Searching a Phrase Entered as Text

~~~sql
SELECT
    phraseto_tsquery('pg_catalog.simple', 'full text search')
        AS phrase_query;
~~~

With `simple` and this input, the query requires those lexemes sequentially in adjacent order. Run:

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ phraseto_tsquery(
    'pg_catalog.simple',
    'full text search'
)
ORDER BY article_id;
~~~

Article **2** has the title `"PostgreSQL full text search"`, so it matches.

**Note:** under configurations that strip stop words, lexeme distances in phrase queries may skip stripped positions rather than strictly requiring +1 increments; do not guess how the parser behaves when using `english` or custom dictionaries without testing.

### 11.2. Web-Style Search Syntax

~~~sql
SELECT websearch_to_tsquery(
    'pg_catalog.simple',
    '"full text" OR mysql -jdbc'
) AS web_query;
~~~

In PostgreSQL, `websearch_to_tsquery` accepts user-friendly search input:

- Plain keywords are normally joined with **AND**.
- Quoted text specifies a phrase match.
- Uppercase **OR** expresses logical disjunction.
- A leading minus sign negates a term.

This function is far safer for raw user search input than **to_tsquery**, which expects strict `tsquery` operators (`&`, `|`, `!`) and raises syntax errors on malformed input.

### 11.3. Do Not Assume websearch Performs Natural-Language Understanding

`websearch_to_tsquery` does not automatically infer that:

~~~text
"cơ sở dữ liệu" ≈ "database" ≈ "DBMS"
~~~

It compiles a lexeme query under the active text search configuration—not semantic embeddings or question answering. Synonyms, cross-lingual retrieval, and semantic search require explicit synonym dictionaries, query expansion, or dedicated search/vector tooling.

## 12. English Stemming and Stop Words

Search behavior depends heavily on the language configuration.

~~~sql
SELECT
    to_tsvector(
        'pg_catalog.simple',
        'the running indexes'
    ) AS simple_vector,
    to_tsvector(
        'pg_catalog.english',
        'the running indexes'
    ) AS english_vector;
~~~

With **simple**, tokens are lowercased without English stemming. With **english**, stop words such as `"the"` are discarded and `"running"` / `"indexes"` are stemmed according to the English dictionary.

### 12.1. Why Both Sides Should Use the Same Configuration

If `search_doc` is indexed using **simple**, while queries parse user input using **english**, querying `"indexes"` can stem to a lexeme that does not match `"indexes"` stored in the vector. A document clearly containing the word will **fail to match**.

~~~sql
-- Query configuration matches the configuration used when building the vector.
SELECT article_id
FROM lab369_articles
WHERE search_doc @@ plainto_tsquery(
    'pg_catalog.simple',
    'indexes'
);
~~~

**Rule:** always use matching text search configurations at index time and query time unless you explicitly design a multi-configuration architecture.

### 12.2. Stop Words Can Yield an Empty Query

If a user enters only words stripped by the dictionary, the normalized `tsquery` contains zero search nodes. PostgreSQL lets you check this with **numnode(tsquery)**:

~~~sql
SELECT
    plainto_tsquery('pg_catalog.english', 'the and')
        AS query_value,
    numnode(
        plainto_tsquery('pg_catalog.english', 'the and')
    ) AS query_nodes;
~~~

With the default `english` configuration, stop-word-only input produces an empty `tsquery` with 0 nodes. Your application should decide whether to return **no results**, prompt "please enter more specific keywords", or apply a fallback—**never accidentally return every document** on an empty query.

## 13. Creating a GIN Index for Full-Text Search

This step is critical as document counts grow:

~~~sql
CREATE INDEX lab369_search_doc_gin
ON lab369_articles
USING GIN (search_doc);

ANALYZE lab369_articles;
~~~

**GIN (Generalized Inverted Index)** is the standard index choice for `tsvector` columns in PostgreSQL. It allows looking up lexemes directly without sequentially scanning and re-tokenizing every document on every query.

### 13.1. GIN Does Not Replace Ranking

GIN accelerates **finding matching candidate rows**. If you run:

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ plainto_tsquery('pg_catalog.simple', 'search');
~~~

candidates can be retrieved via the index. However, **GIN does not order rows by relevance on its own**; ranking requires an expression such as `ts_rank` or `ts_rank_cd` combined with `ORDER BY`.

### 13.2. GIN Has Write Overhead

On `INSERT`, `UPDATE`, and `DELETE`, PostgreSQL must maintain both the generated column and its GIN index entries. In write-heavy workloads, evaluate the trade-offs across:

- Added insert/update latency.
- Index storage size.
- `VACUUM` and index maintenance load.
- Search query rate and freshness requirements.
- Length of indexed text fields.

**An index is never free.** It trades write cost and storage space for faster read queries.

### 13.3. Why Might EXPLAIN Still Show Seq Scan?

With **12 rows** in our practice table, PostgreSQL will gladly choose **Seq Scan** over an Index Scan or Bitmap Index Scan because scanning a tiny table sequentially is cheaper than traversing an index.

Never conclude that GIN is "broken" just because `EXPLAIN` skips the index on a tiny test table.

## 14. Ranking: Which Document Is More Relevant?

The **@@** operator only yields a boolean match. When multiple documents match, sort them by a **relevance score**.

PostgreSQL provides **ts_rank** and **ts_rank_cd**:

~~~sql
WITH q AS (
    SELECT plainto_tsquery(
        'pg_catalog.simple',
        'search'
    ) AS tsq
)
SELECT
    a.article_id,
    a.title,
    ts_rank_cd(a.search_doc, q.tsq) AS relevance
FROM lab369_articles AS a
CROSS JOIN q
WHERE a.search_doc @@ q.tsq
ORDER BY
    relevance DESC,
    a.article_id;
~~~

For `"search"`, several articles contain that lexeme in their title or body. Articles where it appears in **weight-A title** versus weight-B body receive different scores. **Do not hardcode exact relative rankings** as universal mathematical invariants without pinning the rank function, weight array, configuration, and dataset.

### 14.1. How Does ts_rank Differ from ts_rank_cd?

The two functions implement different scoring heuristics. **ts_rank_cd** computes *cover density* ranking, accounting for term proximity and span where multiple terms appear close together. **ts_rank** scores frequency and weights using its own formula.

Neither function magically measures human semantic relevance out of the box. Ranking is heuristic—always validate it against real user queries.

### 14.2. Weights A/B/C/D

Our `search_doc` column was built using:

~~~sql
setweight(to_tsvector(...title...), 'A')
||
setweight(to_tsvector(...body...), 'B')
~~~

Labels `A` and `B` tag lexemes inside the vector; their numeric impact depends on the **weights array** used at ranking time. PostgreSQL accepts an explicit weights array ordered **D, C, B, A**:

~~~sql
WITH q AS (
    SELECT plainto_tsquery(
        'pg_catalog.simple',
        'search'
    ) AS tsq
)
SELECT
    a.article_id,
    a.title,
    ts_rank_cd(
        ARRAY[0.05, 0.10, 0.30, 1.00]::REAL[],
        a.search_doc,
        q.tsq
    ) AS relevance
FROM lab369_articles AS a
CROSS JOIN q
WHERE a.search_doc @@ q.tsq
ORDER BY relevance DESC, a.article_id;
~~~

Here **A** outweighs **B**. You do not need `C` or `D` in your vectors to pass the four-element array, and knowing the **D, C, B, A** order prevents accidentally reversing weights and ranking body matches above title matches.

### 14.3. Rank Scores Are Not Probabilities

Relevance scores are not normalized 0-to-1 probabilities and cannot be compared directly across different query types, ranking functions, or configurations. Never interpret **`score = 0.8`** as "80% relevant" without explicit domain calibration.

## 15. Highlighting Snippets with ts_headline

Users often expect search snippets with matched terms highlighted.

~~~sql
WITH q AS (
    SELECT plainto_tsquery(
        'pg_catalog.simple',
        'search'
    ) AS tsq
)
SELECT
    a.article_id,
    a.title,
    ts_headline(
        'pg_catalog.simple',
        COALESCE(a.body, ''),
        q.tsq,
        'StartSel=[[, StopSel=]], MaxWords=15, MinWords=3'
    ) AS snippet
FROM lab369_articles AS a
CROSS JOIN q
WHERE a.search_doc @@ q.tsq
ORDER BY a.article_id;
~~~

Here **StartSel=[[** and **StopSel=]]** act as plain markers so matched terms are easy to spot. In web UIs, you may render `<mark>` tags, provided you pair them with proper **HTML escaping** so untrusted document text never becomes an XSS vulnerability.

### 15.1. Highlighting Does Not Control Filtering

The **@@** predicate decides whether a document matches; **ts_headline** only formats preview text. An article that matches via a lexeme in its **title** when `body` lacks that term can return a body snippet with no markers highlighted.

### 15.2. Snippets Are Not Source Text

Highlighting truncates text, inserts markers, and extracts fragments. Never overwrite source `title` or `body` columns with highlighted snippet output.

## 16. Filtering by Tenant and Published Status

In production systems, **search must never bypass authorization**.

In our sample dataset:

- Tenant 10 owns articles **1–6**.
- Tenant 20 owns articles **7–12**.
- Article **6** is unpublished.

Searching for **sql** for tenant 10:

~~~sql
WITH q AS (
    SELECT plainto_tsquery(
        'pg_catalog.simple',
        'sql'
    ) AS tsq
)
SELECT
    a.article_id,
    a.title
FROM lab369_articles AS a
CROSS JOIN q
WHERE a.tenant_id = 10
  AND a.published IS TRUE
  AND a.search_doc @@ q.tsq
ORDER BY a.article_id;
~~~

Only **article_id 1** is returned:

- Article 1: contains `sql`, published, belongs to tenant 10.
- Article 6: contains `sql`, **unpublished**.
- Article 7: contains `sql`, published, belongs to **tenant 20**.

### 16.1. Why You Cannot Trust a Client-Supplied tenant_id Alone

If a user can submit **tenant_id = 20** without server-side authorization checks, that `WHERE` clause ceases to be a real security boundary.

Obtain the user's tenant from **verified authentication context** on the server, or enforce **Row-Level Security (RLS)** and database permissions appropriately. Do not grant broad direct `SELECT` access on multi-tenant tables without access controls.

### 16.2. Ranking and Counts Must Not Leak Restricted Documents

Scores, total hit counts, autocomplete suggestions, and snippets must be computed strictly over the **authorized document set**. Displaying `"5 matching articles"` computed across other tenants leaks metadata even if only authorized rows are shown.

### 16.3. Indexes Do Not Enforce Permissions

GIN speeds up term lookups; it **does not authenticate users, isolate tenants, or check `published` flags**. Access predicates remain mandatory in every query or database policy.

## 17. Using Safe Parameters in Full-Text Search

Never interpolate raw user input into SQL text:

~~~text
sql = "SELECT ... WHERE search_doc @@ to_tsquery('simple','"
      + userInput + "')"
~~~

That invites SQL injection, quoting bugs, and `tsquery` parser failures.

A safer PostgreSQL prepared statement:

~~~sql
PREPARE lab369_search (TEXT, INTEGER) AS
WITH q AS (
    SELECT websearch_to_tsquery(
        'pg_catalog.simple',
        $1
    ) AS tsq
)
SELECT
    a.article_id,
    a.title,
    ts_rank_cd(a.search_doc, q.tsq) AS relevance
FROM lab369_articles AS a
CROSS JOIN q
WHERE a.tenant_id = $2
  AND a.published IS TRUE
  AND numnode(q.tsq) > 0
  AND a.search_doc @@ q.tsq
ORDER BY relevance DESC, a.article_id
LIMIT 20;

EXECUTE lab369_search('sql', 10);

DEALLOCATE lab369_search;
~~~

- **$1** is the caller-bound search text.
- **$2** is a server-verified `tenant_id` in real applications.
- **websearch_to_tsquery** parses user input using web-search syntax without requiring `&` and `|`.
- **numnode(q.tsq) > 0** prevents empty/stop-word queries from behaving unexpectedly.
- **ORDER BY relevance DESC, article_id** breaks ties deterministically.
- **LIMIT 20** caps result page size.

### 17.1. In JDBC

In Java, SQL uses **PreparedStatement** `?` placeholders paired with `setString` and `setInt`—never fake binding by escaping strings manually.

Illustrative skeleton:

~~~java
String sql = """
    WITH q AS (
      SELECT websearch_to_tsquery('pg_catalog.simple', ?) AS tsq
    )
    SELECT a.article_id, a.title,
           ts_rank_cd(a.search_doc, q.tsq) AS score
    FROM lab369_articles AS a
    CROSS JOIN q
    WHERE a.tenant_id = ?
      AND a.published IS TRUE
      AND numnode(q.tsq) > 0
      AND a.search_doc @@ q.tsq
    ORDER BY score DESC, a.article_id
    LIMIT 20
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, searchText);
    ps.setInt(2, authorizedTenantId);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("article_id"));
        }
    }
}
~~~

This snippet assumes `connection`, `searchText`, and `authorizedTenantId` exist, Java supports text blocks, and JDBC imports are present. It illustrates usage rather than forming a standalone runnable program.

## 18. Vietnamese Full-Text Search: Special Considerations

Vietnamese presents a key linguistic challenge: **a single semantic word often consists of multiple space-separated syllables**.

Examples:

~~~text
điện thoại
cơ sở dữ liệu
trí tuệ nhân tạo
máy học
~~~

If a default tokenizer splits on whitespace and punctuation, `"điện thoại"` becomes separate lexemes **điện** and **thoại** rather than a single compound-word concept meaning "telephone."

### 18.1. Testing simple with Vietnamese Text

~~~sql
SELECT
    to_tsvector(
        'pg_catalog.simple',
        'Điện thoại và tai nghe Bluetooth'
    ) AS vi_vector;
~~~

PostgreSQL produces individual syllable lexemes per its parser/dictionary, because **simple is not a dedicated Vietnamese word segmenter or lemmatizer**.

Consequently:

- Searching `"điện thoại"` with `AND` can match documents containing **điện** and **thoại** far apart in unrelated sentences.
- Using **phraseto_tsquery** enforces adjacent token order, yet still does not recognize all Vietnamese compound terms natively.
- Searching `"máy tính"` vs. `"máy ảnh"` with loose `AND` can yield false positives whenever individual syllables appear in other compounds.

### 18.2. Vietnamese Diacritics

These two strings:

~~~text
cà phê
ca phe
~~~

will not automatically match each other under every configuration. PostgreSQL **simple** does not automatically provide accent-insensitive Vietnamese search. Collation, normalization, and dictionaries—not merely having a GIN index—govern this behavior.

### 18.3. The unaccent Extension

PostgreSQL includes an **unaccent** extension usable inside a text-search dictionary pipeline or normalization step:

~~~sql
-- Optional; requires extension installation privileges on the database.
CREATE EXTENSION IF NOT EXISTS unaccent;

SELECT unaccent('Cà phê sữa') AS folded_text;
~~~

This typically yields **`Ca phe sua`** per the extension's mapping. Keep these distinctions clear:

- **unaccent(text)** is a text transformation step; by itself it does not turn arbitrary queries into full-text search.
- If the indexed vector uses **accented** configuration while the query folds to **unaccented** text, matches fail; **both index and query must share the exact same normalization pipeline**.
- Calling **unaccent** directly inside a **stored generated** column expression is not allowed out of the box because of extension volatility and mutable dictionary rules; do not blindly wrap it in an `IMMUTABLE` function just to bypass checks if dictionary rules can change.
- Installing extensions or altering text search configurations requires database privileges and change management, not ad-hoc user permissions.

### 18.4. Designing a Production-Grade Vietnamese Search Pipeline

Production requirements often call for:

1. Consistent Unicode normalization.
2. Explicit policy on **accented vs. accent-folded search**, or indexing both forms.
3. Dedicated Vietnamese tokenization / word segmentation.
4. Domain synonym and terminology dictionaries.
5. Keeping the search index updated as content changes.
6. Testing against real user queries (`"điện thoại"`, `"dien thoai"`, `"tai nghe"`, typos, abbreviations).
7. Measuring precision, recall, and latency rather than merely counting rows returned.

**Never claim built-in PostgreSQL FTS understands Vietnamese at parity with specialized search engines.** Design text analysis specifically for your target language and domain.

## 19. Full-Text Search Is Not Fuzzy Search

FTS normalizes lexemes, yet if a user types:

~~~text
PostgreSQ
postgress
mysssql
~~~

FTS will not automatically correct typos. A **prefix query** like `postgre:*` handles truncated endings, not mid-word typos or transposed characters.

PostgreSQL offers **pg_trgm** as a complement, providing **trigrams** (3-character sequences) and similarity operators.

### 19.1. Installing pg_trgm (If Permitted)

~~~sql
-- Optional in a learning database; may require appropriate privileges.
CREATE EXTENSION IF NOT EXISTS pg_trgm;
~~~

### 19.2. Trigrams Accelerate ILIKE '%...%'

~~~sql
CREATE INDEX lab369_title_trgm_gin
ON lab369_articles
USING GIN (title gin_trgm_ops);
~~~

With an appropriate trigram index, PostgreSQL can accelerate **leading-wildcard `LIKE`/`ILIKE` queries** that standard B-tree indexes struggle to serve:

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE title ILIKE '%sql%'
ORDER BY article_id;
~~~

Actual speedups depend on the pattern, extractable trigrams, table size, and planner statistics. Very short patterns lacking 3-character trigrams gain little benefit.

### 19.3. Similarity / Fuzzy Matching

~~~sql
SELECT
    article_id,
    title,
    similarity(title, 'PostgreSQ') AS score
FROM lab369_articles
ORDER BY score DESC, article_id
LIMIT 5;
~~~

**similarity** measures trigram character overlap, distinct from FTS `ts_rank_cd`. Thresholds must be tuned against real data.

`pg_trgm` also provides a similarity operator spelled **%**—do not confuse it with the **LIKE `%` wildcard**: identical symbol, **completely different context and meaning**.

## 20. Three Frequently Confused Search Needs

| Requirement | Suggested Mechanism | Reason |
| --- | --- | --- |
| SKU starts with `'AB'` | `LIKE 'AB%'` | Clear **character** prefix |
| Column contains literal `'%20'` | `LIKE` with `ESCAPE` or string function | Requires **literal substring** match |
| Articles containing the word `"SQL"` | FTS with lexeme `sql` | Word/token boundary needed |
| Articles with both `"SQL"` and `"indexes"` | FTS `AND` | Multi-lexeme query |
| Articles with phrase `"full text"` in order | FTS phrase | Positional adjacency across lexemes |
| Ranked search results | FTS + `ts_rank` | Term and weight scoring |
| Mid-word substring in product name | `ILIKE '%...%'` + `pg_trgm` | Arbitrary character substring |
| Typo tolerance (off by a few letters) | `pg_trgm` / fuzzy search | Character similarity |
| Semantically related docs without shared words | Complementary semantic/vector search | Lexeme matching cannot bridge synonyms alone |

**No single search mechanism fits every column.** Real applications often combine FTS, prefix lookups, and trigrams per field type.

## 21. How B-tree, FTS GIN, and Trigram GIN Differ

### 21.1. LIKE 'prefix%'

The query:

~~~sql
SELECT article_id, title
FROM lab369_articles
WHERE title LIKE 'SQL%';
~~~

performs a character-prefix search. A B-tree index on `title` can assist depending on collation and operator class. PostgreSQL provides **text_pattern_ops** for pattern matching under locale collations:

~~~sql
CREATE INDEX lab369_title_prefix_btree
ON lab369_articles (title text_pattern_ops);
~~~

**Do not assume this B-tree automatically accelerates `ILIKE '%sql%'`.** A leading wildcard removes the fixed prefix needed for a B-tree range scan, and case-insensitive matching introduces additional operator/collation constraints.

### 21.2. FTS with @@

~~~sql
CREATE INDEX lab369_search_doc_gin
ON lab369_articles
USING GIN (search_doc);
~~~

A GIN index on `tsvector` accelerates **search_doc @@ tsquery** predicates. It does not accelerate `LIKE` on `title` because the column type, index representation, and operators differ.

### 21.3. ILIKE '%substring%' with Trigrams

~~~sql
-- Requires pg_trgm extension to be installed.
CREATE INDEX lab369_title_trgm_gin
ON lab369_articles
USING GIN (title gin_trgm_ops);
~~~

This is a separate index supporting many `LIKE`/`ILIKE` patterns and trigram similarity queries. Both use **GIN**, yet their **operator classes and supported query operators differ**.

### 21.4. Index Selection Matrix

| Primary Query Pattern | Candidate Index | Limitation |
| --- | --- | --- |
| `title = 'SQL indexes'` | B-tree on `title` | Exact equality only |
| `title LIKE 'SQL%'` | B-tree / `text_pattern_ops` per collation | Prefix-only under matching operators |
| `title ILIKE '%sql%'` | GIN/GiST trigram | Very short patterns perform poorly |
| `search_doc @@ tsquery` | GIN on `tsvector` | Does not handle typos or mid-token substrings |
| `ORDER BY created_at` newest | B-tree on `created_at` where suitable | Does not replace an FTS index |
| Tenant/published filter + FTS | Combined index and query strategy | Planner chooses based on statistics and selectivity |

## 22. EXPLAIN: Measure Instead of Guessing

In PostgreSQL:

~~~sql
EXPLAIN
SELECT article_id, title
FROM lab369_articles
WHERE search_doc @@ plainto_tsquery(
    'pg_catalog.simple',
    'sql'
);
~~~

Plans may show:

- **Seq Scan** on small tables.
- **Bitmap Index Scan** on GIN paired with **Bitmap Heap Scan** when table size and selectivity justify index use.
- Additional filter, aggregate, or sort nodes as required by the query.

To inspect runtime metrics:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT article_id, title
FROM lab369_articles
WHERE published IS TRUE
  AND search_doc @@ plainto_tsquery(
      'pg_catalog.simple',
      'sql'
  );
~~~

**`EXPLAIN ANALYZE` actually executes the query.** Running `ANALYZE` on `INSERT`/`UPDATE`/`DELETE` modifies data unless wrapped in a `ROLLBACK`; never run it casually on production writes.

### 22.1. Do Not Benchmark Speed on a 12-Row Table

To compare `LIKE` vs. FTS performance meaningfully:

1. Use representative production-scale data, not 12 rows.
2. Compare **semantically comparable** queries; `LIKE '%sql%'` and FTS `'sql'` return different result sets, so comparing them directly is not apples-to-apples.
3. Keep tenant and `published` filters identical.
4. Inspect runtime, shared buffer reads, index usage, and rows filtered.
5. Account for index write/maintenance overhead.
6. Test common terms, rare terms, short/long queries, and stop-word-heavy queries.

**A single timing number on tiny data never proves one mechanism is universally faster.**

## 23. Does Updating an Article Update search_doc Immediately?

Here **search_doc is a stored generated column**. Whenever `title` or `body` updates, PostgreSQL recomputes `search_doc` for the modified row.

Hands-on test inside a rolled-back transaction:

~~~sql
BEGIN;

UPDATE lab369_articles
SET body = COALESCE(body, '') || ' SQL'
WHERE article_id = 4;

SELECT
    article_id,
    title,
    search_doc @@ plainto_tsquery(
        'pg_catalog.simple',
        'sql'
    ) AS now_matches_sql
FROM lab369_articles
WHERE article_id = 4;

ROLLBACK;
~~~

Initially article 4 contained `"PostgreSQL"` but **not the standalone lexeme `sql`**. After appending `" SQL"`, **`now_matches_sql = TRUE`** within the transaction. `ROLLBACK` restores the original body and vector.

### 23.1. Ways to Maintain Search Vectors

PostgreSQL supports:

- **Generated stored `tsvector` column:** derived from the same row, maintained automatically on write.
- **Expression index** directly over `to_tsvector` with an explicit configuration.
- **Trigger- or application-maintained `tsvector` column:** flexible for complex pipelines, though synchronization must be verified.
- **Dedicated materialized/search table:** useful for complex schemas, requiring explicit refresh/sync strategies and accepting possible staleness.

**Do not assume every FTS engine syncs updates immediately like PostgreSQL generated columns.** MySQL, SQL Server, SQLite FTS5 external-content tables, and Oracle Text each have distinct indexing and synchronization models.

## 24. Ranking, Pagination, and Deterministic Ordering

Search queries often return many rows. Example pattern:

~~~sql
WITH q AS (
    SELECT websearch_to_tsquery(
        'pg_catalog.simple',
        'search'
    ) AS tsq
)
SELECT
    a.article_id,
    a.title,
    ts_rank_cd(a.search_doc, q.tsq) AS score
FROM lab369_articles AS a
CROSS JOIN q
WHERE a.published IS TRUE
  AND a.tenant_id = 20
  AND a.search_doc @@ q.tsq
ORDER BY score DESC, a.article_id
LIMIT 10 OFFSET 0;
~~~

**`ORDER BY score DESC, article_id`** breaks ties deterministically whenever two articles share identical scores instead of leaving tie ordering undefined.

### 24.1. Limitations of LIMIT/OFFSET

Large `OFFSET` values force the database to scan and discard many rows. In real applications, consider:

- Capping maximum page depth.
- Using keyset/cursor pagination on **(score, article_id)** where practical.
- Keeping query parameters consistent and analyzing edge cases when content or scores change between pages.
- Defining stable tie-breaking criteria when consistent pagination snapshots matter.

Rank scores can shift when titles or bodies are edited; rank-based cursors must account for this per product requirements.

### 24.2. Combining Freshness and Relevance

Some apps prefer newer content without ignoring relevance. You can incorporate age into a composite score or sort via **`ORDER BY relevance DESC, created_at DESC`**, though the two behave differently:

- Sorting by relevance first uses `created_at` only as a tie-breaker.
- Blending relevance and freshness changes which documents outrank others overall.

Never add recency boost factors without testing: an overly strong boost can push recent irrelevant articles ahead of genuinely relevant matches.

## 25. Evaluating Search Quality

Do not stop at checking that SQL runs without syntax errors. Evaluate **result correctness and usability**.

### 25.1. Checklist for Every Test Query

1. Did the user want **substring**, **whole term**, **phrase**, or **fuzzy** matching?
2. Should case, Vietnamese diacritics, or plurals be normalized?
3. Does your test suite include both true positives and tricky near-misses?
4. Are unpublished articles and other tenants excluded?
5. Does relevance ranking reflect title vs. body weights sensibly?
6. How are empty or stop-word-only queries handled?
7. How are special inputs like **%**, **_**, quotes, **&**, **|**, and `-` handled?
8. Are excessively long queries bounded against resource exhaustion?

### 25.2. Precision and Recall

Two classic Information Retrieval metrics:

\[
\text{precision}
=\frac{\text{relevant results returned}}
{\text{total results returned}}
\]

\[
\text{recall}
=\frac{\text{relevant results found}}
{\text{total truly relevant documents}}
\]

Example with `"SQL"`:

- **`ILIKE '%sql%'`** returns PostgreSQL and MySQL articles as well; if the user wanted articles specifically about the **SQL language as a term**, those extras are false positives (lowering precision).
- **FTS `'sql'`** returns fewer lexeme matches; yet if the user also expected articles on SQL-based DBMS engines, omitting them creates **false negatives** under that broader intent (lowering recall).

**Search quality depends on the user's definition of "relevant,"** not simply whether a SQL function returns more or fewer rows.

## 26. MySQL: FULLTEXT Indexes and MATCH ... AGAINST

MySQL 8.0 supports **FULLTEXT indexes** on compatible storage engines, most commonly InnoDB.

Assuming a MySQL table **articles(article_id, title, body)**:

~~~sql
CREATE FULLTEXT INDEX ft_articles_title_body
ON articles(title, body);
~~~

Searching in natural language mode:

~~~sql
SELECT
    article_id,
    title,
    MATCH(title, body)
        AGAINST ('sql indexes' IN NATURAL LANGUAGE MODE)
        AS relevance
FROM articles
WHERE MATCH(title, body)
      AGAINST ('sql indexes' IN NATURAL LANGUAGE MODE)
ORDER BY relevance DESC;
~~~

### 26.1. Boolean Mode

MySQL provides its own boolean FTS syntax:

~~~sql
SELECT article_id, title
FROM articles
WHERE MATCH(title, body)
      AGAINST ('+sql +indexes' IN BOOLEAN MODE);
~~~

The two **+** prefixes require both terms under MySQL Boolean mode semantics. Never paste PostgreSQL `to_tsquery` syntax like `'sql & indexes'` straight into MySQL.

### 26.2. Token Size, Stopwords, and Parsers

MySQL `FULLTEXT` behavior depends on:

- Stopword lists.
- Minimum/maximum token length settings (such as InnoDB configuration variables).
- Collations and parsers.
- Engine version and index build state.
- Search mode (`NATURAL LANGUAGE` vs. `BOOLEAN`).

Short tokens may not be indexed at all under default thresholds, and stopword handling can surprise queries. **Never guarantee identical result sets to PostgreSQL**, because tokenizers and matching semantics differ.

### 26.3. Vietnamese in MySQL

MySQL provides ngram/parser options in supported contexts, but accuracy must be configured and tested against real Vietnamese text. Do not assume MySQL `FULLTEXT` automatically segments Vietnamese compound words or folds diacritics accurately.

## 27. SQL Server: Full-Text Search

SQL Server offers **Full-Text Search** backed by full-text catalogs/indexes and language-specific word breakers/tokenizers.

The following is an **illustrative implementation pattern**, assuming:

- The Full-Text Search feature is installed and enabled.
- Table **dbo.Articles(ArticleId, Title, Body)** exists.
- A suitable unique key index **PK_Articles** exists on `ArticleId`.
- The caller has necessary permissions.

~~~sql
CREATE FULLTEXT CATALOG ArticleCatalog AS DEFAULT;

CREATE FULLTEXT INDEX ON dbo.Articles (
    Title LANGUAGE 1033,
    Body LANGUAGE 1033
)
KEY INDEX PK_Articles;
~~~

**LANGUAGE 1033** specifies English for this example. Do not leave code 1033 in place expecting Vietnamese word breaking; language support depends on installed components and SQL Server version.

### 27.1. CONTAINS and FREETEXT

~~~sql
SELECT ArticleId, Title
FROM dbo.Articles
WHERE CONTAINS(
    (Title, Body),
    '"sql" AND "indexes"'
);
~~~

SQL Server provides **CONTAINS** with its own search predicate grammar and **FREETEXT** for natural-language matching. Never confuse SQL Server's **FREETEXT** predicate with PostgreSQL's plain `TEXT` column type.

### 27.2. CONTAINSTABLE Returning RANK

~~~sql
SELECT
    a.ArticleId,
    a.Title,
    k.[RANK] AS relevance
FROM CONTAINSTABLE(
    dbo.Articles,
    (Title, Body),
    '"sql" AND "indexes"'
) AS k
JOIN dbo.Articles AS a
    ON a.ArticleId = k.[KEY]
ORDER BY k.[RANK] DESC, a.ArticleId;
~~~

**RANK** in `CONTAINSTABLE` follows SQL Server's internal scoring scale; you cannot compare its numeric values directly against PostgreSQL `ts_rank_cd`.

### 27.3. Index Population Lifecycle

SQL Server Full-Text Search manages **index population**. When data changes, understand change tracking mode, population schedules, and indexing lag in your environment rather than assuming behavior identical to PostgreSQL stored generated `tsvector` + GIN.

## 28. SQLite FTS5: Dedicated Virtual Tables

SQLite provides the **FTS5** extension in builds compiled with FTS5 enabled. Unlike plain `LIKE` on regular columns, FTS5 uses a **virtual table**:

~~~sql
CREATE VIRTUAL TABLE articles_fts
USING fts5(
    title,
    body,
    tokenize = 'unicode61'
);
~~~

Inserting sample data into FTS5:

~~~sql
INSERT INTO articles_fts(rowid, title, body)
VALUES
    (1, 'SQL query optimization',
     'Indexes help SQL query performance'),
    (2, 'PostgreSQL full text search',
     'PostgreSQL uses text search'),
    (3, 'MySQL text search',
     'MySQL offers FULLTEXT indexes');
~~~

Querying:

~~~sql
SELECT rowid, title
FROM articles_fts
WHERE articles_fts MATCH 'sql AND indexes';
~~~

Under this sample data and tokenizer, row 1 matches both tokens `"sql"` and `"indexes"`.

### 28.1. Ranking in FTS5

~~~sql
SELECT
    rowid,
    title,
    bm25(articles_fts) AS score
FROM articles_fts
WHERE articles_fts MATCH 'search'
ORDER BY score ASC, rowid;
~~~

**Watch the sort direction:** in FTS5, **lower (more negative) `bm25` values represent better relevance** per FTS5's scoring convention, so queries typically sort **`ASC`**. Pasting `ORDER BY score DESC` from PostgreSQL will invert SQLite's ranking!

### 28.2. Tokenizers and Vietnamese

The **unicode61** tokenizer handles Unicode characters broadly and supports diacritic-handling options in supported configurations, yet it is still not a dedicated Vietnamese word segmenter or semantic analyzer. Always verify with real Vietnamese text and your exact tokenizer configuration.

### 28.3. Synchronizing Regular Tables with FTS5

A standalone FTS5 virtual table does not automatically track `UPDATE`s on another base table unless synchronized explicitly. SQLite FTS5 supports **external-content/contentless** tables alongside triggers or application sync logic, which must be wired carefully.

**Creating an FTS5 table and forgetting to keep it synchronized is a classic bug.**

## 29. Oracle Text: CONTAINS and CONTEXT Indexes

Oracle Database includes **Oracle Text** for full-text search.

Assuming table **articles(article_id, body)** and required privileges:

~~~sql
CREATE INDEX article_body_ctx
ON articles(body)
INDEXTYPE IS CTXSYS.CONTEXT;
~~~

Querying:

~~~sql
SELECT
    article_id,
    SCORE(1) AS relevance
FROM articles
WHERE CONTAINS(body, 'sql AND indexes', 1) > 0
ORDER BY SCORE(1) DESC, article_id;
~~~

Key pieces:

- **CTXSYS.CONTEXT** specifies the Oracle Text index type.
- **CONTAINS** evaluates Oracle Text's own query grammar.
- **SCORE(1)** retrieves the relevance score linked to label `1` in `CONTAINS`.

### 29.1. Index Synchronization

Oracle Text `CONTEXT` indexes have dedicated **synchronization and maintenance** workflows. Depending on sync settings, newly inserted or updated text may not appear immediately in search results until synchronized. Plan sync, optimization, and operations explicitly.

### 29.2. Do Not Infer Syntax from PostgreSQL

Oracle does not use PostgreSQL's `to_tsvector @@ to_tsquery`. Likewise, `'sql AND indexes'` inside Oracle Text is interpreted by Oracle Text's parser—do not blindly copy operators from PostgreSQL, MySQL, or SQL Server.

## 30. Quick Cross-Dialect Comparison

| Aspect | PostgreSQL | MySQL | SQL Server | SQLite FTS5 | Oracle Text |
| --- | --- | --- | --- | --- | --- |
| Character matching | `LIKE`/`ILIKE` | `LIKE` + collation | `LIKE` + collation | `LIKE`/`GLOB` per context | `LIKE` |
| Native full text | `TSVECTOR`/`TSQUERY` | `FULLTEXT` index | Full-Text index/catalog | FTS5 virtual table | Oracle Text index |
| Search predicate | `@@` | `MATCH ... AGAINST` | `CONTAINS`/`FREETEXT` | `MATCH` | `CONTAINS` |
| Multi-term logic | `tsquery` `&` / `\|` | Boolean mode `+`/`-` | `CONTAINS` grammar | FTS5 query syntax | Oracle Text query grammar |
| Phrase search | `<->` / `phraseto_tsquery` | Boolean phrase / supported syntax | Quoted phrase in `CONTAINS` | Quoted phrase | Oracle Text phrase syntax |
| Ranking | `ts_rank`/`ts_rank_cd` | Relevance from `MATCH` | `RANK` from `CONTAINSTABLE` | `bm25` | `SCORE` |
| Indexing | GIN on `tsvector` | `FULLTEXT` | `CREATE FULLTEXT INDEX` | FTS5 virtual table | `CTXSYS.CONTEXT` |
| Dictionary/language | Regconfig, dictionaries | Parser/stopwords/token size | Word breaker/language | Tokenizer | Lexer/stoplist/wordlist |
| Freshness on writes | Generated/trigger/index dependent | Per `FULLTEXT` engine | Per population/tracking | Per content/sync setup | Per index sync setup |

**Note:** boolean and phrase syntaxes are **not character-for-character portable** across engines. Even when a feature is named "full-text", check lexers, stopwords, index maintenance, ranking, and language support for your exact version.

## 31. A Hybrid Search Strategy in Applications

For a commerce or documentation app, split fields by access pattern:

~~~text
SKU / order code
    └── Exact = or LIKE 'prefix%'

Short titles
    ├── FTS for words/phrases
    └── Trigrams for typos/substrings

Long body text
    └── FTS + relevance + snippets

Vietnamese keywords
    └── Dedicated tokenization / diacritic normalization

Authorization
    └── Tenant + published + RLS/ACL
~~~

### 31.1. Avoid Arbitrarily OR-ing Every Search Mechanism

A query like:

~~~sql
WHERE title ILIKE '%sql%'
   OR search_doc @@ plainto_tsquery('simple','sql')
~~~

matches a superset of both methods, keeping all substring false positives. If combining approaches, explicitly define:

- Should FTS matches rank above substring matches?
- How are overlapping matches deduplicated?
- Should candidates be capped before scoring?
- Do both branches enforce the exact same tenant and `published` filters?
- Can empty or special queries accidentally widen the result set?

**Combining techniques only works well when the relevance contract is explicit.**

### 31.2. Search As You Type

As users type character by character (`"pos"`, `"post"`, `"postg"`):

- Lexeme prefixes like **`postg:*`** can help once minimum input length is reached.
- **`LIKE 'post%'`** fits when matching only the start of a title or SKU.
- Trigrams support fuzzy/substring matches, though 1–2 character inputs lack useful trigrams.
- Applications should debounce requests, rate-limit, and enforce `LIMIT`.

Full-text search excels for document retrieval, while **product-name autocomplete** sometimes warrants its own specialized index or data structure.

## 32. Common Pitfalls

| Mistake / Pitfall | Consequence | Fix |
| --- | --- | --- |
| Treating `LIKE '%sql%'` as searching the word SQL | Matches `PostgreSQL` and `MySQL` too | Use lexeme-based FTS when whole words are needed |
| Treating FTS as "faster LIKE" | Different result sets due to tokenization | Choose based on search semantics |
| Using `LIKE` when ranking is needed | No built-in relevance scoring | Use FTS + `ts_rank`/`ts_rank_cd` |
| Using FTS for arbitrary mid-word substrings | Fails inside tokens | Use `LIKE`/`ILIKE` + `pg_trgm` |
| Forgetting `_` is a wildcard in `LIKE` | Matches any single character | Escape with explicit `ESCAPE` clause |
| Concatenating user input into SQL strings | SQL injection | Use bound parameters |
| Passing raw user text straight to `to_tsquery` | Syntax errors / broken operators | Use `plainto_tsquery` or `websearch_to_tsquery` |
| Indexing with `simple`, querying with `english` | Lexemes diverge and miss matches | Match text search configs across index & query |
| Assuming English stemming works for Vietnamese | Broken tokens / missed compounds | Build a dedicated Vietnamese text pipeline |
| Assuming accent folding happens automatically | `"ca phe"` misses `"cà phê"` | Configure consistent normalization/`unaccent` |
| Indexing only `body` while expecting `title` priority | Titles get no weight boost | Use `setweight` per field |
| Setting `A`/`B` weights with wrong array order | Inverted ranking weights | Remember `D, C, B, A` order in `ts_rank` |
| Omitting `ORDER BY` on search results | Non-deterministic row order | `ORDER BY score DESC` + deterministic tie-breaker |
| Reading score as a probability | Misleading relevance interpretation | Treat scores as heuristics |
| Sorting SQLite FTS5 `bm25` with `DESC` | Inverted relevance order | `bm25` normally sorts `ASC` |
| Creating FTS GIN index expecting `LIKE` speedup | Incompatible operators/types | GIN `tsvector` for `@@`; trigram for `ILIKE` |
| Expecting Index Scan on a 12-row table | Planner rightly picks `Seq Scan` | Test on representative data volume |
| Omitting tenant/`published` filters in search | Cross-tenant / draft data leak | Enforce reliable ACL predicates / RLS |
| Computing total counts over unrestricted rows | Information leak via counts | Apply ACL filters before any count/aggregation |
| Rendering raw `ts_headline` HTML | Potential XSS risk | Escape untrusted text / sanitize tags |
| Treating `ts_headline` output as source text | Data truncated / polluted with markers | Keep original `title`/`body` columns |
| Letting stop-word-only queries return all docs | Data exposure / heavy scans | Check `numnode` and handle empty queries |
| Benchmarking `LIKE` vs. FTS on mismatched results | Unfair speed comparison | Compare equivalent semantics and dataset |
| Leaving external/generated indexes out of sync | Missing recent documents | Design automatic updates / refresh / sync |
| Porting `&`/`|`/`:*` verbatim to MySQL/Oracle | Parser errors | Use target engine's native syntax |
| Forgetting triggers/sync for SQLite FTS5 external content | Stale search index | Implement triggers or sync workflow |

## 33. Practice Exercises

PostgreSQL exercises use **lab369_articles** from section 6. Exercises for MySQL, SQL Server, SQLite, and Oracle require those respective engines; do not send another dialect's syntax to PostgreSQL.

1. Explain why **`LIKE '%sql%'`** matches `PostgreSQL` and `MySQL`, whereas FTS lexeme **`sql`** does not.
2. Create `lab369_articles` with a stored generated `search_doc` column and insert all 12 sample rows.
3. Verify the counts: 12 total articles, 11 published, and per-tenant counts.
4. Write an `ILIKE` query finding titles containing substring `"sql"`; verify `article_id` 1, 2, 6, 7, 8, 12.
5. Write an FTS query matching lexeme `"sql"`; verify `article_id` 1, 6, 7.
6. Restrict the `"sql"` search to published articles of tenant 10; which row remains?
7. Search for lexeme `"postgresql"`; how does this differ from `ILIKE '%sql%'`?
8. Run `plainto_tsquery('simple','sql indexes')`; why do rows 1 and 7 match?
9. Use `to_tsquery` with **`sql | mysql`**. Contrast the MySQL article with the SQL-only articles.
10. Use `to_tsquery` **`postgresql & search`**; identify matching rows.
11. Use **`sql & !indexes`**; why does article 6 appear if `published` is not filtered?
12. Use phrase **`full <-> text`** to find article 2.
13. Use `phraseto_tsquery` on `"full text search"`; explain how it differs from three-word `plainto_tsquery`.
14. Use prefix lexeme **`postgre:*`**. Does it match `"MySQL"`? Why or why not?
15. Run `websearch_to_tsquery` on `'"full text" OR mysql -jdbc'` and inspect the generated query expression.
16. Compare `to_tsvector('simple', ...)` against `to_tsvector('english', ...)` on text containing `"running"`, `"indexes"`, and `"the"`.
17. What happens if the index uses `simple` while queries apply `english` stemming?
18. Use `numnode` to inspect an `english` query containing only stop words.
19. Create a GIN index on `search_doc` and run `EXPLAIN` on a lexeme query.
20. Why might `EXPLAIN` still pick `Seq Scan` with 12 documents?
21. Sort articles matching `"search"` by `ts_rank_cd`, adding `article_id` as a tie-breaker.
22. Pass a weights array scoring `A` title above `B` body; why is the array ordered `D, C, B, A`?
23. Use `ts_headline` to generate snippets and discuss preventing XSS if rendering HTML.
24. Inside a transaction, append `" SQL"` to article 4's body, verify `search_doc` matches, and then `ROLLBACK`.
25. Create a `text_pattern_ops` index on `title` and explain how `LIKE 'SQL%'` differs from `ILIKE '%sql%'`.
26. Install `pg_trgm` if permitted, build a trigram index on `title`, and compare `ILIKE` substring queries.
27. Use `similarity` to measure closeness between `"PostgreSQ"` and article titles.
28. Test searching `"cà phê"` vs. `"ca phe"`; explain why accent-folding pipelines must be consistent.
29. Describe the issue with compound Vietnamese terms like `"điện thoại"` splitting into separate syllable lexemes.
30. Propose a pipeline supporting accented/unaccented Vietnamese search and synonyms.
31. Write a prepared statement taking search text and `tenant_id`, returning up to 20 published articles.
32. Why is a client-supplied `tenant_id` from a browser unverified by the server not a security control?
33. Write a MySQL `FULLTEXT` index and Boolean mode `MATCH ... AGAINST` query requiring two terms.
34. Contrast MySQL natural language mode with PostgreSQL `plainto_tsquery`.
35. Write SQL Server `CONTAINS` and `CONTAINSTABLE` queries and explain the `RANK` column.
36. Create an SQLite FTS5 virtual table and query with `MATCH`; why do FTS5 external-content tables require a sync mechanism?
37. Why is `bm25(fts5_table)` usually sorted `ASC` rather than `DESC`?
38. Write Oracle Text `CONTAINS` and `SCORE` queries and explain index synchronization.
39. Design product search supporting SKU prefixes, fuzzy names, and long descriptions: which mechanism suits each field?
40. Build a precision/recall test suite covering exact terms, typos, `NULL`s, Vietnamese diacritics, stop words, cross-tenant rows, and unpublished drafts.

### Self-Check Questions

**Question 1.** Do `LIKE` and FTS share identical semantics and differ only in indexing?

**Answer:** **No.** `LIKE` matches character patterns; FTS matches lexemes processed according to a text search configuration.

**Question 2.** Given title `"PostgreSQL"`, do `ILIKE '%sql%'` and FTS `'sql'` always produce the same result?

**Answer:** **No.** `ILIKE` matches substrings; FTS usually tokenizes `"postgresql"` as its own lexeme, distinct from `"sql"`.

**Question 3.** Does FTS natively handle Vietnamese diacritics and segment all compound words accurately?

**Answer:** **Not by default.** Dedicated tokenizers, dictionaries, and normalization must be designed for Vietnamese.

**Question 4.** Does `plainto_tsquery('simple','sql indexes')` join the two words with `OR` or `AND`?

**Answer:** **AND**.

**Question 5.** Does a GIN index on `tsvector` automatically speed up `title ILIKE '%sql%'`?

**Answer:** **No.** Different operators and data types are involved; consider `pg_trgm` for substring patterns.

**Question 6.** If a GIN index is present, are `@@` results automatically sorted by relevance?

**Answer:** **No.** You must compute `ts_rank`/`ts_rank_cd` and use `ORDER BY` for relevance sorting.

**Question 7.** Should arbitrary user search text be concatenated directly into `to_tsquery` inside SQL?

**Answer:** **No.** Use bind parameters and safer parsers such as `websearch_to_tsquery` or `plainto_tsquery`.

**Question 8.** If an article in another tenant matches an FTS query strongly, should it be shown?

**Answer:** **No, not unless the user is authorized.** ACL/tenant and `published` filters must always be reliably enforced.

**Question 9.** Does SQLite FTS5 `bm25` sort in the same direction as PostgreSQL `ts_rank_cd`?

**Answer:** **No.** PostgreSQL relevance typically sorts `DESC`; FTS5 `bm25` typically sorts `ASC`.

**Question 10.** Do full-text indexes always reflect newly written data immediately across every RDBMS?

**Answer:** **No.** PostgreSQL generated `tsvector` + GIN updates synchronously with table writes, whereas SQL Server, SQLite external-content FTS5, and Oracle Text have their own synchronization lifecycles.

## 34. Key Takeaways

**LIKE matches characters. Full-text search matches lexemes.** Never choose FTS just because it sounds faster, and never use `LIKE` as if it understood word boundaries, stemming, phrases, or relevance ranking.

In PostgreSQL:

~~~text
LIKE / ILIKE                   → character patterns, substrings, prefixes
to_tsvector(config, text)      → lexemes + positions
plainto_tsquery(config, text)  → plain keywords combined with AND
phraseto_tsquery(config, text) → ordered phrase matching
websearch_to_tsquery(...)      → user-friendly web search syntax
to_tsquery(config, expression) → AND / OR / NOT / prefix / phrase
tsvector @@ tsquery            → document matching
GIN(tsvector)                  → standard full-text index
ts_rank / ts_rank_cd           → relevance scoring
ts_headline                    → highlighted snippets
pg_trgm                        → complementary substring / fuzzy character matching
~~~

**Use the exact same text search configuration at index time and query time**, and never assume `simple` or `english` handles Vietnamese, compound words, accent folding, or spell correction out of the box. Tailor the text pipeline to your real language and users.

**Search is always tied to authorization.** No matter how strong a keyword match is, always enforce tenant, `published`, and ACL filters from trusted context, bind user inputs safely, and avoid leaking restricted records via counts, suggestions, or snippets. When benchmarking performance, test at representative scale across semantically equivalent queries.

Finally, each RDBMS offers its own implementation: **MySQL `MATCH ... AGAINST`**, **SQL Server `CONTAINS`/`FREETEXT`**, **SQLite FTS5 `MATCH`**, and **Oracle Text `CONTAINS`**. The shared foundations are tokenization, indexing, querying, and ranking—**exact syntax, language rules, index synchronization, and score scales are not directly portable** across engines.
