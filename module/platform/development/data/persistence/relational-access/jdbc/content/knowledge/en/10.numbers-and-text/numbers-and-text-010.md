# Preserving String Identifiers with Leading Zeros

## 1. Leading Zeros Can Be Part of an Identifier

In a Java application accessing a relational database with **JDBC**, a value that looks like a number is not necessarily a *number for arithmetic*. An account code `"0000456789"`, a postal code `"00123"`, or a case ID `"0007"` can be an **identifier**: its characters and their sequence define the entity's identity. Therefore, `"0007"` and `"7"` may be two distinct codes under business rules, even though both represent the same arithmetic value `7`.

**Principle:** If you do not need to add, subtract, multiply, divide, or compare by numeric value, and leading zeros are meaningful, treat that value as a **string end-to-end**: input → Java → JDBC parameter → SQL column → `ResultSet` → output.

For example, suppose a system mandates that account codes consist of exactly **10 ASCII digits**:

| Representation | Value | Assessment |
| --- | --- | --- |
| Java `String` | `"0000456789"` | Retains all 10 characters, valid format |
| Java `int` | `456789` | Four leading zeros already lost |
| SQL `VARCHAR(10)` | `'0000456789'` | Stores the intact string |
| SQL `INTEGER` / `BIGINT` | `456789` | Stores numeric value only, no leading zeros |

The length **10** in this lesson is only an illustrative rule. Real codes may have different lengths, letters, hyphens, or check digits; derive the rule from business requirements rather than assuming all identifiers are digit-only strings.

## 2. Choosing the Right Data Type at Each Layer

| Layer | Recommended | Avoid When Preserving Leading Zeros |
| --- | --- | --- |
| Java/domain model | `String accountCode` | `int`, `long`, `BigInteger`, `BigDecimal` |
| Database | `VARCHAR(n)` or appropriate text type | `INTEGER`, `BIGINT`, `DECIMAL` for identifiers |
| Write via JDBC | `PreparedStatement.setString(...)` | `setInt(...)`, `setLong(...)` |
| Read via JDBC | `ResultSet.getString(...)` | `getInt(...)`, `getLong(...)` |
| JSON / API | `{"accountCode": "0000456789"}` | `{"accountCode": 456789}` |
| File import/export | Column declared as **text/string** | Automatic numeric type inference from CSV or spreadsheets |

`VARCHAR(n)` is usually preferable to `CHAR(n)` for variable-length codes: `CHAR` can append padding spaces, and how trailing spaces are returned or compared depends on the DBMS. `VARCHAR` also does not automatically guarantee "exactly 10 digits"; add validation at the application boundary and, where appropriate, database constraints using the syntax of your DBMS.

> Switching the read method to `getString()` **cannot rescue** leading zeros if the data was already stored in a numeric column. At that point, the original zero characters are no longer in the data.

## 3. Designing a Table to Store String Identifiers

For a 10-digit account code, you can create a table as follows:

```sql
CREATE TABLE account_codes (
    account_code VARCHAR(10) NOT NULL PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);
```

A valid value looks like this:

```sql
-- Example illustrating representation with SQL literals.
INSERT INTO account_codes (account_code, display_name)
VALUES ('0000456789', 'Nguyen An');

SELECT account_code, display_name
FROM account_codes
WHERE account_code = '0000456789';
```

Single quotes in SQL indicate a **string**. For user or application input, use **`PreparedStatement` and `?` parameters** as shown next, rather than concatenating values directly into SQL statements.

The primary key on `account_code` enforces uniqueness and supports lookups by code. In this example, `"0000456789"` must be stored and queried verbatim. A shorter string, such as `"456789"`, does not automatically become a 10-digit code; if actual rules require exactly 10 characters, the application must reject that input.

## 4. Writing and Reading Intact via JDBC

The following example uses `DataSource` to obtain a connection, `PreparedStatement` to pass parameters safely, and `ResultSet.getString` to read the code. `DataSource` is configured in the application's infrastructure layer; this class only handles operations on the table created above.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AccountCodeRepository {
    private final DataSource dataSource;

    public AccountCodeRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(String accountCode, String displayName)
            throws SQLException {
        requireAccountCode(accountCode);

        String sql = "INSERT INTO account_codes "
                   + "(account_code, display_name) VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, accountCode);
            statement.setString(2, displayName);
            statement.executeUpdate();
        }
    }

    public String findAccountCode(String accountCode) throws SQLException {
        requireAccountCode(accountCode);

        String sql = "SELECT account_code FROM account_codes "
                   + "WHERE account_code = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, accountCode);

            try (ResultSet resultSet = statement.executeQuery()) {
                return resultSet.next()
                        ? resultSet.getString("account_code")
                        : null;
            }
        }
    }

    private static void requireAccountCode(String accountCode) {
        if (accountCode == null || !accountCode.matches("[0-9]{10}")) {
            throw new IllegalArgumentException(
                    "Account code must consist of exactly 10 ASCII digits");
        }
    }
}
```

Usage flow:

```java
String original = "0000456789";
AccountCodeRepository repository = new AccountCodeRepository(dataSource);

repository.insert(original, "Nguyen An");
String restored = repository.findAccountCode(original);

if (!original.equals(restored)) {
    throw new IllegalStateException("Account code was altered");
}
```

Calling `insert` assumes the record does not yet exist; calling it again with the same primary key will raise a duplicate key error. When no record is found, `findAccountCode` returns `null`. Real-world applications may return `Optional<String>` or a domain object to represent the not-found case.

Details to note:

1. **`setString(1, accountCode)`** passes all characters, including leading zeros. JDBC parameter indices start at **1**.
2. **`getString("account_code")`** retrieves the text column value as a string. Do not switch to `getLong` or `getInt` just because all characters are digits.
3. **`try-with-resources`** closes `ResultSet`, `PreparedStatement`, and `Connection` even when `SQLException` occurs. With a connection pool, `close()` typically returns the connection to the pool as configured on the `DataSource`.
4. **`matches("[0-9]{10}")`** verifies the entire string consists of exactly 10 digits from `0` to `9`. This check reflects **the example rule**, not a universal standard for all identifier types.

## 5. Mistakes That Strip Leading Zeros

### Converting a String to a Numeric Type and Back

```java
String input = "0000456789";

long numeric = Long.parseLong(input);     // 456789
String damaged = Long.toString(numeric);  // "456789"

System.out.println(input.equals(damaged)); // false
```

`Integer.parseInt`, `Long.parseLong`, or other numeric types do not preserve original character formatting. For long codes, numeric conversion can also cause range overflow errors. Nor should you reformat with `String.format("%010d", numeric)` to "repair" data when length rules are unknown: from the number `123`, you cannot tell whether the original code was `"123"`, `"0123"`, or `"00123"`.

### Choosing a Numeric Column or the Wrong Setter

```java
// Wrong when account_code must preserve the characters "0000456789":
statement.setLong(1, 456789L);

// Right for an account_code VARCHAR(10) column:
statement.setString(1, "0000456789");
```

Do not expect the JDBC driver or database to add leading zeros automatically. Even if passed via `setString`, a **numeric SQL column** can still coerce the value into a number and discard formatting. Keep the right type on **both sides**.

### Letting External Systems Infer Types Automatically

In JSON, output the code as a string:

```json
{
  "accountCode": "0000456789"
}
```

When importing CSV or loading data in spreadsheet software, enclosing values in CSV double quotes **does not always stop** the software from auto-detecting them as numbers. Explicitly declare imported columns as text, inspect data after import, and preserve strings across every intermediate step. When exporting data to other systems, API contracts or file formats must also specify **string type**.

### Modifying Identifier Values Without Authorization

Do not automatically call `trim()`, prepend zeros, remove hyphens, or change case unless those operations are explicitly permitted by business rules. If a code is only valid when it has 10 ASCII digits as in the example, **reject** malformed strings and request corrected input; silently fixing them can turn one code into another.

## 6. Comparing, Searching, and Sorting

Lookups should compare string to string:

```sql
SELECT account_code
FROM account_codes
WHERE account_code = ?;
```

Bind the parameter with `setString`. Avoid casting `CAST(account_code AS INTEGER)` or casting the parameter to a number in the lookup predicate: casting can make distinct identifiers indistinguishable, fail when codes are too long, and hurt index usage.

**String sorting** differs from numeric sorting. For fixed-length codes containing only ASCII digits, lexicographical order usually matches arithmetic order (for instance, `"0002" < "0010"`). With varying lengths, `"10"` can sort before `"2"` when sorted as strings. Choose sorting behavior according to business requirements, but do not change the storage type solely to get numeric sort order.

For codes with letters or whitespace, comparisons also depend on the database **collation** (case sensitivity, trailing spaces, etc.). If the system requires exact character-by-character matching, specify normalization rules and configure matching comparison settings on your DBMS. The 10-ASCII-digit example here avoids most of those ambiguities.

## 7. If Data Has Already Lost Leading Zeros

Suppose a `BIGINT` column currently stores `456789`. From this data alone, **the original string cannot be recovered with certainty**: `"456789"`, `"0456789"`, and `"0000456789"` all yield that same number. There are two paths forward:

- **When a reliable original source exists:** re-read the code from the original record, source system, or backup that still retains the full string; reconcile before migrating to a text column.
- **When a confirmed fixed-length rule exists:** you can reconstruct codes by rule, such as left-padding zeros to 10 digits, though this is a **reconstruction rule**, not proof of the original string. Check for duplicate codes, exceptions, and impacts on linked keys before updating.

When migrating a schema from a numeric column to a text column, merely running `CAST` on the numeric value to `VARCHAR` still produces `"456789"`; changing the column type alone does not restore lost zeros.

## 8. Testing End-to-End Data Preservation

An integration test should write the code via `setString`, read it back via `getString`, and compare **exact strings** with `String.equals`. Test at least the following cases:

| Input | Expectation Under the 10-Digit Example Rule |
| --- | --- |
| `"0000456789"` | Valid; reads back identically as `"0000456789"` |
| `"0000000000"` | Valid; does not turn into `"0"` |
| `"456789"` | Rejected because it has only 6 digits |
| `"000045678A"` | Rejected because it contains a letter |
| `" 0000456789"` | Rejected because it contains whitespace |
| `null` | Rejected before JDBC operations |

Beyond the JDBC path, test round-trips through APIs, messages, and import/export files if the application has those channels. In particular, test with **multiple leading zeros**, not just a single zero, since type conversion bugs may not surface with test data lacking leading zeros.

**Key takeaway:** An identifier is a label for identity, not an arithmetic quantity. With JDBC, consistency across `String` in Java, `VARCHAR` in SQL, `PreparedStatement.setString` on write, and `ResultSet.getString` on read is the foundation for preserving leading zeros; validation and testing ensure correctness throughout the entire system.
