# Evaluating the Impact of Collation on Comparison and Sorting

> **Chapter:** Numbers and Text  
> **Context:** Java applications using JDBC to read, write, and query text in a relational database.

When searching for a customer named `Lan`, should the application also return `lan` and `Lán`? When sorting a list of Vietnamese names, where does `Đ` appear? Are two visually similar strings considered duplicates under a `UNIQUE` constraint? These questions cannot be answered by `PreparedStatement.setString()` or a `VARCHAR` column type alone: the outcome also depends on the **collation** applied by the database management system.

This lesson focuses on identifying, verifying, and evaluating the impact of collation on comparisons, sort order, uniqueness, and JDBC query performance. The primary SQL examples use **MySQL 8.0+** so results can be observed directly; collation names and certain behaviors cannot be copied verbatim to PostgreSQL, SQL Server, or other DBMSs.

## 1. What Does Collation Determine?

**Collation** is the set of rules a database uses to compare and order character strings. Depending on the DBMS, collation may consider:

- **Locale/language:** alphabetical ordering rules for Vietnamese or a specific language.
- **Letter case:** whether `Lan` and `lan` are treated as equivalent (*case sensitivity*).
- **Diacritics:** whether `Lan` and `Lán` are treated as equivalent (*accent sensitivity*).
- **Comparison level:** whether character variants, symbols, or Unicode representations are distinguished, depending on the rule set.
- **DBMS-specific traits:** handling of trailing spaces, combining characters, Unicode algorithm versions, and additional rules.

Distinguish three easily confused concepts:

| Concept | Role | Example |
|---|---|---|
| **Character set/encoding** | Represents and stores characters as data; determines which character repertoire can be stored | `utf8mb4` in MySQL |
| **Collation** | Determines how two text values are compared and sorted | `utf8mb4_0900_ai_ci` |
| **Data type** | Defines value format and column limits | `VARCHAR(100)`, `TEXT` |

Two columns both using Unicode and `VARCHAR(100)` can still produce different `WHERE`, `ORDER BY`, or `UNIQUE` results if their collations differ. Conversely, passing parameters properly through JDBC does not automatically pick a new comparison rule for a column.

In MySQL, common suffixes are `ci` (*case-insensitive*), `cs` (*case-sensitive*), `ai` (*accent-insensitive*), and `as` (*accent-sensitive*). For example, `utf8mb4_0900_ai_ci` ignores accents and case according to its rules; `utf8mb4_0900_as_cs` distinguishes both. These suffixes **are not universal collation names or conventions across all DBMSs**.

## 2. A Dataset to Measure the Impact

To avoid guessing alphabetical ordering by intuition, run the same dataset under different rules. The following example targets MySQL 8.0+:

```sql
CREATE TABLE contacts (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(100)
        CHARACTER SET utf8mb4
        COLLATE utf8mb4_0900_ai_ci NOT NULL,
    INDEX idx_contacts_display_name (display_name)
);

INSERT INTO contacts (id, display_name) VALUES
    (1, 'Lan'),
    (2, 'lan'),
    (3, 'Lán'),
    (4, 'Bình'),
    (5, 'Mai'),
    (6, 'mai');
```

The `display_name` column uses `utf8mb4_0900_ai_ci` and has an index to compare query cost later. The data includes both case variations and accent variations. Keep these rows when running the following queries.

### 2.1. Equality Comparison (`=`)

```sql
-- Using the column's default collation: case- and accent-insensitive.
SELECT id, display_name
FROM contacts
WHERE display_name = 'lan'
ORDER BY id;
```

With the sample table's collation, the result returns rows `1: Lan`, `2: lan`, and `3: Lán`. All three are treated as equivalent to the search string `lan` **in this SQL comparison**. That does not mean the original data was altered: `ResultSet.getString("display_name")` still reads each string exactly as stored.

Changing collation on the **query expression** while keeping the data unchanged:

```sql
SELECT id, display_name
FROM contacts
WHERE display_name COLLATE utf8mb4_0900_as_cs = 'lan'
ORDER BY id;
```

The result now contains only `2: lan`, because the comparison is now case- and accent-sensitive. This test shows that collation directly affects how many records a JDBC DAO/repository retrieves even when the query parameter stays identical.

| Compared to `'lan'` | `utf8mb4_0900_ai_ci` | `utf8mb4_0900_as_cs` |
|---|---|---|
| `'Lan'` | Equal | Different |
| `'lan'` | Equal | Equal |
| `'Lán'` | Equal | Different |

**Do not equate linguistic comparison with character-code comparison.** If the business requirement is user-friendly search, an accent-insensitive collation may fit. If you must strictly distinguish identifiers or legally significant text, choose a strict matching mechanism matching the requirement, rather than assuming similar-looking letters are identical values.

### 2.2. Sorting (`ORDER BY`) and Tied Groups

```sql
SELECT id, display_name
FROM contacts
ORDER BY display_name, id;
```

`ORDER BY display_name` uses the column's collation rules. Because `Lan`, `lan`, and `Lán` compare equal under the active comparison level, **sorting solely by `display_name` does not define the order among those three rows**. Adding `id` as a tie-breaker keeps results deterministic within tied groups, which is especially important when using `LIMIT`/`OFFSET` or pagination.

To see the order change when accent and case sensitivity are required:

```sql
SELECT id, display_name
FROM contacts
ORDER BY display_name COLLATE utf8mb4_0900_as_cs, id;
```

The specific order among characters must be verified against **the actual collation, version, and data**. Never assume all Unicode collations sort Vietnamese letters in the same order; a generic multilingual collation does not replace Vietnamese collation rules if a product requires Vietnamese dictionary order.

Point to distinguish: the `WHERE` clause decides *which rows* match, whereas `ORDER BY` decides *the order of the selected rows*. A query can use two different collations for those two purposes, but this must be intentional and checked for index impact.

### 2.3. `LIKE`, `DISTINCT`, `GROUP BY`, and `UNIQUE`

Collation also governs several operations tied to text equivalence, with details varying across DBMSs and versions:

```sql
-- MySQL 8.0+ with the sample table's collation:
SELECT id, display_name
FROM contacts
WHERE display_name LIKE 'la%'
ORDER BY id;

-- Three equivalent spellings count as only one DISTINCT value.
SELECT COUNT(DISTINCT display_name) AS distinct_names
FROM contacts
WHERE id IN (1, 2, 3);
-- distinct_names = 1

-- Count variants treated as matching the same name.
SELECT COUNT(*) AS matching_rows
FROM contacts
WHERE display_name = 'lan';
-- matching_rows = 3
```

`GROUP BY display_name` can also group variants under the collation's equivalence rules. If displaying a representative value for each group, define how that representative is selected rather than assuming which display name will be returned. For `LIKE`, case and accent sensitivity depend on the DBMS/collation; do not extrapolate MySQL behavior to PostgreSQL or SQL Server.

A column with a unique constraint also carries business semantics:

```sql
CREATE TABLE contact_aliases (
    alias VARCHAR(100)
        CHARACTER SET utf8mb4
        COLLATE utf8mb4_0900_ai_ci NOT NULL UNIQUE
);

INSERT INTO contact_aliases (alias) VALUES ('Lan');
-- The next statement violates UNIQUE because 'lan' is equivalent to 'Lan'.
INSERT INTO contact_aliases (alias) VALUES ('lan');
```

Two distinct display names can be blocked by `UNIQUE` if the collation treats them as equal. Conversely, choosing a more sensitive collation can allow creating two values that users consider the same name. When changing collation on a column that already contains data, check for **unique value conflicts** before modifying the schema.

## 3. Inspecting the Active Collation

Do not guess from OS settings, Java locale, or table names. Collation can be declared at the database, table, column, or expression level; inheritance and precedence rules depend on the DBMS.

In MySQL, inspect column configuration and session settings:

```sql
SHOW FULL COLUMNS FROM contacts;

SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME,
       CHARACTER_SET_NAME, COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME = 'contacts';

SELECT @@collation_connection AS connection_collation,
       @@character_set_connection AS connection_charset;
```

The **column** collation is the first thing to check for `WHERE display_name = ?`; **connection** collation is also worth knowing because it applies to string literals and expressions sent in SQL. When SQL combines two expressions with different collations, the DBMS has rules deciding which collation wins or may report a conflict. Do not assume connection collation overrides the collation declared on a column.

In other DBMSs:

| DBMS | Inspection/Configuration Approach | Portability Notes |
|---|---|---|
| MySQL 8.0+ | `SHOW FULL COLUMNS`, `information_schema.COLUMNS`, `COLLATE` | Uses names like `utf8mb4_0900_ai_ci`, `utf8mb4_0900_as_cs`. |
| PostgreSQL | Collation metadata in catalogs and column definitions; supports `libc` or ICU collations | Names, ICU versions, and *deterministic* properties affect behavior; no MySQL-style `_ai_ci` suffixes. |
| SQL Server | `sys.columns`, `sys.types`, `COLLATIONPROPERTY`, `COLLATE` | Many collation names contain `CI`/`CS`, `AI`/`AS`, but follow SQL Server naming and rules. |

Do not use one DBMS's `COLLATE` clause as cross-platform SQL. If a product supports multiple databases, it needs an adapter or SQL dialect along with dedicated compatibility tests.

## 4. Impact on JDBC Queries

JDBC provides standard APIs to connect, send SQL, and read results. **The database SQL engine** performs string comparisons using the configured collation; `PreparedStatement` neither turns `=` into a binary match nor applies `java.text.Collator` to table rows.

Example parameterized query with deterministic ordering:

```java
// Assume dataSource is configured for MySQL 8.0+ and the contacts table.
String inputName = "lan";
String sql = """
    SELECT id, display_name
    FROM contacts
    WHERE display_name = ?
    ORDER BY display_name, id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setString(1, inputName);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            String name = rs.getString("display_name");
            System.out.printf("%d: %s%n", id, name);
        }
    }
}
```

With the sample table, this query returns three variants of `lan`. `setString(1, inputName)` serves two key purposes: binding the value with the proper type and avoiding direct concatenation of user input into SQL. However, **a bound parameter only represents a value**; it does not select a collation or change column characteristics.

If the UI allows choosing a matching mode, map a trusted enum to a **fixed allowlist** of collation names; never interpolate a user-supplied collation string:

```java
enum SearchMode { FRIENDLY, STRICT }

SearchMode mode = SearchMode.STRICT;
String collation = switch (mode) {
    case FRIENDLY -> "utf8mb4_0900_ai_ci";
    case STRICT -> "utf8mb4_0900_as_cs";
};

String sql = "SELECT id, display_name FROM contacts "
    + "WHERE display_name COLLATE " + collation + " = ? "
    + "ORDER BY display_name COLLATE " + collation + ", id";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "lan");
    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id") + ": "
                + rs.getString("display_name"));
        }
    }
}
```

This is a **MySQL-specific SQL** example. Do not use `?` in place of a collation name: placeholders in `PreparedStatement` are for **values**, not column names, SQL keywords, or collation syntax. If the application only needs one comparison policy, it is usually simpler and more stable to define the right collation directly in the schema.

### Pagination and Sorting in Java

Suppose Java reads 20 rows from an SQL `LIMIT 20` query and then calls `Collator.getInstance(Locale.forLanguageTag("vi-VN"))` to sort the list. This result **is not guaranteed** to be the first 20 rows in the desired Vietnamese order across the entire table: the database already selected the page before Java sorted. In addition, `java.text.Collator` and the DBMS collation may use different versions or rules.

For database-side pagination, use `ORDER BY` with an appropriate collation and a unique tie-breaker key, such as `ORDER BY display_name, id`. If identical ordering rules are needed across screens, reports, and background jobs, align on a single source of rules and test with the same dataset; avoid letting each layer sort by a different definition.

## 5. Unicode, Normalization, and Error-Prone Edge Cases

A visible character can have multiple Unicode representations. For example, `á` can be the precomposed character `U+00E1`, or `a` (`U+0061`) followed by a combining acute accent (`U+0301`). The two strings look identical yet have different code-point sequences:

```java
import java.text.Normalizer;

String composed = "\u00E1";       // á: one code point
String decomposed = "a\u0301";   // a + combining acute accent

System.out.println(composed.equals(decomposed)); // false
System.out.println(
    Normalizer.normalize(composed, Normalizer.Form.NFC)
        .equals(Normalizer.normalize(decomposed, Normalizer.Form.NFC))
); // true
```

Java's `String.equals()` is not a collation-based SQL comparison. Some collations treat the two Unicode forms as equivalent, while other collations or byte comparisons may distinguish them. **NFC normalization** on input can reduce differing representations in storage, though it does not replace policy decisions on accents, case, and sort order.

When testing Vietnamese data, include cases for `Đ`/`D`, tone marks and vowel diacritics (`a`, `ă`, `â`), uppercase/lowercase, trailing spaces, and precomposed/decomposed Unicode strings. Do not guess whether `Đ` equals `D` simply because a collation name contains `_ai`: results must be measured on the actual collation. In particular, trailing-space handling can vary across collations, data types, and DBMSs.

Do not use `String.compareTo()` to mimic database `ORDER BY` results: it compares by UTF-16 code units, not locale dictionary order. Nor is `String.equalsIgnoreCase()` a mirror of case-insensitive SQL collations.

## 6. Impact on Indexes and Performance

An index on a text column stores keys matching the comparison/sorting rules of the index and DBMS. When `WHERE` or `ORDER BY` uses a rule different from the index's rule, the optimizer **may** be unable to leverage index range scans or existing index order, requiring extra processing. The degree of impact depends on the data, query plan, DBMS version, and how the expression is written.

Compare two plans in MySQL:

```sql
EXPLAIN
SELECT id, display_name
FROM contacts
WHERE display_name = 'lan'
ORDER BY display_name, id;

EXPLAIN
SELECT id, display_name
FROM contacts
WHERE display_name COLLATE utf8mb4_0900_as_cs = 'lan'
ORDER BY display_name COLLATE utf8mb4_0900_as_cs, id;
```

In an example table with only six rows, the optimizer may choose a full table scan for both queries; that **is not enough** to conclude an index has no effect. With data representative of production, compare `type`, `key`, estimated rows, and sorting details in `EXPLAIN`; when needed, measure execution time, rows read, and sort cost.

Questions to ask during evaluation:

1. Do the column's collation and the query expression's collation match?
2. Can the predicate use the index on the column directly, or is the column wrapped in a function, cast, or collation switch that changes optimization eligibility?
3. Does the query use `ORDER BY` and pagination? Is a unique tie-breaker key needed to keep ordering stable?
4. Does accent-/case-insensitive matching cause more rows to match, increasing the volume of rows to process?
5. How are repeated comparisons in `JOIN`, `GROUP BY`, `DISTINCT`, and `UNIQUE` checks affected?

If an application frequently needs two lookup modes with different semantics, consider normalized search keys, generated columns, dedicated indexes, or DBMS-appropriate functional indexes. Do not blindly apply `LOWER(column) = LOWER(?)` or force `COLLATE` on every query: such changes can skew Vietnamese diacritic semantics and index usage. Test with `EXPLAIN` and realistic data before deciding.

## 7. Evaluation Process Before Choosing or Changing Collation

A collation decision should move from user requirements to empirical evidence on data, and only then to schema changes.

| Step | Action | What to Confirm |
|---|---|---|
| 1. Define semantics | Clarify whether personal names, keywords, identifiers, and unique keys must distinguish accents/case | Business rule set, not just a collation name |
| 2. Inspect environment | Identify DBMS, version, column/connection collations, and locale support | Test SQL reflects the actual runtime environment |
| 3. Build boundary dataset | Include case variants, Vietnamese accents, `Đ`/`D`, Unicode NFC/NFD, whitespace | List of pairs that must compare equal or different per requirements |
| 4. Compare results | Run `=`, `LIKE`, `ORDER BY`, `DISTINCT`, `GROUP BY`, and `UNIQUE` checks | No business-incorrect merging or splitting of values |
| 5. Verify JDBC | Use `?` parameters, read back verbatim via `ResultSet`, test pagination | Stable data behavior from SQL to Java |
| 6. Measure performance | Compare `EXPLAIN` plans and timings on representative data | Appropriate index usage, sort cost, and rows examined |
| 7. Plan migration | Audit unique conflicts, order-dependent queries, indexes, and rollout steps | Data checks, backup, and recovery plan suited to the DBMS |

**Be cautious with schema changes:** changing a column's collation can alter query results, create duplicate unique keys, force index rebuilds, or lock tables during migration. DDL rollback support is not uniform across DBMSs; for instance, do not assume a MySQL `ALTER TABLE` can be undone with `Connection.rollback()`. Test in staging and design migrations for the specific DBMS before touching production data.

### Hands-On Exercise

On the `contacts` table from Section 2, perform and record:

1. Run `WHERE display_name = 'lan'`, then add `COLLATE utf8mb4_0900_as_cs`. Compare the returned `id` sets and explain why `PreparedStatement` can still return different results when only the SQL changes.
2. Run `ORDER BY display_name` and then `ORDER BY display_name, id`. Identify rows sharing the same collation sort key and explain the impact on pagination.
3. Try inserting `'Lan'` and `'lan'` into the `UNIQUE` column of `contact_aliases`. Explain the conflict based on collation rather than Java's `String.equals()`.
4. Run the two `EXPLAIN` statements in Section 6 on the sample data; explain why a tiny table is insufficient to prove which query is faster.
5. Add `Da`, `Đa`, `Dà`, and two Unicode forms of the same character to the test table. Record the actual results under your active collation before deciding which search mode the application needs.

**Completion criteria:** learners can explain why the same JDBC parameter can match different rows under different collations; know how to inspect the active collation; write parameterized queries with stable sorting; identify unique, Unicode, and index risks; and evaluate changes with data and query plans rather than relying on collation names.
