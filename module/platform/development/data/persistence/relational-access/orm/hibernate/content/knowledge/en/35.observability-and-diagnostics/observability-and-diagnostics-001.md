# SQL Logging and Parameter Value Logging with Sensitive Data Boundaries in Hibernate

## 1. Why Must SQL Observability Come with Data Controls?

An order search screen is running slowly. The development team enables Hibernate logging to inspect which SQL statements the application is sending, whether there are unnecessary JOINs, whether N+1 queries are occurring, and whether filter parameters are being passed properly. The problem is that **the SQL statement and the values bound to it are two different kinds of information**.

An SQL statement can be relatively safe when it only shows structure:

```sql
select c.id, c.email, c.status
from customers c
where c.email = ?
  and c.status = ?;
```

However, bind-value logging can turn it into a record of user data:

```text
binding parameter (1:VARCHAR) <- [demo@example.test]
binding parameter (2:VARCHAR) <- [ACTIVE]
```

Those two lines above only use **fake data**. In production, the same logging mechanism can expose real emails, phone numbers, addresses, payment details, login tokens, OTP codes, profile contents, or another tenant's data.

**Core principle throughout this lesson:** enable only the minimum level of observability sufficient to answer the diagnostic question. To understand SQL shape, bind-value logging is usually unnecessary. To measure performance, storing every SQL statement is usually unnecessary. If you genuinely need to observe bind values in a test environment, use synthetic data and a scope/time-bounded configuration—never enable TRACE indiscriminately in production.

This lesson belongs to the **Observability and Diagnostics** topic in Hibernate: the goal is to distinguish logging layers accurately, understand what information may be leaked, and build a diagnostic workflow applicable in Spring Boot or Java SE Hibernate applications.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish SQL statement logs, JDBC bind-value logs, JDBC extracted-value logs, and application logs.
2. Configure Hibernate 6 logging categories properly while recognizing Hibernate 5 logger names.
3. Understand the difference between `hibernate.show_sql` and `org.hibernate.SQL=DEBUG`.
4. Read SQL with `?` placeholders and verify parameter order/types without relying on logging real values.
5. Use Spring Boot logging profiles, Logback, and Hibernate properties for **bounded** debugging.
6. Know why SQL logs can still contain literals/PII even without bind TRACE enabled.
7. Distinguish diagnostics via query statistics, slow-query logging, query comments, and APM/tracing.
8. Design safely for MDC, query IDs, retention, redaction, and incident response.
9. Write integration tests proving query counts without logging sensitive data.
10. Choose the right observability tool for N+1 issues, bind type mismatches, slow queries, transaction failures, and batching.

## 2. From Java to SQL: Where Logs Can Originate

Consider this code:

```java
List<Customer> customers = entityManager.createQuery(
        """
        select c
        from Customer c
        where c.email = :email
          and c.status = :status
        """,
        Customer.class
    )
    .setParameter("email", email)
    .setParameter("status", CustomerStatus.ACTIVE)
    .getResultList();
```

Conceptual processing flow:

```mermaid
flowchart TD
    A["Java Service / Repository"] --> B["HQL/JPQL + named parameters"]
    B --> C["Hibernate query plan / SQL generation"]
    C --> D["PreparedStatement with ? placeholders"]
    D --> E["JDBC bind: index, type, value"]
    E --> F[("Database")]
    F --> G["JDBC result extraction"]
    G --> H["Entity / DTO"]
    C -.-> L1["SQL shape log"]
    E -.-> L2["Bind-value log: highly sensitive"]
    G -.-> L3["Extracted-value log: highly sensitive"]
    A -.-> L4["Application / trace metrics"]
```

This is a conceptual model. Depending on the ORM, driver, dialect, batching, and caching, the actual number of calls varies.

### 2.1. SQL Text Log

Hibernate typically logs the generated SQL with `?` placeholders:

```sql
select c1_0.id,c1_0.email,c1_0.status
from customers c1_0
where c1_0.email=? and c1_0.status=?
```

Useful information:

- Which tables are queried.
- WHERE, JOIN, and ORDER BY conditions.
- Whether pagination and result limits exist.
- Whether N SELECTs are issued for N entities.
- UPDATE/INSERT/DELETE statements generated on flush.
- Whether the SQL matches the mapping and dialect.

**Limitation:** looking at SQL text alone usually does not reveal exact parameter values. However, some SQL statements contain *hardcoded literals*, comments, or string-concatenated native SQL; in those cases, SQL text can still expose sensitive data. Therefore, SQL logging is only **lower risk**, not completely safe.

### 2.2. JDBC Bind-Value Log

When Hibernate calls `PreparedStatement.setString(...)`, `setLong(...)`, `setTimestamp(...)`, or the corresponding binding API, the bind logger can record:

```text
binding parameter (1:VARCHAR) <- [demo@example.test]
binding parameter (2:VARCHAR) <- [ACTIVE]
```

The exact log format differs by version and data type. The essential point is that **position, JDBC type, and value** become visible.

This information is useful when debugging:

- Incorrect parameter index/order.
- Mismatched Java type versus JDBC type.
- Incorrectly bound `null`.
- Incorrect enum mapping.
- Unexpected date/time or timezone values.
- Unintended `LIKE` wildcards or `IN` parameters.

At the same time, this is the log type with the highest risk of **exposing input data** in ORM diagnostics.

### 2.3. JDBC Result Extraction Log

Hibernate also has a logging category for values **extracted from a ResultSet**, such as emails, personal names, addresses, or internal data returned from the database.

Do not just disable `jdbc.bind` and forget `jdbc.extract`: a query reading sensitive data can still expose values if the extractor is enabled at TRACE.

### 2.4. Application Logs, Exceptions, and Tracing

Beyond Hibernate, there are also:

- `log.info("customer={}", customer)`, which may call `toString()` and leak PII.
- `log.debug("search filters={}", request)`, which may expose form fields or tokens.
- `SQLException` messages, stack traces, or framework error handlers that may include SQL or values.
- JDBC proxies, P6Spy, datasource-proxy, or APM agents that may log/reconstruct SQL with bindings.
- Database server logs or slow-query logs that may contain verbatim SQL statements.

**A safe logging system must evaluate the entire data path, not just a single Hibernate logger.**

## 3. Configuring Hibernate 6: Key Logging Categories

For Hibernate ORM 6.x, commonly used categories include:

| Logger/category | Typical level when enabled | Observed content | Risk |
|---|---|---|---|
| `org.hibernate.SQL` | `DEBUG` | SQL statement text emitted by Hibernate | May contain SQL literals/comments/schema |
| `org.hibernate.orm.jdbc.bind` | `TRACE` | JDBC parameter types and bound values | **Very high**, can leak inputs |
| `org.hibernate.orm.jdbc.extract` | `TRACE` | Values read from JDBC ResultSet | **Very high**, can leak stored data |
| `org.hibernate.orm.jdbc.batch` | `TRACE` | JDBC batching-related information | High verbosity; needs production control |
| `org.hibernate.stat` / session metrics | Varies by backend/version | ORM/session statistics | Usually less sensitive than bind values, but log messages still need review |

### 3.1. Configuring the SQL Text Logger

In Spring Boot `application.properties`:

```properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG

# Do not enable logging real values without an approval process.
logging.level.org.hibernate.orm.jdbc.bind=OFF
logging.level.org.hibernate.orm.jdbc.extract=OFF
```

With this configuration, SQL is sent through the application's logging backend at `DEBUG`, instead of using `show_sql` to print directly to console.

### 3.2. Bind Logger Only for Tests with Fake Data

In a dedicated **local test profile**, you can temporarily enable:

```properties
# application-local-sql-debug.properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
logging.level.org.hibernate.orm.jdbc.extract=OFF
```

**Warning:** `TRACE` on `org.hibernate.orm.jdbc.bind` writes real bound values sent by Hibernate. Run only with **synthetic** data or data created specifically for testing—never against a production database copy containing real information. Do not commit this configuration as the default for any environment holding customer data.

### 3.3. Configuration with application.yml

```yaml
spring:
  jpa:
    show-sql: false
    properties:
      hibernate:
        format_sql: true
        highlight_sql: false
        use_sql_comments: false

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: OFF
    org.hibernate.orm.jdbc.extract: OFF
```

In YAML, `logging` is a **top-level** key, not a child of `spring`. In this example, `format_sql` improves SQL readability when output through the corresponding configuration, while `highlight_sql=false` avoids ANSI color codes that clutter log aggregators.

### 3.4. Java SE / persistence.xml Configuration

If not using Spring Boot, you can set Hibernate properties:

```xml
<persistence-unit name="catalogPU"
                  transaction-type="RESOURCE_LOCAL">
    <properties>
        <property name="hibernate.show_sql" value="false"/>
        <property name="hibernate.format_sql" value="true"/>
    </properties>
</persistence-unit>
```

However, `logging.level.org.hibernate.SQL` is a **logging backend/Spring Boot** setting, not a standard JPA `persistence.xml` property. For Java SE, configure the SLF4J backend such as Logback or Log4j2 accordingly. Do not mix the two configuration mechanisms and assume every property takes effect.

### 3.5. Hibernate 5 Differs from Hibernate 6

In Hibernate 5 projects, bind parameter logging was typically configured via:

```properties
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
```

This is the **legacy** approach and not the recommended category for Hibernate 6. For Hibernate 6, use:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Before applying advice from older blog posts, verify the actual Hibernate Core version and logging backend. Spring Boot 3 typically pairs with Hibernate 6/Jakarta Persistence, while Spring Boot 2 typically pairs with Hibernate 5/`javax.persistence`, though you should check actual dependencies rather than inferring solely from the Boot major version.

## 4. `show_sql` and the `org.hibernate.SQL` Logger Are Not the Same

### 4.1. `hibernate.show_sql=true`

```properties
spring.jpa.show-sql=true
# Equivalent to enabling the property:
# hibernate.show_sql=true
```

Hibernate may print SQL directly to console/stdout, typically prefixed like:

```text
Hibernate: select c1_0.id,c1_0.email from customers c1_0 where c1_0.id=?
```

This is convenient for learning or quick debugging, but **it is not the best choice for centrally managed logs**:

- Output goes directly to console and may bypass controlled log processing pipelines such as appenders.
- Hard to consistently attach structured fields/trace IDs.
- Easily duplicates `org.hibernate.SQL=DEBUG`.
- May go into container stdout and be shipped to another service by default log collectors.
- When logs contain SQL literals, appender-level masking may not process data already printed to stdout.

### 4.2. `org.hibernate.SQL=DEBUG`

```properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
```

SQL statements are written through the application's configured logging framework, making it easier to:

- Route output per environment.
- Include timestamps/trace IDs in log formatting.
- Enforce appender policies and access permissions.
- Restrict log levels.
- Enable/disable cleanly in a controlled diagnostic session.

**However, a logging framework does not automatically make SQL safe.** SQL content generated by Hibernate or application code may still contain literals/comments; and appenders capable of redaction should not be treated as the sole guarantee.

### 4.3. `format_sql` and `highlight_sql`

```properties
spring.jpa.properties.hibernate.format_sql=true
spring.jpa.properties.hibernate.highlight_sql=false
```

`format_sql` changes SQL formatting for readability; it **does not change query semantics** and does not mask sensitive values. `highlight_sql` adds ANSI colors in suitable environments; this sometimes makes log ingestion harder to parse or generates unnecessary escape sequences.

When debugging in CI logs, multi-line formatted SQL can inflate log volume; choose configuration according to purpose.

## 5. HQL Example: How Does SQL Logging Differ from Bind Logging?

### 5.1. Entity and Repository Method

```java
@Entity
@Table(name = "invoices")
public class Invoice {
    @Id
    private Long id;

    @Column(nullable = false)
    private String referenceCode;

    @Column(nullable = false)
    private BigDecimal total;

    @Column(nullable = false)
    private LocalDate issuedDate;
}
```

Read service:

```java
@Transactional(readOnly = true)
public List<Invoice> findInvoices(
        LocalDate fromDate,
        BigDecimal minTotal
) {
    return entityManager.createQuery(
            """
            select i
            from Invoice i
            where i.issuedDate >= :fromDate
              and i.total >= :minTotal
            order by i.issuedDate, i.id
            """,
            Invoice.class
        )
        .setParameter("fromDate", fromDate)
        .setParameter("minTotal", minTotal)
        .getResultList();
}
```

### 5.2. SQL Shape Log

```sql
select i1_0.id,i1_0.issued_date,i1_0.reference_code,i1_0.total
from invoices i1_0
where i1_0.issued_date>=? and i1_0.total>=?
order by i1_0.issued_date,i1_0.id
```

From this alone you can observe:

- Hibernate uses columns `issued_date` and `total`.
- There are two JDBC placeholders `?`.
- The query has a deterministic ORDER BY on date and ID.
- You can evaluate indexes suited to the predicate/sort.

You do not need to log real customer issue dates or invoice totals to spot join/ordering issues.

### 5.3. Bind Log Only in Local Tests

With synthetic test data:

```text
binding parameter (1:DATE) <- [2026-01-01]
binding parameter (2:NUMERIC) <- [100.00]
```

These log lines confirm bind order and types. In production, however, `minTotal` values might expose pricing strategy, internal queries, or personal data depending on the use case.

Do not assume a value is safe just because it is numeric or boolean. For example, `tenant_id`, `account_id`, `fraud_score`, or a flag reflecting health status can still carry sensitive information.

### 5.4. Named Parameters Differ from JDBC Positions

HQL uses:

```hql
where i.issuedDate >= :fromDate
  and i.total >= :minTotal
```

Translated SQL uses `?` in the order Hibernate binds them. When HQL contains repeated conditions, `IN` lists, joins, or SQL function expansions, placeholder order and count do not necessarily match the original named parameter list.

Therefore, mapping "the 3rd bind parameter is named parameter X" purely by reading HQL source is unreliable across queries. Read the SQL shape, placeholder count, and binding logs in an **authorized environment**.

## 6. Why Can SQL Logs Still Contain PII Without Bind TRACE Enabled?

A dangerous misconception is: "I only enabled `org.hibernate.SQL`, so the logs definitely contain no data."

### 6.1. SQL Literals Appearing Directly in the Query

An anti-pattern you should not write:

```java
String hql = "from Customer c where c.email = '" + email + "'";
List<Customer> result = em.createQuery(
        hql, Customer.class
    )
    .getResultList();
```

Beyond injection risk, the HQL/SQL may contain the email literal and be written to SQL logs or statement comments. Always use binding:

```java
List<Customer> result = em.createQuery(
        "from Customer c where c.email = :email",
        Customer.class
    )
    .setParameter("email", email)
    .getResultList();
```

### 6.2. String-Concatenated Native SQL

```java
// Do not do this:
String sql = "select * from customers where email = '"
        + input + "'";
```

For native SQL, use named/positional parameters via JPA Query or PreparedStatement. Parameter binding both improves query safety and ensures SQL logs usually contain only placeholders.

### 6.3. SQL Comments or Query Hints Containing Dynamic Data

If you use:

```java
query.unwrap(org.hibernate.query.Query.class)
     .setComment("find customer " + email);
```

and SQL comments are enabled, the email can appear in SQL logs or database-side logs. Put only **static query/operation names** in comments, for example:

```java
query.unwrap(org.hibernate.query.Query.class)
     .setComment("CustomerReadRepository.findByEmail");
```

Never let clients control the content of comments, tags, or SQL hints.

### 6.4. Full Queries Printed in Exceptions

Some database error messages, `SQLGrammarException`, constraint violations, or query API exceptions may include SQL text, parameter metadata, or related values. When designing exception handlers and error monitoring, do not automatically forward all exception messages containing SQL to clients or broadly accessible logging sinks.

### 6.5. JSON/Array/Literal Mappings and Driver Plugins

Some SQL functions, native mappings, or SQL instrumentation libraries may reprint expressions with literals/JSON. A logging JDBC proxy may reconstruct SQL with `?` replaced by bound data. Do not assume "SQL from the ORM" carries the same protection as a raw PreparedStatement.

**Conclusion:** parameter binding is a strong foundation, but SQL logging still requires classification policies and access controls.

## 7. Types of Data That Should Not Appear in SQL/Bind/Extract Logs

### 7.1. Data Categories Requiring Protection

| Data category | Examples | Why logging is dangerous |
|---|---|---|
| Credentials | Passwords, refresh tokens, API keys, cookies, OAuth codes | Can be reused to gain access |
| One-time secrets | OTPs, password-reset tokens, magic links | Valid within a time window |
| Personal data | Email, phone, address, full name, date of birth | Exposes identity or customer profile |
| Financial data | Bank accounts, card numbers, transactions, limits | Financial exposure; specific compliance obligations |
| Special sensitive data | Health records, legal identifiers, private notes | High privacy and legal risk |
| Tenant data | Tenant ID, organization ID, internal object IDs | Can reveal structure and link data |
| Business content | SQL with bid prices, pricing plans, employee reviews | Can leak trade secrets |
| LOB/JSON payloads | Document text, JSON metadata, large binaries | High log volume and hard to redact inner data |
| Query results | Rows returned from DB via extract logger | Can leak data even when inputs are non-sensitive |

Even hashed passwords or masked tokens should not be placed in logs casually. Hashed values can permit duplicate checking, dictionary analysis, or re-identification; masked values can remain risky if masking rules are too permissive.

### 7.2. Leaks Also Happen in Development Environments

A local environment can still:

- Use a production database snapshot that has not been anonymized.
- Have log files synced to a cloud drive.
- Be shared via screen sharing or support tickets.
- Ship logs to shared APM/tracing.
- Run under CI with artifacts retained for days.
- Write stdout to a Docker/Kubernetes log collector.

Therefore, "just for debugging" is not sufficient justification to enable bind TRACE. Ensure the **dataset is genuinely fake/approved for use** and log storage paths are controlled.

### 7.3. Fake Data Must Be Deliberately Generated

Good example:

```text
customer_id = 1001
email = example.user@invalid.test
phone = 000-000-0000
invoice_ref = DEMO-INVOICE-001
access_token = dummy-token-not-valid
```

Do not use test accounts that can actually log in, sandbox API keys that are still active, or real user data with only display names changed. A "test" token with real permissions is still a secret.

### 7.4. Avoid Logging Entity Objects Directly

```java
log.debug("Customer entity = {}", customer);
```

If `toString()` generated by Lombok `@Data` or written manually prints email, address, token, or lazy associations, this log statement causes two issues: data leakage and triggering additional SQL/N+1 queries.

Better:

```java
log.debug("Loaded Customer entity; queryKey={}",
          "customers.by-id");
```

In cases requiring a correlation key, use a system-generated request/trace ID or an approved pseudonymous token; do not log entity IDs by default when they can be linked to personal data.

## 8. Configuration Profiles by Environment

A practical policy should separate three observability tiers.

### 8.1. Production Default: No SQL Text/Bind Logging

```properties
# application-prod.properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=WARN
logging.level.org.hibernate.orm.jdbc.bind=OFF
logging.level.org.hibernate.orm.jdbc.extract=OFF

# Consider disabling query comments in production
# if comment content across the entire application is not yet controlled.
spring.jpa.properties.hibernate.use_sql_comments=false
```

This is a conservative baseline; production can still use metrics and controlled slow-query diagnostics to investigate performance without streaming every SQL statement.

**Do not set `root=TRACE` or enable `org.hibernate=TRACE`** in production: that scope is far broader than a specific SQL logger.

### 8.2. Staging with Synthetic Data: SQL Text Permitted Short-Term

```properties
# application-staging-sql.properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=OFF
logging.level.org.hibernate.orm.jdbc.extract=OFF
spring.jpa.properties.hibernate.format_sql=true
```

Used to inspect JOINs, pagination, SQL schema, and query counts. If staging contains production-like personal data, do not automatically treat this configuration as safe; SQL text can still expose literals/comments and sensitive schemas.

### 8.3. Isolated Local: Conditional Bind TRACE

```properties
# application-local-synthetic.properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
logging.level.org.hibernate.orm.jdbc.extract=OFF
```

Enable only when:

- Data is synthetic, with no valid credentials.
- Log output is stored only locally/ephemerally per policy.
- Logs are not auto-synced or uploaded.
- Enabled for a specific diagnostic window.
- A clear procedure exists to disable it and clean up artifacts after testing.

Do not turn bind TRACE into a "team-wide local default" if developers connect to varied database environments.

### 8.4. Spring Profiles Are Not a Security Mechanism

`application-local-synthetic.properties` activated via a profile is a configuration mechanism. If a production deployment accidentally activates the local profile, bind TRACE can still run.

Maintain additional safeguards: layered configuration, CI config validation, deployment policies, secret management, RBAC on log sinks, and alerts on inappropriate log levels.

### 8.5. Do Not Dump Sensitive Values into Environment Logs

Configuration files themselves can contain secret JDBC passwords; do not log the raw `Environment` object, datasource configuration, connection URLs with credentials, or full application properties when debugging. Use secret stores and exclude sensitive keys from output.

## 9. Logback Example: Controlling Loggers Without Promising Bind-Value Masking

Spring Boot typically uses Logback by default. A `logback-spring.xml` snippet illustrates logger levels:

```xml
<configuration>
    <springProfile name="prod">
        <logger name="org.hibernate.SQL" level="WARN"/>
        <logger name="org.hibernate.orm.jdbc.bind" level="OFF"/>
        <logger name="org.hibernate.orm.jdbc.extract" level="OFF"/>
    </springProfile>

    <springProfile name="local-synthetic">
        <logger name="org.hibernate.SQL" level="DEBUG"/>
        <logger name="org.hibernate.orm.jdbc.bind" level="TRACE"/>
        <logger name="org.hibernate.orm.jdbc.extract" level="OFF"/>
    </springProfile>

    <!-- Appenders/root loggers must be configured by the application
         according to retention and access policies. -->
</configuration>
```

This is a **logger-level configuration** snippet, not a complete Logback file with appenders/root. In deployment, proper appenders and retention policies are required.

### 9.1. Why Not Rely Solely on Regex Masking?

An appender can use regex to replace emails, account numbers, or tokens with `[REDACTED]`. However, sensitive data takes countless forms:

- Escaped JSON, URL encoding, base64.
- UUIDs, numeric IDs, IBANs, Unicode strings.
- Truncated/multiline values.
- SQL string literals containing quotes/escapes.
- JDBC driver logs in a format different from Hibernate.
- Stack traces and exception messages carrying the same data.

Regex can miss sensitive data or mistakenly redact harmless SQL segments. It may also miss `hibernate.show_sql=true` output going straight to stdout or logs written by the database/APM to other sinks.

**Prioritize preventing sensitive data emission at the source**; treat sink-side redaction as an additional defense layer, never as a justification to enable bind TRACE in production.

### 9.2. One "Safe" Appender Is Not Enough

If you have a ConsoleAppender, FileAppender, and remote TCP appender, a filter applied only to FileAppender does not protect the console or remote sink. Structured logging pipelines, sidecar collectors, and error reporting must share a unified policy.

### 9.3. JSON Structured Logs Can Still Leak Data

Structured formats make searching easier, so if a field like `jdbc.bind.value` contains a token, the risk is even higher because the data is easy to query/export. Never assume JSON logs are inherently less sensitive than plaintext.

## 10. Designing Safe Application Logs: Log Metadata, Not Values

Instead of logging:

```java
log.info(
    "Searching customers by email={} status={}",
    email, status
);
```

you can log:

```java
log.debug(
    "queryKey={} filterCount={} pageSize={}",
    "CustomerRepository.search",
    2,
    Math.min(pageSize, 100)
);
```

This is an example of **controlled metadata**:

- `queryKey`: a fixed operation name containing no PII.
- `filterCount`: a generic count of criteria without values.
- `pageSize`: maximum size; consider cardinality and privacy depending on the domain.

If you need to know whether a filter was provided, you can log a boolean **only when it does not reveal sensitive context**:

```java
log.debug("queryKey={} hasStatusFilter={}",
          "CustomerRepository.search",
          status != null);
```

Do not put sensitive field names into logs in a way that itself reveals a business event (e.g., `"hasHivDiagnosis=true"` or a confidential permission flag). The presence or absence of a field can itself be sensitive data.

### 10.1. Query ID/Operation Name Should Have Low Cardinality

Good:

```text
query_key=OrderRepository.findRecent
query_key=InvoiceRepository.findByPeriod
query_key=CustomerRepository.countActive
```

Bad:

```text
query_key=find_customer_email_demo@example.test
query_key=sql_ + raw_user_input
```

Query key values should belong to a finite list defined by developers, not generated from request values.

### 10.2. Result Counts Also Require Consideration

`resultCount` and `durationMs` are usually useful and less sensitive than bind values, but in sensitive systems, the number of results for an individual or small group can allow private information inference. Use sufficiently aggregated metrics, sampling, and access controls when necessary.

## 11. MDC, Trace IDs, and Safe Correlation

A request passing through Controller → Service → Repository can issue multiple SQL queries. To know which request they belong to, the logging backend can inject a **trace ID** or **request correlation ID**:

```text
traceId=9f3d... component=OrderQueryService queryKey=orders.list
traceId=9f3d... component=HibernateSQL select ... from orders ...
```

This example only illustrates a synthetic trace ID. Trace IDs should be generated/standardized by trusted tracing infrastructure; do not use email or username as a correlation ID.

### 11.1. Do Not Put Raw Request Bodies into MDC

MDC is typically attached to **every log line within the same execution context**. Putting fields like email, identifying account IDs, or JWTs into MDC means a single write can replicate that data across hundreds of SQL logs.

Prefer metadata:

- Trace/span ID.
- Service/component name.
- Fixed query key.
- Classified error code.
- Non-secret environment info.

### 11.2. Thread Pools and MDC Propagation

In Spring `@Async`, thread pools, or Reactor contexts, MDC does not always propagate and clear automatically. An uncleared ThreadLocal can cause a subsequent request to carry the previous request's labels, causing **incorrect correlation** and even data leaks if the context holds sensitive fields.

Use supported tracing integrations, `try/finally`, or scope APIs provided by the logging/tracing library; never copy raw security contexts into logs.

### 11.3. Trace IDs Do Not Override Access Controls

Having a trace ID does not permit logging every payload. Tracing merely connects observations; the policy against logging secrets still takes precedence.

## 12. Query Comments: Locating SQL Without Input Data

Hibernate supports adding SQL comments:

```properties
spring.jpa.properties.hibernate.use_sql_comments=true
```

Query-level comments can be set using Hibernate `Query#setComment(...)`:

```java
org.hibernate.query.Query<Customer> query =
    entityManager.createQuery(
            "select c from Customer c where c.status = :status",
            Customer.class
        )
        .unwrap(org.hibernate.query.Query.class);

query.setComment("CustomerReadRepository.findActive");
query.setParameter("status", CustomerStatus.ACTIVE);

List<Customer> rows = query.getResultList();
```

SQL may include the comment identifying the query origin:

```sql
/* CustomerReadRepository.findActive */
select c1_0.id,c1_0.status
from customers c1_0
where c1_0.status=?
```

### 12.1. Risks of `use_sql_comments`

Hibernate may prepend HQL content or custom comments depending on configuration. HQL containing literals, dynamic comments, or user-generated strings can lead to data exposure.

Do not write:

```java
query.setComment("Find by email " + email);
```

Use static operation names and evaluate whether comments should be enabled in production.

### 12.2. Comments Can Appear in Database-Side Telemetry

SQL comments are not limited to application logs; they can enter database query logs, monitoring agents, execution plan captures, or audit tooling. Therefore, treat comments as multi-sink shared data that must never contain secrets.

### 12.3. Comments Do Not Replace Trace Spans

A query comment can help trace back to a method, but it does not carry the full trace lifecycle or transaction context. Combine bounded query keys/trace IDs and metrics rather than stuffing a JSON payload into an SQL comment.

## 13. Monitoring Slow Queries Without Enabling Bind TRACE

To find slow SQL, inspecting every parameter value is not required. Hibernate has an option:

```properties
spring.jpa.properties.hibernate.log_slow_query=500
```

In Hibernate 6.6, `hibernate.log_slow_query` sets an execution time threshold (in milliseconds) to log slow queries at the appropriate logging level. The example above uses a **500 ms** threshold.

**Note:** slow-query logs may contain SQL text. If the SQL contains sensitive literals/comments or sensitive statement text, risk remains. Do not enable this threshold before reviewing log content and routing.

### 13.1. Slow Queries Differ from Repeated Queries

A query taking 8 ms per call but executed 400 times in one request can cause high latency due to **N+1**. Conversely, a query running once for 700 ms is a slow-query issue.

Observe all of:

- Single statement/query duration.
- Execution count.
- Total time within a request.
- Number of rows and data processed.
- Connection pool saturation/locks.
- Cache hits/misses and transaction boundaries.

### 13.2. Slow in Database or Slow in Application?

A request can take 2 seconds due to response deserialization, DTO mapping, external API calls, or waiting on the connection pool, even if SQL execution took only 30 ms. Slow-query logs do not replace APM spans and request traces; measure the application layer as well.

### 13.3. Do Not Replace Slow-Query Thresholds with Bind Logs

When a query is slow, the first step is identifying the SQL shape and execution plan; real PII values are usually unnecessary. If the query plan depends on parameter selectivity, use **representative synthetic values** on staging or database statistics/histograms to reproduce—never copy production secrets into logs or tickets.

## 14. Hibernate Statistics: Counting Queries Without Logging Values

Enable Hibernate Statistics in a test environment:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Using `SessionFactory`:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sf = entityManagerFactory.unwrap(SessionFactory.class);
Statistics stats = sf.getStatistics();

stats.setStatisticsEnabled(true);
stats.clear();

// Execute the use case to observe.

System.out.println(
    "Prepared statements = " + stats.getPrepareStatementCount()
);
System.out.println(
    "HQL/query executions = " + stats.getQueryExecutionCount()
);
System.out.println(
    "Entity loads = " + stats.getEntityLoadCount()
);
```

### 14.1. These Measurements Differ

- `getPrepareStatementCount()` reflects the number of prepared statements created per Hibernate statistics, **not the number of network packets** or total physical SQL rows.
- `getQueryExecutionCount()` reflects query executions recorded by Hibernate statistics; it is **not a counter of every JDBC SELECT/UPDATE across all code paths**, nor does it necessarily equal the number of `org.hibernate.SQL` log lines.
- `getEntityLoadCount()` reports entity loads, not the number of database queries.
- `getSecondLevelCacheHitCount()`/`getSecondLevelCacheMissCount()` indicate L2 cache activity, not executed SQL statements.

Do not rely on a single counter to conclude the presence or absence of N+1 in all situations.

### 14.2. SessionFactory Statistics Are Application-Wide

In parallel tests or production with concurrent requests, counts can suffer interference. When using `stats.clear()`, ensure you do not disrupt a monitoring system requiring continuous data. Prefer measuring in an isolated test suite, datasource proxy, or metrics tied to spans/requests.

### 14.3. Slow Query Statistics

In Hibernate 6.3+, there are slow-query statistics APIs such as `getSlowQueries()` when slow-query logging is enabled; verify API details for your version. Do not dump the entire raw SQL map to production logs because the SQL keys themselves can contain literals/comments.

### 14.4. Metrics Should Prefer Counts, Durations, and Ratios

You can collect:

- `db.query.duration` histogram by approved operation name.
- `db.query.count` by bounded query key.
- Transaction duration.
- Connection pool wait/use/timeout.
- Cache hit/miss rates.
- HTTP endpoint p50/p95/p99 latency.
- Error counts by exception type.

Do not use raw SQL text or parameter values as metric labels: they can expose data and create **high cardinality**, consuming excessive observability resources.

## 15. Detecting N+1 via SQL Shape and Query Count

Suppose:

```java
List<Order> orders = em.createQuery(
        "select o from Order o",
        Order.class
    )
    .getResultList();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If the `customer` association is LAZY, SQL logs may show:

```sql
select o.id,o.customer_id from orders o;
select c.id,c.name from customers c where c.id=?;
select c.id,c.name from customers c where c.id=?;
select c.id,c.name from customers c where c.id=?;
-- more repeats...
```

You do not need to see real `customer_id` values to spot the repeated Customer-loading query shape.

### 15.1. Fix via Fetch Plan, Not Value Logging

Depending on the use case:

```hql
select o
from Order o
join fetch o.customer
```

or constructor DTO projection:

```hql
select new com.example.orders.OrderRow(
    o.id, o.customer.name
)
from Order o
```

Use EntityGraph, batch fetching, or paginated parent + children queries when appropriate. `@Transactional` keeps the Session active but does not eliminate N+1 on its own.

### 15.2. Before-and-After Comparison

In a test with fake data:

1. Seed 50 orders belonging to multiple customers.
2. Open a fresh persistence context to prevent cache warm-up from hiding the issue.
3. Measure `getPrepareStatementCount()` or a JDBC proxy.
4. Run the old query and record the SQL statement count.
5. Apply the fetch plan.
6. Re-run on an equivalent fixture.
7. Verify query count does not grow linearly with N.

This produces diagnostic evidence **without enabling bind TRACE on real data**.

## 16. Investigating Bind Parameter Errors Without Logging Real Values

Errors requiring parameter inspection typically include:

- `could not determine data type of parameter`.
- `Parameter value ... did not match expected type`.
- DATE/TIMESTAMP or timezone mismatches.
- Enum mapping `STRING` vs `ORDINAL`.
- Null/empty collections in `IN`.
- BigDecimal scale or JDBC numeric type issues.
- Dialect differences in boolean mapping.
- UUID/JSON/custom `UserType` binding.

### 16.1. Validate Types at the Code Boundary

Instead of logging `birthDate` or tokens, validate programmatically:

```java
Objects.requireNonNull(fromDate, "fromDate");
Objects.requireNonNull(toDate, "toDate");

if (fromDate.isAfter(toDate)) {
    throw new IllegalArgumentException("Invalid date range");
}
```

You can log a generic error code like `INVALID_DATE_RANGE` without putting real dates into logs.

### 16.2. Unit/Integration Tests with Synthetic Values

```java
@Test
void bindsNullAndEnumCorrectly() {
    // Fixture data created by test, not copied from production.
    List<Order> rows = repository.findByStatus(
        OrderStatus.PENDING
    );
    assertThat(rows).isNotNull();
}
```

If raw bind values must be inspected, run tests under a local synthetic profile, enable TRACE briefly, and turn it off. Never paste log lines containing real data into pull requests or issues.

### 16.3. Error Messages Can Still Contain Values

Do not log `exception.getMessage()` unconditionally to public channels if driver exception messages include SQL/values. Prefer structured error codes, query keys, and trace IDs; detailed stack traces belong only in appropriately restricted sinks after redaction checks.

### 16.4. Do Not "Sanitize" via String Concatenation Instead of Parameter Binding

```java
String sql = "select ... where email = '" + escape(email) + "'";
```

Do not do this for logging convenience. Use prepared parameterization for query safety. Manual escaping does not offer equivalent protection and easily leaks literal values into SQL logs.

## 17. `StatementInspector`: Inspecting/Modifying SQL Text, Not Reading Bind Values

Hibernate provides `org.hibernate.resource.jdbc.spi.StatementInspector`. This extension point can observe SQL **before the JDBC statement is prepared** and optionally return modified SQL.

Example illustrating metadata observation:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class QueryShapeInspector
        implements StatementInspector {

    private static final Logger LOG =
            LoggerFactory.getLogger(QueryShapeInspector.class);

    @Override
    public String inspect(String sql) {
        // Do not log raw sql or parameter values.
        LOG.trace("Hibernate prepared a JDBC statement");
        return sql; // Do not modify SQL.
    }
}
```

Configuration:

```properties
spring.jpa.properties.hibernate.session_factory.statement_inspector=com.example.logging.QueryShapeInspector
```

The property name `hibernate.session_factory.statement_inspector` is used in Hibernate 6. It is not a standard JPA API.

### 17.1. Important Limitations

`StatementInspector.inspect(String sql)` receives **SQL text** and does not safely provide an object map of all bound parameter values. It is **not** a reliable place to hide values logged by `org.hibernate.orm.jdbc.bind`.

If you attach an inspector to strip emails from SQL text, bind TRACE can still write those emails to another sink. To prevent leakage, disable the source logger or protect the entire instrumentation pipeline.

### 17.2. Do Not Build Ad-Hoc SQL Fingerprinting with Naive Regex

SQL contains comments, quoted literals, dialect syntax, JSON paths, string escapes, CTEs, window functions, and vendor-specific constructs. A simple regex "replace quoted strings with ?" cannot guarantee removal of all data-sensitive literals and can occasionally alter query semantics.

To group queries, prefer developer-defined query keys or DB/APM tooling with proven normalization, rather than storing raw statements as metric labels.

### 17.3. StatementInspector Can Impact Performance

The inspector runs whenever Hibernate prepares statements. Heavy SQL parsing, blocking I/O, or logging long SQL for every statement can increase system-wide latency. Never use an inspector to ship SQL directly over the network in production.

## 18. JDBC Proxies, P6Spy, Database Logs, and APM: Other Leak Sources

### 18.1. Datasource Proxy / P6Spy

JDBC-intercepting tools are very useful for measuring:

- Statement counts.
- Execution times.
- Batch sizes.
- Connection usage.
- Query patterns.

However, some configurations can **print SQL with placeholders replaced by values** or log parameter sets separately. Before installing/enabling them, read the tool/version's masking settings and verify output on fake data.

Do not assume disabling Hibernate bind TRACE is enough if a JDBC proxy is still logging values.

### 18.2. Database Server Slow-Query Logs

The database can record statement text, execution time, plans, and sometimes bind values depending on DB settings. DBAs and ops must align on sensitive data policies. An SQL comment containing an email can appear in database logs even when app logging is off.

### 18.3. Distributed Tracing/APM

An APM agent may collect `db.statement`/SQL text, query parameters, or other metadata depending on configuration and semantic conventions. Before enabling "record SQL", verify:

- Are literals/values stripped?
- Is query normalization applied?
- Who can read traces?
- Are traces exported to third parties?
- What is the retention period?
- Are sampling and payload size limits configured?
- Are HTTP headers/query params captured alongside traces?

Do not assume "traces aren't logs" means the data is non-sensitive.

### 18.4. Error Monitoring and Tickets

A developer might paste TRACE logs into tickets alongside stack traces, screenshots, or alert channels, replicating data across systems with differing retention policies. When sharing diagnostics, create a **synthetic reproduction** and attach only query shapes/metrics.

### 18.5. Container Stdout Is a Real Sink

In Docker/Kubernetes, stdout/stderr are usually collected automatically. Enabling `show_sql=true` or `System.out.println` does not keep logs "only on my screen"; they can flow into a centralized log platform with long retention.

## 19. Logging and JDBC Batching

An import of 5,000 records might use:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
```

Even with `org.hibernate.SQL=DEBUG`, you may still see many INSERT lines. That alone does not prove each INSERT is a separate network round-trip. With JDBC batching, Hibernate can queue parameter sets and execute batches.

### 19.1. When to Inspect the Batch Logger?

Hibernate 6 has the logging category `org.hibernate.orm.jdbc.batch`. In synthetic local/staging environments, it can be enabled appropriately:

```properties
logging.level.org.hibernate.orm.jdbc.batch=TRACE
```

Check version-specific logger behavior and output; do not assert every log line represents a batch execution or reflects all driver rewrite behavior.

### 19.2. Measure Beyond the SQL Logger

To measure batching:

- Actual inserted row counts.
- JDBC batch executions and batch sizes via datasource instrumentation.
- Transaction duration.
- Number of sequence ID fetches.
- Throughput in rows/s, CPU, DB I/O.
- Driver/dialect behavior.

Do not enable bind TRACE for 5,000 INSERTs just to count statements; it can flood logs with PII and slow down the benchmark itself.

### 19.3. Logging Alters What You Measure

TRACE logging incurs string formatting, message creation, I/O, and logging backend throughput overhead. When benchmarking SQL performance, measure under lightweight observability matching production; reserve TRACE for small-scale debugging on fake data.

## 20. Tracking Transaction/Flush to Understand SQL Emission Timing

A service:

```java
@Transactional
public void renameCustomer(Long id, String newName) {
    Customer c = entityManager.find(Customer.class, id);
    c.rename(newName);
    // Hibernate dirty checking occurs on flush/commit.
}
```

The SQL UPDATE may appear at flush or commit, not necessarily on the `c.rename(...)` line. Thus an app log `"rename called"` and the SQL UPDATE can be separated in time.

### 20.1. Do Not Guess Solely from the Order of Two Log Lines

In multi-request/multi-threaded applications:

- Hibernate SQL lines and bind events from multiple requests can interleave.
- One query can trigger multiple JDBC statements due to lazy loading.
- Batch execution can group statements.
- Auto-flush can happen before a query.
- Session/transaction events may not follow the simple order of business method calls.

Do not link a bind value to an SQL statement solely because they sit next to each other in a large log file. Proper context/correlation or isolated tests are required.

### 20.2. Query Execution Differs from Transaction Completion

A SELECT can run in a read-only transaction; an UPDATE can flush and then roll back. SQL logs indicate a statement was prepared/sent, **not that changes were committed**.

When investigating "the user reported renaming succeeded, but the DB did not update," check transaction outcome, exception paths, affected row counts, and post-commit database state.

### 20.3. Logs from Rolled-Back Transactions Still Retain Data

A request that ultimately rolls back may still have bound secrets and written TRACE logs. Database rollback **does not delete logs**. This is why sensitive data must be blocked at the source rather than relying on transaction outcomes.

## 21. Investigating Incident Types with Minimal Tooling

| Issue | Start observing with | Are real bind values needed? |
|---|---|---|
| N+1 SELECTs | SQL shape + query count | No |
| Wrong JOIN / excessive rows | SQL shape + execution plan + result count | Usually no |
| Slow query | Metrics, slow-query threshold, DB plan | Usually no |
| Wrong alias/column mapping | SQL text + exception type | No |
| `LazyInitializationException` | Transaction boundary and fetch plan | No |
| Enum/bind type mismatch | Type metadata + synthetic test | No real data |
| Parameter ordering bug | Local synthetic bind TRACE | Fake data only |
| JDBC batching not working | Batch instrumentation/statistics | No |
| Unexpected transaction rollback | Trace outcome + exception category | No |
| Tenant isolation issue | Synthetic authorization tests and query predicates | Do not log real tenant data |
| Unusual cache hit/miss | Cache statistics | No |
| Suspected SQL injection | Parameterization code review + security tests | Do not log real malicious payloads |
| Query returning wrong data | Synthetic reproduction, SQL semantics | Not by default |
| Timezone bug | Unit/integration tests with fake dates/times | No |
| Data breach via logs | Incident response/security review | **Stop increasing verbosity** |

Common thread: most issues can be diagnosed using shapes, counts, types, metrics, and test fixtures without collecting user values.

## 22. Runbook for Controlled Temporary Logging

When a hard-to-reproduce issue demands more detail, use a runbook rather than saying "turn on TRACE for all of Hibernate."

### Step 1 — Define the Technical Question

For example: "A search request issues 101 SELECTs instead of 2" or "JDBC enum binding fails with the wrong type in tests." Never turn on logging before knowing what question you need answered.

### Step 2 — Choose Environment and Data

Prefer local/staging with a **synthetic dataset**. If production-only, consider metrics/query shapes/DB plans first; capturing bind values from live traffic requires an approval workflow and special safeguards, never as a default action.

### Step 3 — Enable the Smallest Applicable Logger

For example, if you need SQL shape:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=OFF
logging.level.org.hibernate.orm.jdbc.extract=OFF
```

Never enable root TRACE.

### Step 4 — Bound Time, Scope, and Storage

- Target a single reproduction scenario.
- Configure time-boxed log levels or explicit revert actions.
- Restrict who can view logs.
- Verify whether console/container/CI/APM captures the output.
- Do not retain logs indefinitely; follow retention policies.
- Ensure redaction policies are tested against fake data.

### Step 5 — Reproduce and Collect Minimal Evidence

Collect query keys, reviewed SQL shapes, statement counts, timings, non-sensitive trace IDs, and test fixtures. Do not capture full user data or paste full bind logs into issues.

### Step 6 — Disable/Rollback Configuration

Restore log levels. If runtime logging controls were used, confirm every node has reverted; configuring one node does not necessarily update others.

### Step 7 — Delete/Restrict Access to Artifacts per Policy

Clean up logs from local files, CI artifacts, or temporary debug storage according to policy. Do not arbitrarily delete evidence during an active incident/security investigation; if secret exposure is discovered, follow the incident response procedure.

## 23. Runtime Log-Level Changes and Spring Boot Actuator

Spring Boot Actuator can manage logging levels at runtime if the loggers endpoint is configured and accessible.

Conceptual HTTP request example:

```http
POST /actuator/loggers/org.hibernate.SQL
Content-Type: application/json

{"configuredLevel":"DEBUG"}
```

Returning to baseline:

```http
POST /actuator/loggers/org.hibernate.SQL
Content-Type: application/json

{"configuredLevel":"WARN"}
```

**Operational warnings:**

- Never expose the actuator loggers endpoint publicly.
- Restrict access to authenticated/authorized operators only.
- Runtime log levels may not survive restarts and do not automatically apply across all nodes.
- Enabling bind TRACE via actuator in production can immediately capture real data.
- Audit who changed the level and when.
- Do not rely on a single manual revert step across multiple instances or autoscaling groups.

This illustrates operational capability only. In environments containing real data, the recommendation remains **do not enable bind/extract TRACE**, relying instead on synthetic reproduction and safe instrumentation.

## 24. Redaction and Pseudonymization Policies

### 24.1. Data Minimization by Design

The typical priority order is:

1. **Do not log sensitive values**.
2. Log only query shape/operation metadata.
3. Use fake test data when concrete values are needed.
4. If business requirements truly demand a correlation identifier, choose a security-reviewed pseudonymization mechanism.
5. Use appender/collector redaction as an extra defense layer.
6. Protect sinks: encryption, access auditing, retention, and export controls.

### 24.2. Simple Hashing Does Not Always Protect Identity

A hash of an email or phone number can be brute-forced/dictionary-attacked if the input space is small or candidate lists exist. Never assume `SHA-256(email)` is fully anonymous.

If pseudonymous correlation is required, consider HMAC with managed secrets, key rotation, and access restrictions; still treat the resulting token as linkable personal data under policy. Do not build a custom "anonymizer" hashing every bind value in a Hibernate logger.

### 24.3. Partial Identifier Masking Still Has Trade-Offs

`****1234` for an account may suffice for support in some workflows, yet it remains linkable information carrying risk when combined with other fields. Do not log multiple masked fragments assuming re-identification is impossible.

### 24.4. Log Data Minimization and Retention

A debug log retained for 365 days is fundamentally different from one kept temporarily for 30 minutes. Define retention period, purpose, owner, and access rights; apply policies across local, CI, cloud logging, and backups.

### 24.5. If Credentials Are Accidentally Logged

Do not just "delete the log line":

- Stop the logging source and turn off the exposing verbosity level.
- Restrict access and determine the blast radius.
- Rotate/revoke exposed tokens/credentials.
- Follow your organization's security incident process to preserve evidence, investigate, and handle data.
- Review secondary sinks: collectors, APM, CI artifacts, tickets, snapshots.
- Add preventive controls to avoid recurrence.

Never promise that every copy of logs can be purged once shipped to multiple systems.

## 25. Testing That Logging Does Not Leak Data

An integration test for logging security should use fake data with an easily recognizable sentinel:

```java
String fakeEmail = "synthetic-secret-123@invalid.test";

Customer c = new Customer(fakeEmail);
entityManager.persist(c);
entityManager.flush();
```

If the test captures Logback events from a test appender, it can assert that output **does not contain** this sentinel under a production-like logging profile.

Pseudocode example:

```java
@Test
void productionLoggingDoesNotIncludeBindValues() {
    String sentinel = "synthetic-secret-123@invalid.test";

    // Configure prod-like logger levels using only fake data.
    persistAndQueryCustomer(sentinel);

    String captured = testLogCollector.getMessages();

    assertThat(captured).doesNotContain(sentinel);
}
```

`testLogCollector` and `persistAndQueryCustomer` are project test helpers, not built-in Hibernate classes. The test must capture all relevant sinks (framework logger, stdout if used, JDBC proxy if used), avoiding equating "appender A didn't see it" with "no system saw it."

### 25.1. Concrete Checks for SQL-Only Mode

- Run a query with a synthetic parameter.
- Verify logs contain the permitted SQL shape.
- Verify the synthetic value does not appear.
- Verify `hibernate.show_sql=false` to avoid stdout bypass.
- Verify `org.hibernate.orm.jdbc.bind` and `extract` are OFF.
- Verify SQL comments/query strings do not contain the synthetic value.

Never use real user/production data to prove a security policy.

### 25.2. Integration Tests for N+1 Without Bind TRACE

A test checking prepared statement count:

```java
SessionFactory sf = emf.unwrap(SessionFactory.class);
Statistics stats = sf.getStatistics();

stats.clear();
OrderDetailDto dto = service.loadOrderDetail(fakeOrderId);

assertThat(dto.lines()).hasSize(50);
assertThat(stats.getPrepareStatementCount())
    .isLessThanOrEqualTo(3);
```

Ensure `generate_statistics` is enabled, fixtures are seeded/committed separately from measurement, and the test is isolated to avoid noise from concurrent requests. The threshold of 3 is an illustrative target for a specific use case, not a universal guarantee.

## 26. Common Logging Configuration Mistakes

| Symptom | Common cause | Resolution |
|---|---|---|
| No SQL visible despite setting `show_sql=false` | `org.hibernate.SQL` not enabled on the right backend | Enable DEBUG in the logging backend when authorized |
| Duplicate SQL lines appear | Both `show_sql=true` and SQL logger DEBUG enabled | Choose one; prefer the logger |
| Only `?` shown, no values | Viewing SQL text, not bind logs | Good default; use bind TRACE only with synthetic data |
| No bind logs in Hibernate 6 | Configured Hibernate 5 `BasicBinder` logger | Use `org.hibernate.orm.jdbc.bind` |
| JDBC logs contain email even with bind logger OFF | Another JDBC proxy/APM/extract logger is active | Audit all sinks and categories |
| Too much TRACE output, slow app | Enabled too broadly or logging large batch binds | Disable TRACE; use metrics/query counts |
| SQL still contains email despite placeholders | Native concatenation/comment/HQL literal | Parameterize; avoid dynamic comments |
| Logs contain ANSI escape codes | `highlight_sql` enabled | Disable highlighting for aggregators |
| SQL logs lack trace ID | Logging pattern/MDC/tracing not integrated | Use safe correlation without PII |
| Bind lines from two requests interleaved | Concurrent threads | Isolate tests or use proper trace context |
| Many SQL statements after calling a setter | Flush/dirty checking/cascades | Analyze transaction boundaries |
| No UPDATE visible despite modifying entity | Not flushed yet, detached entity, or rolled back | Inspect lifecycle/transaction |
| Only one SQL statement, yet API is slow | Non-DB bottleneck / result mapping / pool wait | APM spans, DB metrics, profiling |
| SQL logs many INSERTs though batching may be active | SQL log does not reflect `executeBatch` calls | JDBC batch instrumentation |
| Production logs leak secrets | Bind/extract TRACE or third-party tool | Stop source, run incident response and prevention |
| Regex masking misses JSON | Multiple data encodings/formats | Stop logging raw values; apply source controls |
| SQL log volume explodes | `format_sql`, TRACE, bulk operations | Bound levels, sampling, and retention |
| Log settings lost after restart | Runtime level via actuator is non-persistent | Use config-as-code and a revert runbook |
| Cannot reproduce SQL mismatch | Different database/schema/dialect | Use an equivalent synthetic staging environment |
| Query cache hit hides SELECT | Data served from persistence context/cache | Measure cache metrics and test with a fresh context |

## 27. Hands-On Exercises

**Exercise 1 — SQL text.** Enable `org.hibernate.SQL=DEBUG` on H2/PostgreSQL tests with synthetic data. Run `findByEmail` with a named parameter and describe the SQL shape.

**Exercise 2 — Bind values.** In an isolated local test, enable `org.hibernate.orm.jdbc.bind=TRACE`. Observe parameter index/types for DATE, VARCHAR, and BigDecimal, then turn TRACE off.

**Exercise 3 — Extract values.** Read documentation for the `jdbc.extract` category and explain why it is sensitive even when a SELECT has no WHERE clause. Do not use a real database to demonstrate.

**Exercise 4 — show_sql.** Compare `hibernate.show_sql=true` with DEBUG SQL logger in Logback; observe output, duplication, and appender control.

**Exercise 5 — Hibernate 5/6.** Explain why configuring `BasicBinder` from a Hibernate 5 blog is not the standard approach for Hibernate 6.

**Exercise 6 — HQL literal.** Write a string-concatenated query with a fake email, observe logging/injection risks, then convert it to parameter binding.

**Exercise 7 — N+1.** Create 50 fake Orders and 50 fake Customers; measure query count before and after fetch join or DTO projection without logging customer names.

**Exercise 8 — Slow query.** Enable `hibernate.log_slow_query` at a threshold on staging; verify the message contains no dynamic comments or literals.

**Exercise 9 — Statistics.** Measure `getPrepareStatementCount`, `getQueryExecutionCount`, and entity load counts. Explain why they are not equal.

**Exercise 10 — SQL comments.** Set a fixed query comment like `OrderRepository.findRecent`; test with a fake email in the comment to see why dynamic values must be forbidden.

**Exercise 11 — StatementInspector.** Create an inspector that only counts SQL statements or logs a fixed message. Demonstrate that it cannot see JDBC bind values via the `inspect(String sql)` API.

**Exercise 12 — Test confidentiality.** Use a fake sentinel in an integration test; assert production-like logs do not contain the sentinel, and check there is no `show_sql` bypass.

**Exercise 13 — JDBC proxy.** Use a datasource proxy in tests, comparing a statement-counting configuration with one that reconstructs query values. Propose a safe policy.

**Exercise 14 — MDC.** Create a synthetic trace ID across Service/Repository. Explain why email or raw JWTs must not go into MDC.

**Exercise 15 — Runtime log levels.** Write a runbook allowing an operator to enable time-boxed SQL DEBUG on staging, including approver and revert steps.

**Exercise 16 — Incident response.** Simulate an invalid dummy token being logged in a CI artifact. Outline steps to identify the source, purge artifacts, and prevent recurrence; contrast with a real token incident.

**Exercise 17 — PII taxonomy.** Classify fields in a Customer/Payment schema: which fields must never be logged, which are metadata-only, and which can be used in synthetic tests.

**Exercise 18 — Batching.** Persist 100 rows with JDBC batch size 25. Compare SQL logger output with JDBC batch executions and explain why SQL log lines cannot be treated as network round-trips.

## 28. Self-Check Questions

**1. What is the standard Hibernate 6 SQL logger?**

`org.hibernate.SQL` at `DEBUG`.

**2. What is the category for logging JDBC bind values in Hibernate 6?**

`org.hibernate.orm.jdbc.bind`, typically at `TRACE` when debugging is required.

**3. Why is the extract logger sensitive?**

Because it can log values read from the database, including PII that does not appear in query parameters.

**4. What are the advantages and risks of `hibernate.show_sql=true`?**

Easy to view SQL in console, but output is hard to manage centrally, may bypass appenders, and gets captured by log collectors.

**5. Does SQL containing `?` guarantee no PII leakage?**

No. SQL literals, native concatenation, or comments can still contain sensitive data.

**6. When should bind TRACE even be considered?**

In controlled synthetic local/staging environments, with a clear goal, short duration, and no real data.

**7. Does SQL logging fix N+1 by itself?**

No. It provides visibility; fix it using an appropriate fetch plan, projection, or batch fetching.

**8. How does slow-query logging differ from SQL DEBUG?**

It focuses on queries exceeding a time threshold rather than logging every statement by default.

**9. Can `StatementInspector` mask bind logs?**

No. It receives SQL text, not all bound values; disabling the bind/extract logger at the source is key.

**10. Why shouldn't raw SQL be used as a metric label?**

It easily leaks literals/schema and causes high cardinality; use bounded query keys.

**11. Why are logs from a rolled-back transaction still dangerous?**

Logs have already been written outside the DB; rollback does not retract data from log sinks.

**12. Is pseudonymization with a simple email hash always safe?**

No. Emails can be dictionary-attacked or re-linked; a dedicated security review is required.

**13. What should you check if Hibernate's bind logger is OFF yet logs still expose values?**

JDBC proxies, APM agents, extract loggers, application logs, SQL comments, driver/database logs, and exceptions.

**14. Why does logging skew benchmarks?**

TRACE formatting and I/O consume CPU/memory/throughput, increasing latency.

**15. Where should production diagnostics start?**

Metrics, controlled slow-query observation, query shapes/correlation, and synthetic reproduction—never by enabling bind TRACE by default.

## 29. Key Takeaways

- **SQL text, bind values, and extracted values are three distinct observability layers**. Enabling SQL DEBUG does not require enabling bind TRACE.
- Hibernate 6 commonly uses `org.hibernate.SQL=DEBUG`, `org.hibernate.orm.jdbc.bind=TRACE`, and `org.hibernate.orm.jdbc.extract=TRACE`. Bind/extract carry very high privacy risks.
- `hibernate.show_sql` prints SQL to console; in applications with managed logging, prefer the logging backend and keep `show_sql=false`.
- **Placeholders `?` do not guarantee SQL is data-free**: query literals, native string concatenation, and SQL comments can leak PII.
- Parameter binding improves query safety and reduces the likelihood of values appearing in SQL text; it does not make bound values safe to log.
- Diagnosing N+1, JOINs, pagination, and batching usually requires **SQL shape + statistics**, not real values.
- `hibernate.log_slow_query` and Hibernate Statistics enable selective performance measurement, but slow-query SQL must still be evaluated for sensitivity.
- `StatementInspector` sees SQL text; it is not a tool to scrub all JDBC bind-value logs.
- JDBC proxies, APM/tracing, database logs, exceptions, console, and CI artifacts can all become leak channels even when Hibernate loggers are off.
- Use **synthetic data, fixed query keys, non-sensitive trace IDs, safe profile configs, RBAC, retention, and revert runbooks**.
- Regex masking, simple hashing, or appender redaction do not replace the rule **never log secrets at the source**.
- If credentials or personal data are found in logs, stop the source, limit blast radius, and execute appropriate security incident/rotation procedures.

### References

- [Hibernate ORM 6.6 — Logging generated SQL and JDBC values](https://docs.hibernate.org/orm/6.6/introduction/html_single/#logging)
- [Hibernate ORM 6.6 — Logging categories](https://docs.hibernate.org/orm/6.6/logging/logging.html)
- [Hibernate ORM 6.6 — JDBC settings/slow-query setting](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/JdbcSettings.html)
- [Hibernate ORM 6.6 — Statistics API](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/Statistics.html)
- [Hibernate ORM 6.6 — StatementInspector API](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/resource/jdbc/spi/StatementInspector.html)
- [Log4j 2 documentation — Hibernate integration and sensitive parameters](https://logging.apache.org/log4j/2.x/hibernate.html)
- [Spring Boot Reference — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [Spring Boot Actuator — Loggers endpoint](https://docs.spring.io/spring-boot/reference/actuator/loggers.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OpenTelemetry — Semantic conventions for database spans](https://opentelemetry.io/docs/specs/semconv/database/)
