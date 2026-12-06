# Terminology: Mapper, Statement, SqlSession, resultMap, and TypeHandler

When using MyBatis, the developer actively writes SQL, while MyBatis connects that SQL statement to Java calls and handles passing data through JDBC. To read a configuration or trace a query, you need to distinguish five terms: **Mapper**, **statement**, **SqlSession**, **resultMap**, and **TypeHandler**.

This lesson belongs to the **Overview** chapter of the **MYBATIS** module. The goal is to understand the roles and relationships among these components before diving into dynamic SQL, transactions, caching, batching, or Spring Boot integration. The end-to-end example reads an order and then updates that order's status.

## 1. Overall Picture

Suppose business code calls:

```java
PurchaseOrder order = mapper.findById(1001L);
```

Behind this single Java line sit several distinct responsibilities:

| Term | Primary role | Example in this lesson |
| --- | --- | --- |
| Mapper | Provides the Java contract for invoking mapped operations | `OrderMapper` interface with `findById` method |
| Statement | Defines a SQL operation recognized and executed by MyBatis | `com.example.mybatis.OrderMapper.findById` |
| SqlSession | Provides the execution context, Mapper access, and transaction control in plain MyBatis usage | Session opened via `factory.openSession(false)` |
| resultMap | Describes how query result columns map into Java objects | `customer_name` → `customerName` |
| TypeHandler | Reads or writes a value between a Java type and JDBC | Code `P` in column `status` ↔ `OrderStatus.PAID` |

A typical query flow can be visualized as follows:

```mermaid
flowchart TD
    A["Mapper method call"] --> B["Proxy attached to SqlSession"]
    B --> C["Look up mapped statement"]
    C --> D["Parameter binding: Java → TypeHandler → JDBC"]
    D --> E["Execute SQL on the database"]
    E --> F["Read ResultSet: resultMap and TypeHandler"]
    F --> G["Return Java result to caller"]
```

The diagram depicts the case going all the way to the database. When a result is served from a valid cache, JDBC access may not occur. That does not change the responsibilities of the Mapper, statement, or result mapping.

There are two mapping directions to keep in mind:

- **Input:** Java argument → SQL parameter → JDBC value.
- **Output:** JDBC value in each column → Java object property or constructor argument.

`resultMap` focuses on output. `TypeHandler` can participate in both directions.

## 2. Mapper: Java Contract for Data Operations

### 2.1. What Is a Mapper Interface?

In common usage, a Mapper is a Java interface where each method represents a data access operation:

```java
package com.example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    PurchaseOrder findById(@Param("id") long id);

    int updateStatus(
        @Param("id") long id,
        @Param("status") OrderStatus status
    );
}
```

Developers usually do not write an `OrderMapperImpl` class by hand. MyBatis generates a proxy implementing the interface and routes method calls to the configured operations.

The return type expresses the result the caller receives:

- `PurchaseOrder` fits a query expecting at most one order. Zero rows returns `null`; more than one row causes MyBatis to report an error because the result does not fit a single-object query.
- `List<PurchaseOrder>` fits a query returning multiple orders; each element is a mapped result object.
- `int` in `updateStatus` represents the row count reported by the update operation, not the order identifier.

Mappers let business code invoke a method with a clear name and data types. SQL still needs to be written and mapped in XML or annotations.

### 2.2. How Are Methods Linked to SQL?

With Mapper XML, the key convention is:

```text
XML namespace = fully qualified name of the Mapper interface
statement id  = method name
```

For example, with `orderResultMap` defined in the same Mapper XML:

```xml
<mapper namespace="com.example.mybatis.OrderMapper">
    <select id="findById" resultMap="orderResultMap">
        SELECT id, customer_name, total_amount, status
        FROM purchase_order
        WHERE id = #{id}
    </select>
</mapper>
```

The fully qualified statement identifier is:

```text
com.example.mybatis.OrderMapper.findById
```

The interface and XML must be registered in the MyBatis configuration in an appropriate way. Creating only the interface in source code is not enough for MyBatis to know which SQL to run.

Do not overload methods in the same Mapper to represent different SQL statements solely by parameter lists. Statement identifiers rely on `namespace` and method name, not the Java parameter signature. Use descriptive names such as `findById` and `findByCustomerName`.

### 2.3. How Does Mapper XML Differ from Mapper Interface?

The term "Mapper" is sometimes used for both, yet they hold different information:

| Component | What does it contain? |
| --- | --- |
| Mapper interface | Method names, parameters, return types, and optionally SQL annotations |
| Mapper XML | Namespace, statements, resultMaps, reusable SQL fragments, and related mapping settings |

Annotations like `@Select` can be used instead of XML for certain queries. Both approaches produce mapped statements in MyBatis configuration. This lesson uses XML to cleanly separate SQL, object mapping, and value conversion.

## 3. Statement: an Identified and Configured SQL Operation

### 3.1. More Than a SQL String

In MyBatis terminology, "statement" usually refers to a **mapped statement**: a registered definition consisting of SQL along with the metadata needed for execution and result handling.

Common XML elements are:

| Element | Purpose |
| --- | --- |
| `<select>` | Read data and map results |
| `<insert>` | Insert data |
| `<update>` | Update data |
| `<delete>` | Delete data |

MyBatis represents this definition via the internal `MappedStatement` object. It carries information such as identifier, operation type, SQL source, result mapping, and execution options. With dynamic SQL, the final SQL and bound parameter list are determined by the call's inputs.

Example:

```xml
<update id="updateStatus">
    UPDATE purchase_order
    SET status = #{status}
    WHERE id = #{id}
</update>
```

This is the skeleton of the update statement. When `status` is an enum stored under a custom code, a TypeHandler must be added as shown in the complete example in Section 7. The SQL answers "how to update the data"; the statement identifier answers "by what name MyBatis locates this operation."

### 3.2. Distinguishing from JDBC Statement and PreparedStatement

Two layers share similar names:

| Layer | Meaning |
| --- | --- |
| MyBatis mapped statement | Configured operation definition registered by identifier |
| JDBC `Statement` or `PreparedStatement` | JDBC object used to send commands to the database |

Do not think of a mapped statement as a single `PreparedStatement` instance living permanently for the whole application. How JDBC statements are created, reused, or batched depends on the execution session, executor, and configuration.

By default, MyBatis statements use type `PREPARED`. Under this type, parameters written as `#{...}` become JDBC placeholders and receive values separately:

```xml
WHERE id = #{id}
```

In terms of the SQL sent to be prepared, this corresponds to:

```sql
WHERE id = ?
```

The value `1001L` is bound to the parameter slot, not concatenated directly into the SQL string.

Conversely, `${...}` performs text substitution into SQL. Do not use `${...}` to accept free-form user values such as names, emails, or order codes. When column names or sort directions must vary, restrict choices via an allowlist of permitted values; JDBC placeholders cannot represent table or column names.

### 3.3. Mapper Parameters and SQL Parameters

`@Param` names arguments that SQL can reference:

```java
int updateStatus(
    @Param("id") long id,
    @Param("status") OrderStatus status
);
```

SQL uses `#{id}` and `#{status}` respectively. This naming makes the contract explicit even without relying on parameter names retained by the Java compiler.

MyBatis can infer parameter types from Java objects in many cases, so `parameterType` does not have to appear on every statement. With multiple `@Param` arguments, those names are supplied by MyBatis to parameter resolution.

## 4. SqlSession: Context for Calling Mappers and Executing SQL

### 4.1. Role and Lifecycle

`SqlSession` is the central API in plain MyBatis for:

- Obtaining a Mapper proxy via `getMapper(...)`.
- Invoking operations directly such as `selectOne(...)`, `selectList(...)`, or `update(...)` by statement identifier.
- Managing transactions with `commit()` and `rollback()` under application-controlled transaction models.
- Holding the execution context and session-level local cache per configuration.
- Releasing resources via `close()`.

Related objects have distinct lifecycles:

| Object | Typical usage in plain MyBatis |
| --- | --- |
| `SqlSessionFactoryBuilder` | Used when building the factory |
| `SqlSessionFactory` | Created at startup, reused within the application or matching configuration scope |
| `SqlSession` | Opened for a unit of work then closed; not shared concurrently across threads |
| Mapper obtained from a plain `SqlSession` | Used within the scope of that open session |

Do not keep a shared `SqlSession` in a `static` field for concurrent requests to use together. Plain MyBatis sessions are not thread-safe.

### 4.2. Querying Inside a Session

Assuming the application already has a `SqlSessionFactory`:

```java
try (SqlSession session = factory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    PurchaseOrder order = mapper.findById(1001L);
}
```

`try-with-resources` calls `close()` upon exiting the block. Result objects can be retained and used after the session closes if all required data has been fully loaded. If lazy loading is configured, accessing unloaded properties carries additional lifecycle and querying requirements; the example in this lesson does not use lazy loading.

You can also call directly by identifier:

```java
PurchaseOrder order = session.selectOne(
    "com.example.mybatis.OrderMapper.findById",
    java.util.Map.of("id", 1001L)
);
```

The direct call above uses `Map.of`, requiring Java 9 or later. Mapper interfaces are generally more convenient because the compiler checks method names and argument types at the call site. Both ways still need to locate a registered statement.

### 4.3. A Session Is Not a Permanently Open Connection

`SqlSession` works through the executor and transaction mechanism to access a JDBC connection. Do not deduce that every `openSession()` call immediately opens a new physical connection. Connections can be acquired when needed and can come from a pool.

With a pooled data source, closing the session usually results in a logical close or returning the connection to the pool according to the resource management mechanism. A MyBatis session is not an HTTP session either, nor a user-data store across multiple requests.

### 4.4. Transactions and Spring

In plain MyBatis, `openSession()` disables auto-commit by default. You can write `openSession(false)` explicitly to show transaction-control intent. Changes need `commit()` to complete under this model; when handling failures, call `rollback()` and close the session.

In a Spring environment using MyBatis-Spring, injected Mappers typically go through `SqlSessionTemplate`, while transactions are coordinated by Spring. Those Mappers can be used in beans according to the configured integration model. Do not mechanically apply the manual open, commit, and close pattern from plain MyBatis examples to a flow whose transactions are managed by Spring.

## 5. resultMap: Blueprint for Building Objects from Results

### 5.1. SQL Columns and Java Properties Are Two Naming Systems

A data row might look like:

```text
id   | customer_name | total_amount | status
1001 | Nguyễn An     | 125000.00    | N
```

In Java, we want:

```text
PurchaseOrder
  id           = 1001
  customerName = "Nguyễn An"
  totalAmount  = BigDecimal("125000.00")
  status       = OrderStatus.NEW
```

`resultMap` describes how columns link to an object's properties or constructor parameters. Initial example with three regular properties:

```xml
<resultMap id="orderResultMap"
           type="com.example.mybatis.PurchaseOrder"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="customerName" column="customer_name"/>
    <result property="totalAmount" column="total_amount"/>
</resultMap>
```

The statement uses that map via the `resultMap` attribute:

```xml
<select id="findById" resultMap="orderResultMap">
    SELECT id, customer_name, total_amount
    FROM purchase_order
    WHERE id = #{id}
</select>
```

In the example:

- `id="orderResultMap"` is the name of the map within the current namespace.
- `type` is the output object type.
- `property` is the Java property name.
- `column` is the column name or JDBC column label returned.
- `autoMapping="false"` ensures the example uses only declared links.

The `<id>` element marks the identifier property, especially useful when MyBatis collapses results with nested relationships. It does not create a primary key in the database and does not generate ID values on insert.

### 5.2. resultType and resultMap

For simple results, `resultType` can be used:

```xml
<select id="countAll" resultType="long">
    SELECT COUNT(*) FROM purchase_order
</select>
```

For simple POJOs, `resultType` can combine with auto-mapping based on property names and column labels. You can specify aliases in SQL:

```sql
SELECT customer_name AS "customerName"
FROM purchase_order
```

Or enable `mapUnderscoreToCamelCase` when you want names like `customer_name` mapped to `customerName`. Do not assume this rule is always enabled; its default setting is `false`.

`resultMap` fits when you want explicit column declarations, constructor mapping, object relationships, or a TypeHandler on a property. A `<select>` uses either `resultType` or `resultMap`; do not declare both simultaneously.

If a Mapper method returns `List<PurchaseOrder>`, the mapped element type is still `PurchaseOrder`. Do not set `resultType="java.util.List"` to represent a list of orders.

## 6. TypeHandler: Converting Individual Values Across the JDBC Boundary

### 6.1. Distinguishing Structural Mapping from Value Mapping

Two different questions arise when reading the `status` column:

1. Which Java property should the `status` column be assigned to? This is the responsibility of result mapping.
2. Which Java object corresponds to the string value `"P"`? This is what a TypeHandler handles.

For update parameters, the conversion direction reverses:

```text
OrderStatus.PAID → "P" → PreparedStatement
```

For query results:

```text
ResultSet returns "P" → OrderStatus.PAID → status property
```

MyBatis provides built-in TypeHandlers for common types such as `String`, `Long`, and `BigDecimal`. You only need to write a custom one when storage conventions and Java types require custom conversion.

A typical TypeHandler is not responsible for constructing the entire graph of orders and order items. Assembling multiple columns, multiple rows, or relationships belongs to result mapping and query design.

### 6.2. Selecting a Handler and Handling Null

MyBatis selects a handler based on the Java type, JDBC metadata, registered configuration, or a handler specified at the mapping site. You can:

- Register a handler for a Java type to apply across matching mappings.
- Attach `typeHandler` directly to a `#{...}` or result element for an explicit choice at that spot.

The example in this lesson uses direct specification. This makes it easy to see where the handler participates without configuring a global registry yet.

For `null` input values, JDBC may need to know the SQL type when setting null. Declaring `jdbcType=VARCHAR` on the status parameter states the column type clearly, especially when the argument might be `null`. The `jdbcType` attribute does not automatically convert an enum into a string code; that conversion still requires an appropriate handler.

`BaseTypeHandler` handles setting SQL NULL for null parameters using the provided JDBC metadata. The subclass's `setNonNullParameter` method only handles non-null values. On the read side, the subclass must return an appropriate value when the column is SQL NULL. When reading with primitive JDBC getters, also pay attention to `wasNull()` so SQL NULL is not mistaken for `0` or `false`.

## 7. Full Example Linking All Five Concepts

The following example uses plain MyBatis and PostgreSQL. The application needs the MyBatis library and PostgreSQL JDBC driver on the classpath. File names below are illustrative locations in an application, not files you need to edit to read the lesson.

### 7.1. Table and Sample Data

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    status VARCHAR(1) NOT NULL
);

INSERT INTO purchase_order (id, customer_name, total_amount, status)
VALUES (1001, 'Nguyễn An', 125000.00, 'N');
```

The status convention in the example is `N` for new, `P` for paid, and `C` for cancelled. This convention is decided by the application, not a built-in rule of MyBatis.

### 7.2. Java Type for Status

File `com/example/mybatis/OrderStatus.java`:

```java
package com.example.mybatis;

public enum OrderStatus {
    NEW("N"),
    PAID("P"),
    CANCELLED("C");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        throw new IllegalArgumentException("Unknown order status: " + code);
    }
}
```

MyBatis's default enum handler stores the enum name, such as `PAID`. It does not automatically know the application wants to store `P`. Thus, the example needs a custom handler for this code convention.

### 7.3. Result Object

File `com/example/mybatis/PurchaseOrder.java`:

```java
package com.example.mybatis;

import java.math.BigDecimal;

public class PurchaseOrder {
    private Long id;
    private String customerName;
    private BigDecimal totalAmount;
    private OrderStatus status;

    public PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }
}
```

This POJO uses a no-arg constructor and explicit setters. Immutable data types can also be mapped, though constructor mapping must be considered accordingly.

### 7.4. Handler Converting Status Codes

File `com/example/mybatis/OrderStatusTypeHandler.java`:

```java
package com.example.mybatis;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public class OrderStatusTypeHandler extends BaseTypeHandler<OrderStatus> {
    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getCode());
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet resultSet, String columnName) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet resultSet, int columnIndex) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public OrderStatus getNullableResult(
            CallableStatement statement, int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private OrderStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }
        try {
            return OrderStatus.fromCode(code);
        } catch (IllegalArgumentException exception) {
            throw new SQLException(
                "Invalid purchase_order.status: " + code,
                exception
            );
        }
    }
}
```

The three read methods cover the ways JDBC can supply values. The current query example reads from `ResultSet`; the `CallableStatement` method completes the `BaseTypeHandler` contract.

`getString(...)` returns `null` when the column is SQL NULL, so `decode` handles that case. Even though the sample schema specifies `NOT NULL`, the handler still defines explicit null-reading behavior. For an unknown code like `X`, the example throws an error rather than silently turning invalid data into a business status.

The handler should focus on value conversion and hold no per-order mutable state. Do not process payments, check permissions, or query other services inside this handler.

### 7.5. Mapper Interface

File `com/example/mybatis/OrderMapper.java` uses the interface already introduced:

```java
package com.example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    PurchaseOrder findById(@Param("id") long id);

    int updateStatus(
        @Param("id") long id,
        @Param("status") OrderStatus status
    );
}
```

### 7.6. Mapper XML

Place resource `com/example/mybatis/OrderMapper.xml` on the classpath:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.mybatis.OrderMapper">

    <resultMap id="orderResultMap"
               type="com.example.mybatis.PurchaseOrder"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="customerName" column="customer_name"/>
        <result property="totalAmount" column="total_amount"/>
        <result property="status"
                column="status"
                javaType="com.example.mybatis.OrderStatus"
                jdbcType="VARCHAR"
                typeHandler="com.example.mybatis.OrderStatusTypeHandler"/>
    </resultMap>

    <select id="findById" resultMap="orderResultMap">
        SELECT id, customer_name, total_amount, status
        FROM purchase_order
        WHERE id = #{id}
    </select>

    <update id="updateStatus">
        UPDATE purchase_order
        SET status = #{status,javaType=com.example.mybatis.OrderStatus,jdbcType=VARCHAR,typeHandler=com.example.mybatis.OrderStatusTypeHandler}
        WHERE id = #{id}
    </update>

</mapper>
```

The handler is intentionally attached in two places:

- In `resultMap`, it decodes the `status` column when reading.
- In `#{status,...}`, it encodes the `OrderStatus` argument when updating.

Attaching a handler only to the result mapping does not mean parameters of other statements will automatically use that handler. This example does not register a shared handler for the enum type, so it declares both the read and write directions explicitly.

`BigDecimal` for `totalAmount` uses a built-in handler. `resultMap` identifies the target column, and the matching handler reads the monetary value from JDBC.

### 7.7. Configuration to Load the Mapper

Resource `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE configuration
    PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="demo">
        <environment id="demo">
            <transactionManager type="JDBC"/>
            <dataSource type="POOLED">
                <property name="driver" value="org.postgresql.Driver"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.user}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="com/example/mybatis/OrderMapper.xml"/>
    </mappers>
</configuration>
```

The `${db.url}`, `${db.user}`, and `${db.password}` expressions in the configuration file are configuration property placeholders, not user query parameters. Do not confuse them with injecting `${...}` into SQL content.

When XML has a namespace matching the corresponding interface present on the classpath, loading the Mapper XML can register that interface. With this sample configuration, the application can obtain `OrderMapper` from a session after the factory is built.

Factory initialization utility:

```java
package com.example.mybatis;

import java.io.IOException;
import java.io.Reader;
import java.util.Properties;

import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory buildFactory(Properties dbProperties)
            throws IOException {
        try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder().build(reader, dbProperties);
        }
    }
}
```

`dbProperties` must contain `db.url`, `db.user`, and `db.password` matching the prepared database. An example URL is `jdbc:postgresql://localhost:5432/mybatis_demo`. The application loads username and password from its environment configuration before calling the method, then retains the factory for reuse; do not build a new factory for each query.

### 7.8. Reading and Updating in a Unit of Work

File `com/example/mybatis/OrderOperations.java`:

```java
package com.example.mybatis;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class OrderOperations {
    private OrderOperations() {
    }

    public static void markPaid(SqlSessionFactory factory, long id) {
        try (SqlSession session = factory.openSession(false)) {
            try {
                OrderMapper mapper = session.getMapper(OrderMapper.class);
                PurchaseOrder order = mapper.findById(id);

                if (order == null) {
                    throw new IllegalStateException("Order not found: " + id);
                }

                int affectedRows = mapper.updateStatus(id, OrderStatus.PAID);
                if (affectedRows != 1) {
                    throw new IllegalStateException(
                        "Unexpected affected rows: " + affectedRows
                    );
                }

                session.commit();
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

With the sample data and a call to `markPaid(factory, 1001L)`, the query reads the order with status `NEW`, and then the update writes code `P` into the `status` column. `commit()` completes the update transaction. If an error occurs inside the processing block, the code rolls back and propagates the error to the caller; the session is always closed.

This is an example connecting MyBatis and transactions, not a complete payment workflow. In real business logic, status transitions also need state-rule validation and concurrent-update handling, such as placing the expected status in the `WHERE` clause and checking the affected row count. A TypeHandler does not enforce those transition rules.

Also distinguish in-memory data from table data: `updateStatus` does not automatically mutate the `status` property on the `order` variable already read. If the application wants the new status in the held object, it must update the object intentionally or re-read the data appropriately.

## 8. Tracing the Example Step by Step

### 8.1. When Calling findById

1. `session.getMapper(OrderMapper.class)` creates or supplies a proxy attached to the current session.
2. `mapper.findById(1001L)` resolves to statement `com.example.mybatis.OrderMapper.findById`.
3. `@Param("id")` lets `#{id}` receive the value `1001L`.
4. When the query reaches JDBC, the handler matching `long` binds the ID value to the placeholder.
5. The database returns the row with `id = 1001`.
6. `orderResultMap` attaches the columns to `PurchaseOrder` properties.
7. `OrderStatusTypeHandler` converts the string `N` to `OrderStatus.NEW`; common types use built-in handlers.
8. The Mapper returns the object to the calling code.

Here, the statement determines the SQL and mapping to use; `resultMap` determines the object structure; the handler determines the representation of each individual value.

### 8.2. When Calling updateStatus

1. The call resolves to statement `com.example.mybatis.OrderMapper.updateStatus`.
2. `@Param` provides the two names `id` and `status`.
3. The handler declared on the `status` parameter converts `OrderStatus.PAID` to the string `P` and calls JDBC to bind that value.
4. JDBC executes the update; MyBatis converts the affected row count to the Mapper's `int` result.
5. `session.commit()` confirms the transaction in the example's plain MyBatis model.

This update statement does not return an order row, so it does not use `orderResultMap`. MyBatis also has no automatic tracking to write every POJO change: merely calling `order.setStatus(...)` will not update the table unless the application invokes a corresponding SQL operation.

## 9. Common Confusions and Verification Paths

| Symptom or assumption | What to distinguish or check |
| --- | --- |
| Interface exists yet calling throws `Invalid bound statement` | Check whether the Mapper is loaded, and whether namespace, ID, and method name match |
| `customerName` receives no data | Check column label, `property`, aliases, auto-mapping settings, and links in resultMap |
| Enum fails to read code `P` | The default enum handler does not know custom code conventions; check which handler is selected |
| Reading status works yet updating writes `PAID` | Handler was only attached on the result side; check parameter mapping or global handler registration |
| Thinking `resultMap` is a Java `Map` | resultMap is mapping configuration; the output object can be a POJO or another type |
| Thinking `<id>` auto-generates primary keys | It marks the identifier in result mapping; key generation on insert is separate configuration |
| Using one SqlSession across multiple threads | Each plain session needs proper scoping and must not be shared concurrently |
| Update returns row count yet data is not persisted as expected | Check commit/rollback boundaries and the actual transaction mechanism in use |
| Querying a single object yet SQL returns multiple rows | Check filter conditions and data uniqueness, or change the contract to a list |
| Editing a POJO and waiting for MyBatis to persist it | An update statement must be called; MyBatis does not auto-sync object mutations |

When investigating a mapping error, trace the chain: **Mapper method → statement identifier → SQL parameter → result column → resultMap → TypeHandler**. For resource or transaction errors, also check `SqlSession` scope, connection acquisition, and commit/rollback points.

## 10. Self-Check on Understanding

**Can a single Mapper have multiple statements?** Yes. Each method usually pairs with a corresponding statement. One XML file can contain multiple statements and multiple resultMaps within the same namespace.

**Can a resultMap be reused?** Yes. Multiple queries with compatible result structures can reference the same resultMap. Each query must still provide the columns or column labels required by that mapping.

**Must you write a TypeHandler for every property?** No. MyBatis comes with built-in handlers for many common types. Custom handlers are for conversion rules not covered by built-in handlers.

**Can you skip the Mapper interface and call SqlSession directly?** Yes. However, when using string identifiers, misspelled statement names are usually caught only at runtime. Interfaces give callers a clearer Java contract.

**If you have a resultMap, do you no longer need TypeHandlers?** No. resultMap specifies how to instantiate and populate objects; values still must be read from JDBC using appropriate handlers.

**Does calling update mean the transaction is already committed?** No. That depends on auto-commit configuration and the transaction management mechanism. In the `openSession(false)` example, `session.commit()` is a separate confirmation step.

After this lesson, whenever you encounter a MyBatis configuration, identify five things: which Mapper Java calls through, which statement holds the SQL, who manages the session, which mapping the result uses, and how value types are converted. Those five points form the foundation for continuing with dynamic SQL, caching, batching, Spring Boot integration, testing, and query optimization.
