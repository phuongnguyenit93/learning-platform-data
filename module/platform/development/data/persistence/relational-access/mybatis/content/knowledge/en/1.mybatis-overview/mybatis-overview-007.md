# Responsibilities of the Application, MyBatis, the JDBC Driver, and the DBMS

## Lesson Objectives

When using MyBatis in a Java application, the developer still actively writes SQL. MyBatis links SQL statements to Java methods, binds parameters, and maps results; executing SQL and enforcing data constraints belong to other components in the system.

This lesson belongs to the **Overview** chapter of the **MYBATIS** module. The goal is to establish clear responsibility boundaries before diving into Mappers, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot integration. Understanding these boundaries tells you whether to fix business logic, mapping configuration, the driver, or the database design when an issue occurs.

After this lesson, you will be able to:

- Explain the roles of the application, MyBatis, the JDBC driver, and the database management system (DBMS).
- Trace a Mapper call from Java to the database and back to a Java object.
- Distinguish transaction coordination from transaction execution and enforcement.
- Identify the right place for business checks, data constraints, and error handling.
- Avoid expecting MyBatis to automatically fix SQL, pick indexes, or guarantee business consistency.

## 1. Four Layers Participating in One Data Operation

Suppose the system needs to create a customer profile. The user enters an email; the application validates the input and calls a Mapper; MyBatis prepares the JDBC operation; the driver communicates with the database; the DBMS executes `INSERT` and returns the result.

```mermaid
sequenceDiagram
    participant A as Java Application
    participant M as MyBatis
    participant J as JDBC driver
    participant D as DBMS
    A->>A: Check permissions and business rules
    A->>M: Call CustomerMapper.insert(customer)
    M->>M: Select mapped statement, build SQL and parameters
    M->>J: Prepare statement, bind parameters, execute
    J->>D: Send request over DBMS protocol
    D->>D: Check constraints, execute, manage locks
    D-->>J: Affected row count or error
    J-->>M: JDBC result or SQLException
    M-->>A: Mapper result or exception
    A->>M: Commit when all work succeeds
    M->>J: Commit on the transaction's connection
    J->>D: Commit request
    D-->>A: Result returned through intermediate layers
```

The diagram depicts the case where the application manages transactions using `SqlSession`. In Spring, a transaction manager typically coordinates commit and rollback instead of business code. Furthermore, if a query is served from MyBatis's cache, the call may not reach the driver or DBMS.

### Overall Responsibility Table

| Component | Primary responsibility | Does not decide on behalf of other layers |
|---|---|---|
| Java Application | Access permissions, business rules, processing flow, transaction scope, selecting data to read/write | SQL execution plan inside the DBMS |
| MyBatis | Linking Mappers to SQL, building declared dynamic SQL, binding parameters, mapping results, managing operations via sessions | Business correctness, index design, SQL validity across every DBMS |
| JDBC driver | Providing JDBC implementation, translating JDBC calls into DBMS exchanges, exposing data and errors via JDBC | Business policies, domain object structure, optimal query design |
| DBMS | Parsing and executing SQL, query planning, storage, constraints, locks, transaction and recovery mechanisms | End-user business permissions if the application does not pass or establish proper context |

The four layers collaborate closely, yet cannot substitute for one another. For instance, safe parameter binding is the job of MyBatis combined with JDBC; permission to view a customer profile must still be designed in the application and, where appropriate, reinforced by database mechanisms.

## 2. Responsibilities of the Java Application

### 2.1. Deciding What Work Needs to Be Done

The application defines business requirements: who can create a customer, which fields are mandatory, what the initial status is, when to send notifications, and which operations must succeed together.

Example:

```text
Create customer request
    1. Authenticate caller and verify permissions.
    2. Validate mandatory email, length, and format rules.
    3. Normalize email according to system policy.
    4. Create customer with status ACTIVE.
    5. Write data changes belonging to the same unit of work.
    6. Complete the transaction and return the appropriate result.
```

MyBatis does not know whether `ACTIVE` is a valid initial status. Nor does it know whether a user is permitted to create a customer for another organization. If the SQL lacks an organization scoping condition, MyBatis can still execute that SQL successfully.

### 2.2. Defining Transaction Boundaries

The application decides which operations form a single unit of work. For instance, creating a customer and writing an audit record into the same database may need to share one transaction.

That requires the operations to use the same transactional resource according to the actual configuration. Two Mappers sitting inside the same Java method are not enough by themselves to guarantee they use the same connection or transaction.

If sending an email or calling an external service is also involved, a database rollback does not automatically recall the email or undo the HTTP call. The application must design coordination, such as writing an event into an outbox table within the same transaction and dispatching it afterward. That is an architectural decision, not a feature automatically generated by a Mapper.

### 2.3. Managing Resource Usage and Error Handling

In plain MyBatis, application code is typically responsible for opening and closing `SqlSession`, committing, and rolling back. When integrated with Spring, the application uses the integration's session and transaction management mechanisms.

The application must also decide:

- Which errors translate into business responses, such as an email already existing.
- Which errors should be logged and raised as operational incidents.
- Which operations may be retried, under what conditions, and how many times.
- Which cases leave commit outcomes ambiguous due to connection loss.

Do not retry every error blindly. A write may have already committed before the connection dropped while returning the result. To retry safely, the application needs mechanisms such as an idempotency request key or suitable deduplication rules.

## 3. Responsibilities of MyBatis

### 3.1. Linking Mapper Methods to SQL Statements

A Mapper interface provides a Java surface to invoke data operations. MyBatis locates the corresponding mapped statement per configuration, usually based on the Mapper's namespace and method name.

```java
public interface CustomerMapper {
    Customer findById(@Param("id") long id);
    int insert(Customer customer);
}
```

`@Param` here is `org.apache.ibatis.annotations.Param`. With Mapper XML, the namespace must point to the fully qualified name of the interface and the statement `id` must match the corresponding method.

MyBatis does not infer the entire SQL just from the word `findById`. The developer supplies the SQL via XML, annotations, or a suitable provider mechanism.

### 3.2. Assembling SQL and Binding Parameters

MyBatis processes dynamic SQL declared with elements such as `if`, `choose`, `where`, `set`, and `foreach`. It produces the final SQL statement along with the list of parameters to pass down to JDBC.

Example:

```xml
<select id="findById" resultMap="customerResultMap">
    SELECT id, email, status
    FROM customers
    WHERE id = #{id}
</select>
```

With this SQL, `#{id}` creates a JDBC parameter slot, typically represented by `?`. The value is bound via the appropriate JDBC operation rather than concatenated directly into the SQL text.

```text
SQL:       SELECT id, email, status FROM customers WHERE id = ?
Parameter: 42
```

`#{...}` is for values. It does not substitute table names, column names, or SQL keywords. Conversely, `${...}` interpolates text into SQL, so untrusted content can alter the query structure. If a sort column must be selectable, the application must map the input choice to an allowlist of column names or use controlled SQL branches.

Even when `#{...}` is used properly, MyBatis still does not automatically add missing access-permission or tenant-scoping conditions to the query.

### 3.3. Mapping Data Types and Objects

MyBatis uses `TypeHandler` to coordinate conversion between Java values and JDBC representations. When reading results, MyBatis uses mapping configurations such as `resultMap`, column names, aliases, and auto-mapping rules to instantiate or populate Java object properties.

```xml
<resultMap id="customerResultMap" type="example.Customer">
    <id property="id" column="id"/>
    <result property="email" column="email"/>
    <result property="status" column="status"/>
</resultMap>
```

The work divides into multiple stages:

1. The DBMS returns column values in its own data types.
2. The driver exposes the data via JDBC APIs such as `ResultSet`.
3. `TypeHandler` reads the value using the corresponding JDBC operation and converts it to the needed Java type.
4. MyBatis places the value into the object per mapping configuration.

If a column can be `NULL`, the Java type and conversion rules must represent that meaning. For example, `Long` can represent an absent value, whereas `long` cannot represent `null` directly. Picking the wrong type or configuration can raise errors or cause absent values to be misinterpreted.

### 3.4. Coordinating Operations Within a Session

`SqlSession` is the working entry point to MyBatis: obtaining Mappers, invoking statements, and coordinating commit, rollback, flush, or session close depending on usage mode.

A regular `SqlSession` must not be arbitrarily shared across multiple threads. When using Spring, Spring-managed Mappers or sessions have their own usage model; do not mix in plain MyBatis lifecycle rules by manually opening and closing sessions alongside them.

MyBatis also offers features like caching and batch execution. They affect the number of database round trips, when commands are sent, or when errors surface. They do not turn incorrect business logic into valid logic, nor do they replace the DBMS's consistency mechanisms.

## 4. Responsibilities of the JDBC Driver

JDBC is Java's standard API set for working with relational data. A JDBC driver is the implementation that lets an application use that API to communicate with a specific DBMS.

When MyBatis calls `Connection`, `PreparedStatement`, or `ResultSet`, the driver performs the underlying communication. Depending on the driver and configuration, tasks such as statement preparation, buffering, batch transmission, or fetching results may be handled differently.

The driver typically handles:

- Establishing and maintaining connections over the DBMS's protocol.
- Sending statements and parameters, and receiving results or errors from the server.
- Providing JDBC objects for applications and frameworks to consume results.
- Converting data between JDBC representations and the wire representation exchanged with the DBMS.
- Executing JDBC requests such as commit, rollback, and changing connection properties as supported.

### The Driver Is Not a Business Optimizer

The driver does not know whether a query returning a million rows is actually needed for a screen. Nor does it add pagination filters, check permissions, or fix an algorithm that executes a query for every item in a list.

Picking the right driver and configuring it properly is important, yet upgrading the driver version does not replace fixing bad SQL or inefficient data access design.

### Connection Pool Is a Separate Component

In server applications, `DataSource` is usually provided by a connection pool. The pool manages allocating and reusing connections; the driver provides the underlying JDBC communication capability.

```text
Application / MyBatis
        ↓ borrow connection
DataSource / Connection pool
        ↓ use JDBC connection
JDBC driver
        ↓ database protocol
DBMS
```

Closing a pool-wrapped connection typically returns the connection to the pool per pool mechanics rather than always closing the physical connection immediately. Thus, resource exhaustion can stem from unclosed sessions, long-running transactions, or an undersized pool; do not blame every connection exhaustion on the driver.

## 5. Responsibilities of the DBMS

### 5.1. Understanding and Executing SQL

The DBMS parses syntax, checks database objects and permissions, builds an execution plan, and runs the SQL. It decides how to access tables and indexes based on SQL, statistics, configuration, and its optimizer.

MyBatis sending a SQL statement with `WHERE email = ?` does not guarantee the DBMS will definitely use an index on `email`. Parameter types, type conversions, data distribution, expressions in predicates, and many other factors can influence the execution plan.

Responsibilities chain as follows:

- Developers and operators design SQL, schemas, indexes, and settings.
- MyBatis and the driver pass the request down to the database.
- The DBMS optimizer chooses an execution plan under current conditions.

### 5.2. Enforcing Data Constraints

Constraints such as `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, foreign keys, and `CHECK` declared in the schema belong to the DBMS's enforcement scope.

For instance, the rule that customer emails must be unique should be expressed with an appropriate constraint in the database, aligned with the application's normalization and email comparison policies.

Checking only before writing leaves a race window:

```text
Request A: check email → does not exist
Request B: check email → does not exist
Request A: INSERT
Request B: INSERT
```

Without a unique constraint or proper synchronization, both writes can succeed. Checking in the application helps provide early feedback; database constraints protect data integrity against concurrent writes and other write sources.

The application still must handle the case where the DBMS rejects a write due to a constraint violation.

### 5.3. Executing Transactions and Concurrency Control

The DBMS provides commit, rollback, locking, conflict detection, and supported isolation levels. The application or transaction manager requests starting, completing, or aborting a unit of work via JDBC resources.

Distinguish clearly:

| Question | Primary responsible party |
|---|---|
| Which operations must succeed together? | Application design |
| Do the operations participate in the same managed transaction? | Configuration and usage of sessions, connections, and transaction manager |
| How are commit/rollback requests sent to the server? | MyBatis or transaction manager coordinating with the JDBC driver |
| How are changes persisted and concurrency rules enforced? | DBMS |
| Should a conflict or connection error be retried? | Application policy based on error type and operation semantics |

Simply placing operations inside one transaction is not enough to protect all business invariants. Read-then-write flows also need appropriate isolation levels, locking, conditional updates, or version control mechanisms.

## 6. End-to-End Example: Creating a Customer with Plain MyBatis

The example below illustrates responsibilities using plain MyBatis with application-managed sessions. Assume `SqlSessionFactory` is already configured with a `DataSource`, the Mapper XML is registered, and required libraries are available.

### 6.1. Object and Mapper

```java
package example;

public class Customer {
    private Long id;
    private String email;
    private String status;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

```java
package example;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);
    int insert(Customer customer);
}
```

Corresponding Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <resultMap id="customerResultMap" type="example.Customer">
        <id property="id" column="id"/>
        <result property="email" column="email"/>
        <result property="status" column="status"/>
    </resultMap>

    <select id="findById" resultMap="customerResultMap">
        SELECT id, email, status
        FROM customers
        WHERE id = #{id}
    </select>

    <insert id="insert" useGeneratedKeys="true" keyProperty="id">
        INSERT INTO customers (email, status)
        VALUES (#{email}, #{status})
    </insert>
</mapper>
```

The example assumes `customers.id` is generated by the database and the driver supports returning generated keys under this configuration. `useGeneratedKeys` asks MyBatis to use JDBC's key-retrieval capability; it does not invent a key-generation strategy for every DBMS. Depending on the database and driver, key column configuration or another key-retrieval approach may be needed.

### 6.2. Application Service Owning the Transaction Boundary

```java
package example;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class CustomerService {
    private final SqlSessionFactory sessionFactory;

    public CustomerService(SqlSessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Customer create(String rawEmail) {
        if (rawEmail == null || rawEmail.trim().isEmpty()) {
            throw new IllegalArgumentException("Email must not be empty");
        }

        Customer customer = new Customer();
        customer.setEmail(rawEmail.trim());
        customer.setStatus("ACTIVE");

        try (SqlSession session = sessionFactory.openSession(false)) {
            try {
                CustomerMapper mapper = session.getMapper(CustomerMapper.class);
                int affected = mapper.insert(customer);
                if (affected != 1) {
                    throw new IllegalStateException("Failed to create exactly one customer");
                }
                session.commit();
                return customer;
            } catch (RuntimeException ex) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackEx) {
                    ex.addSuppressed(rollbackEx);
                }
                throw ex;
            }
        }
    }
}
```

This example focuses on session lifecycle and transactions. Email validation here stops at non-emptiness; a real application needs to add access checks, length limits, and defined business rules. Do not assume every system normalizes emails the exact same way.

Responsibility breakdown in the example:

1. **Application** validates input, picks the initial status, and decides to commit after the operation succeeds.
2. **MyBatis** locates statement `example.CustomerMapper.insert`, reads Java properties, binds parameters, and processes the returned key.
3. **Driver** performs JDBC communication with the DBMS and delivers results to MyBatis.
4. **DBMS** writes the new row, generates the key per schema, checks constraints, and processes the commit.
5. **Application** receives the object after commit succeeds; the session is closed by `try-with-resources`.

The affected row count is not the primary key. In the example, `affected` checks the `INSERT` outcome; the generated key is assigned by MyBatis into `customer.id` via `keyProperty` if key retrieval works properly.

If a commit error occurs due to connection loss, calling rollback afterward does not prove the write was not already committed on the server. The application must distinguish clear pre-commit errors from situations where the transaction outcome is uncertain.

### 6.3. When Moving to Spring Boot

In a typical Spring-integrated MyBatis configuration, the service is invoked through Spring's transaction management and uses injected Mappers. The transaction manager and MyBatis–Spring integration manage the transactional resources.

Do not copy the manual session-opening, commit, and rollback pattern from the example above into a method whose transaction is managed by Spring. First clarify who owns the transaction, which `DataSource` the Mapper uses, and whether the call actually passes through the configured transaction mechanism.

`@Transactional` expresses transaction scope at the application layer per Spring configuration and rules. It does not make external systems participate in the same transaction, nor does it make SQL lacking business conditions correct.

## 7. Identifying Which Layer to Inspect on Failure

A single error can surface across multiple layers. Where an exception is thrown is not necessarily where the root cause originated.

| Symptom | Question to check first | Related responsibility |
|---|---|---|
| Mapped statement not found | Do namespace, statement id, and Mapper registration match? | MyBatis configuration |
| DBMS reports SQL syntax error | Is the final SQL after dynamic processing valid for the active DBMS? | SQL written by developer, built by MyBatis, checked by DBMS |
| Java property receives wrong data | Are column names, aliases, `resultMap`, Java types, and `TypeHandler` right? | MyBatis mapping combined with JDBC representation |
| Duplicate email rejected | Was a unique constraint violated, and is normalization policy consistent? | DBMS enforces constraint; application translates error |
| Query is correct yet slow | Is the bottleneck acquiring connection, transferring data, executing SQL, or mapping? | Must measure across layers |
| Partial data still persisted after error | Did statements share the same transaction, or was auto-commit/another session used? | Application and resource management configuration |
| Connection pool exhausted | Are sessions/transactions held too long, leaked, or waiting on locks? | Resource lifecycle, pool, and database activity |
| Read data looks stale | Is caching, a long-running read transaction, or a different read source involved? | Caching policy and read architecture, DBMS isolation mechanism |

For instance, an error message passing through MyBatis is not enough to conclude MyBatis did something wrong. The DBMS may have rejected data due to a valid constraint. Conversely, SQL running fine in a database admin tool does not prove the Mapper is right: parameters, JDBC types, account permissions, and transaction context may differ.

When diagnosing, record the final SQL, safe-level parameters, exception cause chain, timestamp, and transaction context. Never log passwords, tokens, or sensitive data directly.

## 8. Dividing Responsibilities for Optimization and Testing

### Performance Optimization

Total latency of a Mapper call can include waiting for a connection, preparing the statement, network transmission, lock waits, SQL execution, transferring results, and object mapping. Looking only at total call duration is not enough to know where to optimize.

- **Application:** limit the amount of data fetched; avoid calling queries repeatedly per item when a better query can be designed.
- **MyBatis:** control mapping, dynamic SQL, nested selects, caching, and batching as needed.
- **Driver and pool:** inspect fetch behavior, timeouts, pool size, and driver-specific options.
- **DBMS:** analyze execution plans, indexes, statistics, locks, and server resources.

Batching can cut round trips, yet does not automatically reduce all execution cost or resolve lock contention. Caching can reduce queries, yet needs refresh policies and scope matched to all data mutation sources.

### Testing by Boundary

Different layers require different kinds of evidence:

| Testing scope | What must be proven |
|---|---|
| Application business logic | Invalid inputs are rejected, permissions are checked, processing flows are right |
| Mapper integration | SQL runs on the target DBMS, parameters and results map accurately |
| Schema and constraints | Required fields, uniqueness, and data relationships are properly enforced |
| Transaction integration | Changes actually commit together or roll back together on error |
| Concurrency scenarios | Business rules still hold when multiple read/write requests contend |

Mocking Mappers helps test business decisions, yet does not prove SQL validity, generated key retrieval, or that `resultMap` works. A test database of a different engine than the target DBMS can also miss differences in syntax, data types, locking, and transaction mechanics.

## 9. Misconceptions to Avoid

**"Having Mappers means no need to care about SQL."** Mappers are the interface for invoking data operations; the developer still owns SQL content, column selection, and query conditions.

**"Using `#{...}` makes the query completely safe."** Parameter binding handles values at parameter slots. Permission checks, data scoping, and controlling text-interpolated SQL parts remain necessary.

**"MyBatis auto-commits when the service method exits."** This depends on the actual transaction mechanism. With plain MyBatis in the example, the application calls commit; with Spring, the transaction manager completes the transaction per configuration and execution outcome.

**"Checking duplicates in Java means `UNIQUE` is unnecessary."** Concurrent requests can pass the check together. Database constraints protect uniqueness at the point of write.

**"The driver makes SQL run on every database."** JDBC standardizes the programming interface; SQL syntax, data types, key generation, and many behaviors still depend on the DBMS and driver capabilities.

**"Successful commit means every external side effect is also complete."** A database commit applies only to resources actually enlisted in that transaction. Notification steps or external service calls need separate coordination mechanisms.

## 10. Self-Check

1. A SQL statement missing a `tenant_id` filter yet returning syntactically valid results is a bug belonging to which design responsibility?
2. Why does a Mapper returning `int` after `INSERT` not mean that value is the newly generated primary key?
3. When an email is duplicated, what must the DBMS and the application each do?
4. Why can two operations invoked inside the same Java method still end up in two separate transactions?
5. When SQL runs fast in a database admin tool yet the Mapper is slow, which additional stages should be measured?
6. Why do tests using a mocked Mapper fail to catch a broken `resultMap`?

### Answer Hints

1. The developer must design and enforce proper data scoping in the application/SQL; MyBatis does not know tenant authorization rules on its own.
2. `int` usually represents the affected row count under the example's regular execution. Generated keys are retrieved via a separate mechanism and assigned to the configured property.
3. The DBMS enforces the unique constraint; the application handles the error and returns an appropriate business response.
4. Operations might open separate sessions, use different connections, have auto-commit enabled, or participate in different transaction configurations.
5. Check connection acquisition time, parameter types and binding, lock waits, result transfer, query counts, mapping, and actual transaction context.
6. A mocked Mapper does not execute SQL, does not receive a `ResultSet` from the driver, and does not run MyBatis mapping.

When designing a data operation, spell out four things: what the application requests, how MyBatis turns that request into a data operation, how the driver transports the request, and what the DBMS guarantees during execution. Clear boundaries keep SQL authoring, transaction integration, testing, and troubleshooting grounded in evidence.
