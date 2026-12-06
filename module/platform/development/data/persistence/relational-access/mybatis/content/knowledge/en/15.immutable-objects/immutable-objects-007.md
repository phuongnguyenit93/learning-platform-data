# Preserving Value Object Invariants When Receiving Data from the Database

## 1. Reading Data Successfully Does Not Mean Having a Valid Object

Suppose the system requires product codes to consist of uppercase letters, digits, and hyphens, with a length of 3 to 20 characters. The database stores the code as `VARCHAR`, while Java uses `String`. Both technical types can hold `"abc"`, an empty string, or a string exceeding the length allowed by the domain.

If a Mapper reads the column directly as `String`, the JDBC conversion can succeed while the data still violates application rules. A value object such as `ProductCode` expresses those rules in the Java type:

```text
SQL column value
    → technical type conversion
    → validate ProductCode rules
    → create valid object
    → keep value unchanged after creation
```

In this lesson, two properties must be maintained simultaneously:

- **Class invariant:** every instantiated `ProductCode` conforms to the chosen format.
- **State immutability:** the code cannot be modified after the object has been validly created.

MyBatis supports column mapping and type conversion, yet the Java class must still define its contract. Constructor mapping and `TypeHandler` must go through that contract when bringing data from the database into the application.

## 2. What Is a Value Object Responsible For?

A value object represents a meaningful value in the problem domain. Two instances are compared by value rather than by a separate entity identity.

Examples:

- `ProductCode` represents a valid product code.
- `Money` represents an amount together with a currency unit.
- `DateRange` represents a date interval with valid start-to-end ordering.

For `ProductCode`, the example's rules are defined as follows:

| Rule | Meaning |
| --- | --- |
| Does not accept `null` | An existing code value must have content |
| 3 to 20 characters long | Length boundary set by the example's domain |
| First character is an uppercase letter or digit | Does not start with a hyphen |
| Subsequent characters are `A-Z`, `0-9`, `-` | Enforces a controlled canonical representation |
| Immutable after creation | Codes used in comparisons or as collection keys remain stable |

These are illustrative rules, not a universal standard for all product systems. If a real system allows lowercase letters or other characters, redesign the contract to match the domain.

## 3. Placing Rules on the Object Creation Path

The example uses Java 17 and a record:

```java
package example.mybatis.domain;

import java.util.Objects;
import java.util.regex.Pattern;

public record ProductCode(String value) {
    private static final Pattern FORMAT =
        Pattern.compile("[A-Z0-9][A-Z0-9-]{2,19}");

    public ProductCode {
        Objects.requireNonNull(value, "product code is required");

        if (!FORMAT.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "product code must contain 3..20 canonical characters");
        }
    }
}
```

`ProductCode` has no setters. Its component value is `String`, an immutable type. The record's canonical constructor includes validation so no ordinary public creation path can bypass those rules.

```java
ProductCode first = new ProductCode("BOOK-JAVA-01");
ProductCode second = new ProductCode("BOOK-JAVA-01");

System.out.println(first.equals(second)); // true
System.out.println(first.value());        // BOOK-JAVA-01
```

The following cases are rejected:

```java
new ProductCode(null);
new ProductCode("");
new ProductCode("ab");
new ProductCode("book-java-01");
new ProductCode(" BOOK-JAVA-01 ");
```

The example deliberately rejects non-canonical data. It does not automatically trim whitespace or uppercase characters while reading from the database.

### Why Not Auto-Fix Strings When Reading?

Normalization can be a valid domain decision, but it must be explicitly chosen. If the database already contains both `"abc"` and `"ABC"`, silently turning both into `"ABC"` on read can cause two distinct values to collapse into one inside the application.

A safe policy for this example is to normalize on a controlled input path, store the canonical form in the database, and reject stored data that violates the contract. If historical data needs conversion, perform it through a dedicated data-migration process with conflict checks.

## 4. Connecting a Column to a Value Object with `TypeHandler`

`VARCHAR` is the storage format, whereas `ProductCode` is the application type. A `TypeHandler` bridges a single column value:

```java
package example.mybatis.persistence;

import example.mybatis.domain.ProductCode;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductCodeTypeHandler
        extends BaseTypeHandler<ProductCode> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            ProductCode parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.value());
    }

    @Override
    public ProductCode getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return createValue(resultSet.getString(columnName));
    }

    @Override
    public ProductCode getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return createValue(resultSet.getString(columnIndex));
    }

    @Override
    public ProductCode getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return createValue(statement.getString(columnIndex));
    }

    private static ProductCode createValue(String raw)
            throws SQLException {
        if (raw == null) {
            return null;
        }

        try {
            return new ProductCode(raw);
        } catch (IllegalArgumentException exception) {
            throw new SQLException(
                "Database returned an invalid product code", exception);
        }
    }
}
```

The decisive point lies in `new ProductCode(raw)`: data read from the database passes through the exact same constructor validating the contract as data created by the application itself.

The handler does not assign directly to internal fields, does not instantiate an empty `ProductCode` and populate it gradually, and does not turn an invalid string into a default code. The exception preserves the root cause for diagnostics; the message in the example avoids copying raw column data into logs.

The handler above is not globally registered yet. The next section specifies it explicitly in the mapping where it is used to make its scope clear.

## 5. Mapping a Read Model Through a Constructor

Suppose we have the table:

```sql
CREATE TABLE product (
    id           BIGINT       PRIMARY KEY,
    product_code VARCHAR(20)  NOT NULL,
    title        VARCHAR(200) NOT NULL
);
```

The read model holds `ProductCode` instead of a raw string:

```java
package example.mybatis.readmodel;

import example.mybatis.domain.ProductCode;
import java.util.Objects;

public record ProductCard(Long id, ProductCode code, String title) {
    public ProductCard {
        Objects.requireNonNull(id, "id is required");
        Objects.requireNonNull(code, "code is required");
        Objects.requireNonNull(title, "title is required");

        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        if (title.isBlank()) {
            throw new IllegalArgumentException("title is required");
        }
    }
}
```

XML Mapper:

```xml
<resultMap id="productCardMap"
           type="example.mybatis.readmodel.ProductCard"
           autoMapping="false">
    <constructor>
        <idArg column="product_id"
               javaType="java.lang.Long"/>
        <arg column="product_code"
             javaType="example.mybatis.domain.ProductCode"
             typeHandler="example.mybatis.persistence.ProductCodeTypeHandler"/>
        <arg column="product_title"
             javaType="java.lang.String"/>
    </constructor>
</resultMap>

<select id="findCardById" resultMap="productCardMap">
    SELECT id AS product_id,
           product_code,
           title AS product_title
    FROM product
    WHERE id = #{id}
</select>
```

A corresponding Mapper method:

```java
ProductCard findCardById(@Param("id") Long id);
```

This method sits in a Mapper interface matching the XML namespace and importing `org.apache.ibatis.annotations.Param`.

The result construction flow is:

```text
product_code = "BOOK-JAVA-01"
    → ProductCodeTypeHandler
    → new ProductCode("BOOK-JAVA-01")
    → valid ProductCode
    → constructor ProductCard(id, code, title)
    → valid ProductCard
```

There are two distinct validation layers. `ProductCode` enforces the rules of the code itself. `ProductCard` ensures the code is required in this read model, along with the requirements on `id` and `title`.

Using an explicit constructor also makes clear how MyBatis creates the object. Removing setters without controlling how mapping occurs is not proof that every value has gone through the desired domain constructor.

## 6. Distinguishing SQL `NULL`, Invalid Data, and Missing Rows

Three cases must be handled separately:

| Case | Interpretation in the example |
| --- | --- |
| No product row found | Method returning a single object can return `null`; no `ProductCard` is created |
| Row exists but `product_code` is SQL `NULL` | Handler returns `null`; `ProductCard` constructor rejects because code is required |
| Row exists with code `"book-01"` | Handler calls `ProductCode` constructor; data is rejected for violating the contract |

`ProductCodeTypeHandler` receives `null` from `getString` when the SQL column is `NULL` and returns `null` to the mapping layer. It does not create a value object wrapping `null`. The enclosing model decides whether that field is required.

A `LEFT JOIN` can produce `NULL` even if the base table's column is declared `NOT NULL`. Therefore, the read model contract must fit the actual SQL result. If the relationship is optional, a model allowing absence or appropriate child object mapping may be needed.

Do not use `COALESCE(product_code, 'UNKNOWN')` just to get past the constructor if `'UNKNOWN'` is not an accepted domain meaning. A substitute default can mask missing data and cause the application to treat inferred information as real data.

## 7. Multi-Column Rules Must Be Checked Together

A `TypeHandler` for `ProductCode` fits a single column value. For value objects like `Money(amount, currency)` or `DateRange(start, end)`, validity depends on multiple values.

Example:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start is required");
        Objects.requireNonNull(end, "end is required");

        if (end.isBefore(start)) {
            throw new IllegalArgumentException(
                "end must not be before start");
        }
    }
}
```

Two individual `TypeHandler<LocalDate>` instances only convert each date. They do not automatically verify `end >= start`. A `DateRange` construction step is needed that receives both values and applies the combined rule.

Depending on the model, that step can live in the constructor of an object mapped by `resultMap`, or in a step converting a projection into a domain object. Do not force an entire result row into a handler meant for a single column if the storage layout does not fit.

## 8. Protecting Mutable Data After Creation

A class without setters can still be indirectly mutated if it holds references to arrays, collections, or mutable child objects.

### 8.1. Arrays Need Copies in Both Directions

Example of a value object representing binary content:

```java
import java.util.Arrays;
import java.util.Objects;

public final class BinaryValue {
    private final byte[] bytes;

    public BinaryValue(byte[] bytes) {
        Objects.requireNonNull(bytes, "bytes are required");
        this.bytes = bytes.clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof BinaryValue that
            && Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
```

The copy in the constructor prevents the caller supplying the array from mutating internal state after creation. The copy in the accessor prevents the recipient from mutating the internal array itself. Equality and hash code are computed over array contents because that is the value being represented.

Using a plain default `BinaryValue(byte[] bytes)` record does not automatically copy the array, nor does it turn array equality into content-based equality. Additional design is needed to achieve the contract shown above.

### 8.2. Collections Must Consider Elements Too

For a list of strings, you can create an unmodifiable copy:

```java
this.labels = List.copyOf(labels);
```

This approach has its own contract, including rejecting `null` elements. It also does not deep-copy elements. If the list contains mutable objects, preventing additions or removals is not enough to guarantee the entire structure's state is immutable.

When designing objects received from MyBatis, inspect every path that passes references in or returns references out, rather than merely checking whether the class has setters.

## 9. Database and Java Both Protect the Contract

Database constraints such as `NOT NULL`, `UNIQUE`, `CHECK`, or foreign keys help prevent invalid data at the storage layer. Constructors and value objects protect the application when data arrives from multiple sources.

Do not assume that having Java checks means the database needs no constraints. An import job, admin tool, or another application can write directly to the table. Conversely, a SQL constraint may not express every rule of the Java model.

For product codes, also verify:

- Length and character set the column can store.
- Case-sensitivity / collation rules of the database.
- Unique constraints if the code must be unique in the domain.
- Normalization contracts on write paths.
- Historical data prior to adopting the new value object.

When encountering invalid data during a read, do not silently update the database inside a constructor or `TypeHandler`. Those components should construct and convert values predictably. Data repair belongs in a separate write operation with proper transactions and authorization.

## 10. Immutability Does Not Mean Data Is Always Fresh

`ProductCode` and `ProductCard` may be immutable in memory, yet query results remain subject to read timing, transaction isolation levels, and caching.

A product record can change its title after the application has received `ProductCard`. The existing instance continues to hold the old title per its snapshot contract. If fresh data is needed, determine when to re-query and how to handle caches.

Immutability prevents multiple places from mutating the same result object. It does not make `SqlSession` safe to share across threads, nor does it automatically solve concurrent updates in the database.

For update models, the application can use separate write statements, optimistic locking, or appropriate transaction boundaries. There is no need to make read objects mutable just to solve problems belonging to write operations.

## 11. Scenarios Worth Testing Yourself

| Scenario | Expected outcome under the example contract |
| --- | --- |
| Read `BOOK-JAVA-01` | Creates a valid `ProductCode` |
| Read a lowercase code | Mapping fails, preserving the root cause for diagnostics |
| Read a string with extra whitespace | Rejected under the chosen canonical-format rule |
| Read `NULL` for a required code on `ProductCard` | Fails to build a valid read model |
| Two `ProductCode` instances with the same value | `equals` and `hashCode` are consistent by value |
| Pass `ProductCode` as a SQL parameter | Handler binds the canonical representation into `PreparedStatement` |
| Mutate original array after creating `BinaryValue` | Contents retained in the value object remain unchanged |
| Mutate array returned by `BinaryValue.bytes()` | Internal contents of the value object remain unchanged |
| Database updated after a read | Old object remains a snapshot; a separate fresh read decision is required |

These are scenarios for building hands-on exercises or tests at the appropriate stage. When reading errors, pinpoint whether the failure occurred in SQL, JDBC conversion, value object rules, or the enclosing model before editing configuration.

## 12. Questions When Designing the Mapping

- Which domain value does each value object represent, and what are its exact validity rules?
- Does data going through the constructor or factory validate the contract when read from SQL?
- Is `NULL` distinguished from a malformed value?
- Is any step silently fixing data in a way the domain has not approved?
- Have mutable references been copied or wrapped properly?
- Do `equals` and `hashCode` reflect the represented value?
- Do database constraints, write paths, and read paths share the same understanding of canonical form?

Enforcing the contract on the object creation path and controlling references after creation keeps value objects reliable when the data source is a database. In MyBatis, constructor mapping and `TypeHandler` are two appropriate points for connecting SQL data to that design.
