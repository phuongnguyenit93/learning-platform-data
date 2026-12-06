# When Connections Are Acquired or Released by Configuration

A Hibernate `Session` **does not necessarily occupy a JDBC `Connection` the moment it is opened**. Hibernate manages a *logical connection* tied to the working session, while the actual JDBC connection can be acquired from the `DataSource` or `ConnectionProvider` when needed and released at a time determined by configuration.

To answer accurately "when is a connection acquired and when is it released?", one must examine the **connection handling mode**, transaction type (`RESOURCE_LOCAL` vs. `JTA`), pool autocommit configuration, connection provider, open JDBC resources, and whether the application supplies its own connection to `Session`.

> **Practical conclusion:** For a **resource-local** application using standard Hibernate configuration, the default mode is `DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION`: the connection is acquired when Hibernate needs it and released after the transaction completes. However, `beginTransaction()` often **already triggers Hibernate to acquire a connection** to check/disable autocommit, even before the first SQL statement. Only when configured properly to assert that the pool already disables autocommit can Hibernate delay connection acquisition until actual JDBC access is needed.

## 1. Four Things to Distinguish

| Object | Meaning | Typical Lifecycle |
| --- | --- | --- |
| `SessionFactory` | Shared factory creating `Session`s, holding configuration and services | Initialized at application startup; closed at application shutdown |
| `Session` / `EntityManager` | ORM session containing the *persistence context* and tracking entities | Opened/closed per unit of work or request/transaction |
| JDBC `Connection` | Handle used to perform JDBC operations against the database | Acquired from provider/pool and released by Hibernate per handling mode |
| Connection pool | Component managing connections for reuse | Lives longer than many sessions; allocates and reclaims connections on demand |

The concepts **logical connection**, **connection handle**, and **physical database connection** are also not identical:

- **Logical connection** is Hibernate's abstraction holding JDBC access state. It can exist without holding a specific JDBC connection yet.
- **JDBC connection handle** is the object obtained from the pool/provider. With pools, calling `close()` on the handle usually means returning usage rights to the pool.
- **Physical database connection** is the actual connection to the server. Returning a handle to the pool **does not mean closing the TCP socket or terminating the database session**; the pool may keep idle physical connections for reuse.

Therefore, stating "closing a `Session` closes the database connection" is usually inaccurate in pooled applications. `Session.close()` releases the working session and any resources it still holds; the pool decides when to truly close physical connections.

### 1.1. Lifecycle Diagram

```text
Application
   |
   | SessionFactory.openSession()
   v
[Session / persistence context] --------------------+
   |                                                |
   | When JDBC operation is needed                  | Tracks entities,
   v                                                | changes, lazy loading
[Logical JDBC connection]                           |
   |                                                |
   | acquire (depends on config)                    |
   v                                                |
[ConnectionProvider / DataSource / pool]            |
   |                                                |
   | checkout                                       |
   v                                                |
[JDBC Connection handle] ---> [Database server]     |
   |                                                |
   | release per handling mode                      |
   v                                                |
[Return handle to provider/pool]                    |
                                                    |
                  Session.close() ------------------+
```

There are two independent points: **connection acquisition timing** (*acquisition*) and **connection release timing** (*release*). Hibernate combines them into `PhysicalConnectionHandlingMode`.

## 2. Connection Handling Modes

In modern Hibernate ORM versions, the central configuration property is:

```properties
hibernate.connection.handling_mode=DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION
```

Values correspond to modes in `org.hibernate.resource.jdbc.spi.PhysicalConnectionHandlingMode`. The table below summarizes their meaning; actual behavior also depends on the provider, transaction, and active JDBC resources.

| Handling mode | When connection is acquired | When connection is released | Key Consequence |
| --- | --- | --- | --- |
| `IMMEDIATE_ACQUISITION_AND_HOLD` | Immediately when opening `Session` | When closing `Session` | An idle Session can still hold a connection |
| `DELAYED_ACQUISITION_AND_HOLD` | When JDBC truly needs a connection | When closing `Session` | Avoids early acquisition, yet after first acquisition holds across transactions |
| `DELAYED_ACQUISITION_AND_RELEASE_AFTER_STATEMENT` | When JDBC needs a connection | After each statement, if safely releasable | Suits certain JTA/container environments; depends on *aggressive release* support |
| `DELAYED_ACQUISITION_AND_RELEASE_BEFORE_TRANSACTION_COMPLETION` | When JDBC needs a connection | During processing phase prior to normal transaction completion; cleaned up on abnormal transaction end | Rarely used mode; requires thorough understanding of transaction coordinator and Hibernate version |
| `DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION` | When JDBC needs a connection | After `commit`/`rollback` or transaction completion | Typically fits resource-local; an open session may hold no connection |

> Not every Hibernate release series lists the exact same set of values in its user guide. Consult the **Javadoc and user guide for the exact version in use**, especially before choosing `BEFORE_TRANSACTION_COMPLETION`.

### 2.1. `IMMEDIATE_ACQUISITION_AND_HOLD`

```text
openSession()          → checkout connection
beginTransaction()     → use already-held connection
query / flush          → use already-held connection
commit()               → still holds connection
... other Java work ...→ still holds connection
session.close()        → release connection
```

This mode is easy to reason about, yet can hold connections unnecessarily long if a session persists across phases not using the database. In systems with many concurrent requests, holding connections through user "think time" or external API calls can quickly exhaust the pool.

### 2.2. `DELAYED_ACQUISITION_AND_HOLD`

```text
openSession()          → no checkout yet
pure Java work         → no checkout yet
first JDBC operation   → checkout connection
query / commit         → use held connection
session.close()        → release connection
```

Once acquired, the session can hold the connection across multiple transactions until closed. This is **hold after first use**; it differs from `AFTER_TRANSACTION`, which can release connections between transactions within the same session.

### 2.3. `DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION`

```text
openSession()             → not necessarily checked out
beginTransaction()        → may check out to handle autocommit
query / flush             → use connection
transaction.commit()      → complete transaction; release connection
session remains open      → does not necessarily hold connection
next transaction          → may check out again
session.close()           → clean up remaining ORM resources
```

This is the **default for resource-local transactions** in Hibernate documentation. `rollback()` is also a transaction completion and triggers connection release under this mode.

An easily missed detail: the mode name contains `DELAYED`, yet that does not guarantee the first checkout waits until the first `SELECT`/`INSERT`. Transaction preparation, metadata reading, or JDBC callbacks may also require a connection.

### 2.4. `DELAYED_ACQUISITION_AND_RELEASE_AFTER_STATEMENT`

```text
Session needs statement A → acquire → execute A → release if safe
Session needs statement B → acquire → execute B → release if safe
Session needs statement C → acquire → execute C → release if safe
```

This is *aggressive release*, commonly used in some **JTA** environments. However, "release after every statement" is a **requested policy**, not a promise that after every `execute()` the physical connection returns to an idle pool state.

Important constraints:

- The `ConnectionProvider` must support *aggressive release* and re-acquiring an appropriate connection, especially when semantics of the same transaction must be preserved.
- If the provider does **not** support it, Hibernate may fall back to **release after transaction**.
- If connection-dependent JDBC resources remain open, such as open `ResultSet`s/cursors/streams, release may be deferred until those resources close.
- In a JTA container, "Hibernate releasing the handle" may still leave the underlying connection associated with the transaction/thread at the container level. The next query may re-check out the exact same underlying connection.

### 2.5. `DELAYED_ACQUISITION_AND_RELEASE_BEFORE_TRANSACTION_COMPLETION`

This mode places the connection release point within the transaction completion cycle rather than holding until session close. It is only appropriate when developers understand the exact **flush → transaction synchronization → before-completion → after-completion** ordering of their transaction coordinator and Hibernate version. Rollbacks or abnormal completion paths still need post-transaction cleanup.

This is **not** a starting fix for pool starvation; investigate transaction durations, JDBC resource leaks, and the default mode first.

## 3. Why Can the Resource-Local Default Acquire a Connection Right at `beginTransaction()`?

Consider a Java SE application using Hibernate with JDBC transactions, without JTA:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        Book book = session.find(Book.class, 42L);
        if (book != null) {
            book.rename("Hibernate Essentials");
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Here, `Session` manages entities; the database transaction is controlled via a resource-local transaction. With the default mode:

```properties
hibernate.connection.handling_mode=DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION
```

Hibernate needs to guarantee JDBC operations inside the transaction **do not execute with autocommit enabled**. Without knowing `Connection.getAutoCommit()` state upfront, Hibernate often must acquire a connection when starting the transaction to inspect and set it to `false`.

This produces an observable timeline:

```text
T0  sessionFactory.openSession()    : Session created, Connection not yet acquired
T1  session.beginTransaction()      : checks out Connection to handle autocommit
T2  computation / business checks   : connection may already be held
T3  session.find(Book.class, 42L)   : executes SQL SELECT if database is needed
T4  tx.commit()                     : flush (if any), commit
T5  transaction completion          : released back to pool
T6  session.close()                 : ends Session (not the first release point)
```

T1–T5 is the window during which the pool considers the connection borrowed, **even if T2 executes zero SQL**. For example, a `@Transactional` method opening a transaction early and then calling an external service for several seconds can hold a connection longer than anticipated.

### 3.1. Configuring to Truly Delay Checkout Past Transaction Start

Hibernate provides the property:

```properties
hibernate.connection.provider_disables_autocommit=true
```

Its meaning is **a contract telling Hibernate that `ConnectionProvider` always returns connections already set to `autoCommit=false`**. When this guarantee holds true, Hibernate can skip early checkout just to adjust autocommit:

```text
T0  openSession()                   : no checkout
T1  beginTransaction()              : not necessarily checked out
T2  non-database logic              : still no checkout
T3  find()/flush()/JDBC callback    : checks out if JDBC is truly needed
T4  commit()                        : transaction completion
T5  release                         : returns handle to pool
```

**Mandatory condition:** the pool/provider must actually configure `autoCommit=false` on **every** connection Hibernate can receive. Setting `provider_disables_autocommit=true` while the pool still hands out connections with `autoCommit=true` can cause SQL statements to execute **outside the intended transaction**, breaking atomicity and rollback capability.

Do not confuse two properties:

| Property | Nature |
| --- | --- |
| `hibernate.connection.provider_disables_autocommit=true` | An assertion telling Hibernate to **trust** that the provider returns connections with autocommit disabled |
| `hibernate.connection.autocommit=false` | Autocommit handling setting for **certain** Hibernate-supplied connection providers; does not replace external pool configuration |
| Setting `autoCommit=false` directly on the pool | Configures the state of connections handed out by the pool itself; depends on pool support |

When using an external `DataSource`, **do not assume** `hibernate.connection.autocommit=false` is sufficient to enforce the datasource's connection state. Hibernate documentation notes that datasource-based providers follow distinct rules.

### 3.2. Example with HikariCP and Hibernate

Suppose an application uses HikariCP as its pool and has verified the pool supplies connections with autocommit disabled:

```java
HikariConfig hikari = new HikariConfig();
hikari.setJdbcUrl(System.getenv("JDBC_URL"));
hikari.setUsername(System.getenv("DB_USER"));
hikari.setPassword(System.getenv("DB_PASSWORD"));
hikari.setAutoCommit(false); // Crucial: pool must actually enforce this state

HikariDataSource dataSource = new HikariDataSource(hikari);
```

When supplying `dataSource` to Hibernate configuration, you can use:

```properties
hibernate.connection.handling_mode=DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION
hibernate.connection.provider_disables_autocommit=true
```

The snippet illustrates only **the connection pool configuration**, omitting `SessionFactory` initialization, entity mappings, and closing the datasource on shutdown. With Spring Boot, tuning pool and framework-managed transactions must be verified alongside the active `JpaTransactionManager`/JTA setup.

## 4. How Does the JTA Default Differ from Resource-Local?

**JTA (Jakarta Transactions)** can coordinate multiple resources and is typically managed by a container/transaction manager. Per Hibernate documentation, the default connection handling mode for JTA is:

```text
DELAYED_ACQUISITION_AND_RELEASE_AFTER_STATEMENT
```

In a properly managed JTA environment:

```text
JTA transaction begins
  ├─ SQL A : Hibernate checkout → execute → release handle
  ├─ other logic / calling another service
  ├─ SQL B : Hibernate checkout → execute → release handle
  └─ JTA commit / rollback
```

Benefits of this handling include reducing Hibernate's hold on handles across component transitions, such as when a transaction traverses multiple EJBs; some application servers flag holding a connection across those boundaries as a "leak" even though the transaction is still active.

However, the container/transaction manager may still **keep the connection associated with the transaction or thread**, so the next checkout returns the exact required resource. The prerequisite for `AFTER_STATEMENT` to work safely is that the connection provider preserves transaction semantics.

**Do not mechanically apply `AFTER_STATEMENT` to resource-local** solely to increase idle connection counts: a single JDBC transaction cannot arbitrarily span different physical connections if the provider does not guarantee proper semantics. With providers not supporting aggressive release, Hibernate may fall back to after-transaction.

### 4.1. Comparison Table of the Two Transaction Coordinators

| Criterion | Resource-Local | JTA |
| --- | --- | --- |
| Typical transaction control | Hibernate/JDBC connection commit/rollback or framework resource-local transaction manager | JTA transaction manager/container |
| Default handling mode per Hibernate user guide | `DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION` | `DELAYED_ACQUISITION_AND_RELEASE_AFTER_STATEMENT` |
| Acquiring connection on transaction begin | May acquire early to inspect/disable autocommit | Depends on transaction manager/provider and JDBC need |
| Releasing connection | After transaction completion | After statement when safely releasable |
| Conditions to watch | Pool autocommit, transaction duration | Aggressive release, JTA enlistment, provider/container |
| Common misunderstanding | The word `DELAYED` does not guarantee waiting until the first SQL | "Release" does not necessarily detach the physical connection from the transaction |

In Spring projects using Spring Data JPA, having `@Transactional` does not automatically mean JTA is active. A standard Spring Boot application with `JpaTransactionManager` and a normal datasource normally uses **resource-local** transactions. Inspect the **actual transaction manager**, rather than guessing from annotation names.

## 5. `Session` Lifecycle Is Not the Same as `Connection` Lifecycle

Within the same `Session`, two consecutive transactions can use two separate checkouts:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction first = session.beginTransaction();
    session.find(Book.class, 1L);
    first.commit(); // AFTER_TRANSACTION: releases Connection

    // Session remains open, persistence context still exists.
    // Cannot conclude the Connection is still held.

    Transaction second = session.beginTransaction();
    session.find(Book.class, 2L);
    second.commit(); // Releases Connection of the second transaction
}
```

This example illustrates **release points**, not a recommendation to keep a `Session` open long term. For normal business applications, keep sessions/persistence contexts scoped per unit of work. A persistence context surviving across two transactions can retain entities in memory and lead to stale data if not managed carefully.

### 5.1. Which Operations Can Force Hibernate to Acquire a Connection?

Not every command on `Session` generates SQL. Some cases:

| Operation | Always checks out a connection? | Explanation |
| --- | --- | --- |
| `sessionFactory.openSession()` in delayed mode | No | Opens the abstraction and context |
| `session.beginTransaction()` resource-local | Often yes, if autocommit must be handled | May check out before SQL |
| `session.persist(entity)` | Not always immediately on call | SQL `INSERT` may be deferred until flush; some ID generation strategies require early insert |
| `session.find(...)` | Uncertain | May return from first-level cache, second-level cache if configured, or require SELECT |
| `session.getReference(...)` | Uncertain | May create a proxy/reference before SQL is needed; accessing attributes can trigger SELECT |
| `session.flush()` | Yes when SQL execution is needed | If DML needs syncing; flush is not commit |
| `session.doWork(connection -> ...)` | Yes | Callback requires a JDBC connection |
| Reading database metadata | Yes | Some metadata/config/runtime operations may need a connection |
| `session.clear()` | Not a release point | Only clears managed entities from persistence context |
| `tx.commit()` | May flush/commit; then releases per mode | Release timing cannot be inferred solely from `flush()` |
| `session.close()` | Releases any remaining resources | Not necessarily the first time the connection was returned |

**First-level cache** and metadata can cause a snippet to never touch the database even though the method is named `find`. Therefore, when demonstrating checkout timing with a query, verify that the query actually executes SQL.

### 5.2. `flush()` Is Not Equivalent to `commit()` or `close()`

Suppose:

```java
Transaction tx = session.beginTransaction();
session.persist(new Book("Hibernate"));
session.flush();   // Sends SQL INSERT if needed
// Transaction is still active.
// With AFTER_TRANSACTION, Connection may still be held.
tx.commit();       // Completes transaction, after which Hibernate may release.
```

`flush()` tells Hibernate to synchronize persistence context changes with the database. After `flush()`, those operations can still be rolled back; it does not implicitly return the connection to the pool. `AFTER_STATEMENT` may release the handle between statements if the environment permits, yet the transaction has not ended.

## 6. Open JDBC Resources Can Delay Release

A connection cannot be safely released while certain resources using it remain open. Important scenarios:

- **Scrollable results/cursors:** results being streamed progressively from the database normally require the connection to stay alive.
- **Streaming results:** with query stream APIs, the stream must be closed to release Hibernate-held resources.
- **JDBC callbacks:** do not extract `Connection` inside `doWork()` and retain it after the callback ends; the callback must finish before Hibernate decides on release.
- **Manual PreparedStatement/ResultSet:** close with `try-with-resources` within the same working scope.

Example with Hibernate Query stream:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        try (java.util.stream.Stream<Book> books =
                 session.createQuery(
                     "select b from Book b order by b.id",
                     Book.class
                 ).getResultStream()) {

            books.forEach(book -> process(book));
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

The snippet assumes `process(book)` is an application method. **Closing the stream before ending the transaction/session** avoids holding result resources. When streaming large datasets, also manage batching/fetching, persistence context memory, and driver fetch mechanics.

### 6.1. Manual JDBC Inside a Session

```java
session.doWork(connection -> {
    // Hibernate supplies a connection appropriate for the current Session/transaction.
    try (java.sql.PreparedStatement ps = connection.prepareStatement(
             "update books set last_viewed_at = current_timestamp where id = ?")) {
        ps.setLong(1, 10L);
        ps.executeUpdate();
    }

    // DO NOT call connection.close() here.
    // Hibernate/provider decides when to release the connection.
});
```

If directly using JDBC to mutate rows mapped as managed entities, persistence context state may become out of sync with the database; consider flush/refresh/clear and operation ordering. That is a **data consistency** issue, distinct from connection checkout/release policy.

## 7. When the Application Supplies Its Own JDBC Connection

Hibernate allows opening a session with an existing `Connection`:

```java
java.sql.Connection external = dataSource.getConnection();

try {
    try (Session session = sessionFactory
            .withOptions()
            .connection(external)
            .openSession()) {

        // Use session with the application-supplied connection.
        Book book = session.find(Book.class, 10L);
    }
} finally {
    external.close(); // Application returns the connection it borrowed itself.
}
```

Here, **the application borrows the connection first**, then passes it to Hibernate. According to the Hibernate user guide, this opening approach selects **`IMMEDIATE_ACQUISITION_AND_HOLD`** semantics: the session uses the connection from creation until close. The application owns connection management outside the session, including returning it to the pool when finished. This pattern can complicate transaction management; in typical applications, prefer letting Hibernate/the framework use `DataSource`/`ConnectionProvider` directly.

> This example focuses solely on connection ownership. In real code, you must also manage transactions/rollbacks and ensure `external`'s autocommit state matches the datasource; never treat `session.close()` as a substitute for closing a handle the application borrowed itself.

## 8. Application Configuration and Consequences

### 8.1. Plain Hibernate Configuration

Example `hibernate.properties`:

```properties
# Resource-local: acquire on demand, release when transaction completes.
hibernate.connection.handling_mode=DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION

# Only enable if provider/pool definitely returns Connections with autoCommit=false.
# hibernate.connection.provider_disables_autocommit=true
```

When configuring via a `Map`, use the same property:

```java
Map<String, Object> settings = new HashMap<>();
settings.put(
    "hibernate.connection.handling_mode",
    "DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION"
);
```

The `Map` snippet is part of configuration; to take effect it must be passed into the Hibernate bootstrap process. If there is no specific reason to alter behavior, keeping the **transaction coordinator's default** is usually simpler and safer.

### 8.2. Configuration via Spring Boot

Example `application.properties` when there is a valid reason to pick a handling mode:

```properties
spring.jpa.properties.hibernate.connection.handling_mode=DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION
```

To let Hibernate defer checkout past `beginTransaction()` when using Spring Boot-managed **HikariCP**, one conditional configuration pairing is:

```properties
# Only apply after verifying HikariCP actually supplies autoCommit=false connections.
spring.datasource.hikari.auto-commit=false
spring.jpa.properties.hibernate.connection.provider_disables_autocommit=true
```

Do not enable the second property unless certain that every connection Hibernate receives already has `autoCommit=false`. In applications using JTA, container-managed datasources, or routing/multi-tenancy datasources, evaluate lifecycles and connection ownership separately. These property names **do not assert** that every Boot version and every transaction manager exhibit identical timing.

### 8.3. Setting Handling Mode via `SessionBuilder`

Some Hibernate versions support setting the mode at session level via API, for example:

```java
Session session = sessionFactory.withOptions()
    .connectionHandling(
        org.hibernate.ConnectionAcquisitionMode.AS_NEEDED,
        org.hibernate.ConnectionReleaseMode.AFTER_TRANSACTION
    )
    .openSession();
```

This API may depend on the Hibernate version; consult the Javadoc of your target version. A validity rule is that **`IMMEDIATELY` acquisition only pairs with `ON_CLOSE` release**. If choosing release after statement, the provider must still support aggressive release.

## 9. Observing Checkout/Release Properly

Enabling SQL logs alone is insufficient. Logs like:

```text
Hibernate:
  select b1_0.id, b1_0.title from books b1_0 where b1_0.id=?
```

only prove a statement was issued; they **do not show** how long before that Hibernate checked out the connection or when it returned the connection.

Useful observation tools:

| Observation Source | What It Shows | Notes |
| --- | --- | --- |
| Pool metrics (`active`, `idle`, `pending`) | Counts of borrowed, idle, and waiting connections over time | Reflects pool state, not synonymous with transaction count or SQL count |
| HikariCP DEBUG/TRACE or pool-specific logging | Pool events related to borrow/return and configuration | Varies by version, logging level, and pool type |
| `ConnectionProvider`/DataSource proxy | Exact calls to `getConnection()` and `close()` on handles | Use safe wrappers; do not log passwords or sensitive JDBC URLs |
| Hibernate JDBC/connection logs | Internal Hibernate connection events | Logger names and messages vary across versions |
| Database/server metrics | Real open sessions/connections, running transactions | Pools may hold many idle physical connections |
| Transaction tracing | Start, end, transaction hold durations | Combine with pool metrics to pinpoint early checkouts |

### 9.1. Theoretical Experiment for Comparison

With a pooled `DataSource`, a mapped entity, and a ready database, three scenarios can be compared:

**A. Resource-local default, pool autocommit not asserted disabled**

```text
openSession()
beginTransaction()    ← expected to possibly show active connection increasing
wait / execute Java logic
find()                ← SELECT
commit()              ← active connection drops after transaction completion
closeSession()
```

**B. Resource-local, pool autoCommit=false and provider flag=true**

```text
openSession()
beginTransaction()    ← does not necessarily borrow a connection
pure Java logic
find()                ← borrows connection if SELECT actually runs
commit()              ← releases after transaction completion
closeSession()
```

**C. Immediate-and-hold**

```text
openSession()         ← borrows connection immediately
pure Java logic
beginTransaction()
find()
commit()
closeSession()        ← releases connection
```

These are **expectations to compare against metrics/logs**, not executed benchmark results. Metadata, ID generation, automatic SQL, and transaction infrastructure can shift actual checkout points relative to a minimal timeline.

### 9.2. A Measurement Action That Skews Results

To "check whether a connection is acquired," people sometimes call:

```java
session.doReturningWork(java.sql.Connection::getAutoCommit);
```

However, this call **itself forces Hibernate to supply a JDBC connection**. Inserting it before a query to measure delayed acquisition distorts the result via the measurement itself. Observe at the **pool/provider** level, or log checkout/return events there, instead of pulling a connection in code just to inspect.

## 10. Impact on Pool, Performance, and Stability

### 10.1. Waiting Inside a Transaction Still Consumes a Connection

Suppose 30 concurrent requests all perform:

1. `beginTransaction()`.
2. Wait 3 seconds for an external API.
3. Execute one `SELECT`.
4. `commit()`.

With the resource-local default and checkout at step 1, requests may hold 30 connections for most of the wait. If the pool only has 10 connections, subsequent requests may wait and fail with `connectionTimeout`.

Delaying checkout can help **reduce connection hold time** in this scenario, yet does not replace sound transaction design: it is better to perform external calls **before or after the database transaction** when business logic allows, keeping transactions as short as possible.

### 10.2. `AFTER_STATEMENT` Is Not Automatically Better

Releasing handles after every statement can increase interaction frequency with the pool/provider and is only safe when the provider preserves transaction semantics. In a JTA container pinning connections to transactions, release/re-acquire may still reuse the same physical connection. Thus, do not assume this mode "always lowers active connections" or "always increases throughput."

### 10.3. `HOLD` Easily Causes Pool Starvation

If sessions live long, including across non-database processing steps, `IMMEDIATE_ACQUISITION_AND_HOLD` or `DELAYED_ACQUISITION_AND_HOLD` can prolong connection occupation. Bound session scope, close sessions reliably, avoid *session-per-application*, and never share `Session` across threads.

### 10.4. Locking Queries Require Holding Transactions Longer

SQL such as `SELECT ... FOR UPDATE` or multi-change transactions must retain the same transaction until commit/rollback. Returning a handle to the pool does not mean the DB transaction ended or locks were released; locks depend on transaction completion. **Do not change connection handling mode to fix lock contention**; examine transaction duration, SQL queries, indexes, isolation, and locking strategy.

## 11. Misconceptions and Explanations

### "`openSession()` always calls `DataSource.getConnection()`"

No. In delayed modes, a `Session` can be created before acquiring a JDBC connection. However, building `SessionFactory`, initializing the pool, or reading database metadata during bootstrapping can open connections **outside any session's lifecycle**. Do not attribute every connection observed at startup to `openSession()`.

### "`beginTransaction()` executes no SQL, so it borrows no connection"

False in many resource-local setups. Hibernate may need to obtain a connection to ensure autocommit is disabled. Further deferral requires **a guarantee from the pool/provider** and matching configuration.

### "`releaseAfterTransaction` means `closeSession()`"

No. With `AFTER_TRANSACTION`, the connection can be returned right after `commit()` or `rollback()` while the session stays open. `Session.close()` must still be called to release session resources and state.

### "`AFTER_STATEMENT` always returns the connection after every `SELECT`"

Not completely. Open cursors/streams/`ResultSet`s, provider aggressive-release capability, and the transaction manager can prevent or delay release. Unsupported providers can revert to after-transaction strategies.

### "Calling `close()` on a Connection destroys the physical database connection"

Not necessarily. With a pool, `Connection.close()` normally means **returning to the pool**. The physical connection can remain alive for the next request; closing the underlying socket is the pool's decision upon idle timeout, max lifetime, shutdown, or errors.

### "After `flush()`, the connection has been returned"

False. `flush()` sends SQL without completing the transaction. Connection release depends on the handling mode and open transaction/resource state.

### "Switching to `provider_disables_autocommit=true` always boosts performance"

No. This is **declaring a fact about the provider**, not a standalone optimization switch. Misconfiguring it causes transaction and data integrity bugs far worse than latency or pool exhaustion.

## 12. Real-World Scenarios and Configuration Choices

| Scenario | Reasonable Approach | What to Verify |
| --- | --- | --- |
| Typical resource-local CRUD service | Keep default `DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION` | Whether `begin` borrows a connection, transaction duration |
| Resource-local, heavy Java work before SQL | Consider pool `autocommit=false` + `provider_disables_autocommit=true` | Pool truly guarantees `autocommit=false`; no secondary provider returns a different state |
| JTA container with aggressive-release provider | Follow JTA default, typically `AFTER_STATEMENT` | JTA enlistment, open resources, connection re-acquisition support |
| Long sessions due to specialized tool/framework | Avoid HOLD modes unless needed | Session scope, active connection count, cleanup |
| Application supplies connections to Hibernate | Manage connections in app; immediate/hold semantics | Who borrows, who commits/rolls back, and who closes connections |
| Pool exhaustion under high traffic | Measure active/pending counts and transaction duration before changing modes | Real leaks, slow SQL, external calls inside transactions, open streams/cursors |

There is no single mode "best for every system." Constraints are dictated by the transaction coordinator, provider, and framework; an optimization on a test machine may also be unsuitable for JTA environments or production databases.

## 13. Self-Explanation Exercises on Lifecycle

**Scenario 1**

An application uses the resource-local default, and `Session` remains open after `commit()` succeeds. When is the connection returned?

**Explanation:** Under the default `DELAYED_ACQUISITION_AND_RELEASE_AFTER_TRANSACTION` mode, Hibernate releases the connection upon **transaction completion**; the session remaining open does not mean the connection stays held. `Session` still needs to be closed to clean up ORM resources.

**Scenario 2**

A project uses HikariCP with `autoCommit=true` while configuring:

```properties
hibernate.connection.provider_disables_autocommit=true
```

What outcome is concerning?

**Explanation:** Hibernate is falsely told that every received connection already has autocommit disabled. SQL may execute with auto-commit immediately upon dispatch, resulting in data failing to roll back as the transaction expects. Fix the configuration to be consistent and verify deployment environments as well.

**Scenario 3**

A query returns a stream that the application iterates over for 2 minutes. Hibernate is configured for release-after-statement. Can we assert the connection returned to the pool after `executeQuery()`?

**Explanation:** No. An open stream/cursor can hold JDBC resources and delay release. Close the stream/cursor and check whether the provider supports aggressive release.

**Scenario 4**

A JTA container logs many "releases" in Hibernate logs, yet database metrics show no drop in connection counts. Is there a contradiction?

**Explanation:** No. Hibernate may release logical handles while the transaction manager/pool retains physical connections for reuse or JTA semantics. Distinguish pool borrowed/idle metrics from physical connections on the database server.

**Scenario 5**

Delayed acquisition is configured, yet right upon starting the application, 5 connections appear on the database. Is Hibernate violating the configuration?

**Explanation:** Not necessarily. The pool may pre-populate minimum idle connections; bootstrapping/metadata/schema validation may also need JDBC. Delayed acquisition governs when a session acquires connections for its work, not forbidding all application-level connections.

## 14. Reference Sources and Checking the Exact Version

Modes may vary in documented behavior or API capabilities across Hibernate series. When a project uses a specific version, prioritize its corresponding documentation:

- [Hibernate ORM User Guide 7.2 — Connection handling](https://docs.hibernate.org/orm/7.2/userguide/html_single/#database-connection-handling): acquisition/release modes, resource-local vs. JTA, application-supplied connections.
- [Hibernate ORM User Guide 6.4 — Connection handling](https://docs.hibernate.org/orm/6.4/userguide/html_single/#database-connection-handling): same model for Hibernate 6.x systems.
- [Hibernate ORM User Guide 8.0 — Database access](https://docs.hibernate.org/orm/8.0/userguide/html_single/): describes connection acquisition/release, ownership, and notes on open JDBC resources.
- [Hibernate Javadoc — `PhysicalConnectionHandlingMode`](https://docs.hibernate.org/orm/7.0/javadocs/org/hibernate/resource/jdbc/spi/PhysicalConnectionHandlingMode.html): enum semantics and valid acquisition/release combinations.
- [Hibernate Javadoc — `ConnectionProvider`](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/engine/jdbc/connections/spi/ConnectionProvider.html): conditions for supporting `supportsAggressiveRelease()`.
- [Hibernate Javadoc — JDBC settings](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/JdbcSettings.html): meaning and risks of `hibernate.connection.provider_disables_autocommit`.
- [Hibernate Javadoc — `SessionBuilder`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/SessionBuilder.html): application-supplied connections and session-level handling mode configuration.

## Conclusion

To know when a connection is acquired and released, determine **who owns the connection, which transaction coordinator is active, which handling mode is in effect, whether the provider supports aggressive release, and what the pool's actual autocommit setting is**. Under the resource-local default, release typically occurs at transaction completion; acquisition may occur at `beginTransaction()` due to autocommit. Under the JTA default, Hibernate may release handles after each statement while the container still manages the transaction-associated connection. Observing the pool/provider and transactions together accurately reflects connection lifecycles, rather than inferring from `Session` open/close calls or SQL logs alone.
