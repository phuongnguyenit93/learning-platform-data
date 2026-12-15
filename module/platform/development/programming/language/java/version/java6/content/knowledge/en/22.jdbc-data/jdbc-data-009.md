# SQL NULL, Java null, and JDBC Driver Rules

## 1. Two worlds using the word "null", yet not entirely identical

In Java 17+, `null` is a special reference value denoting a reference that points to no object. A variable of type `Integer` or `String` can hold `null`, whereas a primitive variable like `int` or `boolean` **cannot**. In SQL, **`NULL`** is a marker indicating a **missing/unknown data value** in a column or expression; it is not zero, not an empty string, and not the literal text string `"NULL"`.

When a Java application reads/writes data through JDBC, the driver must translate between those two type systems. That is why a very simple-looking snippet can introduce bugs:

~~~java
int age = rows.getInt("age");
~~~

If the `age` column is SQL `NULL`, `ResultSet.getInt`'s Javadoc specifies returning **`0`**. If `age` actually equals **`0`**, the method also returns **`0`**. You cannot distinguish the two cases using the `age` variable alone; you must call **`rows.wasNull()` immediately after the getter**.

Another case:

~~~java
String nickname = rows.getString("nickname");
~~~

If the column is SQL `NULL`, `getString` returns Java `null`, so you can check `nickname == null`. If it is an empty string, in principle the Java value will be `""` when the DBMS/driver distinguishes empty from NULL. Some DBMSs have special rules, such as Oracle Database with zero-length character strings; we will analyze this later.

**Three layers to distinguish:**

1. **SQL / database:** nullable columns, SQL types, `NOT NULL` constraints, defaults, three-valued logic operators, collation, and vendor differences.
2. **JDBC driver:** `PreparedStatement.setNull`, `setObject`, `ResultSet.getInt`, `getString`, `getObject`, `wasNull`, SQL–Java type conversions, and API support level.
3. **Java / domain:** `null` references, primitive defaults, boxed types (`Integer`/`Boolean`), `Optional`, DTOs/records, validation, and business rules.

**Principle:** do not blindly convert SQL `NULL` into `0`/`false`/`""` just to avoid null in Java if **the difference is meaningful**. And do not blindly pass an untyped Java `null` without a SQL type when the driver needs to know the parameter type.

This lesson uses APIs still supported in **Java 17+ and Java SE 25**. Examples include a standalone program that compiles/runs without a database; clearly distinguish that this example tests the **application/JDBC API contract**, rather than proving every driver and DBMS shares identical vendor-specific behavior.

## 2. Comparison table of SQL NULL vs. Java null and non-null values

| Value in database | Read into Java | Why be careful? |
| --- | --- | --- |
| SQL `NULL` from `VARCHAR` column | `getString(...)` → `null` | Differs from `""` and `"null"` |
| SQL `NULL` from `INTEGER` column | `getInt(...)` → `0`, `wasNull()` → `true` | `0` could be a real value |
| SQL `0` from `INTEGER` | `getInt(...)` → `0`, `wasNull()` → `false` | `wasNull` distinguishes accurately |
| SQL `NULL` from `BOOLEAN`/`BIT` | `getBoolean(...)` → `false`, `wasNull()` → `true` | Do not turn "unknown" into `false` |
| SQL `FALSE` from boolean column | `getBoolean(...)` → `false`, `wasNull()` → `false` | Same primitive result, different semantics |
| SQL `NULL` via `getObject(...)` | Java `null` | Often convenient when preserving nullability |
| SQL `NULL` via `getObject(..., Integer.class)` | Java `null` if driver supports conversion | Typed getter might not be supported for certain conversions |
| SQL `''` (empty string) | Usually `""` on DBMSs distinguishing empty/NULL | Oracle Database has separate semantics |
| No row in `ResultSet` | `rs.next() == false` | **Not** the same meaning as a row having a `NULL` column |
| JDBC parameter `?` not bound | Usually unset parameter error on execute | Does **not** automatically mean SQL NULL or DEFAULT |
| Missing field in request/JSON | Depends on application payload contract | Do **not** automatically treat as a request to set SQL NULL |

**Do not guess nullability from field names.** A column named `age` looks numeric yet may be nullable; a column named `status` might require `NOT NULL`. The real rule is schema + business contract + the actual value read by the driver.

### `null` is a reference; `NULL` is a SQL marker

~~~java
Integer nullableAge = null; // Valid.
String displayName = null;  // Valid.

// int age = null;          // Does not compile: primitive int cannot take null.
// boolean ready = null;    // Does not compile.
int defaultCount = 0;
boolean defaultReady = false;
~~~

This is an illustrative snippet inside a method. Java `int 0` / `boolean false` are real values, not SQL null. JDBC must apply specific rules to convert SQL NULL to primitive getters and provide `wasNull`.

Likewise, do not use `String.valueOf(nullableAge)` as a way to preserve a missing value: when the input is `null`, the call yields the literal text string **`"null"`** rather than database SQL NULL. Map nullability before formatting for UI or binding SQL.

## 3. `ResultSet.wasNull()`: must be checked right after the relevant getter

Standard JDBC method:

~~~java
boolean wasNull() throws SQLException;
~~~

`wasNull()` reports whether **the most recent column read** by a `ResultSet` getter retrieved SQL NULL. It does **not** report whether **any column in the row** is null, and is not an existence flag for the entire ResultSet.

Example reading a nullable numeric column:

~~~java
int value = rs.getInt("age");
Integer age = rs.wasNull() ? null : value;
~~~

This is a snippet inside a method after `rs.next()` has returned `true`. If the DB holds age NULL, the resulting `age` variable is Java `null`; if the DB holds age 0, `age` is `Integer` 0.

**Bug caused by checking late:**

~~~java
int age = rs.getInt("age");
String nickname = rs.getString("nickname");
boolean ageWasNull = rs.wasNull(); // WRONG: describes nickname, not age.
~~~

`getString("nickname")` changed the state of the most recent getter. The `ageWasNull` result may be true/false depending on nickname and no longer describes the `age` column at all.

**Correct:**

~~~java
int ageValue = rs.getInt("age");
boolean ageWasNull = rs.wasNull(); // Check immediately.

String nickname = rs.getString("nickname");
boolean nicknameWasNull = rs.wasNull(); // Check separately.
~~~

When `getString` returns an object, checking `nickname == null` is usually enough to detect SQL NULL. However, `wasNull` remains useful when building a unified mapper across multiple getter types. Conversely, with `getInt`/`getLong`/`getDouble`/`getBoolean`, **you must watch out for default primitive results**.

### Mapping pattern with boxed types

~~~java
record Person(long id, Integer age, Boolean verified, String nickname) {}

static Person mapPerson(ResultSet rs) throws SQLException {
    long id = rs.getLong("id");
    if (rs.wasNull()) {
        throw new SQLException("id is NULL but domain requires an ID");
    }

    int ageRaw = rs.getInt("age");
    Integer age = rs.wasNull() ? null : ageRaw;

    boolean verifiedRaw = rs.getBoolean("verified");
    Boolean verified = rs.wasNull() ? null : verifiedRaw;

    String nickname = rs.getString("nickname");
    return new Person(id, age, verified, nickname);
}
~~~

This is a **snippet used inside a class/method**, requiring imports `java.sql.ResultSet` and `java.sql.SQLException`. `Person` is a valid Java 17 record. Since `age`/`verified` are nullable, **`Integer` and `Boolean`** are chosen over primitives to preserve three states: absent, zero/false, and nonzero/true. `id` is required non-null by domain assumption; if the schema allows NULL, that must be addressed rather than treating `0` as a fake ID.

**Note:** do not call `rs.next()` inside a mapper if the caller already controls the cursor, unless the method is explicitly designed to control cursor movement. Mapping a current row **differs** from verifying row existence. A query returning zero rows is a separate state, typically returning `Optional.empty()` or a business not-found result.

### When to use `getObject`?

~~~java
Object raw = rs.getObject("age"); // SQL NULL -> Java null.
Integer age = rs.getObject("age", Integer.class);
~~~

This is an in-method snippet. With `getObject(String)`, the Java type of a non-null value depends on the JDBC driver's **mappings from SQL types** (for instance, SQL DECIMAL is usually `BigDecimal`, not `Integer` by default). With `getObject(String, Integer.class)`, we **request a specific conversion**; if unsupported by the driver/type, it may throw `SQLException` or `SQLFeatureNotSupportedException`. Do not cast `(Integer) rs.getObject(...)` unless certain of the actual mapping.

When the driver supports typed `getObject` for SQL INTEGER, it is a concise choice for preserving nullability: `Integer age = rs.getObject("age", Integer.class)`. Test against the real driver and DB. Especially for `UUID`, JSON, UDT, ARRAY, temporal types, or vendor-specific types, consult driver docs rather than guessing from SQL column names.

## 4. Writing SQL NULL with `PreparedStatement.setNull`

The **explicit and portable** way to bind SQL NULL with a known type:

~~~java
String sql = "INSERT INTO person (id, age, nickname) VALUES (?, ?, ?)";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, id);
    ps.setNull(2, Types.INTEGER);
    ps.setNull(3, Types.VARCHAR);
    ps.executeUpdate();
}
~~~

This is an in-method snippet with valid `connection`, `id`, and `person` table; it requires importing `java.sql.PreparedStatement` and `java.sql.Types`, and handling `SQLException`. JDBC parameters **start at 1**. `setNull(2, Types.INTEGER)` only **binds a NULL value** for the second `?`; it does not execute the INSERT by itself.

Java SE 25 Javadoc clearly states `setNull(int parameterIndex, int sqlType)` expects a type code from `java.sql.Types`. Examples:

| SQL column/parameter type | Typical `setNull` |
| --- | --- |
| `INTEGER` | `ps.setNull(i, Types.INTEGER)` |
| `BIGINT` | `ps.setNull(i, Types.BIGINT)` |
| `DECIMAL`/`NUMERIC` | `ps.setNull(i, Types.DECIMAL)` |
| `VARCHAR` | `ps.setNull(i, Types.VARCHAR)` |
| `NVARCHAR` | `ps.setNull(i, Types.NVARCHAR)` when supported by driver |
| `BOOLEAN` | `ps.setNull(i, Types.BOOLEAN)`, or driver-matching SQL type |
| `DATE` | `ps.setNull(i, Types.DATE)` |
| `TIMESTAMP` | `ps.setNull(i, Types.TIMESTAMP)` |

Do not blindly pick `Types.VARCHAR` for a numeric column just because all nulls "look alike". The database/driver may need to know the parameter type to choose SQL conversions, operator overloads, stored procedure signatures, or execution plans.

### `setObject(index, null, sqlType)` is a typed option

~~~java
ps.setNull(1, Types.INTEGER);
ps.setObject(2, null, Types.VARCHAR);
ps.setObject(3, nullableScore, Types.INTEGER);
~~~

This is an illustrative snippet, requiring at least three parameters and declared variables. `setObject(int, Object, int targetSqlType)` passes a Java value (including null) along with a target SQL type. When `nullableScore` is a nullable boxed `Integer`, this API lets the caller always specify the SQL type clearly. When using `setObject(i, value, SQLType)`, note that the `SQLType` overload has a default implementation that can throw `SQLFeatureNotSupportedException` if not overridden by the driver; `setObject(..., int Types-code)` is usually easier for compatibility.

### Why avoid untyped `setObject(index, null)`?

~~~java
ps.setObject(2, null); // No target SQL type.
~~~

Javadoc notes that **not every database allows passing an untyped NULL to the backend**. For portability, prefer `setNull(index, Types.X)` or `setObject(index, null, Types.X)`. One driver may infer the type from SQL metadata, while another fails or applies a different conversion. Do not rely on one vendor accepting it to claim JDBC guarantees it everywhere.

`PreparedStatement.setString(i, null)` may work on some drivers, yet if the intent is **SQL NULL of type VARCHAR**, `setNull(i, Types.VARCHAR)` states intent more clearly and avoids vendor-dependent edge cases. Never replace all null data with the string `"NULL"`; that string is a **non-null** value.

### When is `setNull(index, type, typeName)` needed?

JDBC has the overload:

~~~java
ps.setNull(index, sqlType, sqlTypeName);
~~~

For **user-defined SQL types** and `REF`, Javadoc directs passing both the SQL type code and the **fully qualified SQL type name** when portability is needed. Types like `STRUCT`, distinct types, named arrays, and `JAVA_OBJECT` may have driver-specific requirements. `typeName` is not an arbitrary Java class name; it is the type name in the SQL database. If using vendor JSON/JSONB, ENUM, UUID, or UDTs, check the **driver and database type mapping** instead of treating `Types.OTHER` as a magic wand for every DBMS.

### Optional and null at the binding boundary

`Optional<Integer>` is a Java type that expresses presence/absence at certain API boundaries; it is **not a standard SQL type** you can pass wholesale through `setObject`.

~~~java
Optional<Integer> age = Optional.empty();
if (age.isPresent()) {
    ps.setInt(2, age.get());
} else {
    ps.setNull(2, Types.INTEGER);
}
~~~

This is an illustrative snippet inside a method with `ps`, requiring imports `java.util.Optional` and `java.sql.Types`. Real applications may use `Integer`/`Optional` per domain conventions, yet must **unwrap** before binding. Do not treat `Optional.empty()` and an omitted request field as having identical meaning in every PATCH API.

## 5. SQL NULL follows three-valued logic

SQL has **TRUE**, **FALSE**, and **UNKNOWN** when evaluating logical expressions involving NULL. Crucial rule:

~~~sql
-- Does NOT select rows with NULL nickname:
SELECT id FROM person WHERE nickname = NULL;

-- Correct to find NULL:
SELECT id FROM person WHERE nickname IS NULL;

-- Correct to find non-NULL:
SELECT id FROM person WHERE nickname IS NOT NULL;
~~~

`nickname = NULL` does not return TRUE even when `nickname` is SQL NULL: ordinary comparison with NULL yields **UNKNOWN**. The `WHERE` clause only keeps rows where the condition is **TRUE**; UNKNOWN is filtered out just like FALSE. Similarly, `NULL = NULL` yields UNKNOWN, not TRUE.

| SQL expression | Three-valued logic result |
| --- | --- |
| `NULL = NULL` | UNKNOWN |
| `7 = NULL` | UNKNOWN |
| `NULL <> 7` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `NULL IS NOT NULL` | FALSE |
| `FALSE AND UNKNOWN` | FALSE |
| `TRUE AND UNKNOWN` | UNKNOWN |
| `TRUE OR UNKNOWN` | TRUE |
| `FALSE OR UNKNOWN` | UNKNOWN |
| `NOT UNKNOWN` | UNKNOWN |

The expressions in the table illustrate standard SQL logic, not SELECT statements meant to run verbatim across every dialect. Some DBMSs have differing Boolean syntax/literals.

### Binding null into `= ?` does not turn it into `IS NULL`

~~~java
String sql = "SELECT id FROM person WHERE nickname = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setNull(1, Types.VARCHAR);
    try (ResultSet rs = ps.executeQuery()) {
        // Does not mean it will find rows where nickname IS NULL.
    }
}
~~~

This is a snippet requiring connection, schema, and imports. When `nickname` is SQL NULL, the condition `nickname = NULL` remains UNKNOWN. **The driver binding NULL has no job rewriting SQL semantics** to match business intent.

If the business filter is "nickname has no value":

~~~java
String sql = "SELECT id FROM person WHERE nickname IS NULL";
~~~

If the input can be either null or a concrete value, construct the predicate explicitly without concatenating user values into SQL:

~~~java
String sql = nickname == null
        ? "SELECT id FROM person WHERE nickname IS NULL"
        : "SELECT id FROM person WHERE nickname = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    if (nickname != null) ps.setString(1, nickname);
    try (ResultSet rs = ps.executeQuery()) {
        // Read rows matching the chosen filter.
    }
}
~~~

This is an in-method snippet where `nickname` is a validated parameter, choosing one of **two fixed SQL statements** without pasting user content into SQL text. For complex optional conditions, use an appropriate query builder/framework; still test null predicates and query plans.

### `IS DISTINCT FROM` and null-safe equality

Standard SQL has null-aware comparisons like `IS DISTINCT FROM` and `IS NOT DISTINCT FROM`, but support/syntax by **DBMS and version** must be verified. Do not replace every `=` with an operator not yet supported by your driver/dialect. If you want semantics where "two NULL values are considered a match", define domain semantics, write queries for the specific database, and add integration tests.

### `NOT IN` containing NULL is a trap

~~~sql
-- If the subquery contains NULL, NOT IN may not return the rows you expect:
SELECT id FROM person
WHERE id NOT IN (SELECT owner_id FROM blocked_owner);

-- A usually clearer approach for relational exclusion:
SELECT p.id FROM person p
WHERE NOT EXISTS (
    SELECT 1 FROM blocked_owner b WHERE b.owner_id = p.id
);
~~~

This is a SQL example needing real tables; `NOT EXISTS` has clearer semantics for "no matching record" when the subquery contains NULL. Ensure business meaning, indexes, and `owner_id` data are sound. For null values in the compared column itself, also define an explicit policy.

## 6. `COALESCE`, `NULLIF`, DEFAULT, and empty data

### `COALESCE` replaces NULL in an **expression result**

~~~sql
SELECT id,
       COALESCE(nickname, '(unnamed)') AS display_name
FROM person;
~~~

`COALESCE` returns the first non-NULL expression in the list; commonly used for **display** or reporting. It **does not directly alter data stored in the column** unless placed inside an intentional UPDATE statement.

**Do not use `COALESCE(age, 0)` and forget that `age` can be NULL.** It may fit when the domain defines "missing age counts as 0", yet in many cases actual age 0 and unknown age are distinct. If both a display value and nullability are needed, keep the original column or add a separate boolean/metadata field.

### `NULLIF` can produce NULL from two equal values

~~~sql
SELECT NULLIF(score, 0) AS score_or_null
FROM result;
~~~

When both arguments are equal, `NULLIF` returns SQL NULL; otherwise it returns the first argument. This rule is helpful in certain data transformations, yet **can erase the distinction** between a real score of 0 and an ungraded value. Do not use it just to avoid null-checking code in Java.

### Columns with DEFAULT differ from explicit NULL

~~~sql
CREATE TABLE person (
    id BIGINT PRIMARY KEY,
    active BOOLEAN DEFAULT TRUE,
    nickname VARCHAR(100) NULL
);
~~~

This is illustrative DDL in a SQL dialect with `BOOLEAN`; structure/boolean syntax may vary across DBMSs.

- If an INSERT **omits a value for `active`**, the database usually applies the schema's DEFAULT value.
- If an INSERT passes **explicit SQL NULL** for a nullable column, it usually stores NULL, **not automatically switching to DEFAULT**, unless configured via rules/triggers/vendor behavior.
- If a column is `NOT NULL` and the caller binds `NULL`, the DB may reject it with a constraint error, even if the column has a DEFAULT, depending on DBMS/config.
- JDBC **does not treat an unbound `?` as "please use DEFAULT"**. When DEFAULT is desired, write SQL using omission or the dialect's `DEFAULT` keyword.

This matters for PATCH APIs:

| Request field state | Desired application intent |
| --- | --- |
| Field absent | Do not alter current column |
| Field has JSON `null` | Clear value, write SQL NULL if schema allows |
| Field has `""` | Write empty string, if DB distinguishes it |
| Field has `0` | Write numeric value 0 |
| Field has `false` | Write Boolean false |

**JSON null** in a payload and **SQL NULL** are not automatically identical if data is stored in a JSON/JSONB type: a JSON literal `null` can be a JSON value inside a **non-SQL-NULL** column. This conversion belongs to application/driver/DB semantics. Do not carelessly write updates that call `setNull` for every absent or JSON-null field if the PATCH contract must distinguish no-change from clear-value.

### Is an empty string SQL NULL?

There is no universal rule across all DBMSs:

- PostgreSQL, SQL Server, and many DBMSs distinguish empty string `''` from SQL NULL in suitable character types.
- **Oracle Database** in many character/string SQL types treats zero-length character strings as NULL. This is a **vendor semantic**, not behavior of `java.lang.String` or `ResultSet.getString`.
- MySQL has settings/SQL modes affecting conversions, though empty and NULL should not be merged by default just because a legacy system did so.

When migrating applications across DBMSs, test **`""`, SQL NULL, whitespace-only strings, trailing spaces, `CHAR` padding, and Unicode**. Do not mindlessly call Java `Objects.toString(value, "")`, which collapses both null and empty into an empty string.

## 7. Aggregates, JOINs, and NULL also affect what Java reads

### `COUNT(*)` differs from `COUNT(column)`

~~~sql
SELECT COUNT(*) AS total_rows,
       COUNT(age) AS rows_with_age,
       SUM(age) AS sum_age,
       AVG(age) AS average_age
FROM person;
~~~

- `COUNT(*)` counts all matching rows, including rows where `age` is NULL.
- `COUNT(age)` counts only **non-NULL** `age` values.
- `SUM(age)` and `AVG(age)` generally ignore NULLs in the value set; if there are no non-NULL values, the result can be SQL NULL.
- `COUNT` returns a count, usually 0 when no rows match; `getLong` may fit large counts.

**Do not** blindly read `AVG(age)` with `getDouble` and treat `0.0` as a real average when the entire column is NULL; check `wasNull()` or use a nullable `getObject`. Choosing `COALESCE(AVG(age), 0)` is a **reporting decision**, not a default average meaning the same as an actual 0.

### `LEFT JOIN`: NULL on the right-side column does not necessarily mean the real data was NULL

~~~sql
SELECT p.id, d.label, d.id AS detail_id
FROM person p
LEFT JOIN person_detail d ON d.person_id = p.id;
~~~

If there is no matching right-side row, `d.label`/`d.id` appear as SQL NULL in the result. If a detail row exists yet `d.label` is genuinely NULL, inspecting `label` alone cannot distinguish that case from **having no detail row**.

When key `d.id` is defined `NOT NULL`, checking whether `detail_id` is null can confirm whether a match occurred. Depending on schema, composite keys, and join conditions, pick an appropriate identifying column; do not use an arbitrary nullable column to conclude a relationship does not exist.

### `ResultSet.next()` and SQL NULL are two different events

~~~java
try (ResultSet rs = ps.executeQuery()) {
    if (!rs.next()) {
        // Query returned zero rows.
    } else {
        String nickname = rs.getString("nickname");
        // Row exists; nickname may be SQL NULL.
    }
}
~~~

This snippet requires a prepared `ps`, imports, and exception handling. Never write `String name = rs.getString("nickname")` before `rs.next()`; the cursor is not on a valid row yet. Never interpret "user not found" as "user with NULL nickname".

## 8. Complete Java 17+ program: testing binding and getters

The following program **does not connect to a database**. It uses dynamic proxies to minimally simulate the `PreparedStatement`/`ResultSet` contract with deliberate values:

- Parameter 1 is SQL INTEGER NULL via `setNull(1, Types.INTEGER)`.
- Parameter 2 is SQL VARCHAR NULL via `setObject(2, null, Types.VARCHAR)`.
- Parameter 3 is a real integer `0`.
- ResultSet has `age = NULL`, `score = 0`, `enabled = NULL`, `nickname = ""`.
- Getters `getInt`, `getBoolean`, `getString`, and typed `getObject` return results per standard JDBC patterns and update `wasNull`.

**This tests application code and API calls, and does not represent a vendor driver or real database.** In production, real SQL/Java conversion mechanics must be proven via integration tests against the specific driver + schema + DBMS.

Create a single file **`JdbcNullSemanticsDemo.java`**:

~~~java
import java.lang.reflect.Proxy;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.Types;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class JdbcNullSemanticsDemo {
    static PreparedStatement statement(Map<Integer, Object> bound) {
        return (PreparedStatement) Proxy.newProxyInstance(
                JdbcNullSemanticsDemo.class.getClassLoader(),
                new Class<?>[] {PreparedStatement.class},
                (p, m, args) -> switch (m.getName()) {
                    case "setNull" -> {
                        int i = (Integer) args[0];
                        int type = (Integer) args[1];
                        if (i != 1 || type != Types.INTEGER)
                            throw new SQLException("Unexpected typed NULL");
                        bound.put(i, null);
                        yield null;
                    }
                    case "setObject" -> {
                        int i = (Integer) args[0];
                        int type = (Integer) args[2];
                        if (i != 2 || type != Types.VARCHAR)
                            throw new SQLException("Unexpected target type");
                        bound.put(i, args[1]);
                        yield null;
                    }
                    case "setInt" -> {
                        bound.put((Integer) args[0], (Integer) args[1]);
                        yield null;
                    }
                    case "executeUpdate" -> 1;
                    case "close" -> null;
                    default -> throw new SQLFeatureNotSupportedException(m.getName());
                });
    }

    static ResultSet result(Map<String, Object> data) {
        AtomicBoolean advanced = new AtomicBoolean();
        AtomicBoolean lastNull = new AtomicBoolean();
        return (ResultSet) Proxy.newProxyInstance(
                JdbcNullSemanticsDemo.class.getClassLoader(),
                new Class<?>[] {ResultSet.class},
                (p, m, args) -> switch (m.getName()) {
                    case "next" -> !advanced.getAndSet(true);
                    case "getInt" -> {
                        Object value = data.get((String) args[0]);
                        lastNull.set(value == null);
                        yield value == null ? 0 : ((Number) value).intValue();
                    }
                    case "getBoolean" -> {
                        Object value = data.get((String) args[0]);
                        lastNull.set(value == null);
                        yield value != null && (Boolean) value;
                    }
                    case "getString" -> {
                        Object value = data.get((String) args[0]);
                        lastNull.set(value == null);
                        yield (String) value;
                    }
                    case "getObject" -> {
                        Object value = data.get((String) args[0]);
                        lastNull.set(value == null);
                        yield value == null ? null : ((Class<?>) args[1]).cast(value);
                    }
                    case "wasNull" -> lastNull.get();
                    case "close" -> null;
                    default -> throw new SQLFeatureNotSupportedException(m.getName());
                });
    }

    public static void main(String[] args) throws SQLException {
        Map<Integer, Object> bound = new HashMap<>();
        try (PreparedStatement ps = statement(bound)) {
            ps.setNull(1, Types.INTEGER);
            ps.setObject(2, null, Types.VARCHAR);
            ps.setInt(3, 0);
            System.out.println("affected rows (fake): " + ps.executeUpdate());
        }
        System.out.println("bound INTEGER NULL: "
                + (bound.containsKey(1) && bound.get(1) == null));
        System.out.println("bound VARCHAR NULL: "
                + (bound.containsKey(2) && bound.get(2) == null));
        System.out.println("bound integer zero: "
                + Integer.valueOf(0).equals(bound.get(3)));

        Map<String, Object> row = new HashMap<>();
        row.put("age", null);
        row.put("score", 0);
        row.put("enabled", null);
        row.put("nickname", "");

        try (ResultSet rs = result(row)) {
            if (!rs.next()) throw new SQLException("No row");
            int age = rs.getInt("age");
            boolean ageNull = rs.wasNull();
            int score = rs.getInt("score");
            boolean scoreNull = rs.wasNull();
            boolean enabled = rs.getBoolean("enabled");
            boolean enabledNull = rs.wasNull();
            String nickname = rs.getString("nickname");
            boolean nicknameNull = rs.wasNull();
            Integer typedAge = rs.getObject("age", Integer.class);

            System.out.println("NULL getInt result: " + age);
            System.out.println("NULL getInt wasNull: " + ageNull);
            System.out.println("zero getInt result: " + score);
            System.out.println("zero getInt wasNull: " + scoreNull);
            System.out.println("NULL getBoolean result: " + enabled);
            System.out.println("NULL getBoolean wasNull: " + enabledNull);
            System.out.println("empty getString preserved: " + nickname.isEmpty());
            System.out.println("empty getString wasNull: " + nicknameNull);
            System.out.println("typed getObject NULL: " + (typedAge == null));
            System.out.println("typed getObject wasNull: " + rs.wasNull());
        }
    }
}
~~~

Compile/run with **JDK 17 or higher**, no dependencies needed:

~~~bash
javac --release 17 JdbcNullSemanticsDemo.java
java JdbcNullSemanticsDemo
~~~

**Exact stdout**, compiled and run on **OpenJDK 24.0.2 with `--release 17`**:

~~~text
affected rows (fake): 1
bound INTEGER NULL: true
bound VARCHAR NULL: true
bound integer zero: true
NULL getInt result: 0
NULL getInt wasNull: true
zero getInt result: 0
zero getInt wasNull: false
NULL getBoolean result: false
NULL getBoolean wasNull: true
empty getString preserved: true
empty getString wasNull: false
typed getObject NULL: true
typed getObject wasNull: true
~~~

### Result explanation and limitations

- Fake `PreparedStatement` records bindings into `Map<Integer, Object>`. `containsKey` distinguishes **a parameter bound as null** from **an absent parameter in the map**. `HashMap.get` returns null for both missing keys and keys mapped to null, mirroring a common trap when handling PATCH payloads.
- `ps.setNull(1, Types.INTEGER)` and `ps.setObject(2, null, Types.VARCHAR)` attach SQL-type intent to bindings; `ps.setInt(3, 0)` binds an actual zero. The line `affected rows (fake): 1` is returned by the simulated Proxy; **no database row was changed**.
- `getInt("age")` yields `0` and `wasNull()` true; `getInt("score")` also yields `0`, but `wasNull()` false. That is why you cannot map both columns to the same primitive logic without checking state.
- `getBoolean("enabled")` returns `false` on SQL NULL in the simulation with `wasNull` true. Do not treat `false` as a confirmed domain Boolean value.
- `getString("nickname")` returns `""` with `wasNull` false; it is an empty string value in the simulation, not SQL NULL. A real database may have different rules.
- `getObject("age", Integer.class)` returns null. With non-null data, typed conversion must be supported by the driver; the fake's `Class.cast` is a simple simulation step, not full JDBC conversion.
- The Proxy throws `SQLFeatureNotSupportedException` on all unimplemented methods. **Do not put it in production** or treat it as a real JDBC driver; it is an API-learning tool.

## 9. Real JDBC code: writing nullable values and reading safely

This is a repository-style class using an **injected `DataSource`**, showing where null handling belongs (independent of pool/driver setup).

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class PersonRepository {
    private final DataSource dataSource;

    public PersonRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long id, Integer age, String nickname) throws SQLException {
        String sql = "INSERT INTO person (id, age, nickname) VALUES (?, ?, ?)";
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);
            if (age == null) ps.setNull(2, Types.INTEGER);
            else ps.setInt(2, age);

            if (nickname == null) ps.setNull(3, Types.VARCHAR);
            else ps.setString(3, nickname);

            ps.executeUpdate();
        }
    }

    public Integer findAge(long id) throws SQLException {
        String sql = "SELECT age FROM person WHERE id = ?";
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new SQLException("Person not found");
                int value = rs.getInt(1);
                return rs.wasNull() ? null : value;
            }
        }
    }
}
~~~

**This class compiles on Java 17**, yet to **execute real SQL** it requires a JDBC driver, database, and matching `person` table. It has no `main` or fixed stdout. Using an exception for "not found" is an illustrative policy; production APIs typically separate "row not found" using `Optional` or a dedicated result type, reserving `SQLException` for SQL failures. Do not turn "not found" into `null age`, because a user with NULL age is a record **that actually exists**.

If multiple statements belong to the same transaction, use **the same connection and manage commit/rollback** per the framework/application transaction boundary. Do not create/open a DataSource/pool inside every repository method.

### Returning `Optional` without losing the no-row meaning

A method returning just `Optional<Integer>` **is insufficient** when representing three states:
- Row does not exist.
- Row exists, `age` is SQL NULL.
- Row exists, `age` is a number.

Because `Optional.empty()` would represent both **no-row** and **SQL NULL**, the design needs a result type holding a record or explicit wrapper, such as `Optional<Person>` with nullable `Person.age()` or a domain-defined sealed result hierarchy.

~~~java
record Person(long id, Integer age) {}

Optional<Person> result;
if (!rs.next()) {
    result = Optional.empty();
} else {
    long id = rs.getLong("id");
    int a = rs.getInt("age");
    Integer age = rs.wasNull() ? null : a;
    result = Optional.of(new Person(id, age));
}
~~~

This is an **illustrative snippet inside a method**, requiring `import java.util.Optional`, an open `ResultSet`, and cursor control managed by the method. Java records are immutable, yet the `age` component may still be null if the contract allows it. When the domain forbids nullability, validate or map to an error rather than silently turning null into 0.

### Calculations with wrappers must avoid null auto-unboxing

~~~java
Integer age = null;
// int value = age; // Running throws NullPointerException due to unboxing.
int value = age != null ? age : 0; // Only when the domain accepts default 0.
~~~

This is an illustrative snippet. Although the code compiles, auto-unboxing a null `Integer` causes `NullPointerException`. Do not abdicate semantic mapping by mixing nullable wrappers into arithmetic and then "patching" with default 0 if business rules forbid it.

## 10. Driver and DBMS rules to verify

JDBC defines how APIs are called, while **SQL type support, implicit conversions, and schema semantics** depend on the driver/database. Common cases:

| Topic | What to check |
| --- | --- |
| Untyped `setObject(i, null)` | Backend may require explicit parameter SQL type; prefer `setNull(i, Types.X)` |
| `getObject(..., Integer.class)` | Does the driver support typed conversion for this column? Does SQL NULL return null? |
| `NUMERIC/DECIMAL` | `getObject` usually returns `BigDecimal`, not blindly castable to `Integer` |
| `BOOLEAN/BIT/TINYINT` | SQL dialects and boolean getter mappings vary; null needs `wasNull` |
| `UUID`/JSON/ARRAY/ENUM/UDT | May require vendor-specific wrapper, typeName, or custom SQL type code |
| `CHAR`/`VARCHAR` empty string | Oracle zero-length string semantics differ from many DBMSs |
| `NOT NULL`/DEFAULT | Constraints, triggers, and server SQL modes affect null inserts/updates |
| `COALESCE` and type inference | Driver/server infer expression type, sometimes needing CAST |
| `ResultSetMetaData.isNullable` | Metadata may report nullable, noNulls, or unknown; still verify actual values |
| Parameter metadata | Not every driver infers every parameter type from SQL |
| Stored procedure OUT parameters | `CallableStatement.registerOutParameter` defines SQL type and OUT reading |
| Temporal/timestamp/null | Java `LocalDate`/`OffsetDateTime` conversions need driver/JDBC mapping checks |
| Database collation | Equality/ordering may differ from raw Java `String.equals`; collation does not remove nullability |
| Unsupported SQL feature | May throw `SQLFeatureNotSupportedException`; handle per driver/version |

### Oracle and empty strings

Oracle Database is well-known for treating zero-length strings in many SQL character types as SQL NULL. Thus the exact same Java `setString(i, "")`, when read back with `getString`, may not yield `""` as it does on PostgreSQL. This is **not a bug in standard JDBC `getString`**, but a difference in **database storage semantics**. If business rules require distinguishing "no value" from "empty string", design schema/application rules for the DBMS and retest during migrations.

### `getObject` may not return the Java type you expect

~~~java
Object value = rs.getObject("price");
if (value instanceof java.math.BigDecimal amount) {
    // Perform monetary math with decimal, do not cast to double.
}
~~~

This is a snippet with a valid `ResultSet`. JDBC has standard mappings for SQL DECIMAL/NUMERIC, yet the runtime Java type depends on the exact SQL type and driver. Do not cast `(Integer) rs.getObject("price")` merely because the displayed number looks like an integer. For currency, `BigDecimal` is usually appropriate to avoid floating-point precision loss.

### SQL NULL for output parameters

With stored procedures, `CallableStatement` uses `registerOutParameter(index, Types.X)` before execution. Then read via `getObject/getXxx` and check `wasNull` just like `ResultSet` when using primitives. Argument/OUT type contracts, procedure defaults, and driver behavior depend on the DBMS. Do not assume an unset OUT parameter equals SQL NULL or zero.

## 11. Exception handling, security, and logging

### Valid SQL NULL differs from a JDBC error

- SQL NULL is **a potentially valid value** in the schema.
- `SQLException` indicates an access, conversion, constraint, invalid parameter, or API usage error; it may carry SQLState/vendor error codes.
- `SQLFeatureNotSupportedException` indicates a feature/type/conversion is unsupported by the driver per contract.
- `SQLIntegrityConstraintViolationException` may indicate a constraint violation in some drivers, such as attempting to write NULL into a `NOT NULL` column.

**Do not** catch every `SQLException` and return `null`: doing so destroys the distinction between "query failed" and "row exists with SQL NULL column", causing business logic to make wrong decisions. Instead, propagate or map the error to an explicit error type and log sanitized metadata.

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
             "SELECT age FROM person WHERE id = ?")) {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            return Optional.empty();
        }
        int raw = rs.getInt("age");
        Integer age = rs.wasNull() ? null : raw;
        return Optional.of(new Person(id, age));
    }
}
~~~

This is an **illustrative snippet inside a method** with `dataSource`, `id`, record `Person`, and return type `Optional<Person>`; add JDBC/Optional imports and handle `SQLException`. It does not apply without boundary adjustments if the method receives a different DataSource or transaction manager.

### Parameter binding is still required even when the value is NULL

Never concatenate SQL strings with user input to build query predicates; use `PreparedStatement` and fixed predicates/query variants. Never put PII, passwords, access tokens, or entire parameter objects into logs. A SQL exception can contain SQL text, column names, URLs, or DB details; log under control and do not superficially use SQLState as the sole proof of intent.

### Do not use NULL as an authorization mechanism

If a NULL `owner_id` means "no owner", do not implicitly define that as "everyone is allowed to read". Access rights must come from explicit policy/access control, with defined behavior for missing owners. SQL three-valued logic can cause security predicates to drop or accidentally include records if queries misuse `COALESCE`. Test access controls with both null and non-null values.

## 12. Nullability in schema and metadata

An illustrative schema:

~~~sql
CREATE TABLE person (
    id BIGINT NOT NULL PRIMARY KEY,
    age INTEGER NULL,
    nickname VARCHAR(100) NULL,
    verified BOOLEAN NULL
);
~~~

This is illustrative DDL in a dialect supporting `BOOLEAN`; exact syntax is not guaranteed across all DBMSs. `NOT NULL` on `id` protects key validity; `age` and `verified` allow "unknown" in the example. If business logic truly has only two verified states, prefer `NOT NULL DEFAULT FALSE` (when justified by business rules) rather than leaving it nullable and adding unnecessary handling.

`ResultSetMetaData.isNullable(columnIndex)` may return one of:
- `ResultSetMetaData.columnNoNulls`;
- `ResultSetMetaData.columnNullable`;
- `ResultSetMetaData.columnNullableUnknown`.

Metadata is declarative/estimated information per query and driver; it does not replace reading a row's actual **SQL NULL value**. SELECT expressions or LEFT JOINs can give result columns different nullability from the underlying table columns, so test actual query results.

**Not every NULL should be allowed:** schema and domain should enforce `NOT NULL` when a missing value is an error. Nullable should only be used for genuinely unknown/optional data, not to skip validation.

## 13. Application testing: covering all distinct states

### Basic test matrix

| Case | What to verify |
| --- | --- |
| Row does not exist | `rs.next() == false`, distinct from row with NULL column |
| Row exists, `INTEGER NULL` | `getInt` = 0, `wasNull` = true, mapper returns Integer null |
| Row exists, `INTEGER 0` | `getInt` = 0, `wasNull` = false, mapper returns Integer 0 |
| Row exists, `BOOLEAN NULL` | `getBoolean` = false, `wasNull` = true |
| Row exists, `BOOLEAN FALSE` | `getBoolean` = false, `wasNull` = false |
| `VARCHAR NULL` | `getString` = null |
| `VARCHAR ''` | Empty string if DBMS distinguishes empty/NULL |
| Typed `getObject` | Null stays null; non-null conversion works if supported by driver |
| `setNull(i, Types.X)` | Driver binds exact SQL type; NULL accepted or constraint rejects |
| `setObject(i, null, Types.X)` | Compatible with driver for specific type |
| `setObject(i, null)` | Test or avoid due to non-portable inference |
| Unbound parameter | Must fail or obey driver/SQL contract; never assume NULL |
| Nullable column with DEFAULT | Omitted differs from explicit NULL |
| `WHERE col = ?` with NULL parameter | Does not match NULL rows via ordinary equality |
| `IS NULL` / `IS NOT NULL` | Rows filtered accurately |
| `NOT IN` subquery with NULL | Does not wrongly exclude due to UNKNOWN |
| `COUNT(*)` vs `COUNT(col)` | Differ when col has NULL |
| `LEFT JOIN` with no match | Right-side columns NULL, distinct from row with nullable right-side field |
| Oracle empty string | Dedicated regression test per DBMS |
| Nullable BLOB/CLOB/JSON/UDT | Verify typed mapping and driver support |
| Batch/exceptions/transactions | Rebind every parameter and explicit rollback/commit |

### Integration testing with a real DB

A useful test needs:
1. A dedicated test database/container with the same **driver version, schema, and SQL dialect** as production.
2. Rows with `age NULL`, `age 0`, `age positive`, `nickname NULL`, and `nickname ''` when supported by the DB.
3. Calling `setNull`/`setObject` with explicit SQL types and checking `SQLException`/constraints.
4. SELECTing back each row, calling `getInt` + `wasNull` immediately, `getString`, `getObject`, and typed `getObject`.
5. Testing `IS NULL`, `COALESCE`, aggregates, joins, and nullable filters.
6. Testing SQL NULL from expressions/subqueries, not only physical columns.
7. Checking constraints, DEFAULTs, stored procedures, and temporal/UDT mappings if used by the app.
8. Closing `Connection`, `PreparedStatement`, `ResultSet` with try-with-resources; never using production secrets/DBs.
9. Running regressions when upgrading drivers/databases to detect conversion changes.
10. Ensuring unit tests never supersede integration tests: fake proxies only verify mapper code, not vendor database behavior.

### When using batch updates

With `PreparedStatement.addBatch()`, every iteration must bind **all parameters** or have an appropriate `clearParameters()` policy before binding. Never let a value from a previous iteration accidentally carry over when the new field is absent/null. For optional SQL UPDATEs, separate "no change" from "set SQL NULL", because an accidental `setNull` can wipe existing data.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `getInt` and ignoring `wasNull` | NULL silently turns into zero | Call `wasNull` immediately; map to Integer |
| Calling `getBoolean` and treating false as verified | SQL NULL becomes false | Map to Boolean or typed getObject |
| Calling `wasNull` after another getter | Checks the wrong column | Call immediately after the getter of interest |
| Calling `getString(...).isEmpty()` directly | Throws NullPointerException on SQL NULL | Check null first |
| Calling `getObject` and casting arbitrarily | ClassCastException or wrong conversion | Check SQL type/driver or typed getObject |
| Passing untyped `setObject(i, null)` everywhere | Ambiguous parameter type | Use `setNull(i, Types.X)` |
| Using `setNull(i, Types.VARCHAR)` for every column | Conversion/type errors | Choose type per schema |
| Writing string `"NULL"` | Stores literal text, not SQL NULL | Bind typed NULL |
| Writing `""` to represent missing number/date | Violates domain and SQL type | Use typed null / nullable field |
| Filtering `col = NULL` | UNKNOWN, finds no NULL rows | Use `IS NULL` |
| Binding NULL to `WHERE col = ?` expecting null match | Cannot match via equality | Choose explicit predicate |
| Using `NOT IN` on a set containing NULL unchecked | UNKNOWN logic trap | Consider `NOT EXISTS` and null policy |
| Equating `COUNT(*)` with `COUNT(col)` | Wrong statistics | Know `COUNT(col)` skips NULL |
| Treating `COALESCE(x,0)` as raw value x | Loses missing vs. zero distinction | Separate raw field and presentation |
| Assuming explicit NULL triggers DEFAULT | DB may store NULL or reject | Omit field / use `DEFAULT` keyword per dialect |
| Treating absent request = JSON null = SQL NULL | PATCH accidentally wipes data | Use presence markers and explicit contract |
| Treating `Optional.empty()` as lossless for both row and column | Loses "row exists with NULL column" state | Use `Optional<Person>` or structured result type |
| Merging SQL NULL with empty string across all DBMSs | Data corruption during migration | Check Oracle/DBMS semantics |
| Turning every SQLException into Java null | Masks real failures as "no data" | Explicit error/result types |
| "Fixing" `SQLException` with untyped `setObject` | Non-portable | Proper SQL type and integration tests |
| Testing only with fake proxies | Misses driver-specific behavior | Run DB/driver integration tests |
| Failing to close JDBC resources | Connection leaks and pool exhaustion | Try-with-resources, owner lifecycle |

## 15. Self-check

1. **Are SQL `NULL` and Java `null` strictly identical?** No. SQL NULL is a data marker in three-valued logic; Java null is a reference value. JDBC defines the mapping.
2. **What does `getInt("age")` return for SQL NULL?** It returns 0; call `wasNull()` immediately to distinguish from an actual zero.
3. **What does `getBoolean("verified")` return for SQL NULL?** It returns false; `wasNull()` returns true.
4. **What does `getString("nickname")` return for SQL NULL?** Java `null`, not `""` or `"NULL"`.
5. **Why must `wasNull` be called immediately?** Because it reflects the **most recent** getter on the `ResultSet`.
6. **What information does `setNull` need besides parameter index?** An appropriate SQL type code, e.g., `Types.INTEGER`.
7. **Is `setObject(index, null)` portable?** Not sufficiently portable; many databases need an explicit type. Prefer `setNull` or typed `setObject`.
8. **Does `WHERE age = NULL` find rows where age is NULL?** No; the expression evaluates to UNKNOWN. Use `IS NULL`.
9. **Does `NULL = NULL` return TRUE or UNKNOWN?** UNKNOWN in standard SQL logic.
10. **Are `COUNT(*)` and `COUNT(age)` always equal?** Not when `age` contains NULLs.
11. **Does `COALESCE(age, 0)` modify `age` data in the DB?** Not when used only in a SELECT; it alters the expression's value.
12. **Does omitting `nickname` in a PATCH mean writing SQL NULL?** No; it may mean keeping the existing field unchanged.
13. **On a column with DEFAULT, will explicit SQL NULL always use DEFAULT?** No; it usually stores null or is rejected per schema.
14. **Does `getObject("price")` always return Integer if digits have no fractional part?** No; it depends on SQL type/driver, and DECIMAL is usually `BigDecimal`.
15. **Can `Optional<Integer>` losslessly represent both missing row and row with NULL age?** No; extra structure is needed to preserve all three states.
16. **Is a zero-length character string always distinguished from SQL NULL?** No; Oracle has a special rule.
17. **Is `ResultSet.next() == false` equivalent to "NULL column"?** No; the query returned zero rows.
18. **Why shouldn't you catch every SQLException and return null?** Because a query failure and SQL NULL are two different states.
19. **What does `SQLFeatureNotSupportedException` tell you?** That a method/type conversion is unsupported by the driver.
20. **What should be tested before switching vendor drivers?** Typed NULL binding, getters/`wasNull`, empty vs. null, SQL logic, defaults, metadata, and migrations.

## 16. Authoritative current references

- [Java SE 25 — PreparedStatement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html): `setNull`, typed/untyped `setObject`, `setString`, parameter indices, SQL types, and exceptions.
- [Java SE 25 — ResultSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/ResultSet.html): `getInt`, `getBoolean`, `getString`, `getObject`, `wasNull`, and driver conversions.
- [Java SE 25 — java.sql.Types](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/Types.html): SQL type codes for typed null binding.
- [Java SE 25 — java.sql.JDBCType](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/JDBCType.html): JDBC `SQLType` enum values.
- [Java SE 25 — java.sql.ResultSetMetaData](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/ResultSetMetaData.html): `isNullable` and column type metadata.
- [Java SE 25 — SQLException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLException.html): SQLState, error codes, and handling.
- [Java SE 25 — SQLFeatureNotSupportedException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): driver unsupported API/SQL feature.
- [PostgreSQL — Comparison Functions and Operators](https://www.postgresql.org/docs/current/functions-comparison.html): SQL NULL, `IS NULL`, `IS DISTINCT FROM`, and comparison logic.
- [PostgreSQL — Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html): `COUNT(*)`, `COUNT(expression)`, aggregate null semantics.
- [Oracle Database — Nulls](https://docs.oracle.com/en/database/oracle/oracle-database/23/sqlrf/Nulls.html): Oracle SQL NULL and empty character string semantics.
- [Microsoft SQL Server — NULL and UNKNOWN](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/null-and-unknown-transact-sql): SQL three-valued logic and comparing with NULL.

**Summary:** SQL `NULL` is a data state, Java `null` is a reference value, and the JDBC driver is a **rule-governed translation layer**. On read, primitive getters like `getInt` and `getBoolean` **cannot preserve nullability without `wasNull()`**. On write, bind `NULL` **with an explicit SQL type**. In queries, use `IS NULL`, understand UNKNOWN logic, preserve the distinction between no-row and row-with-NULL, and do not let default values accidentally erase business meaning.
