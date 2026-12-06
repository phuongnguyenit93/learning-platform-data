# Registering Mappers and Executing the First Query

## 1. Desired Outcomes

In the **MYBATIS** module, the Java application actively writes SQL, while MyBatis binds parameters and maps returned data to objects according to configuration. This lesson belongs to the **Setup** chapter and helps you connect those components into an executable and explainable query.

We will look up a customer by primary key using plain Java and PostgreSQL. The example pairs a Mapper interface with Mapper XML to highlight the relationship among method names, namespaces, statement IDs, parameters, and result maps.

After this lesson, you should be able to:

- Register a Mapper with the right MyBatis configuration.
- Understand why a Java interface alone is insufficient for MyBatis to run SQL.
- Obtain a Mapper from `SqlSession`, invoke a query, and read the result object.
- Handle the no-data case.
- Distinguish Mapper registration errors, missing statement errors, connection errors, and mapping errors.

The first query forms the foundation for learning dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot integration. Advanced features do not need to be enabled yet to verify the basic path.

## 2. Preparing the Environment and Example Structure

### 2.1. Prerequisites

The project needs:

- Properly configured JDK and build tool.
- MyBatis core, coordinates `org.mybatis:mybatis`, on compile and runtime classpaths.
- PostgreSQL JDBC driver, coordinates `org.postgresql:postgresql`, on the runtime classpath.
- A dedicated test database, connection account, and ability to run setup SQL.
- Build rules placing `src/main/resources` into output and packaged artifacts.

Choose library versions according to your project's compatibility set. The example does not require Spring, Lombok, or an external pool library.

Do not run the sample table-creation script on a database containing live business data. Use a test environment so data can be created and verified cleanly.

### 2.2. Components to Create in the Practice Project

```text
src/main/java/
  example/mybatis/Customer.java
  example/mybatis/CustomerMapper.java
  example/mybatis/FirstQueryApp.java
src/main/resources/
  mybatis-config.xml
  mapper/CustomerMapper.xml
```

Classpath resource names are `mybatis-config.xml` and `mapper/CustomerMapper.xml`, without the `src/main/resources/` prefix.

### 2.3. Relationships Between Components

```mermaid
flowchart TD
    A[FirstQueryApp] --> B[SqlSessionFactory]
    B --> C[SqlSession]
    C --> D[CustomerMapper Proxy]
    D --> E[Statement by namespace and id]
    E --> F[SQL with bound parameters]
    F --> G[PostgreSQL]
    G --> H[resultMap]
    H --> I[Customer or null]
```

The application does not write an implementation class for `CustomerMapper`. MyBatis creates a proxy and uses registered configuration to execute the matching method.

## 3. Preparing the Table and Sample Data

In the chosen test database, run:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(200)
);

INSERT INTO customers (id, full_name, email)
VALUES
    (1001, 'Nguyễn An', 'an@example.test'),
    (1002, 'Trần Bình', NULL);
```

Verify directly with SQL:

```sql
SELECT id, full_name, email
FROM customers
WHERE id = 1001;
```

This script is an initialization script for a table that does not exist yet, not a script to re-run arbitrarily. If the table already exists in the test environment, inspect its current state rather than recreating or deleting data of unknown origin.

We use two rows to test both Vietnamese text and a nullable `email` column. An ID absent from the table, such as `9999`, tests the not-found case.

Ensure prepared data is committed if your SQL tool does not enable auto-commit. If data only sits in an uncommitted transaction inside the SQL tool, another application connection may not see it yet.

## 4. Defining the Result Object

Create the `Customer` class in package `example.mybatis`:

```java
package example.mybatis;

public class Customer {
    private Long id;
    private String name;
    private String email;

    public Customer() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

This is a JavaBean with a no-arg constructor and explicit getters/setters. Keeping it this way lets the first lesson focus on registration and mapping without extending into constructor mapping or immutable models yet.

The column name `full_name` differs from the Java property `name`. We will declare that difference in the result map rather than relying on automatic name guessing.

`email` is a reference type so it can hold `null` matching the sample data. Java type choices should reflect the actual data contract, especially for nullable columns.

## 5. Declaring the Mapper Interface

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);
}
```

Method contract:

| Element | Meaning |
| --- | --- |
| `CustomerMapper` | Data access API invoked by the application |
| `findById` | Operation name to bind to a statement |
| `@Param("id")` | Parameter name used in SQL expression `#{id}` |
| `Customer` | One result object, or `null` if no row exists |

`@Param` here makes the parameter name explicit. This lesson does not rely on compiler flags preserving Java parameter names.

You do not write `CustomerMapperImpl`, nor do you call `new CustomerMapper()`: this interface is executed through a MyBatis-provided proxy.

Do not declare multiple overloaded methods expecting XML to distinguish statements by parameter types. Statements in a namespace are identified by `id`; keep a distinct name per operation in this example.

## 6. Writing Mapper XML

Contents of resource `mapper/CustomerMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.CustomerMapper">
    <resultMap id="customerMap" type="example.mybatis.Customer">
        <id property="id" column="id"/>
        <result property="name" column="full_name"/>
        <result property="email" column="email"/>
    </resultMap>

    <select id="findById" resultMap="customerMap">
        SELECT id, full_name, email
        FROM customers
        WHERE id = #{id}
    </select>
</mapper>
```

### 6.1. Namespace Must Match the Interface

The namespace is the fully qualified name of the interface:

```text
example.mybatis.CustomerMapper
```

Do not use the file path such as `mapper/CustomerMapper.xml` as the namespace. Resource path and namespace have two distinct jobs: one locates the resource, and the other identifies the statement group and binds the Mapper.

### 6.2. Statement id Must Match the Method

`<select id="findById">` corresponds to the `findById` method.

Full statement name in the example:

```text
example.mybatis.CustomerMapper.findById
```

This is vital when reading errors or inspecting configuration. MyBatis does not infer that `selectCustomer` and `findById` are the same operation just because their meanings sound similar.

### 6.3. Parameters Are Bound via #{id}

The final SQL is processed by the driver as a prepared statement with a parameter placeholder representing the customer ID. MyBatis retrieves the value named `id` from the parameter context and binds it through the appropriate `TypeHandler`.

Do not switch to `${id}` to work around a naming mistake. `${...}` performs SQL text substitution and does not share the value-binding properties of `#{...}`.

### 6.4. resultMap Describes the Path Back to Java

Mapping pairs in the example:

```text
column id        → property id
column full_name → property name
column email     → property email
```

`<id>` marks the identity property in the result map. In this simple query it maps the primary key; in later nested mappings, identity information also helps organize result objects.

`parameterType` does not need to be declared in this example. MyBatis can handle the incoming parameter; what matters is that parameter names, data types, and expressions align.

## 7. Registering the Mapper in MyBatis Configuration

Resource `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC"/>
            <dataSource type="UNPOOLED">
                <property name="driver" value="${db.driver}"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="mapper/CustomerMapper.xml"/>
    </mappers>
</configuration>
```

The example uses `UNPOOLED` to avoid managing a pool in a single-query program. When building applications handling multiple requests, pool selection and configuration must be addressed separately.

### Two Things Accomplished Here

1. The XML resource is loaded to register the result map and statement.
2. Since `namespace` points to a Mapper interface on the classpath, MyBatis's Mapper XML loader links and registers the matching interface as needed.

As a result, the program can retrieve `CustomerMapper` from a session and `findById` has SQL ready to execute.

The `${db...}` expressions here are configuration placeholders resolved from startup properties. Do not confuse them with inserting user input into SQL using `${...}`.

Placing XML inside `src/main/resources` alone does not register every XML file automatically. Configuration must load the resource or another registration mechanism must discover it.

## 8. Building the Factory, Opening a Session, and Running the Query

The application below reads connection settings from environment variables, builds the factory, verifies registration, and executes the query:

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class FirstQueryApp {
    private FirstQueryApp() {
    }

    public static void main(String[] args) throws IOException {
        long customerId = args.length == 0
                ? 1001L
                : Long.parseLong(args[0]);
        if (customerId <= 0) {
            throw new IllegalArgumentException("Customer ID must be positive");
        }

        Properties properties = new Properties();
        properties.setProperty("db.driver", "org.postgresql.Driver");
        properties.setProperty("db.url", requiredEnvironment("DB_URL"));
        properties.setProperty("db.username",
                requiredEnvironment("DB_USERNAME"));
        properties.setProperty("db.password",
                requiredEnvironment("DB_PASSWORD"));

        SqlSessionFactory factory;
        try (InputStream input =
                 Resources.getResourceAsStream("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder()
                    .build(input, "local", properties);
        }

        if (!factory.getConfiguration().hasMapper(CustomerMapper.class)) {
            throw new IllegalStateException("CustomerMapper is not registered");
        }
        String statementId =
                "example.mybatis.CustomerMapper.findById";
        if (!factory.getConfiguration().hasStatement(statementId)) {
            throw new IllegalStateException("Missing statement: " + statementId);
        }

        try (SqlSession session = factory.openSession()) {
            CustomerMapper mapper = session.getMapper(CustomerMapper.class);
            Customer customer = mapper.findById(customerId);
            if (customer == null) {
                System.out.println("Customer not found: " + customerId);
                return;
            }
            System.out.println("id=" + customer.getId());
            System.out.println("name=" + customer.getName());
            System.out.println("email=" + customer.getEmail());
        }
    }

    private static String requiredEnvironment(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

### 8.1. Supplying Connection Configuration

Example values for a test environment:

```text
DB_URL=jdbc:postgresql://localhost:5432/mybatis_learning
DB_USERNAME=<created test account>
DB_PASSWORD=<password supplied via runtime environment>
```

These lines describe values to provide, not a script creating an account or database. The `mybatis_learning` database and account must exist before running the program.

Supply environment variables via run configurations or the environment's config manager. Never write real passwords into source code, shared command history, or logs. The helper in this example requires non-empty values; special authentication setups must be adjusted to match the actual connection contract.

If your IDE was already open, verify that the running process actually picks up new environment variables. A value present in one terminal does not prove another run configuration sees it.

### 8.2. Why Are There Two try-with-resources Blocks?

The first block manages the stream reading configuration. The factory remains usable after the stream closes.

The second block manages the `SqlSession` for the unit of work. The Mapper is obtained and invoked inside that session scope. Do not save this direct session or Mapper for use after the block exits.

In applications handling many tasks, the factory is usually built at startup and reused. Do not rebuild the factory before every query merely because a single-run example includes both setup and execution.

### 8.3. Is a commit Needed for This Query?

The example only reads data and does not require `commit()` for `SELECT` results to appear. The session must still be closed to release resources properly per configuration.

`openSession()` disables auto-commit by default. When moving to `INSERT`, `UPDATE`, or `DELETE` in plain Java, design explicit commit/rollback boundaries. Do not copy a read example and assume writes save automatically when closing the session.

## 9. Running and Comparing Results

Compile and run `example.mybatis.FirstQueryApp` using your project's configured mechanism, with classes, runtime dependencies, and resources on the classpath. If running from an IDE, choose the right module and environment variables.

### Case 1: Record Exists

With no arguments, the program searches for ID `1001`. With the initial sample data, expected output:

```text
id=1001
name=Nguyễn An
email=an@example.test
```

### Case 2: Nullable Column

Pass program argument `1002`:

```text
id=1002
name=Trần Bình
email=null
```

The text `null` in output comes from Java printing a `null` reference; it does not mean the database stores the four characters `n`, `u`, `l`, `l` in the `email` column.

### Case 3: Not Found

Pass argument `9999`, assuming that ID is absent from test data:

```text
Customer not found: 9999
```

A method returning a single object uses the single-result query path. If no row matches, the result is `null`; multiple rows violating the single-object contract can raise `TooManyResultsException`. Filtering by primary key in this example caps results at one row.

### Completion Evidence

Do not merely check "the program did not throw an error." Confirm the exact `id`, exact accented name, exact email, proper `NULL` handling, and missing-record handling.

## 10. Other Ways to Register Mappers

Pick one approach suited to your project layout and understand which resources it loads. The examples below are alternatives, not a list to add simultaneously to the initial config.

### 10.1. Registering by XML Resource

The approach already used:

```xml
<mappers>
    <mapper resource="mapper/CustomerMapper.xml"/>
</mappers>
```

Its advantage for a first lesson is an explicit XML location, without requiring XML to sit beside the interface's package path.

### 10.2. Registering by Interface Class

You can register:

```xml
<mappers>
    <mapper class="example.mybatis.CustomerMapper"/>
</mappers>
```

If SQL remains in XML and relies on automatic XML lookup by Mapper interface, the conventional resource path must match:

```text
example/mybatis/CustomerMapper.xml
```

In a standard source layout, place it at:

```text
src/main/resources/example/mybatis/CustomerMapper.xml
```

The XML keeps namespace `example.mybatis.CustomerMapper`. Do not assume registering the interface automatically searches every directory such as `mapper/CustomerMapper.xml`.

A common mistake is switching from resource registration to class registration while leaving the XML in a directory ignored by auto-lookup. The interface gets registered while the XML statements remain missing.

### 10.3. Registering a Package

```xml
<mappers>
    <package name="example.mybatis"/>
</mappers>
```

MyBatis scans Mapper interfaces in the package using its mechanism. SQL can come from annotations or XML resolved by the matching convention. Package scanning does not turn every XML file in every folder into auto-registered resources.

Organize Mapper packages clearly so registered contents stay easy to track.

### 10.4. Registering via Configuration in Java

In plain Java configuration, you can use:

```java
configuration.addMapper(CustomerMapper.class);
```

This step runs on a `Configuration` being initialized, before placing the factory into service. `DataSource`, `Environment`, and matching SQL must still be configured.

If using XML at the conventional path, MyBatis can load the XML alongside the interface. If the XML sits at another arbitrary path, a suitable resource-loading step is needed; `addMapper(...)` alone does not search every folder.

### 10.5. Short SQL via Annotations

A separate Mapper can declare SQL inline:

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerNameMapper {
    @Select("SELECT full_name FROM customers WHERE id = #{id}")
    String findNameById(@Param("id") long id);
}
```

Register `CustomerNameMapper` via class or the equivalent mechanism and obtain that exact interface from the session. That Mapper needs no XML for statements covered by annotations.

Do not declare the same SQL statement in both annotations and XML expecting MyBatis to pick one automatically. Duplicate definitions can cause initialization to fail.

Annotations keep simple queries concise; XML makes `resultMap`s and dynamic SQL easier to read as complexity grows. Both still require registering the Mapper.

## 11. Distinguishing Plain Java from Spring Integration

In plain Java, `session.getMapper(CustomerMapper.class)` returns a proxy bound to the session you opened. Annotating an interface with `@Mapper` does not create a container that scans and registers it in a plain Java program.

In applications using MyBatis-Spring or Spring Boot, scanning mechanisms such as `@MapperScan` or `@Mapper` detection per integration config can register Mappers as injectable beans. Mappers then operate through the integration's session management.

| Environment | How Application Gets Mapper | Who Manages the Session? |
| --- | --- | --- |
| Plain Java in this example | `session.getMapper(...)` | Code opening and closing `SqlSession` |
| Properly configured MyBatis-Spring | Inject registered Mapper | Integration layer tied to Spring context |

Do not retain a Mapper obtained from a closed plain Java session and inject it as a shared component. Nor should you manually commit/close sessions managed by MyBatis-Spring using the plain Java pattern.

Complete one model cleanly in this first lesson. When moving to Spring Boot, separately verify Mapper scanning, XML locations, `DataSource`, factory, and transaction manager.

## 12. Diagnosing Errors by Boundary

### 12.1. Configuration Not Found

Symptom: cannot read `mybatis-config.xml`.

Check:

- Is the resource present in runtime output and packaged artifacts?
- Do names and letter casing match?
- Did you mistakenly pass `src/main/resources/mybatis-config.xml` instead of the classpath name?
- Is the IDE running the right module?

Do not tweak database URLs when errors happen before configuration can even be read.

### 12.2. Mapper Not Known

Common symptom is a message that the Mapper type is not registered in `MapperRegistry`.

Check `<mappers>`, the interface on the classpath, XML namespace, and scanning setup. Having a Java file in the project does not mean the active factory registered it.

`hasMapper(CustomerMapper.class)` verifies the registry of the exact factory in use, not another factory in the same application.

### 12.3. Invalid bound statement

If obtaining the Mapper succeeds yet calling a method reports a missing statement, check:

```text
namespace = example.mybatis.CustomerMapper
id        = findById
```

Next check whether the XML was loaded. `hasStatement("example.mybatis.CustomerMapper.findById")` verifies the specific statement.

An interface can be registered while its method still lacks matching SQL. That is why Mapper interface registration must be distinguished from statement registration.

### 12.4. Parameter not found

Compare `@Param("id")` with `#{id}`. If one side changes to `customerId`, update the name contract on the other side to match.

Do not fall back to SQL string concatenation to sidestep parameter naming errors. Fix parameter names or parameter object structure properly.

### 12.5. Driver Fails to Load or Connection Fails

Distinguish:

- Missing `org.postgresql.Driver` class: check runtime dependency.
- No suitable driver: check driver and JDBC URL.
- Connection refused or timeout: check address, port, network, and service.
- Authentication failed: check authentication method and provisioned account.

Never log passwords while diagnosing. If sharing error logs, keep only needed diagnostic info and mask sensitive details.

### 12.6. Table Missing or Results Mismatch Sample Data

Verify whether the application connects to the same database/schema where you ran the script. In PostgreSQL, diagnostic queries can include:

```sql
SELECT current_database(), current_schema();
```

Also check committed data, account permissions, table/column names, and filter conditions. Finding no rows is not automatically a mapping error.

### 12.7. Row Exists but Properties Are Wrong or Null

Compare each column/property pair in the result map. Check getters/setters, Java types, and actual data.

For instance, if you alias a `SELECT` column differently, the result map must also reference the returned column label. Having a `full_name` column in the table will not map properly if the SQL returns it under a different label.

## 13. Observing SQL for the First Query

In a learning environment, use your project's chosen logging mechanism to view SQL and parameter info. You can change the search ID from `1001` to `1002` and verify the bound parameter value updates.

Distinguish three pieces of information:

1. SQL with placeholders executed by MyBatis/driver.
2. Parameter values bound for the call.
3. Java result after mapping.

A log line combining SQL and values for readability does not mean MyBatis executes via string concatenation. Do not treat a reconstructed log string as sole evidence of how binding works.

If invoking the same query repeatedly within one session, local cache may prevent subsequent calls from issuing fresh SQL. To verify actual database reads, control session/cache scope and state your test method clearly.

In real environments, choose appropriate log levels and data redaction; the first example needs only test data to verify the path.

## 14. Post-Setup Verification Checklist

| Check | Expected Evidence |
| --- | --- |
| Dependency | MyBatis core and driver on runtime classpath |
| Resource | Config and exact Mapper XML readable |
| Mapper registry | `hasMapper(CustomerMapper.class)` returns `true` |
| Statement registry | `hasStatement` with full name returns `true` |
| Connection | Reaches right database/schema with `SELECT` privileges |
| Binding | Supplied ID maps to `#{id}` |
| Mapping | `full_name` populates `name`, nullable email accurate |
| No data | Caller handles `null` cleanly |
| Resources | Session closes on success and exception |

The two registry checks only prove configuration holds the necessary components; they do not execute SQL. Running a real query and comparing values verifies connectivity, syntax, and mapping for the tested case.

## 15. Controlled Extension Exercises

### Exercise 1: Vary Inputs

Run all three cases `1001`, `1002`, `9999`. Record input, expected row count, and Java result. Explain the difference between a real `Customer` with `NULL` email and the entire `Customer` result being `null`.

### Exercise 2: Test Name-Binding Errors

In a test project, temporarily rename the statement `id` without changing the method name. Observe the error when calling the Mapper, then restore it.

The goal is recognizing that `namespace` and statement `id` form a binding contract, not arbitrary descriptive names.

### Exercise 3: Switch Registration Style

Switch from resource registration to class registration. If keeping XML auto-resolved by interface, move the resource to the conventional path `example/mybatis/CustomerMapper.xml` in the test project.

Re-verify Mapper registry, statement registry, and query results. Do not stop at confirming the factory builds.

### Exercise 4: Add a List Query

Add a distinctly named method returning `List<Customer>` and a statement listing rows in deterministic order. Reuse `customerMap`.

Compare the list contract with `findById`'s single-object contract: an empty list query normally returns an empty list, whereas a single-object method can return `null`.

Run exercises against independent, resettable test data. Second-level caching, batching, or plugins are not needed to complete this lesson.

## 16. Self-Check Questions

1. Why can a Mapper interface without matching SQL still be registered?
2. How does the path `mapper/CustomerMapper.xml` differ from the namespace?
3. What is the full name of the `findById` statement in the example?
4. How do `@Param("id")` and `#{id}` relate to each other?
5. Why don't you need to write an implementation of `CustomerMapper`?
6. When does class-based registration automatically find XML, and when does it not?
7. How does a `Customer` result being `null` differ from a `Customer`'s `email` being `null`?
8. Why must `SqlSession` still be closed when only reading data?
9. Why does omitting `commit()` in a `SELECT` example not imply writes save automatically on session close?
10. When moving to Spring Boot, how do registration and session management responsibilities change?

You have completed your first query when you can trace from registration configuration to a specific statement, point out bound parameters, and match every Java object field against table rows. From here, you can gradually expand to CRUD, dynamic queries, relationship mapping, and transactions on the same verified foundation.