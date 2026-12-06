# Comparing NULL, Empty Strings, and String Comparison Behavior

A **JDBC** application can use the same `DataSource`, `PreparedStatement`, and `ResultSet` across multiple relational databases. However, the exact same Java `""` value, the same `WHERE name = ?` SQL predicate, or the same `UNIQUE` constraint **does not necessarily carry the same meaning across all DBMSs**. Differences in `NULL`, empty strings, `CHAR`/`VARCHAR` types, collations, and Unicode can cause search bugs, key collisions, data loss during migrations, or tests that pass on only one engine.

In the **Multi-Database Support** chapter of the **JDBC** module, this lesson focuses on **systematically comparing** the behavior of `NULL`, `""`, whitespace-only strings, and string comparisons. You will use parameterized SQL, `setString()`/`setNull()`, `getString()`/`wasNull()`, comparison predicates, and multi-driver tests to establish **your actual data contract** instead of assuming "a string is a string."

> **Most important point:** `NULL` is not an empty string. Specifically, **Oracle currently treats zero-length character strings as `NULL` for string types such as `VARCHAR2`**, whereas PostgreSQL, MySQL, and SQL Server normally keep `''` distinct from `NULL` in standard string columns. Furthermore, **"equality" in SQL depends on column type and collation**, not necessarily Java's `String.equals()`.

## 1. Three states to distinguish from the start

Suppose a registration form has a `display_name` field. The three inputs below can carry three distinct business meanings:

| Java Value | Possible Interpretation | In Java |
| --- | --- | --- |
| `null` | Not provided / unknown / not applicable. | `value == null` is `true`. |
| `""` | The user submitted a zero-length string. | `value != null` and `value.isEmpty()` is `true`. |
| `" "` | Contains a single space character. | Not empty; `value.isBlank()` is `true` in Java 11+. |

**There is no universal default business meaning** for these three values. Some applications preserve `""`, some treat `""` as `NULL`, and some reject blank strings altogether. Decide and document this in your API contract before designing repositories, validation, migrations, or multi-DBMS data sync.

Example:

```java
String missing = null;
String empty = "";
String spaces = "  ";

System.out.println(missing == null); // true
System.out.println(empty.isEmpty());  // true
System.out.println(spaces.isEmpty()); // false
System.out.println(spaces.isBlank()); // true (Java 11+)
```

Never call `isEmpty()`/`isBlank()` on a possibly `null` variable without checking first. `String.trim()`, `String.strip()`, and `isBlank()` follow different whitespace rules; "trim then treat empty as NULL" is an **application normalization policy**, not default JDBC behavior.

## 2. NULL in SQL: three-valued logic

SQL uses **TRUE**, **FALSE**, and **UNKNOWN** logic for comparisons involving `NULL`. For example:

```sql
-- Wrong: comparison against NULL does not return TRUE.
WHERE display_name = NULL

-- Right when searching for SQL NULL values.
WHERE display_name IS NULL

-- Right when excluding SQL NULL values.
WHERE display_name IS NOT NULL
```

Even `NULL = NULL` or `NULL <> NULL` evaluates to **UNKNOWN**, not `TRUE`. In a `WHERE` clause, only rows evaluating to **TRUE** are kept; both `FALSE` and `UNKNOWN` are filtered out.

| `display_name` Value | `display_name = 'Mai'` | `display_name <> 'Mai'` | `display_name IS NULL` |
| --- | --- | --- | --- |
| `'Mai'` | TRUE | FALSE | FALSE |
| `'An'` | FALSE | TRUE | FALSE |
| `NULL` | UNKNOWN | UNKNOWN | TRUE |

Two common mistakes:

1. `WHERE display_name <> ?` **does not** automatically include rows with `NULL`. If the business rule means "different from X **or has no name**," express `OR display_name IS NULL` or use a DBMS-supported null-safe comparison.
2. `NOT IN` with a list containing `NULL` can filter out seemingly valid rows. Logically, `1 NOT IN (2, NULL)` evaluates to UNKNOWN. When child values can be `NULL`, many queries should use `NOT EXISTS` with proper join conditions instead.

### NULL functions do not erase DBMS differences either

`COALESCE(expr, fallback)` picks the **first non-NULL** expression. `COUNT(column)` skips rows where `column` is `NULL`, while `COUNT(*)` counts every row:

```sql
SELECT COUNT(*) AS all_rows,
       COUNT(display_name) AS non_null_names
FROM customer_labels;
```

In PostgreSQL/MySQL/SQL Server, `COALESCE(NULL, '')` typically returns an empty string. **In Oracle, the literal `''` itself is treated as `NULL`**, so `COALESCE(NULL, '')` still yields `NULL`. That is why you cannot rely on `COALESCE(column, '')` as a universal expression "guaranteed to return a non-NULL string" across all DBMSs.

`NULLIF(a, b)` returns `NULL` when both expressions compare equal, yet "equal" remains governed by collation, string type, and empty-string rules. Do not treat `NULLIF(TRIM(name), '')` as an unconditionally portable migration formula.

## 3. Comparison table: NULL and empty strings across DBMSs

The table below covers **standard character string columns** and common modern DBMS behavior; verify your exact version, column type, driver, and configuration:

| Question | PostgreSQL | MySQL | SQL Server | Oracle |
| --- | --- | --- | --- | --- |
| Does `VARCHAR`/`TEXT` store `''` distinct from `NULL`? | **Yes**, for standard string types. | **Yes**, for standard string types. | **Yes**, for `varchar`/`nvarchar`. | **No** for zero-length strings in `VARCHAR2`/`NVARCHAR2`: treated as `NULL`. |
| Does `IS NULL` match a row inserted with `''`? | No, if the row actually stores an empty string. | No, if the row actually stores an empty string. | No, if the row actually stores an empty string. | **Yes**, if `''` was converted to `NULL`. |
| `LENGTH('')` or equivalent length function | `0`. | `CHAR_LENGTH('') = 0`. | `LEN('') = 0`. | `LENGTH('')` returns `NULL` because the empty literal is treated as `NULL`. |
| `getString()` on a `NULL` row | Java `null`. | Java `null`. | Java `null`. | Java `null`. |
| Comparing `'abc'` with `'ABC'` | Depends on collation/comparison rules. | Depends on collation. | Depends on collation. | Depends on collation and comparison settings. |
| Comparing `'abc'` with `'abc '` | Depends on type; `varchar`/`text` normally distinguishes them. | Depends on collation and padding attributes. | Many character-string equality checks **ignore trailing spaces**. | Depends on type and blank-padded/nonpadded comparison semantics. |

**Important limitations of this table:**

- Do not assume Oracle `CLOB`, `BLOB`, or every other type shares the same policy as `VARCHAR2`. For instance, an empty LOB can behave differently from `NULL`; check the actual column type.
- `CHAR(n)` has **space-padding** and comparison rules different from `VARCHAR`/`VARCHAR2`. Never extrapolate behavior observed on `CHAR` to all string columns.
- PostgreSQL, MySQL, SQL Server, and Oracle all offer collation, case, and accent options at various levels; **never label an entire DBMS as "always case-sensitive" or "always case-insensitive."**
- Oracle currently treats zero-length character strings as `NULL`; application designs should treat this as **deployment behavior to verify**, not build a data contract assuming every future version and data type behaves identically.

### An empty string can turn into NULL with no JDBC error

```java
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO customer_labels (id, label) VALUES (?, ?)")) {
    ps.setLong(1, 101L);
    ps.setString(2, ""); // Passes a valid zero-length Java String.
    ps.executeUpdate();
}
```

JDBC does not mandate that every DBMS store `""` as a distinct empty string. On Oracle `VARCHAR2`, a subsequent query may see `NULL` and `ResultSet.getString("label")` return Java `null`. **Do not conclude the driver "corrupted data" under some universal JDBC rule**; examine column and DBMS storage semantics.

If an API strictly requires distinguishing "not sent" from "sent empty," an application using Oracle `VARCHAR2` needs a different data model: such as a **separate status column** (indicating whether a value was supplied) or an explicit encoding/representation. Never use an arbitrary dummy character like a space: it could be valid user input, get normalized, or compare equal to an empty string under certain collations.

## 4. JDBC round-trip test example per DBMS

To know what a DBMS truly stores, test the full **Java → PreparedStatement → DBMS → ResultSet → Java** cycle using a dedicated integration-test table:

```sql
-- Example DDL for PostgreSQL/MySQL/SQL Server;
-- adjust types and migrations per DBMS as needed.
CREATE TABLE customer_labels (
    id BIGINT PRIMARY KEY,
    label VARCHAR(80) NULL
);
```

For Oracle, use the corresponding type:

```sql
CREATE TABLE customer_labels (
    id NUMBER(19) PRIMARY KEY,
    label VARCHAR2(80)
);
```

The code below uses a `DataSource`, inserts three states (`null`, `""`, and `" "`), and reads them back. All operations execute within **one test transaction** rolled back at the end to leave no fixture rows behind. Each DBMS should use its own `DataSource` pointing to a **properly authorized test database/schema**.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class StringRoundTripProbe {
    private final DataSource dataSource;

    public StringRoundTripProbe(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<ObservedValue> inspect(long firstId)
            throws SQLException {
        if (firstId < 1 || firstId > Long.MAX_VALUE - 2) {
            throw new IllegalArgumentException("Invalid firstId");
        }

        try (Connection connection = dataSource.getConnection()) {
            // Example owns its transaction; do not use under a framework
            // or transaction manager controlling the Connection.
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Example requires initial autoCommit=true");
            }
            connection.setAutoCommit(false);

            Throwable originalFailure = null;
            boolean rolledBack = false;
            try {
                insert(connection, firstId, null);
                insert(connection, firstId + 1, "");
                insert(connection, firstId + 2, " ");

                String sql = "SELECT id, label FROM customer_labels "
                           + "WHERE id >= ? AND id <= ? ORDER BY id";
                List<ObservedValue> result = new ArrayList<>();
                try (PreparedStatement ps =
                             connection.prepareStatement(sql)) {
                    ps.setLong(1, firstId);
                    ps.setLong(2, firstId + 2);
                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            long id = rs.getLong("id");
                            String label = rs.getString("label");
                            boolean sqlNull = rs.wasNull();
                            result.add(new ObservedValue(
                                    id, label, sqlNull));
                        }
                    }
                }
                return result; // finally still rolls back before returning.
            } catch (SQLException | RuntimeException failure) {
                originalFailure = failure;
                throw failure;
            } finally {
                try {
                    connection.rollback();
                    rolledBack = true;
                } catch (SQLException rollbackFailure) {
                    if (originalFailure != null) {
                        originalFailure.addSuppressed(rollbackFailure);
                    } else {
                        throw rollbackFailure;
                    }
                }
                if (rolledBack) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (originalFailure != null) {
                            originalFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
                // If rollback failed, do not force autoCommit=true:
                // the pool must handle the untrusted connection.
            }
        }
    }

    private static void insert(
            Connection connection, long id, String value)
            throws SQLException {
        String sql = "INSERT INTO customer_labels (id, label) "
                   + "VALUES (?, ?)";
        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            if (value == null) {
                ps.setNull(2, Types.VARCHAR);
            } else {
                ps.setString(2, value);
            }
            ps.executeUpdate();
        }
    }

    public static final class ObservedValue {
        public final long id;
        public final String label;
        public final boolean sqlNull;

        ObservedValue(long id, String label, boolean sqlNull) {
            this.id = id;
            this.label = label;
            this.sqlNull = sqlNull;
        }

        public String kind() {
            if (sqlNull) return "NULL";
            if (label.isEmpty()) return "EMPTY";
            if (label.isBlank()) return "BLANK";
            return "TEXT";
        }
    }
}
```

Usage, once a suitable `dataSource` is configured:

```java
StringRoundTripProbe probe = new StringRoundTripProbe(dataSource);
List<StringRoundTripProbe.ObservedValue> values =
        probe.inspect(9001L);

for (StringRoundTripProbe.ObservedValue value : values) {
    System.out.printf(
            "id=%d, kind=%s, sqlNull=%s, value=%s%n",
            value.id, value.kind(), value.sqlNull, value.label);
}
```

**Expected behavior when using `VARCHAR`/`VARCHAR2` as shown:**

| ID | `setString`/`setNull` Input | PostgreSQL/MySQL/SQL Server | Oracle `VARCHAR2` |
| --- | --- | --- | --- |
| `9001` | `setNull(..., Types.VARCHAR)` | `NULL` | `NULL` |
| `9002` | `setString(..., "")` | `EMPTY` | `NULL` |
| `9003` | `setString(..., " ")` | `BLANK` | `BLANK` |

**Note:** `getString()` returns `null` for SQL `NULL`. Call `wasNull()` **immediately after the getter** you want to check (here, right after `getString("label")`), because it reflects **the most recently read column**. With `String`, checking `label == null` already detects SQL NULL, yet `wasNull()` illustrates JDBC getter discipline and is essential for primitive getters like `getInt()`/`getLong()`.

Because the example calls `String.isBlank()`, it requires **Java 11 or later**. `firstId` must lie in an unused key range; if IDs collide or another worker modifies rows, the probe is not isolated. After rollback, confirm the table contains none of the inserted sample rows. Never run against production databases, and never assume every driver enforces identical rules for specialized string types.

## 5. Filtering by NULL and empty strings: do not bind everything to `=`

This is a classic mistake:

```java
String sql = "SELECT id FROM customer_labels WHERE label = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setNull(1, java.sql.Types.VARCHAR);
    try (ResultSet rs = ps.executeQuery()) {
        System.out.println(rs.next()); // false under standard NULL logic.
        // label = NULL never matches rows where label IS NULL.
    }
}
```

The bug is not `setNull()` failing; it is that **`label = NULL` evaluates to UNKNOWN**. To match SQL NULL rows, use `IS NULL`:

```sql
SELECT id FROM customer_labels WHERE label IS NULL;
```

### A DAO with two static SQL branches

To avoid splicing input into SQL syntax, write:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

static List<Long> findIdsByLabel(
        Connection connection, String expected)
        throws SQLException {
    String sql = expected == null
            ? "SELECT id FROM customer_labels "
              + "WHERE label IS NULL ORDER BY id"
            : "SELECT id FROM customer_labels "
              + "WHERE label = ? ORDER BY id";

    List<Long> ids = new ArrayList<>();
    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        if (expected != null) {
            ps.setString(1, expected);
        }
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                ids.add(rs.getLong(1));
            }
        }
    }
    return ids;
}
```

This is a utility method inside a Java class; the caller manages the `Connection`/transaction. It **intentionally** separates Java `null` from `""` on input. However, if the database is Oracle and `expected=""`, `setString("", ...)` behaves like `NULL`; the `label = ?` branch **does not** match rows the way `IS NULL` does. Therefore, the repository should receive **values normalized to the storage contract** or a query parameter explicitly expressing "find NULL" vs. "find empty" before executing SQL.

If the domain treats `null` and `""` as equivalent, normalize explicitly at the API boundary; if it must distinguish them, design a schema capable of representing both states across every target DBMS. Never let Oracle's quirk silently dictate business rules.

### What about NULL-safe comparisons?

Some DBMSs support `IS [NOT] DISTINCT FROM` in certain versions; MySQL has the null-safe `<=>` operator. These can intentionally compare two `NULL` values as equal, yet **you cannot assume one syntax works verbatim across all versions of PostgreSQL, SQL Server, MySQL, and Oracle**. For portability, use a per-DBMS SQL adapter or the two static `IS NULL`/`= ?` branches above, and test real behavior.

## 6. String comparison: collation matters more than the `=` operator

The statement:

```sql
SELECT id FROM customer_labels WHERE label = ?;
```

does not imply the DBMS compares **byte-by-byte** like Java's `String.equals()`. Depending on string type, column/expression/database collation, and padding rules, two distinct character sequences may compare equal, or vice versa.

| String Pair | Question to Verify | Why It Can Differ |
| --- | --- | --- |
| `"An"` and `"an"` | Is case distinguished? | Case-sensitive vs. case-insensitive collation. |
| `"cafe"` and `"café"` | Are accents/diacritics distinguished? | Accent-sensitive vs. accent-insensitive collation. |
| `"A"` and `"A "` | Do trailing spaces affect `=`? | `CHAR`/`VARCHAR` types and padding rules. |
| `"é"` and `"e\u0301"` | Are precomposed and combining Unicode forms equivalent? | Collation and Unicode normalization forms. |
| `""` and `" "` | Are empty and a single space distinct? | Oracle empty-as-NULL; padding/collation in other DBMSs. |
| `"2"` and `"10"` | Does sort order follow text or numbers? | Lexicographical comparison, numeric collation, data type. |

**Do not judge "which DBMS is right" from a single SQL query.** If the domain specifies that code `"AB12"` differs from `"ab12"`, a case-insensitive collation **breaks the contract** even when the SQL runs cleanly. Conversely, for user names where case-insensitive search is desired, a case-sensitive collation yields poor UX.

### DBMS-specific differences must be verified at deployment time

- **PostgreSQL:** `text`/`varchar` with common deterministic collations distinguish different character strings, though options exist for case-insensitive comparisons under certain conditions. `char(n)` has trailing-space rules different from `varchar`/`text`.
- **MySQL:** column collations can be case/accent-sensitive or insensitive, and **`PAD SPACE`/`NO PAD`** attributes affect trailing-space comparison. Never assume all `utf8mb4` collations behave identically.
- **SQL Server:** collation names commonly indicate flags like `CI`/`CS` and `AI`/`AS`. Many string equality comparisons apply **trailing-space padding rules**; even a case-sensitive collation is not automatically identical to Java's byte-for-byte comparison.
- **Oracle:** `VARCHAR2` does not store zero-length strings separately from `NULL`; furthermore, **blank-padded** vs. **nonpadded** comparison semantics differ depending on operand types and NLS/collation settings. Avoid projecting `CHAR` literal rules onto all `VARCHAR2` columns.

With `ORDER BY`, collations also alter sort order. Some DBMSs sort `NULL` first by default, others last; if pagination depends on stable ordering, never rely on defaults. A portable SQL way to sort `NULL` last is:

```sql
SELECT id, label
FROM customer_labels
ORDER BY CASE WHEN label IS NULL THEN 1 ELSE 0 END,
         label,
         id;
```

`id` acts as a unique tie-breaker when `label` values tie under the collation. Still, **the ordering among distinct text values remains governed by collation**, so never reuse that ordering as a shared cursor across two databases with different collations without redesigning the pagination key.

## 7. Trailing spaces, CHAR/VARCHAR, and string length

A classic pitfall when switching DBMSs:

```sql
SELECT id
FROM customer_labels
WHERE label = 'ABC';
```

On one engine, a row storing `"ABC "` can match because of padded comparison rules; on another with a different type or collation, it will not. Therefore:

- Never use `WHERE label = ''` as a portable test for **a zero-character string** across all DBMSs. In Oracle `VARCHAR2`, an empty literal is `NULL`; in SQL Server, many equality checks ignore trailing spaces.
- `CHAR(n)` commonly stores or compares with **padding**, unlike `VARCHAR(n)` for trailing spaces.
- Never treat `LEN()`, `LENGTH()`, `CHAR_LENGTH()`, or `getString().length()` as a single universal standard without agreeing on **characters, Unicode code points, bytes, or trailing spaces**. For example, SQL Server `LEN` excludes trailing spaces in many cases.
- `DATALENGTH` (SQL Server) or `OCTET_LENGTH` on supporting DBMSs helps inspect **storage byte length**, though syntax and encoding vary. Never conclude two business strings match just because their byte lengths match.

A crucial design rule: **technical codes** (SKUs, business tokens, external keys) should have different normalization and comparison rules from **free-form display names**. Do not automatically apply `TRIM`/`LOWER` to every column.

## 8. Unicode, casing, and input normalization

Two visually identical strings can contain different Unicode code point sequences. For example, `é` can be represented as one precomposed code point (`U+00E9`) or `e` followed by a combining acute accent (`U+0065 U+0301`). Under Java `String.equals()`, different forms are **not equal**, despite rendering similarly.

When the domain requires a search key with consistent rules, normalize at the application boundary:

```java
import java.text.Normalizer;
import java.util.Locale;

public final class LabelNormalizer {
    public static String normalizeForStorage(String input) {
        if (input == null) {
            return null;
        }
        // Preserve NULL vs. EMPTY; normalize Unicode form only.
        return Normalizer.normalize(input, Normalizer.Form.NFC);
    }

    public static String simpleCaseFoldForLookup(String input) {
        if (input == null) {
            return null;
        }
        return Normalizer.normalize(input, Normalizer.Form.NFC)
                .toLowerCase(Locale.ROOT);
    }
}
```

The name `simpleCaseFoldForLookup` here denotes **simple lowercasing for illustration**, **not full Unicode case folding**. Casing rules have language- and character-specific exceptions; if managing personal or legal names, choose an appropriate locale/collation policy. `NFC` unifies Unicode representations on the Java side, **without automatically changing DBMS collation or indexing**.

To compare **case-insensitively** in SQL:

```sql
SELECT id FROM customer_labels
WHERE LOWER(label) = LOWER(?);
```

This is an illustrative snippet, **not a guarantee of universal portability** across all locales, Unicode characters, or collations. Calling a function on a column can also prevent standard indexes from being used unless the DBMS has functional/computed indexes or another indexing strategy. Moreover, `LOWER()` does not strip accents or resolve all Unicode equivalences.

**Strategy for business identifiers:** when consistent cross-DBMS comparison is required, store an extra `normalized_key` computed by **one fixed Java rule**, and enforce equality/unique constraints under a tested database configuration. Do not assume Java-side normalization **automatically** eliminates SQL collation differences; test indexes, constraints, and migration data too.

## 9. LIKE searches and special characters

`LIKE` uses wildcards: `%` matches zero or more characters and `_` matches one character per DBMS rules. If user input is concatenated directly into a pattern, input containing `%` or `_` alters search semantics even when bound via `PreparedStatement`.

Example searching for a **literal substring**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

static String escapeBasicLike(String raw) {
    return raw.replace("!", "!!")
              .replace("%", "!%")
              .replace("_", "!_");
}

static List<Long> containsLiteral(
        Connection connection, String text) throws SQLException {
    if (text == null) {
        throw new IllegalArgumentException("text must not be NULL");
    }
    String sql = "SELECT id FROM customer_labels "
               + "WHERE label LIKE ? ESCAPE '!' ORDER BY id";
    List<Long> ids = new ArrayList<>();
    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, "%" + escapeBasicLike(text) + "%");
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                ids.add(rs.getLong(1));
            }
        }
    }
    return ids;
}
```

Both methods live inside a Java class; the caller manages `Connection`. This escaping handles only the **basic** wildcards `%`, `_`, and the escape character `!`. SQL Server also supports bracketed character-range patterns `[...]`; `LIKE` syntax, escape characters, collation, and Unicode behavior must be tested on **each DBMS**. For long text, full-text search may require full-text indexes or a dedicated search engine; `LIKE '%...%'` generally cannot use a standard B-tree index.

If `text=""`, the pattern becomes `"%%"`, which does not mean "column equals empty string." When searching for an **exact empty string**, use a dedicated `EMPTY` contract and handle Oracle specifically instead of disguising an empty check as `LIKE`.

## 10. UNIQUE constraints, indexes, and data migration

Differences in `NULL`/empty strings and collations directly affect **unique constraints**. Essential questions to verify before migrating DBMSs:

1. **Does a UNIQUE column allow multiple `NULL` rows?** PostgreSQL/MySQL/Oracle normally allow multiple `NULL` values under default settings, whereas **SQL Server single-column unique constraints/indexes normally allow only one `NULL` row**; filtered indexes and DBMS options can alter this. PostgreSQL also offers unique options treating `NULL` values as non-distinct in supported versions. Never treat one DBMS's rule as universal.
2. **Does `''` collide with `NULL`?** On Oracle `VARCHAR2`, both share the **same NULL state**; on other engines they are distinct. If a migration from PostgreSQL preserves both `NULL` and `''` as meaningful distinct states, loading directly into Oracle `VARCHAR2` **loses information**.
3. **Are `'ABC'` and `'abc'` treated as duplicates?** Depends on collation, index, and column type. Data valid on a case-sensitive DBMS can be rejected on a DBMS with a case-insensitive unique index.
4. **Can `'ABC'` and `'ABC '` collide?** Yes, depending on trailing-space rules—even when Java `String.equals()` returns `false`.
5. **Do indexes alter search semantics?** Unique constraints and indexes generally follow DBMS/collation comparison rules; adding functional indexes or normalized keys must be tested against the entire existing dataset.

### Minimum migration checklist

```text
Before migration:
  - Count NULL, EMPTY, and BLANK separately in the source DBMS.
  - Identify value groups that collide under new collation/case/space rules.
  - Agree on API policy: preserve empty, merge empty to NULL, or reject.
  - Ensure the target schema can represent every state that must be kept.
  - Test constraints/uniques/indexes on sample and real datasets.

After trial migration:
  - Read back via JDBC, verifying NULL/EMPTY/BLANK.
  - Reconcile row counts and business keys.
  - Compare results of WHERE = ?, IS NULL, LIKE, and ORDER BY.
  - Run multi-Connection and transaction tests if writes occur.
```

Never use `COUNT(label)` to count "non-empty" rows and assume you can compare numbers directly between Oracle and PostgreSQL: on Oracle, empty `VARCHAR2` strings stored as `NULL` are **excluded by `COUNT(label)`**, whereas on PostgreSQL empty strings **are counted**. Redefine metrics under a shared contract.

## 11. Testing multi-DBMS behavior with a test-case table

On each real DBMS/driver, create a dedicated test table, seed these values, and compare **both read-back values and SQL query outcomes**:

| Case | Value Sent from Java | What to Verify |
| --- | --- | --- |
| 1 | `null` | `getString() == null`, `wasNull()`, `IS NULL`. |
| 2 | `""` | Preserved as `EMPTY` or turned into `NULL`? What does `WHERE label = ?` return? |
| 3 | `" "` | `getString()`, `isBlank()`, does it match `''` under `=`? |
| 4 | `"ABC"`, `"abc"` | Equality, unique index, and `ORDER BY` under collation. |
| 5 | `"cafe"`, `"café"` | Accent-sensitive or accent-insensitive? |
| 6 | `"ABC"`, `"ABC "` | Trailing-space comparison and length functions. |
| 7 | `"\u00E9"` and `"e\u0301"` | Unicode composition, normalization, equality. |
| 8 | `"100%"`, `"a_b"`, `"a!b"` | Literal `LIKE` with escaping. |
| 9 | `NULL` and `''` in a unique column | Are states merged or do constraints collide? |
| 10 | `NULL` in `<>` and `NOT IN` queries | Filtered out by UNKNOWN logic? |

**How to organize tests:**

- Run the suite with a **dedicated `DataSource`** for PostgreSQL, MySQL, SQL Server, and Oracle using real DBMSs or compatible containers; **never rely on one in-memory DB** to predict another engine.
- Record **DBMS version, JDBC driver version, column type, charset, collation, isolation level**, and relevant SQL mode/NLS settings.
- Separate **shared contract assertions** (e.g., `SQL NULL` returns Java `null` on `getString`) from **engine-specific observations** (`""` on Oracle, case/accent/trailing-space equality). Enforce fixed assertions only for behavior committed to by the product.
- When an `INSERT` is rejected by a unique constraint, verify transaction state and proper rollback; do not turn an error into "assume two strings are equal" without checking collation and indexes.
- Use parameterized `PreparedStatement` with identical Java values across DBMSs instead of comparing SQL literals that might accidentally differ in type or quoting and blaming JDBC.

### Contract-based JUnit 5 assertion example

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import org.junit.jupiter.api.Test;
import java.util.List;

class StringRoundTripIT {
    // Provided per test by fixture/extension.
    private javax.sql.DataSource testDataSource;
    private boolean oracleVarchar2Semantics;

    @Test
    void readBackNullEmptyAndBlank() throws Exception {
        StringRoundTripProbe probe =
                new StringRoundTripProbe(testDataSource);
        List<StringRoundTripProbe.ObservedValue> rows =
                probe.inspect(9001L);

        assertEquals(3, rows.size());
        assertNull(rows.get(0).label);
        assertEquals("NULL", rows.get(0).kind());

        assertEquals(
                oracleVarchar2Semantics ? "NULL" : "EMPTY",
                rows.get(1).kind());
        assertEquals("BLANK", rows.get(2).kind());
    }
}
```

This is an **illustrative integration test body**; supply `testDataSource`, `oracleVarchar2Semantics`, fixtures for the target DBMS, and JUnit 5 dependencies. For case, accent, and trailing-space comparisons, **do not hardcode expectations merely by the name "MySQL" or "SQL Server"**; base expectations on the **configured collation and column type**. To run tests in parallel, use isolated schemas or ID ranges so fixture tables do not contend.

## 12. Deciding data policies at the application boundary

Three common policies govern string inputs depending on business needs:

| Policy | For `null` | For `""` | For `" "` | Suitable When |
| --- | --- | --- | --- | --- |
| **PRESERVE** | Keep NULL. | Attempt to keep EMPTY. | Keep BLANK. | Every state must stay strictly distinct, **provided the target DBMS can represent it**. |
| **EMPTY_AS_NULL** | Keep NULL. | Convert to NULL. | Keep BLANK or apply explicit rule. | An unentered string means "no value." |
| **REJECT_BLANK** | Depends on required/optional. | Reject. | Reject. | Identifiers or names must contain meaningful characters. |

Example of **merging empty to NULL** or rejecting blanks at the Java boundary:

```java
static String emptyAsNull(String value) {
    return value != null && value.isEmpty() ? null : value;
}

static String rejectBlank(String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException("Blank strings are not allowed");
    }
    return value;
}
```

If the business chooses `EMPTY_AS_NULL`, **normalize before both `INSERT` and `SELECT`** so search results remain consistent. If you choose `PRESERVE` while using Oracle `VARCHAR2`, swapping `getString`/`setString` is **not enough**; add a status flag, encoding, or different schema to store both concepts independently.

**Do not mix policies:** having the API treat `""` as valid, the DAO quietly convert it to `null`, and the service compare via `String.equals()` creates inconsistent, inexplicable behavior. Define one explicit data contract and test it end-to-end from request to DB and back.

## 13. Mistakes to avoid

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| `WHERE name = NULL` | Never matches SQL NULL rows. | `IS NULL` or a DBMS-appropriate null-safe comparison. |
| `ps.setNull(...); WHERE name = ?` expecting NULL matches | `=` against NULL evaluates to UNKNOWN. | Use static `IS NULL` SQL when filtering for NULL. |
| Assuming `""` always persists as an empty string everywhere | Oracle `VARCHAR2` may store NULL. | Run round-trip checks and define a data policy. |
| Using `COALESCE(name, '')` as a non-null default on Oracle | `''` is also NULL, yielding no non-null default. | Use a meaningful non-empty default or handle in Java. |
| Assuming `"A"` differs from `"a"` because Java `equals` does | DB may use a case-insensitive collation. | Verify collation/unique constraints and business contract. |
| Assuming `VARCHAR` never ignores trailing spaces | SQL Server/MySQL collations may pad on compare. | Test equality and trailing spaces on real column types. |
| Wrapping columns in `LOWER(column)` in every query | Changes linguistic semantics and may disable indexes. | Choose tested collations or normalized keys. |
| Relying on visual appearance without Unicode normalization | Different code-point sequences fail lookup equality. | Define Unicode normalization and lookup rules clearly. |
| Writing `LIKE '%'+input+'%'` without escaping wildcards | `%`/`_` in input act as wildcards. | Bind escaped patterns and test per-DBMS syntax. |
| Creating UNIQUE constraints on a new DB without auditing data | Legacy rows collide under case/accent/space/NULL rules. | Audit conflict groups before migration. |
| Testing on one DBMS and claiming multi-DBMS support | Misses Oracle/SQL Server/collation differences. | Run contract integration tests on target drivers/DBMSs. |

## 14. Practice exercise

A JDBC service manages customer codes `customer_code`. It runs on PostgreSQL and Oracle, with plans to add SQL Server and MySQL. Requests may send `null`, `""`, `"ABC"`, `"abc"`, and `"ABC "`. The field is queried in `WHERE customer_code = ?` and has a unique constraint.

Answer the following:

1. If `setString(1, "")` writes to an Oracle `VARCHAR2` column, what does `getString()` typically return when read back? Does this match PostgreSQL `varchar`?
2. Why does `WHERE customer_code = ?` with `setNull(1, Types.VARCHAR)` fail to find SQL `NULL` rows? What SQL works?
3. Can `COUNT(customer_code)` be used consistently across Oracle and PostgreSQL to count "rows with non-empty codes"?
4. When migrating from PostgreSQL to SQL Server, if rows `"ABC"` and `"abc"` both exist, what issue might creating a unique index encounter? What determines the outcome?
5. For `"ABC"` and `"ABC "`, why can't Java `String.equals()` predict `WHERE customer_code = ?` across all DBMSs?
6. If the API must **strictly distinguish** "field omitted" from "empty string sent," should you fix the JDBC getter or redesign the data/contract? Why?
7. A literal search input is `"50%"`. Why can `LIKE '%50%%'` return broader results than intended? How should you bind the pattern?
8. Design at least five integration test cases to run on **each** DBMS, and list which DB settings must be recorded to explain the results.

**Suggested answers:**

1. In Oracle `VARCHAR2`, zero-length character strings are normally treated as SQL `NULL`, so `getString()` returns Java `null`; PostgreSQL `varchar` keeps `""` distinct.
2. Three-valued SQL logic: `NULL = NULL` is UNKNOWN; use `WHERE customer_code IS NULL`.
3. No. Oracle folds `''` to `NULL` so `COUNT(column)` skips it, whereas PostgreSQL counts empty strings as non-NULL.
4. A unique conflict may occur if the SQL Server collation is case-insensitive; check column type, collation, and constraint/index settings.
5. SQL equality depends on collation, type, and padding; Java `String.equals()` compares character sequences under Java rules, not DBMS rules.
6. Define the contract and a **storage model capable of holding both states**; on Oracle `VARCHAR2`, changing `getString()` alone cannot recover empty-string information already folded to NULL.
7. `%` is a wildcard. Escape `%` and bind into `PreparedStatement` using a tested `LIKE ... ESCAPE` clause—never concatenate raw SQL.
8. Test NULL/EMPTY/BLANK round-trips, case/accent equality, trailing-space equality, LIKE escaping, unique collisions, Unicode normalization, and `ORDER BY`; record DBMS/driver versions, column types, collations, charsets, and relevant configuration.

**Remember:** **`NULL` differs semantically from `""` and `" "`**, yet DBMSs may **not store or compare them identically**. In JDBC, use `setNull()`/`setString()` with the right types, `getString()`/`wasNull()` to inspect read-back values, and `IS NULL` instead of `= NULL`. When targeting multiple DBMSs, test **Oracle empty-as-NULL, collations, case/accents, trailing spaces, Unicode, LIKE, and UNIQUE** on each driver and DBMS; then codify normalization policies in your data contract before migrating or writing shared repositories.
