# Writing Parameterized SQL and JSON Test Data — Java 15+ Hands-on Exercise

> **Context:** Java 15 is the learning module name; `PreparedStatement` has long been part of JDBC and is **not a new Java 15 feature**. Separating SQL structure from data remains the standard approach in modern Java versions. This exercise uses **Java 17 or later**, JDBC, an in-memory H2 database, and Jackson 3 to read a JSON test case suite. All library versions in the sample belong to current release lines.

## 1. Objectives and Expected Outcomes

After this lesson, you should be able to:

1. Explain why concatenating user data directly into a SQL statement leads to **SQL injection** and how to bind `?` parameters with `PreparedStatement`.
2. Write fixed SQL with a **tenant** filter condition and bind both the tenant ID and the search value in the correct order.
3. Build a **JSON test cases** suite verifying normal values, single quotes, Unicode, SQL-injection-like strings, `%`/`_` characters, not-found data, wrong types, `null`, and missing fields.
4. Test JSON parsing errors separately from validation errors; define expectations per case using record IDs instead of merely asking "did it throw an exception?".
5. Run a real Java program with JDBC/H2, verify results yourself, and apply the same principles to project integration tests.
6. Recognize the boundaries of parameterization: placeholders bind **values**, whereas table names, column names, sort directions, and SQL structure must be controlled via source code/allowlists.

Data flow used in the example:

```text
cases.json (test data)
    |
    v
Jackson JsonMapper -> JsonNode -> check type, null, length
    |
    v
String title  +  tenantId from trusted context
    |
    v
PreparedStatement: SELECT ... WHERE tenant_id = ? AND title = ?
    |                                   |                 |
    |                             setLong(1, ...)    setString(2, ...)
    v
JDBC driver -> database -> ResultSet -> List<Integer>
    |
    v
Compare with expectedIds in JSON
```

**Core principle:** JSON test data contains two distinct kinds of information. `title` is **simulated application input**; `expectedIds`/`error` are **expectations exclusively for the test suite**, never to be treated as client-supplied SQL conditions. In a real application, the tenant ID must come from an authenticated and authorized context, not by trusting an arbitrary tenant ID sent in JSON.

## 2. How Parameterized SQL Works

### 2.1. The Unsafe Way: Concatenating Input into SQL Syntax

This is an **anti-pattern illustration—do not use in production**:

```java
String unsafeSql = "SELECT id FROM documents WHERE title = '" + userTitle + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(unsafeSql);
```

When `userTitle` is `x' OR 1=1 --`, the data can alter the SQL condition because the single quote closes the literal, `OR 1=1` adds an always-true condition, and `--` starts a comment in many SQL dialects. The exact impact depends on the dialect, the full SQL statement, and database permissions; the key concern is that **input has been interpreted as syntax**.

It is equally unsafe to call `prepareStatement` **after** string concatenation:

```java
String alreadyUnsafe =
        "SELECT id FROM documents WHERE title = '" + userTitle + "'";
PreparedStatement ps = connection.prepareStatement(alreadyUnsafe);
```

`prepareStatement` cannot undo the fact that untrusted data was already placed into the SQL text.

### 2.2. The Right Way: Fixed SQL Structure, Separately Bound Values

```java
String sql =
        "SELECT id FROM documents WHERE tenant_id = ? AND title = ? ORDER BY id";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, trustedTenantId);
    ps.setString(2, userTitle);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getInt("id"));
        }
    }
}
```

This is an **illustrative snippet assuming `connection`, `trustedTenantId`, and `userTitle` already exist**; the complete standalone program is in Section 3.

- `?` is a parameter marker for a **value**; JDBC indices start at **1**, not 0.
- `setLong(1, ...)` and `setString(2, ...)` pass values with types to the driver, separated from the fixed SQL syntax.
- `'`, spaces, `--`, or `OR` inside `userTitle` become literal data to compare against the `title` column.
- `executeQuery()` returns a `ResultSet` for `SELECT`; `executeUpdate()` is used for `INSERT`, `UPDATE`, and `DELETE` when you want the affected row count. For multiple inserts in a batch, you can use `addBatch()` and `executeBatch()`.
- `try-with-resources` releases `PreparedStatement` and `ResultSet` even if querying or data mapping fails.
- Parameterization **does not automatically grant read authorization** and does not guarantee correct query logic; the application still needs authorization checks, tenant isolation, transaction boundaries, result limits, and schema constraints.

## 3. Complete Sample Project Running on Java 17+

The example uses **H2 2.5.252** as an in-memory JDBC database, **Jackson 3.2.4** to read JSON, and **Maven** to compile. Each run creates fresh data; no external database server installation is required.

Directory structure:

```text
sql-json-lab/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       └── SqlJsonWorkshop.java
        └── resources/
            └── cases.json
```

In an existing Gradle/Spring Boot project, you can use dependencies managed by its BOM and place the JSON suite into test resources; Maven is used here solely so the exercise runs standalone.

### 3.1. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo</groupId>
  <artifactId>sql-json-test</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.5.252</version>
    </dependency>
    <dependency>
      <groupId>tools.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>3.2.4</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.6.2</version>
      </plugin>
    </plugins>
  </build>
</project>
```

The sample targets Java 17 as a common baseline; `JsonMapper` and `JsonNode` belong to **Jackson 3** under the `tools.jackson.*` package. Jackson 3 provides new methods such as `isString()` and `stringValue()`; avoid deprecated legacy aliases when writing new code. If a project uses Jackson 2.x, packages and APIs differ—follow the version managed by the project and do not mix Jackson 2 and 3 dependencies arbitrarily.

### 3.2. `src/main/resources/cases.json`: Test Data and Expected Results

```json
{
  "cases": [
    {"name":"exact match", "title":"Java 15", "expectedIds":[1]},
    {"name":"apostrophe", "title":"O'Reilly", "expectedIds":[2]},
    {"name":"unicode", "title":"Vietnamese document", "expectedIds":[3]},
    {"name":"SQL injection-looking literal", "title":"x' OR 1=1 --", "expectedIds":[4]},
    {"name":"percent and underscore", "title":"50%_done", "expectedIds":[5]},
    {"name":"tenant isolation", "title":"Internal", "expectedIds":[]},
    {"name":"not found", "title":"Missing", "expectedIds":[]},
    {"name":"missing title", "error":"TITLE_REQUIRED"},
    {"name":"JSON null", "title":null, "error":"TITLE_REQUIRED"},
    {"name":"wrong numeric type", "title":15, "error":"TITLE_TYPE"},
    {"name":"wrong object type", "title":{"x":1}, "error":"TITLE_TYPE"},
    {"name":"blank title", "title":"   ", "error":"TITLE_BLANK"},
    {"name":"too long", "title":"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", "error":"TITLE_TOO_LONG"}
  ]
}
```

This is a **single valid JSON file** containing 13 scenarios. When input is valid, `expectedIds` contains the IDs that must be returned. When input violates the business contract, `error` is the expected error code; JSON `null` differs from a **missing field** in JSON, though this exercise intentionally maps both to `TITLE_REQUIRED`. The `name` field is used only to describe test failures.

Key cases:

- `apostrophe` proves that a single quote is treated as data and still finds the right row.
- `SQL injection-looking literal` verifies that `x' OR 1=1 --` is **actually stored in the DB** and the query must return only ID 4. This is stricter than checking "did not crash": if concatenated into SQL, it would risk altering query logic.
- `percent and underscore` uses `title = ?`, so `%` and `_` are ordinary characters, not wildcards; `LIKE` has different semantics (see Section 6).
- `tenant isolation` targets a real row in another tenant and must return an empty array.
- `wrong numeric type` and `wrong object type` prove that the parser/validator does not coerce numbers or objects into a title string.
- `too long` confirms the application rejects input exceeding the example's limit before the driver executes SQL.

To test **malformed JSON**, you cannot place an invalid JSON fragment inside `cases.json` because that would make the entire fixture unparseable. The program tests a separate `{"title":` fragment to assert that the parser throws an error. Separating **JSON syntax errors** from **post-parse data contract errors** is essential in test design.

### 3.3. `src/main/java/demo/SqlJsonWorkshop.java`

```java
package demo;

import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import java.io.InputStream;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

public final class SqlJsonWorkshop {
    private static final JsonMapper JSON = new JsonMapper();

    // Only convert an actual JSON String to a Java String; do not coerce Number/Object to text.
    static String requireTitle(JsonNode test) {
        JsonNode title = test.path("title");
        if (title.isMissingNode() || title.isNull())
            throw new IllegalArgumentException("TITLE_REQUIRED");
        if (!title.isString())
            throw new IllegalArgumentException("TITLE_TYPE");

        String value = title.stringValue();
        if (value.isBlank())
            throw new IllegalArgumentException("TITLE_BLANK");
        if (value.length() > 120)
            throw new IllegalArgumentException("TITLE_TOO_LONG");
        return value;
    }

    // trustedTenant is supplied by a trusted caller, not taken from JSON.
    static List<Integer> findIds(Connection conn, long trustedTenant, String title)
            throws Exception {
        String sql =
                "SELECT id FROM documents WHERE tenant_id = ? AND title = ? ORDER BY id";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, trustedTenant);
            ps.setString(2, title);

            try (ResultSet rs = ps.executeQuery()) {
                List<Integer> ids = new ArrayList<>();
                while (rs.next()) ids.add(rs.getInt("id"));
                return ids;
            }
        }
    }

    // Seed explicit data, including a string that looks like SQL injection.
    static void seed(Connection conn) throws Exception {
        try (Statement stmt = conn.createStatement()) {
            stmt.executeUpdate("CREATE TABLE documents "
                    + "(id INTEGER PRIMARY KEY, tenant_id BIGINT NOT NULL, "
                    + "title VARCHAR(120) NOT NULL)");
        }

        Object[][] rows = {
            {1, 7L, "Java 15"},
            {2, 7L, "O'Reilly"},
            {3, 7L, "Vietnamese document"},
            {4, 7L, "x' OR 1=1 --"},
            {5, 7L, "50%_done"},
            {6, 8L, "Internal"}
        };

        try (PreparedStatement ps = conn.prepareStatement(
                "INSERT INTO documents (id, tenant_id, title) VALUES (?, ?, ?)")) {
            for (Object[] row : rows) {
                ps.setInt(1, (Integer) row[0]);
                ps.setLong(2, (Long) row[1]);
                ps.setString(3, (String) row[2]);
                ps.addBatch();
            }
            ps.executeBatch();
        }
    }

    public static void main(String[] args) throws Exception {
        try (Connection conn = DriverManager.getConnection(
                "jdbc:h2:mem:sqljson", "sa", "")) {
            seed(conn);

            try (InputStream in =
                         SqlJsonWorkshop.class.getResourceAsStream("/cases.json")) {
                if (in == null) throw new IllegalStateException("Missing cases.json");

                JsonNode root = JSON.readTree(in);
                if (root == null || !root.path("cases").isArray())
                    throw new IllegalArgumentException("cases must be a JSON array");

                int passed = 0;
                for (JsonNode test : root.path("cases")) {
                    String name = test.path("name").stringValue();

                    try {
                        String title = requireTitle(test);

                        if (!test.path("error").isMissingNode())
                            throw new AssertionError("Expected error in " + name);

                        List<Integer> expectedIds = new ArrayList<>();
                        for (JsonNode id : test.path("expectedIds"))
                            expectedIds.add(id.asInt());

                        List<Integer> actualIds = findIds(conn, 7L, title);
                        if (!expectedIds.equals(actualIds))
                            throw new AssertionError(name + ": expected " + expectedIds
                                    + ", actual " + actualIds);

                    } catch (IllegalArgumentException badValue) {
                        JsonNode error = test.path("error");
                        if (error.isMissingNode()
                                || !badValue.getMessage().equals(error.stringValue()))
                            throw new AssertionError(
                                    name + ": unexpected validation failure", badValue);
                    }
                    passed++;
                }

                // Malformed JSON syntax test, separated from the valid fixture file.
                try {
                    JSON.readTree("{\"title\":");
                    throw new AssertionError("Malformed JSON was accepted");
                } catch (JacksonException expectedFailure) {
                    passed++;
                }

                System.out.println("PASS " + passed + " cases");
            }
        }
    }
}
```

Explanation of design decisions in the program:

1. `root.path("cases")` and `test.path("title")` detect missing fields via `isMissingNode()`; JSON `null` is detected via `isNull()`. `isString()` from Jackson 3 checks the exact data type, and `stringValue()` retrieves the value without implicitly converting numbers or objects.
2. `findIds` builds SQL solely from source-controlled literals. Both `tenant_id` and `title` are bound via `?`; attack strings are never treated as expressions by the SQL parser.
3. `ORDER BY id` guarantees a deterministic result order for `List<Integer>` comparison. Having a deterministic order prevents tests from silently depending on the execution plan.
4. `seed` inserts 6 rows, with ID 6 belonging to tenant 8. The test always queries with tenant 7; it must not see ID 6 even when the client searches for its exact title.
5. `addBatch` and `executeBatch` initialize data through a `PreparedStatement`. `Statement` is used only for the **fixed** developer-written `CREATE TABLE` statement; there is no concatenation of input.
6. `AssertionError` immediately fails the test when results or error codes diverge from expectations. `IllegalArgumentException` is an intentional validation error; invalid JSON syntax is checked separately with `JacksonException`.
7. In production, separate the repository, DTO validation, test fixtures, and test runner into distinct layers; they are combined in one file here so learners can verify end-to-end behavior immediately.

### 3.4. Running and Comparing Stdout

Ensure Maven 3.9+ and JDK 17+ are available; from the `sql-json-lab` directory, run:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.SqlJsonWorkshop
```

Program output when libraries download successfully and all checks pass:

```text
PASS 14 cases
```

**This result was verified on JDK 24, Maven 3.9.12**, with H2 2.5.252 and Jackson 3.2.4. Thirteen cases from JSON plus one malformed-JSON case make 14 checks. If any case fails, the program throws `AssertionError` and the build fails. In real CI, structure the checks as JUnit Jupiter tests in the `test` phase so `mvn test` runs them by default; the sample above uses `exec:java` as instructed.

## 4. Expected Results and How to Read Each Test Group

| Case | Does SQL Run? | Expected Result | Meaning |
| --- | --- | --- | --- |
| `exact match` | Yes | `[1]` | Query finds the exact title |
| `apostrophe` | Yes | `[2]` | Single quote is preserved as data |
| `unicode` | Yes | `[3]` | UTF-8 in fixture and JDBC is preserved accurately |
| `SQL injection-looking literal` | Yes | `[4]` | Special input matches only one row without altering SQL |
| `percent and underscore` | Yes | `[5]` | With `=`, `%` and `_` are not wildcards |
| `tenant isolation` | Yes | `[]` | Row 6 exists but belongs to a different tenant |
| `not found` | Yes | `[]` | No match is a valid empty result |
| `missing title` | No | `TITLE_REQUIRED` | Distinguishes absent field |
| `JSON null` | No | `TITLE_REQUIRED` | Distinguishes JSON `null` from Java String literal `"null"` |
| `wrong numeric type` | No | `TITLE_TYPE` | Prevents coercing `15` to `"15"` |
| `wrong object type` | No | `TITLE_TYPE` | Prevents using `{"x":1}` as a title |
| `blank title` | No | `TITLE_BLANK` | Rejects whitespace-only input |
| `too long` | No | `TITLE_TOO_LONG` | Enforces the example's 120 UTF-16 code-unit limit |
| malformed JSON text | No | `JacksonException` | Rejects invalid JSON at parse time |

`expectedIds` expectations **cannot be used as actual results**. The test must read results from `ResultSet`, compare each ID against the JSON array, and fail on mismatch. If you only check row count or "no exception thrown", a query bug returning extra rows can easily slip through.

In larger test suites, name cases to reflect business intent rather than `test1`, `test2`. Document **setup -> input -> expected behavior -> post-run DB state**. For write operations, also verify that data outside the intended scope was not modified.

## 5. Distinguishing Valid JSON, Valid Data, and Safe SQL Queries

Three validation gates address three different problems.

**Gate 1 — JSON syntax:** does the input parse as valid JSON? `{"title":"ok"}` is valid JSON; `{"title":` is invalid because it lacks a value and closing brace. Use a dedicated JSON parser. Do not parse with `String.split`, homemade regexes, or manual quote stripping, because JSON involves escapes, Unicode, nested objects/arrays, and non-trivial syntax rules.

**Gate 2 — schema/validation:** valid JSON is not necessarily acceptable application data. `{"title":15}` is valid JSON, but this exercise requires `title` to be a string. `{"title":null}` or `{}` is also syntactically valid, yet lacks a title to search for. Validation must express the contract: types, required fields, lengths, allowed characters, value ranges, element counts, and nesting/payload limits.

**Gate 3 — SQL binding/authorization:** a valid string value **can still contain** `'`, `--`, `;`, or SQL-like content. Never use input validation as a substitute for parameter binding. Conversely, using `PreparedStatement` does not replace authorization checks for reading/modifying data or limiting overly expensive queries.

Examples of three different inputs:

```json
{"title":"O'Reilly"}
```

```json
{"title":15}
```

```text
{"title":
```

The first case is valid JSON with a valid title and is bound verbatim into SQL. The second is valid JSON but fails with `TITLE_TYPE`. The last cannot be parsed and fails with a syntax error before reaching validation.

### 5.1. JSON and SQL `NULL` Are Not Completely Equivalent

Three situations must be specified separately in an API contract:

- **Missing field:** `{}` — there is no `title` property.
- **Field with JSON `null`:** `{"title":null}` — the property exists with JSON null value.
- **Field with string `"null"`:** `{"title":"null"}` — an ordinary four-character string, **not SQL NULL**.

If business requirements allow sending `null` to update a nullable column, bind it via JDBC with an explicit SQL type, for example:

```java
// Illustration assuming a PreparedStatement updatePs with a nullable VARCHAR column.
if (note == null) {
    updatePs.setNull(1, java.sql.Types.VARCHAR);
} else {
    updatePs.setString(1, note);
}
```

Do not insert null into SQL text by concatenating `"NULL"`; do not use `WHERE col = NULL` because SQL requires `IS NULL` to check for null (and in three-valued logic, `col = NULL` does not evaluate to TRUE). If an API distinguishes "field omitted" from "null sent to clear the value", design DTO/patch semantics to reflect that distinction clearly.

### 5.2. Testing Numbers, Dates/Times, and Unicode

The example uses only `INTEGER`, `BIGINT`, and `VARCHAR` columns, but real systems must verify type compatibility:

- Numeric IDs: parse with range checks; do not allow JSON `"15"` in place of a JSON number if the contract requires a number.
- Monetary values: prefer `BigDecimal` and SQL `DECIMAL(p,s)`, avoiding `double` with exact currency expectations.
- Dates: use `LocalDate` and corresponding JDBC mappings; timestamps with time zones require consistent storage types and zones.
- Unicode: use UTF-8 fixtures and include accented characters (such as Vietnamese diacritics), emoji/supplementary code points, and special whitespace. `String.length()` counts UTF-16 code units; business length limits must clarify whether they count bytes, code points, or code units.
- Very long strings, oversized arrays, or deep nesting: enforce request/parser size limits, result limits, and query timeouts. Do not let unbounded test data exhaust memory/CPU.
- `null` values read from `ResultSet`: with primitive getters such as `getInt()`, use `wasNull()` when you need to distinguish SQL NULL from `0`.

## 6. Commonly Misunderstood SQL Variants

### 6.1. `LIKE`: Preventing SQL Injection Is Not Enough Against Unintended Wildcards

In the Section 3 query, `title = ?` performs an exact literal comparison. If changed to `title LIKE ?`, `%` and `_` become wildcards under `LIKE` semantics. Parameterization still prevents them from altering SQL structure, but **does not automatically escape wildcards**.

When business logic needs a literal substring search, use an application-chosen escape character:

```java
static String escapeLikeLiteral(String text) {
    return text.replace("!", "!!")
               .replace("%", "!%")
               .replace("_", "!_");
}

// Illustration: SQL and ? are fixed; escapedTerm is bound with setString.
String sql = "SELECT id FROM documents WHERE tenant_id = ? "
           + "AND title LIKE ? ESCAPE '!' ORDER BY id";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, trustedTenantId);
    ps.setString(2, "%" + escapeLikeLiteral(searchTerm) + "%");
    // executeQuery() and process ResultSet as before.
}
```

The snippet illustrates standard SQL usage; verify escape syntax and behavior on your actual production database. The escape character `!` is written in a fixed SQL literal, not taken from input. Add tests for `"50%_done"`, `"!"`, `"a!%b"`, and empty strings according to the search contract.

### 6.2. Do Not Bind Table Names, Column Names, or `ORDER BY` with `?`

Parameter markers represent **values** only in allowed positions; they never become identifiers or SQL keywords. For example, `ORDER BY ?`, even if accepted by a database, **does not select a column by a user-provided name**, and does not solve dynamic sorting requirements.

Use a fixed mapping and reject values outside an allowlist:

```java
static String trustedOrderBy(String requestedSort) {
    return switch (requestedSort) {
        case "title" -> "title ASC, id ASC";
        case "newest" -> "id DESC";
        default -> throw new IllegalArgumentException("SORT_NOT_ALLOWED");
    };
}

// Only concatenate tokens produced by a source-controlled switch.
String sql = "SELECT id FROM documents WHERE tenant_id = ? ORDER BY "
        + trustedOrderBy(sortOption);
```

**Important:** `sortOption` must never be concatenated directly into SQL. If direction, table, or column choices exist, map every valid option to **fixed developer-defined** identifiers/keywords. Authorization must still verify that the user has access to the data being sorted.

### 6.3. `IN` Clauses with Variable Item Counts

A single `?` placeholder cannot stand in for a list of `IN` values by passing a string `"1,2,3"`. The right way is to generate the **exact number of markers** from a bounds-checked list and bind each value individually:

```java
// Illustration: ids is a validated list of Integers.
if (ids.isEmpty()) return List.of(); // Inside a method returning List<Integer>.
if (ids.size() > 100) throw new IllegalArgumentException("TOO_MANY_IDS");

String placeholders = String.join(",",
        java.util.Collections.nCopies(ids.size(), "?"));
String sql = "SELECT id FROM documents WHERE tenant_id = ? "
           + "AND id IN (" + placeholders + ") ORDER BY id";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, trustedTenantId);
    for (int index = 0; index < ids.size(); index++) {
        ps.setInt(index + 2, ids.get(index));
    }
    // executeQuery() then iterate ResultSet; tenant condition remains mandatory.
}
```

This is an **illustrative snippet inside a method** where `ids`, `connection`, and `trustedTenantId` already exist and the method returns `List<Integer>`; it is not a standalone Java program. Only concatenate `?` markers generated by the program itself—never concatenate JSON IDs directly into SQL text. Enforce an upper bound on ID count, handle empty arrays explicitly, and test performance.

### 6.4. `PreparedStatement` and Transactions for Writes

The example uses `SELECT` for reading data. When moving to `INSERT` or `UPDATE`:

- Bind every user value as data. Check the row count from `executeUpdate()` to detect unexpected updates.
- When multiple statements must succeed or fail together, use transactions (`setAutoCommit(false)`, `commit()`/`rollback()`), and restore connection state if using a pool.
- Avoid logic such as `UPDATE documents SET title = ?` missing `WHERE tenant_id = ? AND id = ?`: parameterized SQL can still overwrite **an entire table** if the filter clause is omitted.
- Avoid logging parameters containing secrets/PII alongside queries; for diagnostics, log error codes and minimal information needed to reproduce.

## 7. Reliable Testing on Real Databases and Test Databases

In-memory H2 is well suited for hands-on exercises and checking general JDBC principles, but it **does not prove** that a SQL query behaves identically on PostgreSQL/MySQL/SQL Server/Oracle in every case. Differences arise in `JSON/JSONB` types, collation, Unicode sorting, transaction isolation, `LIKE` escaping, indexing behavior, and dialect-specific operators.

A sound project strategy:

1. **Validator unit tests:** use JSON fixtures to test missing/null/wrong-type/oversized fields; no DB is needed for these cases.
2. **Repository integration tests:** run real SQL with pre-created schema and data. Test happy paths, injection-like literals, tenant isolation, SQL NULLs, duplicate keys, update counts, and rollbacks.
3. **Database parity tests:** for production-DB-specific features, run tests on the compatible engine/version itself (e.g., database containers in CI). H2 is merely a convenient test database for demos.
4. **API tests:** send real HTTP JSON and verify status codes, error bodies, response IDs, and authentication/authorization. Malformed JSON errors and schema errors must produce clear, consistent responses.
5. **Performance/limit tests:** verify JSON array lengths, string lengths, paging, SQL timeouts, and large-payload cases. Run with bounded test data containing no real secrets.

If using JUnit Jupiter (currently in the JUnit 6 line as well), split each case into `@ParameterizedTest` or `@Test`, place dataset fixtures under `src/test/resources`, and let the build task execute them automatically. When tests use transactions, ensure rollback/cleanup so cases remain independent and repeatable. Do not overuse `PreparedStatement` mocks in place of integration tests: mocks prove which methods were called, not how the SQL statement and driver actually behave.

### 7.1. Designing JSON Test Data in Contrast Pairs

| Input Group | Contrast Pair | Risk Detected |
| --- | --- | --- |
| Normal strings | `Java 15` / `java 15` | Whether collation is case-sensitive |
| Quotes | `O'Reilly` / `O''Reilly` | Altering quotes contrary to contract, wrong results |
| Injection-looking | `x' OR 1=1 --` / `x` | SQL concatenation returning extra rows |
| Wildcards | `50%_done` / `50ABdone` | Confusing `LIKE` with `=`, unintended wildcards |
| Tenant | Same title in tenant 7 and tenant 8 | Cross-tenant data leakage |
| Unicode | NFC / NFD, Vietnamese accents, emoji | Different normalization or unexpected collation |
| JSON fields | missing / null / `""` / `"   "` | Incorrectly collapsing distinct input states |
| Numeric boundaries | `0` / `-1` / out-of-range numbers | Coercion, overflow, query failure |
| SQL nullable | JSON null / string `"null"` | Confusing SQL NULL with literal text |
| Malformed syntax | Truncated JSON / invalid JSON escapes | Parser must reject before reaching DB |

Do not assume two strings differing in case or Unicode normalization form are equivalent; that is a **business decision coupled with DB collation/indexing**. In tests, base expectations on the product contract and chosen database configuration.

### 7.2. Testing "No Data Modification" When Input Contains SQL Payloads

For `SELECT`, beyond comparing exact `expectedIds`, you can:

- Check row counts in the test table before/after inputs containing `'`, `;`, and `--`.
- Verify that a row belonging to another tenant never appears in results.
- Ensure the driver does not accept multiple statements chained from input data.
- Verify that the user reads **only the permitted set of rows** under application rules. Protecting query syntax and enforcing authorization are two separate responsibilities.

There is no need to "attack" real data; all examples use an in-memory DB initialized inside the test.

## 8. Common Mistakes to Avoid

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Concatenating `title` into SQL before creating `PreparedStatement` | SQL injection already happened when building the query | Write fixed SQL text with `?`, bind data separately |
| Manually escaping single quotes `'` with string replacement | Cannot cover each database's quoting/encoding rules | Use typed `setString`, `setInt`, `setLong`, `setNull` |
| Allowing clients to pick tenant ID directly | Syntactically safe queries can still leak data | Derive tenant/authorization from authenticated context |
| Using `?` for column names or `ASC/DESC` | Placeholders are data values, not identifiers/keywords | Map choices to SQL tokens in a fixed allowlist |
| Using `LIKE ?` without escaping `%`/`_` | Wildcards change which rows match | Check intent; escape wildcards when literal match is required |
| Passing `"1,2,3"` to a single `IN (?)` | Driver binds one value, not a SQL list | Generate N placeholders and bind each value; cap N |
| Coercing every JSON value to a string | JSON numbers/objects/nulls get turned into different data | Check node type first; Jackson 3 `isString()` |
| Treating parseable JSON as valid input | Valid JSON does not guarantee valid schema | Validate required/type/range/length separately |
| Checking only "query threw no error" | SQL injection can return too many rows without failing | Assert exact IDs and verify no cross-tenant leak |
| Testing only H2 and assuming all DBs match | SQL dialects, collation, and transactions differ | Run integration tests on the production engine |
| Missing `try-with-resources` | Connections, statements, and result sets may leak | Close resources and roll back properly |
| Storing real secrets/PII in test JSON | Logs and source repositories can expose data | Use synthetic mock values |

## 9. Pre-CI Checklist for This Exercise

- [ ] SQL text does not directly concatenate data from JSON/HTTP/files, including already-validated values.
- [ ] Placeholders are used only for data, 1-indexed in matching bind order; each value uses the appropriate JDBC type.
- [ ] Tenant/owner conditions, roles, and update permissions are bound from trusted context.
- [ ] JSON parser handles escaped/Unicode strings and distinguishes malformed JSON from valid JSON with schema errors.
- [ ] Fixtures cover quotes, SQL-injection-like payloads, wildcards, Unicode, not-found, missing, `null`, numbers, objects, blank, and oversized inputs.
- [ ] Tests compare **exact result IDs/rows** and verify DB state after write operations.
- [ ] Dialect-specific SQL behavior is verified on the production database without assuming H2 always matches it.
- [ ] Tests are repeatable and independent, self-seed/clean up data, and contain no real secrets.
- [ ] For code changes, build/tests are re-run under every JDK version the project commits to support.

## Official Current References

- [Java SE — `java.sql.PreparedStatement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html): parameter-binding API (`setString`, `setNull`, `setObject`), query execution, and updates.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): preventing SQL injection with parameterized queries, allowlists, and least privilege.
- [Jackson 3 / JsonNode API](https://javadoc.io/static/tools.jackson.core/jackson-databind/3.2.4/tools.jackson.databind/tools/jackson/databind/JsonNode.html): `isString()`, `stringValue()`, `isMissingNode()`, and current tree model.
- [Jackson 3 / ObjectMapper API](https://javadoc.io/static/tools.jackson.core/jackson-databind/3.2.2/tools.jackson.databind/tools/jackson/databind/ObjectMapper.html): `readTree` and JSON error handling.
- [H2 Database](https://h2database.github.io/): embedded/in-memory JDBC database used for the illustrative test suite.
