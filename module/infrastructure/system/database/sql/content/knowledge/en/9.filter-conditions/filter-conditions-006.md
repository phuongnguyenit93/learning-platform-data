# Comparing Strings by Case, Accents, and Collation Rules

When filtering text data in SQL, a seemingly simple condition:

```sql
SELECT id, display_name
FROM customers
WHERE display_name = 'cafe';
```

can return different results depending on the **database management system (DBMS)**, **data type**, **collation** of the column or expression, and sometimes even the **version** or **configuration**. Under one configuration, `'Cafe'` differs from `'cafe'`; under another, the two strings are considered equal. Likewise, `'cafe'` may be treated as equal to `'café'` if the comparison ignores accents.

This matters especially for Vietnamese data: personal names, addresses, search keywords, and identifiers all contain uppercase/lowercase letters and accented characters. This lesson explains how to understand string comparison semantics in `WHERE` filters, control case and accent sensitivity, use `COLLATE`, distinguish equality comparison from `LIKE` pattern matching, and handle differences across PostgreSQL, MySQL, SQL Server, SQLite, and other DBMSs.

## 1. Three questions to ask before comparing strings

Consider these pairs of strings:

| First string | Second string | Difference |
| --- | --- | --- |
| `'Cafe'` | `'cafe'` | Letter case |
| `'cafe'` | `'café'` | Diacritic on character |
| `'Hà Nội'` | `'Ha Noi'` | Vietnamese diacritics |
| `'Hòa'` | `'hòa'` | Case |
| `'abc'` | `'abc '` | Trailing whitespace |
| `'é'` as U+00E9 | `'e'` + combining acute U+0301 | Two Unicode encodings that may look identical |

Before writing `=`, `<>`, `LIKE`, or `ORDER BY`, determine:

1. **Is it case-sensitive?** Should a user searching `'an'` see `'An'` or `'AN'`?
2. **Is it accent-sensitive?** Should searching `'Ha Noi'` match `'Hà Nội'`?
3. **Which linguistic and character rules apply?** Are strings compared as exact character sequences or according to a specific language's alphabet rules?

There is no single answer right for every column. A user's display name may allow fuzzy/relaxed matching; a transaction code, token, or external identifier may require strict matching.

## 2. What is a collation?

A **collation** defines how a DBMS compares or sorts character strings under a specific set of rules. It can affect:

- **Equality:** is `'Cafe' = 'cafe'` considered true?
- **Sort order:** how does `ORDER BY name` order accented letters, upper/lowercase, and special characters?
- **Ordering comparisons:** how are `name < 'M'` or `name >= 'N'` interpreted?
- **Grouping/deduplication and uniqueness constraints:** in many DBMSs, strings considered equal by collation also impact `DISTINCT`, `GROUP BY`, and `UNIQUE`.
- **Certain pattern-matching operations:** depending on the DBMS, collation or operator-specific rules affect `LIKE` and similar searches.

Collation can be attached at the **database**, **schema**, **column**, **expression**, or **session** level, depending on the engine. The effective rule can be the result of multiple configuration layers.

### 2.1. Case-sensitive vs. case-insensitive

| Term | Common abbreviation | Meaning |
| --- | --- | --- |
| **Case-sensitive** | CS | Distinguishes uppercase and lowercase letters. |
| **Case-insensitive** | CI | Ignores certain case differences per collation rules. |

Illustration:

```text
Case-sensitive:
    'Cafe' = 'cafe'  → FALSE

Case-insensitive:
    'Cafe' = 'cafe'  → TRUE
```

The examples above describe **desired semantics**. SQL does not guarantee the same result across every DBMS without knowing the collation.

"Case-insensitive" is also not simply converting every character to ASCII lowercase. Some languages have special rules, such as `I`, `i`, and `İ` in Turkish. Outcomes can vary by locale and the collation's Unicode algorithm.

### 2.2. Accent-sensitive vs. accent-insensitive

| Term | Common abbreviation | Meaning |
| --- | --- | --- |
| **Accent-sensitive** | AS | Distinguishes diacritics considered meaningful by the collation. |
| **Accent-insensitive** | AI | Can treat differently accented variants as equivalent per collation rules. |

Example with an accent-insensitive collation:

```text
'cafe' = 'café'     → TRUE
'Ha Noi' = 'Hà Nội' → TRUE
```

Be cautious, however: **accent-insensitive does not mean every Vietnamese letter maps to its ASCII counterpart the way unaccented typing does**. For instance, `'đ'` and `'d'` can be treated as two distinct letters in some linguistic rules; equivalence must be verified against the specific collation.

### 2.3. Four common combinations

| Semantic configuration | Case | Accents | Example |
| --- | --- | --- | --- |
| CS + AS | Sensitive | Sensitive | `'Cafe'` differs from `'cafe'` and `'café'`. |
| CI + AS | Insensitive | Sensitive | `'Cafe'` equals `'cafe'`, but differs from `'café'`. |
| CS + AI | Sensitive | Insensitive | `'Cafe'` differs from `'cafe'`, yet may equal `'Café'`. |
| CI + AI | Insensitive | Insensitive | `'Cafe'`, `'cafe'`, and `'Café'` may be considered equal. |

This is a **conceptual model**, not a guarantee that every collation name in every DBMS offers all four variants or compares every character identically.

## 3. A running sample dataset

Suppose we have a customer table:

| id | display_name |
| ---: | --- |
| 1 | Cafe |
| 2 | cafe |
| 3 | Café |
| 4 | CAFÉ |
| 5 | Hà Nội |
| 6 | Ha Noi |
| 7 | Đà Nẵng |
| 8 | Da Nang |
| 9 | `NULL` |

On PostgreSQL, you can create the practice table in a test database:

```sql
CREATE TABLE search_demo (
    id INTEGER PRIMARY KEY,
    display_name VARCHAR(100)
);

INSERT INTO search_demo (id, display_name)
VALUES
    (1, 'Cafe'),
    (2, 'cafe'),
    (3, 'Café'),
    (4, 'CAFÉ'),
    (5, 'Hà Nội'),
    (6, 'Ha Noi'),
    (7, 'Đà Nẵng'),
    (8, 'Da Nang'),
    (9, NULL);
```

The queries below use this table for illustration. Results of text comparisons must always be read **under the active collation**. When illustrating specific behavior, this lesson specifies an explicit collation or condition instead of guessing default settings.

## 4. `=` and `<>` depend on comparison rules

The filter clause:

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name = 'cafe'
ORDER BY id;
```

does not state on its own "whether case or accents matter." The DBMS determines the rule from the collation of the expression, column, or corresponding settings.

If the collation is both case- and accent-sensitive, the sample data typically matches only row `id = 2`. If the collation ignores both, it can match `id = 1, 2, 3, 4`.

Similarly:

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name <> 'cafe';
```

also depends on collation. Strings considered equal to `'cafe'` under the active rules will **not** satisfy `<>`. Rows with `NULL` are not selected: `NULL <> 'cafe'` yields `UNKNOWN`, not `TRUE`.

### 4.1. NULL is an independent case

```sql
-- Cannot find rows with NULL display_name this way.
SELECT *
FROM search_demo
WHERE display_name = NULL;

-- Correct: find rows missing a name.
SELECT *
FROM search_demo
WHERE display_name IS NULL;
```

Collation does not turn `NULL` into an empty string or a special string. Checking presence or absence of a value must use `IS NULL` or `IS NOT NULL` as intended.

### 4.2. Why is comparison different from "fuzzy" search?

`=` asks whether two strings are **equal under the active collation**. It does not fix typos, tokenize words, or guarantee accent stripping. If a user types `'Hanoi'` and the stored value is `'Hà Nội'` (with a space), ignoring accents alone still will not resolve the whitespace difference.

Fuzzy search often requires separate steps: input normalization, word tokenization, full-text search, n-gram search, or string similarity algorithms. **Collation is one part of comparison**, not a replacement for an entire search system.

## 5. Specifying COLLATE inside a SQL expression

Many DBMSs let you choose a collation at the expression level:

```sql
SELECT ...
FROM ...
WHERE text_column COLLATE some_collation = 'value';
```

However, **collation names and where `COLLATE` syntax can appear vary** across PostgreSQL, MySQL, and SQL Server. You cannot write a single collation name that runs across all DBMSs.

A collation chosen in a query can override or take precedence over the column's default collation for that expression, according to DBMS rules. It does not alter the column definition for other queries.

### 5.1. PostgreSQL: exact sensitive comparison with the C collation

In PostgreSQL, the collation named `"C"` is one option for comparing/sorting strings using simple rules without case- or accent-folding:

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name COLLATE "C" = 'cafe'
ORDER BY id;
```

With the `VARCHAR` data above, the query matches row `id = 2`. `'Cafe'` differs from `'cafe'`, and `'Café'` differs from `'cafe'` in this example.

A direct check:

```sql
SELECT
    ('Cafe' COLLATE "C") = 'cafe' AS case_equal,
    ('cafe' COLLATE "C") = 'café' AS accent_equal;
-- case_equal = false
-- accent_equal = false
```

Using `"C"` to illustrate character sensitivity is **not synonymous with guaranteeing byte equivalence in every scenario**: data types (especially `CHAR(n)`), trailing spaces, Unicode representations, and normalization must still be evaluated separately when absolute matching is required.

### 5.2. PostgreSQL: case- and accent-insensitive ICU collation

PostgreSQL can create custom **ICU collations** if the installation supports ICU. The example below targets **PostgreSQL 12+ with ICU**, in a test environment and with appropriate collation-creation privileges:

```sql
CREATE COLLATION public.demo_ci_ai (
    provider = icu,
    locale = 'und-u-ks-level1',
    deterministic = false
);
```

Meaning of the options:

- `provider = icu`: uses ICU as the collation rule provider.
- `und-u-ks-level1`: uses the Unicode collation rule set at primary comparison strength, typically ignoring case and accent differences in basic examples.
- `deterministic = false`: allows PostgreSQL to treat byte-distinct strings that are equivalent under collation rules as equal.

Testing:

```sql
SELECT
    ('Cafe' COLLATE public.demo_ci_ai) = 'cafe'
        AS same_case_insensitive,
    ('cafe' COLLATE public.demo_ci_ai) = 'café'
        AS same_accent_insensitive;
-- Under the described ICU configuration: true, true.
```

Filtering the table:

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name COLLATE public.demo_ci_ai = 'cafe'
ORDER BY id;
-- Expected: ids 1, 2, 3, 4.
```

This is an **example collation**. Available locales, ICU capabilities, and per-character/language results depend on the environment. For real Vietnamese search, test critical pairs such as `'Đ'`/`'D'`, combining diacritics, and Unicode encodings before adopting a single system-wide collation.

Specifically, a standard PostgreSQL **deterministic collation** still performs a byte-level tiebreaker to decide equality for non-identical strings; setting the ICU strength alone is only part of what is needed for case/accent-insensitive `=`. That is why the example sets `deterministic = false`.

Operations like `LIKE`, pattern matching, and certain index types have varying support rules when combined with nondeterministic collations, depending on PostgreSQL version. Do not assume that because `=` works with this collation, every pattern operator supports it identically.

### 5.3. MySQL 8: the `ai_ci` and `as_cs` suffixes

For `utf8mb4` character data on **MySQL 8.0**, familiar collation names include:

- `utf8mb4_0900_ai_ci`: typically **accent-insensitive, case-insensitive**.
- `utf8mb4_0900_as_cs`: typically **accent-sensitive, case-sensitive**.

Example:

```sql
-- MySQL 8.0, assuming display_name uses character set utf8mb4.
SELECT id, display_name
FROM search_demo
WHERE display_name COLLATE utf8mb4_0900_ai_ci = 'cafe'
ORDER BY id;
-- With the sample data, may match Cafe, cafe, Café, CAFÉ.
```

Case- and accent-sensitive comparison:

```sql
-- MySQL 8.0, same utf8mb4 charset assumption.
SELECT id, display_name
FROM search_demo
WHERE display_name COLLATE utf8mb4_0900_as_cs = 'cafe'
ORDER BY id;
-- Expected to match only the 'cafe' row in the sample data.
```

**Note:** the collation must match the expression's **character set**. Applying a `utf8mb4` collation to a column with an incompatible charset can raise an error. The `0900` collation names belong to MySQL 8.0; do not copy them verbatim into MySQL 5.7 or MariaDB assuming support.

To inspect the current collation of a MySQL column:

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    character_set_name,
    collation_name
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'search_demo'
ORDER BY ordinal_position;
```

Default settings change across versions and database creation options. You cannot conclude MySQL always ignores case and accents for every column solely from the DBMS name.

### 5.4. SQL Server: CI/CS and AI/AS

SQL Server supports collations at the column and expression levels. Example using common collation names:

```sql
-- SQL Server, assuming table dbo.search_demo already exists.
SELECT id, display_name
FROM dbo.search_demo
WHERE display_name COLLATE Latin1_General_100_CI_AI = N'cafe'
ORDER BY id;
```

`CI_AI` specifies **case-insensitive and accent-insensitive** comparison under this collation's rules. The `N` prefix in `N'cafe'` produces an `nvarchar` Unicode literal when needed.

If you want both case- and accent-sensitive matching:

```sql
SELECT id, display_name
FROM dbo.search_demo
WHERE display_name COLLATE Latin1_General_100_CS_AS = N'cafe'
ORDER BY id;
```

Collation names also contain components for language family, version, or extra flags. In SQL Server, inspect database/column collations when explaining query results:

```sql
SELECT
    c.name AS column_name,
    c.collation_name
FROM sys.columns AS c
WHERE c.object_id = OBJECT_ID(N'dbo.search_demo');
```

When a column's `collation_name` is `NULL`, that column is likely not a character type; do not apply collation concepts to numeric, date, or binary columns.

### 5.5. SQLite: BINARY, NOCASE, and RTRIM

SQLite provides several built-in collations:

| Collation | General meaning |
| --- | --- |
| `BINARY` | Compares text byte sequences, subject to data type rules to keep in mind. |
| `NOCASE` | Case-insensitive for basic ASCII letters `A`–`Z`. |
| `RTRIM` | Compares while ignoring trailing ASCII space characters. |

Example:

```sql
-- SQLite:
SELECT
    'Cafe' = 'cafe' COLLATE BINARY AS exact_compare,
    'Cafe' = 'cafe' COLLATE NOCASE AS ascii_case_compare,
    'Á' = 'á' COLLATE NOCASE AS unicode_case_compare;
-- In default SQLite: 0, 1, 0.
```

`NOCASE` is **not a comprehensive Unicode matching mechanism**; it does not strip Vietnamese accents and does not fold case for non-ASCII Unicode letters by default. Full Vietnamese handling in SQLite may require the ICU extension, a custom collation, or a normalized search key generated by the application. Each option must be tested against actual rules.

One SQLite quirk: `LIKE` has its own comparison mechanism—by default usually ASCII case-insensitive—and **does not simply follow `COLLATE NOCASE` or `COLLATE BINARY`**. Distinguish `=` behavior from `LIKE`.

## 6. Using LOWER/UPPER for case-insensitive comparison

When you want explicit case-insensitive comparison, a common approach converts **both sides to the same case**:

```sql
SELECT id, display_name
FROM search_demo
WHERE LOWER(display_name) = LOWER('CAFE')
ORDER BY id;
```

In an environment whose post-`LOWER` comparison still distinguishes accents, this example finds `Cafe` and `cafe`; `Café` and `CAFÉ` remain different from `cafe` because accents do not vanish automatically.

### 6.1. LOWER does not mean accent stripping

| Input value | Conceptual result of LOWER | Are accents removed automatically? |
| --- | --- | --- |
| `Cafe` | `cafe` | No accents to remove. |
| `CAFÉ` | `café` | No. |
| `HÀ NỘI` | `hà nội` | No. |
| `ĐÀ NẴNG` | `đà nẵng` | No. |

How `LOWER` actually transforms characters also depends on the DBMS, locale, and Unicode library, especially for non-ASCII characters.

Do not treat `LOWER(name) = LOWER(?)` as a complete solution for every linguistic rule. It may not handle composed Unicode forms, special letter variants, or accent-stripping requirements.

### 6.2. If accent stripping is needed: handle it explicitly

On PostgreSQL, the `unaccent` extension provides a transform function that can strip many Latin diacritics. Using the extension requires appropriate privileges and setup:

```sql
-- PostgreSQL, in a test database if permitted:
CREATE EXTENSION IF NOT EXISTS unaccent;

SELECT
    LOWER(unaccent('Café')) AS normalized_one,
    LOWER(unaccent('CAFE')) AS normalized_two;
-- With common default mapping: cafe, cafe.
```

It can be used inside a condition:

```sql
SELECT id, display_name
FROM search_demo
WHERE LOWER(unaccent(display_name)) = LOWER(unaccent('cafe'))
ORDER BY id;
```

This is a **string-transformation strategy for search**, not a collation definition. `unaccent` uses the extension's mapping table and is not guaranteed to reproduce every desired Vietnamese transliteration, especially for letters with distinct linguistic roles. If used in production, understand its rules and test on real data.

### 6.3. Do not force every comparison through LOWER

Writing `LOWER(column) = LOWER(?)` can prevent the DBMS from **using a regular B-tree index on the raw column** for that condition, or require an index on the transformed expression.

PostgreSQL example:

```sql
CREATE INDEX idx_search_demo_lower_name
ON search_demo (LOWER(display_name));
```

Then the query:

```sql
SELECT id, display_name
FROM search_demo
WHERE LOWER(display_name) = LOWER('CAFE');
```

may be considered by the optimizer for using the expression index if statistics and conditions align. There is no guarantee it will **always** use the index; small tables may still be scanned sequentially.

If the business requires frequent case- and accent-insensitive search, consider **an appropriate collation or a normalized search-key column/expression** with consistent generation and indexing, instead of scattering different function calls across every query.

## 7. LIKE, ILIKE, and pattern matching under collation effects

The `=` operator compares **whole strings** under the active semantics; `LIKE` checks **patterns** with wildcards:

- `%`: matches a substring of 0 or more characters.
- `_`: matches one character unit per the DBMS's semantics.

Example:

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name LIKE 'Ca%';
```

Whether the query finds `Cafe`, `cafe`, `Café`, or `CAFÉ` depends on **the operator's and DBMS's collation rules**. There is no single rule across all dialects.

### 7.1. PostgreSQL: LIKE and ILIKE

PostgreSQL provides two commonly used operators:

- `LIKE`: pattern matching with case handling governed by DBMS semantics and collation.
- `ILIKE`: a PostgreSQL-specific extension for case-insensitive pattern matching under the active locale.

Example:

```sql
-- PostgreSQL, with a typical accent-sensitive collation:
SELECT id, display_name
FROM search_demo
WHERE display_name ILIKE 'caf%'
ORDER BY id;
```

The pattern `'caf%'` requires starting with characters matching `c`, `a`, `f` and allows anything after, so the example can match `Cafe`, `cafe`, `Café`, and `CAFÉ`. The accented `é` at the end falls inside the `%` portion—this is not proof that `ILIKE` **strips accents**.

Test a pattern that forces matching the `e` explicitly:

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name ILIKE 'cafe'
ORDER BY id;
```

Under typical accent-sensitive collations, `Café` does not match `'cafe'`. **ILIKE primarily handles case-insensitivity; it does not replace an accent-insensitive collation by default.**

Note: pattern operators may have specific limitations with nondeterministic ICU collations depending on PostgreSQL version. If you created `demo_ci_ai` in section 5.2, do not assume every `LIKE`/`ILIKE` operation supports it and returns the same match set as `=`.

### 7.2. MySQL and SQL Server: LIKE typically respects collation

In MySQL and SQL Server, `LIKE` is usually directly affected by the character expression's collation. For example, a `CI_AI` collation can make:

```sql
-- SQL Server; illustrative example with an NVARCHAR column.
SELECT id, display_name
FROM dbo.search_demo
WHERE display_name COLLATE Latin1_General_100_CI_AI LIKE N'cafe%';
```

match case and accent variants deemed equivalent by that collation within the `cafe` portion of the pattern.

Remember `LIKE` is still **pattern matching**: `%` and `_` have special meaning and are not ordinary text characters unless escaped per DBMS syntax.

### 7.3. SQLite: LIKE has its own rules

In default SQLite:

```sql
SELECT
    'Cafe' LIKE 'cafe' AS ascii_case_match,
    'Café' LIKE 'café' AS unicode_case_match;
```

`LIKE` is usually case-insensitive for ASCII, yet does not perform full case folding for all Unicode characters such as accented letters. This can differ from `=` with a specific collation. When using the ICU extension or replacing the `LIKE` function, behavior can change.

### 7.4. Patterns starting with % can be expensive

`LIKE 'caf%'` can sometimes be optimized using a suitable index; `LIKE '%caf%'` typically cannot use a regular B-tree index efficiently because the pattern lacks a fixed prefix.

For substring search on large datasets, consider dedicated mechanisms such as PostgreSQL trigram indexes (`pg_trgm`), full-text search, or a dedicated search engine. **Ignoring case/accents** and **fast substring matching** are two separate design decisions.

## 8. Unicode: strings that look alike are not always identical

Unicode allows some characters to have **multiple representations**. For example, `é` can be encoded as:

- **NFC/composed:** a single code point `U+00E9`.
- **Decomposed:** two code points `U+0065` (letter `e`) and `U+0301` (combining acute accent).

When displayed, both strings usually look identical:

```text
NFC:  U+00E9
NFD:  U+0065 U+0301
```

Yet the code point sequences and UTF-8 byte sequences **differ**. A binary/exact comparison may treat them as unequal. Some Unicode collation rules treat them as canonically equivalent, though support levels and conditions vary by DBMS.

### 8.1. What is Unicode normalization?

Common normalization forms:

| Form | General meaning |
| --- | --- |
| **NFC** | Canonical composition where possible. |
| **NFD** | Canonical decomposition. |
| **NFKC** | Compatibility composition, which may alter certain presentational distinctions. |
| **NFKD** | Compatibility decomposition. |

If a system matches strings entered from multiple sources, you can adopt a Unicode normalization convention **at write time or when building search keys**.

**Do not blindly apply NFKC/NFKD to all data** if compatibility variants carry business meaning. Likewise, Unicode normalization **does not mean stripping accents**; the purpose of NFC/NFD is to bring canonically equivalent representations to a consistent form, not to turn `'café'` into `'cafe'`.

### 8.2. Example checking character codes in Java

In a Java application, you can normalize proactively before generating a search key:

```java
import java.text.Normalizer;
import java.util.Locale;

public class SearchKeyExample {
    public static String canonicalKey(String input) {
        if (input == null) {
            return null;
        }
        return Normalizer.normalize(input, Normalizer.Form.NFC)
                         .toLowerCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        String composed = "\u00E9";     // é: U+00E9
        String decomposed = "e\u0301"; // e + combining acute accent

        System.out.println(composed.equals(decomposed));
        // false

        System.out.println(
            canonicalKey(composed).equals(canonicalKey(decomposed))
        );
        // true
    }
}
```

`Locale.ROOT` avoids accidentally picking up the machine's default locale when creating simple canonical keys; it **does not supply all linguistic comparison rules**. The example above normalizes two encodings of the same letter `é`, **without stripping accents**, so `'é'` and `'e'` still do not produce the same key.

If accent-insensitive search is desired, add an explicit policy: ICU rules, `unaccent`, or a well-defined converter tested against Vietnamese.

## 9. Comparison vs. sorting: ORDER BY is affected by collation

`COLLATE` does not only impact `WHERE`. It can also change **ordering** when using `ORDER BY`:

```sql
-- PostgreSQL:
SELECT id, display_name
FROM search_demo
WHERE display_name IS NOT NULL
ORDER BY display_name COLLATE "C", id;
```

A language-aware collation may sort `a`, `á`, `à`, and `A` close together, whereas `"C"` collation generally follows byte-value order and yields results that differ from dictionary intuition.

For Vietnamese data, the desired sort order may rely on Vietnamese sorting rules from ICU or business requirements. Never take `ORDER BY` output from a server configured for a different locale and treat it as the standard order for Vietnamese names.

### 9.1. Equality comparison and sort order are not always identical

A collation can consider two strings equal at one strength level, or apply tie-breaking rules during sorting. Exact behavior depends on the DBMS and whether the collation is deterministic.

When sorting by a column with many collation-equivalent values, add an identifier key as a secondary sort criterion:

```sql
SELECT id, display_name
FROM search_demo
ORDER BY display_name, id;
```

This defines a deterministic tie-breaker for rows tied on `display_name`, which is critical for pagination. `NULL` placement rules also vary across DBMSs; for stability, specify it explicitly using supported syntax.

### 9.2. Greater-than and less-than operators also use collation rules

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name >= 'M'
ORDER BY display_name;
```

This condition cannot simply be interpreted as comparing the byte value of the first character if the collation carries linguistic rules. When using string ranges for pagination or alphabetical bucketing, determine the exact collation.

## 10. DISTINCT, GROUP BY, and UNIQUE can change with collation

An easily overlooked issue: choosing a collation does not merely "return more search matches"; it can alter **what counts as a duplicate** string.

### 10.1. DISTINCT

```sql
SELECT DISTINCT display_name
FROM search_demo;
```

If equality under the active collation treats `'Cafe'`, `'cafe'`, and `'Café'` as equivalent, `DISTINCT` can collapse those rows together. Under a case- and accent-sensitive collation, they remain three distinct values.

When applying a specific collation in PostgreSQL:

```sql
SELECT DISTINCT display_name COLLATE public.demo_ci_ai AS name_group
FROM search_demo
WHERE display_name IS NOT NULL;
```

the query can group equivalent strings according to `demo_ci_ai`. **Which representative text value gets displayed when distinct spellings collapse should not be relied upon as a stable identifier** without an explicit selection rule.

### 10.2. GROUP BY

```sql
SELECT display_name, COUNT(*) AS occurrences
FROM search_demo
GROUP BY display_name
ORDER BY display_name;
```

Depending on collation, case and accent variants may share one group or fall into separate groups. If a report aggregates by normalized name, state the **grouping rule** explicitly. For example, "counting all spellings of Cafe/Café as one item" is a business decision, not something guaranteed automatically by `GROUP BY` syntax.

### 10.3. UNIQUE and identifiers

Suppose an accounts table has a constraint:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE
);
```

If the collation used to enforce uniqueness treats `'Alice'` and `'alice'` as equal, the DBMS may reject inserting both as separate usernames. Under a case-sensitive collation, both can be accepted.

Decide this **before designing UNIQUE**:

- Are usernames case-sensitive?
- Does email require application-specific rules?
- Are display names allowed to collide even if accents differ?
- If the rule changes later, will existing records become key collisions?

**Do not use accent-insensitive collations for all identifiers.** Two distinct Vietnamese names can become technically colliding if accent-folding rules are too broad. For tokens, transaction codes, signatures, or keys requiring strict character matching, use a comparison policy suited to identifiers, not default linguistic rules.

## 11. Whitespace, CHAR, and differences beyond case/accents

Collation is not the only factor governing string comparison.

### 11.1. Leading and trailing whitespace

Example:

```text
'abc'
'abc '
' abc'
```

These values differ in whitespace. Yet some DBMSs and collations have **padding/trailing-space** rules where `'abc'` and `'abc '` count as equal in certain comparisons, while other systems distinguish them.

Check by **data type** (`CHAR(n)`, `VARCHAR(n)`, Unicode types), collation, and specific operator. `CHAR(n)` often exhibits notable space-padding behavior.

If business logic calls for ignoring leading/trailing spaces, apply `TRIM` intentionally:

```sql
SELECT id, display_name
FROM search_demo
WHERE TRIM(display_name) = 'cafe';
```

`TRIM` does not replace collation, does not strip accents, and does not guarantee removing every special Unicode whitespace character. Clean data typically also requires consistent normalization on write.

### 11.2. Punctuation and special characters

Some collations have varying sensitivity levels for punctuation, whitespace characters, character width (*width sensitivity*), or Kana characters, depending on language/DBMS.

For example, `'co-op'` and `'coop'` may sort near each other or follow special punctuation rules; you cannot infer equality solely from a `CI_AI` label without inspecting the collation's details.

### 11.3. Length and data types

`VARCHAR`, `NVARCHAR`, `CHAR`, or binary data can compare differently. When a condition must guarantee **byte-for-byte exactness**, evaluate binary types, encoding, length, and normalized data rather than merely slapping on a "binary" collation and assuming all SQL padding or type behaviors vanish.

## 12. Impact on indexes and query performance

Example of an indexed column:

```sql
-- PostgreSQL: standard index on the column.
CREATE INDEX idx_search_demo_name
ON search_demo (display_name);
```

A condition using the raw column and a comparison matching the index order can optimize well:

```sql
SELECT id
FROM search_demo
WHERE display_name = 'cafe';
```

But if the query changes to:

```sql
SELECT id
FROM search_demo
WHERE LOWER(display_name) = LOWER('cafe');
```

the index on the **raw value** does not necessarily support `LOWER(display_name)` directly. PostgreSQL can use an expression index as shown in section 6.3.

Likewise, if you switch collation directly inside `WHERE`:

```sql
-- PostgreSQL with the created demo_ci_ai collation:
SELECT id
FROM search_demo
WHERE display_name COLLATE public.demo_ci_ai = 'cafe';
```

the DBMS may need an **index matching the new collation** to support the query efficiently. Do not assume an index built under the default collation offers the same optimization for a custom collation.

### 12.1. Collation-specific indexes

In PostgreSQL, you can specify a collation on an index key:

```sql
CREATE INDEX idx_search_demo_name_ci_ai
ON search_demo (display_name COLLATE public.demo_ci_ai);
```

This helps when the application frequently filters using that rule. Even so, operator type, PostgreSQL version support, and data selectivity determine the actual execution plan.

### 12.2. When should you have a dedicated search column?

If users frequently search Vietnamese names in multiple variants, a schema design can include:

```text
display_name      = "Hà Nội"     (kept unchanged for display)
search_name_key   = "ha noi"     (search key normalized by the application)
```

Key generation steps can include NFC normalization, case conversion, and well-defined accent and whitespace rules. Ensure:

1. The key is generated **consistently** whenever data is inserted or updated.
2. Search keywords pass through the **exact same rules**.
3. The key column has an index suited to the search type.
4. If the rule set changes, the system has a strategy to rebuild search keys.

Never use an unaccented search key in place of the display value or as a unique identifier if the original data must distinguish different names.

### 12.3. Optimize only after defining the right semantics

Do not switch from accent-sensitive to accent-insensitive comparison merely because a query looks faster, and do not add `LOWER`/`unaccent` before knowing the business requirement. Choose the **right comparison semantics first**, then evaluate indexes and execution plans.

On PostgreSQL, check with `EXPLAIN` in an authorized environment; on SQL Server/MySQL, use the corresponding execution plan tools. Consider actual data, collation, filter conditions, and statistics when evaluating performance.

## 13. How to inspect the active collation

When an `=` or `LIKE` condition yields surprising results, inspect the **column collation and database settings**, not just the SQL statement.

### 13.1. MySQL: INFORMATION_SCHEMA.COLUMNS

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    character_set_name,
    collation_name
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'search_demo';
```

You can inspect supported MySQL collations:

```sql
SHOW COLLATION LIKE 'utf8mb4%';
```

### 13.2. PostgreSQL: INFORMATION_SCHEMA and catalog

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    collation_name
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'search_demo';
```

In PostgreSQL, `collation_name` in `information_schema.columns` can be `NULL` when the column uses the **default collation**. Thus `NULL` here does not mean "the column ignores collation rules."

To list available collations in PostgreSQL:

```sql
SELECT
    collname,
    collprovider,
    collisdeterministic
FROM pg_catalog.pg_collation
ORDER BY collname;
```

`pg_catalog` is PostgreSQL-specific, not portable SQL. Exact metadata values and supported columns depend on DBMS version.

### 13.3. SQL Server: sys.columns

```sql
SELECT
    c.name AS column_name,
    c.collation_name
FROM sys.columns AS c
WHERE c.object_id = OBJECT_ID(N'dbo.search_demo');
```

In SQL Server, you can inspect the current database's collation:

```sql
SELECT DATABASEPROPERTYEX(DB_NAME(), 'Collation') AS database_collation;
```

When comparing two columns with different collations, SQL Server may require an explicit `COLLATE` clause to resolve a collation conflict. Apply the rule appropriate for the business requirement instead of arbitrarily forcing both sides to a random collation just to silence the error.

### 13.4. SQLite

SQLite lacks an `INFORMATION_SCHEMA` view equivalent to PostgreSQL/MySQL. Collations can be declared in column definitions or applied in expressions, and custom collations can be registered by the application. When inspecting a schema, you can query:

```sql
-- SQLite:
SELECT name, sql
FROM sqlite_schema
WHERE type = 'table'
  AND name = 'search_demo';
```

Do not infer comprehensive Vietnamese comparison support in SQLite from the name `NOCASE`; Unicode behavior must be tested against the exact build or extension in use.

## 14. Designing for real-world requirements

### 14.1. Display names

**Goal:** store `'Nguyễn Văn An'` intact while letting users type `'nguyễn'` and still find it.

Options include:

- A collation or search engine suited for Vietnamese.
- A search column normalized under consistent rules.
- `LOWER` for case handling if that alone satisfies requirements.

Do not overwrite the display value to lowercase or strip its accents just to make search easier. Display values and search keys serve different purposes.

### 14.2. Unaccented address search

**Goal:** find `'Hà Nội'` when entering `'Ha Noi'`.

Using `LOWER` alone is insufficient because `'Hà'` and `'Ha'` differ in accents. You need a suitable accent-insensitive collation or a controlled accent-stripping rule.

Also test `'Đà Nẵng'` / `'Da Nang'`, because collations may handle `Đ/đ` differently from tone marks and circumflexes. Never promise that a generic unaccent configuration automatically converts every Vietnamese string to the ASCII letters users expect.

### 14.3. Identifiers and tokens

**Goal:** match an external code requiring exactness.

Specify the allowed character set, any protocol-mandated normalization, data type, length, and exact comparison method. An accent-insensitive/case-insensitive collation can cause two genuinely distinct codes to collide unexpectedly.

For example, `'Ab12'` and `'ab12'` may be two separate codes under an integration contract; applying a CI collation to that column would break identifier integrity.

### 14.4. Email and username

There is no single right answer for every system:

- Usernames may be designed to be case-insensitive.
- Emails have domain rules, mailbox rules, and product-specific policies; do not blindly fold every address into one form assuming canonical equivalence everywhere.
- Accent-insensitive usernames may seem convenient for users yet risk colliding distinct names.

Design normalization rules and **uniqueness constraints** together; a query filter `WHERE LOWER(...)` alone is not enough to prevent duplicates at write time.

### 14.5. Search and pagination

If users sort by name, apply a collation fitting the target language, and add a stable secondary key for pagination:

```sql
SELECT id, display_name
FROM search_demo
ORDER BY display_name, id;
```

If each user expects sorting in their own language, evaluate per-query/locale collation support and index costs. Do not expect a single index to maintain every distinct collation sort order simultaneously.

## 15. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Assuming `=` is always case-sensitive | Results depend on collation | Check column/expression collation. |
| Assuming `LOWER` strips accents | `LOWER` primarily converts letter case | Use explicit accent-stripping rules if truly needed. |
| Assuming `ILIKE` always strips accents | PostgreSQL `ILIKE` is for case-insensitive pattern matching | Separate case sensitivity from accent sensitivity when designing queries. |
| Using SQLite `NOCASE` for all Unicode characters | Default `NOCASE` handles mainly ASCII | Consider ICU/custom collation or a search key. |
| Copying `utf8mb4_0900_ai_ci` to other DBMSs | That collation name is specific to MySQL 8 | Use a collation supported by the target DBMS. |
| Comparing visually identical Unicode strings with different encodings | NFC/NFD can differ in code points | Pick a normalization rule if required by the domain. |
| Ignoring `NULL` | `NULL = 'abc'` is `UNKNOWN` | Use `IS NULL` or `IS NOT NULL`. |
| Using an accent-insensitive collation for identifiers | Can merge two distinct codes | Apply strict comparison policies appropriate for identifiers. |
| Adding `LOWER(column)` and assuming the old index stays optimal | Wrapping in a function changes the lookup key | Use a matching expression/collation index and inspect the plan. |
| Using `LIKE '%term%'` on large tables without checking | Leading-wildcard patterns rarely use standard B-trees | Consider trigram indexes or full-text search. |
| Changing the collation of a `UNIQUE` column without checking data | Previously distinct strings may become equivalent | Audit existing data and collisions before migration. |

## 16. Practice exercises

The hands-on statements below use the `search_demo` table from section 3 on PostgreSQL. Parts using ICU or extensions require a PostgreSQL environment with those features and permissions enabled.

### Exercise 1. Exact case and accent filtering

**Requirement:** Select only rows where `display_name` equals `'cafe'` under the `"C"` rule.

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name COLLATE "C" = 'cafe'
ORDER BY id;
```

**Expected result:** `id = 2`.

### Exercise 2. Case-insensitive while still accent-sensitive

**Requirement:** Find `Cafe` and `cafe` using `LOWER`.

```sql
SELECT id, display_name
FROM search_demo
WHERE LOWER(display_name) = LOWER('CAFE')
ORDER BY id;
```

**In a typical accent-sensitive environment:** `id = 1, 2`. `Café` still differs because the acute accent is not removed.

### Exercise 3. Finding accented variants with an ICU collation

After creating `public.demo_ci_ai` as in section 5.2:

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name COLLATE public.demo_ci_ai = 'cafe'
ORDER BY id;
```

**Expected result:** `id = 1, 2, 3, 4` for the sample strings under the described ICU configuration.

**Question:** Should this collation be used to verify secret tokens? **No**, if the protocol requires exact character-by-character matching.

### Exercise 4. Finding names starting with "caf", case-insensitively

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name ILIKE 'caf%'
ORDER BY id;
```

**In PostgreSQL with a standard collation:** `Cafe`, `cafe`, `Café`, and `CAFÉ` can all match, because the accented character follows `caf` and is consumed by `%`.

**Question:** Does this result prove `ILIKE` ignores accents? **No.** Try the pattern `'cafe'` without `%` to see the difference.

### Exercise 5. Finding missing values

```sql
SELECT id, display_name
FROM search_demo
WHERE display_name IS NULL;
```

**Expected result:** `id = 9`. Collation does not affect the meaning of `IS NULL`.

### Exercise 6. Distinguishing row count from group count

```sql
-- Number of rows with non-NULL names:
SELECT COUNT(*) AS total_named
FROM search_demo
WHERE display_name IS NOT NULL;

-- Number of groups after applying the demo_ci_ai collation:
SELECT COUNT(*) AS number_of_groups
FROM (
    SELECT DISTINCT display_name COLLATE public.demo_ci_ai AS value
    FROM search_demo
    WHERE display_name IS NOT NULL
) AS distinct_names;
```

**Question:** Why can the group count be smaller than the row count? Because the collation can treat multiple strings differing in case/accents as equivalent. Do not predict an exact group count for all Vietnamese names before testing your environment's ICU rules.

### Exercise 7. Testing Unicode NFC/NFD

In Java, create the two strings `"\u00E9"` and `"e\u0301"`. Compare them using `String.equals` before and after `Normalizer.normalize(..., NFC)`.

**Expected result:** before normalization, the two strings differ at the code-point level; after NFC, they share the same representation in this example. That process **does not** turn `é` into `e`.

### Exercise 8. Choosing policies for two columns

Given an application table with:

```text
display_name = accented display name
external_code = code from partner system
```

**Question:** If users searching `'Ha Noi'` expect to find `'Hà Nội'`, while `'Ab12'` and `'ab12'` are two distinct codes, should you apply one shared case- and accent-insensitive collation to every column?

**Answer hint:** No. `display_name` may need a search key or collation tailored to Vietnamese name lookup; `external_code` needs a comparison policy matching the partner's identifier rules. Each column must be configured and tested for its specific purpose.

## 17. Quick reference query patterns

| Goal | Example | Notes |
| --- | --- | --- |
| Compare using default collation | `WHERE name = 'cafe'` | Result depends on column/DBMS. |
| Sensitive comparison with PostgreSQL C collation | `WHERE name COLLATE "C" = 'cafe'` | Good for illustrating simple comparison; does not replace byte-level rules for all types. |
| Case-insensitive comparison with a function | `WHERE LOWER(name) = LOWER('cafe')` | Does not strip accents; may need an expression index. |
| Case-insensitive pattern matching on PostgreSQL | `WHERE name ILIKE 'caf%'` | Does not strip accents by default. |
| Ignore case and accents with PostgreSQL ICU | `WHERE name COLLATE public.demo_ci_ai = 'cafe'` | Requires creating a nondeterministic collation with ICU. |
| MySQL 8 case- and accent-insensitive | `WHERE name COLLATE utf8mb4_0900_ai_ci = 'cafe'` | Column/expression must use a compatible charset. |
| SQL Server case- and accent-insensitive | `WHERE name COLLATE Latin1_General_100_CI_AI = N'cafe'` | SQL Server-specific collation name. |
| SQLite ASCII case-insensitive | `WHERE name = 'cafe' COLLATE NOCASE` | Does not fully handle Vietnamese Unicode. |
| Check missing values | `WHERE name IS NULL` | Do not use `name = NULL`. |
| Strip leading/trailing whitespace before comparing | `WHERE TRIM(name) = 'cafe'` | Does not strip accents; watch function overhead. |
| Prefix filter | `WHERE name LIKE 'caf%'` | Case/accent behavior depends on DBMS/collation. |
| Stable sorting | `ORDER BY name, id` | Specify collation and tie-breaker key. |

To write reliable string conditions, **define what "equal" means before choosing syntax**. Accented data, letter case, and Unicode representations need explicit policies. Collation governs many comparison and sorting rules; `LOWER`/`UPPER` solve only part of the problem; `LIKE`/`ILIKE` have their own semantics; and DBMS support is not uniform. Keeping storage, queries, `UNIQUE` constraints, and indexes aligned prevents subtle name-filtering bugs that are notoriously hard to spot.
