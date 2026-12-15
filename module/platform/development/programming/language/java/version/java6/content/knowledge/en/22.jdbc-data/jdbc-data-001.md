# NCHAR, NVARCHAR, LONGNVARCHAR, and NClob in JDBC

## 1. The problem: storing and reading Unicode text with the right JDBC data types

A Java application has to handle Vietnamese user names, Japanese addresses, multilingual product descriptions, or long documents containing emoji. This data passes through multiple layers:

~~~text
Java String (UTF-16 code units)
              |
              v
PreparedStatement + JDBC driver
              |
              v
DB parameter / character column according to schema, charset, and collation
              |
              v
ResultSet + JDBC driver
              |
              v
Java String / Reader / NClob
~~~

Java has `String` to represent Unicode content, but **does not have a separate `NString` Java type**. JDBC provides a family of **SQL national character types** to express the intent of working with the database's national character set:

- **`NCHAR`**: fixed-length national character string.
- **`NVARCHAR`**: variable-length national character string.
- **`LONGNVARCHAR`**: large-capacity variable-length national character string.
- **`NCLOB`**: national character large object, typically used for very long text.

The corresponding Java objects are usually `String`, `Reader`, or `java.sql.NClob`. A program can use the `setNString`, `setNCharacterStream`, `setNClob`, `getNString`, `getNCharacterStream`, and `getNClob` methods to communicate with the JDBC driver.

**Do not infer that without the N prefix, text cannot store Unicode.** Many DBMSs can store Unicode directly in `VARCHAR` or `TEXT` if the database/column uses a suitable charset (for example, PostgreSQL with UTF-8). The N-type family is a **standard concept in JDBC**, whereas physical SQL type names and storage mechanisms **depend on the DBMS/driver**.

This lesson uses Java 17+ and only current JDBC APIs. The first complete example compiles and runs with the JDK alone to test API calls and `NClob` handling using a test double; the later section explains how to test with a real database when a suitable driver and schema are available.

## 2. Comparison table of the four JDBC types

| JDBC type | Characteristics | Java receiving type | Commonly used APIs |
| --- | --- | --- | --- |
| `NCHAR` | National string of **fixed length**; DB may pad with spaces | `String` | `setNString`, `getNString` |
| `NVARCHAR` | National string of **variable length** within column limits | `String` | `setNString`, `getNString` |
| `LONGNVARCHAR` | **Long** national character data; physical storage depends on DB | `String` or `Reader` | `setNCharacterStream`, `getNCharacterStream` |
| `NCLOB` | National character **large object**, with its own lifecycle/resources | `NClob` or `Reader` | `setNClob`, `getNClob`, `createNClob` |

Why do both `LONGNVARCHAR` and `NCLOB` exist? Both can carry long text, but `LONGNVARCHAR` represents a **long varying character value** at the JDBC type level, whereas `NCLOB` represents a **LOB** with its own management and read/write APIs. A DBMS may map both concepts to the same physical type or only support part of them. You cannot conclude that a SQL Server `NVARCHAR(MAX)` column is itself a native SQL `NCLOB`.

### 2.1. `NCHAR` — fixed-length national text

`NCHAR(n)` in a DBMS that supports it has a fixed number of characters according to the DBMS's rules. If a value is shorter than the declared length, the database may insert **padding**. This is especially important when:

- Reading back region/status codes and comparing with `String.equals`.
- Checking uniqueness, trailing spaces, and collation.
- Defining business keys where trailing spaces may be meaningful.
- Comparing an `NCHAR` column with `NVARCHAR` in a specific DB system.

**Do not automatically call `strip()` after every `getNString`.** Stripping whitespace can corrupt data that business logic intends to preserve, while DB padding must be handled according to the contract/schema. If values do not inherently have a fixed size, choosing `NVARCHAR` is usually more appropriate.

### 2.2. `NVARCHAR` — variable-length national text

`NVARCHAR(n)` is usually suitable for labels, names, addresses, and short/medium text segments that require a national character representation. However, the meaning of parameter `n` (characters, bytes, UTF-16 code units, or another rule) and total size limits **must be checked against the DBMS**, not mechanically deduced from `String.length()`.

For example, with SQL Server, `nvarchar(n)` and `nvarchar(max)` are the current choices for Unicode text. With Oracle, the corresponding physical syntax may be `NVARCHAR2(n)`; do not force the standard JDBC name `NVARCHAR` to be an identical DDL type across every DB.

### 2.3. `LONGNVARCHAR` — logical JDBC type for long text

`LONGNVARCHAR` is a constant in `java.sql.Types` and `java.sql.JDBCType`. It represents long national text according to JDBC, but **does not require the DBMS to have a `LONGNVARCHAR` DDL statement**.

For example, SQL Server currently supports long Unicode text with `nvarchar(max)`. The SQL Server `ntext` type is **deprecated** and should not be introduced into new schemas; driver documentation may mention `ntext` as a historical mapping, but modern code should use large-value types. Check the driver's actual mapping rather than inferring from the name `LONGNVARCHAR`.

In Java, streaming with `Reader` avoids holding the entire long string in memory as a single `String` before sending.

### 2.4. `NCLOB` — national character large object

`java.sql.NClob` is an interface that extends `java.sql.Clob`. It provides operations such as:

- `length()`: character length according to the LOB/driver contract.
- `getCharacterStream()`: read characters via `Reader`.
- `getSubString(long pos, int length)`: retrieve part of the value; **SQL LOB positions start at 1**.
- `setString(long pos, String str)` and `setCharacterStream(long pos)`: write data when supported by the driver and object.
- `free()`: release LOB resources, ending use of the object.

An `NClob` may be a locator to a DB-side resource or be partially/mostly materialized on the client by the driver. **Do not assume it is merely an in-memory `String`.** Javadoc describes `NClob` as generally valid within the transaction that created it; the application must use and release it with the proper lifecycle. For very long data, prefer streaming instead of calling `getSubString(...)` to pull everything into RAM.

## 3. Current SQL type constants in Java

`java.sql.Types` provides integers used with JDBC metadata and some binding APIs:

~~~java
int fixed = Types.NCHAR;
int varying = Types.NVARCHAR;
int longVarying = Types.LONGNVARCHAR;
int largeObject = Types.NCLOB;
~~~

This is a **snippet** and requires importing `java.sql.Types`. The `java.sql.JDBCType` enum provides the corresponding constants as `SQLType`:

~~~java
JDBCType.NCHAR
JDBCType.NVARCHAR
JDBCType.LONGNVARCHAR
JDBCType.NCLOB
~~~

This is also a snippet and requires importing `java.sql.JDBCType`. These types have existed since JDBC 4 (national types API since Java 6) and **are not legacy APIs**.

Using the `JDBCType` enum is convenient when working with `SQLType`, such as certain overloads like `PreparedStatement.setObject(index, value, JDBCType.NVARCHAR)`. However, **`setObject` support for target N-types depends on the driver**. If the goal is to write national text and the driver supports the standard APIs, `setNString` and `setNCharacterStream` usually express intent more clearly.

### 3.1. Using metadata to see what the driver actually reports

Column types can be read via `ResultSetMetaData`:

~~~java
ResultSetMetaData metadata = rs.getMetaData();
for (int col = 1; col <= metadata.getColumnCount(); col++) {
    System.out.println(metadata.getColumnLabel(col)
            + ": JDBC=" + metadata.getColumnType(col)
            + ", DB=" + metadata.getColumnTypeName(col));
}
~~~

This is a **snippet** inside a program that already has a valid `ResultSet rs`; it requires importing `java.sql.ResultSetMetaData`. `getColumnType(...)` returns the JDBC type code, while `getColumnTypeName(...)` usually returns the DB type name.

When inspecting in practice, you may observe:

- The JDBC type is `NVARCHAR`, while the DB type name is `nvarchar`, `NVARCHAR2`, or another vendor name.
- A column storing very long text is reported by the JDBC driver as `LONGNVARCHAR`, `NVARCHAR`, `CLOB`, `NCLOB`, or another driver-specific mapping.
- A DB uses Unicode `VARCHAR/TEXT` without providing separate N-types.

**Do not use a single generic mapping table to force every DBMS to return the same metadata codes.** Read the driver documentation and write integration tests for the project's actual schema.

## 4. Writing short data with `PreparedStatement.setNString`

Standard signature:

~~~java
void setNString(int parameterIndex, String value) throws SQLException;
~~~

JDBC requires the driver to convert `String` to an appropriate `NCHAR`, `NVARCHAR`, or `LONGNVARCHAR` value, depending on size and limits. SQL parameters in `PreparedStatement` **are 1-based**, not 0-based.

Example in a program that has a `Connection connection`:

~~~java
String sql = "INSERT INTO multilingual_label (id, title_n) VALUES (?, ?)";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, 42L);
    statement.setNString(2, "Tiếng Việt – 日本語");
    statement.executeUpdate();
}
~~~

This is a **DB integration snippet**, not a standalone runnable program without the `multilingual_label` table, driver, schema, and DB server. Advantages of `setNString`:

1. **Parameterizes data**, avoiding direct concatenation of user input into SQL.
2. Explicitly states the intent to send national character data when supported by the driver.
3. The driver performs conversion to the database's encoding/national character set.
4. Allows the application to use familiar Java `String` instead of manually encoding bytes.

### 4.1. Can `setString` store Unicode?

Possibly **yes**, depending on DB charset, column type, and driver. It is incorrect to say that `setString` *always* loses Unicode. For example, a PostgreSQL UTF-8 database stores Unicode in `text`, `varchar`, and `char` without needing a separate family of N-types.

Conversely, on a DBMS that distinguishes between character set and national character set, using `setNString` can eliminate some ambiguity when sending parameters into a national text column.

**Practical rule:** choose the data schema first, read the driver mapping, and then use the appropriate binding API. If the driver does not support national character sets, switch to a Unicode type supported by the driver/DB (such as UTF-8 `VARCHAR/TEXT`) **by contract**, rather than blindly using try/catch and silently changing types.

### 4.2. SQL NULL and `setNString`

To send SQL NULL for a national column:

~~~java
statement.setNull(2, Types.NVARCHAR);
~~~

This is a snippet in a context with `PreparedStatement statement` and importing `java.sql.Types`. For an `NCLOB` column, the target type value is usually `Types.NCLOB`, if the driver supports it.

Note the distinction:

- `""`: empty Java string.
- `null` in Java: no `String` object.
- SQL `NULL`: marker indicating the absence of data in a column/parameter.

Some DBMSs have rules that turn an empty string into NULL for specific string types; you must test per DB. Do not assume `""` and SQL NULL behave the same across all systems.

## 5. Writing long text with `setNCharacterStream`

When text is very long, use `Reader` to avoid holding a large `String` in memory. JDBC provides the following overloads:

~~~java
statement.setNCharacterStream(index, reader);
statement.setNCharacterStream(index, reader, length);
~~~

These are signatures **used in snippets**, where `index` is a 1-based index, `reader` is `java.io.Reader`, and `length` is the number of characters as a `long`.

Example reading text from a `Reader`:

~~~java
try (Reader input = Files.newBufferedReader(path, StandardCharsets.UTF_8);
     PreparedStatement statement = connection.prepareStatement(
             "INSERT INTO documents (id, content_n) VALUES (?, ?)")) {
    statement.setLong(1, documentId);
    statement.setNCharacterStream(2, input);
    statement.executeUpdate();
}
~~~

This is a **DB integration snippet**: the variables `path`, `connection`, and `documentId` must be provided; it requires importing `java.io.Reader`, `java.nio.file.Files`, `StandardCharsets`, and `java.sql.PreparedStatement`. The `content_n` column must be configured in the DB and JDBC driver to support long national text.

**Important condition:** `Reader` remains open when `executeUpdate()` runs. The driver may consume the stream **at execute time**, and does not necessarily read all of it immediately when `setNCharacterStream(...)` is called. Closing the stream before execute can cause errors, empty data, or intermittent failures.

### 5.1. With or without the length parameter?

With the overload taking `length`:

~~~java
statement.setNCharacterStream(2, reader, expectedCharacters);
~~~

`expectedCharacters` is the number of characters required by the JDBC contract, **not the number of UTF-8 bytes**. If the length is wrong, the driver may fail, wait for more data, or apply specific rules described in the API/driver documentation.

When the source is a stream and the application does not know the exact character count, the lengthless overload is usually easier to use if the driver supports it. Do not use `Files.size(path)` (byte count) as `length` for a UTF-8 `Reader`. Do not guess the SQL character count by taking the number of code points without checking the driver/schema definition.

### 5.2. How does it differ from `setCharacterStream`?

- `setCharacterStream(...)` expresses general character data, usually converted to `LONGVARCHAR` or `CLOB` depending on the database/driver.
- `setNCharacterStream(...)` expresses **national character** data and conversion to the national character set.

For PostgreSQL UTF-8, the Unicode data type used may be `text`/`varchar` and the `setCharacterStream` API is the more portable choice. For systems with national text columns, `setNCharacterStream` accurately conveys intent.

Do not manually convert a `Reader` into an `InputStream` using an arbitrary charset and then use `setBinaryStream` to store text in a character column. Binary and character data have different contracts.

## 6. Writing `NCLOB` with `setNClob` and `Connection.createNClob`

For a SQL national large object column, JDBC provides three common approaches:

~~~java
statement.setNClob(2, nclobObject);
statement.setNClob(2, reader);
statement.setNClob(2, reader, numberOfCharacters);
~~~

This is a snippet showing the overloads available on `PreparedStatement`.

### 6.1. Using `Reader` directly

~~~java
try (Reader text = Files.newBufferedReader(path, StandardCharsets.UTF_8);
     PreparedStatement statement = connection.prepareStatement(
             "INSERT INTO articles (id, article_n) VALUES (?, ?)")) {
    statement.setLong(1, articleId);
    statement.setNClob(2, text);
    statement.executeUpdate();
}
~~~

This is a **snippet** requiring the variables mentioned above; it does not run standalone without a DB. Unlike `setNCharacterStream`, `setNClob` explicitly informs the driver that the parameter must be handled as **SQL NCLOB**. Many drivers/DBs use a separate streaming mechanism or LOB locator to manage this data.

### 6.2. Creating `NClob` from a connection

If supported by the driver:

~~~java
NClob nationalLob = connection.createNClob();
try {
    nationalLob.setString(1, text);
    try (PreparedStatement statement = connection.prepareStatement(
            "INSERT INTO articles (id, article_n) VALUES (?, ?)")) {
        statement.setLong(1, articleId);
        statement.setNClob(2, nationalLob);
        statement.executeUpdate();
    }
} finally {
    nationalLob.free();
}
~~~

This is a **DB integration snippet**: it requires `text`, `articleId`, and `connection`, plus importing `java.sql.NClob`. `setString(1, ...)` uses the **1-based LOB position**. `free()` is called in `finally` to release resources even when execution fails.

**Do not assume every JDBC driver supports `createNClob()`.** The API is allowed to throw `SQLFeatureNotSupportedException` if this data type is not supported. A DBMS that uses Unicode text without a native national large object may require choosing another storage approach.

### 6.3. Do not end the `NClob` lifecycle too early

If you create an `NClob` and bind it to a PreparedStatement, keep the object valid until the driver finishes executing. Then call `free()` in the appropriate owning scope. Some LOB resources have a transaction-scoped lifetime; do not cache an `NClob` longer than its transaction/connection and try to read it from another thread.

An `NClob` must not be treated as an immutable entity or a value object that can live indefinitely. If you need the text after closing the connection, **materialize the necessary data while the ResultSet/transaction is still valid** or stream it to another managed destination.

## 7. Reading data with ResultSet

Corresponding getters:

| API | Java result | When to use |
| --- | --- | --- |
| `getNString(indexOrLabel)` | `String` or `null` | Small national string column / small enough to materialize |
| `getNCharacterStream(indexOrLabel)` | `Reader` or `null` | Long national text that needs to be read as a stream |
| `getNClob(indexOrLabel)` | `NClob` or `null` | National large object column requiring LOB APIs |
| `getString(...)` | `String` or `null` | Regular text according to driver mapping |
| `getCharacterStream(...)` | `Reader` or `null` | General character data stream |

For ResultSet, **column indices also start at 1**. `getNString("title")` uses the column label, which is not necessarily the original column name if the SQL uses an `AS` alias.

### 7.1. Reading a national string

~~~java
String title = result.getNString("title_n");
if (title != null) {
    // Process title.
}
~~~

This is a snippet in scope with `ResultSet result`. For SQL NULL, the getter returns `null`. Do not call `title.length()` without checking for null first.

If an `NCHAR` column has padding, you may need a business policy regarding trailing spaces after reading. Do not unconditionally strip data with `trim()` just because a fixed-length type was used.

### 7.2. Reading a national character stream

~~~java
try (Reader reader = result.getNCharacterStream("content_n")) {
    if (reader != null) {
        // Read Reader buffer by buffer or transfer to a destination Writer.
    }
}
~~~

This is a snippet importing `java.io.Reader` with a valid ResultSet. When an API returns a stream, **read and close the stream before advancing the ResultSet to another row or closing the ResultSet** per the driver contract. Do not retain the Reader after the cursor/transaction has ended.

When working with large files, avoid `reader.transferTo(new StringWriter())` if the goal is saving RAM: that approach still materializes all the text in memory. Use a `BufferedWriter` or a streaming mechanism to a managed output, with appropriate size limits and I/O error handling.

### 7.3. Reading and freeing `NClob`

~~~java
NClob nclob = result.getNClob("article_n");
if (nclob != null) {
    try {
        try (Reader characters = nclob.getCharacterStream()) {
            // Transfer data as a stream.
        }
    } finally {
        nclob.free();
    }
}
~~~

This is a snippet with `ResultSet result` and importing `java.sql.NClob`, `java.io.Reader`. If you call `free()` and then use `nclob.getCharacterStream()` or `nclob.length()`, the object may throw `SQLException` because the resources have been freed. Do not call `free` before the stream has finished.

For short data and when supported by the driver, you can use `getNString(...)` to retrieve all the text directly. However, for multi-MB/GB NCLOBs, you should **not** materialize everything at once just to print the first few characters.

### 7.4. Distinguishing SQL NULL from an empty string

With `getNString` or `getNClob`, SQL NULL can return `null`. If using a getter that returns a primitive, `ResultSet.wasNull()` helps distinguish SQL NULL. With object getters, simply checking for a null object is usually sufficient.

Do not assume every DB distinguishes `""` from `NULL` in the same way. Test empty string/NULL behavior per DBMS and column; for instance, some DBMSs have different semantics for empty strings.

## 8. Java String is UTF-16; DB length is not the same as visible character count

A Unicode example:

~~~java
String name = "Caf\u00E9 \uD83D\uDE80";
System.out.println(name.length());
System.out.println(name.codePointCount(0, name.length()));
~~~

This is a Java snippet placed inside a method; output:

~~~text
7
6
~~~

The string `Café 🚀` has **6 Unicode code points** but **7 UTF-16 code units** because the rocket emoji uses a surrogate pair. User-perceived character count (grapheme clusters) is yet another concept, especially with combined emoji and combining marks.

How this relates to JDBC:

- The `NVARCHAR(n)` parameter may use the DBMS's own measurement units and limit rules.
- Some DBs measure length in bytes, code units, or characters depending on charset/collation.
- `NClob.length()` reports the number of **LOB characters according to the driver/DB**; do not assume it equals `String.length()` on every driver.
- `Reader` in Java emits UTF-16 characters; the length passed to stream overloads is a **character count per the JDBC contract**, not the UTF-8 byte count on disk.
- Unicode normalization (NFC/NFD) **does not happen automatically** just by using N-types. Two canonically equivalent strings can still differ under `String.equals` if the DB/app does not normalize under an explicit policy.

For business keys such as usernames, define a clear Unicode normalization and database collation policy; choosing `NVARCHAR` does not automatically resolve equivalence between precomposed `é` and `e + combining acute`.

## 9. Complete Java 17+ example: exercising national JDBC APIs with a test double

### 9.1. Why doesn't the example need a database?

`java.sql.PreparedStatement`, `ResultSet`, and `NClob` are **JDBC interfaces**. The JDK does not ship with a database server and driver guaranteed to exist on every learner's machine. To make the example compile and run purely with Java 17+, we use a **dynamic proxy** as a test double for those three interfaces.

The test double only implements:

- `setNString(1, title)`.
- `setNCharacterStream(2, Reader)`.
- `setNClob(3, Reader)`.
- `getNString(1)`, `getNCharacterStream(2)`, `getNClob(3)`.
- `NClob.length()`, `getCharacterStream()`, `free()`.
- `ResultSet.next()` and `close()`.

Data is stored in an **in-memory String array**, not sent to a DB. That helps verify API call patterns, resource handling order, and Unicode in the program; it **does not** verify whether a real driver/DB supports N-types or converts accurately. Section 10 presents how to verify against a real database.

### 9.2. Complete source: `NationalTextDemo.java`

~~~java
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.sql.JDBCType;
import java.sql.NClob;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.concurrent.atomic.AtomicBoolean;

public class NationalTextDemo {
    static String readAll(Reader reader) throws SQLException {
        try {
            StringWriter output = new StringWriter();
            reader.transferTo(output);
            return output.toString();
        } catch (IOException e) {
            throw new SQLException("Reader failed", e);
        }
    }

    static PreparedStatement fakeStatement(String[] values) {
        InvocationHandler handler = (proxy, method, args) -> {
            switch (method.getName()) {
                case "setNString" -> {
                    values[(Integer) args[0] - 1] = (String) args[1];
                    return null;
                }
                case "setNCharacterStream", "setNClob" -> {
                    values[(Integer) args[0] - 1] = readAll((Reader) args[1]);
                    return null;
                }
                case "close" -> {
                    return null;
                }
                default -> throw new SQLFeatureNotSupportedException(
                        "Mock does not implement " + method.getName());
            }
        };
        return (PreparedStatement) Proxy.newProxyInstance(
                PreparedStatement.class.getClassLoader(),
                new Class<?>[] {PreparedStatement.class}, handler);
    }

    static NClob fakeNClob(String text) {
        AtomicBoolean freed = new AtomicBoolean();
        InvocationHandler handler = (proxy, method, args) -> {
            if ("free".equals(method.getName())) {
                freed.set(true);
                return null;
            }
            if (freed.get()) {
                throw new SQLException("NClob was freed");
            }
            return switch (method.getName()) {
                case "length" -> (long) text.length();
                case "getCharacterStream" -> new StringReader(text);
                default -> throw new SQLFeatureNotSupportedException(
                        "Mock does not implement " + method.getName());
            };
        };
        return (NClob) Proxy.newProxyInstance(
                NClob.class.getClassLoader(),
                new Class<?>[] {NClob.class}, handler);
    }

    static ResultSet fakeResultSet(String[] values) {
        AtomicBoolean advanced = new AtomicBoolean();
        InvocationHandler handler = (proxy, method, args) -> {
            return switch (method.getName()) {
                case "next" -> !advanced.getAndSet(true);
                case "getNString" -> values[(Integer) args[0] - 1];
                case "getNCharacterStream" ->
                        new StringReader(values[(Integer) args[0] - 1]);
                case "getNClob" -> fakeNClob(values[(Integer) args[0] - 1]);
                case "close" -> null;
                default -> throw new SQLFeatureNotSupportedException(
                        "Mock does not implement " + method.getName());
            };
        };
        return (ResultSet) Proxy.newProxyInstance(
                ResultSet.class.getClassLoader(),
                new Class<?>[] {ResultSet.class}, handler);
    }

    public static void main(String[] args) throws Exception {
        String title = "Caf\u00E9 \uD83D\uDE80";
        String longText = "D\u00F2ng 1: Ti\u1EBFng Vi\u1EC7t";
        String article = "N\u1ED9i dung \u4E2D\u6587 \uD83D\uDE80";
        String[] stored = new String[3];

        System.out.println("JDBC types: " + JDBCType.NCHAR + ","
                + JDBCType.NVARCHAR + "," + JDBCType.LONGNVARCHAR
                + "," + JDBCType.NCLOB);

        try (PreparedStatement statement = fakeStatement(stored);
             Reader longReader = new StringReader(longText);
             Reader nclobReader = new StringReader(article)) {
            statement.setNString(1, title);
            statement.setNCharacterStream(2, longReader);
            statement.setNClob(3, nclobReader);
        }

        try (ResultSet result = fakeResultSet(stored)) {
            if (!result.next()) {
                throw new AssertionError("Missing simulated row");
            }
            System.out.println("NString round-trip: "
                    + title.equals(result.getNString(1)));

            try (Reader reader = result.getNCharacterStream(2)) {
                System.out.println("NCharacterStream round-trip: "
                        + longText.equals(readAll(reader)));
            }

            NClob nclob = result.getNClob(3);
            try {
                try (Reader reader = nclob.getCharacterStream()) {
                    System.out.println("NClob round-trip: "
                            + article.equals(readAll(reader)));
                }
                System.out.println("NClob length equals UTF-16 units: "
                        + (nclob.length() == article.length()));
            } finally {
                nclob.free();
            }
            try {
                nclob.length();
                throw new AssertionError("Freed NClob still usable");
            } catch (SQLException expected) {
                System.out.println("Freed NClob rejected: true");
            }
        }
        System.out.println("Title UTF-16 units: " + title.length());
        System.out.println("Title code points: "
                + title.codePointCount(0, title.length()));
    }
}
~~~

**Explanation of key code:**

1. `JDBCType.NCHAR`, `NVARCHAR`, `LONGNVARCHAR`, and `NCLOB` use standard JDBC enums, not custom-defined SQL types.
2. `fakeStatement` uses `Proxy` to record `setNString`/`setNCharacterStream`/`setNClob` calls into an array. **This is not a driver**; the implementation opens no sockets and executes no SQL.
3. `Reader.transferTo(StringWriter)` in the test double **materializes the entire stream** into RAM so it can be compared. Production drivers may stream/chunk differently; this demo must not be used to measure memory consumption of database LOBs.
4. `fakeResultSet` returns the same values through the national getters, allowing content comparison after an **in-memory** "round trip".
5. `fakeNClob` only implements the methods used in the lesson, simulating `free()` and throwing an exception if accessed after being freed. Do not put this test double class into production.
6. `NClob.length() == article.length()` is **a result of this test double**. Do not generalize it as a rule for LOB length across every DBMS.
7. The `\uXXXX` literals allow the source to be saved as ASCII while still compiling into proper Unicode text.
8. `try-with-resources` closes `PreparedStatement`, `ResultSet`, and `Reader`, while `NClob.free()` is called in `finally`.
9. The proxy throws `SQLFeatureNotSupportedException` for unsimulated methods to avoid pretending to have other JDBC capabilities.

### 9.3. Compiling/running on Java 17+

Save the exact file `NationalTextDemo.java` and run from the directory containing the file:

~~~sh
javac --release 17 NationalTextDemo.java
java NationalTextDemo
~~~

**Exact stdout** (tested on JDK 24 with `javac --release 17`):

~~~text
JDBC types: NCHAR,NVARCHAR,LONGNVARCHAR,NCLOB
NString round-trip: true
NCharacterStream round-trip: true
NClob round-trip: true
NClob length equals UTF-16 units: true
Freed NClob rejected: true
Title UTF-16 units: 7
Title code points: 6
~~~

This demo **does not require a driver JAR or database server**. Therefore, it can run in a pure Java SE environment. To confirm conversion, storage, and support on a real DB, a separate integration test is required.

## 10. Using national text types in modern DBMSs

### 10.1. SQL Server: `nchar`, `nvarchar`, `nvarchar(max)`

For SQL Server, an illustrative modern schema:

~~~sql
CREATE TABLE dbo.multilingual_documents (
    id BIGINT PRIMARY KEY,
    short_code NCHAR(8),
    title NVARCHAR(200),
    content NVARCHAR(MAX)
);
~~~

This is **illustrative SQL Server DDL**, not portable SQL for every DB. The Microsoft JDBC Driver supports national character methods such as `setNString`, `setNCharacterStream`, `getNString`, `getNCharacterStream`, and certain `NClob` operations depending on mapping/driver version. `nvarchar(max)` is suitable for long Unicode text; do not write new schemas using `ntext` because SQL Server **deprecated `ntext` long ago**.

**Important:** SQL Server does not have a native `NCLOB` syntax identical to Oracle. The driver may map long Unicode values or the JDBC LOB interface to a vendor-specific data type. `NClob` in Java does not guarantee you have created a SQL Server column named `NCLOB`.

In SQL Server, `nchar(n)`/`nvarchar(n)` limits relate to UTF-16 byte-pairs; supplementary characters can take two pairs. Do not use `String.codePointCount` as a direct measure of the allowed `n`. Check SQL Server documentation on `nvarchar(n)`, collation, and supplementary characters.

### 10.2. Oracle: national columns and `NCLOB`

Oracle has types such as `NCHAR`, `NVARCHAR2`, and `NCLOB`. Illustrative schema:

~~~sql
CREATE TABLE multilingual_documents (
    id NUMBER(19) PRIMARY KEY,
    short_code NCHAR(8),
    title NVARCHAR2(200),
    content NCLOB
);
~~~

This is **Oracle DDL**, not statements executed in the test environment. In JDBC, you still use the standard national character interfaces/constants, while detailed mapping depends on the Oracle JDBC driver version, national character set configuration, and database.

JDBC's `LONGNVARCHAR` **does not mean you must create an Oracle column named `LONGNVARCHAR`**. For very long text, consider NCLOB when the DB and driver support it; do not use the legacy SQL `LONG` type as a default choice for new schemas.

### 10.3. PostgreSQL: Unicode via `text` and `varchar`

PostgreSQL has `character(n)`, `character varying(n)`, and `text` types. In a database configured with UTF-8, they can store Unicode **without needing a separate family of SQL N-types**.

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE multilingual_documents (
    id BIGINT PRIMARY KEY,
    short_code CHAR(8),
    title VARCHAR(200),
    content TEXT
);
~~~

With the PostgreSQL JDBC driver, applications typically use `setString`/`getString` and `setCharacterStream`/`getCharacterStream` per supported mappings. **Do not assume `setNClob` or `createNClob` works just because the JDK has this interface.** Check the PostgreSQL JDBC driver version and run actual tests. If the driver throws `SQLFeatureNotSupportedException`, that is a signal to use the contract supported by the driver instead of forcing a nonexistent N-type.

### 10.4. Decision table by vendor

| Need | SQL Server | Oracle | PostgreSQL |
| --- | --- | --- | --- |
| Short Unicode string | `nvarchar(n)` | `NVARCHAR2(n)` | `varchar(n)` on UTF-8 DB |
| National fixed text | `nchar(n)` | `NCHAR(n)` | `char(n)`, Unicode per DB encoding |
| Very long Unicode text | `nvarchar(max)` | `NCLOB` when appropriate | `text` |
| JDBC binding | `setNString` if supported by driver | `setNString`/`setNClob` per column | Usually `setString`/`setCharacterStream` |
| Large object resource | Check driver mapping | `NClob`/LOB resource | Specific JDBC mapping for `text`/LOB |

This table is a **guideline** and does not replace the mapping documentation of the exact driver/version/schema your application uses. Support for N-types and LOB streaming can vary significantly between drivers.

## 11. Real JDBC integration example: parameterized insert and streaming read

The following example is **a method** that can be placed in a repository/service that already owns a `Connection` from a pool or `DataSource`. It requires a **`multilingual_documents(id, short_code, title, content)`** table matching the real DB/schema and a driver supporting national APIs.

~~~java
static void insertNationalText(
        Connection connection,
        long id,
        String code,
        String title,
        Reader content) throws SQLException {

    String sql = """
            INSERT INTO multilingual_documents
                    (id, short_code, title, content)
            VALUES (?, ?, ?, ?)
            """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);
        statement.setNString(2, code);
        statement.setNString(3, title);
        statement.setNClob(4, content);
        statement.executeUpdate();
    }
}
~~~

This is a **complete method snippet inside a class**, not a program with `main`; it requires importing `java.sql.Connection`, `PreparedStatement`, `SQLException`, and `java.io.Reader`. The caller is responsible for **keeping `content` open across `executeUpdate()`**, owning the transaction, and closing the `Connection` per pool lifecycle.

**Do not use this method blindly across every vendor.** For SQL Server `nvarchar(max)`, national LOB mapping must be verified with the driver; for PostgreSQL `text`, the appropriate API is usually `setCharacterStream`. If a driver rejects `setNClob`, use a mapping implementation designed for that driver rather than catching and silently ignoring the error.

Reading a row with `NClob`:

~~~java
static void consumeNationalText(
        Connection connection, long id, Writer destination)
        throws SQLException, IOException {

    String sql = """
            SELECT content
            FROM multilingual_documents
            WHERE id = ?
            """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);
        try (ResultSet rs = statement.executeQuery()) {
            if (!rs.next()) {
                return;
            }

            NClob lob = rs.getNClob(1);
            if (lob == null) {
                return;
            }
            try {
                try (Reader source = lob.getCharacterStream()) {
                    source.transferTo(destination);
                }
            } finally {
                lob.free();
            }
        }
    }
}
~~~

This is also a **method for integration with a real driver**, and will not run without a DB. It requires importing `java.io.Writer`, `Reader`, `IOException`, `java.sql.NClob`, and the JDBC classes. The caller owns `destination`, so the method **does not close the Writer**. For target DBs that do not support `getNClob`, use a string/stream API according to the driver's mapping.

**Resources and transaction:** `Reader` from the LOB, `NClob`, and `ResultSet` are used while still valid and then closed/freed in order. If the stream is very large, data flows to `destination` as a stream without necessarily materializing into a `String`.

## 12. Null, padding, length limits, and transcoding

### 12.1. SQL NULL differs from Java null and empty string

Distinguish:

- `statement.setNString(index, "")`: attempts to write an empty string (subject to DB semantics).
- `statement.setNull(index, Types.NVARCHAR)`: attempts to write a SQL NULL national string.
- `statement.setNull(index, Types.NCLOB)`: attempts to write a SQL NULL national LOB.
- `result.getNString(index) == null`: SQL NULL according to mapping and getter.
- `result.getNClob(index) == null`: SQL NULL LOB column.

Some DBs turn an empty string into SQL NULL for certain column types. Therefore, do not assume an empty string always stays distinct from NULL after a database round trip without testing the specific DB.

### 12.2. NCHAR padding

Because `NCHAR` is fixed-length, a DBMS may append trailing spaces on the right. When using fixed-length codes, note:

- Java's `equals` may consider `"AB"` different from `"AB      "`.
- Comparisons inside the DB may apply separate padding/collation rules, yielding different results from Java.
- Do not strip all whitespace automatically and assume two business values are definitely equivalent.
- If identifiers/labels inherently have variable length, choosing `NVARCHAR` instead of `NCHAR` may be easier.

### 12.3. Transcoding and data loss errors

N-types signal national-character conversion intent, but accurate storage depends on:

- Database charset/national character set.
- Driver and session/connection configuration.
- Scripts/code points supported by the database.
- Physical type, collation, and column limits.
- How parameters are bound and results are read.

The driver may throw `SQLException` or `SQLFeatureNotSupportedException` when national conversion is unsupported or cannot be performed safely. **Do not turn all conversion errors into replacing unrepresentable characters with `?`** without product approval.

### 12.4. Normalization and collation are separate concerns

`NCHAR` and `NVARCHAR` do not normalize to NFC by default, do not automatically perform accent-insensitive matching, and do not determine all case-folding semantics. Two Java strings:

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";
~~~

are canonically equivalent but have different code-unit representations. Database collation may treat them as equal or distinct depending on configuration; if the application needs a stable normalized key, choose a dedicated normalization policy and test alongside DB collation.

## 13. Performance: when to materialize, when to stream?

| Data | Usually suitable approach | Risk if chosen poorly |
| --- | --- | --- |
| Short name/label | `setNString` / `getNString` | Very low, though check column limits |
| Moderately long description | `setNString` or stream depending on driver | Unnecessary materialization |
| Very large content | `setNCharacterStream` / `getNCharacterStream` | Loading entire text into heap |
| National large object | `setNClob` / `getNClob` / stream | Forgetting `free()`, keeping locator past transaction |
| Unicode text on DB without N-types | `setString` / `getString` or `setCharacterStream` | Attempting to call unsupported APIs |

Streaming can reduce memory allocation **on the application side**, but does not guarantee the driver does not buffer internally or the database does not perform extra processing. For large data, benchmark on the real driver/DB/version with multi-MB tests and production-like network conditions.

Some practices:

1. Use a reasonably buffered `Reader` from `Files.newBufferedReader(...)`.
2. Ensure the stream remains open until the associated `executeUpdate/executeQuery` completes.
3. Close streams, statements, and result sets in `try-with-resources`; call `NClob.free()` when no longer needed.
4. Do not keep a LOB locator beyond the transaction and connection lifecycle.
5. If copying results to a file, `Reader.transferTo(Writer)` or a buffer loop can avoid a huge `StringWriter`.
6. Do not use `getNString` to load an entire multi-GB NCLOB just to inspect the first few characters.
7. Tune fetch size/LOB prefetch per driver documentation if this is a measured hot path.

### 13.1. Avoid reading a stream multiple times

Not every JDBC `Reader` can be reset/replayed. If content needs to be used multiple times:

- Design a replayable source (file, stream factory) or keep a deliberate copy.
- Do not assume `markSupported() == true`.
- Do not close the stream after binding and then execute.
- If a statement is retried after a network error, create a **new Reader** unless the driver/source guarantees proper rewind.

Especially for large write tasks, retrying a transaction can cause duplicate writes; you need an idempotency key and a clear recovery policy, not just "re-running the stream".

## 14. Verifying driver capabilities, schema, and real data

Before relying on national APIs in production:

1. Verify the driver version supports JDK 17+ and the DB server in use.
2. Create a test table with national types **using the DBMS's DDL** (do not use `LONGNVARCHAR` as a column type name if the DB does not support it).
3. Run inserts with `setNString` and read back with `getNString`.
4. Test streaming with `setNCharacterStream` and `getNCharacterStream` on large data.
5. If the DB has national LOBs, test `createNClob/setNClob/getNClob/free`.
6. Test SQL NULL and empty strings.
7. Test NCHAR padding, length limits, and strings with supplementary characters.
8. Test emoji, accented Vietnamese, Japanese/Han characters, and combining marks.
9. Verify SQL injection is prevented via parameter binding, not building SQL from input.
10. Test transactions/rollbacks, cursor/LOB lifetimes, and cleanup when `SQLException` occurs.
11. Inspect `ResultSetMetaData.getColumnType/getColumnTypeName` to verify mapping.
12. Benchmark memory/latency with long text and verify whether the driver streams or buffers.

### 14.1. Suggested Unicode test data

| Data | Goal |
| --- | --- |
| `"Tiếng Việt"` | Vietnamese diacritics, encoding/normalization |
| `"日本語"` | Non-Latin script |
| `"🚀"` | Supplementary code point / surrogate pair |
| `"e\u0301"` | Combining mark differing from composed form |
| `""` | Empty string |
| SQL NULL | Absence of value |
| String with trailing spaces | NCHAR padding vs real data |
| Multi-MB large text | Streaming, timeouts, memory |

For comparison/key data, choose an explicit canonical equivalence policy; do not merely assert `String.length()` without checking code points.

### 14.2. Handling `SQLFeatureNotSupportedException`

National APIs may throw this exception if unsupported by the driver. For example:

~~~java
try {
    statement.setNClob(2, reader);
} catch (SQLFeatureNotSupportedException unsupported) {
    // Driver does not support this operation:
    // choose a mapping supported in the architecture, do not retry blindly.
}
~~~

This is a **snippet** requiring `import java.sql.SQLFeatureNotSupportedException` and initialized variables. Do not treat this as a signal that you can safely "retry with `setString`" for any schema; if the column is a national LOB, an improper fallback can break conversion or cause silent errors.

Decide on the mapping based on **tested driver/schema capabilities** rather than ad hoc per-request fallbacks.

## 15. Notes on `ResultSet.updateNString/updateNClob`

JDBC also provides updater methods:

~~~java
result.updateNString("title_n", "New title");
result.updateNClob("article_n", reader);
// If ResultSet is updatable and driver supports it:
result.updateRow();
~~~

This is a snippet **only for updatable ResultSets**, with a driver supporting the corresponding methods. A default `ResultSet` is usually `CONCUR_READ_ONLY`; calling an updater on a read-only result set may throw `SQLException`. `updateNString`/`updateNClob` does not mean every ResultSet from a SELECT can be updated.

In modern application code, semantics are usually clearer when using `UPDATE ... SET ... WHERE ...` with `PreparedStatement` and parameter binding. Using an updatable ResultSet is only justified when the application intentionally uses that contract and has tested it with the driver.

## 16. Distinguishing `NClob` from `Blob`, `Clob`, byte streams, and SQLXML

| Interface | Data type | Used for |
| --- | --- | --- |
| `Blob` | Large binary | Images, binary files, payloads not interpreted by charset |
| `Clob` | Large character text of SQL character set | Text/character LOB |
| `NClob` | Large character text of **national character set** | National text LOB |
| `SQLXML` | SQL XML value | XML content with specialized XML APIs |
| `Reader` | Java character stream | Text data, not necessarily a LOB |
| `InputStream` | Java byte stream | Binary data or byte stream with application-managed charset |

**`NClob` is not a binary file.** Do not use `getBinaryStream` just because the data is many MB. `Reader` lets the driver decode and return Java characters; `InputStream` requires a separate encoding contract if you use it to hold text.

If the column is native `JSON` or `XML`, choose the corresponding API/driver mapping instead of dumping everything into NCLOB by default. For multilingual JSON data, some DBs have native JSON supporting Unicode; the optimal storage choice may differ from a national LOB.

## 17. SQL injection and data safety

Using `PreparedStatement` with placeholders and `setNString`/**`setNClob`** passes **values**, avoiding concatenating user data directly into SQL statements.

Do not write:

~~~java
String sql = "INSERT INTO users(name_n) VALUES (N'" + userInput + "')";
~~~

This is an **anti-pattern**, lacking escaping and relying on DBMS-specific national string literal syntax `N'...'`. It carries risks of SQL injection and improper escaping. Do not rely on the `N` prefix in a literal as a form of "automatic safety".

Instead:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO users(name_n) VALUES (?)")) {
    ps.setNString(1, userInput);
    ps.executeUpdate();
}
~~~

This is a DB integration snippet with `Connection connection`, `userInput`, and an existing table. If the DB/driver does not support national binding, choose a verified standard column type/binding; **do not** revert to SQL string concatenation.

### 17.1. Do not log sensitive data or entire LOBs

An `NClob` may contain internal documents, personal data, or controlled content. Avoid printing the full `getNString`/`getNClob` to logs; use IDs, sizes, approved checksums, or metadata for diagnostics. When logging driver errors, note that some exception messages may contain SQL/parameter data.

Do not keep LOB locators in a global cache or pass them through API response serialization. You should usually convert data into a defined application-level structure, or stream it in the response while the transaction/resource is still valid.

## 18. Common mistakes and fixes

| Mistake | Consequence | Proper approach |
| --- | --- | --- |
| Thinking Java has an `NString` class | Misunderstanding JDBC mapping | Use `String` and `setNString/getNString` |
| Thinking all DBs must have `LONGNVARCHAR` DDL | SQL syntax failure | Treat the JDBC type as a logical type, map per DB |
| Using SQL Server `ntext` for new schemas | Relying on a **deprecated** type | Use `nvarchar(max)` |
| Thinking Unicode can only be stored in N-types | Choosing unnecessary schemas | Check charset/mapping: PostgreSQL UTF-8 `text` |
| Calling `setNClob` on an unsupported driver | `SQLFeatureNotSupportedException` | Use a driver/schema with matching capabilities |
| Closing Reader before `executeUpdate` | Stream may not have been read by driver | Keep Reader open until execute finishes |
| Passing byte length to character overload | Wrong length / conversion error | Distinguish bytes, UTF-16 units, and JDBC chars |
| `getNString` for huge NCLOB | High RAM/GC spike | `getNClob/getNCharacterStream` and stream |
| Forgetting `NClob.free()` | LOB resource persists, potential leak | Release in `try/finally` |
| Calling `NClob.getCharacterStream()` after `free()` | `SQLException` | Read first, free after |
| Holding `NClob` past transaction | Locator/resource becomes invalid | Consume within transaction scope |
| Assuming `NVARCHAR(n)` always allows n Unicode code points | Wrong truncation/limits | Check DB/driver length semantics |
| Using `String.length()` as glyph count | Wrong for emoji/combining marks | Choose code units/code points/graphemes |
| Automatically `trim`ming every `NCHAR` on read | Loses meaningful whitespace | Have a business policy for padding |
| Thinking `NVARCHAR` auto-normalizes to NFC | Wrong unique keys/comparisons | Separate normalization and collation |
| Using `updateNClob` with read-only ResultSet | `SQLException` | PreparedStatement UPDATE or updatable ResultSet |
| Using legacy `setUnicodeStream` | **Deprecated** API | Appropriate `setCharacterStream`/national APIs |
| Building SQL by concatenating Unicode input | SQL injection / encoding errors | Parameterized `PreparedStatement` |
| Using a mock and claiming real DB was tested | Wrong conclusions about driver | Integration test with schema/DB/driver |

## 19. Self-check questions

**Question 1.** How does `NCHAR` differ from `NVARCHAR`?

**Answer:** `NCHAR` is fixed-length national character and may pad; `NVARCHAR` is variable-length. Details of length and comparison/padding depend on the DBMS.

**Question 2.** Must `LONGNVARCHAR` be the SQL type name in every database?

**Answer:** No. It is a logical JDBC type. A DBMS may use `nvarchar(max)`, `NCLOB`, or another storage mechanism depending on schema/driver.

**Question 3.** Which Java class is used to write short national Unicode text?

**Answer:** Still `String`, typically bound via `PreparedStatement.setNString(...)`; there is no separate standard `NString` class.

**Question 4.** When sending a large `Reader` with `setNClob(index, reader)`, can you close the Reader right after set but before execute?

**Answer:** You should not. The driver may consume the stream during `executeUpdate()`. Keep the Reader open across execute and close it when finished.

**Question 5.** What is the result when `ResultSet.getNClob(...)` returns SQL NULL?

**Answer:** `null`. For a non-null LOB, read within its valid lifetime and then call `free()` to release resources.

**Question 6.** Can `NClob.getCharacterStream()` be called after `free()`?

**Answer:** No. A freed object may throw `SQLException` per the contract.

**Question 7.** Why must `NClob.length()` not be assumed to always equal `String.length()` across every DB?

**Answer:** JDBC and DBMSs have SQL character/LOB length concepts; Java `String.length()` counts UTF-16 code units. A test double may match, but real length semantics must be checked per driver/DB.

**Question 8.** Does PostgreSQL UTF-8 strictly require `NVARCHAR`/`NCLOB` to store Vietnamese?

**Answer:** No. `varchar` and `text` in a UTF-8 database store Unicode. Choose JDBC APIs according to the driver/schema.

**Question 9.** When reading `NCHAR` and encountering trailing spaces, should you unconditionally `trim()`?

**Answer:** No. You need to distinguish fixed-length column padding from valid data whitespace and follow business policy.

**Question 10.** Does `setNString` automatically protect against SQL injection if the source code still concatenates values into the SQL string?

**Answer:** `setNString` only protects when using **`PreparedStatement` parameter binding**. If you concatenate input to build SQL literals, injection can still occur.

**Question 11.** Are `setNClob/getNClob` guaranteed to be supported by every driver?

**Answer:** No. JDBC defines the standard API, but a driver/DB may not support national LOBs and may throw `SQLFeatureNotSupportedException`. Integration testing is required.

**Question 12.** Why doesn't the `NationalTextDemo` program running without a database prove that the production system's driver works?

**Answer:** It uses dynamic proxies in RAM to check API calls and resource lifecycle, **with no real DB session/round-trip/conversion**. You must test with the corresponding driver and database.

**Summary:** `NCHAR`, `NVARCHAR`, `LONGNVARCHAR`, and `NCLOB` are **national character types in JDBC**. Use `String` and `setNString/getNString` for short text; `Reader` and `setNCharacterStream/getNCharacterStream` for long text; `NClob` and `setNClob/getNClob/free` for national LOBs when supported by the DB/driver. Distinguish logical SQL types from vendor-specific DDL, avoid deprecated types like SQL Server `ntext`, manage stream/LOB lifecycles properly, and test Unicode against a real database before deploying to production.

### Official, current references

- [Oracle Java SE 26 — `Types`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Types.html): `NCHAR`, `NVARCHAR`, `LONGNVARCHAR`, `NCLOB`.
- [Oracle Java SE 26 — `JDBCType`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/JDBCType.html): `SQLType` enum constants.
- [Oracle Java SE 26 — `PreparedStatement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setNString`, `setNCharacterStream`, `setNClob`.
- [Oracle Java SE 26 — `ResultSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getNString`, `getNClob`, `getNCharacterStream`.
- [Oracle Java SE 26 — `Connection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `createNClob`.
- [Oracle Java SE 26 — `NClob`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/NClob.html): national LOB, lifecycle, and `free`.
- [Microsoft Learn — National Character Set Support in JDBC Driver for SQL Server](https://learn.microsoft.com/en-us/sql/connect/jdbc/national-character-set-support): national JDBC getters/setters/updaters.
- [Microsoft Learn — Understanding Data Type Differences](https://learn.microsoft.com/en-us/sql/connect/jdbc/understanding-data-type-differences): `nchar`, `nvarchar`, and avoiding deprecated `ntext`.
- [PostgreSQL Documentation — Character Types](https://www.postgresql.org/docs/current/datatype-character.html): Unicode text in `character varying` and `text`.
