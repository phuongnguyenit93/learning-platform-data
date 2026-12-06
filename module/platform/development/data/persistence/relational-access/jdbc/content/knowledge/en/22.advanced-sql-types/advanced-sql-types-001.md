# Working with SQL Array and Java Value Arrays in JDBC

## 1. What Is a SQL Array?

In the **Advanced SQL Types** chapter, `ARRAY` is a data type used to store or pass **an ordered collection of elements** in a relational database. JDBC (Java Database Connectivity), Java's API for accessing relational databases, provides the **`java.sql.Array`** interface to exchange array values between Java and SQL.

Suppose an application stores tags associated with an article:

~~~text
Java:       String[] tags = {"java", "jdbc", "sql"};
                               │
             Connection.createArrayOf("text", tags)
                               │
JDBC:                     java.sql.Array
                               │
                   PreparedStatement.setArray(...)
                               │
PostgreSQL:               TEXT[] in column tags
~~~

This topic involves **three concepts to distinguish**:

| Concept | Role | Example |
| --- | --- | --- |
| **Java array** | Data structure existing in program memory | `String[]`, `Integer[]`, `BigDecimal[]` |
| **SQL ARRAY type** | Data type supported by the DBMS to represent elements in a column, expression, or SQL parameter | PostgreSQL `TEXT[]` |
| **`java.sql.Array`** | JDBC interface representing a SQL ARRAY value and providing ways to access or convert elements | Result of `createArrayOf(...)` or `ResultSet.getArray(...)` |

**`java.sql.Array` is not `String[]`, `Integer[]`, or `java.util.List`.** It is a JDBC object tied to how the driver represents a SQL value, with its own lifecycle and resource-release method.

After this lesson, you will know when to use SQL ARRAY, how to create and pass it into a `PreparedStatement`, how to read it back into a Java array, handle `NULL`, manage resources, and distinguish standard JDBC APIs from DBMS-specific syntax.

## 2. When Should You Use SQL Array?

SQL ARRAY is useful when a value has multiple elements **of the same type** and the database provides appropriate support: a list of tags for an entity, a set of measurement points, a list of IDs passed into a query, or relatively simple multi-valued attributes.

For example, an article has tags `["java", "jdbc", "sql"]`. In PostgreSQL, you can declare:

~~~sql
-- PostgreSQL syntax; not universal across all DBMSs.
CREATE TABLE article (
    id   BIGINT PRIMARY KEY,
    tags TEXT[]
);

INSERT INTO article (id, tags)
VALUES (1, ARRAY['java', 'jdbc', 'sql']);
~~~

Not every database implements SQL ARRAY the same way. PostgreSQL has array types like `text[]`, `integer[]`; other DBMSs may use proprietary collection types, offer limited support, or not directly support `Connection.createArrayOf`. **Always check the JDBC driver and syntax of the DBMS in use.**

ARRAY also does not automatically replace a many-to-many relational design. If each tag must carry its own metadata, foreign keys, access permissions, or be frequently queried/joined, a junction table `article_tag(article_id, tag_id)` may be a better fit. The decision also depends on indexing capabilities, constraint checking, and query volume.

## 3. Essential JDBC APIs

| API | Purpose | Key Points |
| --- | --- | --- |
| `Connection.createArrayOf(typeName, elements)` | Creates a `java.sql.Array` from a Java object array | `typeName` is the **SQL type name of the element**, e.g., `text` in PostgreSQL, not `text[]`. |
| `PreparedStatement.setArray(index, sqlArray)` | Binds a SQL ARRAY to a `?` parameter | Placeholder `index` is **1-based**. |
| `ResultSet.getArray(column)` | Retrieves a SQL ARRAY value from a result column | May return `null` when the column contains SQL `NULL`. |
| `Array.getArray()` | Converts the entire SQL ARRAY into a Java array per driver mapping | The concrete Java array type depends on the element type and driver. |
| `Array.getArray(index, count)` | Retrieves a slice of the array | Per the JDBC API, `index` is **1-based**. |
| `Array.getResultSet()` | Reads elements as a two-column `ResultSet` | Column 1 is the element index, column 2 is the element value. |
| `Array.getBaseType()` / `getBaseTypeName()` | Identifies the SQL type of the **element** | `getBaseType()` returns the type code from `java.sql.Types`. |
| `Array.free()` | Releases resources associated with the ARRAY value | Do not continue using the ARRAY object after calling `free()`. |

### 3.1. Creating a SQL ARRAY from a Java Array

Example of passing a string array to a PostgreSQL `TEXT[]` column:

~~~java
String[] javaTags = {"java", "jdbc", "sql"};
java.sql.Array sqlTags = connection.createArrayOf("text", javaTags);

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO article (id, tags) VALUES (?, ?)")) {
    ps.setLong(1, 10L);
    ps.setArray(2, sqlTags);
    ps.executeUpdate();
} finally {
    sqlTags.free();
}
~~~

Here, `"text"` is the **base element type** in PostgreSQL; `"text[]"` is not automatically treated as a valid element type name in `createArrayOf`. For PostgreSQL integer types, drivers typically accept `"integer"` or `"int4"`; accepted type names must still be verified against the driver.

The `createArrayOf` method takes an `Object[]` parameter. Therefore, reference element types such as `String[]`, `Integer[]`, or `BigDecimal[]` work directly:

~~~java
Integer[] javaIds = {101, 102, 103};
java.sql.Array sqlIds = connection.createArrayOf("integer", javaIds);
try {
    // Bind sqlIds to PreparedStatement when needed.
} finally {
    sqlIds.free();
}
~~~

**Primitive arrays such as `int[]` are not `Object[]`.** If you have an `int[]`, convert it to `Integer[]` first:

~~~java
int[] rawIds = {101, 102, 103};
Integer[] boxedIds = java.util.Arrays.stream(rawIds)
        .boxed()
        .toArray(Integer[]::new);
~~~

Do not pass `Arrays.asList(rawIds)` expecting a `List<Integer>`: for `int[]`, that call creates a list containing **a single element, which is the entire `int[]` array**.

### 3.2. Reading a SQL ARRAY from a ResultSet

Reading requires **two steps**: obtain the `java.sql.Array` object from the `ResultSet`, then ask JDBC to convert it into a Java array or an element `ResultSet`.

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT tags FROM article WHERE id = ?")) {
    ps.setLong(1, 10L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            java.sql.Array sqlTags = rs.getArray("tags");
            if (sqlTags != null) {
                try {
                    Object values = sqlTags.getArray();
                    if (values instanceof String[]) {
                        String[] tags = (String[]) values;
                        System.out.println(java.util.Arrays.toString(tags));
                    }
                } finally {
                    sqlTags.free();
                }
            }
        }
    }
}
~~~

With a `TEXT[]` column and a compatible PostgreSQL driver, the result is typically `String[]`. **Do not assume every SQL ARRAY produces `String[]` or `Object[]`**: some drivers may return a different array type depending on the elements, configured types, or driver version. Check the returned runtime type or use `getResultSet()` to convert element by element.

## 4. Complete Example: Writing and Reading a List of Tags

Assume the `article` table has already been created as in Section 2 and the application has a valid `Connection` pointing to PostgreSQL. The example below splits writing and reading into two DAO methods while managing `PreparedStatement`, `ResultSet`, and `java.sql.Array`:

~~~java
import java.sql.Array;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ArticleTagsDao {
    private ArticleTagsDao() {}

    public static void insert(Connection connection, long articleId,
                              String[] tags) throws SQLException {
        Objects.requireNonNull(tags, "tags");

        // "text" is the SQL type name of the ELEMENT in PostgreSQL.
        Array sqlTags = connection.createArrayOf("text", tags);
        try {
            String sql = "INSERT INTO article (id, tags) VALUES (?, ?)";
            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setLong(1, articleId);
                ps.setArray(2, sqlTags);
                ps.executeUpdate();
            }
        } finally {
            sqlTags.free();
        }
    }

    public static List<String> readTags(Connection connection, long articleId)
            throws SQLException {
        String sql = "SELECT tags FROM article WHERE id = ?";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, articleId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Article not found: " + articleId);
                }

                Array sqlTags = rs.getArray("tags");
                if (sqlTags == null) {
                    return null; // The tags column actually holds SQL NULL.
                }

                try {
                    List<String> result = new ArrayList<>();
                    // Array ResultSet: column 1 = index; column 2 = value.
                    try (ResultSet elements = sqlTags.getResultSet()) {
                        while (elements.next()) {
                            long oneBasedIndex = elements.getLong(1);
                            String tag = elements.getString(2);
                            result.add(tag); // tag may be null.
                        }
                    }
                    return result;
                } finally {
                    sqlTags.free();
                }
            }
        }
    }
}
~~~

How to call it:

~~~java
try (Connection connection = dataSource.getConnection()) {
    ArticleTagsDao.insert(connection, 20L,
            new String[]{"java", "jdbc", "sql"});

    List<String> tags = ArticleTagsDao.readTags(connection, 20L);
    System.out.println(tags); // [java, jdbc, sql]
}
~~~

The example assumes `dataSource` is configured and `id = 20` does not yet exist. In a real application, connection acquisition and transaction boundaries may be managed by a service or transaction manager; DAOs receive a `Connection` to participate in the business operation's connection. **`Array.free()` only releases the JDBC ARRAY object; it does not commit or roll back the transaction.**

### Why Read via `Array.getResultSet()`?

`getResultSet()` represents elements as a **two-column** result, allowing you to invoke JDBC getters like `getString(2)`, `getInt(2)`, or `getBigDecimal(2)` depending on the type:

| Column | Content |
| --- | --- |
| 1 | Element position in the SQL ARRAY |
| 2 | Element value, which may be SQL `NULL` |

This is a useful choice when you need to process elements individually and want to avoid casting the entire Java array under a specific type assumption. However, do not assume the driver always streams elements; memory cost, retrieval mechanics, and support for `getResultSet(index, count)` depend on the implementation.

## 5. Data Type Mapping and NULL Cases

### 5.1. SQL and Java Element Types

The table below shows only common mappings. Exact types may still vary by driver:

| SQL Element Type | Common Java Element Type | Notes |
| --- | --- | --- |
| `VARCHAR`, `TEXT` | `String` | `TEXT` is a common type name in PostgreSQL. |
| `INTEGER` | `Integer` | Use `Integer[]` when creating an ARRAY via the standard API accepting `Object[]`. |
| `BIGINT` | `Long` | Distinguish from `Integer` to avoid losing value range. |
| `DECIMAL`, `NUMERIC` | `BigDecimal` | Avoids precision loss when working with exact numbers. |
| `BOOLEAN` | `Boolean` | May contain `null` elements when allowed by the DB. |
| `DATE` | `java.sql.Date` or a driver-supported type | Support for `LocalDate[]` depends on the driver version. |

For example:

~~~java
java.math.BigDecimal[] prices = {
    new java.math.BigDecimal("12.50"),
    new java.math.BigDecimal("19.99")
};
java.sql.Array sqlPrices = connection.createArrayOf("numeric", prices);
try {
    // Use sqlPrices for a SQL parameter of the matching type.
} finally {
    sqlPrices.free();
}
~~~

The snippet above assumes the driver accepts the element type name `numeric` (e.g., PostgreSQL). Do not build a SQL ARRAY by concatenating elements into a SQL string or JSON-like string; `PreparedStatement.setArray` passes the value as a typed parameter.

### 5.2. SQL NULL, Empty Array, and NULL Elements Are Different

The three values below have distinct meanings:

| SQL Value (PostgreSQL) | Meaning When Read with JDBC |
| --- | --- |
| `NULL::text[]` | **The entire column is NULL**; `rs.getArray(...)` returns `null`. |
| `ARRAY[]::text[]` | **Empty array**; `getArray()` returns a zero-length array or `getResultSet()` has zero rows. |
| `ARRAY['java', NULL, 'sql']::text[]` | **Array with three elements**, where the middle element is `null`. |

When passing an empty array from Java:

~~~java
Array emptyTags = connection.createArrayOf("text", new String[0]);
try {
    // setArray(..., emptyTags) to write an empty array.
} finally {
    emptyTags.free();
}
~~~

When you want to write **SQL NULL for the entire column**, use `PreparedStatement.setNull(..., Types.ARRAY)` if the driver supports it:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE article SET tags = ? WHERE id = ?")) {
    ps.setNull(1, java.sql.Types.ARRAY);
    ps.setLong(2, 20L);
    ps.executeUpdate();
}
~~~

Some drivers require specifying the concrete array type or casting directly in SQL to handle an untyped `NULL` parameter. In PostgreSQL, `tags = CAST(? AS text[])` can be used when necessary; this is a DBMS-dependent detail.

**Do not conflate** `new String[0]`, `new String[]{null}`, `null`, and the string `"NULL"`. The right choice must come from business semantics.

### 5.3. Accessing a Slice of an Array

If supported by the driver, you can request a slice of the array:

~~~java
Array sqlArray = rs.getArray("tags");
if (sqlArray != null) {
    try {
        // Starting at the 2nd element, fetch at most 3 elements.
        Object subArray = sqlArray.getArray(2, 3);
        // Also available: sqlArray.getResultSet(2, 3).
    } finally {
        sqlArray.free();
    }
}
~~~

In the JDBC API, the index passed to `getArray(index, count)` and `getResultSet(index, count)` is **1-based**, not 0-based like `javaArray[0]`. The requested slice must stay within array bounds; the driver may throw a `SQLException` when the index or `count` is invalid.

## 6. Using SQL ARRAY in Query Conditions

A common use of ARRAY is **passing multiple parameters through a single placeholder**. In PostgreSQL:

~~~sql
-- Find articles that have the 'jdbc' tag.
SELECT id, tags
FROM article
WHERE 'jdbc' = ANY(tags);

-- Find articles with the 'jdbc' tag using PostgreSQL's array containment operator.
SELECT id, tags
FROM article
WHERE tags @> ARRAY['jdbc']::text[];
~~~

Using `PreparedStatement` to pass a **value** to match:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id FROM article WHERE ? = ANY(tags)")) {
    ps.setString(1, "jdbc");
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong(1));
        }
    }
}
~~~

Or passing **a list of IDs** to match against each row:

~~~java
Long[] ids = {10L, 20L, 30L};
Array sqlIds = connection.createArrayOf("bigint", ids);
try {
    try (PreparedStatement ps = connection.prepareStatement(
            "SELECT id FROM article WHERE id = ANY(?)")) {
        ps.setArray(1, sqlIds);
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getLong("id"));
            }
        }
    }
} finally {
    sqlIds.free();
}
~~~

`ANY`, `@>`, `::text[]`, and the array syntax above belong to **PostgreSQL**, not to a uniform operator/syntax across all DBMSs. For a database that does not support passing ARRAY this way, choose another way to pass a set of values, such as multiple `IN (?, ?, ...)` placeholders, a temporary table, or a table-valued parameter mechanism provided by the DBMS.

Note: `WHERE id IN (?)` **does not mean** JDBC will automatically expand an `Array` into a `?, ?, ?` list. One placeholder represents one SQL parameter; the SQL syntax must support the type of the bound value.

## 7. Lifecycle and Common Pitfalls

### 7.1. Releasing ARRAY at the Right Time

A safe rule is:

1. Create `Array` via `createArrayOf`, or obtain it via `ResultSet.getArray`.
2. Complete `setArray` **and execute the statement**, or finish reading data via `getArray`/`getResultSet`.
3. Call `free()` in `finally` once the object is no longer needed.
4. Close the element `ResultSet` before freeing the `Array`, close the `PreparedStatement`, and close/return the `Connection` when the connection-owning layer finishes.

Do not call `free()` immediately after `ps.setArray(...)` before the statement is executed: the driver may still need the value when `executeUpdate()` or `executeQuery()` runs.

### 7.2. Common Errors

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `SQLFeatureNotSupportedException` when calling `createArrayOf` | Driver/DBMS does not support the feature | Check driver version and DBMS collection mechanisms; consider an alternative strategy. |
| `typeName` error | Passing the array type name instead of the element type, or using another DBMS's type name | Use the appropriate element type name, e.g., `text` for PostgreSQL `TEXT[]`. |
| Java type error when reading | Casting the `Object` from `getArray()` to an incompatible array type | Check runtime type, use an appropriate mapping, or use `getResultSet()`. |
| `createArrayOf("integer", ids)` fails to compile | `ids` is `int[]`, not `Object[]` | Convert to `Integer[]`. |
| Reads `null` when an empty list was expected | Column contains SQL `NULL` | Define explicit null vs. empty policies. |
| Error after `free()` | Continuing to use a freed `Array` | Do not reuse; create a new `Array` value when needed. |
| `IN (?)` query fails to filter multiple IDs properly | Assuming one placeholder auto-expands into multiple elements | Use the DBMS array syntax or generate the exact number of placeholders. |
| Large array data consumes high memory | Driver has to convert or buffer many elements at once | Evaluate data size, batch or use temporary tables, and check driver behavior. |

### 7.3. Multidimensional Arrays and Custom Types

SQL ARRAYs may have specific rules regarding dimensionality, composite element types, lower-bound indices, and mapping behavior. For example, PostgreSQL supports multidimensional arrays, but **do not assume** an `Object[][]` will be converted identically by every JDBC driver. Structured or user-defined types may require custom mapping. Consult the driver documentation, inspect SQL metadata, and test against the target DBMS before deploying.

## 8. Hands-On Practice and Review Questions

Use the `article` table in PostgreSQL and try the following in sequence:

1. Insert `new String[]{"java", "jdbc"}` using `createArrayOf("text", ...)` and `setArray`. Read it back with `getArray()` and `getResultSet()`, and compare element order.
2. Insert an empty array, then update the column to SQL `NULL`. Verify that one case returns an empty array while the other yields `rs.getArray("tags") == null`.
3. Insert an array containing a `null` element; check what `elements.getString(2)` returns at that position.
4. Try `getArray(2, 1)` on an array with at least two elements; compare its starting position with `tags[1]` in Java.
5. Query `SELECT id FROM article WHERE id = ANY(?)` using `Long[]`; then try `WHERE id IN (?)` to see why the two parameter bindings are not equivalent.

Before taking an ARRAY solution to production, answer: **Do the DBMS and driver support SQL ARRAY? What is the exact SQL element type? Does the application distinguish NULL, empty, and NULL elements? Who is responsible for calling `free()`? What specific query syntax or indexing is required?**

**Remember:** convert `String[]` or `Integer[]` into a SQL ARRAY with `Connection.createArrayOf`, pass it via `PreparedStatement.setArray`, read it via `ResultSet.getArray` followed by `Array.getArray`/`getResultSet`, and call `Array.free()` when finished. This is the core cycle for working with Java value arrays and SQL ARRAY through JDBC; array type compatibility and SQL syntax must still be verified per DBMS.
