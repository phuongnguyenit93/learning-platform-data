# Handling Nullable Columns and Optional Properties

In JDBC, mapping a `ResultSet` row into a Java object might seem as simple as calling `getXxx()` methods. However, when SQL columns allow `NULL`, your choice of Java types and reading methods determines whether the application can still distinguish **missing data**, **zero**, **`false`**, **an empty string**, and **record not found**.

This lesson belongs to the **Record Mapping** topic in the **JDBC** module: using `DataSource`, `PreparedStatement`, `ResultSet`, and standard Java APIs to turn relational data into Java records/DTOs, persist nullable values, perform safe CRUD, and test correctness. The goal is to establish a **consistent nullability contract across the SQL schema, mapping code, and business logic**.

## 1. Define precisely what `NULL` means

`NULL` in SQL denotes **the absence of a known/defined value** for a column at that time. Do not automatically equate it with a Java default value or with the non-existence of a row.

| Case | SQL data | Possible business meaning | Java value to preserve |
| --- | --- | --- | --- |
| Age not provided | `age IS NULL` | Age unknown | `Integer age = null` |
| Age is zero | `age = 0` | Age is known and equals 0 | `Integer.valueOf(0)` |
| Marketing consent not chosen yet | `marketing_consent IS NULL` | No decision yet | `Boolean consent = null` |
| Marketing consent declined | `marketing_consent = FALSE` | Answered no | `Boolean.FALSE` |
| Display name not set | `display_name IS NULL` | Not entered | `String displayName = null` |
| Display name is empty string | `display_name = ''` | Stored a zero-length string | `String displayName = ""` |
| No row for requested key | `SELECT` returns 0 rows | Entity not found | `Optional.empty()` at DAO layer |

Different DBMSs handle empty strings differently; for instance, Oracle often treats an empty character string as `NULL`. Therefore, `NULL`/empty-string policy must be verified against the actual database system. Likewise, `NULL` does not automatically mean "user declined"; its interpretation must be specified by the field's contract.

When designing a model, ask: **can this field genuinely be absent, and if so, what default value must consumers be able to distinguish from absence?**

## 2. Align nullability directly in the schema

Customer profile management example on PostgreSQL:

```sql
CREATE TABLE customer_profiles (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name         VARCHAR(120) NOT NULL,
    display_name      VARCHAR(120) NULL,
    age               INTEGER NULL CHECK (age >= 0),
    marketing_consent BOOLEAN NULL,
    birth_date        DATE NULL
);
```

- `id`, `full_name` must have values: the mapper can enforce corresponding invariants on the Java record.
- `display_name`, `age`, `marketing_consent`, `birth_date` allow `NULL`: the mapper must preserve missing state.
- `CHECK (age >= 0)` **does not reject `NULL`** under SQL's three-valued logic; only a `NOT NULL` constraint forbids `NULL`.
- Declaring `DEFAULT` is not synonymous with `NOT NULL`. When an `INSERT` **omits the column** or uses the `DEFAULT` keyword, the DB may apply the default; writing an **explicit `NULL`** into a nullable column still stores `NULL`, while into a `NOT NULL` column usually fails.
- Do not make columns `NULL` just "for flexibility". For example, if `created_at` must always exist for auditing, mark it `NOT NULL` with clear assignment rules.

The SQL examples below use PostgreSQL. `DATE`, `INTEGER`, `BOOLEAN`, and nullability markers are fairly standard, though `IDENTITY` syntax, SQL types, and JDBC conversions can differ across DBs/drivers.

## 3. Choose Java types that preserve distinctions

| SQL column type | Nullable? | Typical Java choice | Avoid |
| --- | --- | --- | --- |
| `BIGINT` primary key | No | `long` if model guarantees existence | Using `0` to stand for non-existent record |
| `INTEGER` | Yes | `Integer` | `int`, which loses `NULL` |
| `BOOLEAN` | Yes | `Boolean` | `boolean`, which turns `NULL` into `false` |
| `DECIMAL(p,s)` | Yes | `BigDecimal` | `double` for money and nullable values |
| `VARCHAR` | Yes | `String` (nullable) | Automatically replacing `NULL` with `""` |
| `DATE` | Yes | `LocalDate` (nullable) | Turning pure dates into timestamps |
| `TIMESTAMP` | Yes | `java.time` type matching semantics and driver | Guessing JVM timezone |

**Primitive** types (`int`, `long`, `boolean`, etc.) cannot hold `null`. Reference types (`Integer`, `Boolean`, `String`, `LocalDate`, etc.) allow `null`, though schema and business rules still dictate when null is valid.

A Java `record` (Java 16+) is well-suited for describing a mapped row:

```java
import java.time.LocalDate;
import java.util.Objects;
import java.util.Optional;

public record CustomerProfile(
        long id,
        String fullName,
        String displayName,
        Integer age,
        Boolean marketingConsent,
        LocalDate birthDate) {

    public CustomerProfile {
        Objects.requireNonNull(fullName, "fullName");
    }

    // For callers that prefer working with Optional.
    public Optional<String> optionalDisplayName() {
        return Optional.ofNullable(displayName);
    }
}
```

A `record` **does not automatically forbid `null`** on reference-type components. Here the constructor protects `fullName`, while `displayName`, `age`, `marketingConsent`, and `birthDate` may be absent per schema. All code using the model must honor that contract.

You do not need to declare every nullable component as `Optional<T>` by default. `Optional` is particularly effective as a **method return type**; for stored data fields, serialization, or frameworks, a nullable `T` paired with an accessor returning `Optional<T>` is often simpler. If a project standardizes on `Optional` record components, all mappers, serializers, and callers must strictly follow it: never pass raw `null` as an `Optional` value.

## 4. Reading nullable columns from `ResultSet`

This is the easiest place to introduce silent bugs.

### 4.1. Primitive getters require `wasNull()`

`ResultSet.getInt(...)` returns `0` when the SQL column is `NULL`; `getBoolean(...)` returns `false`; `getLong(...)` also returns `0`. Call `rs.wasNull()` **immediately after the getter for the column being inspected**, before reading another column.

```java
int rawAge = rs.getInt("age");
Integer age = rs.wasNull() ? null : rawAge;

boolean rawConsent = rs.getBoolean("marketing_consent");
Boolean consent = rs.wasNull() ? null : rawConsent;
```

Do not write:

```java
// WRONG: 0 and false can be real values, not just SQL NULL.
Integer age = rs.getInt("age");
Boolean consent = rs.getBoolean("marketing_consent");

// WRONG: wasNull() only reports the status of the most recently read column.
int value = rs.getInt("age");
rs.getString("display_name");
Integer lateCheck = rs.wasNull() ? null : value;
```

`wasNull()` does not check "whether a column is nullable in the schema"; it only tells you whether **the most recent column read** yielded SQL `NULL`.

### 4.2. Reference-returning getters

With standard reference getters:

```java
String name = rs.getString("display_name");         // NULL -> null
java.math.BigDecimal budget = rs.getBigDecimal("budget"); // NULL -> null
java.sql.Date sqlDate = rs.getDate("birth_date");   // NULL -> null
```

You do not need `wasNull()` to detect SQL `NULL` when the getter itself returns `null`. However, the getter **does not** replace checking whether the column name exists; if `SELECT` omits the requested column, the driver typically throws `SQLException`.

JDBC 4.2 also supports `getObject(columnLabel, SomeType.class)` for many Java types; **exact support depends on the driver**:

```java
Integer age = rs.getObject("age", Integer.class);
Boolean consent = rs.getObject("marketing_consent", Boolean.class);
LocalDate birthDate = rs.getObject("birth_date", LocalDate.class);
```

When a driver supports this mapping, SQL `NULL` produces `null`. If a driver does not support a requested target type, use a driver-compatible read or standard getter, such as reading `java.sql.Date` and calling `toLocalDate()` when non-null. Avoid blind casts like `(Integer) rs.getObject(...)` unless you have verified the DB/driver actually returns `Integer`.

### 4.3. A complete mapper that cleanly distinguishes `NULL`

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;

public final class CustomerProfileMapper {
    private CustomerProfileMapper() {}

    public static CustomerProfile map(ResultSet rs) throws SQLException {
        long id = rs.getLong("id"); // id is PRIMARY KEY, NOT NULL

        String fullName = rs.getString("full_name");
        if (fullName == null) {
            throw new SQLException("full_name must not be NULL");
        }

        String displayName = rs.getString("display_name");

        int rawAge = rs.getInt("age");
        Integer age = rs.wasNull() ? null : rawAge;

        boolean rawConsent = rs.getBoolean("marketing_consent");
        Boolean consent = rs.wasNull() ? null : rawConsent;

        // JDBC 4.2: confirm driver supports LocalDate.
        LocalDate birthDate =
                rs.getObject("birth_date", LocalDate.class);

        return new CustomerProfile(
                id, fullName, displayName, age, consent, birthDate);
    }
}
```

The mapper above receives a `ResultSet` **already positioned on a valid row** (`rs.next()` has returned `true`). It does not call `next()` itself and does not close `ResultSet`: resource lifecycle belongs to the calling DAO. This prevents the mapper from skipping rows or closing resources before the DAO finishes reading.

Also make the mapper's input contract explicit: the `SELECT` query must return column labels `id`, `full_name`, `display_name`, `age`, `marketing_consent`, and `birth_date`. When aliases are used, the mapper reads the **alias** in the result, not arbitrarily the underlying column name.

## 5. Row not found differs from a row containing `NULL`

DAO example finding a profile by primary key:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerProfileDao {
    private final DataSource dataSource;

    public CustomerProfileDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<CustomerProfile> findById(long id)
            throws SQLException {
        String sql = """
                SELECT id, full_name, display_name, age,
                       marketing_consent, birth_date
                FROM customer_profiles
                WHERE id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty(); // Row does not exist.
                }
                return Optional.of(CustomerProfileMapper.map(rs));
            }
        }
    }
}
```

The code uses Java 17+ (due to text blocks `"""`). If using an earlier Java version without text blocks, replace the SQL with normal string concatenation. `try-with-resources` ensures `ResultSet`, `PreparedStatement`, and `Connection` are closed even if the mapper throws an exception.

Consuming the result at the call site:

```java
Optional<CustomerProfile> found = dao.findById(42L);

if (found.isEmpty()) {
    // No profile with id = 42.
} else {
    CustomerProfile profile = found.orElseThrow();
    String label = profile.optionalDisplayName()
            .orElse(profile.fullName());
    // label is strictly a value for display.
    // profile.displayName() can still be null and has not been altered.
}
```

**Three states to distinguish:**

1. `Optional.empty()` from `findById`: row not found.
2. `Optional.of(profile)` with `profile.displayName() == null`: row exists, column is SQL `NULL`.
3. `Optional.of(profile)` with `profile.displayName().isEmpty()`: row exists, column holds an empty string.

Do not use `Optional.empty()` for both "row does not exist" and "nullable column in an existing row" if callers need to tell them apart. Also do not write `Optional.of(rs.getString("display_name"))`: `of` throws `NullPointerException` when given `null`; use `ofNullable` where appropriate.

## 6. Writing typed `NULL` with `PreparedStatement`

Parameterized SQL protects value binding and avoids manual string concatenation. When writing `NULL`, use `setNull(index, sqlType)` so JDBC knows **the parameter's SQL type**. Do not assume `setObject(index, null)` infers the right type on every driver.

Example of **replacing the entire group of optional attributes** on a profile; here Java `null` means intentionally writing SQL `NULL`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import java.time.LocalDate;
import javax.sql.DataSource;

public final class CustomerProfileWriter {
    private CustomerProfileWriter() {}

    public static boolean replaceOptionalFields(
            DataSource dataSource,
            long id,
            String displayName,
            Integer age,
            Boolean marketingConsent,
            LocalDate birthDate) throws SQLException {
        String sql = """
                UPDATE customer_profiles
                SET display_name = ?, age = ?,
                    marketing_consent = ?, birth_date = ?
                WHERE id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            if (displayName == null) ps.setNull(1, Types.VARCHAR);
            else ps.setString(1, displayName);

            if (age == null) ps.setNull(2, Types.INTEGER);
            else ps.setInt(2, age);

            if (marketingConsent == null) ps.setNull(3, Types.BOOLEAN);
            else ps.setBoolean(3, marketingConsent);

            if (birthDate == null) ps.setNull(4, Types.DATE);
            else ps.setObject(4, birthDate); // JDBC 4.2, driver-supported.

            ps.setLong(5, id);
            return ps.executeUpdate() == 1;
        }
    }
}
```

- `false` and `0` are still written as **real values** using `setBoolean` and `setInt`.
- `setNull` passes the JDBC type matching the column: `Types.VARCHAR`, `INTEGER`, `BOOLEAN`, `DATE`, etc.
- Values for `NOT NULL` columns should be validated before sending; the DB remains the final line of defense.
- The method returns `false` when `executeUpdate() != 1` (e.g., id does not exist); in systems with triggers or special DB setups, verify what affected row counts mean. Constraint violations throw `SQLException`.
- If multiple related columns must update consistently across **multiple SQL statements**, use a single transaction with explicit `commit`/`rollback`. Updating four columns in a single `UPDATE` statement is already atomic in the DB.

For `INSERT`, distinguish between:

```sql
-- Column omitted: DB applies the column's DEFAULT if defined.
INSERT INTO customer_profiles (full_name)
VALUES ('Lan');

-- Explicit NULL written, even if the column has a DEFAULT.
INSERT INTO customer_profiles (full_name, display_name)
VALUES ('Lan', NULL);
```

When translating to `PreparedStatement`, decide which fields may be omitted and which should be sent as `NULL`, since those two behaviors can differ.

## 7. Omitted property vs. explicitly cleared property

In a partial update (`PATCH`) API, using only `String displayName = null` as input is **not enough**. `null` can be interpreted in two conflicting ways:

- Client **omitted** `displayName`: keep the existing value.
- Client **sent** `displayName: null`: clear the display name, write SQL `NULL`.

If the client sends `"Linh"`, the system should store that value. Represent the three states with a dedicated type:

```java
import java.util.Objects;

public record PatchField<T>(boolean supplied, T value) {
    public PatchField {
        if (!supplied && value != null) {
            throw new IllegalArgumentException(
                    "Cannot have a value when the field was not supplied");
        }
    }

    public static <T> PatchField<T> absent() {
        return new PatchField<>(false, null); // Keep existing.
    }

    public static <T> PatchField<T> clear() {
        return new PatchField<>(true, null);  // Write NULL.
    }

    public static <T> PatchField<T> set(T value) {
        return new PatchField<>(true, Objects.requireNonNull(value));
    }
}
```

Example using `PatchField<String>` to update a single field:

```java
public static void applyDisplayName(
        DataSource ds, long id, PatchField<String> patch)
        throws SQLException {

    if (!patch.supplied()) {
        return; // No change for this column.
    }

    String sql = "UPDATE customer_profiles " +
                 "SET display_name = ? WHERE id = ?";
    try (Connection con = ds.getConnection();
         PreparedStatement ps = con.prepareStatement(sql)) {
        if (patch.value() == null) {
            ps.setNull(1, Types.VARCHAR);
        } else {
            ps.setString(1, patch.value());
        }
        ps.setLong(2, id);
        ps.executeUpdate();
    }
}
```

This snippet illustrates **how to apply an update per column**: place it in an appropriate Java class and add the JDBC and `DataSource` imports as in section 6. A production API should return a clear status when the id is not found, especially if callers need to distinguish an unchanged `PATCH` from an `UPDATE` affecting 0 rows.

When updating multiple fields at once, include in `SET` only columns with `supplied() == true`; column names must come from a **fixed allowlist in code**, while **values** are always bound via `?`. Never interpolate arbitrary column names from client input into SQL. Use a transaction if the operation involves additional related write statements.

`Optional<T>` is not a natural fit for expressing these three states: `Optional.empty()` only expresses **one** kind of absence. Avoid `Optional<Optional<T>>` as a default workaround; a `PatchField` or named variant type makes the intent much clearer.

## 8. Querying and filtering with `NULL` in SQL

`NULL` affects both reading and how `WHERE` predicates are written.

```sql
-- Correct: find rows with age not specified.
SELECT id, full_name FROM customer_profiles
WHERE age IS NULL;

-- Correct: find rows with age specified.
SELECT id, full_name FROM customer_profiles
WHERE age IS NOT NULL;

-- Correct: find those who consented; neither FALSE nor NULL is selected.
SELECT id, full_name FROM customer_profiles
WHERE marketing_consent = TRUE;

-- Wrong intent: = NULL is not equivalent to IS NULL.
SELECT id, full_name FROM customer_profiles
WHERE age = NULL;
```

SQL operates under **TRUE/FALSE/UNKNOWN** three-valued logic; comparing `x = NULL` evaluates to `UNKNOWN`, and `WHERE` retains only rows where the condition evaluates to `TRUE`.

This matters when building optional search filters:

| Filter requirement | Appropriate SQL |
| --- | --- |
| Do not filter by display name | Omit condition on `display_name` |
| Only rows missing display name | `display_name IS NULL` |
| Only rows with display name `"Linh"` | `display_name = ?` with `ps.setString(index, "Linh")` |

Do not overload a single `null` argument to mean both "skip filter" and "find rows where column is `NULL`". The API layer should offer explicitly named filter modes, such as `ANY`, `IS_NULL`, and `EQUALS`.

`COALESCE(display_name, full_name)` can be appropriate when a fallback name is needed for **display**, whereas `COALESCE(age, 0)` used carelessly blurs unknown age with age zero. Expressions applying functions to columns inside `WHERE` can also affect index usage depending on the DB and index definition. Only apply defaults when backed by an explicit business decision.

## 9. `LEFT JOIN`: does the right-hand row not exist, or is its column `NULL`?

A `LEFT JOIN` query introduces another source of `NULL`: when there is no matching row on the right side, **every column from the right-hand table** is returned as SQL `NULL`, even columns declared `NOT NULL` in the source table.

Suppose `orders` optionally references `customer_profiles`:

```sql
SELECT o.id AS order_id,
       p.id AS profile_id,
       p.display_name AS profile_display_name
FROM orders o
LEFT JOIN customer_profiles p ON p.id = o.profile_id
WHERE o.id = ?;
```

Read `profile_id` to know **whether the right-hand record exists**, rather than inferring it from `display_name`:

```java
long rawProfileId = rs.getLong("profile_id");
Long profileId = rs.wasNull() ? null : rawProfileId;

if (profileId == null) {
    // No matching customer_profiles row.
} else {
    String displayName = rs.getString("profile_display_name");
    // Profile exists; displayName may still legitimately be null.
}
```

Do not fabricate a fake `CustomerProfile` with id 0 or `fullName == null` simply because a `LEFT JOIN` did not match. When mapping a one-to-many relationship, you may receive **multiple SQL rows per parent object**; group by parent/child keys and create child objects only when the child key is non-`NULL`. That is the responsibility of a relational aggregator mapper, distinct from the single-row mapper in section 4.

## 10. Transformation boundary: preserve raw data or build display values?

Separate three layers of responsibility:

| Layer | Rule |
| --- | --- |
| **DB/JDBC mapper** | Preserve exact stored values and `NULL` per schema, unless an explicit conversion is defined |
| **Business logic** | Enforce required fields, decide whether absence is allowed, compute based on known facts |
| **Presentation/API** | May replace `NULL` with labels like "Not provided" if the response contract allows it |

For instance, prefer:

```java
String display = profile.optionalDisplayName()
        .filter(name -> !name.isBlank())
        .orElse(profile.fullName());
```

That rule makes sense **strictly in a display context**; it intentionally treats blank/empty strings as having no display name. Do not apply it implicitly when writing data or comparing original values.

For `marketingConsent`, `Boolean.TRUE.equals(profile.marketingConsent())` is a safe check to run an action **only when explicit consent has been given**. Yet that check returns `false` both when the user declined and when the user has not answered; **do not** use that boolean result to overwrite stored state or generate three-state statistics.

Also note that Java's `Map.of(...)` **does not accept `null` values**. When converting a record to a `Map` or JSON, decide explicitly whether to keep null-valued fields, omit those fields entirely, or use a dedicated schema; this distinction is critical for partial-update APIs.

## 11. Easy-to-miss edge cases

| Case | Common mistake | How to handle |
| --- | --- | --- |
| `SUM(amount)` or `AVG(score)` with no matching rows | Assuming the result is always 0 | These aggregates can return `NULL`; read with a reference type and apply business defaults intentionally |
| `COUNT(*)` on an empty set | Treating it like `SUM` | `COUNT` returns 0, not SQL `NULL`, in standard queries |
| `getInt` then `getString` then `wasNull` | Checking the wrong column's status | Call `wasNull()` immediately after the target getter |
| Projection omits a column the mapper requires | Confusing `SQLException` with `null` | Document the mapper's column/alias contract clearly |
| `LEFT JOIN` with no child row | Creating an empty dummy child object | Check the child primary key before instantiating |
| DTO uses primitives for nullable columns | `NULL` turns into `0`/`false` | Use wrappers or apply documented conversion rules |
| Field omitted in `PATCH` | Interpreted as an explicit clear | Use a three-state patch type (absent/clear/set) |
| Writing `setObject(index, null)` | Driver fails to infer type or behaves inconsistently | Use `setNull(index, Types.X)` |
| Hiding `SQLException` inside the mapper | Makes identifying the failing column/type difficult | Preserve root cause, add safe context |
| Every class substitutes its own default for null | API and reports diverge on meaning | Define a shared field contract and convert at clear boundaries |

When batch-writing with `PreparedStatement.addBatch()`, still bind **every parameter for each row** via `setXxx` or `setNull` before every `addBatch()` call; do not let values from a previous iteration carry over unintentionally. Wrap batches in a transaction when all-or-nothing commit/rollback semantics are needed, and handle `BatchUpdateException` according to application policy.

## 12. Testing nullable mapping

Write integration tests against a database and driver matching your real environment, because `getObject(..., SomeType.class)`, boolean/date types, and empty-string behavior can differ across vendors.

### Minimal test matrix

| Data in DB | Expected mapper outcome |
| --- | --- |
| `age = NULL` | `profile.age() == null` |
| `age = 0` | `profile.age().equals(0)` |
| `marketing_consent = NULL` | `profile.marketingConsent() == null` |
| `marketing_consent = FALSE` | `Boolean.FALSE.equals(profile.marketingConsent())` |
| `display_name = NULL` | `profile.displayName() == null` |
| `display_name = ''` | Empty string if DB distinguishes it; otherwise document limitation |
| `birth_date = NULL` | `profile.birthDate() == null` |
| Non-existent `id` | `findById(id)` returns `Optional.empty()` |
| `LEFT JOIN` without right-hand match | No dummy child object created |
| Parameter written as `null` via `setNull` | Reading back yields `null`, not 0/false |
| `PATCH` absent / clear / set | Respectively keeps existing / writes `NULL` / writes new value |

Tests should also verify: `NOT NULL` violations throw `SQLException` without leaving partial state; SQL column labels match the mapper; consecutive updates between `false` and `NULL` remain distinguishable when read back; and connections, statements, and result sets are always closed.

A small Java-side check illustrating the distinction:

```java
Integer unknownAge = null;
Integer newbornAge = 0;

assert unknownAge == null;
assert newbornAge != null && newbornAge == 0;

Boolean unknownConsent = null;
Boolean declined = false;

assert unknownConsent == null;
assert Boolean.FALSE.equals(declined);
assert !Boolean.TRUE.equals(unknownConsent);
```

`assert` runs only when Java assertions are enabled (e.g. `-ea`). In an actual test suite, use your testing framework's assertions and verify results coming from **real JDBC/DB operations** rather than only checking locally assigned Java variables.

## 13. Practice exercises

Given the `customer_profiles` table from section 2 and these three requirements:

1. Write a method returning `Optional<CustomerProfile>` by id; test with a profile having `age = NULL`, one having `age = 0`, and a non-existent id. Explain why the three outcomes must differ.
2. Implement updating `marketing_consent` to distinguish **do not update**, **clear answer**, and **set `false`**. Pick an appropriate input type and `PreparedStatement` binding strategy.
3. Write a query fetching profiles with no birth date specified; then add a feature fetching profiles where `display_name = 'Linh'` without altering rows where `display_name IS NULL`.

Suggested approach:

- Exercise 1 uses `rs.next()` to check row existence, and `getInt` + `wasNull` (or driver-supported `getObject(..., Integer.class)`) to separate SQL `NULL` from `0`.
- Exercise 2 uses a three-state type like `PatchField<Boolean>`, `setNull(..., Types.BOOLEAN)` to clear, and `setBoolean(..., false)` to store a refusal.
- Exercise 3 uses `WHERE birth_date IS NULL` for the first query and `WHERE display_name = ?` with `setString` for the second. Distinguish an omitted search filter from an intent to filter for `NULL`.

## 14. Checklist when adding a nullable column

Before wrapping up a JDBC feature, check:

1. Is there a clear business reason for the column to allow `NULL`, and is the meaning of `NULL` documented?
2. Does the schema specify `NULL`/`NOT NULL`, `DEFAULT`, and constraints accurately?
3. Does the Java DTO/record use a reference type for the nullable column and preserve `0`/`false`/`""`?
4. Does the mapper call `wasNull()` immediately after primitive getters or use an appropriate reference getter?
5. Does the DAO distinguish `rs.next() == false` from an existing row with a `NULL` column?
6. Does `PreparedStatement` use typed `setNull` and bind values via parameters?
7. Does `PATCH` distinguish **omitted**, **null sent**, and **value sent**?
8. Do queries use `IS NULL`/`IS NOT NULL` accurately, and do tests cover edge cases?
9. If `JOIN`s are used, does the mapper check the key on the optional table?
10. Have driver and real DB behaviors been verified with write–read tests?

A solid JDBC mapper must **preserve data meaning**. It should never silently turn `NULL` into `0`, `false`, or an empty string "for convenience"; such conversions are only right when backed by explicit business rules. When schema, Java records, `ResultSet`, `PreparedStatement`, and API contracts agree on nullability, your application avoids subtle bugs across CRUD, queries, reporting, and partial updates.
