# Preparing the Database and Schema for a Minimal Example

## 1. Objective of This Setup Step

Before writing a Mapper, the application must have an accessible database, a valid schema, and a dataset small enough to verify by eye. If any of these conditions is missing, connection errors, table name errors, and mapping errors easily get confused with one another.

In the **Setup** chapter of the **MYBATIS** module, this lesson prepares the data foundation for a minimal Java example. MyBatis will let you actively write SQL and map parameters and results to objects; meanwhile, creating the database, creating tables, and loading sample data must be performed through a clear initialization workflow.

Expected outcomes:

- A single consistent JDBC URL for both initialization and querying.
- An `app_user` table with basic constraints.
- Three predetermined sample rows.
- Ability to verify connectivity and data using JDBC before introducing Mappers.
- Ability to run a `SELECT` via MyBatis and receive the exact two active users.

This lesson uses in-memory H2 to minimize the number of components requiring installation. The MyBatis and H2 libraries must be declared in the project with compatible versions managed by the project. The code snippets below do not require running a separate database server.

## 2. Choosing the Database Environment for the Example

### 2.1. Why Use In-Memory H2?

H2 supports access via JDBC and can create a database inside the Java process's memory. This fits well when observing the minimal flow:

```text
Java -> JDBC DataSource -> H2
Java -> MyBatis Mapper -> JDBC DataSource -> H2
```

You do not need to set up admin accounts, network ports, or background services to start the example.

However, H2's SQL, data types, locking mechanisms, and execution plans do not fully represent PostgreSQL, MySQL, or other DBMSs. Whatever DBMS a real project uses, important integration tests must run in an environment matching that system.

### 2.2. Distinguishing Database, Schema, and Table

In this example:

| Concept | Value or Role |
| --- | --- |
| Database | In-memory H2 database named `mybatis_minimal` |
| Schema | Uses H2's default `PUBLIC` schema in this example |
| Table | `app_user` |
| DDL | SQL defining the table and constraints |
| DML | SQL inserting sample data and subsequent read/write operations |

In this lesson, "schema" primarily refers to the table structure and required constraints. Creating an extra named schema just to run the minimal example is not mandatory.

## 3. Connection Contract Must Be Consistent

Use these values throughout the example:

```properties
jdbc.driver=org.h2.Driver
jdbc.url=jdbc:h2:mem:mybatis_minimal;DB_CLOSE_DELAY=-1
jdbc.username=sa
jdbc.password=
```

This is a configuration for an embedded in-memory database for local learning. The values above describe the connection contract; the Java code below declares them directly and does not automatically read a properties file.

### 3.1. Meaning of the JDBC URL

Breaking down the URL:

```text
jdbc:h2:                       -> H2 JDBC driver
mem:                           -> Data lives in memory
mybatis_minimal                 -> Name of the in-memory database
DB_CLOSE_DELAY=-1               -> Keep database after the last connection closes,
                                  within the appropriate process lifecycle scope
```

Without keeping the database alive after closing the initialization connection, the application might create the table, close the connection, and then open an empty database on the next access. The `DB_CLOSE_DELAY=-1` parameter prevents that situation in this example.

It does not make the data persistent. Once the Java process exits, do not expect the in-memory database to retain data for the next run.

### 3.2. Same Name Is Not Enough Across Different Processes

Two connections using the URL above inside the same JVM environment can work with the same named database. A SQL tool running in a separate process that also opens `jdbc:h2:mem:mybatis_minimal` does not automatically connect to the running application's memory.

Therefore, do not see an external SQL tool report "table not found" and conclude the application never initialized it. First confirm both sides are actually looking at the same database.

### 3.3. One DataSource for the Entire Path

In the Java example, both the script execution step and `SqlSessionFactory` receive the same `DataSource` object. This makes clear that initialization and queries target the exact same destination.

In larger projects, there may be multiple DataSources. Each initialization script and each Mapper must then be linked to the right data source; a table existing in database A will not help a Mapper querying database B.

## 4. Minimal Table Design

The `app_user` table has five columns:

| Column | Example Type | Constraint | Purpose |
| --- | --- | --- | --- |
| `id` | `BIGINT` | Primary key | Identifier provided by sample data |
| `display_name` | `VARCHAR(100)` | Not NULL | User display name |
| `email` | `VARCHAR(254)` | Not NULL, unique | Demonstrates data constraints |
| `status` | `VARCHAR(16)` | Not NULL, restricted value set | Distinguishes active and locked users |
| `created_at` | `TIMESTAMP` | Not NULL | Predetermined sample timestamp |

Intentional design decisions:

- Use the name `app_user` to avoid short names that easily collide with DBMS keywords.
- Supply keys explicitly so auto-generated key configuration is not yet required.
- Use strings for `status` so enums or custom `TypeHandler`s are not yet needed.
- Have only one table so initialization is not mixed with JOINs and relationships yet.
- Use unquoted identifiers consistently across all SQL.

The `created_at` column in the example represents a timestamp without a time zone. This is an illustrative choice, not a default convention for every application. If real data represents a global instant, redesign the time contract, column type, and Java mapping accordingly.

### 4.1. Table Creation Script

Intended content of resource `db/schema.sql`:

```sql
CREATE TABLE app_user (
    id BIGINT NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    email VARCHAR(254) NOT NULL,
    status VARCHAR(16) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT pk_app_user PRIMARY KEY (id),
    CONSTRAINT uq_app_user_email UNIQUE (email),
    CONSTRAINT ck_app_user_status
        CHECK (status IN ('ACTIVE', 'LOCKED'))
);
```

Primary keys and constraints protect data structure directly at the database level. Do not rely solely on the Java layer to enforce unique IDs or valid statuses, since data may be written through other paths.

The example does not yet create an index on `status`. With three rows, such an index reveals nothing meaningful. Once real data and queries appear, index choices must be based on query predicates, data distribution, and execution plans.

### 4.2. Do Not Use IF NOT EXISTS to Mask Old Structures

This script targets an empty database at initialization time. Re-running it against the same database where the table already exists will raise an error, helping detect lifecycle initialization mistakes.

Adding `IF NOT EXISTS` can avoid a "table already exists" error, yet it does not prove an existing table has the new columns and constraints. Re-runnability of initialization must be explicitly designed, not merely measured by whether the script avoids failing.

## 5. Preparing Predetermined Sample Data

Intended content of `db/data.sql`:

```sql
INSERT INTO app_user (id, display_name, email, status, created_at)
VALUES (1, 'An Nguyễn', 'an@example.com', 'ACTIVE',
        TIMESTAMP '2026-01-10 09:00:00');

INSERT INTO app_user (id, display_name, email, status, created_at)
VALUES (2, 'Bình Trần', 'binh@example.com', 'LOCKED',
        TIMESTAMP '2026-01-11 10:30:00');

INSERT INTO app_user (id, display_name, email, status, created_at)
VALUES (3, 'Chi Lê', 'chi@example.com', 'ACTIVE',
        TIMESTAMP '2026-01-12 14:15:00');
```

The dataset includes two statuses to verify that filtering actually works. If all three rows were `ACTIVE`, a query missing a `WHERE` clause could still return seemingly plausible results.

IDs, emails, and timestamps are fixed so results are reproducible. SQL resources must be saved and read as UTF-8 to preserve Vietnamese names properly.

Do not call current time functions or generate random IDs for this example when the goal is straightforward result comparison. Data that changes across runs adds effort diagnosing failures unrelated to MyBatis.

### 5.1. Expected Results

| Check | Result |
| --- | --- |
| Count all rows | 3 |
| Count `ACTIVE` rows | 2 |
| Count `LOCKED` rows | 1 |
| Find ID 1 | An Nguyễn |
| Find ID 99 | No rows |
| List ACTIVE ordered by ID | ID 1, then ID 3 |

SQL without `ORDER BY` does not guarantee result order. Therefore, whenever the example expects an ordered list, the test query must also specify the ordering.

## 6. Organizing Resources and Initialization Order

Illustrative layout in a standard Java project:

```text
src/main/java/example/setup/MinimalDatabaseDemo.java
src/main/resources/db/schema.sql
src/main/resources/db/data.sql
```

These are illustrative paths for a project applying this lesson. Both scripts must be placed on the runtime classpath, not merely exist in the IDE's source tree.

Order to maintain:

```text
1. JDBC driver present on runtime classpath
2. Create DataSource with right URL and credentials
3. Open connection to target database
4. Run schema.sql
5. Run data.sql
6. Verify data with JDBC
7. Create SqlSessionFactory and invoke Mapper
```

MyBatis does not automatically create tables simply because you declare a Mapper. Nor does naming a resource `schema.sql` make plain MyBatis execute it automatically. The example uses an explicit initialization step.

If using Spring Boot, the framework may offer SQL initialization mechanisms depending on configuration and conditions. Avoid having both the framework auto-initialize and your own code run the same scripts without a clear ownership design.

## 7. Verify Connectivity Before Verifying the Mapper

Once you have a DataSource, a JDBC check can isolate the connection layer:

```java
try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement();
     ResultSet resultSet = statement.executeQuery("SELECT 1")) {
    if (!resultSet.next() || resultSet.getInt(1) != 1) {
        throw new IllegalStateException("Could not verify connection");
    }
}
```

`SELECT 1` fits the H2 environment in this example. It confirms a simple SQL statement can execute, though it does not prove the table and sample data exist yet.

After running the schema and sample data, check further:

```sql
SELECT COUNT(*) FROM app_user;

SELECT id, display_name, email, status
FROM app_user
ORDER BY id;

SELECT id, display_name
FROM app_user
WHERE status = 'ACTIVE'
ORDER BY id;
```

If these three queries do not produce expected results, fix initialization or connectivity before investigating Mappers, `resultMap`, or `TypeHandler`.

## 8. Java Example Connecting the Entire Flow

The example below uses `UnpooledDataSource` to minimize configuration and illustrate the flow clearly. This is not a guide for choosing a connection pool in production.

The Mapper uses annotations to keep the example self-contained. SQL is still written by the developer; `@Results` explicitly maps the `display_name` column to the `displayName` property.

```java
package example.setup;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;

import javax.sql.DataSource;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.jdbc.ScriptRunner;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MinimalDatabaseDemo {

    public static void main(String[] args) throws Exception {
        DataSource dataSource = new UnpooledDataSource(
            "org.h2.Driver",
            "jdbc:h2:mem:mybatis_minimal;DB_CLOSE_DELAY=-1",
            "sa",
            ""
        );

        try (Connection connection = dataSource.getConnection()) {
            runScript(connection, "/db/schema.sql");
            runScript(connection, "/db/data.sql");
            verifyRowCount(connection);
        }

        Environment environment = new Environment(
            "minimal",
            new JdbcTransactionFactory(),
            dataSource
        );

        Configuration configuration = new Configuration(environment);
        configuration.addMapper(UserMapper.class);

        SqlSessionFactory factory = new SqlSessionFactoryBuilder()
            .build(configuration);

        try (SqlSession session = factory.openSession()) {
            UserMapper mapper = session.getMapper(UserMapper.class);
            List<UserRow> activeUsers = mapper.findByStatus("ACTIVE");

            if (activeUsers.size() != 2
                    || !Long.valueOf(1L).equals(activeUsers.get(0).getId())
                    || !Long.valueOf(3L).equals(activeUsers.get(1).getId())) {
                throw new IllegalStateException("Unexpected Mapper result");
            }

            for (UserRow user : activeUsers) {
                System.out.println(
                    user.getId() + " | " + user.getDisplayName()
                );
            }
        }
    }

    private static void runScript(
            Connection connection,
            String resource) throws Exception {
        InputStream input = Objects.requireNonNull(
            MinimalDatabaseDemo.class.getResourceAsStream(resource),
            "Resource not found: " + resource
        );

        try (Reader reader = new InputStreamReader(
                input, StandardCharsets.UTF_8)) {
            ScriptRunner runner = new ScriptRunner(connection);
            runner.setStopOnError(true);
            runner.setAutoCommit(true);
            runner.setLogWriter(null);
            runner.runScript(reader);
        }
    }

    private static void verifyRowCount(
            Connection connection) throws Exception {
        try (Statement statement = connection.createStatement();
             ResultSet resultSet = statement.executeQuery(
                 "SELECT COUNT(*) FROM app_user")) {
            if (!resultSet.next() || resultSet.getLong(1) != 3L) {
                throw new IllegalStateException("Sample data is incorrect");
            }
        }
    }

    public interface UserMapper {
        @Select("SELECT id, display_name FROM app_user "
              + "WHERE status = #{status} ORDER BY id")
        @Results({
            @Result(column = "id", property = "id", id = true),
            @Result(column = "display_name", property = "displayName")
        })
        List<UserRow> findByStatus(@Param("status") String status);
    }

    public static class UserRow {
        private Long id;
        private String displayName;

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
    }
}
```

Expected printed output:

```text
1 | An Nguyễn
3 | Chi Lê
```

The checks in the code serve to verify sample data and the access path, not as a full application test suite. The example must be placed in a project with the dependencies and resources noted earlier before running.

### 8.1. Why Use ScriptRunner?

`ScriptRunner` is a MyBatis utility that reads a `Reader` containing SQL statements. This avoids manually splitting strings by semicolons during initialization.

Writing `sql.split(";")` manually can break when semicolons appear inside string literals, comments, or complex syntax. For larger scripts and migration needs, use a dedicated migration tool rather than expanding a hand-rolled SQL splitter.

The two scripts in this lesson contain only simple semicolon-terminated statements without stored procedures or custom delimiters.

### 8.2. Meaning of Auto-Commit in the Example

The initialization step enables auto-commit to make each statement's behavior easy to observe. Do not assume the entire table creation and data load form a single atomic transaction.

If the third `INSERT` statement fails, earlier statements may have already succeeded. DDL also has DBMS-dependent transaction rules. For a disposable learning database, the simple approach is to fix the error and re-run against a fresh empty database.

In the query step, `SqlSession` only performs a `SELECT`. When moving to `INSERT` or `UPDATE` via Mappers, design commit/rollback or Spring transaction integration explicitly; do not copy the initialization step's assumptions into business operations.

### 8.3. Why Not SELECT All Columns?

The Mapper in the example only needs ID and display name, so the SQL retrieves only those two columns. A table can contain more columns than a specific query's result model.

Time mapping and custom `TypeHandler`s can be learned later without complicating the first verification. Selecting explicit columns also makes the relationship between the `SELECT` and the Java object easier to observe.

## 9. Data Lifecycle and Re-Runnability

### 9.1. Running in a Fresh Java Process

Each run in a fresh JVM starts with a fresh in-memory database. The schema and sample data are recreated in the right order.

This is the example's simple reproducibility model. It avoids needing a drop-table script in an introductory lesson.

### 9.2. Running Multiple Times in the Same JVM

If an environment reuses the same JVM and the same database name, `DB_CLOSE_DELAY=-1` can keep the old schema alive after all connections close. The next initialization may report that the table already exists or keys collide.

Deliberate options include:

- Generate a distinct database name per test run and use that URL consistently throughout the run.
- Manage the database at the test-suite level and initialize it once per chosen lifecycle.
- Design a cleanup and reload mechanism inside a dedicated test environment.

If choosing a unique name per run, change it only in the shared configuration source. Do not generate one random URL when loading the schema and another when querying, as that creates two different databases.

### 9.3. Moving to a Disk-Backed or Server Database

Persistent data survives across runs, so simple table-creation scripts cannot serve as a schema upgrade mechanism.

When persisting data long-term, determine:

- Who creates the database and access accounts.
- How the schema is versioned and upgraded.
- Whether sample data is permitted in that environment.
- Whether DDL initialization privileges are separated from application runtime privileges.

Migration tools such as Flyway or Liquibase help manage versioned changes. Their role differs from MyBatis: migrations manage schema structure and change history; Mappers perform the application's data access operations.

## 10. Integrating into Spring Boot Without Overlapping Responsibilities

When using Spring Boot, MyBatis still needs a `DataSource` pointing to a ready schema. How beans are created and data is initialized may differ from the plain Java example.

Establish one primary initialization path:

| Organization Style | Who Owns Creating/Upgrading the Schema? |
| --- | --- |
| Plain Java example in this lesson | Initialization code calling `ScriptRunner` |
| Spring Boot SQL initialization | Framework per application configuration |
| Versioned migrations | Configured migration tool |
| Operations-provisioned schema | Deployment and database administration workflow |

Do not put script execution into every Mapper call or every HTTP request. The schema is a prerequisite for data access, not a recurring task of business queries.

Furthermore, do not create a plain Java `SqlSessionFactory` alongside Spring Boot configuration just to work around a "table not found" error without inspecting the `DataSource`. Doing so can leave the application with multiple data access configurations and make errors harder to trace.

## 11. Diagnosing by Error Layer

| Symptom | Possibility to Check | Direction of Investigation |
| --- | --- | --- |
| `org.h2.Driver` not found | Driver missing from runtime classpath | Check dependencies and launch command |
| Cannot establish connection | Wrong URL or credentials | Check JDBC contract before Mapper |
| `db/schema.sql` not found | Resource not packaged or wrong path | Check classpath and resource loading |
| Table does not exist | Script did not run or different database/schema | Compare URL, process, and initialization order |
| Table already exists | Repeated initialization on existing database | Identify database lifecycle and initialization owner |
| Duplicate primary key or email | Reloading sample data into populated table | Fix reload strategy; do not drop constraints to hide errors |
| Garbled Vietnamese text | File encoding or display environment | Verify UTF-8 on save/read and distinguish console display issues |
| JDBC works but Mapper fails | Mapper registration, statement, or mapping error | Investigate MyBatis config after data foundation passes |
| Returns all three rows instead of two | Incorrect filter condition | Check SQL and parameter names |
| Right two rows but unstable order | Missing `ORDER BY` | Specify ordering in SQL |

A helpful breakdown:

```text
Cannot connect
    -> JDBC driver, URL, credentials

Connects but table missing
    -> Database, schema, lifecycle, initialization

Table exists but wrong data
    -> Sample data script, repeated loading, transactions

JDBC returns right data, Java receives wrong data
    -> Statement, parameters, result mapping, TypeHandler
```

Working from the outside in avoids tweaking Mappers to fix a bug that actually resides in the database.

## 12. What the Minimal Example Does Not Prove

Running the example confirms a basic connection and mapping path. It does not prove:

- The SQL is compatible with your actual deployment DBMS.
- Queries perform well over millions of rows.
- Multi-operation transactions roll back properly.
- Caching has an appropriate consistency policy.
- Batching uses proper batch sizes and error handling.
- Date/time, enum, or specialized types convert as business rules require.

Those aspects must be added through subsequent lessons and appropriate tests. A small, clear data foundation makes each added mechanism easier to observe because you know the initial state and expected results.

## 13. Self-Check Exercises

1. Why does using the same H2 URL in a separate SQL tool not guarantee seeing the application's tables?
2. If you create a table, close the connection, and a `SELECT` reports the table is missing, what should you check first?
3. Why does the sample data need both `ACTIVE` and `LOCKED` rows?
4. Why is `CREATE TABLE IF NOT EXISTS` insufficient to prove the current schema is correct?
5. Why does mapping `display_name` to `displayName` with `@Results` make the example easy to verify?
6. If re-running reports duplicate emails, should you remove the `UNIQUE` constraint so the example runs through?
7. When migrating from H2 to a deployment DBMS, what must be re-verified?

**Answer Key:**

1. An in-memory database is tied to a process environment; the same URL in another JVM can create a separate database.
2. Check whether the URL is consistent, the database lifecycle after connection close, the active schema, and whether scripts ran against the right target.
3. To catch SQL missing or mis-specifying the filter condition; expected results must distinguish between cases.
4. It can preserve an old table missing columns or constraints without updating the structure.
5. It makes column-to-property conversion explicit, avoiding reliance on an implicit naming option not yet introduced.
6. No. Fix the reload process or database lifecycle; constraints are part of the data contract.
7. Re-verify driver, URL, credentials, schema, DDL/DML syntax, data types, time handling, constraints, and transaction behavior on the target system.

Completing this setup means you can point to **where the data lives, which structure exists, which sample data was loaded, and which `SELECT` query confirms it**. From this foundation, learning Mappers, `SqlSession`, `resultMap`, and advanced data access mechanisms has a stable starting point.