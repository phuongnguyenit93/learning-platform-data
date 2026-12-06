# Data Flow from a Mapper Method to the Database and Java Results

When calling a Mapper method, Java code looks as if it is calling an ordinary object. However, the Mapper object is typically a proxy created by MyBatis. The proxy translates that call into an operation on `SqlSession`; MyBatis locates the registered statement, prepares the SQL and parameters for JDBC, and converts the returned data into Java values.

Understanding this flow helps answer practical questions: why the method name must match the XML statement, where `#{...}` gets its values from, when `TypeHandler` runs, why a column has data yet the Java property is `null`, and why one Mapper call does not always mean one database access.

## 1. Overall Model

In this lesson, the main flow is a `SELECT` query using Mapper XML and a JDBC `PreparedStatement`. Variations such as caching, batching, and Spring-managed transactions will be slotted into their proper places once the basic flow is clear.

```mermaid
flowchart TD
    A[Service calls Mapper method] --> B[Mapper proxy]
    B --> C[SqlSession]
    C --> D[MappedStatement and Executor]
    D --> E[Prepare SQL, BoundSql, and parameters]
    E --> F{Matching cached result?}
    F -->|Yes| L[Java result]
    F -->|No| G[StatementHandler creates JDBC Statement]
    G --> H[ParameterHandler uses TypeHandler to bind values]
    H --> I[JDBC Driver executes SQL on database]
    I --> J[ResultSet or affected row count]
    J --> K[ResultSetHandler uses resultMap and TypeHandler]
    K --> L
    L --> M[Mapper returns value to Service]
```

This is a responsibility diagram for learning and troubleshooting, not a transcript of every internal call. For instance, constructing `BoundSql` and cache keys may happen inside executor classes; for `INSERT`, `UPDATE`, and `DELETE`, the output is typically an affected row count and therefore does not go through `ResultSet` mapping like a regular query.

| Component | Role in the flow |
|---|---|
| `SqlSessionFactory` | Built from configuration and used to create `SqlSession`. Typically shared across the application. |
| Mapper proxy | Intercepts interface calls and links Java methods to corresponding MyBatis operations. |
| `SqlSession` | Provides read/write operations and manages the working scope with MyBatis. |
| `MappedStatement` | Describes a registered statement: identifier, operation type, SQL source, result mapping, and options. |
| `Executor` | Coordinates queries/updates, caching, and execution through JDBC. |
| `BoundSql` | Holds the SQL for the current invocation, parameter mappings list, and additional parameters if any. |
| `StatementHandler` | Prepares and executes the appropriate JDBC statement. |
| `ParameterHandler` | Extracts input values and binds them into the statement using `TypeHandler`s. |
| `ResultSetHandler` | Reads JDBC results and builds Java results per mapping configuration. |
| `TypeHandler` | Converts values between Java types and JDBC type reading/writing. |

MyBatis coordinates these steps, yet the developer still actively writes the SQL. The database remains responsible for parsing SQL, checking constraints, choosing execution plans, and processing data.

## 2. End-to-End Example: Finding Accounts by Tenant and Minimum Balance

Suppose an application needs to find active accounts for a tenant that have at least a given minimum balance. The example uses Java, MyBatis 3, the PostgreSQL JDBC driver, and omits Spring to make the `SqlSession` lifecycle explicit.

Java classes reside in package `vn.example.mybatis`. Two configuration resources required on the classpath are `mybatis-config.xml` and `mybatis/AccountMapper.xml`. The database must be created beforehand; the SQL below prepares the table and sample data in that database.

### 2.1. Table and Sample Data

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    balance NUMERIC(15, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);

INSERT INTO accounts (id, tenant_id, display_name, balance, status)
VALUES
    (101, 7, 'Mai', 150.00, 'ACTIVE'),
    (102, 7, 'Lan', 95.00, 'ACTIVE'),
    (103, 8, 'Nam', 300.00, 'ACTIVE'),
    (104, 7, 'An', 500.00, 'INACTIVE'),
    (105, 7, 'Binh', 220.00, 'ACTIVE');
```

The `tenant_id` condition is part of the business SQL in the example. MyBatis does not automatically infer tenant data isolation solely from a Java parameter.

### 2.2. Java Result Object

```java
package vn.example.mybatis;

import java.math.BigDecimal;

public class Account {
    private Long id;
    private String displayName;
    private BigDecimal balance;

    public Account() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public BigDecimal getBalance() {
        return balance;
    }

    public void setBalance(BigDecimal balance) {
        this.balance = balance;
    }
}
```

This class has a no-arg constructor and setters so the example uses JavaBean mapping. MyBatis also supports constructor mapping when declared appropriately, though it is not needed in the current flow.

### 2.3. Mapper Interface

```java
package vn.example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    List<Account> findActiveAccounts(
        @Param("tenantId") Long tenantId,
        @Param("minBalance") BigDecimal minBalance
    );
}
```

`@Param` explicitly names each input. That lets the XML use `#{tenantId}` and `#{minBalance}` without depending on how parameter names are retained during Java compilation.

### 2.4. Mapper XML

Contents of resource `mybatis/AccountMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.mybatis.AccountMapper">

    <resultMap id="accountResult"
               type="vn.example.mybatis.Account"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="displayName" column="display_name"/>
        <result property="balance" column="balance"/>
    </resultMap>

    <select id="findActiveAccounts" resultMap="accountResult">
        SELECT id, display_name, balance
        FROM accounts
        WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
          AND status = 'ACTIVE'
          AND balance >= #{minBalance, jdbcType=DECIMAL}
        ORDER BY id
    </select>

</mapper>
```

`namespace` is the fully qualified name of the Mapper interface. The statement `id` is the method name. The complete statement identifier is:

```text
vn.example.mybatis.AccountMapper.findActiveAccounts
```

`resultMap="accountResult"` references the description of how to construct `Account`. Setting `autoMapping="false"` ensures the example uses only mappings explicitly declared in `resultMap`.

For a method with multiple arguments named via `@Param`, this example does not declare `parameterType`: MyBatis receives the call's parameter structure and resolves values by name. `parameterType` is also not a place to list all parameter types of a method in sequence.

### 2.5. Configuration and Java Invocation

Contents of resource `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="learning">
        <environment id="learning">
            <transactionManager type="JDBC"/>
            <dataSource type="POOLED">
                <property name="driver" value="org.postgresql.Driver"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="mybatis/AccountMapper.xml"/>
    </mappers>
</configuration>
```

The `${db.url}`, `${db.username}`, and `${db.password}` expressions here are configuration property references resolved when building the factory. They differ in context from `${...}` used to inject text into SQL statements, which is explained later.

The application needs the MyBatis library and PostgreSQL JDBC driver on the classpath. Before running, set `DB_URL`, `DB_USERNAME`, and `DB_PASSWORD` according to the prepared database; for example, `DB_URL` has the form `jdbc:postgresql://localhost:5432/learning`.

```java
package vn.example.mybatis;

import java.io.Reader;
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public class Demo {
    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.setProperty("db.url", requiredEnv("DB_URL"));
        properties.setProperty("db.username", requiredEnv("DB_USERNAME"));
        properties.setProperty("db.password", requiredEnv("DB_PASSWORD"));

        SqlSessionFactory factory;
        try (Reader reader =
                 Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder()
                .build(reader, "learning", properties);
        }

        try (SqlSession session = factory.openSession()) {
            AccountMapper mapper = session.getMapper(AccountMapper.class);

            List<Account> accounts = mapper.findActiveAccounts(
                7L, new BigDecimal("100.00")
            );

            for (Account account : accounts) {
                System.out.printf("%d | %s | %s%n",
                    account.getId(),
                    account.getDisplayName(),
                    account.getBalance().toPlainString());
            }
        }
    }

    private static String requiredEnv(String name) {
        return Objects.requireNonNull(
            System.getenv(name), "Missing environment variable: " + name
        );
    }
}
```

With the sample data, the output is:

```text
101 | Mai | 150.00
105 | Binh | 220.00
```

This is a read flow, so the example does not need `commit()` to save changes. The data table must exist before running `Demo`; building `SqlSessionFactory` does not automatically create tables and does not run the data-preparation SQL snippet above.

## 3. Before the Call: Configuration Becomes Registered Definitions

When building `SqlSessionFactory`, MyBatis reads the configuration and registered Mappers. For the example above, it learns:

- The JDBC connection source and how transactions are managed.
- The `vn.example.mybatis.AccountMapper` interface.
- The `vn.example.mybatis.AccountMapper.findActiveAccounts` statement.
- The statement's SQL source and the `accountResult` mapping.

These definitions are kept inside the `Configuration` object used by the factory. The entire XML file is not reopened and reparsed on every Mapper call.

Two phases must be distinguished:

| Phase | Main work |
|---|---|
| Factory initialization | Read resources, register Mappers, statements, and mapping configurations. |
| Each Mapper call | Receive parameter values, prepare SQL for the call, check cache when applicable, execute, and return results. |

Successfully building the factory also does not mean every query matches the actual database schema. Some issues, such as a nonexistent column name, only surface when the SQL is sent to the database.

In real applications, the factory usually has a long lifecycle. By contrast, a typical `SqlSession` should be short-scoped, tied to a unit of work, and not arbitrarily shared across threads.

## 4. Step 1: Mapper Proxy Receives the Java Call

The call:

```java
mapper.findActiveAccounts(7L, new BigDecimal("100.00"));
```

does not require you to write an `AccountMapperImpl` class. For regular Mapper methods like in the example, MyBatis's proxy intercepts the call and determines:

1. Which statement needs to be executed.
2. Under what names the Java arguments are exposed to the SQL.
3. Whether the result should be returned as a single value, a list, or another form.

Because there are two `@Param` annotations, the input can be pictured as the following lookup structure:

```text
{
  tenantId: Long(7),
  minBalance: BigDecimal("100.00")
}
```

This is a conceptual model for understanding parameter lookup, not JSON sent to the database. Internally, MyBatis may also provide conventional parameter names; Mapper code should stick to the explicit names chosen with `@Param`.

If a method takes a single JavaBean, expressions like `#{tenantId}` normally look up the corresponding property on that object. With a parameter named `@Param("filter")`, the path can be `#{filter.tenantId}`. Names in SQL must match the actual structure provided by the call.

### Linking Methods to Statements

In the example, MyBatis looks up the statement by interface name and method name. If the XML contains `id="findAccounts"` while the method is `findActiveAccounts`, the call does not guess which SQL to use.

You also should not overload multiple methods with the same name and different parameter lists expecting XML to distinguish them by Java signature. Statement identifiers do not include the full parameter signature. Use method names that clearly express distinct queries.

## 5. Step 2: SqlSession and Executor Coordinate the Operation

The proxy translates the call into the corresponding operation on `SqlSession`. With a `List<Account>` return type, MyBatis takes the multi-result query branch, conceptually equivalent to:

```java
session.selectList(
    "vn.example.mybatis.AccountMapper.findActiveAccounts",
    parameters
);
```

`parameters` here refers to the input structure explained above, not an extra variable in `Demo`.

`SqlSession` uses `MappedStatement` to know which query to run. `Executor` coordinates execution, including connection usage, caching, and statement handlers.

In standard configuration, the default executor is `SIMPLE`. MyBatis also has `REUSE` and `BATCH` to alter statement reuse or batch write operations. Choosing an executor does not change the rule that parameter names and result mappings must be accurate.

### When Is the Connection Used?

`openSession()` creates a MyBatis session. In typical JDBC configuration, the connection may be acquired only when actually needed to work with JDBC, rather than necessarily at session creation time. You should not deduce that the number of sessions created always equals the number of new physical connections immediately opened.

In the example, `POOLED` manages a connection pool. Closing the session releases resources owned by the session and returns the connection to the pool per its mechanism, not necessarily closing the physical connection to PostgreSQL right away.

## 6. Step 3: Building SQL and BoundSql for the Current Call

Once associated with `MappedStatement`, the inputs are used to prepare the executed SQL. With dynamic SQL, elements such as `<if>`, `<choose>`, and `<foreach>` can change the content or parameter count of each invocation.

The current example has no dynamic SQL branches. With a JDBC `PreparedStatement`, the two `#{...}` expressions become two parameter placeholders:

```sql
SELECT id, display_name, balance
FROM accounts
WHERE tenant_id = ?
  AND status = 'ACTIVE'
  AND balance >= ?
ORDER BY id
```

You can picture the call's `BoundSql` containing:

```text
SQL: the SQL statement with two ? markers above
Parameter mappings:
  1 -> tenantId, jdbcType BIGINT
  2 -> minBalance, jdbcType DECIMAL
Parameter values: retrieved from the call's input
```

More precisely, `BoundSql` stores the SQL and parameter mappings, along with additional parameters when needed; `ParameterHandler` uses that metadata and the parameter object to extract values. Do not think of `BoundSql` merely as a SQL string with all values already interpolated.

### Dynamic SQL Can Even Change the Number of Question Marks

If skipping the balance filter is supported later, the condition can be written as:

```xml
<if test="minBalance != null">
    AND balance >= #{minBalance, jdbcType=DECIMAL}
</if>
```

When `minBalance` is `null`, that branch is omitted from the SQL; the corresponding parameter slot disappears as well. If you keep the original SQL and pass `null`, a comparison with `NULL` does not automatically turn into "skip the filter." Achieving that meaning requires expressing it in SQL or suitable dynamic SQL.

### Distinguishing `#{...}` and `${...}` in SQL

| Syntax | How it is processed in SQL | Meaning |
|---|---|---|
| `#{minBalance}` | Creates a JDBC parameter slot and binds the value separately. | Use for input data. |
| `${columnName}` | Interpolates text directly into SQL. | Use only when changing SQL structure is genuinely needed and values are strictly controlled. |

You cannot use `ORDER BY #{columnName}` to substitute a column name in the usual way: a parameter value does not become a SQL identifier. If users need to pick a sort column, map their choice to an allowlist of column names or fixed SQL branches; never interpolate arbitrary input text directly.

## 7. Step 4: Binding Java Parameters into the JDBC Statement

On the non-cached branch, `StatementHandler` prepares the JDBC statement. With this query's default statement type, it is a `PreparedStatement`.

Next, `ParameterHandler` extracts values in order according to the parameter mappings. The matching `TypeHandler` writes each value into JDBC:

| JDBC position | Parameter name | Java value | Typical action |
|---|---|---|---|
| 1 | `tenantId` | `Long` with value `7` | `setLong(1, 7L)` |
| 2 | `minBalance` | `BigDecimal("100.00")` | `setBigDecimal(2, value)` |

JDBC parameter indices start at `1`. Binding order follows placeholder order in the assembled SQL, not the iteration order of an arbitrary `Map`.

`jdbcType` in XML describes the JDBC type during parameter binding. It is especially useful when a value is `null`, because JDBC may need to know the type to call `setNull`. The Java type, JDBC type, and `TypeHandler` must align with the column's semantics; declaring `jdbcType` does not replace designing proper data types.

With `PreparedStatement`, the SQL and parameter values are supplied via separate JDBC calls. Log lines showing "full SQL with values" may simply be how a logging tool renders them for observation, not proof that MyBatis concatenated the SQL string that way. Whether the driver or server reuses execution plans also depends on the DBMS and configuration; do not infer it solely from the presence of `PreparedStatement`.

## 8. Step 5: JDBC Driver Sends the Operation to the Database

After the statement is prepared and parameters are bound, MyBatis calls the JDBC execution API. The driver handles communication over PostgreSQL's protocol. The database runs the query within the current connection and transaction context.

With the sample data, the SQL filters by three conditions:

- `tenant_id = 7` excludes account `103` belonging to another tenant.
- `status = 'ACTIVE'` excludes inactive account `104`.
- `balance >= 100.00` excludes account `102` with balance `95.00`.

The two remaining rows are `101` and `105`, ordered by `id` because of `ORDER BY id`. Without an `ORDER BY`, do not rely on whatever incidental row order the database returns.

At this point, the JDBC result is not yet a `List<Account>`. The query result is a `ResultSet` that MyBatis's mapping components read next.

## 9. Step 6: From ResultSet to Java Objects

With the flat mapping in the example, `ResultSetHandler` reads each row and applies `accountResult`:

| JDBC column label | Java property | Value in first row |
|---|---|---|
| `id` | `id` | `Long(101)` |
| `display_name` | `displayName` | `"Mai"` |
| `balance` | `balance` | `BigDecimal("150.00")` |

MyBatis uses `TypeHandler`s to read JDBC values into matching Java types, instantiates `Account`, and populates the declared properties. In the JavaBean mapping here, the no-arg constructor and setters complete that step.

The `<id>` element marks the identifier property in the result mapping. It is particularly helpful when mapping relationships and collapsing multiple rows; it does not create a primary key constraint in the database.

### Why Is resultMap Needed?

The column name `display_name` differs from the property name `displayName`. `resultMap` connects them explicitly, so the example does not rely on enabling automatic underscore-to-camelCase conversion.

Simple queries can use `resultType` together with column aliases or auto-mapping settings. When using `resultType` for a query returning a list, that type is the element type, such as `Account`, not `List`. A statement generally chooses either `resultMap` or `resultType` to describe its result; there is no need to declare both for this same example.

### Not Every Row Corresponds to a New Root Object

In the flat example, two rows produce two `Account` elements. When joins and nested `resultMap`s with `association` or `collection` are involved, multiple rows can be collapsed into a single root object with child objects. Thus, the rule "one row always equals one returned object" holds only for suitable mappings, not as a general rule for all MyBatis queries.

### Return Value Shape Is Also a Contract

| Mapper method type | Typical query behavior |
|---|---|
| `List<Account>` | Returns a list; if no results match, returns an empty list. |
| `Account` | Expects at most one result; none returns `null`, more than one throws an error. |
| Scalar types like `Long` | Maps a scalar value matching the SQL; must account for possible `null`. |

A method returning `Account` does not automatically take the first row if the query returns multiple results. To fetch one row by a specific rule, express that rule in SQL, including ordering when needed.

Also distinguish no rows from one row containing `NULL`. For example, `COUNT(*)` usually returns one row with value `0` when no records match; `SUM(...)` can return one row with `NULL`. Picking a primitive Java type for a potentially `null` result adds risk when returning results.

## 10. Step 7: Returning Results and Ending the Scope

Results travel back through `Executor`, `SqlSession`, and the Mapper proxy to the calling code. In the current example, the application receives a fully materialized `List<Account>` and can iterate over it after the query completes.

These are ordinary Java objects. Modifying `account.setBalance(...)` does not automatically create an `UPDATE` statement. To persist changes, an explicit SQL write operation and an appropriate transaction boundary are required.

After the example's `try` block finishes, `SqlSession` is closed. This resource-closing principle does not mean every result type can be used arbitrarily after closing the session: streaming `Cursor`s and lazy-loaded properties, if configured, have different lifecycle requirements than the fully read list in the example.

### If the Operation Is INSERT, UPDATE, or DELETE

The input flow still covers statement lookup, SQL preparation, parameter binding, and JDBC execution. The output is usually the affected row count, which is then converted to the Mapper method's return type.

For normally executed write operations, a method returning `int` usually represents the affected row count. That number is not the newly generated primary key value. When generated keys are appropriately configured, the key can be written into the property specified by `keyProperty` on the parameter object.

In `BATCH` mode, write operations may be queued and executed only on flush; you should not treat the immediate return value as the final actual row count. Batch results and error timing must be evaluated at flush or commit time.

## 11. Where Do Transactions Sit in the Flow?

Transactions tie into execution through the JDBC connection or the transaction management mechanism configured by the application. A single Mapper call does not equal a complete business transaction.

For instance, transferring balance between two accounts requires two update statements in the same transaction. If each statement uses an independent self-managed session and commits separately, the first operation may be saved even if the second fails.

With a self-managed `SqlSession` and `transactionManager type="JDBC"`:

- `factory.openSession()` disables auto-commit by default.
- Multiple Mapper calls in the same session can participate in one JDBC transaction.
- After successful writes, call `session.commit()` at the appropriate unit-of-work boundary.
- When write work fails, perform rollback and close the session within the proper scope.
- Do not treat closing the session as a substitute for committing successful work.

When MyBatis is properly integrated with Spring, transactions are typically managed by Spring, such as via `@Transactional`. Mappers are used through the integration infrastructure; `SqlSessionTemplate` manages session usage according to the transaction context. In that setup, do not bring manual `commit()`, `rollback()`, and `close()` session calls from plain MyBatis examples onto Spring-managed Mappers.

A Mapper call returning successfully only indicates that the corresponding operation finished according to the mechanism in use. With an uncommitted transaction or an unflushed batch, you cannot conclude all changes are durably persisted merely because the method returned.

## 12. Caching Can Short-Circuit the Path to JDBC

One more branch must be added to the model: a valid query call can return cached results without sending new SQL to the database.

### SqlSession Local Cache

Under typical default settings, the local cache is session-scoped. Two queries matching in statement identifier, SQL, parameter values, and relevant cache-key components can reuse results within the same session while still valid.

Consequently, calling the same method twice does not guarantee two JDBC query executions. Caching is not keyed solely on method name: changing `tenantId` or `minBalance` produces a different key. This scope can also be configured to `STATEMENT` via `localCacheScope`.

Results in the local cache can be reused as object references. You should not mutate result objects arbitrarily and expect the next query in the same session to definitely re-read fresh state from the database.

### Namespace-Level Second-Level Cache

Second-level cache must be declared or referenced for the corresponding namespace and is subject to configuration, transaction, flush, and invalidation rules. It does not appear automatically on every Mapper just because the application uses MyBatis. This example contains neither `<cache/>` nor `<cache-ref>`, so second-level caching is not configured for the Mapper.

When diagnosing stale data, check both cache scope, transaction boundaries, and how data is updated. Do not jump to the conclusion that the database never executed just because the application returned the same value again.

## 13. Placing Observation Points Right Where Errors Happen

The table below connects symptoms to the stage to inspect. This guides investigation; you still need to read the full exception cause chain.

| Symptom | Related stage | First check |
|---|---|---|
| Cannot retrieve Mapper | Registration and initialization | Are the Mapper interface and resource properly registered? |
| `Invalid bound statement` | Linking method to statement | `namespace`, `id`, resource path, and Mapper loading config. |
| Parameter name not found | Input handling | Do `@Param` names, property paths, and names in `#{...}` match? |
| SQL syntax error or missing table/column | JDBC and database | Actual SQL after dynamic processing, schema, object names, and dialect. |
| Cannot bind value or type conversion error | Parameter binding | Actual value, Java type, `jdbcType`, `TypeHandler`, and column type. |
| `displayName` is `null` despite data existing | Result mapping | Returned column label, `resultMap`, property name, and object instantiation. |
| Method returns one object but query yields multiple rows | Result contract | Filter conditions, uniqueness, and Mapper return type. |
| Called twice but only one SQL query observed | Cache branch | Same session and same inputs; is the cache still valid? |
| Update finished yet another session doesn't see it | Transaction or batch | Was flush/commit performed on time; how do isolation level and cache affect visibility? |
| One query produces many extra sub-queries | Relationship mapping | Are nested selects or lazy loading triggering extra loads for related data? |

When reading logs, separate at least three pieces of information: statement identifier, SQL with placeholders, and parameter values in exact order. Only then compare row counts and mapped data. Do not lump all issues into a generic statement like "Mapper doesn't work." Only log or share parameter values within boundaries appropriate for the application's data.

## 14. Self-Check on Reading the Data Flow

Use the lesson's example to answer:

1. Why does the XML use `#{tenantId}` instead of relying on argument names retained by the Java compiler?
2. If `namespace` is right yet `id` changes to `findAccounts`, does the error happen before or after the database executes SQL?
3. What converts `BigDecimal("100.00")` into the JDBC value for the second parameter position?
4. Why does the `display_name` column end up in the `displayName` property even though the example does not enable automatic camelCase mapping?
5. If the same session calls the query again with the same inputs, why shouldn't you assume another SQL statement will be sent?
6. If you modify the balance on an `Account` in the list, what is still missing to update the table?

Reference answers:

1. `@Param("tenantId")` publishes the name used when looking up input values.
2. The error linking the method to the statement occurs before the SQL-sending step for that call.
3. `ParameterHandler` selects and uses the matching `TypeHandler` to bind the value to the JDBC statement.
4. `resultMap` explicitly declared `column="display_name"` and `property="displayName"`.
5. The local cache can return the result when the query key matches and the cache remains valid.
6. An explicitly invoked write statement and proper transaction management are needed; Java objects do not track changes to emit SQL.

When reading a new Mapper, trace in order: method and inputs → statement identifier → SQL and parameter slots → JDBC and transaction → result columns → Java mapping → return value shape. This sequence clarifies each component's responsibility while preserving the active SQL writing and optimization capability that MyBatis targets.
