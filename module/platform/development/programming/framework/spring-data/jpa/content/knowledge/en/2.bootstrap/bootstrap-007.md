# Configuring SQL logging and bind-parameter tracing per environment

When bootstrapping a Spring Data JPA application, SQL logs help check whether Hibernate generates the right queries, joins the right tables, and calls the database at the expected time. Parameter logging goes a step further: showing which values are bound to the placeholders of a prepared statement.

The two types of logs serve different purposes and carry different costs. A configuration suitable for a development machine using synthetic data may not be suitable for staging with a copy of real data or for production.

In the **Getting Started** chapter, this lesson configures logging by profile, explains how to read SQL and bind parameters, and points out the limitations of using logs to diagnose persistence. Examples follow Spring Boot 3.5 and Hibernate ORM 6.6; logger names should be verified against the actual Hibernate version.

## 1. Identify the right layer that produces logs

Simple query flow:

```mermaid
flowchart LR
    R[Spring Data JPA Repository] --> J[JPQL hoặc truy vấn được suy ra]
    J --> H[Hibernate ORM]
    H --> S[SQL và JDBC parameter binding]
    S --> D[JDBC driver]
    D --> DB[Cơ sở dữ liệu]
```

Spring Data JPA creates or receives the query at the repository level. Hibernate translates it into SQL according to the mapping and dialect, then binds values via JDBC.

Therefore, enabling DEBUG for the application's repository package does not automatically enable Hibernate SQL logging. Similarly, enabling Hibernate's SQL logger does not guarantee seeing every statement executed by a migration tool, JdbcTemplate, or stored procedure outside Hibernate.

Queries derived from method names and queries declared with @Query can both go through the provider to generate SQL. See [Spring Data JPA: Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

## 2. Distinguish three commonly confused mechanisms

| Configuration | Purpose |
|---|---|
| `spring.jpa.show-sql` | Instructs the provider to display SQL via the corresponding mechanism |
| Logger `org.hibernate.SQL` | Logs SQL statements through the logging framework |
| Logger `org.hibernate.orm.jdbc.bind` | Logs Hibernate 6 parameter binding information |
| Logger `org.hibernate.orm.jdbc.extract` | Logs information about extracting values from a JDBC result |
| `hibernate.format_sql` | Formats SQL for readability |
| `hibernate.highlight_sql` | Colorizes SQL using ANSI codes when applicable |

With Hibernate, show_sql is a mechanism that writes SQL to the console; the SQL logger goes through the logging system with levels, appenders, and formatting configuration.

For centralized management, the examples in this lesson use the logger and keep show-sql=false. Do not enable both at the same time out of habit because it can produce duplicate output and make it unclear which source is logging.

The SHOW_SQL, FORMAT_SQL, and HIGHLIGHT_SQL properties are described in [Hibernate JdbcSettings](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/JdbcSettings.html).

Enabling format_sql does not enable the logger. Nor does it change the meaning of a query, add indexes, or improve the execution plan.

## 3. Observation levels to choose separately

A diagnostic question should determine the logging level:

| Question | Data typically needed |
|---|---|
| Are queries being executed? | SQL at DEBUG |
| Are identical SELECTs being repeated? | SQL and request context |
| Are bound values wrong? | SQL and bind TRACE within a controlled scope |
| Is result mapping having issues? | Extract TRACE may be needed in a narrow reproduction |
| Is the query slow because of the database or the application? | Timing, execution plan, and additional telemetry |
| What data is in production queries? | Do not use broad bind logging by default to answer this |

Do not enable TRACE for all of org.hibernate or the entire application just to inspect one parameter. A broad scope can generate a much larger volume of logs and introduce unrelated data into the storage system.

## 4. Baseline configuration that restricts data

Example application.yml:

```yaml
spring:
  jpa:
    show-sql: false
    properties:
      hibernate:
        format_sql: false
        highlight_sql: false

logging:
  level:
    root: INFO
    "org.hibernate.SQL": INFO
    "org.hibernate.orm.jdbc.bind": OFF
    "org.hibernate.orm.jdbc.extract": OFF
```

SQL statements are typically logged by the logger at DEBUG, so the INFO level does not emit those DEBUG lines. Bind and extract are explicitly turned off.

A baseline configuration does not replace managing override sources. Environment variables, command-line arguments, external configuration files, or runtime changes can still alter levels. You must verify the effective configuration in the deployment environment.

Do not place logging.* only in a late-loaded @PropertySource and expect it to properly control logging from bootstrap. Some logging properties are read before context refresh. See [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Hibernate keys in spring.jpa.properties must match the names supported by the provider. In this example, use format_sql; do not arbitrarily change it to format-sql just because many Boot properties use hyphens.

## 5. Local profile enabling only SQL statements

Example application-local.yml:

```yaml
spring:
  jpa:
    show-sql: false
    properties:
      hibernate:
        format_sql: true
        highlight_sql: false

logging:
  level:
    "org.hibernate.SQL": DEBUG
    "org.hibernate.orm.jdbc.bind": OFF
    "org.hibernate.orm.jdbc.extract": OFF
```

Expected results:

- SQL structure is visible.
- `?` placeholders are still used for bind parameters.
- No bind value lines from the disabled categories.
- SQL can be split across lines for readability.
- No ANSI color codes added to stored logs.

Run the executable jar with the local profile:

```powershell
java -jar .\learning-app.jar --spring.profiles.active=local
```

The jar name is an example. The application must have an appropriate datasource and schema configuration before calling a repository.

Profile-specific configuration takes effect only when the profile is activated. Do not set spring.profiles.active inside a profile-specific document itself to activate it. See [Spring Boot: Profiles](https://docs.spring.io/spring-boot/3.5/reference/features/profiles.html).

## 6. Parameter profile must be a deliberate choice

An optional profile, for example application-sql-params.yml:

```yaml
logging:
  level:
    "org.hibernate.SQL": DEBUG
    "org.hibernate.orm.jdbc.bind": TRACE
    "org.hibernate.orm.jdbc.extract": OFF
```

Activate together with the local profile when reproducing with synthetic data:

```powershell
java -jar .\learning-app.jar --spring.profiles.active=local,sql-params
```

The sql-params profile should not be included by default in production or every test profile. A profile name does not inherently know whether the underlying data is safe; staging may also contain real data.

Hibernate 6 separates the bind and extract categories. Bind logs parameters sent down to JDBC, while extract logs values read back; they are not two different names for the same feature. See [Hibernate 6.6 logging categories](https://docs.hibernate.org/orm/6.6/logging/logging.html).

Configuration order and sources can determine the final value when multiple profiles set the same logger. Keep rules clear and check the active profiles of the run.

## 7. Suggested policy by environment

| Environment | SQL DEBUG | Bind TRACE | Format | Usage |
|---|---|---|---|---|
| Local with synthetic data | When needed | Enable separately when values are needed | Usually enabled | Reproducing and learning mapping/query |
| Pure unit test | Usually irrelevant | No | Not needed | No real persistence |
| JPA integration test | Can enable when diagnosing | Fixture data only | As needed | Keep CI output concise |
| Staging | Narrow and time-bounded | Subject to data and granted permissions | Consider | Do not assume staging is always harmless |
| Production | Restricted by default | Off by default | Usually off | Rely on telemetry and controlled diagnostics |

This is an illustrative policy and should be adjusted to the system. What matters is that SQL and parameters have independent decisions, an owner, and a way to restore levels after investigation.

If enabled temporarily during an incident window, specify the target, duration, traffic scope, and log destination. Do not let a diagnostic change become a long-term default without review.

## 8. Reading SQL and bind parameters together

Suppose the project has a Course entity, a status attribute mapped with EnumType.STRING, and an enum CourseStatus containing PUBLISHED.

Repository fragment:

```java
package com.example.course;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository extends JpaRepository<Course, Long> {

    @Query("select c from Course c where c.status = :status")
    List<Course> findForStatus(@Param("status") CourseStatus status);
}
```

Course and CourseStatus are existing types in the project example and are not redefined here because the lesson focuses on logging.

Calling:

```java
repository.findForStatus(CourseStatus.PUBLISHED);
```

Illustrative SQL:

```text
DEBUG org.hibernate.SQL -
    select
        c1_0.id,
        c1_0.status,
        c1_0.title
    from
        courses c1_0
    where
        c1_0.status=?
```

Illustrative bind log:

```text
TRACE org.hibernate.orm.jdbc.bind -
    binding parameter (1:VARCHAR) <- [PUBLISHED]
```

Alias names, column lists, JDBC types, and formatting may differ depending on mapping, dialect, and version. Do not write a business parser relying on this exact illustrative string.

Key points to read:

- SQL references database tables/columns, not necessarily the same as entity/field names.
- `:status` in JPQL has become a JDBC bind position.
- PUBLISHED is the value according to the assumed STRING mapping.
- If a different mapping or converter is used, the bound type and value may change.
- Adding pagination or IN may generate additional parameter positions.

Do not treat the Java parameter name as a guarantee that the JDBC log retains that exact name.

## 9. SQL and parameters do not form an exact interpolated SQL statement

A prepared statement keeps the SQL and values on separate channels. Logs can show part of the binding process, but not every driver and data type has a string form sufficient to paste and re-run.

Do not replace each `?` with text using a simple string replace:

- `?` may appear inside literals or database-specific SQL constructs.
- Date/time, timezone, array, and binary types have their own rules.
- Null needs an accompanying type.
- String values require database-specific escaping.
- Statement and bind logs may interleave across multiple threads.

If you need to reproduce on a database, use a controlled environment and a tool that supports proper parameter binding. Do not copy raw SQL containing real data into shared channels for convenience in discussions.

Logging values does not turn a prepared statement into string concatenation. Conversely, seeing `?` does not prove all dynamic SQL in the application is safe; query construction must still be reviewed.

## 10. Why does SQL show ? without showing values?

Common causes:

1. The SQL logger is at DEBUG, but the bind logger is not at TRACE.
2. Using a Hibernate 5 logger on Hibernate 6.
3. The wrong active profile is used.
4. A higher-priority configuration source is overriding the level.
5. An appender or filter drops TRACE.
6. The statement has no bind parameters in the part being inspected.
7. You are looking at SQL from another tool, not Hibernate.
8. Logs are truncated, aggregated, or filtered by the collection pipeline.

Hibernate 5 typically uses a category such as:

```properties
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
```

Hibernate 6 uses:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

These are two version-specific options, not two lines that always need to be enabled together. The Hibernate 5 binder class can be checked in [BasicBinder API 5.6](https://docs.hibernate.org/orm/5.6/javadocs/org/hibernate/type/descriptor/sql/BasicBinder.html).

Before fixing logging, confirm the actual Hibernate version in the project's dependencies/runtime. Do not rely solely on a configuration snippet copied from an old article.

## 11. Why does calling save not yet show INSERT or UPDATE?

JPA manages a persistence context and may defer SQL until flush or commit. A `save` method returning is not a guarantee that every SQL statement has been sent immediately at that line.

Cases to distinguish:

- An ID generation strategy may force an early INSERT.
- Dirty checking may emit an UPDATE upon flush.
- A query may trigger a flush depending on the flush mode and situation.
- An operation inside a transaction may be rolled back after SQL has been sent.
- An entity retrieved from the persistence context may not require a new SELECT.
- Query/cache behavior may make the number of database hits differ from expectations.

Therefore:

- Seeing an SQL log does not prove the transaction committed.
- Not seeing SQL at a Java line does not by itself prove the logger is broken.
- Do not add flush to every method just to get neat logs.
- When testing, flush intentionally only when the goal requires observing that SQL has been sent.

Flush concepts and the persistence lifecycle should be read alongside the [Hibernate ORM User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/). Logging is an observation tool, not a reason to alter transaction boundaries.

## 12. Managing logs in JPA tests

@DataJpaTest has a showSql option and enables SQL output by default on the annotation. Therefore, a test may continue printing SQL even if the application's baseline configuration disables show-sql.

When you want to use the logger instead of showSql output:

```java
@DataJpaTest(
        showSql = false,
        properties = {
                "logging.level.org.hibernate.SQL=DEBUG",
                "logging.level.org.hibernate.orm.jdbc.bind=OFF"
        })
class CourseRepositoryTest {
    // Các test repository của dự án.
}
```

The snippet is test configuration and needs the project's appropriate imports and test methods. If you want to test binding, use synthetic fixture data and enable TRACE specifically for that diagnostic run.

See [DataJpaTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html).

Do not keep parameter logging just because "it is a test" if the suite connects to real integration data. CI logs also have readers, retention periods, and forwarding pipelines.

When you need to prove a query result is correct, use data assertions. Do not just see a SELECT in the console and mark the test as passing.

## 13. Avoiding duplicate logs and overly broad configurations

If you see a statement printed twice, check:

- Is show-sql enabled at the same time as org.hibernate.SQL DEBUG?
- Is there another JDBC proxy or datasource logger?
- Does appender additivity send the same event to multiple destinations?
- Is the log collector capturing both stdout and a file redundantly?
- Did the statement actually execute twice, or was a single event presented twice?

Do not count console lines to conclude N+1 before eliminating duplicate output.

Spring Boot manages levels via logging.level.<logger-name>. Logger names are case-sensitive; in particular, org.hibernate.SQL contains an uppercase SQL segment. When configuring via environment variables, name conversion can make it difficult to specify names that must preserve case. You can use configuration mechanisms that preserve keys or appropriate logging groups instead of guessing.

A broad log group like sql may also include other SQL technologies. If you are only investigating Hibernate, specific loggers give better scope control. See [Spring Boot: Logging](https://docs.spring.io/spring-boot/3.5/reference/features/logging.html).

## 14. Protecting data at the logging source

Bind logs can contain:

- Emails, phone numbers, and addresses.
- Customer identifiers.
- Access tokens or stored credential data.
- Document contents.
- Sensitive INSERT/UPDATE values.
- Large parameter lists or long payloads.

You do not need extract TRACE to leak data; bind TRACE alone can log input data. SQL text can also contain literals, comments, or internal object names.

Practical options:

1. Prefer reproducing with synthetic data.
2. Enable only the required categories on the required target.
3. Limit diagnostic duration and traffic.
4. Control read permissions, forwarding destinations, and retention periods.
5. Verify actual logs; do not assume the framework masks every value automatically.
6. Restore the configuration once sufficient evidence is gathered.

A regex masking a few fields in an appender does not guarantee recognizing every sensitive SQL value. Not logging parameters in the first place is usually easier to control than trying to sanitize a log stream that has already been distributed.

If real data has already been logged, disabling the logger only stops future records. It does not automatically delete files, copies on collectors, or search indexes.

## 15. Cost and limitations in performance diagnostics

SQL DEBUG and bind TRACE can generate many events, string formatting, and I/O. A statement with many parameters can produce many lines. Extract TRACE can also scale with the volume of data read.

Enabling async logging does not reduce the cost to zero. It shifts part of the work to another thread and may involve queues, backpressure, or log-dropping policies.

When finding slow queries:

- SQL text helps identify the structure.
- Bind values can help identify data distribution, but require control.
- The database execution plan shows how the database executes it.
- Timing needs a clear scope.
- Metrics/tracing can help select which requests to analyze.

Do not use the elapsed time between two SQL log lines as the exact execution time of a statement. It can include other work, waiting for a connection, logging overhead, or interleaving across multiple threads.

To prove N+1 or statement counts, use scoped checks, statistics, or appropriate JDBC tools in addition to reading a log snippet manually. Do not leave every kind of statistics enabled permanently just because you are adding logging configuration.

## 16. An environment-based diagnostic workflow

### During local development

1. Run the local profile with SQL DEBUG and bind off.
2. Trigger a reproducible request or repository call.
3. Inspect the SQL structure and joins.
4. Enable sql-params only if you need to confirm values.
5. Compare values against the mapping and query conditions.
6. Turn off the extra profile once the issue is understood.

### When the bug occurs only in staging/production

1. Identify the relevant request, instance, time, and data.
2. Gather existing evidence from errors, metrics, and database-side queries.
3. Assess whether it can be reproduced using sanitized data.
4. If increased logging is needed, choose a narrow scope and time limit.
5. Monitor log volume and load impact.
6. Record conclusions using appropriately sanitized data.
7. Restore log levels and verify the collection pipeline is no longer recording values.

Do not use a command line that opens root TRACE as the first step.

## 17. Quick diagnostic table

| Symptom | What to check |
|---|---|
| No SQL | Profile, level, appender, provider, and whether the query actually hits the database |
| SQL present but no bind | Category/version, TRACE, and whether the statement has parameters |
| `Hibernate:` lines present even with SQL logger off | show-sql or DataJpaTest.showSql |
| SQL appears twice | show-sql + logger, duplicate appenders, or duplicate collectors |
| No SQL seen immediately after save | Flush/commit, ID strategy, and persistence context |
| SQL present but data is missing | Transaction rollback or checking the wrong database/schema |
| Bind type differs from expected | Entity mapping, converter, enum, and dialect |
| Huge logs | Bind/extract TRACE, batches, payloads, and traffic |
| Local works but CI differs | Profile, test annotations, and override sources |
| Missing colors/full of ANSI codes | highlight_sql and destination log format |
| SQL is correct but query is still slow | Execution plan, indexes, locks, connections, and data |
| System has sensitive data in logs | Category scope, literal/bind values, and retention |

Each symptom should be traced to its actual source. Disabling the SQL logger does not disable logging on a JDBC proxy or database server if those systems are configured separately.

## 18. Practice exercise

Using the datasource and synthetic data of your learning environment:

1. Set the baseline configuration: show-sql=false, SQL INFO, bind/extract OFF.
2. Enable the local profile and call a parameterized repository query.
3. Confirm the SQL has placeholders and no bind values yet.
4. Also enable sql-params, find the parameter index and JDBC type.
5. Try an enum mapped as STRING and explain the bound value.
6. Disable the parameter profile and confirm no new values are logged.
7. With a write operation inside a transaction, observe the flush timing without changing business boundaries solely for logging.
8. If using DataJpaTest, set showSql=false and compare output sources.
9. Write a short policy for local, CI, staging, and production.

You should be able to explain:

- Why is org.hibernate.SQL DEBUG different from show-sql=true?
- Why does enabling SQL not guarantee seeing parameter values?
- Why might Hibernate 5's BasicBinder logger not work on Hibernate 6?
- Why does format_sql not make queries faster?
- Why does save not guarantee SQL is sent immediately?
- Why does an SQL log not prove a commit?
- Why is a bind log not a fully interpolated SQL statement ready to paste and re-run?
- Why do staging and CI still need a log data policy?

Good logging configuration helps you see the right query at the right time with the necessary amount of data. With Spring Data JPA, start from the SQL statement, enable bind only when the question demands it, and always tie that configuration to the environment and the actual data being processed.
