# Choosing Between Primitive and Wrapper Java Types When Working with JDBC

In **JDBC (Java Database Connectivity)**, Java applications read and write data from relational databases using Java data types. A seemingly small choice — using **int** or **Integer**, **long** or **Long**, **boolean** or **Boolean** — can determine whether the program accurately represents or loses the meaning of **SQL NULL** values.

This is a core topic of the **Data Types and NULLs** chapter: distinguishing Java *primitive* types from *wrapper* types, identifying when data may be absent, and using JDBC APIs so **NULL** is never confused with **0** or **false**.

In one sentence:

> Use a **primitive type** when a value is guaranteed to exist and has no NULL state in the Java model; use a **wrapper type** when you also need to represent the absence of a value, while handling NULL intentionally.

## 1. How do primitive types and wrapper types differ?

Java has eight primitive types and corresponding wrapper classes:

| Primitive type | Wrapper type | Example values | Can hold Java null? |
| --- | --- | --- | --- |
| **byte** | **Byte** | 8 | Only Byte |
| **short** | **Short** | 125 | Only Short |
| **int** | **Integer** | 42 | Only Integer |
| **long** | **Long** | 100000L | Only Long |
| **float** | **Float** | 2.5f | Only Float |
| **double** | **Double** | 3.14 | Only Double |
| **boolean** | **Boolean** | true, false | Only Boolean |
| **char** | **Character** | 'A' | Only Character |

Example:

~~~java
int stock = 0;                // Always has an int value.
Integer minimumStock = null;  // Can represent "not yet configured".

boolean enabled = false;      // Only true or false.
Boolean approved = null;      // Can be true, false, or unknown.
~~~

A **primitive type** stores a value within its defined domain; it cannot be assigned null. A **wrapper type** is a reference type that can point to an object holding a value or hold null. For example, a Boolean's state can represent three cases: **true**, **false**, and **null**.

In Java, the default value of an uninitialized primitive **field** is 0, false, or the NUL character depending on the type; a wrapper field defaults to null. **Local variables** must be assigned before reading and are not automatically initialized to these defaults.

When working with JDBC, wrapper types are useful because **SQL NULL** is a valid data state in nullable columns. However, merely using a wrapper type does not make JDBC automatically return null; the read method must also be chosen properly.

## 2. SQL NULL is not 0, false, or an empty string

In SQL, **NULL** represents an absent or unknown value in the data model. This is distinct from actual values:

~~~sql
-- Data model example; BOOLEAN type syntax varies by DBMS.
CREATE TABLE notification_preferences (
    user_id       BIGINT PRIMARY KEY,
    retry_limit   INTEGER NULL,
    email_enabled BOOLEAN NULL,
    note          VARCHAR(200) NULL
);
~~~

Records can carry different meanings:

| retry_limit | email_enabled | Illustrative meaning |
| --- | --- | --- |
| **0** | **FALSE** | Do not retry; disable email notifications. |
| **3** | **TRUE** | Retry up to 3 times; enable email. |
| **NULL** | **NULL** | Retry count not yet configured; email state undecided. |

If the application reads retry_limit = NULL as int **0**, or email_enabled = NULL as boolean **false**, it may confuse **not yet configured** with **explicitly choosing 0/false**.

Conversely, if the schema specifies a **NOT NULL** column, the Java model can use a primitive because the NULL state is invalid under the data contract. In that case, ensure the data is validated and the schema actually enforces the constraint.

**Note:** SQL NULL and Java null belong to different contexts. JDBC helps convert between them, but the result depends on the getter type, requested Java type, and JDBC driver capabilities.

## 3. Common pitfall: getInt(), getLong(), and getBoolean() when the column is NULL

Getters returning primitive types cannot return Java null. Therefore, JDBC specifies:

| ResultSet getter | When SQL value is NULL | How to detect |
| --- | --- | --- |
| **getInt(...)** | Returns **0** | Call **wasNull()** |
| **getLong(...)** | Returns **0L** | Call **wasNull()** |
| **getShort(...)** | Returns **0** | Call **wasNull()** |
| **getDouble(...)** | Returns **0.0** | Call **wasNull()** |
| **getFloat(...)** | Returns **0.0f** | Call **wasNull()** |
| **getBoolean(...)** | Returns **false** | Call **wasNull()** |
| **getString(...)** | Returns **null** | Check **== null** |
| **getBigDecimal(...)** | Returns **null** | Check **== null** |

Suppose a SQL query returns a row with **retry_limit = NULL**:

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    if (resultSet.next()) {
        int retryLimit = resultSet.getInt("retry_limit");
        System.out.println(retryLimit); // Prints 0 even though SQL is NULL.
    }
}
~~~

The program does not throw an error, but the **NULL** information is lost if you only inspect retryLimit. To distinguish them, use **ResultSet.wasNull()**:

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    if (resultSet.next()) {
        int rawLimit = resultSet.getInt("retry_limit");
        Integer retryLimit =
                resultSet.wasNull() ? null : Integer.valueOf(rawLimit);

        if (retryLimit == null) {
            System.out.println("Retry limit not yet configured.");
        } else {
            System.out.println("Limit: " + retryLimit);
        }
    }
}
~~~

**wasNull() reports whether the most recently read column was SQL NULL**, not whether the entire ResultSet has rows or all columns are NULL. Consequently, it must be called **immediately after the getter being checked**:

~~~java
int rawLimit = resultSet.getInt("retry_limit");
boolean limitWasNull = resultSet.wasNull();  // Correct: checks retry_limit.

boolean rawEnabled = resultSet.getBoolean("email_enabled");
boolean enabledWasNull = resultSet.wasNull(); // Checks email_enabled.
~~~

Do not read another column and then call wasNull() to ask about a previously read column:

~~~java
int rawLimit = resultSet.getInt("retry_limit");
boolean rawEnabled = resultSet.getBoolean("email_enabled");

// WRONG INTENT: the result below refers to email_enabled, not retry_limit.
boolean retryLimitWasNull = resultSet.wasNull();
~~~

The wasNull() method is only meaningful after a valid column read; it does not replace **resultSet.next()**.

## 4. When can getObject(..., Integer.class) be used?

JDBC provides the **getObject(column, Class<T>)** getter to request converting a column to a specific Java type. With JDBC 4.1 and a driver supporting the corresponding mapping, you can retrieve **Integer**, **Long**, or **Boolean** while preserving null:

~~~java
Integer retryLimit = resultSet.getObject("retry_limit", Integer.class);
Boolean emailEnabled = resultSet.getObject("email_enabled", Boolean.class);
~~~

When the SQL value is NULL, these reference objects can receive **null**, eliminating the need to call wasNull() for each column. This syntax is concise when the type mapping is properly supported by the driver.

However, the ability to convert from a specific SQL column type to a specific Java class can vary by **driver and version**. If the driver does not support a mapping, the method may throw SQLException or SQLFeatureNotSupportedException. Do not assume Boolean.class is always compatible with every way a DB represents flags (BOOLEAN, BIT, TINYINT, or other forms).

A broadly compatible and explicit approach is **primitive getter + wasNull()**, especially when working with drivers whose typed getObject support is uneven.

**Do not guess the type from getObject(column) and cast unconditionally:**

~~~java
// Risk: the object returned by the driver might not be an Integer.
Integer count = (Integer) resultSet.getObject("counter");
~~~

The Java type returned by getObject() does not depend solely on the shape of the value; it also depends on the **SQL type** and driver mapping. You can use typed getObject carefully, or a specific well-defined getter.

## 5. Choosing types for the Java data model

Consider the properties of a record:

| Field | Constraint/meaning | Suggested Java type | Reason |
| --- | --- | --- | --- |
| **id** | Primary key **BIGINT NOT NULL**, already exists in DB | **long** | Always has a value when reading a persisted record. |
| **quantity** | **INTEGER NOT NULL**, quantity can be 0 | **int** | 0 is a real value; there is no absent state. |
| **retry_limit** | **INTEGER NULL**, unset has distinct meaning | **Integer** | Distinguishes null from 0. |
| **email_enabled** | **BOOLEAN NULL**, state undecided | **Boolean** | Distinguishes null from false. |
| **total_amount** | **DECIMAL NOT NULL** | **BigDecimal** | Currency/decimals require exact precision; BigDecimal is a reference type. |
| **note** | **VARCHAR NULL** | **String** | String is a reference type and can be null. |
| **created_on** | **DATE NOT NULL** | **LocalDate** | Modern date types are reference types; check the NOT NULL contract. |

**BigDecimal**, **String**, and **LocalDate** are not wrappers of corresponding primitives. They are inherently **reference types**; using them does not mean every column must allow SQL NULL. Base your decision on data semantics and constraints.

Do not use **int** for a SQL INTEGER NULL column merely because “defaulting to 0 is fine” if 0 has a different business meaning. Likewise, do not use **Boolean** just to be “flexible” when the business domain truly has only two states guaranteed by **NOT NULL**: the chosen type should express the data contract.

### A class representing data with NULL

Example Java class for the notification_preferences table:

~~~java
public final class NotificationPreference {
    private final long userId;
    private final Integer retryLimit;
    private final Boolean emailEnabled;
    private final String note;

    public NotificationPreference(
            long userId, Integer retryLimit,
            Boolean emailEnabled, String note) {
        this.userId = userId;
        this.retryLimit = retryLimit;
        this.emailEnabled = emailEnabled;
        this.note = note;
    }

    public long getUserId() {
        return userId;
    }

    public Integer getRetryLimit() {
        return retryLimit;
    }

    public Boolean getEmailEnabled() {
        return emailEnabled;
    }

    public String getNote() {
        return note;
    }
}
~~~

This class clearly separates an **existing** record (userId has a value) from attributes that **may not have been set yet**. A NotificationPreference object with retryLimit == null can still represent a valid record.

## 6. Complete example: reading a record and preserving SQL NULL

The following snippet reads a record by user_id. It returns **Optional.empty()** when **there is no row**, and returns a **NotificationPreference** when a row exists — even if some columns in the row are SQL NULL.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

public final class NotificationPreferenceRepository {

    public Optional<NotificationPreference> findByUserId(
            Connection connection, long userId) throws SQLException {
        String sql = "SELECT user_id, retry_limit, email_enabled, note " +
                     "FROM notification_preferences WHERE user_id = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, userId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty(); // No record found.
                }

                long id = rs.getLong("user_id"); // NOT NULL column.

                int rawRetry = rs.getInt("retry_limit");
                Integer retryLimit = rs.wasNull() ? null : rawRetry;

                boolean rawEmail = rs.getBoolean("email_enabled");
                Boolean emailEnabled = rs.wasNull() ? null : rawEmail;

                String note = rs.getString("note"); // SQL NULL -> Java null.

                NotificationPreference preference =
                        new NotificationPreference(
                                id, retryLimit, emailEnabled, note);
                return Optional.of(preference);
            }
        }
    }
}
~~~

Usage example:

~~~java
NotificationPreferenceRepository repository =
        new NotificationPreferenceRepository();

try (Connection connection = dataSource.getConnection()) {
    java.util.Optional<NotificationPreference> found =
            repository.findByUserId(connection, 1001L);

    if (!found.isPresent()) {
        System.out.println("User has no preference record.");
    } else {
        NotificationPreference preference = found.get();
        Integer retryLimit = preference.getRetryLimit();
        if (retryLimit == null) {
            System.out.println("Retry limit has not been set.");
        } else {
            System.out.println("Retry limit: " + retryLimit);
        }
    }
}
~~~

The snippet uses an application-provided **dataSource**, and the NotificationPreference and NotificationPreferenceRepository classes defined above. The findByUserId() method only **borrows Connection** and closes the PreparedStatement and ResultSet it creates; the caller is responsible for closing the Connection it obtained from DataSource.

Points to remember:

1. **Optional.empty()** describes **no row exists**.
2. **Optional.of(preference)** describes **a row exists**.
3. **preference.getRetryLimit() == null** describes **the row exists, but the retry_limit column has SQL NULL**.

If you only returned Optional<Integer> for retry_limit via **Optional.ofNullable(value)**, both “no row” and “row exists but column is NULL” would turn into Optional.empty(). When business logic needs to distinguish those two states, return an object representing the record, as in the example.

## 7. Writing nullable values with PreparedStatement

Using **Integer** or **Boolean** in Java does not automatically make a SQL statement understand null. When binding parameters, you must specify the SQL type of a NULL parameter.

Example method updating preferences, allowing columns to be reset to NULL:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;

public int updatePreference(
        Connection connection,
        long userId,
        Integer retryLimit,
        Boolean emailEnabled) throws SQLException {

    if (retryLimit != null && retryLimit < 0) {
        throw new IllegalArgumentException("retryLimit cannot be negative");
    }

    String sql = "UPDATE notification_preferences " +
                 "SET retry_limit = ?, email_enabled = ? WHERE user_id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        if (retryLimit == null) {
            statement.setNull(1, Types.INTEGER);
        } else {
            statement.setInt(1, retryLimit);
        }

        if (emailEnabled == null) {
            statement.setNull(2, Types.BOOLEAN);
        } else {
            statement.setBoolean(2, emailEnabled);
        }

        statement.setLong(3, userId);
        return statement.executeUpdate();
    }
}
~~~

In this example:

- **setInt** and **setBoolean** take primitive values; Java automatically *unboxes* non-null wrapper values on the call.
- **setNull(index, sqlType)** explicitly specifies SQL NULL and the corresponding JDBC type.
- **Types.INTEGER** and **Types.BOOLEAN** are **java.sql.Types** constants. For DBs storing booleans as BIT, TINYINT, or another type, use the SQL type and binding method matching the schema/driver.
- **setObject(index, value, sqlType)** is also a typed binding approach, including for null, when supported by the driver.
- Using **setString(1, null)** or **setObject(1, null)** without a type can create reliance on how the driver infers the SQL type; specify the type explicitly for NULL, especially in queries with type-sensitive expressions.

**Important note on update APIs:** Here, null means **write SQL NULL**. In a partial-update API, sometimes “omitting a field” means **keep the old value**. These two intentions are different; if you need to distinguish “unchanged”, “set to NULL”, and “set to a value”, design a dedicated DTO/presence marker rather than relying solely on a nullable Integer.

## 8. Avoiding autoboxing and unboxing errors

Java automatically converts between primitives and wrapper types in many expressions:

~~~java
int x = 5;
Integer boxed = x; // Autoboxing: int -> Integer.
int y = boxed;     // Unboxing: Integer -> int.
~~~

However, if the wrapper is **null**, unboxing throws a **NullPointerException**:

~~~java
Integer retryLimit = null;

// DANGEROUS: comparing against 0 requires unboxing retryLimit.
if (retryLimit > 0) {
    System.out.println("Will retry.");
}

// DANGEROUS: assignment requires unboxing null.
int value = retryLimit;
~~~

One way to handle this is to explicitly decide the business meaning:

~~~java
if (retryLimit == null) {
    System.out.println("Not configured.");
} else if (retryLimit > 0) {
    System.out.println("Retries allowed.");
} else {
    System.out.println("Configured for no retries.");
}
~~~

If business rules **truly specify** that missing configuration means 0, you can convert explicitly:

~~~java
int effectiveRetryLimit = (retryLimit == null) ? 0 : retryLimit;
~~~

Replacing null with 0 is a **business decision**; it should not happen silently because getInt() was accidentally chosen instead of a nullable getter.

### For Boolean, distinguish three states

~~~java
Boolean emailEnabled = null;

// WRONG: emailEnabled can be null -> NullPointerException.
// if (emailEnabled) { ... }

if (emailEnabled == null) {
    System.out.println("Email enabled/disabled undecided.");
} else if (emailEnabled) {
    System.out.println("Email enabled.");
} else {
    System.out.println("Email disabled.");
}
~~~

The expression **Boolean.TRUE.equals(emailEnabled)** is null-safe and suitable if you only want to ask “is it specifically true?”. However, it returns false for **both false and null**; do not use that approach when business logic needs to keep the “undecided” state separate.

Implicit unboxing operations can occur in **arithmetic operators, comparisons, ternary operators, method arguments**, and when assigning a wrapper to a primitive. Check for null before those spots.

## 9. NOT NULL constraints, default values, and unsaved data

A sensible way to choose types is to start from the data contract:

~~~mermaid
flowchart TD
    A[Attribute to map from SQL] --> B{Is SQL NULL a valid meaning?}
    B -- Yes --> C[Use a nullable type]
    C --> D[Read with a getter that preserves NULL]
    B -- No --> E{Valid value exists when object is created?}
    E -- Yes --> F[Consider appropriate primitive]
    E -- No --> G[Use a separate uninitialized state or wrapper with contract]
    D --> H[Check null before use]
    F --> I[Enforce NOT NULL at DB and application]
    G --> H
~~~

For example, an **id BIGINT NOT NULL** column on a persisted record can map to **long**. Yet before inserting, an object not yet assigned an ID might need **Long id = null** to represent “key not yet assigned”. These are two different **lifecycle stages**:

- **DTO/object prepared for creation:** ID does not exist yet; can be represented by a nullable Long or by designing a creation object without an ID.
- **Object read from DB:** ID is guaranteed to exist; can use long with a clear contract.

Thus, **SQL NOT NULL does not automatically force every Java class to use primitives**. A wrapper type may be needed in one application layer even if persisted rows disallow NULL. What matters is defining and enforcing contract boundaries.

Conversely, a **SQL default value** does not necessarily mean Java can arbitrarily substitute 0 for NULL. For example, **DEFAULT 0** applies when an INSERT causes the DB to use the default; sending **explicit NULL** into a nullable column may store NULL, whereas sending NULL into a NOT NULL column may cause an error, depending on the definition and DB. Do not assume **DEFAULT** replaces every NULL sent in.

## 10. Special cases to consider

### 10.1. Aggregate functions SUM and COUNT

For queries without GROUP BY:

~~~sql
SELECT COUNT(*) AS order_count,
       SUM(total_amount) AS total_amount
FROM orders
WHERE customer_id = ?
~~~

Even when no orders match the condition, **COUNT(*)** typically returns one row containing **0**, whereas **SUM(total_amount)** returns **SQL NULL** because there are no non-NULL input values to sum.

~~~java
if (resultSet.next()) {
    long orderCount = resultSet.getLong("order_count");
    java.math.BigDecimal total =
            resultSet.getBigDecimal("total_amount"); // May be null.
}
~~~

For monetary amounts, use **BigDecimal** to preserve decimal precision; do not switch to double merely to avoid null. If business logic wants a sum of 0 instead of NULL, that can be decided in SQL:

~~~sql
SELECT COALESCE(SUM(total_amount), 0) AS total_amount
FROM orders
WHERE customer_id = ?
~~~

**COALESCE** is an intentional choice: it turns the absence of a sum into the value 0, which fits some business cases while erasing the distinction between 0 and NULL.

### 10.2. Comparisons with SQL NULL

Choosing Integer instead of int **does not change SQL's NULL rules**:

~~~sql
-- When binding NULL to ?, the comparison does not become true.
SELECT user_id FROM notification_preferences WHERE retry_limit = ?;

-- To find rows where retry_limit is SQL NULL:
SELECT user_id FROM notification_preferences WHERE retry_limit IS NULL;
~~~

In SQL, the expression **retry_limit = NULL** does not evaluate to TRUE even when the column is also NULL. When a null filter input means finding NULL values, you must build an **IS NULL** condition; when the input is non-null, use **= ?** and bind the value.

### 10.3. Collections and generics

Java generics do not accept primitive types directly:

~~~java
java.util.List<Integer> ids = new java.util.ArrayList<>();
ids.add(101); // Autoboxing int -> Integer.

// Invalid in Java: List<int>.
~~~

Wrapper types are required when using standard generic collections; that does not mean each element should allow null. If an ID list must not contain null, validate inputs before calling JDBC **setLong()** or **setInt()** to prevent NullPointerException.

### 10.4. Size and precision

Type selection must also consider the **value range**. A SQL BIGINT column usually matches long/Long; INTEGER usually matches int/Integer when driver and schema are compatible. **double/Double** does not guarantee exact representation of all decimal values; monetary DECIMAL/NUMERIC data should prefer **BigDecimal**.

Do not work around NULL by picking a type that is too large or too small. **Nullability**, **numeric range**, and **precision** are three independent criteria.

## 11. Should performance decide between primitive and wrapper?

Primitives can avoid object allocation and boxing in some situations, but **database queries also incur network, driver, and SQL execution costs**. Never trade data correctness just to replace Integer with int when a column can hold SQL NULL.

Prioritize in this order:

1. **Data meaning correctness:** Do you need to distinguish NULL from 0/false?
2. **DB and Java model contract correctness:** Nullable columns, NOT NULL, uninitialized values.
3. **JDBC read/write correctness:** Getters, wasNull(), getObject(), setNull(), and SQL types.
4. **Measure performance when needed:** At very high volume, benchmark the real path before optimizing boxing.

When a field is guaranteed to always have a value and the model requires it, a primitive can be a **simple, clear** choice. When null is a valid business state, a wrapper or dedicated state structure is the more accurate descriptive tool.

## 12. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading an INTEGER NULL column with getInt() and treating 0 as real data | Loses distinction between NULL and 0 | Call wasNull() right after getInt(), or typed getObject if supported. |
| Reading BOOLEAN NULL with getBoolean() and treating false as real data | Loses the “undecided” state | Use wasNull() and nullable Boolean. |
| Calling getObject(column) and casting to Integer without checking | Risk of ClassCastException | Use a typed getter or driver-compatible typed getObject. |
| Comparing nullable Integer with 0 without checking | NullPointerException on unboxing | Check null or apply an explicit default. |
| Using if (nullableBoolean) | NullPointerException on null | Check null or use Boolean.TRUE.equals per business rules. |
| Binding null into setInt()/setBoolean() via a wrapper | NullPointerException before or during JDBC call | Use setNull(index, SQL type). |
| Using Optional<Integer> to return a query result for one nullable column | Cannot distinguish “no row” from “row with NULL” | Return Optional of an object representing the record. |
| Assuming NOT NULL suffices for a Java field to always be initialized | Can fail for unsaved objects or buggy mappings | Define object lifecycle and verify contract. |
| Using double to avoid nullable BigDecimal | Loss of decimal precision | Keep BigDecimal and handle NULL. |
| Querying WHERE column = ? with a NULL parameter to find NULL rows | Does not match per SQL semantics | Use IS NULL when searching for NULL. |
| Assuming null always means “do not update field” | Can accidentally write SQL NULL | Model absence and explicit NULL intent separately in update APIs. |

## 13. Self-check questions

1. If a SQL **retry_limit** column has value NULL, what does **resultSet.getInt("retry_limit")** return? How do you tell it is not a real 0?
2. Why can **Boolean** express three states whereas **boolean** cannot?
3. After calling **getInt("a")** then **getBoolean("b")**, which column does **wasNull()** reflect?
4. When should **getObject("retry_limit", Integer.class)** be used, and what must be checked regarding the driver?
5. To write SQL NULL into an INTEGER column via PreparedStatement, which method should be used?
6. Can a method returning Optional<Integer> distinguish “no record found” from “record exists with NULL column”?
7. Why can using a nullable Integer in the expression **retryLimit > 0** cause an error?
8. For a persisted record with a BIGINT NOT NULL key, why might **long** fit while an object not yet assigned a key might need **Long**?
9. How does the result of **SUM(amount)** when there is no non-NULL data differ from **COUNT(*)**?
10. In a partial-update API, why is it necessary to distinguish “field omitted”, “NULL sent”, and “0 sent”?

**Key takeaway:** In JDBC, **primitive types** fit data that always has a value, while **wrapper types** help model nullable states when business logic needs to distinguish them. ResultSet primitive getters return **0/false** for SQL NULL, so you must use **wasNull()** or an appropriate object getter; when writing NULL, use **setNull()** with the right SQL type. Proper design from schema to Java classes prevents semantic data loss, NullPointerException, and bugs when a column lacks a value.
