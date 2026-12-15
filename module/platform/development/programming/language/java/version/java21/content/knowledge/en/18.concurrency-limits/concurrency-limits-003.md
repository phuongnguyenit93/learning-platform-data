# Database Connection Pools with Virtual Threads

Virtual threads enable Java 21 applications to handle many I/O-waiting requests without creating a platform thread per request. However, databases still have limits on how many connections and queries they can process efficiently at once. Therefore, when adopting virtual threads, connection pools remain essential and become the throttling boundary for how many tasks can access the database concurrently.

Do not scale connection pool size with the number of virtual threads. Size the pool based on database capacity, the connection budget allocated to the application, and the workload's connection hold time. Virtual threads that cannot yet obtain a connection can wait, while the pool protects the database from opening too many sessions simultaneously.

## 1. Why is a connection pool still necessary?

A JDBC connection represents a working session with the database. Creating a physical connection typically involves network setup, authentication, session state initialization, and resource allocation on both the application and database sides. Creating a fresh connection for every SQL statement is expensive and increases load on the database.

A connection pool maintains a group of physical connections for reuse:

- When a request needs database access, it borrows a connection from the pool.
- When finished, it closes the logical connection to return the physical connection to the pool.
- Another request can then reuse that connection.
- When all connections are in use, subsequent requests wait or time out according to pool configuration.

Virtual threads change the cost of waiting, not the number of connections the database can serve. A request waiting for a connection is still a live virtual thread; it has not executed a query yet and does not occupy a database connection.

## 2. The pool is a database limit, not a thread limit

Suppose an application has 20,000 requests running on virtual threads and a connection pool with a maximum of 30 connections:

~~~text
             20,000 virtual threads
                       |
                       v
             DataSource.getConnection()
                       |
             +---------+---------+
             |                   |
             v                   v
       Connection available   Pool at max (30)
             |                   |
             v                   v
       At most 30 tasks      Wait for connection
       using DB              or time out
             |                   |
             v                   |
       Query / transaction       |
             |                   |
             v                   |
       close connection ---------+
             |
             v
       Connection returns to pool
~~~

In this model:

- The virtual thread count reflects how many tasks are being managed.
- The carrier thread count reflects how many virtual threads can run Java code at a single moment.
- The number of connections leased by the pool reflects how many tasks can interact with the database through that pool simultaneously.

These three numbers serve three different purposes. You do not need a dedicated platform thread per connection, nor do you need to create a virtual thread pool just to limit query count.

Oracle's virtual threads documentation explicitly states that a connection pool acts as a semaphore itself: if a pool has 10 connections, the 11th caller must wait for a connection. There is no need to add another Semaphore to enforce that exact same database limit.

## 3. Using DataSource and a connection pool

Applications should depend on javax.sql.DataSource to obtain JDBC connections. A DataSource can be a pool implementation such as HikariCP or a pool managed by an application server/framework.

Example HikariCP configuration:

~~~java
HikariConfig config = new HikariConfig();

config.setJdbcUrl(System.getenv("DB_JDBC_URL"));
config.setUsername(System.getenv("DB_USERNAME"));
config.setPassword(System.getenv("DB_PASSWORD"));

config.setMaximumPoolSize(20);
config.setConnectionTimeout(1_500);

HikariDataSource dataSource = new HikariDataSource(config);
~~~

Key properties:

| HikariCP Property | Meaning |
|---|---|
| **maximumPoolSize** | Maximum number of connections in the pool, including both idle and leased connections |
| **connectionTimeout** | Maximum time a caller waits for a connection before the pool throws an error |
| **minimumIdle** | Minimum number of idle connections the pool tries to maintain |
| **maxLifetime** | Maximum lifetime of a connection before the pool retires it according to policy |
| **leakDetectionThreshold** | Threshold at which the pool logs when a connection is held too long, helping detect missing closes |

The example values of 20 connections and 1,500 ms only illustrate configuration. Production values must be based on database limits, application instance count, SLAs, and load test results. Do not copy these numbers verbatim for every system.

Initialize the pool with the application lifecycle and close it when the application shuts down. Do not create a new pool per request or per virtual thread; each pool can open additional physical connections and exceed the database budget.

## 4. Acquiring and returning connections in virtual threads

Virtual threads can call synchronous JDBC APIs just like platform threads. Use try-with-resources to ensure connections, statements, and result sets are closed whether queries succeed or throw exceptions.

~~~java
static Optional<User> findUser(
        DataSource dataSource,
        long userId) throws SQLException {

    String sql = """
        select id, name
        from users
        where id = ?
        """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(sql)) {

        statement.setQueryTimeout(2);
        statement.setLong(1, userId);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return Optional.empty();
            }

            return Optional.of(new User(
                result.getLong("id"),
                result.getString("name")
            ));
        }
    }
}
~~~

When using a connection pool, connection.close() normally returns the logical connection to the pool rather than immediately closing the physical session. This behavior is provided by the pool implementation.

Do not store connections in static fields, share a single connection across multiple virtual threads, or store a connection in an object shared across requests. Each unit of work should own a connection only for the duration needed and then return it to the pool.

## 5. Keep transactions short and release connections early

A connection is typically held for the entire duration of a transaction. If a transaction drags on, that connection cannot be borrowed by another request, and it may also hold locks or snapshots inside the database.

For example, if a request needs to query the database and then call an HTTP service, complete and close the database work before waiting on the external service:

~~~java
User user;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "select id, name from users where id = ?")) {

    statement.setLong(1, userId);

    try (ResultSet result = statement.executeQuery()) {
        if (!result.next()) {
            throw new NoSuchElementException("User not found");
        }

        user = new User(
            result.getLong("id"),
            result.getString("name")
        );
    }
}

// Connection has been returned to the pool.
// Safe to wait on HTTP service without holding a database connection.
ExternalProfile profile = httpClient.fetchProfile(user.id());
~~~

If business logic requires a transaction spanning multiple SQL statements, use the same connection for that transaction, commit or roll back properly, and then close the connection. Do not split a single logical transaction across multiple independent connections if atomic consistency is required.

Avoid doing the following while holding a connection or transaction if unnecessary:

- Calling an external HTTP service or RPC.
- Waiting for user input or confirmation.
- Waiting on a semaphore unrelated to the database.
- Performing long CPU computations or large file processing.
- Offloading work to another task and waiting for its result while still holding the connection.

Virtual threads let a request wait without necessarily holding a carrier, but a borrowed connection still occupies a pool slot for that entire duration.

## 6. Sizing the pool according to database capacity

The number of virtual threads can be much larger than the number of connections. Pool size must come from the database connection budget and actual processing capability.

A practical sizing process:

1. Determine the connection limit of the database or the proxy/pooler sitting in front of it.
2. Subtract capacity reserved for administration, migrations, monitoring, batch jobs, and other applications.
3. Divide the remaining budget by the maximum number of application replicas.
4. Account for how many DataSources/pools each replica creates; the sum of those pools is the maximum connections one replica can open.
5. Load test with queries, transactions, data, and load levels close to production.
6. Increase or decrease pool size incrementally while monitoring throughput, latency, and database load to find the effective sweet spot.

Example: a service's budget is 120 connections and the system can scale up to 4 replicas. If each replica has one pool, the initial limit can be allocated up to 30 connections per replica. Subtract further if each replica has multiple pools or if separate workers share the same database.

Do not take virtual thread count, concurrent request count, or application server CPU count directly as the value for maximumPoolSize.

### Using connection hold time for initial estimation

Little's Law can help estimate the average number of busy connections:

**Average busy connections ≈ DB Throughput × Average connection hold time**

For example, an application executes an average of 300 database units of work per second and each unit holds a connection for 40 ms:

~~~text
300 × 0.040 = 12
~~~

About 12 average busy connections is an initial reference point. It is not a finalized production pool size: bursts, latency distribution, long transactions, lock-contending queries, and database capacity all affect the outcome. Use load testing and metrics to validate.

HikariCP's sizing guidance also recommends starting with a small pool, measuring on real workloads, and avoiding the assumption that more connections always increase throughput. Once the database is saturated on CPU, I/O, or lock contention, adding connections can make latency worse.

## 7. Allocating connections across multiple replicas

Pool limits usually apply per process. When running multiple replicas, total connections can far exceed the maximumPoolSize configured on a single replica.

Example:

| Component | Count |
|---|---:|
| Maximum replicas | 5 |
| maximumPoolSize per replica | 24 |
| Total connections application can open | 120 |
| Database budget allocated to service | 100 |

The configuration above can exceed the budget by 20 connections when all replicas hit peak. Adjust pool size or replica budget so total connections stay within bounds.

With autoscaling, calculate using the maximum number of replicas that can run concurrently, not just the average replica count. Also account for separate pools for read/write datasources, tenants, batch workers, or other services sharing the database.

If using a database proxy or external pooler, understand how the proxy manages physical sessions and transactions. Do not assume the proxy can multiplex all application connections onto a smaller set of sessions across every workload type.

## 8. Timeouts: distinguishing waiting for a connection from waiting for a query

There are several different kinds of timeouts. Setting a query timeout does not replace the timeout for acquiring a connection from the pool.

| Timeout | Scope | API / configuration location |
|---|---|---|
| Waiting for connection | Caller waiting for pool to grant a connection | Pool-specific setting, e.g., HikariCP connectionTimeout |
| Establishing physical connection | Creating a new connection to the database | Driver or DataSource login timeout |
| SQL execution | Time a statement is allowed to run | Statement.setQueryTimeout(seconds) |
| Connection network response | Time a JDBC connection waits for database reply to a network request | Connection.setNetworkTimeout(executor, milliseconds) if driver supports it |
| Transaction | Total time a transaction is allowed to exist | Database or transaction manager/framework |
| Entire request | Overall request processing time budget | Server or application layer |

Example setting query timeout:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(sql)) {

    statement.setQueryTimeout(3);

    try (ResultSet result = statement.executeQuery()) {
        // Read results.
    }
}
~~~

setQueryTimeout is measured in seconds. On timeout, the JDBC driver throws SQLTimeoutException if the query exceeds the enforced limit. Statement cancellation details and effects on the connection must be verified against the specific driver/database.

Connection.setNetworkTimeout has a different scope from query timeout. The JDBC API warns that if a network timeout expires, the driver may mark the connection closed and associated statements/result sets become unusable. This method may also be unsupported by the driver. Do not use it as a regular query timeout without reading driver documentation.

Connection acquisition timeout should align with the overall request deadline. If a request only has 300 ms remaining, it should not wait on the pool for 30 seconds. When a pool times out frequently, investigate saturation or slow queries instead of simply raising the timeout.

## 9. When the pool runs out of connections

When all connections are in use, virtual threads continuing to call getConnection() will wait. If a connection is returned before the acquisition timeout expires, a caller can proceed. Otherwise, the pool raises an error for the application to handle.

Distinguish among:

- **Pool saturation:** active connection count hits the limit and callers must wait.
- **Connection leak:** code fails to close connections or holds them longer than expected.
- **Slow query/transaction:** connections are held too long due to SQL, locks, or transactions.
- **Database saturation:** the database cannot process additional work effectively even if the application could open more connections.
- **Request overload:** the system receives more requests than it can process, causing waiting virtual threads to grow continuously.

Increasing maximumPoolSize only helps if the database still has spare processing capacity. If the database is already saturated, enlarging the pool usually increases contending queries and can slow down every request.

Pool timeouts should be treated as an overload signal or temporary infrastructure failure. Depending on the API contract, the application can return a transient error such as HTTP 503, record metrics, and apply bounded client-side retries. Do not retry immediately in a tight loop, as that adds further load to the pool and database.

## 10. Do you need an extra Semaphore in front of a connection pool?

Usually no, if the semaphore has the exact same goal of limiting database access as the pool.

Unnecessary example:

~~~java
private static final Semaphore DB_LIMIT = new Semaphore(20);

static User loadUser(DataSource dataSource, long id)
        throws Exception {

    DB_LIMIT.acquire();
    try (Connection connection = dataSource.getConnection()) {
        return queryUser(connection, id);
    } finally {
        DB_LIMIT.release();
    }
}
~~~

If the pool already has maximumPoolSize = 20, the semaphore above creates a second queue for the exact same limit without increasing available database connections. Having two mechanisms makes the connection acquisition path harder to observe; if the two limits fall out of sync, the semaphore can even reduce concurrency below what the pool allows.

A semaphore is still useful if it protects a different resource or a specific slice of the workload, for example:

- Limiting heavy reporting queries so they do not starve transactional queries.
- Limiting requests calling an external service.
- Protecting a shared resource not managed by a connection pool.

If you need to isolate database workloads, define clear connection budgets for each pool and for the total database budget. Do not inadvertently create multiple independent pools whose combined maximumPoolSize exceeds the limit.

## 11. Backpressure at the request layer

The pool limits connections actively in use, but by itself does not necessarily bound the number of virtual threads waiting for a connection. If the server accepts unbounded requests, waiting requests can keep growing and retain request bodies, contexts, trace spans, and many other objects on the heap.

Therefore, two layers of throttling are needed:

1. **Database pool:** limits how many connections and queries can be active simultaneously.
2. **Admission control/backpressure:** limits how many requests are accepted or allowed deep into the processing pipeline when the system is overloaded.

Depending on the server/framework, you can use active-request limits, bounded queues, rate limiters, early rejection, or overload responses. Do not use a fixed platform-thread pool solely to limit database access; the connection pool already serves to limit connections.

If there is a semaphore for another resource, place it at that resource's exact boundary and always release the permit in finally.

## 12. Monitoring the pool and database

To know whether the pool is sized appropriately, observe both the application and the database.

| Metric | Question to answer |
|---|---|
| Active connections | How many connections are borrowed? Does it frequently hit maximum? |
| Idle connections | Does the pool still have ready connections? |
| Pending/waiting callers | How many requests are waiting for a connection? |
| Acquisition time | How long does a caller take to obtain a connection? |
| Connection usage duration | How long is a connection held? |
| Acquisition timeout count | How many requests failed to get a connection in time? |
| Query/transaction latency | Which SQL or transaction holds connections for too long? |
| DB CPU, I/O, locks, active sessions | Does the database still have headroom for more work? |

With HikariCP, metrics can be exported via a metrics registry or observed via JMX when configured properly. Leak detection helps catch connections held too long, but does not replace closing resources properly.

Some symptoms and investigation directions:

- Active stays at maximum while pending grows: check acquisition time, query latency, and database capacity.
- Active is low yet acquisition timeouts occur: inspect physical connectivity, pool lifecycle, network, and multi-pool setup.
- High connection usage duration: inspect long transactions, code waiting on HTTP while holding a connection, large ResultSets, or heavy processing inside transactions.
- Database CPU/locks spike when pool grows: reduce concurrency or optimize queries/indexes instead of increasing connections further.
- Live virtual thread count surges while pending connections are high: add admission control and check which requests retain data while waiting.

## 13. Notes on JDBC drivers and virtual threads on Java 21

Virtual threads are designed to wait on blocking I/O without holding a carrier in many cases. However, do not assume every JDBC driver behaves identically.

On Java 21–23, a virtual thread can get pinned to its carrier if blocking occurs inside a synchronized block or a native method. If a JDBC driver uses such constructs on its blocking path, throughput can be affected. This depends on the driver, driver version, SQL operation, and runtime; it does not mean every JDBC query pins virtual threads.

When testing a driver:

- Use the exact JDBC driver version planned for deployment.
- Measure connection acquisition time, query time, and connection hold time.
- Monitor the JFR event jdk.VirtualThreadPinned on Java 21.
- Inspect thread dumps when the pool saturates or queries hang.
- Upgrade the driver if virtual-thread-related fixes are available and retest before deploying.

Starting in Java 24, JEP 491 eliminates monitor-related pinning when blocking inside synchronized. However, native methods and foreign functions can still pin virtual threads. If the application runs on a JDK newer than Java 21, apply guidance matching the actual runtime.

## 14. Connection pool design checklist with virtual threads

- [ ] Use a single connection pool scoped to the application or service lifecycle.
- [ ] Do not create a new connection pool per request or per virtual thread.
- [ ] Do not create a virtual thread pool solely to limit database queries.
- [ ] Set maximumPoolSize based on database budget and maximum replica count.
- [ ] Use an acquisition timeout aligned with the request deadline.
- [ ] Use try-with-resources to return connections, statements, and result sets promptly.
- [ ] Keep transactions short; do not wait on HTTP, file I/O, or users while holding a connection.
- [ ] Set query timeouts and network timeouts according to JDBC driver support.
- [ ] Do not add a Semaphore duplicating the limit already enforced by the connection pool.
- [ ] Use admission control/backpressure to cap live requests when the pool saturates.
- [ ] Monitor active, idle, pending, acquisition time, usage duration, and timeouts.
- [ ] Load test against production-like database and JDBC driver before changing pool size.

## Official references

- [Oracle Java 21 — Virtual Threads: Use Semaphores to Limit Concurrency](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Java SE 21 API — DataSource](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html)
- [Java SE 21 API — Connection](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html)
- [Java SE 21 API — Statement.setQueryTimeout](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Statement.html#setQueryTimeout(int))
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP/wiki/Configuration)
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
