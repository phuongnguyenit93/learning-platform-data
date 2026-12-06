# Verifying SQL, Parameters, and Returned Data of the Minimal Flow

## 1. What Must the Minimal Flow Prove?

An application starting without errors does not prove a Mapper call works properly. XML might have loaded while the SQL queries the wrong table, parameters sit in swapped positions, or result columns fail to populate the intended Java properties.

In the **Setup** chapter of the **MYBATIS** module, verifying the minimal flow means testing a small yet complete path: invoke Mapper, generate SQL, bind JDBC parameters, execute against predetermined data, and compare Java results.

MyBatis lets the application actively write SQL and map parameters and results consistently. Because the application owns the SQL, verification must cover both the statement and the mapping, rather than merely checking that a non-`null` object came back.

This lesson centers on three questions:

1. **SQL:** which statement actually runs and are query predicates correct?
2. **Parameters:** which values bind to each placeholder, and with what data types?
3. **Results:** which rows are selected and how does each column populate Java properties?

```mermaid
flowchart LR
    A[Predetermined sample data] --> B[Test database]
    C[Mapper call with fixed input] --> D[SQL and parameter mapping]
    D --> E[JDBC execution]
    B --> E
    E --> F[ResultSet]
    F --> G[Java object]
    G --> H[Compare each expected value]
```

## 2. Choosing a Small Query with High Verification Value

Use a query finding a customer by email and active status. This example is small enough to inspect yet still tests:

- Two parameters with different names and types.
- String values bound via `#{...}`.
- Whether the status filter actually takes effect.
- Mapping column `display_name` to `displayName`.
- Accurate reading of Vietnamese strings.
- Distinguishing SQL `NULL` values from missing rows.

The example uses plain MyBatis and in-memory H2 to illustrate a self-contained execution path. Required dependencies are MyBatis and the H2 JDBC driver, with versions managed by your project.

When the deployment target is PostgreSQL, MySQL, or another DBMS, run additional checks on that DBMS. H2 verifies the basic path; it does not prove every syntax detail and behavior of the production database are equivalent.

## 3. Preparing Data with Unambiguous Expected Results

Illustrative schema:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    display_name VARCHAR(100),
    active BOOLEAN NOT NULL
);

INSERT INTO customer (id, email, display_name, active)
VALUES (101, 'lan@example.test', 'Lan Nguyễn', TRUE);

INSERT INTO customer (id, email, display_name, active)
VALUES (102, 'minh@example.test', 'Minh Trần', FALSE);

INSERT INTO customer (id, email, display_name, active)
VALUES (103, 'an@example.test', NULL, TRUE);
```

Expected results table:

| Input Email | Input Active | Expected Result |
| --- | --- | --- |
| `lan@example.test` | `true` | Customer `101`, name `Lan Nguyễn`, active `true` |
| `lan@example.test` | `false` | No rows |
| `minh@example.test` | `false` | Customer `102`, name `Minh Trần`, active `false` |
| `an@example.test` | `true` | Customer `103`, `displayName=null` |
| `missing@example.test` | `true` | No rows |
| `x' OR '1'='1` | `true` | No rows; input remains a string value |

Data is chosen to expose defects, not merely produce one passing case. If there were only one active row, noticing that SQL forgot the `active` predicate would be hard.

The `UNIQUE(email)` constraint gives a clear contract for returning a single customer. Do not add `LIMIT 1` merely to mask a query that might unexpectedly return multiple rows.

## 4. Declaring the Result Object and Mapper

### 4.1. Java Object

```java
package com.example.domain;

public class Customer {
    private Long id;
    private String email;
    private String displayName;
    private Boolean active;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

The class declares no custom constructor, so it has a default no-arg constructor. Setters let MyBatis assign values in the example's JavaBean model.

Using `Long` and `Boolean` lets checks observe `null` if a property fails to map, rather than accidentally accepting primitive defaults like `0` or `false`.

### 4.2. Mapper Interface

```java
package com.example.persistence;

import com.example.domain.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findByEmailAndActive(
        @Param("email") String email,
        @Param("active") boolean active
    );
}
```

Both `@Param` annotations establish the names used in XML. Thus, `#{email}` and `#{active}` do not depend on whether parameter names are retained in bytecode by compiler flags.

### 4.3. Mapper XML

Place the resource at `mapper/CustomerMapper.xml` from the classpath root:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <resultMap id="customerResult"
             type="com.example.domain.Customer"
             autoMapping="false">
    <id property="id" column="id"/>
    <result property="email" column="email"/>
    <result property="displayName" column="display_name"/>
    <result property="active" column="active"/>
  </resultMap>

  <select id="findByEmailAndActive" resultMap="customerResult">
    SELECT id, email, display_name, active
    FROM customer
    WHERE email = #{email, jdbcType=VARCHAR}
      AND active = #{active, jdbcType=BOOLEAN}
  </select>
</mapper>
```

The example uses an explicit `resultMap` and disables auto-mapping specifically for this map. Consequently, if mapping a property is omitted, value checks catch it directly without another automatic rule compensating.

Specifying `jdbcType` expresses the intended JDBC type in this example. It does not replace choosing the right Java type or a custom `TypeHandler` when the domain requires special conversion rules.

The full statement has identifier:

```text
com.example.persistence.CustomerMapper.findByEmailAndActive
```

Check the namespace, method name, and statement `id` together when a call fails to find matching SQL.

## 5. Configuring the Verification Flow and Enabling SQL Logging

Resource `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="logImpl" value="STDOUT_LOGGING"/>
    <setting name="localCacheScope" value="STATEMENT"/>
  </settings>

  <environments default="verification">
    <environment id="verification">
      <transactionManager type="JDBC"/>
      <dataSource type="UNPOOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:minimal_flow;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/CustomerMapper.xml"/>
  </mappers>
</configuration>
```

`STDOUT_LOGGING` enables observation in this illustrative program without extra logging backend configuration. In real applications, use your project's logging system and enable verbose levels only where needed.

`localCacheScope=STATEMENT` limits local cache reuse across independent queries in the example. The Mapper also declares no second-level cache. The aim is keeping the path to JDBC easy to observe, not suggesting you alter cache settings across a production application.

H2 credentials and empty password apply solely to this lesson's in-memory database. Do not treat them as an authentication template for an exposed database.

## 6. Reading Logs Across Three Layers of Evidence

Given the call:

```java
mapper.findByEmailAndActive("lan@example.test", true);
```

Logs may appear in this illustrative form; exact formatting depends on the logging backend and driver:

```text
==> Preparing: SELECT id, email, display_name, active FROM customer WHERE email = ? AND active = ?
==> Parameters: lan@example.test(String), true(Boolean)
<== Columns: ID, EMAIL, DISPLAY_NAME, ACTIVE
<== Row: 101, lan@example.test, Lan Nguyễn, TRUE
<== Total: 1
```

### 6.1. Preparing: SQL Structure

The `Preparing` line shows the prepared SQL. Check:

- Is the right table queried?
- Are all columns needed for the result object selected?
- Are both `email` and `active` predicates present?
- Are there unexpected joins, sorting, or limits?
- With dynamic SQL, did conditional branches appear as expected for the inputs?

MyBatis does not necessarily log a SQL string with every value interpolated inline. Prepared statements use SQL with placeholders and separate parameter-binding steps.

### 6.2. Parameters: Positional Values

For the sample SQL, binding order is:

| JDBC Position | Expression in XML | Sample Value | Observed Java Type |
| --- | --- | --- | --- |
| 1 | `#{email, jdbcType=VARCHAR}` | `lan@example.test` | `String` |
| 2 | `#{active, jdbcType=BOOLEAN}` | `true` | `Boolean` after boxing |

Placeholder order is determined by the position of parameter expressions in the generated SQL. Do not deduce binding order solely from method parameter order or key iteration order in an application `Map`.

Logged names and types aid diagnosis, yet do not replace the driver's full conversion contract. For dates/times, time zones, decimals, or custom types, verify both actual stored/read values and relevant `TypeHandler`s.

### 6.3. Columns, Row, Total: Data Read

Result logs show the columns and rows observed when JDBC reads data. However, seeing `DISPLAY_NAME` in the `ResultSet` does not prove `customer.getDisplayName()` received the right value.

Verification must reach the final Java object. That is where mistakes like wrong `property` names, omitted mappings, or improper type conversions surface.

`Total: 1` also does not mean every result object in every query holds one element. With joins and collection mappings, SQL row counts and root object counts can differ. The minimal flow uses one table to avoid mixing that concern into initial setup.

## 7. Running a Verification Program with Deterministic Results

### 7.1. Resource Layout of the Illustrative App

```text
src/main/java/
  com/example/MinimalFlowVerification.java
  com/example/domain/Customer.java
  com/example/persistence/CustomerMapper.java
src/main/resources/
  mybatis-config.xml
  mapper/CustomerMapper.xml
```

The program below creates its own fixture inside the same H2 database the factory uses. This avoids opening a SQL tool in another process and assuming an in-memory H2 database is shared across processes.

The table name must not already exist in the test database. The template intentionally avoids dropping the table or using `IF NOT EXISTS` to mask running against preexisting data. When re-running in the same process or a live database, create a fresh test environment per your project's mechanism.

### 7.2. Verification Code

```java
package com.example;

import java.io.InputStream;
import java.sql.Connection;
import java.sql.Statement;
import java.util.Objects;
import com.example.domain.Customer;
import com.example.persistence.CustomerMapper;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MinimalFlowVerification {
    private MinimalFlowVerification() {
    }

    public static void main(String[] args) throws Exception {
        SqlSessionFactory factory = createFactory();
        initializeFixture(factory);

        try (SqlSession session = factory.openSession()) {
            CustomerMapper mapper = session.getMapper(CustomerMapper.class);

            Customer lan = mapper.findByEmailAndActive("lan@example.test", true);
            require(lan != null, "Must find Lan");
            equal(101L, lan.getId(), "Lan id");
            equal("lan@example.test", lan.getEmail(), "Lan email");
            equal("Lan Nguyễn", lan.getDisplayName(), "Lan displayName");
            equal(Boolean.TRUE, lan.getActive(), "Lan active");

            Customer wrongStatus =
                mapper.findByEmailAndActive("lan@example.test", false);
            equal(null, wrongStatus, "Must not ignore active predicate");

            Customer minh =
                mapper.findByEmailAndActive("minh@example.test", false);
            require(minh != null, "Must find inactive Minh");
            equal(102L, minh.getId(), "Minh id");
            equal(Boolean.FALSE, minh.getActive(), "Minh active");

            Customer an = mapper.findByEmailAndActive("an@example.test", true);
            require(an != null, "An row must exist");
            equal(103L, an.getId(), "An id");
            equal(null, an.getDisplayName(), "NULL display_name");

            Customer missing =
                mapper.findByEmailAndActive("missing@example.test", true);
            equal(null, missing, "Nonexistent email");

            Customer literal =
                mapper.findByEmailAndActive("x' OR '1'='1", true);
            equal(null, literal, "Input must remain a string value");
        }

        System.out.println("PASS: Basic SQL, parameters, and mapping match fixture");
    }

    private static SqlSessionFactory createFactory() throws Exception {
        try (InputStream input =
                Resources.getResourceAsStream("mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder().build(input);
        }
    }

    private static void initializeFixture(SqlSessionFactory factory)
            throws Exception {
        try (Connection connection = factory.getConfiguration()
                .getEnvironment().getDataSource().getConnection()) {
            connection.setAutoCommit(true);
            try (Statement statement = connection.createStatement()) {
                statement.execute("CREATE TABLE customer ("
                    + "id BIGINT PRIMARY KEY, "
                    + "email VARCHAR(200) NOT NULL UNIQUE, "
                    + "display_name VARCHAR(100), "
                    + "active BOOLEAN NOT NULL)");

                statement.executeUpdate("INSERT INTO customer "
                    + "(id, email, display_name, active) "
                    + "VALUES (101, 'lan@example.test', 'Lan Nguyễn', TRUE)");
                statement.executeUpdate("INSERT INTO customer "
                    + "(id, email, display_name, active) "
                    + "VALUES (102, 'minh@example.test', 'Minh Trần', FALSE)");
                statement.executeUpdate("INSERT INTO customer "
                    + "(id, email, display_name, active) "
                    + "VALUES (103, 'an@example.test', NULL, TRUE)");
            }
        }
    }

    private static void require(boolean condition, String label) {
        if (!condition) {
            throw new IllegalStateException(label);
        }
    }

    private static void equal(Object expected, Object actual, String label) {
        if (!Objects.equals(expected, actual)) {
            throw new IllegalStateException(
                label + ": expected=" + expected + ", actual=" + actual
            );
        }
    }
}
```

The fixture-setup SQL statements are fixed constants controlled by the example author, not built from user input. Application queries still go through the Mapper with placeholders.

The verification helpers throw exceptions on mismatch. They do not rely on Java's `assert` keyword, which can be disabled when assertions are not enabled on the process.

The JDBC `Connection` in `initializeFixture` is acquired and closed separately for data setup. It is not manually closing a connection managed by a `SqlSession`. The subsequent read opens its own session from the factory.

H2 is configured with `DB_CLOSE_DELAY=-1` so fixture data persists after the setup connection closes. That choice applies to the in-memory example; understand database lifecycles when moving to other environments.

## 8. Why Include Both Non-Matching and NULL Cases?

### 8.1. Non-Matching Predicates Catch a Missing WHERE Clause

If the SQL accidentally drops:

```sql
AND active = ?
```

Looking up Lan with `false` still returns customer `101`. The mismatched-status case fails immediately, whereas a single test using `true` would still pass.

### 8.2. Missing Row Differs from a NULL Property

In the sample flow:

- `missing@example.test` returns `Customer` as `null` because no row exists.
- `an@example.test` returns an existing `Customer`, with `displayName` equal to `null`.

These two cases carry different business meanings. Printing only a name field without checking the object can confuse "no display name" with "customer not found."

### 8.3. NULL in Filter Predicates Has Distinct SQL Semantics

The example does not pass `null` for email and uses primitive `boolean` for status. If extending the API to accept `null` emails, `email = ?` with a SQL `NULL` parameter does not become `email IS NULL`.

Define the input contract: reject `null`, omit the predicate, or emit `IS NULL` via appropriate SQL. Specifying `jdbcType` helps bind null parameters when needed, without altering SQL comparison semantics.

## 9. Verifying Quotes and the Limits of a Single Test

The input `x' OR '1'='1` in the example is bound as a string value. It does not become part of the `WHERE` syntax when parameter binding is used properly.

By contrast, direct string interpolation:

```xml
<!-- Do not use this pattern for external email values. -->
WHERE email = '${email}'
```

makes the input part of the SQL text. Replacing `#{...}` with `${...}` changes the statement-construction mechanism, not merely syntax brevity.

A single quote-containing test helps spot bugs on that specific call path, yet does not prove every query in the application handles inputs safely. Inspect SQL construction, any table/column name interpolation sites, and all dynamic SQL branches.

Do not reconstruct a "complete SQL" string by replacing each `?` with string literals as primary evidence. That easily misrepresents escaping, date/time types, binary data, and strings containing question marks; SQL with placeholders paired with bound parameters accurately reflects prepared statements.

## 10. When You Need to Inspect MappedStatement and BoundSql

If logs are insufficient, you can inspect statement metadata:

```java
import java.util.HashMap;
import java.util.Map;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;

String statementId =
    "com.example.persistence.CustomerMapper.findByEmailAndActive";

MappedStatement statement = factory.getConfiguration()
    .getMappedStatement(statementId);

Map<String, Object> parameters = new HashMap<>();
parameters.put("email", "lan@example.test");
parameters.put("active", true);

BoundSql boundSql = statement.getBoundSql(parameters);
System.out.println(boundSql.getSql());

for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    System.out.println(
        mapping.getProperty() + " -> " + mapping.getJdbcType()
    );
}
```

For the sample statement, the parameter mapping list is ordered `email`, then `active`.

This is a structural check prior to JDBC execution. It does not prove connectivity is right, the driver binds values properly, or `ResultMap` constructs the object accurately. When dynamic SQL has generated parameters such as variables produced by `<foreach>`, reading values from the raw map alone may also miss the full binding context.

Do not mutate `MappedStatement`, `BoundSql`, or shared configuration during inspection to make logs "look right." Observation must reflect the application's actual execution path.

## 11. Diagnosing Based on Where Evidence First Diverges

| Observation | Possibility to Check | Next Verification Step |
| --- | --- | --- |
| No SQL logged and missing statement reported | Mapper/XML not bound properly | Namespace, statement ID, Mapper registration, classpath resources |
| SQL hits unexpected table or schema | Wrong configuration or statement loaded | Actual data source, active factory, statement ID |
| SQL lacks a predicate | Wrong XML or dynamic SQL branch | Compare inputs against generated SQL |
| Parameter name not found | XML name mismatches `@Param` | Compare `email`, `active`, and actual names |
| Two question marks present yet wrong values bound | Wrong input values or parameter passing | Log at Mapper call boundary and `Parameters` line |
| SQL right, parameters right, no rows returned | Fixture or data condition mismatch | Same database, schema, committed data, casing |
| `ResultSet` has data yet property is null | Result mapping or Java type mismatch | `resultMap`, property names, setters, `TypeHandler` |
| `Boolean false` treated as missing data | Wrong default or check logic | Use wrapper when needed and compare explicit values |
| Repeated call logs no fresh SQL | Served from cache or call bypassed Mapper | Session scope, local cache, second-level cache |
| Passes in IDE yet fails in deployment | Different resources, driver, or database | Packaged artifact, effective config, actual data source |

A productive workflow is locating the **first point** where data diverges from expectations. If parameters are already wrong before JDBC runs, tweaking `resultMap` will not fix the root cause.

Conversely, if row logs are already correct yet the Java object is wrong, changing `WHERE` or adding indexes will not repair mapping errors.

## 12. Avoiding False Verification Results Caused by the Environment

### 12.1. Use the Right Database and Schema

A valid URL might point to a different database than where the fixture was created. Check the effective environment rather than only looking at source config files in an IDE.

With in-memory H2, database names and process lifecycles matter. With server databases, also check the database, schema, and account used.

### 12.2. Data Must Be Visible to the Reading Session

Uncommitted fixtures on another connection may be invisible to the MyBatis session. The sample program uses auto-commit for fixture setup to separate this concern from query verification.

In test suites wrapped in framework-managed transactions, understand how the outer transaction affects data preparation and verification.

### 12.3. Do Not Let Caches Mask SQL Execution

When the goal is proving a query reached JDBC, observe the actual SQL. Opening a fresh session isolates local cache; however, a configured second-level cache can still serve results across sessions.

Do not conclude "the Mapper did not run" simply because a repeated log line did not appear. Check log levels, caches, and the actual call path.

### 12.4. Strings, Numbers, and Dates Need Error-Exposing Test Data

Vietnamese strings expose encoding bugs. When checking other types, pick distinguishing data: decimals with fractional digits, instants with time-zone context, or status codes needing a `TypeHandler`.

Do not add so many data types immediately to the initial flow that it becomes hard to tell where a failure originates. Finish the small flow first, then add types per business needs.

## 13. From Minimal Verification to Project Tests

Once the small example is stable, move expectations into your project's integration test suite. Keep fixtures clear and value-based assertions thorough, rather than only verifying a Mapper method was called once.

Next extensions can include:

- Adding a query with a complex `resultMap` to test associations or collections.
- Testing `TypeHandler`s with normal values and `NULL` where the type permits.
- Testing write operations, affected row counts, commit, and rollback with an appropriate verification session.
- Testing dynamic SQL across every meaningful branch, including absent predicates.
- Testing batching after flush rather than interpreting immediate return values as final row counts.

Performance is a subsequent verification layer: execution plans, indexes, row volumes, and query counts generated. SQL working on three fixture rows does not prove it handles production data volumes.

When integrating Spring Boot, preserve the same three layers of evidence—SQL, parameters, and results—using the project-configured factory, Mappers, and transactions. Do not build an extra factory on the side and treat its results as proof for a service flow using a different factory.

## 14. Limiting Logs When Using Real Data

Detailed logs can include emails, identifiers, and parameter values. With synthetic test data, direct observation is convenient. In environments with real data, choose logger scopes, retention windows, and value masking aligned with application policies.

Do not leave full result-row logging enabled long-term just to prove a query works. Once verified, keep operational log levels appropriate and encode data expectations in controlled tests.

At the same time, never treat avoiding sensitive value logs as a reason to construct SQL via string concatenation. Structure, types, and results can all be verified cleanly in a dedicated fixture environment.

## 15. Reinforcement Exercises

### Exercise 1: Spot a Dropped Predicate

If you remove `active = #{active}` from the Mapper, which case in the fixture table reliably catches the bug?

**Hint:** querying `lan@example.test` with `false` must return `null`; if customer `101` is still returned, the status predicate is not enforced per contract.

### Exercise 2: Separate SQL Errors from Mapping Errors

Logs show row `101, lan@example.test, Lan Nguyễn, TRUE`, yet `getDisplayName()` returns `null`. Should you check `WHERE` or `resultMap` first?

**Hint:** check the `display_name → displayName` mapping, property names, setters, and result-handling rules. The SQL row was already selected accurately in this observation.

### Exercise 3: Distinguish Two Kinds of Null

When looking up An and when looking up a nonexistent email, which part of the result is `null` in each case?

**Hint:** An produces a `Customer` object with `displayName=null`; the nonexistent email returns the entire `Customer=null` under the example's single-result contract.

### Exercise 4: Read Parameter Order

Swap the SQL predicate order to `active = #{active} AND email = #{email}` while keeping the Java parameter order unchanged. In what order should the `Parameters` log line be read?

**Hint:** according to placeholder order in the generated SQL: `active` first, `email` second. `@Param` binds by name; parameter mappings determine JDBC binding order.

### Exercise 5: Evaluate Success Evidence

A program only checks that the factory is not `null` and prints "connection succeeded." Is that conclusion proven?

**Hint:** no. Building the factory may not have executed any query yet. Open a session, call a Mapper, and verify actual results as in the illustrative flow.

## 16. Points to Retain Upon Completing Setup

A reliable minimal flow requires known data, fixed inputs, observable SQL, accurately named and typed parameters, and value checks on every key property of the returned object.

Testing matching, non-matching, and `NULL` cases catches bugs that a single happy-path check can hide. With MyBatis, accuracy spans the entire path from application-written SQL to the Java data consumed by business logic.