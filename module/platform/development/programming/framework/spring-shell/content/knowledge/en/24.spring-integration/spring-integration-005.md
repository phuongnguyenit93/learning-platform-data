# Connecting to Databases and Closing Resources After Processing

A Spring Shell application can provide commands to query, create, or update data in a database. Commands are the interface for operators; connecting to the database, running SQL, and managing transactions should reside in Spring business beans.

Spring Boot auto-configures a **DataSource** from connection properties and can provide **JdbcTemplate**, **NamedParameterJdbcTemplate**, or **JdbcClient** for data access. These abstractions manage acquiring and releasing JDBC resources, relieving commands from manually opening and closing connections on every invocation.

When direct JDBC is needed, the application must close **ResultSet** and **Statement** after processing. Connections must be returned to the pool properly; if participating in a Spring-managed transaction, a transaction-aware release mechanism must be used. This lesson combines Spring Shell 4, Spring Boot 4, and Spring JDBC to illustrate these rules.

## 1. Connection architecture from command to database

A maintainable design separates responsibilities into layers:

| Component | Responsibility |
|---|---|
| Spring Shell command | Receive options/arguments, call service, and present results |
| Application service | Coordinate business logic and define transaction boundaries |
| Repository/DAO | Run SQL queries and map results |
| JdbcTemplate/JdbcClient | Manage JDBC resources, execute SQL, and translate errors |
| DataSource | Provide connections from the connection pool |
| JDBC driver | Communicate with the database management system |

Typical call flow:

~~~mermaid
flowchart TD
    A["User invokes command"] --> B["Spring Shell @Command"]
    B --> C["Application service"]
    C --> D["Repository"]
    D --> E["JdbcTemplate / JdbcClient"]
    E --> F["DataSource / connection pool"]
    F --> G["JDBC Driver"]
    G --> H[("Database")]
    H --> G
    G --> F
    F --> E
    E --> D
    D --> C
    C --> B
    B --> I["Display result"]
~~~

Commands should not hold **Connection**, **PreparedStatement**, or **ResultSet** in fields. Those objects represent short-lived resources unsuitable for Spring-managed singleton command beans.

## 2. Adding JDBC and driver dependencies

With Spring Boot 4 and Spring Shell 4, dependencies can be declared with Gradle:

~~~gradle
dependencies {
    implementation("org.springframework.shell:spring-shell-starter")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")
}
~~~

In this example:

- **spring-shell-starter** provides the Spring Shell foundation.
- **spring-boot-starter-jdbc** provides Spring JDBC and JDBC auto-configuration components.
- **postgresql** is the JDBC driver for PostgreSQL and is only needed at runtime.

If using MySQL, replace the driver with the corresponding dependency:

~~~gradle
runtimeOnly("com.mysql:mysql-connector-j")
~~~

Use Spring Boot dependency management and the Spring Shell BOM or Spring Initializr's dependency management to keep versions compatible. Spring Shell 4 requires Spring Boot 4 and Spring Framework 7.

Spring Boot prefers HikariCP when available on the classpath. When using **spring-boot-starter-jdbc**, HikariCP is included as the default connection pool dependency. There is no need to create a pool manually in code for typical cases.

## 3. Configuring DataSource via application.yml

Spring Boot reads connection configuration under the **spring.datasource** prefix. Example for PostgreSQL:

~~~yaml
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/taskdb}
    username: ${DB_USERNAME:task_app}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 30000
      idle-timeout: 600000
~~~

Environment variables keep deployment environment details outside source code. Never commit real database passwords to Git or package them in distributed configuration files.

Spring Boot usually infers the JDBC driver from the URL. If the URL is PostgreSQL, the PostgreSQL driver must be on the runtime classpath. Set **driver-class-name** only when overriding default inference is necessary.

Commonly used pool properties:

| Property | Meaning |
|---|---|
| **maximum-pool-size** | Maximum number of connections in the pool |
| **minimum-idle** | Minimum number of idle connections the pool tries to maintain |
| **connection-timeout** | Maximum time to wait for a connection from the pool |
| **idle-timeout** | Duration an idle connection can remain in the pool |

Do not increase pool size arbitrarily. Total connections across all application instances must stay within database limits. When the pool is exhausted, new commands may wait or time out.

## 4. Spring Boot auto-configures DataSource and JdbcTemplate

When the JDBC starter, driver, and appropriate configuration are present, Spring Boot creates a **DataSource** bean. The application injects this bean into components needing database connectivity.

Spring Boot also auto-configures **JdbcTemplate** and **NamedParameterJdbcTemplate**. You can inject them directly via constructor:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class DatabaseHealthRepository {

    private final JdbcTemplate jdbcTemplate;

    public DatabaseHealthRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public int ping() {
        return jdbcTemplate.queryForObject("select 1", Integer.class);
    }
}
~~~

There is no need to instantiate a new **JdbcTemplate** in every command. Inject the configured bean to share the DataSource and Spring JDBC settings.

If the application declares its own **DataSource** bean, the default DataSource auto-configuration no longer applies. Spring Boot can still configure JDBC components based on that DataSource if matching conditions are met. Verify the pool, transaction manager, and bean lifecycle when replacing default configuration.

## 5. Using JdbcTemplate to query and update

**JdbcTemplate** manages repetitive JDBC steps:

- Acquiring a connection from the DataSource.
- Creating and executing statements.
- Iterating the ResultSet or passing results through callbacks.
- Closing statements and result sets.
- Releasing the connection properly.
- Translating SQLException into Spring DAO's exception hierarchy.

Example repository reading a list of tasks:

~~~java
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class TaskRepository {

    private final JdbcTemplate jdbcTemplate;

    public TaskRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public List<TaskSummary> findByStatus(String status) {
        return jdbcTemplate.query(
                """
                select id, title, status
                from task
                where status = ?
                order by id
                """,
                (rs, rowNum) -> new TaskSummary(
                        rs.getLong("id"),
                        rs.getString("title"),
                        rs.getString("status")
                ),
                status
        );
    }

    public int insert(String title) {
        return jdbcTemplate.update(
                "insert into task(title, status) values (?, ?)",
                title,
                "OPEN"
        );
    }
}
~~~

Result DTO:

~~~java
public record TaskSummary(
        long id,
        String title,
        String status) {
}
~~~

The **?** mark is a PreparedStatement placeholder. User-supplied values are passed separately as parameters rather than concatenated into the SQL string. This prevents SQL injection and ensures proper value quoting.

The **RowMapper** callback should only read data from the current row and build an object. Do not close the ResultSet or Connection inside the callback because JdbcTemplate manages their lifecycle.

## 6. Using NamedParameterJdbcTemplate or JdbcClient

When a SQL statement has many parameters, named parameters make the query easier to read:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class NamedTaskRepository {

    private final NamedParameterJdbcTemplate jdbc;

    public NamedTaskRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<TaskSummary> findByStatus(String status) {
        return jdbc.query(
                """
                select id, title, status
                from task
                where status = :status
                order by id
                """,
                Map.of("status", status),
                (rs, rowNum) -> new TaskSummary(
                        rs.getLong("id"),
                        rs.getString("title"),
                        rs.getString("status")
                )
        );
    }
}
~~~

Spring Boot auto-configures **NamedParameterJdbcTemplate** on top of JdbcTemplate. It delegates to JdbcTemplate underneath for execution and resource management.

Spring Framework also provides **JdbcClient** for writing queries with a fluent API. Spring Boot auto-configures JdbcClient when NamedParameterJdbcTemplate is present. Use it if you prefer a cleaner API; connection management rules are still handled by Spring JDBC.

~~~java
import java.util.List;

import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
public class JdbcClientTaskRepository {

    private final JdbcClient jdbcClient;

    public JdbcClientTaskRepository(JdbcClient jdbcClient) {
        this.jdbcClient = jdbcClient;
    }

    public List<TaskSummary> findByStatus(String status) {
        return jdbcClient.sql("""
                        select id, title, status
                        from task
                        where status = :status
                        order by id
                        """)
                .param("status", status)
                .query((rs, rowNum) -> new TaskSummary(
                        rs.getLong("id"),
                        rs.getString("title"),
                        rs.getString("status")
                ))
                .list();
    }
}
~~~

Choose an abstraction that fits the project and use it consistently. Avoid mixing multiple access styles just for a simple query.

## 7. Placing transactions on the application service

A command might invoke multiple repository operations. If the operations must succeed or fail together, place the transaction on the service method:

~~~java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TaskService {

    private final TaskRepository taskRepository;

    public TaskService(TaskRepository taskRepository) {
        this.taskRepository = taskRepository;
    }

    @Transactional(readOnly = true)
    public List<TaskSummary> list(String status) {
        return taskRepository.findByStatus(status);
    }

    @Transactional
    public void create(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Task title must not be blank.");
        }
        taskRepository.insert(title.strip());
    }
}
~~~

**@Transactional(readOnly = true)** indicates a read-only transaction. **@Transactional** on write methods lets Spring commit on success and roll back when an exception matches rollback rules.

JdbcTemplate uses **DataSourceUtils** to acquire connections. If a transaction is active, it uses the connection bound to that transaction. Consequently, multiple JdbcTemplate operations inside the same transaction share the connection and commit or roll back together.

Place transaction boundaries on the service instead of the command. Especially in an interactive shell, never open a transaction before prompting the user or hold a connection while the user is thinking. Only start a transaction once all input has been collected and business execution is ready.

## 8. Integrating Spring Shell 4 commands with services

In Spring Shell 4, command annotations are placed on methods of a Spring bean. When running with Spring Boot, command scanning is auto-configured; there is no need for Spring Shell 3's legacy **@ShellComponent** and **@ShellMethod** annotations.

Example command calling a service:

~~~java
import java.io.PrintWriter;
import java.util.List;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class TaskCommands {

    private final TaskService taskService;

    public TaskCommands(TaskService taskService) {
        this.taskService = taskService;
    }

    @Command(
            name = {"task", "list"},
            description = "List tasks by status."
    )
    public void list(
            @Option(longName = "status", defaultValue = "OPEN") String status,
            CommandContext context) {

        List<TaskSummary> tasks = taskService.list(status);
        PrintWriter out = context.outputWriter();

        if (tasks.isEmpty()) {
            out.println("No matching tasks.");
        }
        else {
            for (TaskSummary task : tasks) {
                out.printf(
                        "%d | %s | %s%n",
                        task.id(),
                        task.title(),
                        task.status()
                );
            }
        }

        out.flush();
    }

    @Command(
            name = {"task", "create"},
            description = "Create a new task."
    )
    public String create(
            @Argument(index = 0, description = "Task title") String title) {
        taskService.create(title);
        return "Task created.";
    }
}
~~~

The command only forwards input to the service and presents the result. It does not know how to open connections, create PreparedStatements, or close ResultSets.

Do not hold **TaskService**, **JdbcTemplate**, or repositories in static variables. Let Spring inject beans via constructor so the container manages dependencies and transaction proxies.

## 9. Closing resources when using JdbcTemplate

With JdbcTemplate, you normally do not need to write **finally** or **try-with-resources** blocks for connections, statements, and result sets created by the template.

Example:

~~~java
List<TaskSummary> tasks = jdbcTemplate.query(
        "select id, title, status from task where status = ?",
        rowMapper,
        status
);
~~~

After the query completes, JdbcTemplate closes the ResultSet and Statement, then releases the connection. If the connection belongs to an active transaction, Spring retains it until the transaction ends; otherwise, the connection is returned to the DataSource/pool.

Do not call **connection.close()** or **dataSource.close()** from a command when using JdbcTemplate. You do not own the internal connection the template uses. The DataSource and pool are beans managed by Spring.

## 10. Closing resources when using raw JDBC

Occasionally direct JDBC APIs are needed because a third-party library requires a Connection or a query needs custom handling. When acquiring a connection outside a Spring transaction, use **try-with-resources**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public class RawJdbcTaskReader {

    private static final String SQL =
            "select id, title, status from task where status = ?";

    private final DataSource dataSource;

    public RawJdbcTaskReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<TaskSummary> findOpenTasks() throws SQLException {
        List<TaskSummary> tasks = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(SQL)) {

            statement.setString(1, "OPEN");

            try (ResultSet resultSet = statement.executeQuery()) {
                while (resultSet.next()) {
                    tasks.add(new TaskSummary(
                            resultSet.getLong("id"),
                            resultSet.getString("title"),
                            resultSet.getString("status")
                    ));
                }
            }
        }

        return tasks;
    }
}
~~~

Resources are closed in reverse order of acquisition:

1. **ResultSet** closes first.
2. **PreparedStatement** closes next.
3. **Connection** is closed last.

If an exception occurs mid-loop, Java still closes all resources. For connections borrowed from a pool, calling **close()** typically returns the connection to the pool for reuse rather than closing the physical database socket.

Do not store Connections or Statements in fields to reuse in a subsequent command. Each operation must acquire and release resources within its own execution scope.

## 11. Raw JDBC inside a Spring transaction

The previous example used **DataSource.getConnection()** and **try-with-resources** for a standalone JDBC operation. If a method is executing inside a Spring-managed transaction, acquiring a connection directly from the DataSource may fail to participate in the transaction-bound connection.

When raw JDBC is required while still participating in a Spring transaction, use **DataSourceUtils**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class TransactionAwareTaskReader {

    private final DataSource dataSource;

    public TransactionAwareTaskReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Transactional(readOnly = true)
    public long countOpenTasks() throws SQLException {
        Connection connection = DataSourceUtils.getConnection(dataSource);
        try {
            try (PreparedStatement statement =
                         connection.prepareStatement(
                                 "select count(*) from task where status = ?")) {
                statement.setString(1, "OPEN");

                try (ResultSet resultSet = statement.executeQuery()) {
                    resultSet.next();
                    return resultSet.getLong(1);
                }
            }
        }
        finally {
            DataSourceUtils.releaseConnection(connection, dataSource);
        }
    }
}
~~~

Here, **ResultSet** and **PreparedStatement** are still closed via try-with-resources. The connection is released via **DataSourceUtils.releaseConnection()** instead of closing directly in try-with-resources.

If the connection is currently bound to the thread by the transaction manager, **releaseConnection()** does not close it immediately. The transaction manager releases the connection when the transaction completes. If no transaction is bound to the connection, the helper closes or returns it to the pool.

Do not write the following when obtaining a connection from DataSourceUtils:

~~~java
try (Connection connection = DataSourceUtils.getConnection(dataSource)) {
    // JDBC operation
}
~~~

Try-with-resources calls close as soon as the block exits. That can close a transaction-managed connection before the transaction finishes. Use DataSourceUtils's **getConnection()** and **releaseConnection()** pair.

If legacy code requires a standard DataSource and calls **getConnection()** itself, consider **TransactionAwareDataSourceProxy**. For new code, prefer JdbcTemplate or DataSourceUtils.

## 12. Distinguishing Connection, DataSource, and connection pool

The three objects have different lifecycles:

| Object | Lifecycle | Managed by |
|---|---|---|
| **DataSource** | Lives in the application context | Spring container |
| **Connection pool** | Lives alongside the DataSource | Spring container and pool implementation |
| **Connection** | Borrowed for one operation or transaction | JdbcTemplate, DataSourceUtils, or JDBC code |
| **PreparedStatement** | Within a single query/update | Template or try-with-resources |
| **ResultSet** | While reading query results | Template or try-with-resources |

Do not close the DataSource after each command. When the Spring Boot application shuts down, the application context destroys the DataSource bean and the pool closes its physical connections. Closing the pool belongs to application lifecycle, not a single query's lifecycle.

With a pool like HikariCP, **Connection.close()** on a pooled connection returns it to the pool. Forgetting to close/release leaks connections until the pool is exhausted and other commands block.

## 13. Do not hold connections while waiting for user input

An interactive shell may wait on an operator for several minutes. Never open a transaction or borrow a connection before displaying a prompt.

Flow to avoid:

1. Command acquires a connection.
2. Command opens a transaction.
3. Shell prompts the user for project name and environment.
4. User reads instructions or steps away from the terminal.
5. Only later does the command run SQL and close the connection.

During the wait, the connection and transaction stay held even though the database is idle. This can exhaust the pool, hold locks, or trigger transaction timeouts.

Recommended flow:

1. Collect input in the shell.
2. Validate input and present a preview if needed.
3. User confirms.
4. Call the application service.
5. Service opens a transaction, executes queries, and finishes the transaction.
6. Spring releases the connection.

This is also why you should not place **@Transactional** on an entire command method if it may wait for interactive input.

## 14. Handling database errors and protecting connection details

Spring JDBC translates many SQLException errors into the **DataAccessException** hierarchy. You can catch error types relevant to business logic, but do not swallow every exception and return a success message.

Example command showing only a safe message:

~~~java
try {
    taskService.create(title);
    return "Task created.";
}
catch (DataAccessException ex) {
    logger.error("Failed to save task to the database.", ex);
    return "Unable to save data. Check the connection or try again.";
}
~~~

Do not print JDBC URLs containing credentials, passwords, access tokens, or sensitive SQL parameters to the terminal. When logging, record only details necessary for diagnosis and apply the system's log-redaction policy.

For queries involving user data, always use parameter binding:

~~~java
jdbcTemplate.update(
        "update task set status = ? where id = ?",
        newStatus,
        taskId
);
~~~

Never concatenate user input directly into SQL:

~~~java
// Do not use
String sql = "select * from task where title = '" + title + "'";
~~~

If a command might be retried after a network error or ambiguous timeout, consider idempotency to avoid creating duplicate data.

## 15. Creating schemas and managing database changes

Do not create tables or alter schemas every time a command runs. Schema belongs to application lifecycle and should be managed by a migration tool such as Flyway or Liquibase.

In small development environments, **schema.sql** or **data.sql** can initialize the database. For long-lived deployments, versioned migrations track changes, enforce execution order, and support structured rollbacks.

Example PostgreSQL schema:

~~~sql
create table if not exists task (
    id bigint generated always as identity primary key,
    title varchar(200) not null,
    status varchar(30) not null,
    created_at timestamp with time zone not null default current_timestamp
);
~~~

Repositories and services assume tables already exist before commands run. If the schema is missing, fix migrations or initialization config rather than having each command create tables.

## 16. Testing connections and resource lifecycle

Tests should verify both query results and resource release:

| Test case | Expected outcome |
|---|---|
| Valid DataSource config | Spring context initializes DataSource |
| Invalid URL or credentials | Application reports clear connection error without leaking password |
| Query with results | Repository maps columns accurately |
| Query with no results | Returns empty list or appropriate state |
| Successful insert | Data is persisted and queryable afterward |
| Invalid SQL | Exception translated to DataAccessException |
| Transaction rollback | Changes inside transaction are rolled back on failure |
| Multiple sequential commands | Connections return to pool after each operation |
| Error while reading ResultSet | ResultSet, Statement, and Connection are still released |
| Application shutdown | Pool is closed by Spring along with bean lifecycle |
| Pool exhausted | Timeout and diagnosable error message |
| Long interactive prompt | No connection or transaction is held while waiting |

Use H2 for fast tests or Testcontainers to test against a database matching deployment. Integration tests must check both transactions and how Spring manages connections.

For raw JDBC, use a mock or proxy DataSource to verify **close()** is called in standalone mode and **DataSourceUtils.releaseConnection()** is used when a Spring transaction manages the connection. Do not only verify that the method returns the right value; verify the resource release path.

## 17. Common issues

| Symptom | Cause | Solution |
|---|---|---|
| Cannot create DataSource | Missing URL, driver, or credentials | Check spring.datasource.* and runtime driver |
| Cannot inject JdbcTemplate | Missing spring-boot-starter-jdbc or faulty DataSource config | Check dependencies and auto-configuration |
| Connection pool exhausted | Connection not released or long-running transactions | Use JdbcTemplate, try-with-resources, or DataSourceUtils properly |
| Command hangs then times out | Holding connection during user prompt | Only call service after collecting input |
| Transaction does not roll back query | Code uses a connection not bound to the transaction | Use JdbcTemplate or DataSourceUtils |
| ResultSet closed too early | Closed ResultSet before finishing reads | Keep reads inside callback or try-with-resources |
| SQL injection | Concatenating input directly into SQL | Use placeholders and parameter binding |
| Database password appears in logs | Configuration or exception logs are unfiltered | Mask credentials and minimize sensitive log details |
| Closing DataSource after every command | Confused pool lifecycle with borrowed connection | Let Spring container manage DataSource |
| Connection held after command ends | Forgot to close/release connection | Audit all return and exception paths |
| Data partially written | Transaction does not span atomic operations | Place @Transactional on the application service |
| Table creation repeated inside command | Mixing schema lifecycle into business commands | Use Flyway, Liquibase, or init scripts |

## 18. Checklist for integrating Spring Shell with a database

- [ ] Added spring-boot-starter-jdbc and the right JDBC driver for the database.
- [ ] Configured DataSource via environment variables or secret store.
- [ ] Checked connection pool settings and appropriate connection limits.
- [ ] DataSource is managed by the Spring container.
- [ ] Repositories use JdbcTemplate, NamedParameterJdbcTemplate, or JdbcClient.
- [ ] SQL uses parameter binding rather than concatenating input strings.
- [ ] Commands only receive input and invoke application services.
- [ ] Transactions are placed at business boundaries.
- [ ] Connections or transactions are never held while waiting on prompts.
- [ ] Raw JDBC uses try-with-resources for Statement and ResultSet.
- [ ] Raw JDBC inside transactions uses DataSourceUtils.getConnection/releaseConnection.
- [ ] Never manually close the DataSource or a template-managed connection.
- [ ] Credentials and sensitive data are not logged.
- [ ] Schema is managed by migrations.
- [ ] Tests exist for rollback, query errors, and resource release.

When Spring Shell commands act purely as the interface while services and repositories manage queries, transactions, and resources, the application can reuse business logic across other channels and avoid holding connections longer than necessary. Prefer Spring JDBC abstractions; use raw JDBC only for clear reasons and always release resources in line with the active transaction mechanism.

## References

- [Spring Boot 4 — SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — DataSource configuration, connection pools, JdbcTemplate, NamedParameterJdbcTemplate, and JdbcClient.
- [Spring Boot 4 — Data Access How-to](https://docs.spring.io/spring-boot/how-to/data-access.html) — configuring and customizing DataSource.
- [Spring Framework 7 — JDBC Core](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html) — JdbcTemplate, queries, updates, callbacks, and error handling.
- [Spring Framework 7 — Controlling Database Connections](https://docs.spring.io/spring-framework/reference/data-access/jdbc/connections.html) — DataSourceUtils and transaction-bound connections.
- [Spring Framework 7 API — DataSourceUtils](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jdbc/datasource/DataSourceUtils.html) — getConnection, releaseConnection, and identifying transactional connections.
- [Spring Shell 4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — declaring commands on Spring-managed beans and automatic registration with Spring Boot.
- [Spring Shell 4 API — Argument](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html) — declaring positional arguments for commands.
- [Spring Shell 4 API — Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html) — declaring options, long names, default values, and required flags.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — command annotation changes and Spring Boot 4 integration.
- [Java SE — AutoCloseable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/AutoCloseable.html) — resource closing contract and try-with-resources.
