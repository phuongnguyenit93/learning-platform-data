# Tuning Client Connections, Timeouts, and Resources per Store

The performance of a Spring AI application depends on multiple clients simultaneously: the client calling the embedding provider, the client connecting to the vector store, connection pools, ingestion executors, and the database's own resources. A pool that is too small forces requests to wait for a connection; a pool that is too large can push the database into overload. Poorly chosen timeouts cause requests to hang or get cut off before valid operations finish.

Configuration must be tailored to each vector store type and each layer of the request path. `PgVectorStore` uses JDBC and depends on the `DataSource` connection pool; Redis Vector Store depends on the Redis connection factory/client and the Search module; remote stores may use HTTP or gRPC. Meanwhile, `EmbeddingModel` calls an external provider with its own timeouts, rate limits, and connection pool.

## 1. Looking at the Full Request Path

A semantic search query typically goes through these steps:

1. The application receives the request and checks authorization.
2. `EmbeddingModel` generates the query embedding via the provider.
3. The vector store acquires a connection or borrows an HTTP/gRPC channel.
4. The backend executes vector search and metadata filtering.
5. The adapter maps results into `Document` instances.
6. The application post-processes the results and returns the response.

The ingestion flow adds source reading, chunking, batch embedding, and multi-document writes. Because the two flows have different load profiles, ingestion must not consume all connections or threads needed for online queries.

~~~mermaid
flowchart LR
    A[API request] --> B[Request executor]
    B --> C[EmbeddingModel client]
    C --> D[Provider HTTP]
    D --> E[Query embedding]
    E --> F[VectorStore client]
    F --> G[(Vector database)]
    G --> H[Document results]
    H --> I[Response]
    J[Ingestion workers] --> K[Chunking]
    K --> C
    K --> F
~~~

Resources to observe and bound:

| Layer | Resources | Signs of Overload |
|---|---|---|
| Web/API | Request threads, async executors, queues | Pending requests, growing queues |
| Embedding provider | HTTP connections, concurrent requests, token quotas | 429s, timeouts, rate limiting |
| JDBC | Hikari connections, pending borrowers | Connection acquisition timeouts |
| Redis | Connections, command queues, server memory | Command timeouts, blocked clients |
| HTTP vector store | Connection pool, pending acquires, response buffers | Pool wait, connect/read timeouts |
| gRPC vector store | Channels, concurrent RPCs, deadlines | `DEADLINE_EXCEEDED`, reconnects |
| Database | CPU, memory, I/O, locks, indexes | Query latency, saturation |

## 2. Distinguishing Types of Timeouts

No single timeout covers every operation. Each timeout bounds a distinct phase:

| Timeout | What Does It Bound? | Failure Examples |
|---|---|---|
| Connection timeout | Time to establish a new connection to the server | Slow DNS, TCP, or TLS handshake |
| Pool acquire timeout | Time waiting to borrow an available connection from the pool | Pool exhausted |
| Socket/read timeout | Time waiting for bytes from the server after sending a request | Slow query or slow server response |
| Statement/query timeout | Time allowed for the database to execute a SQL statement | Long-running SQL query |
| HTTP response timeout | Time waiting for a remote API response | Embedding/vector API unresponsive |
| gRPC deadline | Time limit to complete an RPC | RPC exceeds request budget |
| Overall request deadline | Total wall-clock time the entire request is allowed to run | Cumulative layers exceed SLA |

For example, Hikari's `connection-timeout` only bounds how long a caller waits to borrow a connection from the pool. It does not limit how long PostgreSQL takes to execute a query. Conversely, JDBC `socketTimeout` limits socket read wait time; setting it too low can close connections while the database is still running a valid query.

Set timeouts at each layer, then enforce an overall request deadline. Inner operation timeouts should be shorter than outer layer deadlines so the application still has time to handle errors and return a controlled response.

## 3. Designing a Time Budget

Suppose a search API has a 2.5-second SLA. An initial budget can be allocated as follows:

| Stage | Illustrative Budget |
|---|---:|
| Auth, orchestration, and API handling | 250 ms |
| Waiting/calling embedding provider | 900 ms |
| Connection wait and vector query | 850 ms |
| Result mapping, logging, and response | 200 ms |
| Contingency headroom | 300 ms |
| **Total** | **2,500 ms** |

This is a sample budget, not a universal configuration for every application. Measure p50, p95, and p99 and adjust for your SLA, network topology, provider, and dataset size.

Do not set every timeout to 30 seconds just to avoid errors. If a request is allowed to run for at most 2.5 seconds, a vector query with a 30-second timeout can still hold a connection after the client has already given up. Likewise, do not configure database timeouts much longer than the API deadline without a clear operational reason.

For background ingestion, budgets can be longer than for online requests. Configure separate executors, batch sizes, and timeouts for ingestion rather than sharing the search API's deadline.

## 4. Managing Client Lifecycles

Connection factories, HTTP clients, gRPC channels, and connection pools should be created once at the application level and reused. Avoid creating new clients per request because TCP/TLS handshakes, authentication, and pool initialization add latency, socket churn, and server load.

Principles:

- Use Spring-managed singleton beans for clients and factories.
- Close pools, channels, and executors during application context shutdown.
- Never borrow a connection manually and forget to return it to the pool.
- Never hold a database connection open while calling an external embedding provider.
- Keep database transactions short; avoid wrapping remote model calls inside a database transaction.
- Do not share one unbounded pool across online requests and batch ingestion.
- Do not create multiple connection pools to the same database without summing total connections.

If the vector store and business CRUD operations share PostgreSQL, measure pool contention. You can split out a dedicated pool for vector workloads if isolation is needed, provided total connections across all pools stay within database limits.

## 5. PostgreSQL and PGvector: Configuring the JDBC Pool

`PgVectorStore` uses JDBC via `JdbcTemplate`/`DataSource`. In Spring Boot, HikariCP is typically the default pool. Hikari properties control connection borrowing, maximum pool size, and connection lifecycle.

Example starter configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge?connectTimeout=5&socketTimeout=30&tcpKeepAlive=true
    username: DB_USERNAME
    password: DB_PASSWORD
    hikari:
      pool-name: vector-store-pool
      maximum-pool-size: 12
      minimum-idle: 3
      connection-timeout: 2000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1500000
      keepalive-time: 300000
~~~

Property meanings:

| Property | Meaning |
|---|---|
| `maximum-pool-size` | Maximum connections in the pool |
| `minimum-idle` | Target number of idle connections |
| `connection-timeout` | Maximum wait time to borrow a connection, in ms |
| `validation-timeout` | Connection validation timeout, in ms |
| `idle-timeout` | Duration an idle connection may remain before eviction |
| `max-lifetime` | Maximum lifetime of a connection before replacement |
| `keepalive-time` | Interval for testing idle connections |
| JDBC `connectTimeout` | Time to establish PostgreSQL connection, in seconds |
| JDBC `socketTimeout` | PostgreSQL socket read timeout, in seconds |

The numbers in the YAML are merely a starting point for a demo environment. `max-lifetime` should be shorter than any connection lifetime or timeout enforced by the database, proxy, or load balancer. `keepalive-time` must be smaller than `max-lifetime`. `validation-timeout` must be smaller than `connection-timeout`.

### Sizing the Pool

Do not set `maximum-pool-size` equal to the number of request threads. Many requests may be executing embedding calls or business logic without holding a database connection.

An initial estimate based on Little's Law:

`Average concurrent connections = request rate × resource hold duration`

For example, if vector queries run at 20 requests/second and each query holds a connection for an average of 100 ms:

`20 × 0.1 = 2 connections` in use on average.

Real pools need headroom for bursts, ingestion, and other queries. Start small, measure active/pending connections, and increase in a controlled manner. Total connections across all application instances, batch jobs, and other pools must remain below PostgreSQL's limit while leaving room for administration and operational tasks.

### Query Timeouts in JDBC/PostgreSQL

Pool acquire timeout is not query timeout. To bound SQL execution time:

- Use `JdbcTemplate.setQueryTimeout(...)` if the application configures `JdbcTemplate` directly.
- Use `Statement.setQueryTimeout(...)` for specific JDBC operations.
- Configure PostgreSQL's `statement_timeout` at the role/database/session level or use `SET LOCAL statement_timeout` inside a transaction.

PostgreSQL example:

~~~sql
SET statement_timeout = '2s';
~~~

`SET` applies to the current session. With a connection pool, never set session state arbitrarily and let it leak into subsequent requests. When using `SET LOCAL`, the statement must run inside a transaction and applies only to that transaction.

JDBC `socketTimeout` is the network safety net; `statement_timeout` is the execution limit inside PostgreSQL. Set an appropriate query timeout and keep socket timeout large enough for the database to return a controlled error before the socket is closed.

## 6. Splitting Pools for Vector Workloads When Needed

If the same `DataSource` serves both business CRUD and vector search, ingestion batches can exhaust connections and slow down CRUD APIs. Once observed in metrics, you can create a separate `DataSource`/`JdbcTemplate` for PGvector and pass it to `PgVectorStore` using the API of your Spring AI version.

Before splitting pools, determine:

- Number of application instances and existing pools.
- PostgreSQL `max_connections` limit.
- Online query and batch ingestion loads.
- Transaction managers and transaction boundaries per datasource.
- Which pool handles migrations/schema initialization.

Do not double connections simply to "boost performance." Two pools can double total connection count and push the database from waiting on pools into CPU, memory, or I/O saturation.

For heavy vector queries, inspect execution plans, indexes, filter selectivity, and `topK`. Increasing pool size does not make a slow SQL query fast.

## 7. Redis Vector Store: Connection and Command Timeouts

Redis Vector Store uses a Redis client/connection factory to send commands to Redis Search. Distinguish connection establishment time from command wait time. The Redis server, network, and client pool can all become bottlenecks.

Example configuration when the adapter uses Jedis:

~~~yaml
spring:
  data:
    redis:
      host: REDIS_HOST
      port: 6379
      username: REDIS_USERNAME
      password: REDIS_PASSWORD
      connect-timeout: 2s
      timeout: 1s
      jedis:
        pool:
          max-active: 24
          max-idle: 12
          min-idle: 4
          max-wait: 500ms
~~~

- `connect-timeout`: limit for establishing a connection to Redis.
- `timeout`: operation wait limit depending on client/connector and Spring Data Redis version.
- `max-active`: maximum connections the pool can allocate.
- `max-idle`/`min-idle`: idle connection bounds.
- `max-wait`: maximum wait time to borrow a connection from the pool.

Property names and semantics may differ across Spring Boot, Spring Data Redis, and client versions. If the application uses Lettuce, pool properties sit under `spring.data.redis.lettuce.pool`; pooling requires the corresponding pooling library. Do not blindly configure both Jedis and Lettuce. Verify which actual connection factory the Redis Vector Store starter uses.

### Tuning Redis for Load

- Keep a shared connection factory/client instead of creating one per query.
- Size `max-active` according to expected concurrent commands and Redis `maxclients`.
- Set a finite `max-wait` so requests do not queue indefinitely.
- Limit ingestion concurrency so batches do not exhaust connections.
- Monitor Redis memory, command latency, connected clients, and blocked clients.
- Inspect Search queries and indexes before increasing connection pools.

Redis typically executes commands rapidly, yet KNN search over large indexes or complex filters can still consume significant CPU and memory. A larger pool will not help if the Redis server is already saturated.

## 8. HTTP Vector Stores: Chroma and Remote Services

Some vector stores are accessed over HTTP APIs. Chroma and managed vector database services may use HTTP clients created by the adapter/SDK. These clients typically maintain their own connection pools, connect timeouts, response/read timeouts, and concurrent request limits.

Check documentation for your exact adapter version to see how to customize the client. Do not assume every Spring AI vector store uses identical properties or the same `RestClient.Builder`.

Parameters to control:

| Parameter | Purpose |
|---|---|
| Max connections | Cap total concurrent TCP connections |
| Max connections per host | Prevent one backend from consuming the entire pool |
| Connection acquisition timeout | Bound waiting for an idle connection |
| Connect timeout | Bound TCP/TLS establishment |
| Response/read timeout | Bound waiting for response bytes |
| Idle connection eviction | Reclaim connections idle for too long |
| Keep-alive | Reuse connections across requests |
| Pending request limit | Cap requests queued waiting for a connection |

For example, if an adapter uses `RestClient` backed by an Apache HttpClient request factory, pools and timeouts must be configured on the `HttpClient`/connection manager and attached to the request factory used by the adapter. If an adapter builds an internal client without exposing a builder, use the customization hook provided by that version or configure through the supported SDK.

Do not create a new `RestClient` or `HttpClient` on every `similaritySearch`. A shared client reuses TCP/TLS connections and eliminates repeated handshake overhead.

## 9. gRPC Vector Stores: Channels and Deadlines

Vector databases such as Milvus typically use gRPC clients. Key resources include channels, connections, streams, and concurrent RPCs. A single channel can be reused across many requests; do not create a new channel for each search.

When configuring gRPC:

- Set per-RPC deadlines aligned with request budgets.
- Configure keepalive settings compatible with server/proxy policies.
- Limit concurrent RPCs and message sizes.
- Use a channel pool only if required by the SDK or real load; do not multiply channels unnecessarily.
- Monitor `DEADLINE_EXCEEDED`, `UNAVAILABLE`, reconnects, and latency.
- Shut down channels cleanly on application shutdown.

Propagate deadlines down to SDK calls when the API supports it. A gateway timeout does not automatically ensure a gRPC client cancels server-side work; verify SDK and backend cancellation behavior.

## 10. EmbeddingModel Has Its Own Pool and Timeouts

`EmbeddingModel` typically calls an external provider. This is a separate client from the vector store. If the provider slows down, requests can tie up threads and grow queues even while PostgreSQL or Redis remains healthy.

Configure per provider/SDK:

- Connect timeout for TCP/TLS.
- Response/read timeout for the embedding API.
- Max HTTP connections and max pending requests.
- Concurrent request limits aligned with provider quotas.
- Batch sizes aligned with token and request limits.
- Retry policies for transient/429 errors honoring `Retry-After` if returned by the provider.
- Overall deadline so retries never exceed SLAs.

Do not assume `spring.ai.*` provides a uniform timeout property across every provider. Some providers use `RestClient`, while others use an SDK or custom HTTP client. Configure the request factory/client via the provider's extension points in your Spring AI version.

If query embeddings are generated per online request, set a dedicated concurrency limit for the query path. Ingestion can batch multiple documents but needs a semaphore or rate limiter so it never consumes the entire quota. You can cache query embeddings for repeated queries if data policies allow; cache keys must include the model/profile and preprocessing version.

## 11. Limiting Concurrency and Executors for Ingestion

Adding threads does not automatically increase throughput. If workers outnumber available connections or provider quotas, requests simply queue up and time out.

Example executor with a bounded queue:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;

@Configuration
public class IngestionExecutorConfig {

    @Bean("ingestionExecutor")
    public Executor ingestionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("vector-ingestion-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        executor.initialize();
        return executor;
    }
}
~~~

Values are illustrative. A bounded queue provides backpressure: when both workers and the queue are full, the application must reject, defer, or signal overload instead of holding unbounded tasks in RAM.

Separate the ingestion executor from the request executor if the two workloads have different profiles. Semaphores can cap active embedding calls or vector writes. When a batch fails, retry in smaller batches using stable IDs to avoid duplicate writes.

## 12. Retries, Circuit Breakers, and Bulkheads

Retries help recover from transient network errors, but unbounded retries can worsen an incident. A single request can hold a connection, time out, retry, and tie up another connection.

Practical rules:

- Retry transient errors such as connection resets or recoverable HTTP 503 responses.
- For HTTP 429, honor `Retry-After` and provider quotas.
- Do not retry configuration errors, invalid credentials, dimension mismatches, invalid filters, or schema mismatches.
- Use exponential backoff with jitter and a finite retry count.
- Keep total retry duration within the request deadline.
- For write operations, use deterministic IDs and idempotency mechanisms before retrying.
- Use circuit breakers to stop calling a persistently failing backend.
- Use bulkheads to limit concurrent requests per provider/store.

For vector search, retrying a read query is usually easier to manage than retrying an ingestion write. If a client times out after sending a write, you cannot always know whether the server applied it. Therefore, use stable chunk IDs, run IDs, and state checks before resubmitting.

## 13. Observing Pools, Timeouts, and Resources

Do not tune by guesswork. Collect metrics before changing configuration.

| Backend | Metrics/Logs to Track |
|---|---|
| HikariCP | Active, idle, pending, max, connection acquisition timeouts |
| PostgreSQL | `pg_stat_activity`, query duration, locks, CPU, I/O, `pg_stat_statements` |
| Redis | `INFO clients`, connected/blocked clients, command latency, `SLOWLOG`, memory |
| HTTP client | Leased/available/pending connections, acquire timeouts, connect/read timeouts |
| gRPC | RPC latency, active calls, `DEADLINE_EXCEEDED`, `UNAVAILABLE`, reconnects |
| Embedding provider | Request latency, token counts, 429, 5xx, retry counts, quotas |
| Executor | Active threads, queue depth, rejected tasks, task duration |

Example Hikari metrics:

- `hikaricp.connections.active`
- `hikaricp.connections.idle`
- `hikaricp.connections.pending`
- `hikaricp.connections.timeout`

If `pending` is frequently above 0 while query latency is low, the pool may be too small or connections are being held too long. If active connections consistently hit max and database CPU is high, enlarging the pool can make things worse; inspect query plans, indexes, and backend limits first.

For Redis, `FT.INFO` reveals index status; `INFO clients`, `INFO memory`, `SLOWLOG GET`, and `LATENCY DOCTOR` help diagnose connections, memory, and command latency.

## 14. Health Checks and Readiness

Liveness should only indicate whether the application process is still running. Readiness reflects whether the application is prepared to serve its corresponding request traffic.

Checks you can include:

- Lightweight PostgreSQL/Redis connectivity.
- Vector index/table existence and valid schema.
- Embedding provider credentials and configuration loaded.
- Model dimensions and vector schema verified during startup/deployment checks.
- Executors and connection pools initialized.

Do not call the embedding API on every health probe because that consumes tokens, generates load, and ties health endpoints to provider quotas. If end-to-end provider verification is required, run a low-frequency scheduled synthetic check with its own quota limit.

If the vector store is required for search endpoints, readiness should report false when the store is disconnected or schema validation fails. If an optional provider fails, mark only the affected feature unavailable rather than taking the entire application out of service.

## 15. Shutdown and Connection Recovery

When the application shuts down:

1. Stop accepting new ingestion jobs.
2. Stop accepting new requests or drain the instance from the load balancer.
3. Wait for in-flight tasks within the shutdown timeout window.
4. Complete or mark unfinished batches for later retry.
5. Close executors, HTTP clients, gRPC channels, and connection pools following Spring lifecycle hooks.
6. Avoid keeping database transactions open during long shutdown waits.

When backends restart or networks flap, pools must evict broken connections and establish fresh ones. Hikari's `max-lifetime` and `keepalive-time` help prevent stale connections from being unexpectedly closed by servers or proxies. For Redis and HTTP/gRPC, configure reconnect/backoff policies according to the client SDK.

Do not write infinite reconnect loops inside every request handler. Let connection factories/clients manage connection lifecycles while the application layer enforces bounded deadlines, retries, and circuit breakers.

## 16. Data-Driven Tuning Process

A practical tuning workflow:

1. Measure baselines: throughput, p50/p95/p99, errors, CPU, memory, and pool metrics.
2. Identify which layer dominates latency: embedding, pool acquire, network, database query, or result processing.
3. Change only one group of settings at a time.
4. Run representative load combining online queries and batch ingestion.
5. Observe latency, error rate, pending queues, active pool connections, and backend saturation.
6. Keep changes that improve p95/p99 without excessively raising errors or cost.
7. Record configuration, test load, backend versions, and results so changes can be rolled back.

Test under both steady load and bursts. A pool sufficient for 10 requests/second may exhaust when 100 requests arrive simultaneously. Test both slow embedding provider scenarios and slow vector store scenarios to verify backpressure does not cascade across the entire application.

## 17. Common Failure Modes

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Hikari connection timeout | Pool exhausted or connections held too long | Inspect active/pending counts, transactions, and query duration |
| PostgreSQL socket timeout | Slow query or network interruption | Profile query, check `statement_timeout`, socket timeout, and network |
| Redis command timeout | Heavy search, saturated server, or timeout too low | Inspect command latency, index, memory, and client timeout |
| HTTP pool acquire timeout | Connections to embedding/vector API exhausted | Cap concurrency, tune pool and pending queue |
| Provider returns 429 | Rate limit or token quota exceeded | Rate limit, adjust batching, retry honoring `Retry-After` |
| gRPC deadline exceeded | RPC exceeded budget or slow backend | Measure server latency, align deadlines to SLA, cap load |
| Ingestion slows search API | Shared pool/executor and overly large batches | Isolate workloads, reduce batch/concurrency, apply bulkheads |
| Latency rises after enlarging pool | Database/Redis already saturated | Optimize queries/indexes and shed load instead of adding connections |
| Request processed after client timeout | Deadlines not propagated or cancellation inactive | Propagate timeouts/deadlines and verify cancellation behavior |
| Shutdown loses active batch | Executor terminates immediately or lacks checkpoints | Drain tasks, persist run state, retry with stable IDs |

## 18. Per-Store Configuration Checklist

- [ ] Identified the exact client type used by the Spring AI adapter.
- [ ] Created shared connection factories/clients rather than per-request instances.
- [ ] Set finite connection timeouts and pool acquire timeouts.
- [ ] Set query/command/HTTP response/gRPC deadlines aligned with SLAs.
- [ ] Summed total connections across all application instances and all pools.
- [ ] Bounded ingestion concurrency and queues.
- [ ] Isolated `EmbeddingModel` quotas/concurrency from vector store limits.
- [ ] Limited retries to transient errors with backoff, jitter, and deadlines.
- [ ] Enabled metrics for pools, executors, backends, and providers.
- [ ] Verified readiness, shutdown, and reconnect behavior.
- [ ] Executed load tests before changing pool or timeout settings in production.

## 19. Takeaways

- `PgVectorStore` depends on JDBC `DataSource` and its pool; Hikari `connection-timeout` only covers waiting for a connection.
- PostgreSQL `statement_timeout` and JDBC `socketTimeout` enforce limits at two distinct layers.
- Redis requires bounding connections, command timeouts, pool waits, and concurrency according to the actual client.
- HTTP/gRPC vector stores need shared pools/channels, connect timeouts, and response timeouts/deadlines.
- `EmbeddingModel` has its own pool, quotas, timeouts, and retries independent of the vector store.
- Bound ingestion using finite executors and queues to protect online queries.
- Enlarging a pool does not fix slow queries or a saturated backend.
- Use metrics and load tests to tune p95/p99, throughput, and error rates.

When clients, pools, timeouts, and concurrency are tuned specifically for each backend, a Spring AI application can maintain stable latency, prevent resource exhaustion, and protect online queries from ingestion load or external service disruptions.
