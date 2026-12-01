# Testing Unicode, Collations, and Accented Identifiers

## 1. Why Must Unicode Data Be Tested Across Multiple Layers?

An application may render the name "Nguyễn Thị Ánh" properly on screen yet still suffer bugs in search, sorting, unique keys, or joining data between two tables.

Common scenarios:

- A user enters an accented character in precomposed Unicode form, while legacy data uses a base character plus combining marks.
- Two names look identical yet have different code point sequences.
- Search is case-insensitive on one database yet case-sensitive on another.
- A column uses an accent-insensitive collation, causing two distinct values to be treated as equal and collide on a unique constraint.
- Emoji characters get truncated or replaced by replacement characters due to incompatible charsets or drivers.
- Accented table or column names work on one DBMS yet fail across migrations or different tooling.
- Queries sort Vietnamese names in an order that does not match product requirements.

These issues go beyond fonts. You must separate **encoding**, **Unicode normalization**, **collation**, **how the application binds data**, and **SQL identifier rules**.

This lesson focuses on testing and debugging Unicode issues in Database SQL, using Java/JDBC for application examples and comparing PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.

## 2. Five Concepts That Must Not Be Conflated

| Concept | Question Answered | Example |
| --- | --- | --- |
| Encoding/character set | How are bytes decoded into characters? | UTF-8, UTF-16 |
| Unicode normalization | How are equivalent strings represented uniformly? | NFC, NFD |
| Collation | Under which rules are strings compared and sorted? | Case-insensitive, accent-sensitive |
| Identifier rules | How are table/column names parsed, quoted, and cased? | CustomerName, "CustomerName" |
| Application mapping | How do Java, driver, and DB send/receive strings? | String, setString, setNString |

A column can store UTF-8 perfectly and still search unexpectedly due to collation. A collation may ignore accent differences during comparison yet never rewrite stored NFD data to NFC. Quoting identifiers helps the parser accept special characters in column names, yet does not fix encoding errors in data values.

**When debugging, pinpoint which layer is wrong before changing schemas or data.**

## 3. Unicode: Characters Are Not Bytes

Unicode assigns numeric codes to characters across writing systems. A **code point** is written as `U+....`.

Examples:

| Character | Code point |
| --- | --- |
| A | U+0041 |
| á | U+00E1 |
| đ | U+0111 |
| ắ | U+1EAF |
| 😀 | U+1F600 |

A code point is not one byte. UTF-8 uses 1 to 4 bytes per code point; UTF-16 uses one or two 16-bit code units.

One visible character can consist of multiple code points. For instance, an accented letter can be represented as one precomposed code point or a base letter plus combining marks.

### 3.1. Code Points and Grapheme Clusters

Users perceive a visible character, or **grapheme cluster**, whereas the computer may see multiple code points.

For example, `ắ` can be:

- One code point `U+1EAF`.
- Letter `a` (`U+0061`) + combining breve (`U+0306`) + combining acute (`U+0301`).

Two strings can render identically while having different code point counts and byte lengths.

Emoji can also combine multiple code points via variation selectors, skin tone modifiers, or zero-width joiners. Never count user-visible characters by counting bytes or UTF-16 units.

### 3.2. Length Depends on the Unit of Measurement

| Unit | What It Measures |
| --- | --- |
| Byte length | Encoded storage size |
| UTF-16 code unit | Storage unit in Java String |
| Unicode code point | Unicode scalar value |
| Grapheme cluster | Unit closest to what the user sees as a character |

A `VARCHAR` column limit may be interpreted in characters or bytes depending on the DBMS, data type, and configuration. Never use `String.length()` in Java directly as the column limit across all database engines.

## 4. Java String and UTF-16

Java `String` represents text in UTF-16. Its `length()` method returns the number of UTF-16 code units, not code points or user-perceived characters.

Example:

```java
String text = "A😀";

System.out.println(text.length()); // 3 UTF-16 code units
System.out.println(
    text.codePointCount(0, text.length())
); // 2 code points
```

`A` uses one code unit; an emoji outside the Basic Multilingual Plane uses a surrogate pair of two code units.

### 4.1. Iterating by Code Point

```java
String text = "A😀";

for (int offset = 0; offset < text.length();) {
    int codePoint = text.codePointAt(offset);

    System.out.printf("U+%04X%n", codePoint);

    offset += Character.charCount(codePoint);
}
```

Never iterate `char` values assuming each `char` is a complete Unicode character.

### 4.2. Counting Grapheme Clusters

When a UI limits user-perceived characters, even code points may not suffice. One grapheme cluster can contain multiple code points.

Java includes `BreakIterator` in the standard library; for newer or complex Unicode segmentation rules, check JDK support or use `ICU4J`.

### 4.3. Do Not Truncate Arbitrarily by Char Index

```java
String clipped = text.substring(0, 2);
```

can slice right through a surrogate pair or between a base letter and its combining mark. The result can be malformed Unicode or unexpected display output.

If truncation is necessary, define whether the limit is in bytes, code points, or grapheme clusters and avoid splitting inside an encoding unit.

## 5. Unicode Normalization: NFC, NFD, NFKC, and NFKD

Unicode allows certain visually identical characters to have multiple representations.

- `NFC` canonically composes sequences into precomposed characters where defined.
- `NFD` decomposes characters into base characters and combining marks.
- `NFKC`/`NFKD` also apply compatibility equivalence mappings, which can alter character forms more broadly.

### 5.1. Vietnamese Example

The letter `ắ`:

- Precomposed form: `U+1EAF`.
- Decomposed form: `U+0061 + U+0306 + U+0301`.

Both render identically, yet binary comparisons treat them as different.

### 5.2. NFC Normalization in Java

```java
import java.text.Normalizer;

String input = "a\u0306\u0301";

String normalized = Normalizer.normalize(
    input,
    Normalizer.Form.NFC
);
```

After NFC normalization, the string is converted to its precomposed form whenever Unicode defines the corresponding composition.

### 5.3. NFD Normalization

```java
String decomposed = Normalizer.normalize(
    "ắ",
    Normalizer.Form.NFD
);
```

NFD is useful for certain analysis or search pipelines, though you should not store everything in NFD by default. Pick one canonical form across the application and test whether drivers/databases preserve it intact.

### 5.4. NFKC/NFKD Can Alter Meaning

Compatibility forms merge visually similar or presentationally equivalent characters, such as full-width/half-width forms or compatibility symbols.

Do not run `NFKC` as a blanket "clean all strings" step without explicit requirements. It can erase meaningful distinctions in identifiers, legal documents, or user content.

### 5.5. Normalization Is Not Accent Stripping

NFC/NFD resolve canonical Unicode equivalence. They do not turn `ấ` into `a`, nor do they define accent-insensitive search.

Normalization and accent-insensitive comparison are two separate tasks.

## 6. Vietnamese: Tone Marks, Diacritics, and the Letter đ

Vietnamese applies tone marks and diacritics to vowels. For instance, `a, á, à, ả, ã, ạ, ă, â` are all distinct characters in content.

The letter `đ`/`Đ` also needs attention:

- `đ` is `U+0111`.
- `d` is `U+0064`.
- `Đ` is `U+0110`.
- `D` is `U+0044`.

`đ` is not the letter `d` plus a standard combining mark. Therefore an algorithm that merely strips combining marks after NFD will fail to convert `đ` into `d`.

### 6.1. "Accent-Insensitive Search" Is a Product Policy

A product may want searching `Nguyen` to match `Nguyễn`, but that does not mean every Vietnamese column should use an accent-insensitive collation.

Decide per feature:

- Display names: preserve exact accents and user-entered form.
- Login/email: follow field-specific canonicalization rules.
- Name search: may support accent-insensitive matching if required by the product.
- Legal codes or official names: never strip accents when matching identifiers.
- Unique keys: specify explicitly which spellings count as duplicates.

### 6.2. Do Not Strip All Accents Blindly for Keys

A transformation like:

```java
String key = Normalizer.normalize(
    name, Normalizer.Form.NFD
).replaceAll("\\p{M}+", "");
```

strips combining marks, yet does not handle `đ`, does not handle locale/case folding, and can collide distinct names.

If the business wants accent-folded search, define an explicit algorithm, test real data, and keep the original value intact.

### 6.3. Never Use Accent-Insensitive Search for Identity Verification

Two similar or accent-stripped names do not prove two records belong to the same person. Convenience search never replaces unique identifiers, verified emails, or identity verification workflows.

## 7. Encoding: UTF-8, UTF-16, and Storage Capability

Encoding specifies how Unicode strings map to byte sequences.

UTF-8 is standard for the web, files, APIs, and most databases. UTF-16 is common inside Java and some database types. A DBMS may use a different internal encoding than the client encoding.

### 7.1. Strings Travel Across Multiple Hops

```text
Browser / client
       |
       v
HTTP request (charset)
       |
       v
Java String
       |
       v
JDBC driver
       |
       v
Database connection encoding
       |
       v
Column / storage
       |
       v
ResultSet / driver
       |
       v
Java String / HTTP response
```

A mismatch at any hop can introduce mojibake, question marks, or replacement characters.

### 7.2. UTF-8 in Files and HTTP

When reading/writing files, specify the charset explicitly:

```java
Files.writeString(
    path,
    text,
    StandardCharsets.UTF_8
);

String restored = Files.readString(
    path,
    StandardCharsets.UTF_8
);
```

For HTTP, client and server must agree on charset; modern JSON exchanges Unicode and is typically UTF-8 encoded. Never rely on the machine's default charset.

### 7.3. Do Not Fix Mojibake by Changing Collation

If UTF-8 bytes were mis-decoded into corrupted characters and persisted to the database, changing collation will not recover the original text. You must identify the original encoding, source data, and run a controlled data repair plan.

## 8. What Is Collation?

Collation is the set of rules governing string comparison and sorting. Depending on the DBMS/collation, differences may be significant or ignored:

- Case: `A` vs. `a`.
- Accents: `a` vs. `á`.
- Precomposed vs. decomposed Unicode forms.
- Character width: full-width vs. half-width.
- Kana forms in Japanese.
- Language-specific rules and alphabetical ordering.
- Trailing whitespace.
- Characters with equal or ignorable weights.

### 8.1. Case-Sensitive vs. Case-Insensitive

- **CS:** case-sensitive.
- **CI:** case-insensitive according to collation rules.

For example, under CI, `AN` and `an` may be considered equal.

### 8.2. Accent-Sensitive vs. Accent-Insensitive

- **AS:** accent-sensitive.
- **AI:** accent-insensitive according to collation rules.

An AI collation may treat `a` and `á` as equal in comparisons, though exact behavior depends on locale/DBMS.

### 8.3. Collation Does Not Alter Stored Data

A column may store `Nguyễn` and `NGUYỄN` verbatim while a CI collation compares them as equal. The underlying stored strings remain unchanged.

### 8.4. Collation Can Affect Unique Constraints

If a unique index uses a case-insensitive or accent-insensitive collation, two byte-different strings can collide as duplicates.

Before changing a collation or adding a unique index, scan for values that will collide.

## 9. Binary Comparison vs. Linguistic Comparison

Binary collations compare raw encoded bytes or code points per DBMS rules. Linguistic collations use weights and locale rules.

| Goal | Typical Choice to Consider |
| --- | --- |
| Exact match by representation | Binary/deterministic comparison |
| Language-aware name sorting | Locale-appropriate linguistic collation |
| Case-insensitive matching | Case-insensitive collation or explicit transform |
| Accent-insensitive matching | Accent-insensitive collation or separate search key |
| ASCII technical keys | Binary/deterministic comparison |
| User-friendly search | Collation/search strategy per product spec |

No single collation fits every column. An email, person's name, product code, and technical key often require different rules.

### 9.1. Equality and ORDER BY Are Both Behaviors to Test

Collation governs both sort order and equality. Two values may share the same weight at a given comparison level while tie-breaking or handling differs across DBMSs.

For stable pagination, add a unique key as a tie-breaker:

```sql
SELECT customer_id, full_name
FROM app.customers
ORDER BY full_name, customer_id;
```

If you only `ORDER BY full_name` and multiple names compare equal under the collation, their relative order can be unstable.

## 10. Intentional Unicode Test Fixtures

A good test dataset includes varied forms, not just a couple of accented names.

```sql
CREATE TABLE unicode_people (
    person_id INTEGER PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    external_code VARCHAR(100)
);

INSERT INTO unicode_people(person_id, display_name, external_code)
VALUES
    (1, 'Nguyễn Ánh', 'A-01'),
    (2, 'NGUYỄN ÁNH', 'A-02'),
    (3, 'Nguyen Anh', 'A-03'),
    (4, 'Đặng Thị Mai', 'A-04'),
    (5, 'Dang Thi Mai', 'A-05'),
    (6, 'ắ', 'A-06'),
    (7, 'a' || CHR(774) || CHR(769), 'A-07'),
    (8, '😀', 'A-08');
```

This `INSERT` uses `CHR` in PostgreSQL syntax; syntax for constructing code point strings differs across DBMSs. In Java tests, build composed/decomposed strings using Unicode escapes and `Normalizer` for consistent fixtures.

### 10.1. Pairs to Test

- `Nguyễn Ánh` vs. `NGUYỄN ÁNH`: case.
- `Nguyễn Ánh` vs. `Nguyen Anh`: accents.
- `Đặng` vs. `Dang`: `đ` vs. `d`.
- `ắ` vs. decomposed form: normalization.
- `A` vs. `Ａ`: ASCII vs. full-width.
- `😀` and combined emoji: supplementary code points / graphemes.

### 10.2. Use Synthetic Data, Not Real People's Names

Fixtures should be small, clearly labeled, and reproducible. Avoid real personal data in Unicode tests unless necessary.

### 10.3. Document Expectations per Collation

Do not merely store data. State what each pair should do:

- Equal or distinct?
- Treated as duplicates?
- Sorts before or after?
- Matches `LIKE`?
- Both accepted by unique constraint?

## 11. Testing Normalization in Java

Construct both forms of the same character:

```java
String composed = "\u1EAF";       // ắ
String decomposed = "a\u0306\u0301";

System.out.println(composed.equals(decomposed)); // false
System.out.println(
    Normalizer.normalize(composed, Normalizer.Form.NFC)
        .equals(
            Normalizer.normalize(decomposed, Normalizer.Form.NFC)
        )
); // true
```

### 11.1. Round-Trip Test

```java
String input = "Nguyễn Ánh ắ 😀";

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO unicode_test(id, value) VALUES (?, ?)")) {
    ps.setInt(1, 1);
    ps.setString(2, input);
    ps.executeUpdate();
}

try (PreparedStatement ps = connection.prepareStatement(
        "SELECT value FROM unicode_test WHERE id = ?")) {
    ps.setInt(1, 1);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            String output = rs.getString(1);
            if (!input.equals(output)) {
                throw new AssertionError("Unicode round-trip mismatch");
            }
        }
    }
}
```

Exact string equality catches alterations during transport or storage. If the application intentionally normalizes on write, compare against the specified canonical form rather than the raw input.

### 11.2. Test Byte Representation When Needed

```java
byte[] utf8 = input.getBytes(StandardCharsets.UTF_8);

String decoded = new String(
    utf8,
    StandardCharsets.UTF_8
);
```

Never rely on the platform default charset for data requiring exact round-tripping.

### 11.3. Test Both Read and Write Paths

A working `INSERT` does not prove `SELECT` works; a clean API response does not prove stored data kept its normalization. Test the full round-trip: Java → JDBC → DB → JDBC → Java.

## 12. Normalize in the Application or Database?

Three common strategies exist:

### Strategy A — Preserve Original String

Store the exact string submitted by the user. When searching, use an appropriate collation or search key.

Fits when preserving user-entered text, official names, or legal data.

### Strategy B — Normalize on Write

Normalize to NFC before saving to eliminate canonical representation differences.

```java
String canonical = Normalizer.normalize(
    input,
    Normalizer.Form.NFC
);
```

Fits when the application controls all write paths and enforces a clear policy. Legacy data and all other writers must also be handled.

### Strategy C — Store Raw Value Plus a Search Key

For example, two columns:

- `display_name`: original value for display.
- `display_name_search`: normalized/folded form for search.

This enables flexible search without altering original data. The search key must be generated consistently, versioned, and properly indexed.

### 12.1. Do Not Mix Strategies Arbitrarily

If one API normalizes to NFC, a batch importer keeps NFD, and another service strips accents, a single column ends up holding incompatible policies.

Centralize the rule in a shared layer and apply it across all write paths.

## 13. Case Folding and Locale

Case conversion is not simply mapping `A-Z` to `a-z`.

For example, Turkish has `I, İ, ı, i` with casing rules different from English. Some languages have context-dependent case mappings.

Java:

```java
String technicalKey = input.toLowerCase(Locale.ROOT);
```

`Locale.ROOT` fits technical keys needing locale-neutral lowercasing. It does not replace linguistic collation for user names.

### 13.1. Do Not Use the Machine's Default Locale

```java
input.toLowerCase()
```

uses the JVM default locale. Results can differ between developer laptops and production servers.

If Vietnamese or locale-specific casing is genuinely needed, specify the locale explicitly and test it.

### 13.2. Lowercase Is Not Full Unicode Case Folding

Some linguistic comparisons require full Unicode case folding or ICU/DBMS collations. `toLowerCase(Locale.ROOT)` is not guaranteed to mirror every database rule.

### 13.3. Never Overwrite Display Names with Lowercase

Preserve the original value for display; if a case-insensitive lookup key is needed, use a dedicated column/key or an appropriate collation.

## 14. Accent-Insensitive Search and Limits of Accent Stripping

A common requirement: searching `Nguyen` should match `Nguyễn`.

This can be achieved via an accent-insensitive collation or an application-generated search key. However:

- `a` and `á` may be treated as equivalent in search.
- `đ` is not converted to `d` by stripping combining marks alone.
- Many languages have diacritics/characters that simple accent removal mishandles.
- Different collations yield different outcomes.
- A unique index using an AI collation can cause name collisions.

### 14.1. Separate Search from Uniqueness

A system can permit accent-insensitive search while still requiring exact identifiers.

Never reuse an AI search key as a unique constraint unless the business genuinely wants to forbid two names that differ only by accents.

### 14.2. Search Keys May Need Custom Rules

If the product requires `đ` to match `d`, specify that mapping explicitly. Test pairs, casing, accents, and normalization. Never assume ICU or any given collation automatically matches your custom product policy.

## 15. Character Width, Kana, and Other Collation Attributes

Beyond case and accents, some collations distinguish:

- **Width sensitivity (WS):** distinguishes full-width vs. half-width forms.
- **Kana sensitivity (KS):** distinguishes Japanese kana variants.
- **Variation selectors:** can affect how certain characters/emoji compare.
- **Punctuation/space weighting:** how punctuation and whitespace are weighted.

These attributes commonly appear in SQL Server/ICU collations or locale rules.

### 15.1. Do Not Assume All DBMSs Share Suffixes

Collation names and suffixes are not portable. For example, `CI`/`AI` is familiar in SQL Server; MySQL uses a different naming family; PostgreSQL ICU uses locale tags and strength attributes.

### 15.2. Test the Exact Characters Your App Accepts

If the product only takes Vietnamese names, focus fixtures on Latin Extended and combining diacritics. If it supports Japanese, Korean, Arabic, or emoji, add matching fixtures.

## 16. Unique Constraints and Collation

Suppose a `username` column has a unique constraint. Which two values count as duplicates?

Under a case-insensitive collation, `Admin` and `admin` collide. Under an accent-insensitive collation, `Jose` and `José` may collide depending on the collation.

### 16.1. Test Before Creating a Unique Index

Before changing collation, find groups that would collide under the new collation. Checking syntax depends on the DBMS, though the idea is `GROUP BY` / partitioning over the intended comparison expression.

Never apply a unique index to production data only to discover mass collisions under the new collation.

### 16.2. Unique Constraints Need Not Match Java Comparison

Java `String.equals` compares strings by UTF-16 code units; a database unique index uses DBMS/collation rules. The two layers can disagree.

Do not check uniqueness in Java with `equals` and assume the database will definitely accept the `INSERT`.

### 16.3. NULL in Unique Constraints

Handling multiple NULLs in unique constraints also varies by DBMS and version-specific options. This is separate from Unicode collation; test it independently.

## 17. Indexes and Collation

String indexes are built according to the column or expression's collation/comparison rules.

If a query applies a function or `COLLATE` differing from the index, the optimizer may be unable to use the index as expected.

Example:

```sql
SELECT person_id
FROM people
WHERE LOWER(display_name) = LOWER(?);
```

A plain B-tree index on `display_name` does not necessarily accelerate `LOWER(display_name)`.

### 17.1. Expression/Function Indexes

Some DBMSs support indexing expressions:

```sql
CREATE INDEX people_name_lower_idx
ON people (LOWER(display_name));
```

Syntax and index usability depend on the DBMS. PostgreSQL supports expression indexes; other engines provide computed/persisted columns or function-based indexes.

### 17.2. Indexed Search Keys

If the app maintains a `display_name_search` column, you can index that column directly. Ensure all writers keep both the raw value and the search key synchronized.

### 17.3. Collation Changes May Require Rebuilding Indexes

If a collation provider or ICU version changes sorting rules, existing indexes may no longer reflect the new ordering. PostgreSQL includes mechanisms to detect collation version mismatches in supported cases; evaluate and rebuild/reindex per version guidance.

Never upgrade collation libraries and assume indexes rebuild themselves automatically.

## 18. LIKE, Prefix Search, and Unicode

`LIKE` does not always follow the same semantics as collation equality.

Example:

```sql
SELECT person_id, display_name
FROM people
WHERE display_name LIKE 'Nguyễn%';
```

Results depend on collation, DBMS, and pattern-matching support. A collation that ignores accents in `=` does not necessarily behave identically for `LIKE` across every DBMS/version.

### 18.1. Test Both Patterns and Values

Tests should cover:

- Accented prefix vs. unaccented prefix.
- Uppercase/lowercase.
- Precomposed vs. decomposed characters.
- `%` and `_` as wildcards vs. literals.
- Non-BMP characters.
- Actual column and expression collations.

### 18.2. Escape Wildcards When Searching Literals

Bind parameters protect SQL structure, yet `%` and `_` still act as pattern wildcards. When matching literal characters, use `ESCAPE` and escape handling per dialect.

### 18.3. PostgreSQL Pattern Operators

Certain collations—especially nondeterministic ICU collations—have varying restrictions on pattern matching across PostgreSQL versions. Check your exact version and operators; you may need a deterministic collation on the pattern expression or a different search strategy.

## 19. JOIN and GROUP BY Under Collation

Collation affects string joins, grouping, and deduplication.

```sql
SELECT a.person_id, b.person_id
FROM source_people AS a
JOIN imported_people AS b
  ON a.display_name = b.display_name;
```

If the two columns have different collations, the DBMS may apply precedence rules from one side, throw a collation conflict error, require an explicit `COLLATE`, or apply a comparison different from what the app expects.

### 19.1. COLLATE in Expressions

Some DBMSs allow:

```sql
SELECT *
FROM source_people AS a
JOIN imported_people AS b
  ON a.display_name COLLATE some_collation =
     b.display_name COLLATE some_collation;
```

Collation names and syntax vary by DBMS. You cannot bind a collation name via a parameter placeholder.

### 19.2. GROUP BY Can Merge Visually Distinct Values

If a collation treats `AN` and `An` as equal, `GROUP BY` can merge them into one group. When a report must preserve verbatim distinctions, use a deterministic/binary comparison or an appropriate representation key.

### 19.3. DISTINCT Also Follows Comparison Rules

`SELECT DISTINCT display_name` can return fewer rows than distinct byte strings if the collation treats certain forms as equivalent.

## 20. PostgreSQL: Encoding and Collation

PostgreSQL has separate server encoding, client encoding, and collations.

### 20.1. Inspect Encoding

```sql
SHOW server_encoding;
SHOW client_encoding;

SELECT datname, pg_encoding_to_char(encoding)
FROM pg_database
WHERE datname = current_database();
```

For Vietnamese and multilingual applications, `UTF8` is typically the right choice. You cannot arbitrarily alter a database's encoding with a simple `ALTER DATABASE` once data is stored.

### 20.2. Inspect Collation

```sql
SELECT
    datname,
    datcollate,
    datctype
FROM pg_database
WHERE datname = current_database();
```

Inspect column-level collations via system catalogs or `information_schema`.

### 20.3. ICU Collations

If PostgreSQL is built with ICU, you can create ICU-locale collations. Illustrative example:

```sql
CREATE COLLATION vi_search_ci (
    provider = icu,
    locale = 'vi-u-ks-level1',
    deterministic = false
);
```

This is a configuration example; verify locale tags, ICU availability, and exact semantics on your target version. Lower comparison strengths ignore more differences, including case and accents per ICU rules.

### 20.4. Deterministic vs. Nondeterministic

- Deterministic collations distinguish byte-different strings even when linguistic weights tie, via a deterministic tie-break.
- Nondeterministic collations can treat strings with different representations as equal per locale rules.

Nondeterministic collations affect unique indexes, equality, index support, and pattern operators. Read the documentation for your PostgreSQL version before using one on a unique key.

### 20.5. The C Collation

`COLLATE "C"` provides simple C-locale byte/code-point ordering, useful for technical keys and deterministic comparisons. It is not Vietnamese dictionary order.

## 21. MySQL: Charsets and Collations at Multiple Levels

MySQL lets you configure character sets and collations at server, database, table, column, and expression levels.

### 21.1. Inspect Configuration

```sql
SHOW VARIABLES LIKE 'character_set%';
SHOW VARIABLES LIKE 'collation%';

SHOW CREATE TABLE unicode_people;
```

Do not only check database defaults; legacy columns may still carry different charsets/collations.

### 21.2. utf8mb4

For full Unicode data, `utf8mb4` is generally the right choice in MySQL. `utf8` was historically an alias for `utf8mb3` in many versions, which cannot store full Unicode like `utf8mb4` does.

Example:

```sql
CREATE TABLE unicode_people (
    person_id BIGINT PRIMARY KEY,
    display_name VARCHAR(200)
        CHARACTER SET utf8mb4
        COLLATE utf8mb4_0900_ai_ci
);
```

`utf8mb4_0900_ai_ci` belongs to the MySQL 8.0 family; do not assume it exists on older MySQL or MariaDB.

### 21.3. Collation Suffixes

MySQL collation names often include attributes like:

- `_ai`: accent-insensitive.
- `_as`: accent-sensitive.
- `_ci`: case-insensitive.
- `_cs`: case-sensitive.
- `_bin`: binary-style comparison.

Exact names and attributes depend on version/family. Check `SHOW COLLATION`.

### 21.4. PAD SPACE and NO PAD

Collations can handle trailing spaces differently. Some older collations use `PAD SPACE`; many newer Unicode 9.0 collations use `NO PAD`. This affects equality/uniqueness and should be tested with trailing-space strings.

### 21.5. Choose Collations per Purpose

A display name column may need a linguistic collation; a token/technical code column may need binary or deterministic comparison. Never apply AI/CI across an entire database without checking impacts on unique constraints and joins.

## 22. SQL Server: Unicode Types and Collations

SQL Server provides `nchar`/`nvarchar` storing Unicode in UTF-16. `char`/`varchar` depend on code page/collation, though starting in SQL Server 2019 UTF-8 collations are supported for `varchar`.

### 22.1. NVARCHAR and the N Literal Prefix

```sql
CREATE TABLE dbo.UnicodePeople (
    PersonId INT PRIMARY KEY,
    DisplayName NVARCHAR(200) NOT NULL
);

INSERT INTO dbo.UnicodePeople(PersonId, DisplayName)
VALUES (1, N'Nguyễn Ánh');
```

The `N` prefix on a T-SQL literal denotes a Unicode string literal per SQL Server rules.

JDBC drivers have specific mappings for `NVARCHAR`; use `setNString` when appropriate for national character types, or verified `String` mappings per driver/schema.

### 22.2. UTF-8 VARCHAR

SQL Server 2019+ includes UTF-8 collations for `varchar`. Capability depends on the chosen collation; `varchar` columns do not automatically become UTF-8.

### 22.3. Collation Suffixes

Common SQL Server attributes include:

- `_CI` / `_CS`: case-insensitive / case-sensitive.
- `_AI` / `_AS`: accent-insensitive / accent-sensitive.
- `_KS`: kana sensitivity.
- `_WS`: width sensitivity.
- `_SC`: supplementary character support in supporting collations.
- `_BIN2`: binary code point comparison per SQL Server semantics.

List available collations:

```sql
SELECT name, description
FROM sys.fn_helpcollations()
WHERE name LIKE '%Vietnamese%';
```

### 22.4. Database, Column, and Expression Collations

Configurable at multiple levels. Joining or comparing columns with differing collations can trigger a collation conflict; use explicit `COLLATE` when needed under a clear policy.

### 22.5. Identifiers and tempdb

Database collation governs many object naming rules. Temporary tables live in `tempdb`; a collation mismatch between a user database and `tempdb` can cause conflicts on string columns in temp tables unless handled properly, such as with `COLLATE DATABASE_DEFAULT` where appropriate.

## 23. Oracle: Character Sets, NLS, and Collation

Oracle separates the database character set from the national character set.

### 23.1. AL32UTF8

`AL32UTF8` is Oracle's standard UTF-8 Unicode character set and is usually the right choice for new multilingual databases.

`UTF8` in Oracle is a legacy character set name with different semantics than `AL32UTF8`; do not choose it merely because its name resembles UTF-8.

### 23.2. NCHAR/NVARCHAR2

Oracle provides national character types like `NCHAR`/`NVARCHAR2` using the national character set. On many `AL32UTF8` systems, `VARCHAR2` already stores Unicode; choose based on schema and compatibility requirements.

### 23.3. Inspecting NLS

```sql
SELECT parameter, value
FROM nls_database_parameters
WHERE parameter IN (
    'NLS_CHARACTERSET',
    'NLS_NCHAR_CHARACTERSET'
);
```

Sessions can carry their own NLS settings:

```sql
SELECT parameter, value
FROM nls_session_parameters
WHERE parameter LIKE 'NLS_%';
```

### 23.4. NLS_SORT and NLS_COMP

Oracle has parameters affecting linguistic comparison/sorting, such as `NLS_SORT` and `NLS_COMP`. They can be set at the session level or via explicit expressions/collations.

Some Oracle versions support data-bound collations and `COLLATE` syntax; availability depends on version and compatibility settings.

### 23.5. Function-Based Linguistic Indexes

If queries use `NLSSORT` or linguistic transforms, you may need corresponding function-based indexes. Never change `NLS_SORT` and assume existing binary indexes remain optimal.

### 23.6. Empty Strings

Traditional Oracle SQL treats zero-length character strings as NULL. This is a major difference from PostgreSQL/SQL Server and requires dedicated repository/API tests.

## 24. SQLite: BINARY, NOCASE, and ICU

SQLite has a simpler built-in collation model than server RDBMSs.

Common collations:

- `BINARY`: byte-by-byte comparison.
- `NOCASE`: case-insensitive across supported ASCII range.
- `RTRIM`: ignores trailing spaces during comparison per its rules.

### 24.1. NOCASE Is Not Full Unicode Case Folding

```sql
CREATE TABLE people (
    name TEXT COLLATE NOCASE
);
```

SQLite's built-in `NOCASE` is not a full Unicode linguistic collation. Non-ASCII letters such as Vietnamese characters may not be treated case-insensitively as expected.

### 24.2. LIKE Also Has Unicode Limitations

SQLite's default `LIKE` is typically ASCII case-insensitive out of the box, without full Unicode case folding. The ICU extension can add proper Unicode behavior.

### 24.3. Custom Collations

Applications can register custom collations via the SQLite API. Ensure every connection opening the database registers the exact same implementation before running relevant queries or touching indexes.

If a custom collation changes semantics, indexes built under the old comparator may need rebuilding.

### 24.4. Database Encoding

SQLite supports UTF-8 and UTF-16 database encodings. Check with:

```sql
PRAGMA encoding;
```

`PRAGMA encoding` is not a tool for arbitrarily converting an already populated database to another encoding.

## 25. What Are Accented Identifiers?

Identifiers are SQL object names:

- Database/catalog.
- Schema.
- Table.
- Column.
- Index.
- Constraint.
- Function/procedure.
- Alias.

Example:

```sql
CREATE TABLE khách_hàng (
    mã_khách_hàng BIGINT,
    họ_tên VARCHAR(200)
);
```

Some DBMSs accept Unicode in identifiers, especially when quoted. However, that does not guarantee the same names work across all DBMSs, migration tools, ORMs, BI tools, shell scripts, and operating systems.

### 25.1. Identifiers vs. String Literals

- Identifier: table/column name recognized by the parser under naming rules.
- String literal: data value enclosed in quotes.
- Parameter: value bound via JDBC.

Identifier quoting is not data-value quoting; `PreparedStatement` does not replace column-name quoting rules.

### 25.2. Recommendation for Long-Lived Schemas

Prefer stable ASCII identifiers, such as:

- `customer_id`
- `display_name`
- `created_at`
- `invoice_line`

User-facing labels can carry full accents in data or UI metadata. Keeping schema names stable ensures compatibility across migrations, drivers, ORMs, and multi-system integrations.

### 25.3. If Unicode Identifiers Are Mandatory

Use the exact quoting syntax of the DBMS and test DDL/DML, metadata queries, migrations, backup/restore, ORM mappings, and all access tools. Never concatenate user-supplied names directly into SQL.

## 26. Identifier Rules Across DBMSs

| DBMS | Common Identifier Quoting | Notable Naming Rules |
| --- | --- | --- |
| PostgreSQL | Double quotes | Unquoted identifiers fold to lowercase; quoted identifiers preserve case |
| MySQL | Backticks | Case sensitivity of database/table names can depend on OS and lower_case_table_names; column names have separate rules |
| SQL Server | Square brackets or double quotes when QUOTED_IDENTIFIER is on | Identifier case sensitivity depends on collation and object type |
| Oracle | Double quotes | Unquoted identifiers typically fold to uppercase; quoted identifiers preserve case |
| SQLite | Double quotes standard; other forms also accepted | Identifiers are ASCII case-insensitive in parser; do not rely on rare Unicode case nuances |

### 26.1. PostgreSQL

```sql
CREATE TABLE Customer (
    Id BIGINT
);

CREATE TABLE "Customer" (
    "Id" BIGINT
);
```

Unquoted names fold to lowercase `customer`; quoted names preserve `Customer`. Both forms can refer to different tables.

### 26.2. Oracle

```sql
CREATE TABLE Customer (
    Id NUMBER
);
```

Unquoted names are typically stored in uppercase (`CUSTOMER`, `ID`). Quoted identifiers keep exact case and must always be quoted properly when referenced.

### 26.3. MySQL

```sql
CREATE TABLE \`order details\` (
    \`customer name\` VARCHAR(100)
);
```

Backticks permit spaces or keywords in names, though such naming makes SQL less portable and harder to read.

### 26.4. SQL Server

```sql
CREATE TABLE [Order Details] (
    [Customer Name] NVARCHAR(100)
);
```

Use square brackets to quote identifiers; double quotes also work when `QUOTED_IDENTIFIER` is enabled per SQL Server rules.

### 26.5. SQLite

```sql
CREATE TABLE "customer details" (
    "display name" TEXT
);
```

Even when permitted by the parser, identifiers with spaces require quoting in every query. ASCII `snake_case` names are far easier to maintain.

## 27. Data Collation Is Not Identifier Case Rules

A database with a CI collation may ignore case when comparing string values. However, do not assume every DBMS applies that exact rule to table and column names.

Identifiers can be affected by:

- Database/instance collation.
- Parser case folding.
- Quoting rules.
- Filesystem behavior on certain systems.
- Metadata catalogs.
- Separate rules for temporary databases/schemas.

**Test object names separately from string data.** A working `SELECT` on an accented column name does not prove accented identifiers are portable.

## 28. Keywords, Punctuation, and Dynamic Identifiers

Table names with spaces, hyphens, accents, or reserved keywords generally require quoting.

Example:

```sql
SELECT "tên khách hàng"
FROM "khách hàng";
```

In application code, never accept an identifier from a request and concatenate it into SQL:

```java
String sql = "SELECT * FROM " + requestTable;
```

`PreparedStatement` cannot bind identifiers. When dynamic table/column selection is required, use an enum or whitelist mapping to code-controlled names.

### 28.1. Quoting Alone Does Not Prevent All Injection

Proper quoting helps the parser handle names, yet building names from untrusted input without a whitelist can still yield broken or unsafe queries.

### 28.2. Metadata and ORMs

Some ORMs transform identifiers via naming strategies, auto-quoting, or case folding. When using Unicode identifiers, test generated DDL, metadata lookups, and ORM schema validation.

## 29. JDBC and Unicode String Binding

A JDBC `String` is Unicode text in Java. The driver converts it according to the database protocol and column type.

### 29.1. setString

```java
ps.setString(1, "Nguyễn Ánh");
```

Commonly used for `VARCHAR`/`TEXT` and matching string types per driver mapping.

### 29.2. setNString

```java
ps.setNString(1, "Nguyễn Ánh");
```

Used for national character data types where supported by driver/DBMS and required by schema—such as `NCHAR`/`NVARCHAR2` or `NVARCHAR` on some systems.

You do not need `setNString` on every column just because the text has accents; pick based on column type and JDBC driver mapping.

### 29.3. getString and getNString

Similarly when reading:

```java
String value = rs.getString("display_name");
```

or `getNString` for national character types when appropriate.

### 29.4. Never Encode String to byte[] to Bind VARCHAR

Avoid:

```java
ps.setBytes(1, name.getBytes(StandardCharsets.UTF_8));
```

on a `VARCHAR` column just to preserve Unicode. That binds a binary value or triggers wrong conversions. Use typed string setters; use `byte[]` only for true binary columns.

## 30. Checking Encoding and Collation When Debugging

When data renders incorrectly, inspect settings on both client and database.

### 30.1. Java/JVM

```java
System.out.println(
    StandardCharsets.UTF_8.name()
);

System.out.println(
    Charset.defaultCharset()
);
```

`Charset.defaultCharset()` is merely environment diagnostics—never rely on it as the default for files/networks requiring a UTF-8 contract.

### 30.2. PostgreSQL

```sql
SHOW server_encoding;
SHOW client_encoding;
SHOW lc_collate;
SHOW lc_ctype;
```

For specific databases/columns, inspect catalogs and assigned collations.

### 30.3. MySQL

```sql
SHOW VARIABLES LIKE 'character_set%';
SHOW VARIABLES LIKE 'collation%';
SHOW CREATE TABLE unicode_people;
SHOW COLLATION;
```

Check server/database/table/column settings, not only the connection charset.

### 30.4. SQL Server

```sql
SELECT
    DATABASEPROPERTYEX(DB_NAME(), 'Collation') AS database_collation;

SELECT
    c.name,
    c.collation_name
FROM sys.columns AS c
WHERE c.object_id = OBJECT_ID('dbo.UnicodePeople');
```

Inspect `nvarchar`/`varchar` column types and actual collations.

### 30.5. Oracle

```sql
SELECT parameter, value
FROM nls_database_parameters
WHERE parameter IN ('NLS_CHARACTERSET', 'NLS_NCHAR_CHARACTERSET');

SELECT parameter, value
FROM nls_session_parameters
WHERE parameter LIKE 'NLS_%';
```

Verify both the database character set and session linguistic settings.

### 30.6. SQLite

```sql
PRAGMA encoding;
```

If using custom collations or the ICU extension, confirm the extension/callback is registered on the active connection.

## 31. Distinguishing Mojibake, Normalization, and Collation Bugs

These three bug classes may look alike superficially yet require completely different fixes.

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Garbled text like `Nguyá»...` | Bytes decoded with wrong charset | Inspect bytes/charset at each hop |
| Two visually identical strings have `= false` | NFC/NFD or binary comparison | Print code points, normalize, and compare |
| `a` and `á` do not match as expected | Accent-sensitive collation | Inspect collation and query expression |
| `AN` and `An` do not match | Case-sensitive collation | Inspect case sensitivity |
| Unique insert rejects byte-different name | Collation treats both values as equal | Inspect collation/index |
| Data is right but sorts strangely | Wrong locale/collation | `ORDER BY` with intended collation |
| Emoji gets lost | Unsupported charset/driver/column | Round-trip supplementary code points |
| Identifier not found | Folding/quoting/case mismatch | Inspect catalog and actual SQL identifier |

### 31.1. Do Not Mutate Data Before Finding Root Cause

If mojibake is already stored in the database, running NFC or changing collation only normalizes or sorts corrupted strings. Before bulk-updating, trace the source bytes and back up data.

### 31.2. Create a Minimal Reproduction

A tiny test table with a handful of representative strings and a minimal query isolates the issue far faster than tweaking database-wide configuration.

## 32. Sorting Vietnamese and Stable Pagination

Linguistic sorting requires an appropriate collation. `ORDER BY display_name` uses the column or expression's collation, though exact ordering depends on DBMS and locale.

### 32.1. Add a Tie-Break Key

```sql
SELECT person_id, display_name
FROM unicode_people
ORDER BY display_name, person_id;
```

If multiple names compare equal under the collation, `person_id` stabilizes pagination order.

### 32.2. OFFSET Pagination

```sql
SELECT person_id, display_name
FROM unicode_people
ORDER BY display_name, person_id
OFFSET 20 ROWS
FETCH NEXT 20 ROWS ONLY;
```

Pagination syntax varies across DBMSs. When collation changes, row positions shift and page boundaries move.

### 32.3. Keyset Pagination

With a stable collation and tie-breaker, keyset pagination uses the last row's value and secondary key. Comparison predicates must use the exact same collation semantics as `ORDER BY`; never compute cursors via Java `String.compareTo` for a database linguistic sort.

### 32.4. ICU/OS Upgrades Can Shift Sort Order

When collations rely on OS/ICU locale libraries, library upgrades can change sort order. For persisted indexes and long-lived cursors, test impact during environment upgrades.

## 33. Unicode and Unique Keys for Email, Username, and Product Code

Do not apply the same policy to every string field.

### 33.1. Email

Email follows its own standards; domain and local parts have distinct rules. Do not blindly lowercase or strip accents from all emails.

If the product chooses case-insensitive login, define that policy consistently across application and database and ensure the unique index enforces the same policy.

### 33.2. Username

May require case-insensitive uniqueness while keeping original casing for display. Use a separate normalized key or matching collation and check collisions before migration.

### 33.3. Product Code

Codes are usually technical identifiers. Use binary/deterministic comparison and ASCII uppercase rules if required by domain. Never use an accent-insensitive collation simply because product names contain accents.

### 33.4. Person Names

Person names must retain accents, spaces, and Unicode characters. Accent-insensitive search can be a helper feature; never turn the search key into a legal identifier.

## 34. Migrating Collations or Charsets

Changing charset or collation on a live system alters both data and indexes—it is not just flipping a setting.

### 34.1. Before Changing

- Inventory charsets/collations at database, table, and column levels.
- Check whether existing data contains mojibake.
- Find duplicates under the target collation.
- Inspect dependent indexes, unique constraints, foreign keys, and views.
- Check drivers, ORMs, and application queries.
- Measure storage, locks, and migration duration.
- Back up and test restoration.

### 34.2. Test on a Clone

Create a representative clone, alter collation/charset, rebuild indexes, and run equality/order/unique tests. Never test for the first time in production.

### 34.3. Rebuild Indexes

Some DBMSs require rebuilding indexes after changing collation or provider versions. Run the DBMS-specific rebuild command and verify index validity afterward.

### 34.4. Changing Encoding May Not Be Simple

Database encoding can be fixed at database creation time. Changing it may require dump/restore or dedicated conversion workflows; never run ad-hoc `UPDATE`s to rewrite bytes blindly.

### 34.5. Rollback Plan

If unexpected unique collisions or sort-order changes occur, you need a way to revert the collation/index/schema or restore from backup. Collation changes can alter login behavior and unique keys, so prepare a business contingency plan.

## 35. End-to-End Testing from API to Database

A complete Unicode test traverses all layers:

```text
JSON request
    -> HTTP decoding
    -> Java String
    -> validation/normalization
    -> JDBC binding
    -> database charset/collation
    -> stored value
    -> ResultSet mapping
    -> JSON response
```

### 35.1. Check HTTP

Ensure request bodies decode cleanly as UTF-8. Test both JSON escapes like `\u1EAF` and literal Unicode characters where clients send them.

### 35.2. Check Validation

Never use ASCII-only regexes like `[A-Za-z ]+` if the product must accept Vietnamese names. Specify permitted character classes, whitespace, hyphens, and valid characters explicitly.

### 35.3. Check JDBC

Use `setString`/`setNString` matching the schema. Do not manually convert text columns to bytes.

### 35.4. Check the Database

Verify column charset/collation, persist, and read back. Test uniqueness and query behavior.

### 35.5. Check the Response

Ensure the serializer/HTTP response preserves Unicode without turning characters into `?` or mojibake.

## 36. Building a Reproducible Unicode Test Suite

Organize fixtures as a small labeled set:

| ID | Value | Target |
| ---: | --- | --- |
| 1 | Nguyễn Ánh | Precomposed Vietnamese |
| 2 | NGUYỄN ÁNH | Case difference |
| 3 | Nguyen Anh | Unaccented |
| 4 | Đặng Thị Mai | Letter đ and accents |
| 5 | Dang Thi Mai | Plain d instead of đ |
| 6 | ắ | Precomposed form |
| 7 | a + combining breve + acute | Decomposed form |
| 8 | A and Ａ | ASCII/full-width |
| 9 | 😀 | Supplementary code point |
| 10 | 👩‍💻 | ZWJ grapheme cluster |
| 11 | O'Connor | Quote inside data |
| 12 | A + trailing space | Trailing space |

### 36.1. Do Not Assert Only Visual Rendering

Every fixture should cover byte/string round-trip, equality, sort position, `LIKE`/prefix, `DISTINCT`/`GROUP BY`, unique insert, `JOIN`, API JSON, and index/plan checks where critical.

### 36.2. Test per Collation

Each test must record DBMS/version, charset, collation, and driver version. Collation behavior in environment A does not automatically carry over to environment B.

## 37. Suggested SQL Tests for Each Behavior

### 37.1. Round-Trip

```sql
INSERT INTO unicode_people(person_id, display_name)
VALUES (100, 'Nguyễn Ánh');

SELECT person_id, display_name
FROM unicode_people
WHERE person_id = 100;
```

Compare the returned string against the input normalized per application policy.

### 37.2. Equality

```sql
SELECT person_id
FROM unicode_people
WHERE display_name = 'Nguyen Anh';
```

Outcome depends on collation. Test case, accents, and normalization independently.

### 37.3. ORDER BY

```sql
SELECT person_id, display_name
FROM unicode_people
ORDER BY display_name, person_id;
```

Verify expected sort order against product locale rules.

### 37.4. LIKE

```sql
SELECT person_id
FROM unicode_people
WHERE display_name LIKE 'Nguy%';
```

Test accented/unaccented prefixes and literal wildcards.

### 37.5. DISTINCT and GROUP BY

```sql
SELECT display_name, COUNT(*)
FROM unicode_people
GROUP BY display_name
ORDER BY display_name;
```

Check whether values treated as equal by the collation merge as intended.

### 37.6. Unique Constraint

Create a dedicated test table with the target collation, insert case/accent/NFC-NFD pairs, and record which pairs collide. Never test collisions by altering a production unique index.

## 38. Common Pitfalls and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Vietnamese accents turn into ? | Charset/column/driver lacks support | Check encoding across layers, schema, and driver |
| Strings turn into mojibake | Decoded with wrong charset | Trace source bytes and encoding |
| Visually identical strings compare unequal | NFC/NFD mismatch | Print code points, normalize per policy |
| Accent-insensitive search fails | Accent-sensitive collation | Choose suitable collation or search key |
| đ does not match d | Stripping combining marks skips đ | Define explicit domain mapping |
| Unique insert rejects byte-different name | Collation equates both values | Check unique index/collation and duplicates |
| Strange Vietnamese ORDER BY | Wrong locale/collation | Use tested locale collation |
| LIKE differs from equality | Pattern operators have own semantics | Test exact DBMS/version/operator |
| SQL Server collation conflict | Two expressions/columns differ in collation | Explicit COLLATE or unify schema |
| SQLite NOCASE misses Vietnamese | Built-in NOCASE is ASCII-limited | ICU/custom collation or search key |
| Emoji truncated | Charset or slicing by UTF-16 char | Verify supplementary support and graphemes |
| Identifier not found | Folding/quoting/case mismatch | Check catalog and quote properly |
| Temp table collation error | tempdb differs from database collation | Specify COLLATE DATABASE_DEFAULT where appropriate |
| Query loses index | LOWER/COLLATE expression differs from index | Expression/function index or search column |
| Sort order changes after upgrade | ICU/OS collation version changed | Check collation version and rebuild indexes |

## 39. Design Principles for Multi-DBMS Applications

An application supporting multiple DBMSs should define its Unicode policy at the domain level and map it to each dialect.

### 39.1. Separate Raw Values from Search Keys

Keep the original name for display. When accent-insensitive or case-insensitive search is needed, maintain a dedicated versioned search key.

### 39.2. Define Collation per Field

Never pick one collation for the entire system. Email, username, person name, technical code, and description may each require different semantics.

### 39.3. Stable ASCII Identifiers

Use ASCII `snake_case` table and column names for maximum compatibility. Multilingual display names belong in data or metadata.

### 39.4. Parameterize Every Value

Unicode inputs do not change SQL injection rules. Use `PreparedStatement` and proper setters.

### 39.5. Do Not Assume Identical Results Across DBMSs

Write integration tests across your DBMS/version/collation matrix. If strict cross-engine parity is required, consider normalizing and generating search keys in the application layer with deterministic comparison on that key.

### 39.6. Version the Search Key Algorithm

If accent-stripping or case-folding rules change, search keys may need backfilling and indexes rebuilt. Recording the algorithm version keeps migrations controlled.

## 40. Practice Exercises with Solutions

The exercises below use Java and SQL. When running them, note the DBMS, version, charset, and collation; do not assume comparison outcomes match across all engines.

### Exercise 1. What is String.length() of "A😀"?

```java
String value = "A😀";
System.out.println(value.length());
```

**Answer:** 3 UTF-16 code units; `codePointCount` returns 2 code points.

### Exercise 2. Are the two forms of ắ equal via equals()?

```java
String a = "\u1EAF";
String b = "a\u0306\u0301";
System.out.println(a.equals(b));
```

**Answer:** `false` because the strings have different code unit sequences.

### Exercise 3. NFC Normalization

```java
String normalized = Normalizer.normalize(
    b, Normalizer.Form.NFC
);
```

**Answer:** The string is normalized to NFC; in this example it now compares equal to the precomposed form.

### Exercise 4. Does NFC strip accents?

**Answer:** No. NFC normalizes representation; it does not turn `ắ` into `a`.

### Exercise 5. Does NFD automatically turn đ into d?

**Answer:** Not under standard combining-mark removal. `đ` is a distinct code point; to match `d`, define an explicit mapping.

### Exercise 6. Can UTF-8 store emoji?

**Answer:** Yes, UTF-8 encodes non-BMP Unicode code points using up to 4 bytes. The column, driver, and database must all support it fully.

### Exercise 7. Why shouldn't String.length() limit user-visible characters?

**Answer:** It counts UTF-16 code units rather than grapheme clusters; emoji and characters with combining marks can span multiple code units or code points.

### Exercise 8. What does a CI collation mean?

**Answer:** Case-insensitive: collation comparisons ignore certain case differences according to DBMS rules.

### Exercise 9. What does an AI collation mean?

**Answer:** Accent-insensitive: comparisons may ignore accent differences according to locale/collation rules. It does not mean stored data has accents stripped.

### Exercise 10. Can two byte-different strings collide on a unique constraint?

**Answer:** Yes. If the collation/index treats them as equal, the unique constraint rejects the second value.

### Exercise 11. Is Java equals the same as database equality?

**Answer:** Not necessarily. Java `String.equals` compares UTF-16 representations; the database uses its collation and DBMS semantics.

### Exercise 12. Why test both NFC and NFD?

**Answer:** Users or import sources may supply either canonically equivalent Unicode form; binary comparisons treat them as different unless normalized or compared with an appropriate collation.

### Exercise 13. How does MySQL utf8mb4 differ from utf8mb3?

**Answer:** `utf8mb4` supports all Unicode code points up to 4 bytes; `utf8mb3` only supports the BMP. The `utf8` alias has version-dependent history and should not be assumed to mean `utf8mb4`.

### Exercise 14. What does SQL Server NVARCHAR use?

**Answer:** Stores Unicode in UTF-16. UTF-8 `varchar` requires UTF-8 collations, available from SQL Server 2019 onward.

### Exercise 15. How does Oracle AL32UTF8 differ from legacy UTF8?

**Answer:** `AL32UTF8` is Oracle's standard UTF-8. Legacy `UTF8` has different semantics; choose `AL32UTF8` for new Unicode databases as recommended.

### Exercise 16. Does SQLite NOCASE support full Unicode case folding?

**Answer:** No. Built-in `NOCASE` mainly handles ASCII; use ICU or a custom collation when full Unicode case-insensitivity is required.

### Exercise 17. How does PostgreSQL fold unquoted identifiers?

**Answer:** Folds to lowercase. Identifiers quoted with double quotes preserve their written case.

### Exercise 18. How does Oracle fold unquoted identifiers?

**Answer:** Typically folds to uppercase; quoted identifiers preserve case.

### Exercise 19. Can PreparedStatement bind column names?

**Answer:** No. Placeholders bind data values; dynamic identifiers require a whitelist and DBMS-specific quoting.

### Exercise 20. Can mojibake be fixed by changing collation?

**Answer:** No. You must trace where bytes/encoding were mis-decoded and recover the original text first; collation only governs comparison and sorting.

### Exercise 21. Is setString enough for every Unicode column?

**Answer:** Not necessarily. Choose `setString` or `setNString` based on column type and driver mapping; verify with round-trip tests.

### Exercise 22. Why shouldn't setBytes(name.getBytes(UTF_8)) bind a VARCHAR?

**Answer:** It binds a binary parameter rather than a string parameter. Use `setString` for text columns and `setBytes` for binary columns.

### Exercise 23. Why does ORDER BY need a tie-break key?

**Answer:** Multiple strings can compare equal under a collation; adding a unique key stabilizes pagination order.

### Exercise 24. Can LOWER(column) affect index usage?

**Answer:** Yes. A regular index on `column` may not serve `LOWER(column)`; consider an expression/function index or a dedicated search key.

### Exercise 25. Can collation changes require rebuilding indexes?

**Answer:** Yes. If sort or equality rules change with a collation or provider version, old indexes may no longer match the new order.

### Exercise 26. Why do SQL Server temp tables hit collation conflicts?

**Answer:** Temp tables reside in `tempdb`, which may have a different collation than the user database. String columns in JOINs can conflict; consider `COLLATE DATABASE_DEFAULT` where appropriate.

### Exercise 27. Should NFKC be applied to all person names?

**Answer:** No. NFKC merges compatibility forms and can alter content. Use it only when required by the domain and tested thoroughly.

### Exercise 28. Should accent-insensitive search keys be used as unique keys?

**Answer:** Only if the domain genuinely treats those variants as the same identifier. Usually it is better to separate search keys from exact unique keys.

### Exercise 29. What steps are included in an end-to-end Unicode test?

**Answer:** HTTP decoding, Java `String`, normalization/validation, JDBC binding, DB charset/collation, stored value, `ResultSet` mapping, and response serialization.

### Exercise 30. What steps come first when changing a collation?

**Answer:** Inventory collations/schemas, detect duplicates under the target collation, inspect indexes/constraints, test on a clone, and prepare backup/restore before rollout.

## 41. Unicode and Collation Testing Checklist

| Item | What to Verify |
| --- | --- |
| Encoding | Client, JVM, driver, and database agree on encoding |
| Supplementary characters | Non-BMP emoji/code points round-trip accurately |
| Normalization | NFC/NFD preserved or normalized per policy |
| Compatibility normalization | NFKC/NFKD applied only when required |
| Case | Case comparison matches expectations |
| Accent | Accent sensitivity vs. insensitivity verified per field |
| Vietnamese đ | Mapping between đ and d explicitly defined |
| Width/kana | Required sensitivities checked for relevant languages |
| Equality | `=` comparisons match collation rules |
| ORDER BY | Locale ordering and tie-breaker verified |
| LIKE | Patterns and wildcards behave properly |
| DISTINCT/GROUP BY | Data is not accidentally merged |
| JOIN | Columns on both sides have compatible collations |
| Unique | Collisions checked before creating indexes |
| Index | Expressions/collations match queries |
| Identifier | Quoting/folding/case rules match DBMS |
| JDBC | `setString`/`setNString` and `getString`/`getNString` match types |
| HTTP | Request/response free of mojibake |
| Migration | Charset/collation changes backed up and planned |
| Multi-DBMS | Tested on exact versions, drivers, and collations |

## 42. Conclusion

Testing Unicode is more than checking whether Vietnamese accents look right on screen. A reliable system preserves data through encodings, understands normalization, applies appropriate collations, and handles identifiers according to each DBMS's rules.

Key points to remember:

- Unicode code points, UTF-16 code units, and grapheme clusters are distinct units.
- NFC/NFD normalize representation; they do not strip accents.
- The letter `đ` is not handled properly by algorithms that merely strip combining marks.
- Encoding governs byte-to-character conversion; collation governs comparison and sorting.
- Case-insensitive and accent-insensitive rules can alter equality and unique constraints.
- `LIKE`, `JOIN`, `GROUP BY`, `DISTINCT`, and `ORDER BY` all require testing under the real collation.
- Java `String` uses UTF-16; JDBC setters must match column types and drivers.
- Accented identifiers may be accepted by some DBMSs at the cost of portability; stable ASCII names are easier to maintain.
- PostgreSQL, MySQL, SQL Server, Oracle, and SQLite differ in charsets, collations, identifiers, and Unicode semantics.
- Changing collations or provider versions can impact indexes, sort order, and unique keys.

**When debugging, separate the questions: were bytes decoded properly, was the string normalized properly, which collation is the database comparing with, and how is the parser interpreting the identifier?** Testing each layer with reproducible fixtures, exact drivers, and exact DBMS versions catches Unicode bugs before they become search failures, login issues, duplicate data, or production migration incidents.
