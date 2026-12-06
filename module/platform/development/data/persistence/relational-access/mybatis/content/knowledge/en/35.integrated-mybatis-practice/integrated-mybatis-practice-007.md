# Mapping Immutable Read Models and Testing Null Values

An immutable read model receives all its data via its constructor and provides no setters. MyBatis can map this type using a constructor resultMap, but you must clearly distinguish which columns permit null, which Java types can receive null, and when a query returns no rows.

This hands-on exercise uses Java records, plain MyBatis, and H2 to verify three cases that are often conflated: a row with some null columns, a row where all selected columns are null, and a query returning no rows at all. You will also prove why `Integer` preserves the distinction between SQL NULL and 0, whereas a method returning `int` cannot receive null.

## 1. Read Model Contract

Model to map:

```text
OrderReadModel
  id        : required
  code      : required, non-blank
  total     : required, non-negative
  note      : allows null and empty string
  priority  : allows null; if present, non-negative
  paidAt    : allows null
```

We preserve null when it means "no information yet". Never silently convert note to an empty string, priority to 0, or paidAt to a default timestamp.

The application also has a projection consisting solely of two nullable columns:

```text
NullableFields(note, priority)
```

This projection is used to observe behavior when a row has all mapped values equal to null.

Structure:

```text
mybatis-immutable-read/
├── pom.xml
└── src/main/
    ├── java/com/example/readmodel/
    │   ├── OrderReadModel.java
    │   ├── NullableFields.java
    │   ├── OrderMapper.java
    │   └── Main.java
    └── resources/
        ├── mybatis-config.xml
        ├── schema.sql
        └── mappers/OrderMapper.xml
```

## 2. Preparing Java and Maven

Use JDK 17 for records and the following POM:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>mybatis-immutable-read</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.mybatis</groupId>
      <artifactId>mybatis</artifactId>
      <version>3.5.19</version>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.3.232</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

The versions pin the example set and do not indicate the latest release. When using a different version or database, re-test constructor mapping and the corresponding JDBC types.

## 3. Creating Schema and Data Distinguishing Null from Concrete Values

Create `schema.sql`:

```sql
CREATE TABLE order_read_source (
    id BIGINT PRIMARY KEY,
    code VARCHAR(32) NOT NULL,
    total DECIMAL(12, 2) NOT NULL CHECK (total >= 0),
    note VARCHAR(200),
    priority INTEGER CHECK (priority >= 0),
    paid_at TIMESTAMP
);

INSERT INTO order_read_source
    (id, code, total, note, priority, paid_at)
VALUES
    (1, 'ORD-NULL', 0.00, NULL, NULL, NULL),
    (2, 'ORD-PAID', 125.50, 'Leave at door', 0,
        TIMESTAMP '2026-11-20 10:30:00'),
    (3, 'ORD-EMPTY', 10.00, '', 2, NULL);
```

Intentional dataset:

| Id | What to check |
| --- | --- |
| 1 | Optional fields are SQL NULL while the row has a clear id |
| 2 | Priority of 0 must stay 0; timestamp maps properly |
| 3 | Note is an empty string and distinct from null in this H2 example |
| 99 | No row exists, distinct from an existing row with null columns |

Empty-string semantics depend on the database engine; do not assume every database distinguishes it from null the same way this H2 example does.

## 4. Declaring Records and Data Rules

Create `OrderReadModel.java`:

```java
package com.example.readmodel;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record OrderReadModel(
    Long id,
    String code,
    BigDecimal total,
    String note,
    Integer priority,
    LocalDateTime paidAt
) {
    public OrderReadModel {
        if (id == null) {
            throw new IllegalArgumentException("id must not be null");
        }
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code must not be blank");
        }
        if (total == null) {
            throw new IllegalArgumentException("total must not be null");
        }
        if (total.signum() < 0) {
            throw new IllegalArgumentException("total must not be negative");
        }
        if (priority != null && priority < 0) {
            throw new IllegalArgumentException("priority must not be negative");
        }
    }
}
```

Create `NullableFields.java`:

```java
package com.example.readmodel;

public record NullableFields(String note, Integer priority) {
}
```

The components in the example are immutable types. For records holding collections or mutable objects, a record only keeps final references; design defensive copying separately if deep immutability is required.

`OrderReadModel`'s constructor acts as a guard validating the result contract. If SQL accidentally returns null for total, mapping must fail explicitly instead of constructing an object in an invalid state.

`priority` uses `Integer` because SQL NULL is a valid value under the contract. An `int` has no representation for null; switching to a primitive is only appropriate when the data source and mapping guarantee non-null or have an explicitly requested conversion rule.

## 5. Creating the Mapper for Test Scenarios

Create `OrderMapper.java`:

```java
package com.example.readmodel;

import java.util.Optional;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderReadModel findById(@Param("id") long id);

    Optional<OrderReadModel> findOptionalById(@Param("id") long id);

    NullableFields findNullableFieldsById(@Param("id") long id);

    Integer findPriority(@Param("id") long id);

    int findPriorityAsPrimitive(@Param("id") long id);

    OrderReadModel findWithNullTotal(@Param("id") long id);
}
```

Some methods exist purely to demonstrate behavior:

- `findPriorityAsPrimitive` intentionally has a contract incompatible with a nullable column.
- `findWithNullTotal` intentionally makes SQL return null for a required field.
- `findNullableFieldsById` tests an all-null row in a projection.

Do not expose these failure-demonstration methods in a real business API without a corresponding purpose.

`Optional<OrderReadModel>` expresses presence or absence of the Mapper method result. It does not automatically turn nullable components inside the record into `Optional` and does not resolve every case where a row maps to null.

## 6. Explicit Constructor resultMap

Create `mappers/OrderMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.readmodel.OrderMapper">
  <resultMap id="orderReadMap"
             type="com.example.readmodel.OrderReadModel"
             autoMapping="false">
    <constructor>
      <idArg column="id" javaType="java.lang.Long"/>
      <arg column="code" javaType="java.lang.String"/>
      <arg column="total" javaType="java.math.BigDecimal"/>
      <arg column="note" javaType="java.lang.String"/>
      <arg column="priority" javaType="java.lang.Integer"/>
      <arg column="paid_at" javaType="java.time.LocalDateTime"/>
    </constructor>
  </resultMap>

  <resultMap id="nullableFieldsMap"
             type="com.example.readmodel.NullableFields"
             autoMapping="false">
    <constructor>
      <arg column="note" javaType="java.lang.String"/>
      <arg column="priority" javaType="java.lang.Integer"/>
    </constructor>
  </resultMap>

  <sql id="orderColumns">
    id, code, total, note, priority, paid_at
  </sql>

  <select id="findById" resultMap="orderReadMap">
    SELECT <include refid="orderColumns"/>
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findOptionalById" resultMap="orderReadMap">
    SELECT <include refid="orderColumns"/>
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findNullableFieldsById" resultMap="nullableFieldsMap">
    SELECT note, priority
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findPriority" resultType="java.lang.Integer">
    SELECT priority
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findPriorityAsPrimitive" resultType="java.lang.Integer">
    SELECT priority
    FROM order_read_source
    WHERE id = #{id}
  </select>

  <select id="findWithNullTotal" resultMap="orderReadMap">
    SELECT id,
           code,
           CAST(NULL AS DECIMAL(12, 2)) AS total,
           note,
           priority,
           paid_at
    FROM order_read_source
    WHERE id = #{id}
  </select>
</mapper>
```

### 6.1. Order and Types Must Match the Constructor

In the example, arguments match the exact order of the record's canonical constructor:

```text
Long, String, BigDecimal, String, Integer, LocalDateTime
```

The mapping does not rely on setters or guessing the constructor from column order. Each `column` identifies the column label used for that argument, and `javaType` specifies the type to instantiate.

If components or constructors change, update the mapping accordingly. `Long` and `long` are different types when matching constructor signatures; do not treat primitives and wrappers as interchangeable in reflection configuration.

### 6.2. Built-in TypeHandlers Handle Standard Types

MyBatis already provides handlers for the standard types in the example. Handlers reading nullable numbers must preserve the distinction between SQL NULL and 0; with JDBC primitive getters, checking `wasNull()` is an essential part of that read.

You do not need a custom handler just for `Integer` to accept null. For custom domain types, design the corresponding handler and test null behavior per that type's contract.

### 6.3. The Constructor Still Validates Data from SQL

A `NOT NULL` constraint on a table does not guarantee every SELECT expression is non-null. `CAST(NULL ...) AS total` is one example; `LEFT JOIN`, `CASE`, or expressions can also yield null.

Having the constructor reject null for total is intended behavior. MyBatis wraps the failure through reflection/query layers, so inspect the root cause when diagnosing.

## 7. Configuring Two Modes for the All-Null Row Experiment

Create `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="returnInstanceForEmptyRow" value="${returnEmpty}"/>
  </settings>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:immutable_read;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mappers/OrderMapper.xml"/>
  </mappers>
</configuration>
```

The program builds two separate factories, passing `returnEmpty=false` and `true` at build time. Both share the same in-memory H2 database to compare against one dataset, without mutating settings on a factory actively serving queries.

`returnInstanceForEmptyRow` relates to a read row where all mapped values are null. It does not invent a row when SQL returns zero rows and does not replace null with default values.

This is a configuration-wide setting that can affect other resultMaps. The experiment illustrates the behavior; it does not imply you should enable it globally to fix every null issue.

## 8. Verification Program

Create `Main.java`:

```java
package com.example.readmodel;

import java.io.Reader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.time.LocalDateTime;
import java.util.Properties;

import javax.sql.DataSource;

import org.apache.ibatis.binding.BindingException;
import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.exceptions.PersistenceException;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.jdbc.ScriptRunner;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws Exception {
        Resources.setCharset(StandardCharsets.UTF_8);
        SqlSessionFactory defaultFactory = buildFactory(false);
        SqlSessionFactory returnEmptyFactory = buildFactory(true);
        try {
            initializeSchema(dataSource(defaultFactory));
            verifyModelContract(defaultFactory);
            verifyAllNullProjection(defaultFactory, returnEmptyFactory);
            System.out.println("Immutable/null mapping: OK");
        } finally {
            closePool(defaultFactory);
            closePool(returnEmptyFactory);
        }
    }

    private static SqlSessionFactory buildFactory(boolean returnEmpty)
            throws Exception {
        Properties properties = new Properties();
        properties.setProperty("returnEmpty", Boolean.toString(returnEmpty));
        try (Reader reader =
                Resources.getResourceAsReader("mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder().build(reader, properties);
        }
    }

    private static DataSource dataSource(SqlSessionFactory factory) {
        return factory.getConfiguration().getEnvironment().getDataSource();
    }

    private static void closePool(SqlSessionFactory factory) {
        DataSource source = dataSource(factory);
        if (source instanceof PooledDataSource pooled) {
            pooled.forceCloseAll();
        }
    }

    private static void initializeSchema(DataSource source) throws Exception {
        try (Connection connection = source.getConnection();
             Reader reader = Resources.getResourceAsReader("schema.sql")) {
            ScriptRunner runner = new ScriptRunner(connection);
            runner.setAutoCommit(true);
            runner.setStopOnError(true);
            runner.setLogWriter(null);
            runner.runScript(reader);
        }
    }

    private static void verifyModelContract(SqlSessionFactory factory) {
        try (SqlSession session = factory.openSession()) {
            OrderMapper mapper = session.getMapper(OrderMapper.class);

            OrderReadModel first = mapper.findById(1L);
            check(first != null, "Existing row must produce a model");
            check(first.id().equals(1L), "Wrong id");
            check(first.note() == null, "SQL NULL note was changed");
            check(first.priority() == null, "SQL NULL priority became zero");
            check(first.paidAt() == null, "SQL NULL time was changed");
            check(
                first.total().compareTo(new BigDecimal("0.00")) == 0,
                "Zero total must remain a value"
            );

            OrderReadModel paid = mapper.findById(2L);
            check(paid.priority().equals(0), "Priority zero became null");
            check("Leave at door".equals(paid.note()), "Wrong note");
            check(
                paid.paidAt().equals(LocalDateTime.of(2026, 11, 20, 10, 30)),
                "Wrong LocalDateTime mapping"
            );

            OrderReadModel emptyText = mapper.findById(3L);
            check(emptyText.note() != null, "Empty text became null");
            check(emptyText.note().isEmpty(), "Empty text was changed");

            check(mapper.findById(99L) == null, "Missing row must be null");
            check(mapper.findOptionalById(1L).isPresent(), "Optional lost row");
            check(mapper.findOptionalById(99L).isEmpty(), "Optional invented row");

            check(mapper.findPriority(1L) == null, "Nullable scalar changed");
            check(mapper.findPriority(2L).equals(0), "Scalar zero changed");
            verifyPrimitiveNullFailure(mapper);
            verifyRequiredValueFailure(mapper);
        }
    }

    private static void verifyPrimitiveNullFailure(OrderMapper mapper) {
        try {
            mapper.findPriorityAsPrimitive(1L);
            throw new IllegalStateException("Primitive return accepted SQL NULL");
        } catch (BindingException expected) {
            // Mapper method cannot return null as an int.
        }
    }

    private static void verifyRequiredValueFailure(OrderMapper mapper) {
        try {
            mapper.findWithNullTotal(2L);
            throw new IllegalStateException("Required total accepted SQL NULL");
        } catch (PersistenceException failure) {
            Throwable root = failure;
            while (root.getCause() != null) {
                root = root.getCause();
            }
            check(
                root instanceof IllegalArgumentException,
                "Expected the record constructor to reject the value"
            );
            check(
                "total must not be null".equals(root.getMessage()),
                "Unexpected constructor validation failure"
            );
        }
    }

    private static void verifyAllNullProjection(
            SqlSessionFactory defaultFactory,
            SqlSessionFactory returnEmptyFactory) {
        try (SqlSession session = defaultFactory.openSession()) {
            OrderMapper mapper = session.getMapper(OrderMapper.class);
            check(
                mapper.findNullableFieldsById(1L) == null,
                "Default all-null projection behavior changed"
            );
        }

        try (SqlSession session = returnEmptyFactory.openSession()) {
            OrderMapper mapper = session.getMapper(OrderMapper.class);
            NullableFields fields = mapper.findNullableFieldsById(1L);
            check(fields != null, "Expected an instance for an all-null row");
            check(fields.note() == null, "Note must stay null");
            check(fields.priority() == null, "Priority must stay null");
            check(
                mapper.findNullableFieldsById(99L) == null,
                "The setting must not invent a missing row"
            );
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

Run from the POM directory, for example PowerShell:

```powershell
mvn compile org.codehaus.mojo:exec-maven-plugin:3.3.0:java "-Dexec.mainClass=com.example.readmodel.Main"
```

When all checks pass, the program prints:

```text
Immutable/null mapping: OK
```

The test suite intentionally triggers two failure cases and verifies the expected exception type and root cause. Never catch every exception broadly and treat that as a passing test, because missing resources or invalid SQL would also throw exceptions.

## 9. Interpreting Null Results Accurately

| Query/scenario | Expected result |
| --- | --- |
| Full model of id 1 | Object with id and null optional components |
| Full model of id 2 | Priority is 0, timestamp and note have values |
| Full model of id 3 | Note is empty string per this H2 example |
| Full model of id 99 | No row, so returns null or empty Optional |
| Scalar priority of id 1 | Null `Integer` |
| Scalar priority of id 2 | `Integer` equal to 0 |
| Null scalar priority with `int` return type | Binding error, not silently converted to 0 |
| All-null note/priority projection, setting false | May be returned as null on the tested mapping path |
| Same projection, setting true | Instantiates `NullableFields(null, null)` |
| No row, setting true | Still no object |
| Full model with total turned null by SQL | Constructor rejects the data |

### Keeping an Identity Column When Existence Needs Distinction

`OrderReadModel` has a non-null id, so an existing row is never mistaken for absent just because its optional fields are all null.

If a projection selects only nullable columns, the default null result may not tell you whether no row matched or an all-null row matched. When that distinction matters, include a non-null key or sentinel in the projection or choose a query and configuration with an explicit contract.

Wrapping the result in `Optional` does not recover lost information: a null mapped result still becomes an empty Optional.

## 10. Fixes That Easily Erase Data Meaning

### 10.1. Using COALESCE on Every Nullable Column

```sql
SELECT COALESCE(priority, 0) AS priority
FROM order_read_source
```

This is valid if business rules define "missing priority" as equivalent to priority 0. In our example, those two states are distinct, so the substitution erases information.

Similarly, turning a null note into an empty string or a null paidAt into a fixed date requires an explicit business requirement.

### 10.2. Turning On Global Settings to Patch One DTO

`returnInstanceForEmptyRow` affects all-null row handling across the configuration scope and can impact other nested mappings. It does not fix wrong constructor types or satisfy non-null domain invariants automatically.

`callSettersOnNulls` belongs to setter/map-based value assignment; records have no setters. Changing that setting does not fix record constructor mapping.

### 10.3. Adding a No-Arg Constructor to an Immutable Model

A record has a canonical constructor; the goal is to map through that constructor. Switching to a mutable object just to avoid an error can strip away state-validation guards.

First compare argument order, argument types, column labels, and TypeHandlers. Data errors caught by the constructor should be treated as data contract violations, not a reason to drop validation.

### 10.4. Using Optional as a Component Without Matching Mapping

MyBatis supporting methods returning `Optional<OrderReadModel>` does not mean an `Optional<String>` constructor argument will automatically be constructed from a VARCHAR column.

For this exercise's read model, nullable components use standard Java types with a clear null contract. If you choose `Optional` inside a model, you need a separately tested conversion/mapping strategy.

## 11. Expanding the Test Suite

When moving this exercise to a real database or adding custom types, additionally test:

- SQL NULL on every nullable component.
- 0, empty string, and boundary values remaining distinct from null if required by the database/contract.
- Constructor rejecting required fields turned null by JOINs or SQL expressions.
- `LEFT JOIN` with no child object mapping to an absent relationship properly.
- Custom TypeHandlers checking `wasNull()` when using primitive JDBC getters.
- Decimal precision/scale and timestamp precision/timezone.
- Distinction between zero rows returned and an existing row whose projection is all null.
- Behavior with the exact configuration, driver, and packaged artifact.

For models with collections or nested objects, test absent child objects and empty collections separately. Enabling instance creation for empty rows can change nested contracts, so include representative test data for those cases.

This exercise is complete when immutable models are instantiated through the exact constructor, null keeps its meaning, and tests distinguish concrete values, absent values, and non-existent rows. Those distinctions prevent silent data-reading bugs even when queries throw no exceptions.
