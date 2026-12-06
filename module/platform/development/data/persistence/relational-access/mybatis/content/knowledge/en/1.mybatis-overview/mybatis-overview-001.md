# What Is MyBatis and What Problem Does It Solve in Relational Data Access?

## 1. Lesson Objectives

In a Java application, business data is typically represented using objects, while a relational database stores data as tables, rows, and columns. To read or write data, the application must send SQL, pass parameters, receive results, and convert data between these two representations.

MyBatis assists with the work of connecting Java to SQL: the developer actively writes the query, while the framework organizes execution and parameter/result mapping. This lesson lays the foundation for using Mappers, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot integration in subsequent sections.

After this lesson, you will be able to:

- Explain what MyBatis does and which responsibilities still belong to the application author.
- Identify boilerplate code when accessing data directly with JDBC.
- Trace the flow from a Mapper method to SQL and the result object.
- Understand the basic roles of `SqlSessionFactory`, `SqlSession`, Mapper, and `resultMap`.
- Distinguish MyBatis from raw JDBC and the entity-based ORM approach.
- Identify appropriate scenarios for considering MyBatis.

## 2. Where Does the Problem Start?

Suppose a customer management application has a `customer_account` table:

```sql
CREATE TABLE customer_account (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE
);

INSERT INTO customer_account (id, full_name, email)
VALUES (101, 'Nguyen An', 'an@example.com');
```

The example uses an application-provided ID to focus on querying and mapping, without considering automatic ID generation mechanisms yet.

In Java, that same data is represented by the `Customer` class:

```java
package example.mybatis;

public class Customer {
    private Long id;
    private String fullName;
    private String email;

    public Customer() {
    }

    public Customer(Long id, String fullName, String email) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Even in this simple model, there is already a mismatch: the `full_name` column in SQL corresponds to the `fullName` property in Java. When querying multiple tables, these differences expand into duplicate column names, nested objects, child lists, specialized data types, and `NULL` values.

The application needs a consistent way to answer three questions:

1. Which SQL statement fulfills the business requirement?
2. Which Java value is passed into each SQL parameter?
3. Which Java property does each result column go into?

MyBatis provides a mechanism to organize these three tasks while using JDBC to communicate with the database.

## 3. Raw JDBC: Explicit but Repetitive

With JDBC, a method to find a customer can be written as follows. The `DataSource` is passed in from the application's configuration layer.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public Customer findById(DataSource dataSource, long id)
        throws SQLException {
    String sql = """
        SELECT id, full_name, email
        FROM customer_account
        WHERE id = ?
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                return null;
            }

            Customer customer = new Customer();
            customer.setId(resultSet.getLong("id"));
            customer.setFullName(resultSet.getString("full_name"));
            customer.setEmail(resultSet.getString("email"));
            return customer;
        }
    }
}
```

The code snippet uses a text block, which requires Java 15 or later. It can be replaced with a regular string if the project uses an older Java version. The method is placed in a data access class along with an appropriate import for the `Customer` class.

The approach above is sound and clearly shows everything that happens. However, when the application has many similar operations, the developer has to repeat:

- Creating the statement and binding parameters in the right positions.
- Executing the statement and iterating through the `ResultSet`.
- Reading each column value and assigning it to the object.
- Closing resources on both the success path and the error path.
- Keeping parameter, result, and error handling consistent across methods.

In addition, the JDBC snippet above acquires one connection for a single call. If a business operation has to write to multiple tables within the same transaction, the application must also organize sharing the connection and commit/rollback boundaries. That is a separate design concern that cannot be solved merely by wrapping each SQL statement in a method.

The problem is not that SQL is a poor choice. The problem is that the code to execute SQL and transfer data easily takes up more space than the query itself. MyBatis reduces that mechanical boilerplate while still letting the SQL statement clearly express the data access intent.

## 4. What Is MyBatis?

MyBatis is a persistence-layer support framework in Java that lets you declare SQL and data mapping through XML or annotations. When the application invokes a mapped operation, MyBatis uses that configuration to prepare the statement, pass parameters via JDBC, execute it, and produce Java results.

Each MyBatis operation can be viewed as a contract consisting of:

| Component | Example | Role |
| --- | --- | --- |
| Java input | `long id` or a `Customer` object | Supplies data for the statement |
| SQL | `SELECT ... WHERE id = #{id}` | Specifies the data to be read or modified |
| Result mapping | `full_name` → `fullName` | Converts data from SQL results to Java |
| Return type | `Customer`, `List<Customer>`, `int` | Expresses the result received by the caller |

MyBatis does not require every table to have an entity with change tracking. You can write queries that return simple domain objects, DTOs tailored for a specific screen, or aggregated results across multiple tables.

The name SQL mapper emphasizes this focus: the application defines the SQL, and the framework handles binding the SQL to Java parameters and result types. MyBatis does not automatically infer the entire domain model and generate every needed query.

### 4.1. What MyBatis Supports

- Associating a method or statement identifier with a SQL query.
- Extracting values from Java parameters to bind to the statement.
- Mapping result columns to properties or object structures.
- Organizing conditional SQL statements via dynamic SQL.
- Allowing custom data type conversion via `TypeHandler`.
- Providing a session API and integrating with transaction management mechanisms.
- Supporting features such as caching and batch execution when used appropriately.

### 4.2. What the Application Must Still Decide

- Which SQL fits the business requirement and the characteristics of the database management system.
- Filtering conditions, data authorization, sorting, and pagination.
- Indexes, execution plans, and the amount of data to read.
- Transaction boundaries and conflict handling during concurrent writes.
- DTO structure, data validation rules, and business-layer error handling.
- When to use caching, batching, or additional queries, and how to test them.

Reducing mapping code does not mean queries are automatically optimized. A SQL query that reads too many rows can still be slow when called through MyBatis.

## 5. Basic Processing Flow

```mermaid
sequenceDiagram
    participant S as Service
    participant M as Mapper proxy
    participant B as MyBatis
    participant D as JDBC driver
    participant DB as Database
    S->>M: findById(101)
    M->>B: Look up statement and parameters
    B->>D: PreparedStatement + value 101
    D->>DB: Execute SELECT
    DB-->>D: Query result
    D-->>B: ResultSet
    B-->>M: Mapped Customer
    M-->>S: Customer or null
```

The diagram illustrates the query path to the database; caching mechanisms can alter this path on a specific call.

Components to distinguish:

| Component | Meaning | Common usage |
| --- | --- | --- |
| `DataSource` | Provides JDBC connections | Configured for the application, usually backed by a connection pool |
| `SqlSessionFactory` | Creates `SqlSession` from MyBatis configuration | Initialized and reused for the corresponding configuration |
| `SqlSession` | Gateway to execute statements, retrieve Mappers, and control transactions in standalone usage | Short-scoped; regular sessions are not shared across threads |
| Mapper interface | Java contract describing data operations | Proxied by MyBatis to execute statements |
| Mapped statement | Registered statement along with execution and mapping metadata | For example `example.mybatis.CustomerMapper.findById` |
| `resultMap` | Declares how to convert columns into objects | Useful when column names or result structure differ from the Java model |

A Mapper interface does not require a manual implementation class for each declared query. The proxy generated by MyBatis intercepts the method call and routes it to the corresponding statement.

`SqlSession` is not synonymous with an HTTP session or a permanently held connection. In a standalone application, you open and close it around a unit of work. When integrating with Spring, session provisioning and transaction coordination are typically delegated to the integration layer.

## 6. End-to-End Example: From Mapper to SQL

The following example uses standalone MyBatis to clarify the components. It assumes the table has already been created and the project includes the MyBatis library and the JDBC driver for the database in use. Connection settings will be passed from the runtime environment.

### 6.1. Declaring the Mapper Interface

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);

    int insert(Customer customer);
}
```

Meaning of the two methods:

- `findById`: takes an ID and returns a `Customer`; if no matching row exists, it returns `null`. With a single-object return type, a multi-row result causes an error; the primary key in the example guarantees at most one row.
- `insert`: takes customer data and returns the affected row count under regular update execution, without using batching.

The `@Param("id")` annotation explicitly names the query parameter. With a single parameter that is a `Customer` object, expressions such as `#{fullName}` access properties of that object.

### 6.2. Declaring SQL and Mapping in XML

Place the following resource at `example/mybatis/CustomerMapper.xml` on the classpath, typically corresponding to `src/main/resources/example/mybatis/CustomerMapper.xml` in a standard Maven/Gradle layout:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.CustomerMapper">

    <resultMap id="customerResult" type="example.mybatis.Customer">
        <id property="id" column="id" />
        <result property="fullName" column="full_name" />
        <result property="email" column="email" />
    </resultMap>

    <select id="findById" resultMap="customerResult">
        SELECT id, full_name, email
        FROM customer_account
        WHERE id = #{id}
    </select>

    <insert id="insert">
        INSERT INTO customer_account (id, full_name, email)
        VALUES (#{id}, #{fullName}, #{email})
    </insert>

</mapper>
```

Key links:

1. `namespace` is the fully qualified name of the Mapper interface.
2. `id="findById"` matches the `findById` method.
3. `resultMap="customerResult"` points to the result mapping defined in the same namespace.
4. `column="full_name"` refers to the SQL column; `property="fullName"` refers to the Java property.
5. `#{id}`, `#{fullName}`, and `#{email}` are the parameter placeholders.

Here `resultMap` declares the mapping explicitly so learners can clearly see where data goes. For simple results, `resultType` can be used together with column aliases or appropriate name-mapping configuration. You should not assume that `full_name` automatically converts to `fullName` in every configuration.

The `<id>` element in `resultMap` marks the identifier property of the mapped result. It does not create a primary key in the database, nor does it cause MyBatis to automatically track object changes.

### 6.3. Standalone MyBatis Configuration

Create the `mybatis-config.xml` resource on the classpath with the following illustrative content:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
    PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC" />
            <dataSource type="POOLED">
                <property name="driver" value="${jdbc.driver}" />
                <property name="url" value="${jdbc.url}" />
                <property name="username" value="${jdbc.username}" />
                <property name="password" value="${jdbc.password}" />
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="example/mybatis/CustomerMapper.xml" />
    </mappers>
</configuration>
```

This configuration is for observing standalone MyBatis. `POOLED` selects MyBatis's built-in pooled data source; a production application may use a data source managed elsewhere.

The `${jdbc...}` expressions in the configuration above are configuration variables substituted with properties passed at initialization. Do not confuse them with directly injecting content into a SQL statement using `${...}`, which is explained later.

### 6.4. Building the Factory and Executing

The class below uses the environment variables `JDBC_DRIVER`, `JDBC_URL`, `JDBC_USERNAME`, and `JDBC_PASSWORD`. The driver and URL values must match the JDBC driver added to the project; credentials must be provided before running.

```java
package example.mybatis;

import java.io.Reader;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisDemo {
    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.setProperty("jdbc.driver", requiredEnv("JDBC_DRIVER"));
        properties.setProperty("jdbc.url", requiredEnv("JDBC_URL"));
        properties.setProperty("jdbc.username", requiredEnv("JDBC_USERNAME"));
        properties.setProperty("jdbc.password", requiredEnv("JDBC_PASSWORD"));

        SqlSessionFactory factory;
        try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(reader, properties);
        }

        // Read data: close the session when exiting this scope.
        try (SqlSession session = factory.openSession()) {
            CustomerMapper mapper = session.getMapper(CustomerMapper.class);
            Customer customer = mapper.findById(101L);

            if (customer == null) {
                System.out.println("Customer not found");
            } else {
                System.out.println(customer.getFullName());
            }
        }

        // Write data: explicitly commit or rollback.
        try (SqlSession session = factory.openSession(false)) {
            try {
                CustomerMapper mapper = session.getMapper(CustomerMapper.class);
                int affectedRows = mapper.insert(
                    new Customer(102L, "Tran Binh", "binh@example.com")
                );

                if (affectedRows != 1) {
                    throw new IllegalStateException("Unexpected affected row count");
                }

                session.commit();
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

With the sample data, reading ID `101` returns the customer `Nguyen An`. The write block inserts the customer with ID `102` and commits the transaction. Re-running the write block without resetting the data will violate the primary key or unique email constraint; MyBatis does not automatically turn an `INSERT` into an update.

`factory.openSession(false)` explicitly disables auto-commit. The application decides when to commit or roll back. A single transaction may contain multiple Mapper calls within the same session; you should not arbitrarily commit right after every statement if they belong to the same business operation requiring atomicity.

In a long-running application, the factory is usually created at startup and reused rather than rebuilt for every query. The `main` method simply constructs a complete illustrative flow.

## 7. What Code Does MyBatis Eliminate?

Compared to raw JDBC methods, the MyBatis caller only needs:

```java
CustomerMapper mapper = session.getMapper(CustomerMapper.class);
Customer customer = mapper.findById(101L);
```

At the execution layer, MyBatis handles selecting the statement, creating and using the required JDBC resources, binding parameters, and reading results according to the mapping configuration. In standalone usage, the caller still has to close `SqlSession`; framework support for statements and result sets does not remove the responsibility of managing session scope.

SQL still resides in XML because that is the part you actively control. The benefit is not necessarily a dramatic drop in total line count on a tiny example; the benefit becomes clearer when many operations reuse the same mapping rules, involve complex DTOs, or need SQL separated from business logic.

For instance, when renaming a column in a query, the corresponding mapping location is clearly visible in `resultMap`. If a result map is shared, multiple queries can reuse one result contract as long as they return the appropriate columns.

## 8. SQL Parameters: Binding Data Properly

In the query:

```xml
SELECT id, full_name, email
FROM customer_account
WHERE id = #{id}
```

`#{id}` is processed into a prepared statement parameter. Conceptually, the SQL sent over JDBC looks like:

```sql
SELECT id, full_name, email
FROM customer_account
WHERE id = ?
```

The `id` value is bound separately to the parameter slot. Do not wrap the placeholder in quotes like `'#{id}'`.

Conversely, `${...}` inside SQL content performs direct string substitution. If untrusted data is used as a SQL fragment, the application is exposed to SQL injection.

Example to avoid:

```xml
<!-- Do not pass arbitrary input strings directly into this expression. -->
SELECT id, full_name, email
FROM customer_account
ORDER BY ${sortColumn}
```

You cannot change this to `ORDER BY #{sortColumn}` and expect a string value to turn into a column name. A JDBC parameter represents a value, not a table name, column name, or SQL keyword. If the application allows selecting a sort column, allowed choices must be mapped to application-controlled SQL fragments, such as through fixed branches.

You must also distinguish parameter safety from business authorization. Even when using `#{id}`, a query can still return data outside the intended scope if conditions for user, organization, or access rights are missing.

## 9. How Do MyBatis, Raw JDBC, and ORM Differ?

JDBC is the foundational API for Java to communicate with relational databases. MyBatis builds a more convenient mechanism on top of JDBC. JPA is an entity-based persistence specification; Hibernate is a popular implementation of that specification with its own capabilities.

| Criterion | Raw JDBC | MyBatis | JPA/Hibernate in common entity usage |
| --- | --- | --- | --- |
| Where queries are expressed | SQL and JDBC code | SQL in XML, annotations, or SQL providers | Entity mappings, JPQL/Criteria queries, plus support for native SQL |
| Control over SQL | Written directly by developer | Written directly by developer | Provider typically generates SQL for entity operations; custom queries remain available |
| Result mapping | Manually reading each column | Declarative and reusable mappings | Mapped via entity model or query results |
| Object change tracking | Not built in | Not automatically tracked like JPA's persistence context | Tracks managed entities |
| Writing when Java properties change | Requires explicit update statement | Requires invoking appropriate update statement | May be synchronized on flush under proper managed conditions |
| DBMS dependency | Depends on SQL and driver used | Depends on SQL and driver used | Has an abstraction layer, though differences still require handling |

You should not conclude that MyBatis is always faster than an ORM or that an ORM always generates poor SQL. Performance depends on the actual queries, number of database round trips, indexes, data volume, transactions, and framework configuration.

MyBatis is especially appealing when SQL is a critical asset that needs to be read and tuned directly. An entity-based approach can fit well when the application benefits greatly from entity lifecycle and relationship management. A system can also combine multiple access approaches, provided transactions, caching, and data sources are designed cohesively.

## 10. Common Problems and How Far MyBatis Helps

| Project problem | How does MyBatis help? | What still must be clarified? |
| --- | --- | --- |
| Every query has nearly identical `ResultSet` reading code | Uses result mappings and DTOs | Do the columns have the right types and semantics? |
| SQL is hard to locate because it is mixed into business flows | Organizes into Mappers and statements | Boundary of responsibilities between service and Mapper |
| Search filters have many optional conditions | Dynamic SQL with elements like `<if>`, `<where>`, `<foreach>` | Semantics of empty conditions, empty lists, and query scope |
| Columns use specialized data types | Extensible via `TypeHandler` | Conversion rules, `NULL` handling, and JDBC driver support |
| A single business action writes to multiple tables | Multiple statements within one transaction | Atomicity, rollback, and concurrent conflicts |
| Need to write many records | Provides batch executor mechanism | Flush timing, error handling, and resource limits |
| Many repeated reads | Provides caching mechanisms | Cache scope, stale data, and invalidation |
| Join queries return a shape different from a single table | Uses DTOs and appropriate `resultMap` | Column names, row counts, nested relationships, and extra queries |

This table serves as a roadmap for upcoming sections, not a requirement to enable every feature from the start. A simple Mapper with clear SQL and accurate mapping is usually the right starting point.

### Business Example Where Controlling SQL Pays Off

A reporting screen needs a list of customers along with total order count and total revenue over a time period. The result can be a `CustomerRevenueRow`, rather than full customer objects with all their orders.

With MyBatis, you can directly write an aggregation query that returns the exact columns the screen needs and map them straight to a DTO. This keeps the dataset, aggregations, and time filters explicit in one place. You still have to handle cases such as customers with no orders, time boundaries, `NULL` results, and data scale properly.

Similarly, with legacy databases that have many tables and inconsistent naming conventions, `resultMap` lets you express the mapping without forcing the Java model to mirror raw column names verbatim.

## 11. Limitations and Misconceptions to Avoid

### 11.1. Mutating an Object Does Not Automatically Persist to the Database

After reading a `Customer`:

```java
Customer customer = mapper.findById(101L);
customer.setFullName("Nguyen An Moi");
```

The `setFullName` line only modifies the object's state in memory. MyBatis does not automatically generate an `UPDATE` because you called a setter. To persist, there must be an appropriate update statement invoked within a properly managed transaction.

### 11.2. Successful Mapping Does Not Guarantee Business Correctness

A query can execute and return a valid `Customer` while still missing a data-scoping filter. The Java return type does not replace checking whether the SQL statement satisfies the actual requirement.

With multi-table queries, if multiple columns share the name `id`, explicit aliases and mappings are needed. If a one-to-many relationship duplicates parent rows, you must understand the shape of the result set before choosing how to map it.

### 11.3. Having a Cache Does Not Mean Data Is Always Fresh

Caches have their own scope and invalidation rules. Writing data from elsewhere, sharing objects, or choosing the wrong cache scope can lead to unexpected results. Do not use caching to mask a query that is poorly understood or untested.

### 11.4. MyBatis Does Not Eliminate N+1

If you load a list of customers and then run a query to fetch orders for each customer, the number of queries can scale with the number of customers. Relationship mappings can also trigger additional queries depending on configuration. You must observe actual query counts and choose joins, batched ID lookups, or another appropriate strategy.

### 11.5. SQL Can Still Be DBMS-Dependent

Pagination syntax, date/time functions, key generation mechanisms, and JSON handling can vary across database systems. Because MyBatis gives you control over SQL, you are also responsible for those differences. Switching databases is not automatically just changing the JDBC URL.

## 12. When Should You Consider MyBatis?

MyBatis is generally worth considering when:

- The development team is proficient in SQL and wants clear visibility into the SQL for each operation.
- The application has reporting, join, or aggregation queries that require direct tuning.
- You need to work with an existing database that has its own schema and naming conventions.
- Different screens or use cases require different output data shapes.
- You want to cut down repetitive JDBC code while keeping control over the queries.

Evaluate more carefully if the team expects the framework to manage most of the entity lifecycle, automatically detect object changes, or automatically synchronize complex relationships. MyBatis does not provide that model out of the box, so the team must accept writing and maintaining the corresponding SQL operations.

For a very small program with only a few SQL statements, raw JDBC may already suffice. For a system with many data operations, the benefits of organizing Mappers, mappings, and integration become clearer. The choice should stem from how the application works with data and the team's capabilities.

## 13. MyBatis's Place in a Spring Boot Application

In a typical layered application, the call flow may look like:

```text
Controller → Service → Mapper → MyBatis/JDBC → Database
```

- The Controller receives requests and passes data into the application layer.
- The Service coordinates business logic and typically defines transaction boundaries.
- The Mapper represents concrete SQL operations.
- MyBatis and JDBC handle execution, parameter binding, and result mapping.

When integrated with Spring, Mappers are usually registered as beans, while sessions and connections are coordinated through the integration layer. Transactions can be managed at the service layer using Spring's transaction mechanism.

Do not copy the pattern of manually opening a session and calling `commit()` from the standalone example into a service using Spring-managed transactions. The two approaches have different resource-ownership models and must be used consistently. Configuration details, Mapper scanning, and integration testing will be covered separately.

MyBatis does not require Spring Boot either: the standalone example above shows the framework can be used without a Spring container.

## 14. Reinforcement Exercises

### Exercise 1: Identify Responsibilities

For the call `mapper.findById(101L)`, identify where each of the following is decided:

1. Which table and columns are queried.
2. The value of the `id` condition.
3. How `full_name` is converted to `fullName`.
4. When the session is closed.

Hint: the SQL in XML determines the table/columns; the method argument supplies the ID; `resultMap` defines the mapping; the `try-with-resources` block in the standalone example closes the session.

### Exercise 2: Add a Query by Email

Starting from the existing example, add a method to find one customer by email. Keep the same table and reuse `customerResult`.

One way to declare the interface:

```java
Customer findByEmail(@Param("email") String email);
```

Corresponding statement placed in `CustomerMapper.xml`:

```xml
<select id="findByEmail" resultMap="customerResult">
    SELECT id, full_name, email
    FROM customer_account
    WHERE email = #{email}
</select>
```

The `UNIQUE` constraint on the email column ensures at most one row in the result. An unmatched input returns `null` under this method contract. Case sensitivity when comparing emails also depends on data rules and the database's string collation; requirements should be clarified before treating two email strings as equivalent.

### Exercise 3: Explain Why Data Did Not Change

You read a customer, call `setEmail(...)`, and end the session without invoking an update statement. Why hasn't the data in the table changed?

Because mutating a Java object is not a write statement. An update operation must be declared and invoked, followed by completing the transaction according to the mechanism in use.

## 15. Key Takeaways

MyBatis helps organize relational data access by tying SQL to Java methods, parameters, and result mappings. The framework reduces repetitive JDBC boilerplate while keeping SQL under the developer's control.

The foundational concepts connect as follows: `SqlSessionFactory` creates sessions; a session provides Mappers; a Mapper method links to a statement; the statement uses Java parameters and maps results back to objects. In standalone usage, the application manages session scope and transactions explicitly.

When starting with MyBatis, make sure you can explain what the SQL is doing, where input values come from, which properties columns map to, and who owns the transaction. Those questions form the basis for continuing to dynamic SQL, `TypeHandler`, caching, batching, Spring Boot integration, testing, and query optimization.
