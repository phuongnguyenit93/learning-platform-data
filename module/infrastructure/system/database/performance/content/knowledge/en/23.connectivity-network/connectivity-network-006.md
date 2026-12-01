# Network Latency, Round Trips, and Distance Between Application and Database

A query may have a very low execution time inside the database yet the API still responds slowly. The cause often lies in the path between the application and the DBMS: every command sent must traverse the network, connection setup carries overhead, results may have to travel in multiple packets, or the application performs too many sequential request-response exchanges. When the application and the database sit in distant geographic regions, the latency of each round trip can dominate total response time.

In the **Connectivity and Network** chapter, this lesson analyzes network latency, round trips, and distance between the application and the database. Its content aligns with the goal of the **DATABASE_PERFORMANCE** module: training database performance optimization methods based on load measurement, execution plans, statistics, and data access mechanisms. We will separate SQL execution time from connection and data transfer time, identify redundant round trips, reduce chatty query patterns, configure connection pools and batching appropriately, and benchmark on a production-like topology.

Connectivity optimization is not just about adding bandwidth. For many OLTP APIs, a query returning only a few rows can be dominated by per-exchange latency. Reducing how often the application must wait on the DBMS usually yields clearer gains than transmitting a small amount of data slightly faster.

## Learning objectives

After this lesson, you can:

- Explain latency, round-trip time (RTT), throughput, and bandwidth along the application-to-database path.
- Distinguish connection setup time, DBMS wait time, result transfer time, and application processing time.
- Estimate the impact of multiple sequential exchanges on overall latency.
- Identify chatty queries, N+1 queries, and transactions with excessive round trips.
- Reduce round trips via JOINs, set-based queries, batching, fetch sizes, and connection reuse when appropriate.
- Evaluate the overhead of TLS handshakes, DNS, TCP setup, connection pooling, and proxies.
- Understand the impact of geographic distance, cross-zone/cross-region hops, and network paths.
- Measure bytes, packets, RTT, retransmissions, connection waits, and DB execution time.
- Design timeouts, retries, and idempotency to handle network errors without generating duplicate load.
- Benchmark under identical topology, concurrency, payload, and cache state to verify improvements.

## 1. Network concepts to distinguish

### 1.1. Latency and round-trip time

Latency is the delay as data traverses a component or link. In request-response communication, round-trip time (RTT) is the time for a signal to travel from sender to receiver and for the response to return to the sender.

For an application sending SQL to a DBMS, a single exchange may include:
1. The application sends the request over a socket.
2. The OS and network forward data to the DBMS host.
3. The DBMS receives and processes the request.
4. The DBMS sends the response.
5. The application receives and decodes the response.

RTT measures network round-trip time under a specific probe; completing a SQL request also includes DBMS and driver processing. Therefore, do not equate query latency with network RTT.

### 1.2. Bandwidth and throughput

Bandwidth is the maximum transmission capacity of a link under given conditions. Throughput is the actual amount of data transmitted per unit of time.

A high-bandwidth link can still have high latency. For example, an inter-region link may transfer gigabytes per second once pipelined, yet every small request still pays a substantial RTT wait.

This produces two bottleneck profiles:
- **Latency-bound:** duration is dominated by the number of exchanges and wait time per exchange.
- **Bandwidth-bound:** duration is dominated by the volume of data transferred relative to link throughput.

OLTP APIs are typically latency-bound because each query returns little data. Reports returning millions of rows can be bandwidth-bound.

### 1.3. Packets, frames, and payload

Applications transmit DBMS protocol messages over TCP/IP. Data is split into segments/packets and frames across network layers. A small SQL statement does not necessarily correspond to a single packet; drivers, TLS, TCP segmentation, buffering, and the network stack can coalesce or split data.

Payload is the useful application data. On the wire, headers for TCP/IP, TLS records, Ethernet, or tunnels are also present. Thus, bytes on the wire can exceed raw SQL/result payloads.

When measuring the network, distinguish:
- Application bytes sent/received.
- Interface bytes.
- Packet/segment counts.
- Protocol-level request-response exchanges.
- Actual sequential round trips that had to be waited on.

You cannot deduce round-trip counts from packet counts alone.

### 1.4. Latency accumulates across sequential exchanges

Suppose an API request requires 40 independent DB queries, each taking about 2 ms round-trip with minimal DBMS work. Executed sequentially, the repeated exchange overhead can approach 40 × 2 ms = 80 ms, before counting SQL execution, serialization, and application logic.

If the same work can be expressed as one set-based query or an appropriate batch, the number of exchanges drops dramatically. That is why cutting round trips often matters more than shaving microseconds off a single SQL operator.

The multiplication above is only an estimation model. In practice, pipelining, parallel requests, connection scheduling, protocol buffering, and DBMS processing can differ. Measure actual times instead of treating RTT as exact query time.

## 2. Components that create application-to-database latency

From the application's viewpoint, a DB request's duration can include:

~~~text
API request
   |
   +--> borrow connection from pool
   |
   +--> DNS / TCP / TLS setup (if creating a new connection)
   |
   +--> send SQL and parameters
   |
   +--> network transit + DB queueing
   |
   +--> DB execution / lock wait / I/O wait
   |
   +--> transfer result set over network
   |
   +--> driver decode / mapping
   |
   +--> application processing
   |
   +--> return connection to pool
~~~

Not every request pays DNS/TCP/TLS setup. With a connection pool, connections are usually pre-established and reused. The diagram helps classify components to measure.

### 2.1. Connection acquisition

The application may wait to borrow a connection from the pool if all connections are busy. This is wait time in the application/pool, not DB execution time.

If the pool is too small, requests queue even while the DBMS has spare capacity. If the pool is too large, many sessions can trigger memory, worker, lock, and I/O contention on the DBMS. Measure pool wait, active/idle connections, timeouts, and DB session counts.

### 2.2. DNS lookup

When creating a new connection, the client may need to resolve a hostname to an IP address. DNS caching usually trims subsequent costs, yet DNS timeouts, slow resolvers, or search-domain settings can introduce tail latency.

Never perform a DNS lookup per SQL statement. Use stable hostnames, connection pooling, and environment-appropriate DNS handling. If a DB endpoint changes IPs, the pool and driver must handle refresh/reconnection safely.

### 2.3. TCP handshake

A new TCP connection must establish connection state via a handshake. This consumes at least one network exchange and can weigh heavily when client and DBMS are far apart.

Reusing connections avoids repeating TCP handshakes for every query. However, long-lived connections require health checks, idle timeout handling, failover handling, and connection age limits suited to the environment.

### 2.4. TLS handshake

If the connection uses TLS, session setup adds handshake and certificate/key exchange overhead. TLS session resumption can trim subsequent connection costs if supported by client, server, and driver.

Never disable TLS to cut latency when traffic crosses untrusted networks or security policies mandate encryption. Optimize connection reuse, TLS configuration, and topology within security boundaries instead.

### 2.5. DB queueing and execution

Once a request reaches the DBMS, it may wait for schedulers, locks, workers, memory, or I/O before executing. Query execution time and wait time should be separated according to the DBMS's observability features.

If the application measures 100 ms while the DBMS records 5 ms of query execution, the gap may lie in pool wait, network, driver, queueing, or result fetching. Do not immediately alter indexes before classifying where the time went.

### 2.6. Result transfer and driver decoding

The DBMS may execute quickly yet return many rows or wide columns. Data must be serialized, sent over the network, decoded, and mapped to application objects.

A `SELECT *` over hundreds of thousands of rows can be dominated by transferred bytes and client-side allocations/GC. Projecting only needed columns, paginating, and appropriate streaming/fetching can reduce overhead.

## 3. Geographic distance and topology

### 3.1. Same host, same zone, cross-region

Latency depends on client placement, DBMS placement, and the network path:

| Topology | Common characteristics | Performance risks |
|---|---|---|
| App and DB on same host | Short network path, may use loopback or Unix socket | Contention for CPU/RAM and host resources |
| Same data center/zone | RTT usually lower and more predictable | Network virtualization, congestion, or bandwidth caps |
| Cross availability zone | Extra network hops and inter-zone cost | RTT and data transfer fees can increase |
| Cross region/country | Physical distance and more hops | Every round trip can be expensive; higher tail latency |
| App through VPN/proxy/service mesh | Extra tunnels, proxies, or TLS termination | Added hops, queues, and encryption processing |

These are tendencies, not guaranteed millisecond figures. Measure from the exact subnet, zone, region, container, or VM used by production applications.

### 3.2. Distance strongly penalizes chatty queries

If each small query requires one request-response exchange, geographic distance multiplies by the number of sequential exchanges. An application far from its DB can suffer high latency even when DBMS CPU is nearly idle.

Hypothetical example with a 8 ms network RTT:
- 1 sequential round trip costs roughly 8 ms of network delay.
- 10 sequential exchanges can accumulate roughly 80 ms.
- 50 sequential exchanges can accumulate roughly 400 ms.

This illustration assumes each exchange depends on the previous response. DB execution time, TCP behavior, and protocol features can alter real numbers. When commands can be batched or pipelined, total time can drop.

### 3.3. Placing the application close to the database

For workloads with many small SQL requests, deploying application services in the same region or near the DB endpoint typically lowers RTT. However, consider the whole architecture: users may live in another region, service-to-service calls may increase, and replication/failover can move the DB location.

Do not relocate a DB or application based on ping alone. Measure end-to-end latency, query mix, data transfer costs, availability, failover paths, and data residency requirements.

### 3.4. Read replicas and distance

A read replica close to users can cut read latency, yet may suffer replication lag. If an API must read data just committed on the primary, querying a nearby replica can return stale data.

Define consistency requirements:
- Reads tolerant of eventual consistency.
- Reads requiring read-your-writes.
- Reads that must hit the primary.
- Queries routable to a replica after verifying replication position.

Optimizing distance must never break business semantics.

## 4. Round trips and chatty queries

### 4.1. One round trip can cost more than SQL processing

A primary-key `SELECT` can finish very fast inside the DBMS. Yet the application must send the request, wait for the reply, receive results, and decode them. If an API runs dozens of small sequential queries, repeated network latency can consume most of the time.

Chatty patterns commonly appear when:
- Each object is loaded with a separate query.
- ORM lazy loading triggers N+1 queries.
- The application checks existence before querying details in a separate exchange.
- A transaction sends many independent statements that could be batched.
- The application reads row-by-row via individual queries rather than fetching a result set.
- An API invokes stored procedures or services attribute-by-attribute.

### 4.2. N+1 queries

For example, an application loads 100 orders and then queries the customer separately for each order:

~~~java
List<Order> orders = orderRepository.findRecentOrders();

for (Order order : orders) {
    Customer customer =
        customerRepository.findById(order.getCustomerId());
    order.setCustomer(customer);
}
~~~

Without caching or batch fetching, the application can fire 1 query for orders and 100 queries for customers. This is the N+1 pattern.

Data can be retrieved with a JOIN:

~~~sql
SELECT o.order_id,
       o.created_at,
       c.customer_id,
       c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.created_at >= :from_time
ORDER BY o.created_at DESC;
~~~

A single query reduces round trips, though a JOIN can duplicate rows in one-to-many relationships. Choose projections and join cardinality carefully, inspect the actual plan, and avoid pulling unneeded columns.

If the JOIN grows too large or duplicates excessive data, batch-loading by the set of `customer_id`s can strike a good balance. The goal is cutting exchanges without bloating the result set.

### 4.3. Lazy loading and ORMs

Lazy loading defers querying associations until properties are accessed. This is convenient in code, yet can trigger hidden queries inside loops, serialization, or template rendering.

How to control it:
- Enable SQL logging/tracing in appropriate environments to observe query counts.
- Use fetch joins/entity graphs for associations genuinely needed.
- Use batch fetching if supported by the ORM.
- Use DTO projections instead of loading entire object graphs.
- Check pagination to prevent collection fetch joins from causing duplicates or broken paging.
- Restrict lazy loading outside transactions if the framework supports it.

Do not eagerly load every association. That creates wide JOINs, fetches unneeded data, and increases memory usage.

### 4.4. Multiple statements inside a single transaction

A transaction may consist of multiple sequential SQL statements:

~~~text
BEGIN
SELECT account
UPDATE account
INSERT audit row
UPDATE order
COMMIT
~~~

If each statement waits for a round trip, network latency accumulates. A stored procedure or batch can cut client-server exchanges, though moving logic into the DBMS carries trade-offs in maintainability, versioning, and resource usage.

Consider:
- Can operations be combined into a single set-based statement?
- Can `RETURNING`/`OUTPUT` return generated results in the same statement?
- Can multiple `INSERT`/`UPDATE` statements be batched?
- Can a stored procedure help if data logic fits cleanly?
- Does the application actually need every intermediate result?

Do not merge operations if doing so alters business ordering, atomicity, or error handling.

## 5. Reducing round trips with set-based SQL

### 5.1. Replace query loops with one set-based query

Suppose you check the status of multiple orders. The chatty way runs a separate `SELECT` per `order_id`. The set-based way can use `IN`, an array parameter, a table-valued parameter, or a temporary table depending on the DBMS.

~~~sql
SELECT order_id, status
FROM orders
WHERE order_id IN (:id1, :id2, :id3, :id4);
~~~

For large ID lists, avoid building a giant SQL string or exceeding parameter limits. Use the DBMS/driver's list-passing mechanism, a temporary table, or bulk input instead.

### 5.2. Use EXISTS instead of two-step checks

If the application runs:
1. `SELECT COUNT(*)` to check if rows exist.
2. `SELECT` details if count is greater than 0.

You can query the details directly or use `EXISTS` within the same SQL logic. Avoid an extra exchange just to confirm what the follow-up query already reveals.

Example:

~~~sql
SELECT order_id, status, total
FROM orders
WHERE order_id = :order_id;
~~~

The application checks whether a result row is returned. If an existence flag is needed alongside data, no separate `COUNT` is necessary.

### 5.3. Use RETURNING/OUTPUT where appropriate

An `INSERT` can return generated keys and columns in the same exchange:

~~~sql
INSERT INTO orders (customer_id, status, total)
VALUES (:customer_id, 'PENDING', :total)
RETURNING order_id, created_at;
~~~

PostgreSQL supports `RETURNING`. SQL Server provides `OUTPUT`; MySQL syntax and capabilities depend on version and often require separate generated-key retrieval. Do not assume this syntax is portable across all DBMSs.

Returning values inside the statement avoids a post-`INSERT` `SELECT` round trip. Verify driver and transaction semantics.

### 5.4. Batch DML

Batching sends multiple operations of the same kind in one logical interaction or fewer exchanges, depending on driver and protocol. JDBC example:

~~~java
String sql = """
    INSERT INTO order_items
        (order_id, product_id, quantity, unit_price)
    VALUES (?, ?, ?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (OrderItem item : items) {
        ps.setLong(1, item.orderId());
        ps.setLong(2, item.productId());
        ps.setInt(3, item.quantity());
        ps.setBigDecimal(4, item.unitPrice());
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
}
~~~

Drivers transmit batches differently; not every driver turns a batch into one packet or one statement. Some drivers require configuration flags to rewrite batches into multi-row inserts. Inspect driver docs, round-trip counts, and actual server-side SQL.

Overly large batch sizes can produce huge statements, large packets, log bursts, long lock durations, and high rollback costs. Benchmark multiple batch sizes instead of picking the largest one.

## 6. Connection pooling and connection reuse

### 6.1. Why not open a connection per query?

Creating a new connection can involve DNS, TCP handshake, TLS handshake, authentication, session initialization, and DBMS-side resource allocation. If every API request opens and closes a connection, this cost repeats continuously.

A connection pool keeps pre-opened connections for the application to borrow and return. Reuse trims setup latency and authentication frequency while capping DBMS session counts.

### 6.2. Undersized and oversized pools

Pool too small:
- Requests wait for connections even when the DBMS has spare capacity.
- Pool wait rises.
- Application threads may be tied up waiting.
- Throughput is capped by connection count.

Pool too large:
- The DBMS must manage many sessions.
- Many concurrent queries contend for CPU, memory, locks, and I/O.
- Context switching and queueing climb.
- Certain workloads suffer increased cache and worker pressure.

Optimal connection count depends on DBMS, query duration, transaction mix, CPU, memory, and concurrency. Do not mechanically set pool size equal to application thread count or CPU count.

### 6.3. Pool sizing by connection hold time

One approach measures:
- Request rate.
- Average connection hold time.
- p95/p99 pool acquisition wait.
- Active/idle connection counts.
- DB session count and CPU/IO utilization.

Little's Law can estimate average busy connections as throughput times connection hold time. This is a starting point, not a final capacity formula. The pool needs headroom for peaks without exceeding DBMS capacity.

### 6.4. Connection lifecycle

The pool must handle:
- Firewall/load balancer idle timeouts.
- Server restarts and failovers.
- Broken connections or network resets.
- Max lifetime to prevent overly stale connections in certain environments.
- Appropriate validation or keepalives.
- Leak detection when code forgets to return connections.
- Leftover transaction/session state.

Do not run `SELECT 1` before every query if the pool/driver already has an efficient health check; validating too often also creates round trips. Choose checks suited to your infrastructure and failure-detection needs.

### 6.5. Proxies and connection multiplexing

A database proxy can manage connections, pooling, failover, or routing. Some proxies support multiplexing, though open transactions, session variables, temporary tables, prepared statements, or advisory locks may require connection affinity.

Check proxy limits and semantics. Multiplexing lowers backend connection count, yet can complicate session behavior. Measure the extra hop latency and proxy queues.

## 7. Fetch size, streaming, and result set size

### 7.1. Large result sets require multiple transfers

A `SELECT` returning 100,000 rows may not arrive in a single response. The DBMS and driver usually split data into packets or fetch batches. If fetch size is small, the application may perform many fetch round trips.

For example, JDBC allows configuring fetch size:

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setFetchSize(500);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            processRow(rs);
        }
    }
}
~~~

The meaning and effect of `setFetchSize` depend on the JDBC driver and DBMS. Some drivers buffer the full result by default; others require a cursor/server-side fetch and an active transaction. Check driver docs and memory behavior.

### 7.2. Fetch size too small or too large

Fetch size too small:
- Many fetch calls.
- Many network round trips.
- Inflated total latency at high RTT.

Fetch size too large:
- Higher client memory footprint.
- Can trigger large network bursts.
- Higher decode and garbage collection time.
- Retains excessive unneeded data.

Pick fetch size based on row width, row count, memory budget, driver behavior, and network latency. Measure both time to first row and total time to drain the result set.

### 7.3. Streaming and backpressure

Streaming processes data incrementally instead of buffering everything in RAM. However, if the consumer processes slowly, the DBMS connection can remain open long, transactions/snapshots can stretch out, and server-side cursors can hold resources.

Control:
- Consumer processing rate.
- Connection hold duration.
- Transaction lifetime.
- Cancellation when the client stops reading.
- Backpressure and bounded buffers.
- Impact on vacuum/version cleanup depending on DBMS.

Do not apply streaming mechanically to every endpoint. If you only need the first 20 rows, `LIMIT`/keyset pagination is usually better than streaming everything.

### 7.4. Reduce payload before optimizing bandwidth

Effective techniques:
- Select only needed columns instead of `SELECT *`.
- Filter inside the DBMS rather than downloading and filtering in the application.
- Use bounded pagination or cursors.
- Avoid row duplication from JOIN fan-outs.
- Return API-appropriate projections/DTOs.
- Use compact data types and formats where possible.

Compression can cut bytes yet consumes CPU and adds overhead. Enable or tune compression only after measuring bandwidth, CPU, and latency. For small payloads, compression can make requests slower.

## 8. Protocols, pipelining, and prepared statements

### 8.1. Request-response protocols

The DBMS client-server protocol governs how queries, parameters, results, errors, and transaction states are exchanged. Some operations wait for a reply before sending the next step; some drivers/protocols support pipelining or limited multiplexing.

Distinguish SQL statement count from actual round-trip count. A multi-statement batch might be sent in one exchange or several depending on the driver. A query returning multiple result sets might take several protocol messages to transfer.

### 8.2. Prepared statements

Prepared statements separate SQL structure from parameter values:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT order_id, status FROM orders WHERE customer_id = ?")) {
    ps.setLong(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // map row
        }
    }
}
~~~

Benefits typically include avoiding repeated SQL string construction, supporting bound parameters, protecting against SQL injection when used properly, and enabling plan/statement reuse depending on driver/DBMS.

Prepared statements do not automatically save a round trip per execution. Preparing may be a separate exchange or emulated by the driver; statement caching and server-side preparation depend on configuration. Measure actual behavior.

### 8.3. Pipelining

Pipelining sends multiple commands without waiting for each prior reply, where supported by protocol and driver. This can reduce sequential latency overhead. However:
- Results and errors must match each command accurately.
- Transaction ordering must remain preserved.
- One error can affect subsequent commands in the pipeline.
- Not all drivers/DBMSs support it.
- Pipelining does not reduce total work inside the DBMS.

Use pipelining only when the library clearly supports its semantics and benchmarks confirm gains.

## 9. Transaction design and round trips

### 9.1. Avoid opening transactions and waiting externally

Long transactions keep connections pinned, hold locks longer, and force retention of old data versions. If an application opens a transaction and then calls an HTTP service, waits on a user, or runs heavy CPU work, the connection and transaction stay occupied unnecessarily.

Perform non-DB work before opening the transaction when semantics allow. Keep only operations requiring atomicity inside the transaction.

### 9.2. Reducing chatty transactions

A transaction with 20 sequential statements over a distant network accumulates many RTTs. Reduce them via:
- A single set-based statement.
- Batch DML.
- Stored procedures for suitable data-centric logic.
- `RETURNING`/`OUTPUT`.
- Reusing values already read within the transaction.
- Dropping duplicate-check `SELECT`s when constraints can enforce uniqueness.

Do not move all business logic into stored procedures just to save round trips. Weigh maintainability, transaction semantics, DBMS CPU, and logic reuse.

### 9.3. Batch transactions and batch size

Batching transactions lowers commit count and network exchanges while increasing work per transaction. Overly large batches can:
- Hold locks too long.
- Inflate log volume and rollback costs.
- Create transaction log pressure.
- Increase memory and result buffering.
- Make retries expensive.
- Disrupt other transactions.

Size batches based on latency, throughput, lock duration, log generation, and retryability. For large imports, split into chunks with business checkpoints and idempotency keys.

### 9.4. Idempotency on retries

The network can drop after the DBMS commits but before the application receives the reply. The application does not know for sure whether the transaction committed. Retrying blindly can create duplicate orders or payments.

Use idempotency keys, unique constraints, transaction records, or proper deduplication mechanisms. Retries must be designed around operation semantics, not socket error codes alone.

## 10. Timeouts, retries, and network failures

### 10.1. Different timeout types

Distinguish:
- Connection timeout: maximum time to establish a connection.
- Pool acquisition timeout: maximum time waiting for a connection from the pool.
- Socket/read timeout: time waiting for data from the server.
- Query/statement timeout: limit on DBMS execution or driver wait for results.
- Transaction timeout: limit on transaction lifetime where supported by framework/DBMS.
- Idle timeout: closes inactive connections.

Setting timeouts too short can abort legitimate queries during peak hours. Setting them too long holds connections and threads too long during incidents. Base timeouts on SLAs and observed latency distributions.

### 10.2. Retries can amplify incidents

When the DBMS or network is overloaded, many clients timing out and retrying immediately can trigger a retry storm. Extra load pushes latency higher and causes even more retries.

Use:
- Exponential backoff.
- Jitter to avoid synchronized retries.
- Retry attempt caps.
- Circuit breakers or appropriate admission control.
- Retries only for errors identified as transient.
- Idempotency for operations with side effects.

Never retry SQL logic errors, constraint violations, or queries aborted for invalid business conditions.

### 10.3. Distinguishing pre-commit vs. post-commit failures

If the connection drops before the DBMS receives `COMMIT`, the transaction typically rolls back when the session ends. If it drops after the DBMS commits but before the client receives the response, the outcome is ambiguous from the client's perspective.

For critical operations, provide a status lookup via transaction/business identifier or idempotency key. Never infer that a client timeout guarantees the transaction failed.

### 10.4. TCP retransmissions and packet loss

Packet loss triggers retransmissions and can inflate latency severely, especially for small requests needing fast replies. Causes can include network congestion, MTU mismatches, firewalls, NATs, or unstable links.

Monitor retransmissions, packet loss, TCP resets, connection resets, and per-hop latency. A successful ping does not prove the DB protocol's TCP path is healthy or packet-loss-free.

## 11. Measuring end-to-end latency

### 11.1. Application instrumentation

Record timestamps for:
- API request start.
- Pool wait start.
- Connection acquired.
- Statement sent.
- Metadata/first result received.
- Result set fully read.
- Connection returned to pool.
- API response finished.

From these, separate:
- Pool wait.
- Connection setup, if any.
- Time to first row.
- Result fetch duration.
- Application mapping/processing.
- Total request latency.

Do not log sensitive SQL parameters or personal data merely to capture timings. Use normalized query fingerprints, trace IDs, and appropriate aggregate metrics.

### 11.2. Comparing against DBMS metrics

The DBMS can expose query duration, execution plans, wait events, rows read, rows returned, logical reads, and I/O time. Compare application timings with DBMS timings:

- High app time, low DB time: inspect pool wait, network, driver, result transfer, and client processing.
- Both app time and DB time high: inspect plans, locks, CPU, I/O, or memory.
- Low time to first row, high fetch completion: inspect result size, fetch size, bandwidth, and client decoding.
- Latency scales with geographic region while DB execution stays flat: inspect RTT and network path.

Metrics do not always share the same start/end boundaries. Understand how the driver and DBMS define duration before subtracting two numbers.

### 11.3. Measuring RTT from the right vantage point

Measure from the exact host, container, subnet, or zone running production applications. Network tools can inspect RTT, routes, packet loss, and TCP setup. However, ping/ICMP may be blocked or prioritized differently from TCP; treat it as a signal, not a replacement for measuring real DB connections.

Measure latency to the DB endpoint through the actual proxy, TLS, firewall, and load balancer. A path via a different test endpoint may not represent production.

### 11.4. Distributed tracing

Traces link API, service call, pool acquisition, and DB spans under a single trace ID. One trace might show 70 ms in pool wait, 8 ms in DB execution, and 25 ms reading results.

Control sampling and cardinality. Do not attach customer IDs, SQL literals, or sensitive data to span attributes without proper governance.

### 11.5. Network metrics to track

Depending on your environment, monitor:
- RTT and latency percentiles.
- Packet loss and TCP retransmissions.
- TCP resets and connection errors.
- Connection establishment time.
- Bytes sent/received.
- Throughput and bandwidth utilization.
- Interface drops/errors.
- Queueing at proxies/load balancers.
- TLS handshake duration.
- DNS resolution time.

Correlate network metrics with pool metrics and DBMS metrics. A single average RTT figure does not explain tail latency.

## 12. Benchmarking round trips and distance

### 12.1. Benchmark the same SQL from multiple locations

Run the same query, parameters, and dataset from:
- A host close to the DB.
- The application subnet.
- Another zone.
- Another region if production architecture allows that topology.

Measure pool acquisition, time to first row, fetch completion, and API latency. Keep driver version, TLS, and connection pool settings identical when comparing topologies.

### 12.2. Comparing chatty vs. set-based approaches

Build two versions:
- N sequential queries for N entities.
- One JOIN or batch query fetching the same data.

Ensure both versions return identical results and semantics. Measure statement count, protocol exchanges if observable, bytes transferred, DB CPU, rows read, and p95 latency.

One large query can cut round trips while increasing CPU, result size, or lock duration. Compare total cost across all dimensions.

### 12.3. Testing concurrency

A connection pool may run smoothly at 5 concurrent requests yet saturate at 100. Step up load and watch pool wait, DB sessions, CPU, I/O, queues, and p95/p99.

Do not test with just a single virtual user. Workloads must reflect realistic transaction mixes and read/write ratios.

### 12.4. Warm-up and caching

Keep cache state consistent or run sufficient warm-up iterations before measuring. Never compare a run using fresh connections/TLS against a run using a warmed pool without calling it out. Measure cold connection setup and steady-state queries separately if both matter.

### 12.5. Results to report

A useful benchmark report records:
- Topology and client/DB placement.
- RTT distribution and network path.
- Driver, protocol, TLS, and pool settings.
- Query count and round trips per request.
- Bytes sent/received and rows fetched.
- Pool wait, DB execution, and fetch times.
- p50/p95/p99 API latency.
- Throughput and concurrency.
- CPU, memory, I/O, and DB waits.
- Correctness verification before and after.

## 13. Example: search API with high latency despite fast SQL

Suppose an API displays a list of 30 orders along with customer names and line-item counts. Tracing shows:
- Query fetching the order list: 4 ms DB time.
- Separate customer query per order: 30 queries × ~3 ms round-trip each.
- Separate `order_items` count query per order: another 30 queries.
- Total API latency around 220 ms, even though every individual query is fast.

This is an N+1 and chatty access pattern. It can be improved by:
1. Joining `orders` with `customers` to fetch customer names in the same query.
2. Grouping `order_items` by `order_id` for the 30 orders or using one aggregate query.
3. Using a DTO projection fetching only needed columns.
4. Keeping pagination on `orders` before joining a large collection.
5. Inspecting plans and indexes on `customer_id` and `order_id`.
6. Re-measuring statement counts, rows read, bytes, and p95 API latency.

Avoid joining `order_items` directly and then paginating if an order has multiple items, because fan-out can corrupt order-level pagination or return fewer than 30 distinct orders. Use a CTE/subquery to paginate orders first, then join/aggregate the related rows.

## 14. Optimizations mapped by symptom

| Symptom | Direction to evaluate |
|---|---|
| High pool acquisition wait | Size pool to capacity, shorten connection hold time, hunt for connection leaks |
| Many small sequential queries | Set-based SQL, appropriate JOINs, batching, eliminate N+1 |
| High RTT due to cross-region placement | Place app closer to DB, cut round trips, evaluate read replicas with matching consistency |
| Repeated TLS/TCP setup | Connection pooling, reuse, session resumption |
| Result fetching takes too long | Projections, pagination, fetch size, streaming, and payload reduction |
| Large bytes, saturated bandwidth | Trim columns/rows, avoid fan-out, test compression after measuring CPU |
| Packet loss/retransmissions | Investigate network path, congestion, MTU, firewalls, and infrastructure |
| High DB time | Analyze execution plans, indexes, locks, CPU, I/O, and memory |
| Retry storms | Backoff, jitter, retry budgets, circuit breakers, and idempotency |
| High proxy queues | Measure extra hops, backend pools, multiplexing, and proxy limits |

One symptom can have multiple causes. Apply changes only after correlating traces, network metrics, and DBMS metrics.

## 15. Connectivity investigation and optimization checklist

- [ ] Separated pool wait, connection setup, DB execution, result fetch, and application processing?
- [ ] Measured RTT from the exact production application placement?
- [ ] Determined statement count and round trips per API request?
- [ ] Checked for N+1 queries, lazy loading, or query loops?
- [ ] Evaluated JOINs/set-based SQL/batching to cut round trips?
- [ ] Checked query result size, column count, and bytes transferred?
- [ ] Checked fetch size, streaming, and client memory?
- [ ] Reused connections via a pool?
- [ ] Matched pool size to DB capacity and connection hold time?
- [ ] Measured DNS and TCP/TLS setup when creating new connections?
- [ ] Audited proxies, service meshes, VPNs, and network hops?
- [ ] Distinguished local commits from read replica lag and consistency requirements?
- [ ] Aligned timeouts with SLAs and each connection phase?
- [ ] Configured retries with backoff, jitter, caps, and idempotency?
- [ ] Monitored packet loss, retransmissions, resets, and queueing?
- [ ] Benchmarked under identical topology, driver, TLS, payload, and concurrency?
- [ ] Verified SQL results and semantics remained unchanged?

## Conclusion

Latency between the application and the database depends on RTT, geographic distance, sequential round trips, connection setup, payload size, drivers, proxies, and queuing at each layer. For small queries, round trips can dominate latency; for large result sets, bandwidth, fetch size, and client processing can matter more.

Measure end-to-end with traces to separate pool wait, network, DB execution, and result fetch; inspect query counts per request and eliminate N+1/chatty patterns with set-based SQL or batching. Reuse connections, size pools to capacity, co-locate applications near the DB where reasonable, and design idempotent timeouts/retries. Benchmark every change on the same topology and workload while verifying correctness, consistency, and system-wide p95/p99 latency.
