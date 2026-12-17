# JDBC, Object-Relational Mapping, and Database Responsibilities

A Java application typically needs to persist users, orders, payments, or activity logs into a database. The application must open connections, send SQL statements, pass parameters, read results, and handle errors. When many requests run concurrently, the application must also manage transactions and cap connection counts so the DBMS is not overloaded.

**JDBC (Java Database Connectivity)** provides the standard API for Java programs to communicate with relational databases. **ORMs (Object-Relational Mapping)** such as Hibernate help map Java objects to database tables and rows. Both facilitate data access, yet they play different roles. Whether using raw JDBC or an ORM, the DBMS remains responsible for storage, SQL execution, integrity enforcement, transaction coordination, and concurrency control.

This lesson belongs to the **Application Connections** chapter of **DATABASE_FUNDAMENTALS**. Learners will understand the path from a Java application to the DBMS, the roles of the JDBC driver and `DataSource`, how to use `Connection`/`PreparedStatement`/`ResultSet`, how to manage transactions and connection pools, ORM/JPA fundamentals, common pitfalls like SQL injection and N+1 queries, and the boundary of responsibilities between applications and databases. Examples use Java and PostgreSQL; exact configuration syntax or implementation details may vary across drivers, frameworks, and DBMSs.

Java snippets use Java 17+ syntax (including text blocks and switch expressions); unrelated imports, dependency injection setup, and boilerplate are omitted to keep focus on the API.

## 1. Why Does an Application Connect to a Database?

A business application typically consists of multiple layers:

- **Interface / API:** receives requests from users or external systems.
- **Business / service layer:** enforces business rules and coordinates processing steps.
- **Data access layer:** translates requests into query statements or ORM operations.
- **Database:** stores data, executes queries, enforces constraints, and manages transactions.

For example, when a customer places an order, the application must check products, create an order, insert order line items, and decrement inventory. Related operations must run inside a single transaction to avoid partial states such as creating an order without updating inventory.

```mermaid
flowchart TD
    U["Users / external systems"] --> API["API / Controller"]
    API --> S["Service: business rules"]
    S --> D["Data access: JDBC or ORM"]
    D --> DR["JDBC driver / connection pool"]
    DR --> DB["DBMS: SQL, transaction, storage"]
    DB --> D
```

The application sends requests through a data access API; the driver translates JDBC calls into the protocol understood by the DBMS. Results flow back in the reverse direction.

### 1.1. What is JDBC?

JDBC is a Java API set allowing applications to:

- Acquire connections to a database.
- Send SQL and pass parameters.
- Read query results.
- Start, commit, or roll back transactions.
- Receive error information from the driver/DBMS.
- Retrieve metadata about results and data structures.

JDBC is an **API**, not a database and not a single network protocol. Each DBMS vendor's driver implements the JDBC API and handles specific wire communication.

### 1.2. What is an ORM?

ORM is a technique for mapping between an object model and a relational model. For example, a Java `Customer` class can map to a `customers` table; each object corresponds to a row, attributes correspond to columns, and object references correspond to foreign keys or join tables.

ORMs reduce manual mapping boilerplate, manage entity lifecycles, and generate SQL for common operations. However, ORMs do not eliminate SQL, indexes, transactions, constraints, or schema design responsibilities. Developers still need to understand the queries an ORM generates and their impact on the DBMS.

### 1.3. JDBC and ORM are not mutually exclusive

An application may use an ORM for routine CRUD operations and JDBC/native SQL for complex reporting or specially tuned paths. What matters is managing transactions and connections consistently across both, avoiding two independent write mechanisms operating outside the same transaction boundary.

## 2. The Path from Java to the DBMS

When an application runs a query, components collaborate as follows:

1. The application requests a `Connection` from a `DataSource` or `DriverManager`.
2. The JDBC driver provides a connection to the DBMS.
3. The application creates a `Statement` or `PreparedStatement`.
4. The driver transmits the statement and parameters via the DBMS protocol.
5. The DBMS parses, checks permissions, plans, and executes the SQL.
6. The DBMS returns rows or error status.
7. The driver converts results into JDBC objects such as `ResultSet`.
8. The application reads results and closes resources.

```mermaid
sequenceDiagram
    participant App as Java application
    participant DS as DataSource / Pool
    participant Driver as JDBC driver
    participant DB as DBMS
    App->>DS: getConnection()
    DS->>Driver: borrow or open connection
    Driver->>DB: connect via DB protocol
    DB-->>Driver: confirm connection
    Driver-->>App: Connection
    App->>Driver: PreparedStatement + parameters
    Driver->>DB: SQL and bind values
    DB-->>Driver: rows / update count / error
    Driver-->>App: ResultSet or result
    App->>DS: close Connection
    Note over DS,DB: With a pool, close typically returns the connection to the pool
```

### 2.1. JDBC driver

A driver is a set of classes implementing JDBC interfaces for a DBMS or compatible protocol. For instance, PostgreSQL has its own JDBC driver. The driver handles:

- Creating network connections and authenticating.
- Transmitting statements and parameters using the database protocol.
- Receiving data and converting types to Java types.
- Reporting errors via `SQLException` and subclasses.
- Supporting JDBC features offered by the driver/DBMS.

Applications should use driver versions compatible with their Java and DBMS versions. Never copy driver JARs arbitrarily into source code; manage dependencies via Maven/Gradle or your project's build system.

### 2.2. DriverManager and DataSource

Two common ways to obtain connections:

| Component | Role | Typical use case |
| --- | --- | --- |
| `DriverManager` | Creates direct connections from a JDBC URL and credentials | Small examples, CLI tools, learning exercises |
| `DataSource` | Abstraction providing connections; can be backed by a pool or container | Server applications, multi-request services |

`DriverManager` is simple and helpful when learning the API. In long-lived server applications, configure a `DataSource` backed by a connection pool to reuse connections, enforce limits, and apply timeouts.

### 2.3. JDBC URL and dependencies

PostgreSQL URL example:

```text
jdbc:postgresql://localhost:5432/shop
```

Meaning:

- `jdbc:postgresql`: JDBC driver type.
- `localhost`: database host in this example.
- `5432`: default PostgreSQL port commonly used.
- `shop`: database name.

With Maven, the PostgreSQL driver coordinates are `org.postgresql:postgresql`. Manage versions via dependency management/BOM or project-approved versions. Never embed passwords directly in URLs committed to repositories.

## 3. Connection: The Database Connection Resource

`Connection` represents a JDBC working session with the database. It provides methods to create statements, configure transactions, commit/roll back, and inspect metadata.

Simple example using `DriverManager`:

```java
String url = "jdbc:postgresql://localhost:5432/shop";

try (Connection connection =
         DriverManager.getConnection(url, dbUser, dbPassword)) {
    // Execute queries on the connection.
}
```

`dbUser` and `dbPassword` must come from secure external configuration, such as a secret manager or securely managed environment variables.

### 3.1. Opening and closing connections

Every connection consumes resources on both the application and DBMS: sockets, memory, session state, transactions, and sometimes a backend process. Opening connections without closing them can exhaust application connections or hit DBMS connection limits.

Java supports **try-with-resources** for objects implementing `AutoCloseable`, including `Connection`, `Statement`, and `ResultSet`. Resources close automatically upon exiting the block, even if an exception is thrown.

### 3.2. Closing a Connection when using a pool

When a `Connection` comes from a connection pool, calling `close()` usually does not close the physical socket immediately. Instead, the pool reclaims the connection and marks it ready for another request. That is why applications must still call `close()` via try-with-resources: doing so returns the resource to the pool.

Never store a `Connection` in a singleton field or share a single `Connection` across concurrent requests. A `Connection` holds transaction and session state; sharing it arbitrarily can interleave operations into the wrong transaction or collide on statements/result sets.

### 3.3. Connections are not immortal objects

A connection can drop due to network interruptions, DBMS restarts, failovers, timeouts, or pool policies. Applications must handle connection errors and obtain fresh connections per policy. Never assume a connection opened at startup will stay alive for the process lifetime.

## 4. Statement, PreparedStatement, and ResultSet

JDBC provides several statement types. Choosing the right one keeps queries clear, safe, and maintainable.

| API | Purpose | Characteristics |
| --- | --- | --- |
| `Statement` | Executes SQL without bind parameters | Never concatenate user input into SQL |
| `PreparedStatement` | Executes SQL with `?` placeholders | Passes values via setters; suited for parameterized queries |
| `CallableStatement` | Calls stored procedures/functions per DBMS support | Used when invoking database routines |

### 4.1. Querying with PreparedStatement

```java
String sql = """
    SELECT customer_id, full_name, email
    FROM customers
    WHERE customer_id = ?
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, customerId);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            long id = result.getLong("customer_id");
            String name = result.getString("full_name");
            String email = result.getString("email");

            // Map data to DTO or execute business logic.
        }
    }
}
```

JDBC parameters are 1-indexed. `setLong(1, customerId)` binds the value to the first placeholder. Reading columns by name from `ResultSet` is clearer than by column index.

### 4.2. Why bind parameters?

Unsafe:

```java
String sql =
    "SELECT * FROM customers WHERE email = '" + email + "'";
```

If `email` comes from untrusted input, the string can alter the SQL structure. This is a **SQL injection** vulnerability.

Safe:

```java
String sql = "SELECT * FROM customers WHERE email = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    // Execute query.
}
```

`PreparedStatement` separates statement structure from data values. The driver sends the statement and bound parameters separately so values are never parsed as SQL syntax.

**Note:** `?` placeholders are for values, not table names, column names, or SQL keywords. When dynamic sort columns are needed, map user selections through an allowlist of controlled identifiers before appending the validated identifier to SQL. Never concatenate arbitrary input strings.

### 4.3. ResultSet is a cursor for reading results

`ResultSet` starts positioned before the first row. Call `next()` to advance to the next row; `true` means a row exists, `false` means no more rows.

Getters like `getString`, `getLong`, `getBigDecimal`, and `getTimestamp` read values by column name or position. Choose Java types matching the SQL types and watch for `NULL` values.

Example checking `NULL` on a numeric column:

```java
long value = result.getLong("optional_number");
if (result.wasNull()) {
    // The SQL column value was NULL.
}
```

For certain types, you can use `getObject(column, JavaType.class)` when supported by the driver. Never assume primitive getters return Java `null` for SQL `NULL`; primitive getters return default primitive values (like `0`) and require checking `wasNull()`.

### 4.4. executeQuery, executeUpdate, and execute

- `executeQuery()` is for statements returning a single `ResultSet`, typically `SELECT`.
- `executeUpdate()` is for `INSERT`, `UPDATE`, `DELETE`, or DDL; returns affected row counts per driver/DBMS rules.
- `execute()` is for statements whose result type may vary or return multiple results.

Inspecting affected row counts helps detect when an `UPDATE` matched zero rows. A statement can run without SQL errors yet affect `0` rows; the application must decide whether that is normal or a business conflict.

## 5. Writing Data, Generated Keys, and Batching

### 5.1. INSERT and retrieving generated keys

```java
String sql = """
    INSERT INTO customers (full_name, email)
    VALUES (?, ?)
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         sql, Statement.RETURN_GENERATED_KEYS)) {

    statement.setString(1, fullName);
    statement.setString(2, email);

    int affected = statement.executeUpdate();
    if (affected != 1) {
        throw new SQLException("Expected one inserted row");
    }

    try (ResultSet keys = statement.getGeneratedKeys()) {
        if (keys.next()) {
            long customerId = keys.getLong(1);
        }
    }
}
```

Whether and how generated keys are returned depends on the driver and DBMS. In PostgreSQL, `INSERT ... RETURNING customer_id` is also a common pattern to retrieve generated keys.

### 5.2. Batch inserts

When inserting many rows, batching reduces network round trips and can improve throughput:

```java
String sql = """
    INSERT INTO order_items (order_id, product_id, quantity)
    VALUES (?, ?, ?)
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    for (OrderItem item : items) {
        statement.setLong(1, item.orderId());
        statement.setLong(2, item.productId());
        statement.setInt(3, item.quantity());
        statement.addBatch();
    }

    int[] counts = statement.executeBatch();
}
```

Batching does not automatically wrap all statements in an atomic transaction. If business rules require all-or-nothing semantics, manage transactions explicitly and inspect batch update counts per driver capabilities.

## 6. Transactions via JDBC

Transactions group multiple database operations into one logical unit. ACID properties describe the target guarantees:

- **Atomicity:** changes in the transaction commit together or roll back together.
- **Consistency:** a valid transaction preserves constraints and database-enforced invariants.
- **Isolation:** concurrent transactions do not see arbitrary intermediate states; the isolation level defines guarantees.
- **Durability:** after a successful commit, the DBMS persists changes per configuration and guarantees.

### 6.1. Auto-commit

A JDBC `Connection` defaults to auto-commit mode. Each statement executes in its own transaction per driver/DBMS behavior. For multi-step operations, disable auto-commit and manage `commit()`/`rollback()` explicitly.

### 6.2. Money transfer example

Suppose we transfer 100,000 VND from account A to account B. Both updates must commit together. Example using a conditional update to prevent negative balances:

```java
String debitSql = """
    UPDATE accounts
    SET balance = balance - ?
    WHERE account_id = ?
      AND balance >= ?
    """;

String creditSql = """
    UPDATE accounts
    SET balance = balance + ?
    WHERE account_id = ?
    """;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        int debited;
        try (PreparedStatement debit =
                 connection.prepareStatement(debitSql)) {
            debit.setBigDecimal(1, amount);
            debit.setLong(2, sourceAccountId);
            debit.setBigDecimal(3, amount);
            debited = debit.executeUpdate();
        }

        if (debited != 1) {
            throw new IllegalStateException(
                "Source account missing or insufficient balance");
        }

        int credited;
        try (PreparedStatement credit =
                 connection.prepareStatement(creditSql)) {
            credit.setBigDecimal(1, amount);
            credit.setLong(2, targetAccountId);
            credited = credit.executeUpdate();
        }

        if (credited != 1) {
            throw new IllegalStateException("Target account not found");
        }

        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

Here, if a write fails or a business check fails, the transaction rolls back. When the `try` block exits, the `Connection` is closed or returned to the pool.

In production systems, you must also handle identical source/target accounts, non-positive amounts, currency precision, request idempotency, deadlocks, and dropped connections during commit. A network failure immediately after sending `COMMIT` leaves the client unsure whether the commit succeeded; never automatically repeat transfers without idempotency or reconciliation.

### 6.3. Isolation levels via JDBC

JDBC defines constants to set isolation levels:

```java
connection.setTransactionIsolation(
    Connection.TRANSACTION_READ_COMMITTED
);
```

Common levels include `READ_UNCOMMITTED`, `READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE`. Supported levels and exact implementations vary by DBMS. PostgreSQL, for instance, treats `READ_UNCOMMITTED` as `READ_COMMITTED`.

Do not set the highest isolation level everywhere out of habit. Identify the invariants you need to protect, verify DBMS behavior, and prepare to handle serialization failures/deadlocks when using stronger isolation.

## 7. SQLException and Error Handling

JDBC calls can fail due to invalid SQL, missing permissions, constraint violations, timeouts, lost connections, or transaction conflicts. Most JDBC errors surface as `SQLException` or subclasses.

Useful methods:

- `getMessage()`: error message.
- `getSQLState()`: five-character SQL state code, if provided by the driver.
- `getErrorCode()`: vendor-specific error code.
- `getNextException()`: chained subsequent exceptions.
- `getCause()`: underlying cause if present.

### 7.1. Common SQLSTATE classes

| SQLSTATE class | General meaning | Handling direction |
| --- | --- | --- |
| `08` | Connection exception | Check network, DBMS, timeouts, and pool state |
| `23` | Integrity constraint violation | Distinguish invalid input, duplicate key, or business conflict |
| `40` | Transaction rollback | May require rollback and full transaction retry for eligible errors |
| `42` | Syntax or SQL object error | Check SQL, schema, and privileges |
| `28` | Authentication/authorization failure | Check credentials, roles, and access rights |

These are broad class prefixes; exact codes and retryability depend on the DBMS and driver. Never retry every `SQLException`. Syntax errors or constraint violations, for example, do not resolve themselves on retry.

### 7.2. Bounded retries

On deadlocks or serialization failures, the DBMS may roll back a transaction. The application can retry the **entire transaction** if business logic allows, using bounded attempts, backoff, and deduplication. Never retry only the final `UPDATE` if its decision relied on stale reads.

### 7.3. Selective logging

Logs need sufficient diagnostic context: operation type, correlation/request ID, timestamp, SQLSTATE, duration, and affected row counts. Avoid logging passwords, tokens, sensitive PII, or full raw parameter values unnecessarily. When debugging errors, mask/redact sensitive details per data policy.

## 8. Connection Pools: Managing Concurrent Connections

Opening a new network connection for every query costs time and resources. A **connection pool** keeps a group of established connections; the application borrows one when needed and returns it upon completion.

```mermaid
flowchart TD
    A["Request 1"] --> P["Connection pool"]
    B["Request 2"] --> P
    C["Request 3"] --> P
    P --> C1["Connection 1"]
    P --> C2["Connection 2"]
    P --> C3["Connection 3"]
    C1 --> DB["DBMS"]
    C2 --> DB
    C3 --> DB
```

### 8.1. Benefits

- Reuses authenticated connections.
- Reduces physical connection open/close churn.
- Caps how many connections an application opens to the DBMS.
- Detects and evicts broken connections per configuration.
- Enforces acquisition timeouts when exhausted, helping surface overload.

### 8.2. Pool configuration considerations

| Parameter | Meaning | Risk if misconfigured |
| --- | --- | --- |
| Maximum pool size | Maximum connections in the pool | Too high exhausts DBMS resources; too low queues requests |
| Minimum idle | Minimum idle connections retained | Wastes baseline resources if set too high |
| Connection timeout | Wait time to borrow a connection | Too long hangs requests; too short causes false errors on bursts |
| Idle timeout | Time an idle connection is kept | Too low causes constant open/close churn |
| Max lifetime | Maximum age of a connection | Must align with timeouts, proxies, and DBMS policies |
| Leak detection | Detects connections held too long | Threshold too low generates false alarms |

### 8.3. Example DataSource configuration with HikariCP

An application can configure its pool once at startup:

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl("jdbc:postgresql://db-host:5432/shop");
config.setUsername(dbUser);
config.setPassword(dbPassword);
config.setMaximumPoolSize(10);
config.setConnectionTimeout(3000);

HikariDataSource dataSource = new HikariDataSource(config);
```

These numbers are illustrative only. Pool size depends on application instance counts, concurrent requests, hold times, DBMS limits, and load from other applications. Close the `DataSource`/pool in the application's shutdown lifecycle to release managed connections and threads.

### 8.4. Pools do not give the DBMS infinite capacity

If 10 application instances each allow 30 connections, theoretical total connections reach 300, excluding background jobs and operational tools. Budget **total connections system-wide**, not just one instance's setting.

Oversized pools increase context switching, memory usage, contention, and scheduling overhead on the DBMS. Undersized pools queue requests. Measure throughput, latency, pool wait time, and resource utilization to tune.

### 8.5. Keep connection hold times short

Never hold a connection while waiting on user input, calling slow external APIs, or performing non-database tasks. Acquire connections close to database work, finish transactions quickly, and return connections to the pool. If a long workflow requires calling external services, consider an outbox/workflow pattern instead of holding a database transaction open during the wait.

## 9. ORM and Object Mapping Models

In the relational model, data lives in tables, columns, primary keys, and foreign keys. In Java, applications work with objects, classes, collections, and object references. ORMs bridge the two models.

| Relational model | Object model |
| --- | --- |
| Table `customers` | Class `Customer` |
| Row | An entity instance |
| Column `email` | Field/property `email` |
| Primary key | Entity identifier |
| Foreign key | Reference or association |
| Join table | Many-to-many association mapping |
| Transaction | Unit of work persisting changes to the database |

ORMs cut down manual conversion code between `ResultSet` and objects. However, object graphs and relational schemas are not identical; ORMs require clear mapping rules.

### 9.1. JPA is a specification; Hibernate is an implementation

**Jakarta Persistence** (formerly Java Persistence API / JPA) defines the persistence model and API for Java. **Hibernate ORM** is a widely used implementation of that specification, alongside vendor extensions.

Distinguish:

- Jakarta Persistence defines standard annotations and APIs.
- Hibernate provides the ORM engine executing mappings, managing entities, and generating SQL.
- Spring Data JPA can layer repository abstractions atop Jakarta Persistence.
- The JDBC driver remains the underlying layer communicating with the DBMS.

Using Spring Data JPA does not bypass JDBC; every call still flows through the persistence provider and JDBC driver to execute SQL.

### 9.2. Entity example

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 200)
    private String fullName;

    @Column(nullable = false, unique = true)
    private String email;

    protected Customer() {
        // Constructor required by the persistence provider.
    }

    public Customer(String fullName, String email) {
        this.fullName = fullName;
        this.email = email;
    }
}
```

Annotations describe how the entity maps to tables and columns. Schema generation from entities depends on provider and environment settings; in production, manage schema changes with controlled migrations rather than auto-creating or dropping tables on startup.

### 9.3. Entities, persistence contexts, and units of work

ORMs typically manage a **persistence context** over a unit of work:

- Entities loaded into the context are tracked.
- The context maintains an identity map so a given identifier maps to a single managed instance within that context.
- When entity properties change, dirty checking detects differences.
- On flush, the provider generates the required SQL `INSERT`/`UPDATE`/`DELETE` statements.
- Transaction commit confirms changes in the DBMS.

Conceptual example:

```java
@Transactional
public void renameCustomer(long id, String newName) {
    Customer customer = entityManager.find(Customer.class, id);
    if (customer == null) {
        throw new CustomerNotFoundException(id);
    }

    customer.setFullName(newName);
    // The provider syncs changes on flush/commit.
}
```

Here, an explicit update call is not strictly necessary. The entity is managed; the provider detects the change and synchronizes it to the database. Exact flush timing depends on configuration and transaction context.

### 9.4. Lazy loading vs. eager loading

- **Lazy loading:** related associations/data are fetched only when accessed by application code.
- **Eager loading:** the provider loads related data upfront based on mappings or query plans.

Lazy loading avoids loading unneeded data, though accessing lazy relations after the persistence context closes can throw lazy initialization exceptions. Eager loading can generate huge queries or multi-table joins unnecessarily. Choose fetch plans per use case and inspect the actual generated SQL.

### 9.5. N+1 queries

A common performance bug:

1. One query fetches a list of 100 orders.
2. For each order, the application accesses `customer`.
3. The ORM fires an additional query for each unloaded customer.

That can total 1 + 100 queries—the **N+1 query problem**.

Mitigations include fetch joins, entity graphs, batch fetching, DTO projections, or writing tailored SQL queries. Joining every relationship is not always better either; joining collections can multiply rows, increase memory usage, and create duplicates. Fetch only the data each screen or use case requires.

## 10. Entity Relationships and Integrity Responsibility

ORMs can describe relationships in the object model, yet the DBMS still needs constraints to protect data regardless of whether writes originate from Java, SQL tools, batch jobs, or another service.

Example of an order with line items:

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "order",
               cascade = CascadeType.PERSIST)
    private List<OrderItem> items = new ArrayList<>();
}

@Entity
@Table(name = "order_items")
public class OrderItem {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private Order order;
}
```

Mappings describe relationships to the ORM. The database should still declare a foreign key from `order_items.order_id` to `orders.id`, `NOT NULL`, and needed constraints. ORM `cascade` controls propagation inside the persistence context; it does not replace database foreign keys or `ON DELETE CASCADE`. Both kinds of cascade have different semantics and execution timing.

### 10.1. Optimistic locking

ORMs commonly support optimistic locking via a version column:

```java
@Version
private long version;
```

On update, the provider checks the current version. If another transaction modified the entity first, the update matches zero rows and the provider throws an optimistic locking failure. This prevents silent lost updates at the entity level.

Optimistic locking does not automatically protect invariants spanning multiple rows. For cross-entity rules or predicates, evaluate constraints, transaction isolation, explicit locks, or atomic updates.

### 10.2. ORMs do not remove transactions

A service may use `@Transactional` or a framework transaction API. Although the syntax differs from raw JDBC, the DBMS still executes real transactions. Applications must understand where transactions start, when they end, which exceptions trigger rollback, and which operations can run outside transactions.

Avoid calling external APIs or performing slow tasks inside long transactions unnecessarily. Prolonged transactions hold locks, snapshots, and connections, increasing contention and lowering throughput.

## 11. Raw JDBC, ORM, or Direct SQL?

No single tool fits every operation. Choose based on query complexity, SQL control needs, domain model, and operational skill.

| Criterion | Raw JDBC | ORM / JPA | Native SQL via JDBC / ORM |
| --- | --- | --- | --- |
| SQL control | Explicit, hand-written SQL | Provider generates most SQL | Explicitly authored SQL |
| Object mapping | Manual mapping from `ResultSet` to objects | Built-in entity/relationship mapping | Requires result mapping |
| Routine CRUD | More boilerplate code | Usually concise | Depends on query |
| Complex queries / reporting | Flexible | Can be awkward to express or generate suboptimal SQL | Full control |
| Entity lifecycle management | Manual | Persistence context / dirty checking | Usually lacks full entity lifecycle |
| Performance risks | Author owns SQL quality | N+1, over-fetching, unintended flushes | Author controls, requires testing |
| Learning curve | Requires JDBC and SQL | Requires both ORM and SQL mastery | Requires SQL, driver, and mapping |

### 11.1. When raw JDBC fits well

- Small, clear queries needing tight SQL control.
- Batch imports/exports.
- Reporting or DBMS-tuned queries.
- Library components wanting minimal abstraction.
- Applications preferring explicit mapping.

### 11.2. When an ORM fits well

- Domains with rich entities and relationships.
- Workloads dominated by CRUD.
- Need for unit of work, dirty checking, and consistent mappings.
- Teams disciplined about inspecting SQL and fetch plans.
- Clear service-layer transaction boundaries.

### 11.3. Combining both

You can use an ORM for normal domain operations, native queries for reporting, and JDBC for batching or large streams. When sharing a transaction, use the framework's unified transaction manager/connection integration so all operations truly participate in the same transaction.

Never open a standalone `DriverManager` `Connection` inside a service running an ORM transaction without integration. Otherwise, JDBC SQL can commit or roll back independently of the entity manager, leaving the two halves inconsistent.

## 12. Dividing Responsibilities Between Application and DBMS

"Which logic belongs in the application and which belongs in the database?" has no single absolute answer, yet clear guiding principles apply.

| Responsibility | Application | DBMS |
| --- | --- | --- |
| Receiving requests and user responses | Primary | None |
| Business rules and workflows | Primary | Assists via constraints/transactions when appropriate |
| Input validation for friendly feedback | Primary | Re-enforces critical invariants via constraints |
| Durable storage and retrieval | Issues requests | Primary |
| Primary keys, foreign keys, `UNIQUE`, `CHECK`, `NOT NULL` | Can declare in migrations/ORM | Enforces and protects |
| Transactions and concurrency | Chooses boundaries, isolation, retries | Executes commit/rollback, locks, MVCC |
| Query optimization | Authors SQL, selects indexes per workload, reads plans | Optimizer, execution engine, statistics |
| End-user authentication | Primary | Does not replace application auth |
| Database permissions | Selects appropriate credentials/roles | Checks and enforces privileges |
| Backup, recovery, WAL/logs | Coordinates operations | Provides storage and recovery mechanisms |
| Connection pool | Configures and monitors app/proxy side | Bounds and serves connections |

### 12.1. Business rules vs. data constraints

Applications should validate early to return friendly feedback. However, whenever a rule protects data integrity, the DBMS should enforce it with constraints wherever feasible.

For instance, checking whether an email exists with `SELECT` before `INSERT` cannot guarantee uniqueness: two concurrent requests can both check and see no row. A `UNIQUE` constraint acts as the final safeguard. The application catches the duplicate error and translates it into a business response.

### 12.2. Do not turn the database into a dumping ground for all app logic

Stored procedures, triggers, and functions help for certain data-close rules, yet putting every workflow into the database makes logic hard to test, deploy, and port across vendors. Conversely, pushing all constraints into application code allows other writers to corrupt data.

Place logic based on its nature: integrity rules every client must obey belong in the DBMS; workflow orchestration, user interaction, and service integration generally belong in the application/service layer.

## 13. Securing Connections and Queries

Database connections form a critical security boundary.

### 13.1. Credential management

- Never commit real usernames/passwords to Git.
- Use a secret manager or controlled configuration mechanism.
- Use dedicated accounts per application or environment.
- Grant least privilege; avoid running applications as superuser.
- Rotate credentials and revoke unused privileges.

### 13.2. Transport encryption

When connecting over a network, configure TLS per environment policy. In PostgreSQL, `sslmode=require` enforces encryption without full server identity verification; in environments requiring server authentication, configure certificate/hostname verification such as `verify-full` and manage trusted CAs.

Never disable certificate checks just to get production connections working.

### 13.3. SQL injection and dynamic SQL

Always bind values with `PreparedStatement` or ORM parameters. When dynamic column/table names or sort directions are needed, use an allowlist:

```java
String orderBy = switch (requestedSort) {
    case "price" -> "price_vnd";
    case "name" -> "product_name";
    default -> "created_at";
};

String sql = """
    SELECT product_id, product_name, price_vnd
    FROM products
    ORDER BY
    """ + orderBy;
```

Here, the string is picked from fixed identifiers in code rather than concatenating arbitrary user input. If `ASC`/`DESC` is selectable, map that through an allowlist of the two allowed values as well.

### 13.4. Database authorization

Use a dedicated application role granted only needed privileges like `SELECT`/`INSERT`/`UPDATE` on allowed schemas or tables. Migrations can use a separate account with DDL rights, while the runtime account only holds DML privileges required at runtime. This reduces damage if application credentials leak.

## 14. Schema Migrations and Deployment Lifecycle

Database schemas evolve alongside applications: adding tables, columns, indexes, constraints, or changing column types. ORM mappings only express code expectations; they do not replace a controlled schema change process.

**Database migrations** version schema changes and let deployment pipelines apply them in order.

A migration may create tables and constraints, add columns, build indexes, backfill data to a new structure, or add constraints after data cleanup.

### 14.1. Deploying compatible changes

When multiple application versions run concurrently, schema changes should stay backward-compatible:

1. Add new structures while the old version keeps working.
2. Deploy application code able to read/write the new structure.
3. Migrate or backfill data.
4. Verify data and behavior.
5. Remove the old structure only after every old version has drained out.

This is often called the expand-and-contract pattern. Never rename or drop columns in a single deploy while older instances still query them.

### 14.2. Migrations do not mean all DDL rolls back

Transactional DDL capabilities depend on the DBMS and command type. Some operations like concurrent index creation have special transaction rules. Migrations must follow DBMS docs, estimating lock duration and workload impact.

### 14.3. Who owns migrations?

Application teams usually author migrations alongside code changes; DBA/platform teams review, grant permissions, schedule, and monitor risky changes. ORMs may auto-generate schemas in test sandboxes, but production requires controlled, auditable migration pipelines.

## 15. Testing Connectivity and Data Access

Testing must do more than verify one `SELECT` runs. Exercise the full path from configuration to DBMS and failure scenarios.

### 15.1. Testing layers

- **Unit tests:** test business logic with mocked or stubbed dependencies.
- **Integration tests:** run against a real DBMS or compatible container to verify SQL, mappings, constraints, and transactions.
- **Migration tests:** apply migrations from an empty schema or previous version.
- **Concurrency tests:** run overlapping transactions to test race conditions, unique constraints, deadlocks, and isolation.
- **Load tests:** measure throughput, latency, pool wait times, and DBMS resources.

Mocking JDBC can test certain control branches, but it cannot replace integration tests for SQL, data types, transactions, and DBMS-specific behavior.

### 15.2. Key test cases

- Successful and failed connections.
- Invalid or expired credentials.
- Query timeouts and network interruptions.
- Missing rows.
- `UNIQUE`, `FOREIGN KEY`, `CHECK`, and `NOT NULL` violations.
- Transaction rollback when a middle step fails.
- Returning connections to the pool after exceptions.
- Partial or failed batch results.
- Concurrent requests modifying the same record.
- ORM generating SQL matching expected fetch plans.

## 16. Observability Across Application and Database

When a request slows down, the bottleneck may sit in several places: pool acquisition wait, network, DBMS planning, locks, I/O, or slow application result processing. Observe both sides.

| Metric | Application / pool side | DBMS side |
| --- | --- | --- |
| Connection | active, idle, pending, timeouts, acquisition latency | session counts, connection limits |
| Query | call duration, query type, rows returned | slow queries, execution plans |
| Transaction | connection/transaction hold duration | long transactions, lock waits, deadlocks |
| Error | SQLSTATE, timeouts, connection resets | error logs, constraint violations |
| Resource | threads, heap, CPU | CPU, memory, I/O, cache, WAL |

Never log sensitive data just to simplify debugging. Use query fingerprints, masked parameters, request IDs, and trace context to correlate requests with queries.

### 16.1. Layered timeouts

A request passes through multiple limits: HTTP timeout, application timeout, pool acquisition timeout, JDBC query timeout, and DBMS statement/lock timeouts. Configure them consistently so the application can stop or cancel work promptly.

A JDBC query timeout does not always guarantee the transaction ended in the desired state. After timeout/cancellation errors, handle the transaction and return the connection cleanly; pools/drivers may evict unusable connections.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Concatenating input into SQL | SQL injection | Bind parameters; allowlist dynamic identifiers |
| Not closing `ResultSet`/`Statement`/`Connection` | Resource leaks, pool exhaustion | `try-with-resources` |
| Holding connections during external API calls | Pool occupied, other requests stall | Narrow connection hold times |
| Opening a new connection per SQL statement | Handshake and resource overhead | Use a `DataSource`/pool |
| Sharing a `Connection` across requests/threads | Transaction state shared unexpectedly | Each unit of work borrows its own connection |
| Using an ORM without inspecting generated SQL | N+1 queries, over-fetching, slow SQL | Log/measure SQL, tune fetch plans, use projections |
| Checking `UNIQUE` only in app code | Race conditions | Enforce `UNIQUE` constraints in the DBMS |
| Retrying every database error | Infinite error loops or duplicate side effects | Classify SQLSTATE, bound retries |
| Mixing raw JDBC independently of ORM transactions | Halves commit/roll back separately | Integrate under one transaction manager |
| Using over-privileged runtime credentials | Larger blast radius on leaks | Least privilege, dedicated roles |
| Manual schema edits outside migrations | Environment drift | Versioned migrations |
| Overly long transactions | Lock waits, old snapshots, pool exhaustion | Keep transactions short, never wait on users |

## 18. Practice Exercises with Answers

### Exercise 1 — Distinguishing JDBC and drivers

Is JDBC itself a PostgreSQL driver?

**Answer:** No. JDBC is Java's standard API. The PostgreSQL JDBC driver implements that API and translates calls into PostgreSQL's communication protocol.

### Exercise 2 — Choosing DataSource vs. DriverManager

A web application serves many concurrent requests and needs connection limits and reuse. Which should you consider?

**Answer:** A `DataSource` backed by a connection pool is far more appropriate than calling `DriverManager` to create physical connections repeatedly.

### Exercise 3 — Why close a Connection when using a pool?

If `close` returns a connection to the pool, do you still need to call `close`?

**Answer:** Yes. `close` signals that the unit of work is done with the connection so the pool can reuse it. Failing to close holds the connection and exhausts the pool.

### Exercise 4 — Preventing SQL injection

Write a safe way to find a customer by email.

**Answer:**

```java
String sql = "SELECT customer_id FROM customers WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    try (ResultSet rs = ps.executeQuery()) {
        // Read results.
    }
}
```

### Exercise 5 — Can placeholders replace column names?

Can you use `ORDER BY ?` to pass a column name from a user?

**Answer:** Not via normal value binding. Placeholders represent data values. Column names must come from a controlled identifier allowlist.

### Exercise 6 — Where does ResultSet start?

Immediately after `executeQuery`, is the `ResultSet` cursor on the first row?

**Answer:** Usually no. Call `next()` to advance to the first row and check whether a row exists.

### Exercise 7 — Why must a transfer transaction roll back?

If money is debited from account A but crediting account B fails, what must happen?

**Answer:** Roll back the transaction so the debit does not commit alone. Both updates belong to the same atomic unit.

### Exercise 8 — Is batching automatically atomic?

Does calling `executeBatch` guarantee all rows commit together?

**Answer:** No. Atomicity depends on transaction boundaries and driver/DBMS behavior. When all-or-nothing is required, manage transactions explicitly and roll back on failure.

### Exercise 9 — Does ORM replace foreign keys?

If `@ManyToOne` is declared on an entity, can the database foreign key be dropped?

**Answer:** No. ORM mappings describe relationships to the persistence provider; database foreign keys protect integrity across all write paths.

### Exercise 10 — Identifying N+1

A query loads 50 orders, and accessing `customer` triggers a `SELECT` per order. How many queries can execute?

**Answer:** Potentially 1 query for orders plus 50 queries for customers, totaling 51. Fetch joins, entity graphs, batch fetching, or projections can cut query counts.

### Exercise 11 — Optimistic locking

Two users load an entity at version 3. The first saves version 4. The second tries saving with version 3. What should happen?

**Answer:** The provider/DBMS must detect the version mismatch and raise an optimistic locking conflict instead of silently overwriting the earlier save.

### Exercise 12 — Uniqueness rules

An application checks email uniqueness with `SELECT` and then runs `INSERT`. Two concurrent requests do this simultaneously. Where must protection live?

**Answer:** Use a `UNIQUE` constraint/index in the DBMS. The app can pre-check for nicer UX, but the constraint resolves race conditions.

### Exercise 13 — Oversized pools

There are 8 instances, each with a max pool of 40 connections. What is the maximum configured connection count from the application?

**Answer:** 8 × 40 = 320, excluding jobs, DBAs, monitoring, and other services. Compare against DBMS limits and capacity.

### Exercise 14 — Which errors to retry?

A SQL syntax error returns SQLSTATE class `42`. Should the app retry it automatically several times?

**Answer:** No. Syntax errors do not disappear on retry. Only retry eligible transient/conflict errors with bounds, backoff, and idempotency.

### Exercise 15 — JDBC and ORM in one transaction

A service updates an order via `EntityManager`, then opens a standalone `DriverManager` `Connection` to write an audit record. Are both guaranteed to roll back together?

**Answer:** No. An independent connection uses a separate transaction. Integrate JDBC with the framework's transaction manager/connection or design a single consistent transaction boundary.

## 19. Checklist Before Shipping Database Access to Production

- [ ] JDBC driver matches Java and DBMS versions and is managed as a versioned dependency.
- [ ] `DataSource`/pool is configured and closed in the application lifecycle.
- [ ] Sum of connection limits across all instances fits within the DBMS budget.
- [ ] `Connection`, `Statement`, and `ResultSet` are closed with `try-with-resources`.
- [ ] `Connection` instances are never shared across concurrent requests.
- [ ] Input values are bound with `PreparedStatement` or ORM parameters.
- [ ] Dynamic identifiers are strictly checked via allowlists.
- [ ] Transactions have short, clear boundaries and roll back when required steps fail.
- [ ] Isolation levels fit the DBMS and business invariants.
- [ ] Retries apply only to recoverable errors, retrying the whole transaction when needed.
- [ ] ORM fetch plans are inspected to avoid N+1 queries and over-fetching.
- [ ] Database constraints protect critical integrity invariants.
- [ ] Credentials live outside source code, and runtime roles follow least privilege.
- [ ] TLS is configured and verified per environment requirements.
- [ ] Schema changes run through versioned migrations.
- [ ] Timeouts, selective logs, metrics, and traces cover connections and queries.
- [ ] Integration, concurrency, and load tests run against a DBMS matching production.

## 20. Summary

JDBC, ORMs, and the DBMS operate at different layers yet must coordinate inside one unified data access design:

1. **JDBC is the Java database connection API.** Drivers implement the API and communicate with the DBMS.
2. **DataSource and connection pools manage connection allocation.** Applications must close resources cleanly and hold connections briefly.
3. **PreparedStatement separates SQL from input values.** Parameter binding prevents SQL injection on values; dynamic identifiers require allowlists.
4. **Both JDBC transactions and ORM transactions rely on DBMS transactions.** Commit/rollback boundaries, isolation, and retries must be explicitly designed.
5. **ORMs map objects to tables and manage entity lifecycles.** They do not replace SQL, constraints, indexes, or inspecting generated queries.
6. **The DBMS protects data at the storage layer.** Constraints, transactions, concurrency control, permissions, optimization, and recovery are core responsibilities.
7. **Applications own business orchestration and access operations.** Credentials, pools, timeouts, migrations, error handling, and observability must be managed deliberately.

A well-engineered database-backed application does more than execute its first `SELECT` successfully. It manages connections, transactions, queries, and failures cleanly throughout their lifecycle while letting the DBMS enforce invariants that every client must obey. Understanding JDBC, ORMs, and database responsibilities enables building Java systems that stay maintainable, secure, and stable under growing request volume.
