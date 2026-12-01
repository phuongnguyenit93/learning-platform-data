# Collation Rules, Case Sensitivity, and Comparison Cost

In the **Predicates and Expressions** chapter of the **DATABASE_PERFORMANCE** module, how a database compares strings directly impacts query results, sort order, uniqueness, and index usability. This is part of performance tuning grounded in workload measurement, execution plans, statistics, and data access mechanisms: comparison rules can change the number of rows matched, CPU cost, index access paths, and execution time. These rules are governed by *collation*, which specifies how to handle uppercase/lowercase letters, accents/diacritics, language-specific characters, Unicode normalization, and certain trailing-whitespace differences.

Two strings that look identical to a user are not necessarily equal byte-for-byte; conversely, two differently written strings can be treated as equivalent by a collation. Choosing a collation is therefore both a data-semantics decision and a performance decision. A comparison predicate using a collation incompatible with the index may force the DBMS to convert values or inspect far more rows than expected. A case-insensitive collation can alter search results and UNIQUE constraints.

## 1. What Is Collation?

Collation is the set of rules defining how text values are compared and sorted. It typically answers questions such as:

- Are `An` and `an` considered equal?
- Are `a` and `á` considered equal?
- Where are `o` and `ö` ordered in the active language?
- Are two accented Unicode strings encoded in precomposed form vs. combining-character form considered equivalent?
- Do trailing spaces affect comparisons?
- Does sort order follow linguistic rules or character code/byte order?

Collation can be configured at the server, database, schema, table, column, or individual query expression level, depending on the DBMS. Higher-level defaults are typically inherited when creating new objects, though changing a database default does not automatically alter existing columns.

### 1.1. Case Sensitivity

A case-sensitive collation (often denoted `CS`) treats uppercase and lowercase letters as distinct. A case-insensitive collation (often denoted `CI`) may treat them as equivalent during comparisons.

Example data:

| Stored Value | Search | Case-Sensitive Collation | Case-Insensitive Collation |
|---|---|---|---|
| `Database` | `database` | No match | May match |
| `ADMIN` | `admin` | No match | May match |
| `Nguyen` | `NGUYEN` | No match | May match |

Exact outcomes also depend on the collation's Unicode and language rules. Do not assume case folding behaves identically across all languages.

### 1.2. Accent Sensitivity

An accent-sensitive collation (often denoted `AS`) treats accented characters as distinct from their base characters. An accent-insensitive collation (often denoted `AI`) may treat them as equivalent in comparisons.

| Stored Value | Search | Accent-Sensitive | Accent-Insensitive |
|---|---|---|---|
| `cafe` | `café` | No match | May match |
| `a` | `á` | No match | May match |
| `hoa` | `hòa` | No match | May match |

In Vietnamese, tone marks and diacritics distinguish words. Therefore, choosing an accent-insensitive collation for every text column can yield overly broad search results or merge two distinct names into one. Define business rules per data category, such as display names, identifiers, emails, product codes, or search content.

### 1.3. Linguistic Collation and Binary Comparison

A linguistic collation applies locale-specific sorting and comparison rules. These rules can handle digraphs, accented characters, alphabetical ordering, and language-specific conventions.

Binary comparison relies on character code points or raw byte representations according to DBMS rules. It is typically deterministic and language-independent, though the resulting sort order may not match what users expect when sorting names.

Do not confuse a binary collation with binary data types. For example, MySQL collations ending in `_bin` are still string collations, whereas `BINARY`/`VARBINARY` are data types storing raw bytes. The two concepts have different semantics and index behavior.

## 2. Which Operations Does Collation Affect?

Collation affects more than just `=` predicates. It can impact:

- Equality and inequality comparisons (`=`, `<>`, `IN`).
- Ordering comparisons (`<`, `>`, `BETWEEN`) and range predicates.
- Sorting (`ORDER BY`) and grouping (`GROUP BY`).
- Uniqueness constraints (`UNIQUE`) and keys containing text columns.
- Pattern matching (`LIKE`, `ILIKE`) and DBMS-specific text searches.
- Join outcomes between string columns with differing collations.

For instance, under a case-insensitive collation, `GROUP BY username` may collapse `Alice`, `ALICE`, and `alice` into one group. A unique index on that column may also reject a new record differing only in letter case. This is a semantic change, not merely a performance tweak.

With range predicates, collation order determines comparison boundaries. If an application assumes byte order while the column uses a linguistic collation, `ORDER BY` or string-based pagination can behave unexpectedly. When using keyset pagination, cursor values must be compared under the same collation and sort order as the query.

## 3. Why Does Collation Affect Indexes and Performance?

A B-tree index orders keys according to a specific rule. For text keys, that ordering rule must match the comparison required by the query. If a query uses a collation different from the index's collation, the optimizer may be unable to use the desired seek/range path or may have to perform extra conversions.

### 3.1. Indexes Are Built According to Comparison Rules

When an index is created on the `name` column, key order in the B-tree is determined by the column's or index expression's collation. If a query searches using that exact rule, the DBMS can locate a contiguous key region instead of comparing every row.

Conceptual example:

```sql
CREATE INDEX ix_customer_name
ON customers (name);

SELECT customer_id, name
FROM customers
WHERE name = 'Nguyen An';
```

If the collation of `name` aligns with the query's comparison semantics, the index can support the lookup. However, having an index does not guarantee the optimizer will pick it; selectivity, returned row count, statistics, and lookup cost still govern the plan.

### 3.2. Collation Changes Inside Filter Predicates

A query may apply `COLLATE`, `LOWER`, `UPPER`, or a normalization function to a column. If the query expression differs from the indexed expression, the DBMS may have to compute values for many rows before comparing. In that case, a standard B-tree index on the original column may not support efficient seeking.

General example:

```sql
SELECT customer_id, name
FROM customers
WHERE LOWER(name) = LOWER(:search_name);
```

Without an index matching `LOWER(name)`, the DBMS may have to apply the function to many values. Exact handling depends on the optimizer; inspect the execution plan and logical reads instead of guessing from syntax.

Common approaches:

1. Choose the column's collation upfront so standard comparisons use the intended semantics.
2. Create a functional index or expression index on the normalized expression if the DBMS supports it.
3. Use a normalized computed/generated column and index that column.
4. If multiple search rules are needed, consider storing a separate normalized search key while preserving the display value.

### 3.3. CPU Cost of Linguistic Comparisons

Simple binary comparisons generally require less CPU work than complex linguistic rules. A collation may have to evaluate character weights, contractions/digraphs, diacritics, locale rules, or Unicode sequences. This overhead can appear during filtering, sorting, grouping, joining, and index building.

For queries comparing only a few values, the CPU difference is usually negligible. For queries scanning millions of rows or sorting large amounts of text, comparison cost can become significant. Compression, caching, row count, string length, and engine implementation also affect outcomes. Benchmark with real data and queries.

### 3.4. Index Size and Maintenance Cost

Some collations or key representations generate sort weights differing from the raw string. Text indexes may store additional metadata to maintain collation order. Key size, string length, encoding, and internal structure affect index page count, tree depth, and cache efficiency.

When changing the collation of a column or expression, dependent indexes may need to be rebuilt. Changing collation can also alter key order and unique constraint semantics. Account for rebuild duration, temporary space, transaction log volume, locking, and service impact before deploying.

## 4. Choosing Collation by Data Purpose

Do not apply one case-insensitive, accent-insensitive rule to every column. Classify data by semantics:

| Data Category | Rules to Consider | Rationale |
|---|---|---|
| Person names, display addresses | Linguistic collation; separate decision on case and accents for search | Needs ordering and search matching user expectations |
| Usernames or login IDs | Consistent, explicit case rules; align with identity policy | Prevents two distinct accounts from colliding or becoming ambiguous by collation |
| Product codes, transaction IDs | May require exact matching or dedicated normalization rules | Codes carry identifier semantics, not natural prose |
| Email addresses | Normalize per application policy and auth system rules | Do not assume every part of an address is case-insensitive in the same way |
| Searchable content | May need fuzzy, accent-insensitive, or case-insensitive matching | Prioritizes search experience over strict uniqueness |
| Tokens, hashes, secrets | Exact byte/value comparison | Any change in case or characters alters the identifier |

For identifier keys, define normalization rules at the business layer and apply them consistently on writes, reads, duplicate checks, and authentication. Collation is only part of the rule; it does not replace Unicode normalization, character validation, or security policies.

## 5. Examples by DBMS

Collation names, syntax, and index behavior vary by product and version. The examples below illustrate the approach; choose available collations and valid locales in your target environment.

### 5.1. SQL Server

SQL Server typically indicates collation attributes via suffixes such as:

- `_CI`: case-insensitive.
- `_CS`: case-sensitive.
- `_AI`: accent-insensitive.
- `_AS`: accent-sensitive.
- `_BIN2`: binary code-point comparison with SQL Server binary semantics.

You can inspect database and column collations using catalog views or metadata properties. Example checking a column:

```sql
SELECT c.name AS column_name,
       c.collation_name
FROM sys.columns AS c
WHERE c.object_id = OBJECT_ID(N'dbo.Customers')
  AND c.name = N'name';
```

A query can specify a collation explicitly:

```sql
SELECT customer_id, name
FROM dbo.Customers
WHERE name COLLATE Latin1_General_100_CI_AI_SC = N'Nguyen An';
```

The collation shown above is case-insensitive and accent-insensitive under Latin General rules. For Vietnamese data, choose a collation supporting the appropriate locale and test sort order. Placing `COLLATE` directly on a column can alter existing index usability if the index collation does not match. Prefer designing column/index collations for frequent queries; use inline expression collations only when a special comparison is required.

If searching by a normalized key is required, you can create a computed column and index the appropriate expression. The example below merely illustrates the computed-column idea; column and expression collations must be verified against the concrete schema:

```sql
ALTER TABLE dbo.Customers
ADD name_search AS UPPER(name) PERSISTED;

CREATE INDEX ix_customers_name_search
ON dbo.Customers (name_search);
```

If the column's collation is already case-insensitive, `UPPER` may add no benefit. Computed columns also increase storage or computation cost depending on how they are defined. Confirm queries use the exact matching expression and collation.

### 5.2. MySQL

MySQL ties collation to character sets. Collation names commonly carry suffixes like `_ci`, `_cs`, `_ai`, `_as`, or `_bin`. MySQL 8.0 introduces newer Unicode collations, such as `utf8mb4_0900_ai_ci`, which are accent- and case-insensitive under the corresponding Unicode rules.

You can inspect character sets and collations:

```sql
SHOW FULL COLUMNS FROM customers;

SELECT @@character_set_connection,
       @@collation_connection,
       @@collation_database;
```

Example changing a column's collation:

```sql
ALTER TABLE customers
MODIFY name VARCHAR(200)
CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;
```

This is a MySQL 8.0 example; preserve other column attributes such as `NULL`, `NOT NULL`, defaults, and comments per your actual schema. The change may rebuild the table or indexes, consuming I/O, logs, and lock time depending on version, DDL algorithm, and table structure. Before executing, check for new duplicate values under the target collation, especially if a unique index exists.

Queries can specify a collation on an expression:

```sql
SELECT customer_id, name
FROM customers
WHERE name COLLATE utf8mb4_0900_ai_ci = 'Nguyen An';
```

If the column already uses this collation, there is no need to add `COLLATE` to every query. When the expression collation differs from the index collation, index usability can be affected. Check `EXPLAIN` and `EXPLAIN ANALYZE` where supported by your version.

MySQL also differs on trailing-space rules. Some collations use `PAD SPACE`, whereas many UCA 9.0 collations use `NO PAD`. Thus, comparing `'abc'` and `'abc '` can yield different outcomes across collations. Never assume identical whitespace behavior when changing collations or upgrading versions.

### 5.3. PostgreSQL

PostgreSQL uses collations to define locale rules for text comparison and sorting. Collations can come from libc or ICU, depending on build configuration and version. ICU allows specifying locale rules and strength to control character sensitivity.

Example creating an ICU collation that is case-insensitive yet accent-sensitive using strength level 2:

```sql
CREATE COLLATION app_name_ci (
    provider = icu,
    locale = 'und-u-ks-level2',
    deterministic = false
);
```

You can then create an index using this collation:

```sql
CREATE INDEX ix_customers_name_ci
ON customers (name COLLATE app_name_ci);

SELECT customer_id, name
FROM customers
WHERE name COLLATE app_name_ci = 'Nguyen An';
```

A nondeterministic collation allows strings with different representations to be treated as equivalent by ICU under the chosen rules. This can support case-insensitive comparisons or Unicode equivalence, but you must understand the consequences for uniqueness and supported operators. Some pattern-matching operations or operator classes have restrictions with nondeterministic collations; check the documentation for your exact PostgreSQL version before using `LIKE`, regex, or specialized indexes.

Another option is creating an expression index:

```sql
CREATE INDEX ix_customers_name_lower
ON customers (lower(name));

SELECT customer_id, name
FROM customers
WHERE lower(name) = lower('Nguyen An');
```

An expression index only supports matching expressions. If a query uses a different collation or normalization, that index may not be used as expected. `lower()` also does not replace full linguistic collation rules.

With ICU, locale data versions can change after OS or ICU library upgrades. PostgreSQL records the known collation version; when a version mismatch is detected, re-evaluate index ordering and validity, update version metadata per documentation, and rebuild affected indexes if needed. Do not ignore collation version mismatch warnings.

### 5.4. Oracle Database

Oracle supports binary and linguistic comparisons through NLS settings. In certain versions, `NLS_COMP` and `NLS_SORT` can control comparison semantics in a session. Example:

```sql
ALTER SESSION SET NLS_COMP = LINGUISTIC;
ALTER SESSION SET NLS_SORT = BINARY_CI;
```

`BINARY_CI` is an example for case-insensitive comparison; `BINARY_AI` can be used for both case- and accent-insensitive comparison in supported versions. Session settings can affect multiple statements on the connection, so manage connection pools and reset session state carefully.

To support queries using the same rule, you can create a function-based index on `NLSSORT`:

```sql
CREATE INDEX ix_customers_name_ci
ON customers (NLSSORT(name, 'NLS_SORT=BINARY_CI'));

SELECT customer_id, name
FROM customers
WHERE NLSSORT(name, 'NLS_SORT=BINARY_CI') =
      NLSSORT(:search_name, 'NLS_SORT=BINARY_CI');
```

The expression in the query must match the index expression so the optimizer can use the index. Syntax and semantics depend on version, NLS configuration, and enabled collation features. In Oracle versions with data-bound collations, evaluate declaring collation at the column or table level per application architecture instead of relying on inconsistent session settings.

## 6. String Normalization and Unicode

Collation and string normalization are related yet distinct concerns. Unicode allows a visible character to be represented either by a precomposed code point or by a base character plus a combining mark. For example, `é` can be represented as one code point or as `e` plus a combining acute accent.

Two strings can render identically yet have different code-point sequences. Some collations may consider them equivalent; binary comparisons typically distinguish them. Applications can choose NFC or NFKC normalization per business requirements, though NFKC can fold compatibility characters that an application wants to keep distinct. Never blindly apply compatibility normalization to all identifiers.

Recommended principles:

- Establish a single Unicode normalization standard at the application layer for identifier and search data.
- Avoid accent-insensitive collations for identifier keys if accents change business meaning.
- Test special characters, combining characters, locale-specific casing, and characters outside the BMP.
- Preserve the display value if needed; optionally store an extra normalized search key for querying.
- Ensure the exact same rule is applied on creation, duplicate checks, searching, and updates.

For example, if an application normalizes usernames by lowercasing in the service tier while the database uses a collation with different rules, the two layers may disagree on whether two usernames collide. Normalization rules must be clearly defined and tested across both layers.

## 7. Collation, LIKE, and String Search

Pattern matching behaves differently from equality comparison. `LIKE 'abc%'` has a fixed prefix; a B-tree can support a range scan under certain collations and operator classes. `LIKE '%abc'` has a leading wildcard, so a standard B-tree cannot easily identify a contiguous key range.

For case-insensitive search, pick a consistent approach:

- Use a case-insensitive collation on the column or expression if supported by the DBMS and semantically appropriate.
- Use `LOWER()`/`UPPER()` paired with an expression index or generated/computed column if the normalized expression is fixed.
- Use full-text or trigram indexes for word, phrase, or substring searches when the workload requires them.
- Verify collation and index eligibility for `LIKE`, `ILIKE`, or equivalent operators per DBMS.

PostgreSQL example with `ILIKE`:

```sql
SELECT customer_id, name
FROM customers
WHERE name ILIKE 'nguyen%';
```

`ILIKE` is PostgreSQL's case-insensitive pattern operator under the active locale. It does not automatically guarantee efficient B-tree index usage for every pattern. For prefix search, a suitable operator class may be required; for substring search like `'%nguyen%'`, the `pg_trgm` extension and a GIN/GiST index may fit better. Inspect the plan and measured results.

MySQL example with a case-insensitive collation:

```sql
SELECT customer_id, name
FROM customers
WHERE name LIKE 'nguyen%';
```

If the column has a `_ci` collation, pattern matching typically follows the column's collation. Index usability depends on pattern, collation, data type, and the optimizer. A leading wildcard generally eliminates B-tree range access.

## 8. Risks When Changing Collation

Changing collation can alter query results and data constraints. Before making a change, check these scenarios:

1. **New duplicate values:** two previously distinct strings may become equal under the new collation. A unique index or unique constraint might fail to rebuild.
2. **Changed sort order:** reports, pagination, and display ordering may shift.
3. **Changed query plans:** indexes may need rebuilding; a `COLLATE` expression can prevent queries from using existing indexes.
4. **Joins across columns:** two columns with mismatched collations can trigger errors, forced conversions, or higher comparison costs.
5. **Environment drift:** inconsistent collations or ICU/locale versions across production, staging, and developer machines can yield divergent results.
6. **DDL impact:** changing collation may require data conversion or index rebuilds, causing heavy I/O, log generation, locks, and deployment downtime.

For unique keys, check ahead of time for groups that might collide under the target collation. You can write a grouping query using the matching normalized expression to uncover conflicts before altering constraints. The check expression must mirror the target collation's exact semantics; simple `LOWER()` may miss linguistic equivalences.

## 9. Cost Measurement and Index Verification Workflow

When a string-comparison query is slow, follow this workflow:

1. **Clarify required semantics.** Determine sensitivity to case, accents, trailing whitespace, and Unicode variants.
2. **Inspect actual collations.** Check database, table, column, parameter, and expression collations. Check character sets and locale versions if relevant.
3. **Read the SQL.** Look for `COLLATE`, `LOWER`, `UPPER`, `CAST`, functions on columns, and implicit conversions.
4. **Read the execution plan.** Check index seek/range scan vs. scan, estimated rows, actual rows, lookups, sorts, and conversions.
5. **Measure resources.** Record elapsed time, CPU, logical/physical reads, rows compared, memory, and wait events.
6. **Design an appropriate fix.** Adjust column collation, expression, expression index, computed/generated column, or normalized search key.
7. **Test diverse representative data.** Include mixed case, accented/unaccented text, combining characters, long strings, and rare/common values.
8. **Re-measure under identical conditions.** Compare results, plans, latency, CPU, I/O, and write cost if indexes changed.
9. **Verify uniqueness and compatibility.** Confirm no data conflicts occur and results match business policy.
10. **Monitor post-deployment.** Watch query latency, index size, write throughput, comparison errors, and collation version warnings.

### Investigation Example

A customer name search endpoint slowed down after the application switched to case-insensitive search. Current SQL:

```sql
SELECT customer_id, name
FROM customers
WHERE LOWER(name) = LOWER(:name);
```

The execution plan shows a large table scan and elevated CPU. The existing B-tree index on `name` does not directly match `LOWER(name)`. The operations team can test an expression index or a normalized search column, then re-run the same dataset and parameters.

If business logic requires case-insensitive yet accent-sensitive matching, test pairs of names differing only in accents to confirm semantics. If the application wants to match both `Nguyen` and `Nguyễn`, that is a distinct accent-insensitive search policy; do not inadvertently apply that policy to unique keys or unrelated comparisons.

A successful outcome must prove three things: results conform to business rules, the execution plan uses an appropriate access path, and overall cost decreases under real workload.

## 10. Common Mistakes

- **Using one collation for every column:** display names, identifiers, emails, and tokens have different semantics.
- **Assuming case-insensitive also means accent-insensitive:** these are two separate properties.
- **Using `LOWER()` in every query:** can disable standard index use unless a matching expression index or normalized column exists.
- **Arbitrarily applying `COLLATE` directly to a column:** can make existing indexes unusable for the comparison expression.
- **Assuming binary collation is always dramatically faster:** actual differences must be measured; I/O and row counts often dominate in large queries.
- **Ignoring Unicode normalization:** visually identical strings can have different underlying representations.
- **Changing collation without checking unique keys:** previously distinct data may collide under the new rules.
- **Assuming all DBMSs treat whitespace identically:** PAD SPACE / NO PAD rules and comparison semantics vary.
- **Using inconsistent session collations:** connection pools can retain session state and cause varying results across connections.
- **Ignoring locale/ICU versions:** library upgrades can alter sort order and require index rebuilds.
- **Benchmarking with only a single string:** test across languages, accents, casing, lengths, and value frequencies.

## 11. Collation Design and Optimization Checklist

- [ ] Defined rules for case, accents, locale, Unicode, and whitespace per column category.
- [ ] Distinguished linguistic collations from binary comparisons and binary data types.
- [ ] Checked actual collations on columns, parameters, and query expressions.
- [ ] Confirmed filter predicates can use indexes with the same semantics.
- [ ] Checked for `LOWER`, `UPPER`, `COLLATE`, and implicit conversions in predicates.
- [ ] Evaluated expression indexes or normalized columns when searching by transformed keys.
- [ ] Verified impact on `ORDER BY`, `GROUP BY`, joins, `LIKE`, and unique constraints.
- [ ] Tested precomposed/combining Unicode, accents, casing, and special characters.
- [ ] Measured CPU, elapsed time, logical reads, execution plan, and index size before and after.
- [ ] Checked for duplicate data under the target collation prior to schema changes.
- [ ] Planned index rebuilds, DDL impact, rollback, and collation consistency across environments.
- [ ] Verified search results conform to business policy after deployment.

Collation defines how a database interprets and sorts strings; that choice affects search results, uniqueness, execution plans, and comparison cost. When case, accent, and locale rules are defined per data type and indexes are built to match query expressions, the system can preserve consistent semantics while avoiding unnecessary, expensive conversions.
