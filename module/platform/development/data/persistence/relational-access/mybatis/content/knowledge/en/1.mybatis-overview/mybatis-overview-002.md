# The Role of a SQL Mapper and Level of Control Over SQL Statements

## 1. The Problem to Understand When Choosing MyBatis

In a Java application working with a relational database, there are two related but distinct tasks: specifying the data to retrieve or modify with SQL, and transferring data back and forth between JDBC and Java objects. MyBatis is a SQL mapper: it assists with parameter binding, statement execution, and result mapping, while the developer actively writes the core SQL.

For example, an order lookup feature needs to return the order code, status, and total amount. The development team wants to know exactly which table the query reads, which columns it selects, which conditions it applies, and how it sorts. At the same time, the team does not want every method to repeat creating a `PreparedStatement`, calling `setLong`, iterating over a `ResultSet`, and assigning each property.

MyBatis sits at the intersection of those two needs. It does not remove SQL from the application; it provides a way to organize and execute SQL with explicit mappings to Java code.

After this lesson, you should be able to:

- Explain what a SQL mapper does in the Java → JDBC → database flow.
- Distinguish control over SQL from the DBMS's authority over choosing the execution plan.
- Read a Mapper and identify the statement, parameters, result type, and transaction boundaries.
- Recognize the responsibilities the application must still assume when using MyBatis.

## 2. What Does a SQL Mapper Map?

The word "mapper" in MyBatis means more than turning a single data row into an object. There are three primary relationships.

| Relationship | Example | Role of MyBatis |
|---|---|---|
| Java method ↔ SQL statement | `findById(101L)` ↔ a `SELECT` statement | Looks up the mapped statement based on the interface and method name |
| Java parameter ↔ JDBC parameter | `id` ↔ value bound to `WHERE order_id = ?` | Reads the value and uses JDBC's binding mechanism |
| Result column ↔ Java property | `total_amount` ↔ `totalAmount` | Reads values from `ResultSet` and creates/populates objects per mapping configuration |

**Mapped statement** is the definition of a SQL operation in MyBatis. It includes an identifier, SQL content, and metadata such as result mapping and execution options. A Mapper method typically invokes a corresponding mapped statement.

**Mapper interface** is the Java interface the application uses to invoke data operations. MyBatis can generate a proxy object implementing this interface. Developers generally do not write an implementation class containing raw JDBC boilerplate.

**`SqlSession`** is the API for working with MyBatis in direct usage: obtaining Mappers, executing operations, committing, or rolling back. In a Spring environment, session and transaction management are typically integrated with Spring's mechanisms; manual session management should not be mechanically applied to a flow already managed by Spring.

**`resultMap`** describes how to convert result data into Java objects. It is especially useful when column names differ from property names, when nested data is present, or when specific mapping rules are needed.

Together, these components form a data contract: what the method accepts, which values the SQL uses, and which Java type represents the result.

## 3. Where Does MyBatis Sit in the Data Access Flow?

```mermaid
sequenceDiagram
    participant S as Java Service
    participant M as Mapper proxy / MyBatis
    participant J as JDBC driver
    participant D as Database
    S->>M: findById(101)
    M->>M: Select statement, build SQL, map parameters
    M->>J: PreparedStatement and parameter values
    J->>D: Execute query
    D-->>J: Result rows
    J-->>M: ResultSet
    M->>M: Map columns to OrderSummary
    M-->>S: OrderSummary or null
```

This is the typical read flow when a query actually goes down to the database. Caching can serve some reads from stored data; batching can defer some writes until flush. Therefore, you should not equate every Mapper call with an immediate network round trip.

At the JDBC level, MyBatis still relies on connections, statements, and result sets. Data access permissions, SQL capabilities, isolation, locking, and query processing still depend on the database and connection configuration.

A short Java call does not mean the work at the database is light. A `findAll()` method may scan millions of rows; a method returning a list of objects with nested relationships may trigger multiple queries if configured with nested selects.

## 4. How Specific Is "Controlling SQL"?

### 4.1. What the Developer Actively Decides

With MyBatis, the developer typically writes or constructs the SQL content used for data access. Choices within this scope include:

- Tables, columns, aliases, and expressions to query.
- `JOIN` types, join conditions, and filter predicates.
- Aggregation via `GROUP BY`, `HAVING`, aggregate functions, or window functions.
- Result ordering and pagination suited to the DBMS.
- Update scope, columns to modify, and guard conditions for write operations.
- Representing a query with static SQL or dynamic SQL branches.
- DBMS-specific SQL features when the application needs them.

For example, if you only need the order code and total amount, you can select only those two columns. MyBatis does not force you to read every column of a table or construct an object representing the entire business entity.

### 4.2. What MyBatis Performs According to Configuration

MyBatis connects SQL to the Java program:

- Locating the statement invoked from the Mapper.
- Producing the final SQL content from the statement and dynamic branches.
- Binding parameter values, usually via `PreparedStatement`.
- Converting data types through TypeHandlers.
- Mapping results back to objects, lists, or appropriate value types.
- Coordinating executors, caches, and batching when configured.

That is automation of the data access mechanics, not deciding business logic or automatically designing optimal queries.

### 4.3. What the Database Still Decides

Writing explicit SQL does not mean forcing the database to execute with a fixed algorithm. The query optimizer may choose join order, scan type, and index usage based on the SQL, indexes, statistics, and actual data.

| What you control directly | What you need to verify at the database |
|---|---|
| Having `customer_id = ?` in SQL | Whether that predicate actually uses an index in real scenarios |
| Having `ORDER BY order_id` | Whether the database has to perform an extra sort |
| Selecting only four columns | What the total data volume and actual query cost are |
| Calling a statement with a `JOIN` | Whether the join plan and intermediate row count are appropriate |

Control over writing SQL enables analysis and optimization. It is not a guarantee of performance. To evaluate performance, you still need to inspect the executed SQL, representative parameters, query execution plan, and actual load.

Plugins or interceptors can also modify execution behavior, such as adding pagination or data filters. When using them, inspect the final SQL actually sent to JDBC rather than relying solely on the SQL snippet in the Mapper.

## 5. End-to-End Example: Reading Order Information

The following example uses PostgreSQL syntax and direct MyBatis usage, without Spring. The goal is to clarify the contract between SQL and Java; this is not a complete deployment configuration. Running it requires the MyBatis library, the PostgreSQL JDBC driver, a database with sample data, and classes/resources placed in the proper classpath locations. Library versions should follow the project configuration.

### 5.1. Source Data

```sql
CREATE TABLE purchase_order (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(15, 2) NOT NULL
);

INSERT INTO purchase_order (
    order_id, customer_id, order_code, status, total_amount
) VALUES
    (101, 7, 'ORD-101', 'PAID', 250000.00),
    (102, 7, 'ORD-102', 'NEW', 125000.00),
    (103, 8, 'ORD-103', 'PAID', 400000.00);
```

The application needs to look up an order by primary key and retrieve only four columns for display. `customer_id` exists in the table but does not need to appear in the result object for this operation.

### 5.2. Java Type Representing the Result

```java
package vn.learning.mybatis;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private String code;
    private String status;
    private BigDecimal totalAmount;

    public OrderSummary() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getCode() { return code; }
    public void setCode(String code) { this.code = code; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

`BigDecimal` fits monetary values requiring exact decimal representation in the example. `OrderSummary` is the query's result model; it is not a mandatory mirror of the entire table.

### 5.3. Mapper Interface

```java
package vn.learning.mybatis;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderSummary findById(@Param("id") long id);
}
```

`@Param("id")` names the parameter used in SQL. When a method has multiple parameters, explicit naming keeps the statement readable and avoids relying on parameter name inference from compiler metadata.

### 5.4. Explicit SQL and Mapping

Place the XML resource at `vn/learning/mybatis/OrderMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.learning.mybatis.OrderMapper">
    <resultMap id="orderSummaryMap"
               type="vn.learning.mybatis.OrderSummary"
               autoMapping="false">
        <id column="order_id" property="id"/>
        <result column="order_code" property="code"/>
        <result column="status" property="status"/>
        <result column="total_amount" property="totalAmount"/>
    </resultMap>

    <select id="findById" resultMap="orderSummaryMap">
        SELECT order_id, order_code, status, total_amount
        FROM purchase_order
        WHERE order_id = #{id}
    </select>
</mapper>
```

Relationships to read in the XML snippet:

1. `namespace` matches the fully qualified name of the Mapper interface.
2. `id="findById"` matches the method name to invoke. In this example, the statement identifier is `vn.learning.mybatis.OrderMapper.findById`.
3. `#{id}` reads the parameter named `id`.
4. `resultMap="orderSummaryMap"` selects the column-to-property conversion rules.
5. `autoMapping="false"` makes it clear that the example uses only declared mappings, without relying on guessing column names.

The `<id>` element identifies the identifier field in the mapping; it does not create a primary key or unique constraint in the database. `PRIMARY KEY` in the DDL is what guarantees `order_id` does not duplicate.

Here `resultMap` is used because `order_code` needs to map to `code` and `total_amount` to `totalAmount`. For simple queries, aliases and `resultType` can be used appropriately. You should not assume every snake_case column name automatically converts to camelCase unless the corresponding rule is configured.

### 5.5. Connecting SQL with a Session

Place the `mybatis-config.xml` resource on the classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
    PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="learning">
        <environment id="learning">
            <transactionManager type="JDBC"/>
            <dataSource type="UNPOOLED">
                <property name="driver" value="org.postgresql.Driver"/>
                <property name="url" value="${jdbc.url}"/>
                <property name="username" value="${jdbc.username}"/>
                <property name="password" value="${jdbc.password}"/>
            </dataSource>
        </environment>
    </environments>
    <mappers>
        <mapper resource="vn/learning/mybatis/OrderMapper.xml"/>
    </mappers>
</configuration>
```

The `${jdbc...}` placeholders here are configuration property variables supplied when building the factory. They are not slots for arbitrary user strings concatenated into SQL. `UNPOOLED` is used to keep the example short; a production application's connection pool configuration must be chosen separately.

The calling code below assumes three environment variables `JDBC_URL`, `JDBC_USERNAME`, and `JDBC_PASSWORD` are configured to match the sample database:

```java
package vn.learning.mybatis;

import java.io.Reader;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public class ReadOrderExample {
    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.setProperty("jdbc.url", requiredEnv("JDBC_URL"));
        properties.setProperty("jdbc.username", requiredEnv("JDBC_USERNAME"));
        properties.setProperty("jdbc.password", requiredEnv("JDBC_PASSWORD"));

        SqlSessionFactory factory;
        try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(reader, properties);
        }

        try (SqlSession session = factory.openSession()) {
            OrderMapper mapper = session.getMapper(OrderMapper.class);
            OrderSummary order = mapper.findById(101L);
            if (order == null) {
                System.out.println("Order not found");
            } else {
                System.out.println(order.getCode() + ": " + order.getTotalAmount());
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

With the sample data, order `101` maps to an object with `code` equal to `ORD-101`, `status` equal to `PAID`, and `totalAmount` equal to `250000.00`.

`SqlSessionFactory` is typically built once per application configuration and reused. A direct `SqlSession` is not shared across multiple threads; limit its lifecycle to a unit of work and close it after use. The `try`-with-resources block above ensures the session is closed even if an error occurs.

Because `findById` returns a single object, no matching row yields `null`; if the SQL returns multiple rows for such a single-row select, MyBatis throws an error instead of arbitrarily picking one row. In the example, the primary key condition guarantees at most one row.

### 5.6. Executed SQL and Parameter Data Are Two Separate Parts

At the JDBC level, the query is:

```sql
SELECT order_id, order_code, status, total_amount
FROM purchase_order
WHERE order_id = ?
```

The value `101` is bound separately to the placeholder. Whether logs display the SQL and parameters on one line or multiple lines does not change this principle.

You actively chose the table, columns, and condition. MyBatis assists by sending `101L` down to JDBC and converting the data row into `OrderSummary`.

## 6. Dynamic SQL Is Still SQL Owned by the Application

Dynamic SQL is useful when the user can filter by status or omit that filter. The developer defines the valid branches; MyBatis evaluates the conditions to produce the corresponding statement.

Add the following method to the example's `OrderMapper`; also add `import java.util.List;`:

```java
List<OrderSummary> search(
    @Param("customerId") long customerId,
    @Param("status") String status,
    @Param("limit") int limit,
    @Param("offset") int offset
);
```

Add this statement inside the existing `<mapper>` element to reuse `orderSummaryMap`:

```xml
<select id="search" resultMap="orderSummaryMap">
    SELECT order_id, order_code, status, total_amount
    FROM purchase_order
    <where>
        customer_id = #{customerId}
        <if test="status != null and status != ''">
            AND status = #{status}
        </if>
    </where>
    ORDER BY order_id ASC
    LIMIT #{limit} OFFSET #{offset}
</select>
```

With the sample data:

- `search(7L, null, 20, 0)` returns two orders `101`, `102`.
- `search(7L, "PAID", 20, 0)` returns only order `101`.
- `search(7L, "NEW", 20, 0)` returns only order `102`.

`<where>` helps assemble the `WHERE` clause and strips leading `AND`/`OR` prefixes when needed. It does not verify that business conditions are complete. In the example, the customer condition is always present; omitting the status does not turn the query into reading all customers.

The calling layer still needs to validate `limit > 0`, cap maximum page size, and require `offset >= 0`. If the API only allows customers to view their own orders, `customerId` must be derived or verified from the authenticated context; `@Param` and placeholders alone do not enforce authorization.

`ORDER BY order_id ASC` makes ordering deterministic on a unique key. Nevertheless, data changing between two reads can still affect offset-based pagination. For large datasets or different consistency requirements, appropriate pagination and transaction strategies must be considered. MyBatis does not make those choices for you.

The `LIMIT ... OFFSET ...` syntax in the example is a DBMS-specific SQL decision. MyBatis does not automatically translate this statement across all dialects.

## 7. SQL Control Comes with Safe Binding Responsibility

### 7.1. Use `#{}` for Data Values

```xml
WHERE status = #{status}
```

Under normal prepared statement execution, `#{status}` creates a JDBC parameter. A user-supplied string is treated as a value, not as a fragment of SQL syntax.

Meanwhile:

```xml
<!-- Do not accept status directly from user input this way. -->
WHERE status = '${status}'
```

`${status}` substitutes the string content directly into the statement before execution. It does not automatically escape input to make it a safe value. If the string comes from untrusted input, writing it this way can alter the query structure and create SQL injection.

### 7.2. Placeholders Cannot Replace Column Names or SQL Keywords

You should not write `ORDER BY #{sortColumn}` and expect the database to use a column name from the parameter. A placeholder represents a value, not a SQL identifier such as a column name.

When dynamic sorting is needed, map the input choice to fixed SQL fragments. For instance, with a statement having a `sortBy` parameter, you can use:

```xml
<choose>
    <when test="sortBy == 'amount'">
        ORDER BY total_amount DESC, order_id ASC
    </when>
    <otherwise>
        ORDER BY order_id ASC
    </otherwise>
</choose>
```

If applied to `search`, add `@Param("sortBy") String sortBy` to the method signature and replace the old `ORDER BY` clause with the block above. Do not place two consecutive `ORDER BY` clauses.

In this approach, the input string only selects among branches allowed by the developer. It is not inserted verbatim into SQL. This illustrates that "actively writing SQL" includes restricting which statements the application is permitted to construct.

Binding also differs from business validation: `#{limit}` passes a value via JDBC mechanics, but it does not stop a user from requesting one million records. Business constraints must still be checked at the appropriate layer.

## 8. Placing MyBatis Alongside JDBC and ORM to Understand Its Role

The comparison below refers to typical usage. An ORM can still allow native SQL; MyBatis can also be combined with SQL builders or providers. You should evaluate how a project actually uses a tool, not just the library name.

| Aspect | Raw JDBC | MyBatis as used in this lesson | ORM with entity management |
|---|---|---|---|
| Primary SQL source | Written by developer | Written by developer in XML, annotations, or providers | Usually generated from entity mappings and query APIs; custom SQL remains possible |
| Binding and result reading | Usually written manually or via helper utilities | Performed by framework per parameters and mappings | Performed by framework per mappings and management model |
| Return model | Manually chosen and mapped | Can be DTOs, values, objects, or lists | Usually tied to entities; also supports projections/DTOs |
| Modifying an object after reading | Not automatically persisted to DB | Not automatically persisted to DB | Can be detected and synchronized if the entity is managed |
| DBMS SQL adaptation | Handled manually | Handled manually for written SQL | Partly handled by ORM/dialect; native SQL still requires review |

An important difference is that MyBatis does not provide entity lifecycle management and automatic change detection like an ORM persistence context. For example:

```java
OrderSummary order = mapper.findById(101L);
if (order != null) {
    order.setStatus("CANCELLED");
}
```

The snippet above only modifies the Java object in memory. It does not automatically generate an `UPDATE` statement. To write to the database, the application must invoke the appropriate write operation and complete the transaction.

Similarly, declaring relationships in `resultMap` describes how to assemble results. It does not automatically turn modifying a child list into a cascade of insert/update/delete operations like an ORM.

Therefore, a practical selection criterion is: does the team want to actively own and maintain SQL for each data access need? If yes, MyBatis provides mechanisms to do so in an organized way. If most of the work relies on entity management and change synchronization, that need should be evaluated separately before choosing a tool.

## 9. A SQL Statement Does Not Define the Entire Transaction

A properly written `UPDATE` statement is not enough to guarantee the entire business operation is correct. Consider the requirement to transition an order only from `NEW` to `PAID`.

Add to the Mapper:

```java
int markPaid(@Param("id") long id);
```

Add the statement to the same XML:

```xml
<update id="markPaid">
    UPDATE purchase_order
    SET status = 'PAID'
    WHERE order_id = #{id}
      AND status = 'NEW'
</update>
```

The `status = 'NEW'` condition sits directly in the update operation, avoiding checking the status in Java and then updating unconditionally afterward. This is SQL control with direct impact on business correctness.

With the direct JDBC setup in the example, you can invoke:

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        OrderMapper mapper = session.getMapper(OrderMapper.class);
        int changed = mapper.markPaid(102L);
        if (changed != 1) {
            throw new IllegalStateException("Cannot transition order to PAID");
        }
        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

The `factory` variable is the `SqlSessionFactory` built in the previous example. With a regular executor and the sample data, a valid transition of order `102` updates one row. A result of `0` may mean the order does not exist or its status is no longer `NEW`; looking only at the row count cannot tell for sure which cause occurred.

If switching to a batch executor, do not keep the assumption that the immediate return value from each Mapper call is the final executed row count. Evaluating results must take batch flush timing and actual execution outcomes into account.

If the business operation also records payment and history, the application must determine which operations belong in the same transaction. What the transaction spans, which isolation level is used, and how conflicts are handled are decisions of application and database design.

When integrating Spring Boot with Spring transaction management, boundaries are typically placed at the service layer, such as via `@Transactional` with proper configuration. In that setup, use the integrated session mechanism rather than opening another session manually and committing independently within the same business flow.

## 10. What MyBatis Supports but Does Not Solve Automatically

### Data Type Mapping

TypeHandlers connect Java types with JDBC types, such as reading/writing decimal values or custom domain types. TypeHandlers do not replace SQL conditions or business validation. Mismatched type mappings can still cause errors or loss of data semantics.

### Relationships and Query Counts

A result object with a child list can be built from a join query or from additional queries. If additional queries are used per parent row, the total number of database accesses can grow with the number of parent rows, commonly called the N+1 problem. A Mapper method returning "all needed data" does not guarantee only one query ran underneath.

### Caching and Data Changes

MyBatis has a session-scoped cache and configurable second-level caching. Scope, configuration, write operations, and how data is modified affect read results. Do not enable caching and assume all changes from other applications are reflected immediately. Conversely, seeing a Mapper call is not enough to conclude the database was queried again.

### Batching and Execution Timing

Batching reduces some overhead for many suitable operations, but changes when statements are sent and when errors are received. It does not automatically create a safe transaction policy, does not turn an invalid set of operations into valid ones, and is not guaranteed to be faster in every scenario.

### Framework Integration

Spring Boot can help configure data sources, discover Mappers, and coordinate transactions. Those conveniences do not make SQL schema-independent. Renaming columns, changing data types, or switching DBMS can still require updating statements, mappings, and tests.

### Optimization and Testing

MyBatis does not automatically add needed indexes or prove a query correct. The development team still needs to test empty data, `null` values, multiple rows, constraint violations, update outcomes, rollbacks, and query plans in real contexts.

## 11. Scenarios Where a SQL Mapper Clearly Shows Its Value

### Reporting Screens with Specific SQL

A revenue report may need to join multiple tables, filter by business rules, and aggregate by group. The team wants to review the exact SQL along with its execution plan. MyBatis helps bind that query to a dedicated reporting DTO without forcing the DTO to model all relationships of the source tables.

### Working with an Existing Schema

Systems often have column names and table structures inherited from historical development. `resultMap` helps decouple column names from Java property names. However, this is an explicit mapping that requires maintenance: when the schema changes, the mapping contract must be re-verified.

### Conditional Write Operations

An operation needs to update only when a version or status still matches. Explicit SQL can express that rule right in the statement. The application still has to handle the case where zero rows are updated and decide how to respond or retry.

In all three scenarios, the value comes from controlling the statements while cutting repetitive JDBC code. The corresponding cost is having to organize, review, test, and maintain SQL as a key part of the codebase.

## 12. Misconceptions That Easily Lead to Poor Design

| Misconception | More accurate understanding |
|---|---|
| "Using Mappers means no need to learn SQL." | SQL is the part the developer actively designs; MyBatis assists with execution and mapping. |
| "MyBatis only turns column names into property names." | It also binds methods to statements, handles parameters, and coordinates execution via JDBC. |
| "Everything can be passed into `#{}`." | Binding is for values; table names, column names, and keywords must be built from controlled SQL choices. |
| "Hand-written SQL is definitely faster than ORM." | Performance depends on statements, plans, round trips, data, and many operational factors. |
| "Dynamic SQL automatically prevents missing-condition queries." | Branches can still produce overly broad SQL if the author does not guard mandatory conditions. |
| "Changing a property then committing updates the DB." | An explicit write operation is required; commit does not generate an `UPDATE` from POJO changes. |
| "One Mapper method always equals one DB round trip." | Caching, nested-select mappings, and batching can make that relationship different. |
| "The framework handles transactions so the service doesn't need boundary design." | The framework executes per configuration; the application must determine which operations must be atomic. |

## 13. Self-Check on How to Read a Mapper

When encountering a data access method, trace the following questions:

1. Which statement is invoked, and in which namespace does it reside?
2. Which parts of the SQL are fixed, and which branches depend on parameters?
3. Are input values bound or interpolated as raw text?
4. Which columns are in the result, and which Java types do they map to?
5. How are empty results, multiple rows, or zero updated rows handled?
6. Could one call trigger additional queries, use a cache, or wait for a batch flush?
7. Who opens/closes the session, and who is responsible for commit/rollback?
8. What needs to be observed or tested to know the SQL is correct and meets performance goals?

Applying this to the lesson's `findById`: the statement has a clear identifier, the SQL selects four columns by primary key, `id` is bound, `resultMap` builds `OrderSummary`, not found returns `null`, and the session is managed by the `try` block. The SQL together with the schema shows the query's intent; the execution plan and real data reveal its cost.

That is the core skill when working with MyBatis: seamlessly reading the contract across the Java method, parameters, SQL statement, returned data, and the unit of work containing the operation.
