# LIKE, Leading Wildcards, and the Limits of Standard Indexes

Text search is a common operation in applications: searching customers by name, finding order codes by prefix, looking up emails, or finding a word anywhere inside a description. SQL provides the `LIKE` operator for pattern matching on strings. However, how the pattern is written heavily impacts whether a standard B-tree index can be used.

A condition such as `LIKE 'abc%'` begins with a fixed string, so the optimizer can usually turn it into a key range and perform an index range scan/seek. Conversely, `LIKE '%abc'` or `LIKE '%abc%'` does not define a starting point in the B-tree's lexicographical order; the DBMS typically has to inspect many or all values. This is a crucial limitation when tuning text queries.

In the **DATABASE_PERFORMANCE** module, you must distinguish prefix, suffix, and substring searches; understand the effects of wildcards, collations, data types, and parameters; and choose among B-trees, full-text indexes, trigram/n-gram indexes, or alternative data designs. No single index type fits every search pattern.

## 1. LIKE Syntax and Wildcards

`LIKE` compares a string value against a pattern. The two common wildcards in SQL are:

- `%`: matches zero or more characters.
- `_`: matches exactly one character according to the DBMS's matching rules.

Examples:

```sql
-- Names starting with "An"
SELECT customer_id, full_name
FROM customer
WHERE full_name LIKE 'An%';

-- Names ending with "son"
SELECT customer_id, full_name
FROM customer
WHERE full_name LIKE '%son';

-- Strings containing "minh" anywhere
SELECT customer_id, full_name
FROM customer
WHERE full_name LIKE '%minh%';

-- Codes with any single character in the third position
SELECT product_id, product_code
FROM product
WHERE product_code LIKE 'AB_9%';
```

Whether `LIKE` is case-insensitive or case-sensitive depends on the collation and the DBMS. Some DBMSs provide dedicated operators or matching modes, such as PostgreSQL's `ILIKE`. Do not assume `LIKE` always has identical semantics when moving queries across environments.

### Comparison of Common Pattern Forms

| Pattern Form | Example | Meaning | Standard B-tree Usability |
|---|---|---|---|
| Fixed prefix | `'An%'` | Starts with `An` | Usually able to use a range scan/seek |
| Fixed suffix | `'%son'` | Ends with `son` | Usually cannot seek from the start of a B-tree |
| Substring at any position | `'%minh%'` | Contains `minh` | Usually requires a scan or a specialized index |
| No leading wildcard, contains `_` | `'A_n%'` | Second character is arbitrary | Can use fixed prefix `A`, while remaining condition filters |
| Leading wildcard | `'_n%'` | First character is arbitrary | No fixed prefix sufficient for efficient seeking |

## 2. Why Do B-Trees Support Prefixes but Struggle with Leading Wildcards?

A B-tree stores keys in sorted order. When a query searches for `LIKE 'An%'`, all matching strings generally lie within a contiguous region of the key ordering: starting at the position of `An` and ending before the next prefix under the comparison rules. The optimizer can seek to the start point and read keys sequentially within that region.

With `LIKE '%son'`, the first character can be anything. Values ending in `son` can be scattered across many positions throughout the B-tree. There is no simple contiguous range starting with `son` to read. Similarly, `LIKE '%minh%'` can match substrings anywhere, so a B-tree on the original string provides no useful starting point.

Example with a B-tree ordered by the original string:

```text
An, Anh, Annam, Bao, Binh, Minh, Nam, Thanh, Xuan
|---- keys with prefix "An" ----|

LIKE 'An%'    -> can read a contiguous range
LIKE '%inh'   -> matching keys may reside across many regions
LIKE '%inh%'  -> matching keys may reside across many regions
```

This is an intuitive explanation; actual ordering also depends on collation, encoding, data type, and how the DBMS derives key bounds. A plan may perform a full index scan and filter, which differs from an index seek/range scan that reads only a small fraction of the index.

### Fixed Prefix and Additional Conditions

With `LIKE 'AB_9%'`, a B-tree can leverage the `AB` prefix to narrow the scan region, then check `_9%` against candidates. Effectiveness depends on prefix selectivity. If most records start with `A`, the benefit may be small.

A condition like `LIKE 'A%'` can use an index yet still read many rows if most data starts with `A`. Index usability and actual effectiveness are two distinct questions. Check actual rows, logical reads, and execution time.

## 3. Designing B-Trees for Prefix Search

If business logic primarily searches by the start of a string, a B-tree on the search column is usually simple and effective.

```sql
CREATE INDEX ix_customer_full_name
ON customer (full_name);

SELECT customer_id, full_name
FROM customer
WHERE full_name LIKE 'Nguyen%';
```

The query can perform an index range scan/seek if data types, collation, operator, and DBMS configuration permit. If additional columns not in the index are needed, the DBMS may perform table lookups to fetch the remaining data.

### Composite Indexes

If queries always narrow by tenant or status before prefix matching, consider a composite index:

```sql
CREATE INDEX ix_customer_tenant_name
ON customer (tenant_id, full_name);

SELECT customer_id, full_name
FROM customer
WHERE tenant_id = ?
  AND full_name LIKE 'Nguyen%';
```

With an equality predicate on the leading column and a prefix predicate on the next column, many DBMSs can scan a narrower key range. Column order must follow actual query patterns. An index `(tenant_id, full_name)` does not necessarily support queries filtering solely on `full_name` without `tenant_id`.

If queries return extra columns, some DBMSs support `INCLUDE` columns or covering index mechanisms to reduce table lookups. Weigh index size and write overhead before adding many columns to the key.

### Data Types and Collation

Range scan eligibility for `LIKE 'prefix%'` depends on how the DBMS sorts and compares strings. Under some linguistic collations, character order does not equal raw byte order. Some DBMSs require a specific operator class or collation to use a B-tree for pattern matching.

Do not change a collation purely to force index usage without evaluating comparison semantics, Unicode behavior, and uniqueness constraints. Verify with execution plans on the exact production version and collation.

## 4. Leading Wildcards and Substring Search

Queries searching for a string at any position typically look like:

```sql
SELECT document_id, title
FROM document
WHERE title LIKE '%database%';
```

A standard B-tree on `title` has no fixed prefix to bound a key range. On large tables, the query may read many pages, spend CPU checking the pattern on every value, and see latency grow with data volume.

Before changing structures, clarify the search requirements:

- Do users need words at the start of a string or at any position?
- Do they need whole words, word prefixes, phrases, or arbitrary character substrings?
- Should search be case-insensitive, accent/diacritic-insensitive, or ignore punctuation/whitespace?
- Does the language require tokenization, stemming, stop words, or Vietnamese diacritics handling?
- Must results be ranked by relevance or merely checked for containment?

These requirements determine whether to use a B-tree, full-text search, trigram/n-gram index, or another solution.

### When Is a Scan Still Acceptable?

A table scan may be reasonable if the table is small, the query runs infrequently, the match ratio is high, or data sits in cache. A specialized index also carries build, storage, and update costs. Do not build a complex index for a rare query if the current scan meets targets.

For heavy workloads, measure execution count, total CPU time, logical reads, p95/p99 latency, and impact on other queries. A 50 ms scan running tens of thousands of times per minute can matter far more than a 2-second query running once per day.

## 5. Options for Substring Search

### Full-Text Index

Full-text search builds structures for word- or token-based search, typically with linguistic analysis, tokenization, stop words, and relevance ranking. It fits requirements for finding words, phrases, or text content according to analyzer semantics.

Full-text search is not strictly equivalent to `LIKE '%abc%'`. For instance, searching for the word `data` in a full-text index may not match a substring inside `metadata`; conversely, `LIKE '%data%'` matches substrings in any position. Verify exact semantics before substituting it.

Full-text indexes generally suit product descriptions, articles, documentation, support content, and long text fields. They can provide relevance ranking, though index updates, synchronization, and language configuration must be managed.

### Trigram or N-Gram Index

Trigrams split strings into groups of three consecutive characters. For instance, the string `database` yields the trigrams `dat`, `ata`, `tab`, `aba`, `bas`, `ase`. The index stores these groups to quickly locate rows likely to contain the target pattern. After candidate filtering, the DBMS still evaluates the exact condition to discard false positives.

Trigrams are useful for substring matching, fuzzy matching, or short-text matching. Generalized n-grams use N-character groups and can be tuned by language or need. In return, the index can be large, updates can be costly, and overly short patterns contain too few n-grams to narrow candidates effectively.

### Inverted Indexes or Specialized Structures

Some DBMSs and search engines offer inverted indexes, token indexes, or specialized structures for text, JSON, or arrays. They suit specific query types and do not necessarily replace B-trees for equality or range comparisons.

Choose structures based on query semantics and platform operability. If you need exact matching on arbitrary substrings, trigrams/n-grams typically fit better than full-text tokenization. If you need linguistic word search and ranking, full-text is usually a better fit.

## 6. PostgreSQL: B-Tree, Pattern Operator Classes, and pg_trgm

PostgreSQL can use a B-tree for certain `LIKE` patterns with a fixed prefix. In some locales/collations, an operator class such as `text_pattern_ops` or `varchar_pattern_ops` is needed to support pattern matching appropriately.

```sql
CREATE INDEX ix_customer_name_pattern
ON customer (name text_pattern_ops);

SELECT customer_id, name
FROM customer
WHERE name LIKE 'Nguyen%';
```

Verify the plan with `EXPLAIN (ANALYZE, BUFFERS)`; this operator class can affect whether the index is used for standard collation-based comparisons.

For substring search or leading-wildcard patterns, the `pg_trgm` extension provides trigram indexes. Example using GIN:

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX ix_document_title_trgm
ON document USING GIN (title gin_trgm_ops);

SELECT document_id, title
FROM document
WHERE title ILIKE '%database%';
```

GIN suits many trigram membership lookups; GiST can also be used with `pg_trgm` and has different characteristics, especially for certain distance/similarity queries. Patterns that are too short or lack sufficient trigrams may not narrow candidates much. The system still rechecks the `LIKE`/`ILIKE` condition to guarantee exact results.

If word search and ranking are required, PostgreSQL offers full-text search with `tsvector`, `tsquery`, and GIN indexes. This is a token-based model; choose it for word search rather than arbitrary substring matching.

## 7. SQL Server: Prefix Seek and Full-Text Search

SQL Server can typically perform an index seek for `LIKE 'prefix%'` on an appropriately indexed column. With leading wildcards like `LIKE '%text%'`, a standard index seek cannot determine a starting point; the plan may become a scan and filter.

```sql
CREATE INDEX IX_Product_Name
ON dbo.Product (ProductName);

SELECT ProductId, ProductName
FROM dbo.Product
WHERE ProductName LIKE N'Phone%';
```

If the requirement is searching words inside content, SQL Server provides Full-Text Search with full-text catalogs and full-text indexes. Queries use `CONTAINS` or `FREETEXT` instead of `LIKE` as needed. Full-text search applies word breakers, language rules, and tokens; it is not arbitrary substring matching like `%abc%`.

For suffix searches, you can consider storing an extra computed reversed-string column and indexing it, provided string reversal and collation meet requirements. When querying suffix `'%xyz'`, reverse both the values and the pattern to `'zyx%'` to use a prefix search. This solves suffix search only—not arbitrary substring search. Verify the string-reversal function, Unicode/surrogate pairs, and character normalization behavior.

## 8. MySQL: Range Optimization and FULLTEXT

MySQL can optimize `LIKE` patterns without a leading wildcard using range access on a suitable index, depending on collation, data type, and expression form. Example:

```sql
CREATE INDEX ix_product_name
ON product (product_name);

SELECT product_id, product_name
FROM product
WHERE product_name LIKE 'Phone%';
```

With `LIKE '%phone%'`, a standard B-tree on `product_name` cannot provide a prefix range seek. Check `EXPLAIN` or `EXPLAIN ANALYZE` for your version to inspect access type and estimated rows.

MySQL/InnoDB supports `FULLTEXT` indexes on supported column types and engines:

```sql
ALTER TABLE article
ADD FULLTEXT INDEX ft_article_content (title, body);

SELECT article_id, title
FROM article
WHERE MATCH(title, body)
      AGAINST ('database performance' IN NATURAL LANGUAGE MODE);
```

`FULLTEXT` uses a parser/tokenization alongside language settings, minimum/maximum token length, and stopwords. It suits token-based word or content search rather than completely replacing `LIKE '%...%'`. Check the default parser vs. the ngram parser if linguistic search and substring search requirements differ.

## 9. Oracle Database: B-Tree, Function-Based Indexes, and Oracle Text

Oracle can use a B-tree index for `LIKE` with a fixed prefix when data types, collation, and predicates align. For case-insensitive search, consider a function-based index on `LOWER(column)` and write queries using the matching expression:

```sql
CREATE INDEX ix_customer_name_lower
ON customer (LOWER(full_name));

SELECT customer_id, full_name
FROM customer
WHERE LOWER(full_name) LIKE LOWER(:prefix) || '%';
```

For rich text search, Oracle Text provides specialized index types and search operators. Oracle Text supports token, phrase, fuzzy, and other search modes depending on lexer, wordlist, and datastore settings. It is a dedicated text-search model, not identical to arbitrary substring search via `LIKE '%abc%'`.

Inspect the execution plan, collation settings, lexer, and how the Oracle Text index is synchronized. Updating text indexes can use different synchronization mechanisms than standard B-trees.

## 10. Optimizing Suffix Search

Searching for strings ending with a suffix, such as `LIKE '%@example.test'`, cannot seek efficiently on a standard B-tree over the original string. If business logic only searches by a fixed suffix or a bounded set of suffixes, you can store an additional reversed value:

```text
Original value:               user@example.test
Reversed value:               tset.elpmaxe@resu
Suffix pattern:               %@example.test
Corresponding reversed pattern: tset.elpmaxe@%
```

Then you can perform a prefix search on the reversed column:

```sql
SELECT customer_id, email
FROM customer
WHERE reversed_email LIKE 'tset.elpmaxe@%';
```

This example merely illustrates the concept. Use a string-reversal function or generated column supported by your DBMS, ensure Unicode reversal operates on the character units expected by business logic, and index the reversed column. Whenever source data changes, the reversed column must stay consistently updated. For emails, normalizing the domain into its own column and querying that column directly may be simpler than general suffix search.

Do not use string reversal for `LIKE '%abc%'`, because reversing an arbitrary substring search still leaves a leading wildcard. This technique only converts a suffix problem into a prefix problem.

## 11. Safety When Building LIKE Patterns

Parameterizing queries prevents direct interpolation of user input into SQL syntax, yet `%` and `_` inside the parameter value still act as `LIKE` wildcards. If a user inputs `%`, the query may match nearly every string rather than literally searching for a percent sign.

Define an escape character and escape special characters whenever business logic requires literal matching. Example using `!` as the escape character:

```sql
SELECT product_id, product_name
FROM product
WHERE product_name LIKE ? ESCAPE '!';
```

Before binding the parameter, the application must replace `!` with `!!`, `%` with `!%`, and `_` with `!_`; then append or prepend wildcards intentionally controlled by the application. Replacement order must avoid double-escaping newly inserted escape characters. Escape rules can vary slightly across DBMSs, so test with inputs containing both escape characters and wildcards.

For example, if a user wants to search literally for `A_100%`, the pattern after escaping and adding prefix/suffix wildcards represents a substring match:

```text
Input:            A_100%
After escaping:   A!_100!%
Contains pattern: %A!_100!%%
Clause:           LIKE ? ESCAPE '!'
```

If the intent is prefix matching, append `%` only at the end. Do not let clients supply arbitrary raw patterns unless the feature explicitly calls for it. With dynamic SQL, parameterize values and allowlist column names/sort orders; column names cannot be bound like normal parameters.

## 12. Parameterization, Execution Plans, and Selectivity

The execution plan for `LIKE` can depend on the specific pattern. `LIKE 'A%'` and `LIKE '%A%'` have vastly different data access characteristics. When a pattern is passed via a bind parameter, whether the optimizer knows the prefix at compile time depends on the DBMS, driver, prepared statements, and plan cache behavior.

In some situations, a plan compiled without knowing the concrete pattern may poorly reflect actual selectivity. A plan suited for a highly selective prefix can perform badly for a common prefix; a plan for a leading wildcard may force a scan. Check compile-time vs. runtime parameter values, statistics, plan reuse, and actual plans across representative patterns.

Test patterns should include:

- Rare prefixes, such as `Qzx%`.
- Common prefixes, such as `A%`.
- Long and short prefixes.
- Patterns with `_` at the start or after a fixed prefix.
- Patterns starting with `%` and patterns containing `%` in the middle.
- Values with mixed case, accents/diacritics, Unicode, and escape characters.

Never evaluate an index using only a single test pattern. A prefix query may be fast for a rare letter yet slow for a common prefix due to a large number of matching rows. Measure p95/p99 latency, logical reads, CPU, rows returned, and throughput.

## 13. Workflow for Choosing a Search Solution

1. **Specify semantics:** determine whether you need prefix, suffix, token, phrase, or arbitrary substring search.
2. **Measure the workload:** query frequency, table size, text length, prefix distribution, and match ratio.
3. **Inspect existing indexes:** B-trees, composite index column order, collation, and range scan capability.
4. **Try rewriting the predicate:** if searching dates or codes by range, convert to a range predicate on the original column.
5. **Select the structure:** B-tree for prefixes; full-text for tokens/language; trigram/n-gram for substrings; reversed column for structured suffixes.
6. **Prototype in a test environment:** measure build cost, storage footprint, and write overhead.
7. **Inspect the actual plan:** verify access path, estimated vs. actual rows, logical reads, and CPU.
8. **Test semantics:** accents/diacritics, Unicode, collation, `NULL`, literal wildcards, and empty strings.
9. **Measure under concurrent load:** p95/p99 latency, read/write throughput, I/O, and impact on other queries.
10. **Monitor operations:** freshness of specialized indexes, sync lag, and shifts in data distribution.

### Quick Selection Table

| Requirement | First Solution to Evaluate | Notes |
|---|---|---|
| Find codes/names starting with a string | B-tree on column or composite index | Check collation and prefix selectivity |
| Find strings ending with a suffix | Reversed column with B-tree or specialized structure | Only turns suffix into prefix; verify Unicode |
| Find words in documents | Full-text index | Token, parser, and language semantics |
| Find arbitrary substrings | Trigram/n-gram index | Larger index; very short patterns may lack selectivity |
| Approximate or similarity search | Trigram/fuzzy search or search engine | Requires defining thresholds and ranking |
| Small table, rare query | Scan may be sufficient | Measure total cost before adding indexes |

## 14. Common Mistakes

1. **Assuming every `LIKE` uses a B-tree:** leading wildcards remove the fixed prefix needed to seek.
2. **Confusing index scan with index seek:** scanning an entire index can cost nearly as much as scanning the table.
3. **Using full-text for contains without checking semantics:** token search does not match arbitrary substrings.
4. **Using trigrams for overly short patterns:** insufficient trigrams to narrow candidates effectively.
5. **Ignoring collation:** the same pattern can produce different results and plans across environments.
6. **Concatenating raw input into SQL:** creates SQL injection risks and unintended wildcards.
7. **Forgetting to escape `%` and `_`:** user-supplied characters are interpreted as wildcards.
8. **Adding specialized indexes without measuring writes:** storage and update overhead can be substantial.
9. **Testing only a single prefix:** misses selectivity differences and plan shifts across patterns.
10. **Not inspecting the actual plan:** having an index does not mean the optimizer will choose it.

## 15. Checklist Before Optimizing LIKE

- [ ] Identified accurately whether the search is prefix, suffix, word/token, or arbitrary substring.
- [ ] Distinguished patterns with a fixed prefix from patterns with leading wildcards.
- [ ] Checked existing B-trees and composite index column order.
- [ ] Verified collation, data type, and case/Unicode semantics.
- [ ] Evaluated full-text, trigram/n-gram, or reversed columns against actual requirements.
- [ ] Parameterized the query and escaped literal wildcards where needed.
- [ ] Tested rare, common, short, long, and special-character patterns.
- [ ] Compared estimated rows against actual rows and inspected the access path.
- [ ] Measured p95/p99 latency, logical reads, CPU, throughput, and write overhead.
- [ ] Defined update, synchronization, and maintenance procedures for specialized indexes.

`LIKE` is very useful, but pattern shape dictates optimizability. Fixed-prefix patterns such as `'abc%'` can usually leverage a B-tree via a key range; leading-wildcard patterns such as `'%abc'` or `'%abc%'` usually cannot seek efficiently on a B-tree of the original string. Choose the structure matching true search semantics: B-trees for prefixes, reversed columns for structured suffixes, full-text for words and phrases, and trigrams/n-grams for substrings. Finally, verify the execution plan and measure both read and write costs on a representative workload.
