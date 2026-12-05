# Session Load Latency, Save Latency, and Overhead in an HTTP Request

When an application uses Spring Session, an HTTP request can incur extra work beyond controller processing: reading the session from Redis/JDBC, deserializing attributes, updating the last-access time, serializing changed data, and writing the session back to the repository. These operations consume CPU time, network bandwidth, connection pool capacity, and store resources. For simple requests, session overhead can account for a significant share of total latency; for heavy requests, it may be masked by business queries or external service calls.

To optimize effectively, you need to measure session load time, session save time, and internal components such as connection wait, query/Redis command execution, serialization, and payload size separately. Looking only at total endpoint latency does not reveal whether the session repository is the bottleneck. Conversely, measuring only Redis/JDBC time is not enough if most of the cost lies in serializing large objects or the filter lifecycle.

## 1. Where can a request pay session overhead?

In the Servlet stack, `SessionRepositoryFilter` wraps the request/response to replace the container `HttpSession` with a session managed by Spring Session. When the application needs the session, the filter/repository looks up the session by ID from the cookie. When the session changes, the repository persists the data according to the flush/save policy and request lifecycle.

```mermaid
flowchart TD
    A[HTTP request + session cookie] --> B[SessionRepositoryFilter]
    B --> C[Resolve session ID]
    C --> D[Load session from repository]
    D --> E[Deserialize metadata and attributes]
    E --> F[Spring Security / Controller / Service]
    F --> G{Did the session change?}
    G -->|Yes| H[Dirty tracking / serialize]
    G -->|No| I[Finish processing]
    H --> J[Save / flush repository]
    J --> K[Response wrapper and commit]
    I --> K
    K --> L[HTTP response]
```

This is a high-level flow. Loading may occur when the session is actually accessed, while the timing of saving depends on `FlushMode`, the repository implementation, and the response lifecycle. Not every request is guaranteed to load the entire session; requests that do not use the session may avoid some operations. Verify with actual traces and queries/commands from your application.

## 2. Breaking down request latency

A useful way to view request duration is to break it down into components:

\[
T_{request} = T_{queue} + T_{session-load} + T_{application} + T_{session-save} + T_{response}
\]

Where:

- `T_queue`: wait time for threads, connections, or resources before processing.
- `T_session-load`: looking up the session, reading the payload, and restoring objects.
- `T_application`: Spring Security, controller, service, business queries, and calls to other services.
- `T_session-save`: detecting changes, serializing, and writing to the repository.
- `T_response`: finalizing the response and transmitting data back to the client.

This is a mental model, not an exact sum for every system. Some work may overlap or execute on another thread; when measuring with distributed tracing, avoid double-counting the same time interval.

For example, an endpoint `/profile` has a p95 latency of 120 ms. Traces show session load p95 is 18 ms, session save p95 is 12 ms, and application processing plus response takes around 90 ms. If optimizing the repository cuts session load/save in half, the maximum improvement of the endpoint is still bounded by the remaining portion. Measuring proportions helps invest effort in the right place.

## 3. Components that contribute to session load latency

Loading a session typically involves several steps:

1. Reading the cookie or resolver to obtain the session ID.
2. Calling repository `findById` or an equivalent operation.
3. Waiting on the connection pool if using JDBC, or waiting for a connection/client resource if using Redis.
4. Sending the command over the network to the store.
5. The store locating the key/row and reading metadata and attributes.
6. Returning the payload to the application.
7. Deserializing attributes into Java objects.
8. Checking expiration and updating metadata according to repository semantics.

Not every repository executes each step as a separate round-trip. A Redis repository may use one or multiple commands depending on its storage structure; a JDBC repository may read metadata and attributes across queries. Measure the actual command/SQL count rather than assuming a fixed "one request equals one query".

### Session size has a direct impact

A session with 20 small attributes is usually cheaper than a session containing one large object with a list of thousands of elements. Size affects:

- Bytes transferred between the application and the store.
- Serialization/deserialization CPU.
- Temporary memory in the JVM.
- Redis or database processing time.
- Garbage collection caused by creating many objects.

Do not store JPA entities, large object graphs, images, files, business caches, or data that can easily be re-queried in the session. Store IDs and short-lived state needed for the user flow instead.

## 4. Components that contribute to session save latency

When a session changes, Spring Session must determine what data needs to be saved and write it to the repository. The cost can include:

- Tracking attributes that were set or removed.
- Serializing selected attributes.
- Waiting for a connection or client resource.
- Executing Redis commands or SQL update/insert/delete statements.
- Updating last-access time and expiration metadata.
- Updating the principal index or auxiliary structures if required by the repository.
- Handling retries or transaction errors.

A request that only changes `locale` on a session containing a large `cart` object might still have to serialize a lot of data if `SaveMode` or the repository strategy requires writing many attributes. Check both the number of dirty attributes and the number of bytes written.

## 5. Redis and JDBC have different cost profiles

| Component | Spring Session Redis | Spring Session JDBC |
|---|---|---|
| Access path | Redis client, network, Redis commands | JDBC pool, SQL, transactions, and database |
| Resource wait | Connection/client resource, event loop, or pool depending on client | Waiting for a connection from HikariCP/DataSource |
| Loading data | Reading key/hash/structure per repository implementation | Reading session and attribute rows per schema/query |
| Saving changes | Redis write commands, TTL, and indexes | SQL insert/update/delete, indexes, and transactions |
| Latency typically affected by | Network RTT, Redis CPU, payload, and command latency | Pool wait, query plan, locks, I/O, and transactions |
| Expiration | TTL/expiration and cleanup/index behavior | `EXPIRY_TIME` and cleanup job |

There is no rule that Redis is always faster than JDBC for every workload. Redis can be slow when payloads are large, network distance is high, or the instance is overloaded; JDBC can perform well when the database is tuned and session load is not excessive. Measure on your real topology and representative data.

## 6. `SaveMode` determines the scope of data written

`SaveMode` affects the set of attributes written when saving a session:

| Value | Behavior | Performance impact |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Marks attributes that are explicitly set | Usually reduces unnecessary writes if code calls `setAttribute` after changes |
| `ON_GET_ATTRIBUTE` | Marks attributes that were read or set | Supports mutable objects, but heavy read-only access can still increase serialization/writes |
| `ALWAYS` | Writes all attributes on save | Simple, but can cause significant write amplification |

Example Redis Servlet configuration:

```java
@Configuration
@EnableRedisHttpSession(
        saveMode = SaveMode.ON_SET_ATTRIBUTE,
        flushMode = FlushMode.ON_SAVE)
class SessionConfiguration {
}
```

Package names and annotation attributes depend on the Spring Session version. Check the API for your exact version before copying the configuration.

With `ON_SET_ATTRIBUTE`, code should prefer replacing objects with new values and calling `setAttribute`. If you retrieve a `List` from the session and mutate it in place without calling `setAttribute` again, the change may not be marked dirty as expected. `ON_GET_ATTRIBUTE` supports this case, but may rewrite many read-only attributes.

## 7. `FlushMode` determines when writes happen

`FlushMode` controls when changes are pushed to the repository:

- `ON_SAVE`: batches changes and writes them when repository save is invoked, typically during the request/response completion phase.
- `IMMEDIATE`: pushes changes earlier as session operations occur, depending on repository semantics.

`ON_SAVE` typically reduces the number of round-trips when a request modifies multiple attributes, because it can batch them into the final save. `IMMEDIATE` can persist data earlier, but increases the number of I/O operations. Do not choose `IMMEDIATE` merely assuming it is always faster or guarantees absolute durability the moment a setter returns.

Neither mode replaces transactions or optimistic locking. If two requests modify the same session concurrently, `IMMEDIATE` does not prevent lost updates on its own; it only changes when writes occur.

## 8. Example: a request that modifies multiple attributes

Suppose a request updates language, theme, and checkout step:

```java
@PostMapping("/profile/preferences")
void updatePreferences(HttpSession session) {
    session.setAttribute("locale", "en-US");
    session.setAttribute("theme", "dark");
    session.setAttribute("checkoutStep", 2);
}
```

With `ON_SAVE`, the repository can write the changes at the final save time of the request. With `IMMEDIATE`, the operations may trigger earlier and more frequent writes. Actual cost depends on the repository and how Spring Session tracks attributes.

If a request sets the same attribute multiple times, avoid unnecessarily creating and serializing large objects repeatedly. Consolidate the update logic in memory and set the final value when appropriate.

## 9. Session loading can happen even if the controller never calls `getSession()` directly

Other components may access the session:

- Spring Security loads `SecurityContext` from `HttpSessionSecurityContextRepository`.
- The CSRF token repository may use the session.
- Request cache saves the original request before redirecting to login.
- MVC interceptors or framework integrations read the session.
- Utility code calls `request.getSession()` in a filter or view.

Therefore, an endpoint that looks stateless may still touch the session because of the filter chain. If you want an endpoint to be truly stateless, configure `SecurityFilterChain` and related components with a stateless policy; simply avoiding `getSession()` in the controller is not enough.

When investigating, compare the endpoint with and without a session cookie and trace repository calls. Do not infer behavior from controller code alone.

## 10. Overhead of an unchanged session

A request that only reads the session may not need to write all attributes, yet the repository may still update the last-access time or expiration metadata. This depends on the repository and `FlushMode`.

If the session timeout is extended on activity, a session-reading request can still generate a metadata/TTL write operation. Thus, a workload that is "read-only" at the controller layer is not necessarily read-only at the repository layer.

To measure accurately:

- Track the counts of `findById`, `save`, and `deleteById`.
- Count session-related SQL/Redis commands.
- Distinguish attribute writes from metadata/expiration updates.
- Compare requests with no cookie, requests with a cookie that do not access the session, and requests that read attributes.
- Check the `lastAccessedTime` semantics of the repository in use.

## 11. Instrumenting the repository with Micrometer

A Micrometer `Timer` can measure repository call duration. An illustrative decorator:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;

class TimedSessionRepository<S extends Session>
        implements SessionRepository<S> {

    private final SessionRepository<S> delegate;
    private final MeterRegistry registry;
    private final Timer findTimer;
    private final Timer saveTimer;
    private final Timer deleteTimer;

    TimedSessionRepository(SessionRepository<S> delegate,
                           MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
        this.findTimer = Timer.builder("app.session.repository")
                .tag("operation", "find")
                .register(registry);
        this.saveTimer = Timer.builder("app.session.repository")
                .tag("operation", "save")
                .register(registry);
        this.deleteTimer = Timer.builder("app.session.repository")
                .tag("operation", "delete")
                .register(registry);
    }

    @Override
    public S createSession() {
        return delegate.createSession();
    }

    @Override
    public S findById(String id) {
        Timer.Sample sample = Timer.start(registry);
        try {
            return delegate.findById(id);
        }
        finally {
            sample.stop(findTimer);
        }
    }

    @Override
    public void save(S session) {
        Timer.Sample sample = Timer.start(registry);
        try {
            delegate.save(session);
        }
        finally {
            sample.stop(saveTimer);
        }
    }

    @Override
    public void deleteById(String id) {
        Timer.Sample sample = Timer.start(registry);
        try {
            delegate.deleteById(id);
        }
        finally {
            sample.stop(deleteTimer);
        }
    }
}
```

This is an illustrative decorator for a synchronous `SessionRepository`. How you register the wrapper depends on your application's auto-configuration and repository beans; avoid creating a cycle where the delegate accidentally points back to the decorator itself. For reactive repositories, use `Mono`/`Flux` instrumentation and measure from subscription to terminal signal, not at publisher creation time.

The timer above measures repository call duration from the application side, which may include client wait, network, and repository processing. It does not automatically separate serialization time from store time. To break it down further, instrument at the client/driver level or add dedicated trace spans.

Do not add `sessionId`, username, email, or tenant ID as metric tags. Those values create high cardinality and can expose sensitive data. Tags should only be a bounded set such as operation, store type, and outcome.

## 12. Measuring latency with distributed tracing

An HTTP trace might include the following spans or events:

```text
HTTP GET /profile
  ├─ security.filter-chain
  ├─ spring-session.load
  │    ├─ redis command / JDBC acquire
  │    └─ deserialize attributes
  ├─ controller.profile
  │    └─ user-service / business query
  └─ spring-session.save
       ├─ serialize dirty attributes
       └─ redis command / JDBC update
```

Span names are just suggestions. Spring Boot/Micrometer Observation may provide instrumentation for some components, but do not assume every version of Spring Session automatically creates separate spans for load/save. You can add Observation/Timer wrappers around the repository or client if needed.

Traces should help answer:

- Where does session load start and end?
- How much time is spent waiting for a connection?
- How long do Redis/JDBC commands take?
- Does deserialization/serialization consume significant CPU?
- Is save on the critical path before response commit?
- Which requests do not access the session yet still have a session created by the filter/security chain?

Sampling must match traffic volume and telemetry cost. Do not put cookies, session IDs, or serialized session data in span attributes. If you need log correlation, use a trace ID or correlation ID.

## 13. Metrics to monitor

### HTTP layer

- Request rate and response status.
- p50, p95, p99 latency by endpoint or endpoint group.
- Request timeouts and 5xx errors.
- Thread pool queue and request concurrency.

### Spring Session layer

- Load/save/delete counts per request.
- Latency of `findById`, `save`, and `deleteById`.
- Rate of session not-found, expired, and repository errors.
- Session size, attribute count, and serialized/written bytes if measurable.
- Serialization/deserialization error counts.
- Rate of requests creating new sessions.

### Redis layer

- Command latency and command rate.
- CPU, memory, network throughput.
- Connected clients, blocked clients, and pool/client saturation.
- Evictions, expired keys, and replication lag if applicable.
- Latency per session-related command.

### JDBC/database layer

- Hikari active, idle, pending, and acquisition time.
- Query latency, rows read/written, and top SQL.
- Lock waits, deadlocks, and transaction duration.
- Connection timeouts, database CPU, and I/O.
- Cleanup duration and number of sessions/attributes deleted.

Measure metrics per node as well as cluster-wide. A single node can slow down due to its own pool exhaustion even when the overall database has not hit its limit; conversely, all nodes may slow down together due to an overloaded store.

## 14. Percentiles matter more than looking only at averages

An average session load of 3 ms does not mean every request is fast. Some requests with large sessions or a slow store may take 100 ms and push p99 up.

| Metric | How to read it |
|---|---|
| p50 | Typical request at the midpoint of the distribution |
| p95 | 5% of requests are slower than this threshold |
| p99 | 1% of requests are slower than this threshold; useful for tail latency |
| max | Highest observed value, sensitive to outliers |
| mean | Average; can hide tail latency |

Do not add p95 of session load to p95 of session save and call that the request p95; the percentile of a sum does not equal the sum of component percentiles. Use traces or histograms with request correlation to understand the overall distribution.

## 15. Calculating the session share of request overhead

In a synchronous workload, you can estimate the session time ratio as:

\[
R_{session} = \frac{T_{load} + T_{save}}{T_{request}} \times 100\%
\]

For example, an endpoint has a median duration of 50 ms, of which load is 4 ms and save is 6 ms. The session portion accounts for roughly 20% at the median according to these measurements. If another endpoint takes 500 ms due to an external service call, the same 10 ms of session time accounts for only 2%.

Only compare measurements from the same request population and the same percentile. Do not divide median session time by p99 request time. If spans overlap or session save runs in an async task, determine the critical path instead of mechanically adding durations.

## 16. Optimizing session size

Smaller sessions typically reduce both load and save overhead. Some techniques:

- Store IDs instead of full entities or object graphs.
- Store short-lived UI data, not large query results that can be reloaded.
- Clean up attributes that are no longer needed once a flow completes.
- Use small DTOs and structures that serialize efficiently.
- Avoid unbounded collections such as action histories or large product lists.
- Cap the number of items for carts/recent items and store only essential fields.
- Never store streams, files, sockets, connections, or request-bound objects.

Measure actual session sizes across the distribution, not just a single sample session. Track p50/p95/p99 bytes and attribute counts to detect abnormally large sessions.

## 17. Reducing the number of session accesses

Do not blindly call `request.getSession()` or `request.getSession(true)` in every filter/controller. If you only need to read, use `getSession(false)` to avoid creating a new session when none exists. Do not create sessions for stateless endpoints like health checks or webhooks unless required.

Check components that automatically access the session:

- Spring Security context persistence.
- CSRF token repository.
- Request cache.
- Flash attributes and MVC redirect flows.
- Custom interceptors/filters.
- Template/view helpers.

If an endpoint does not need a session, configure an appropriate stateless `SecurityFilterChain` and ensure other components do not inadvertently create sessions. Do not switch the entire application to stateless just to save one query if form login flows require sessions.

## 18. Optimizing Redis access

For Redis:

- Place Redis close to the application region/zone to reduce network RTT.
- Use a connection pool/client suited to your concurrency and client implementation.
- Monitor command latency, network, and payload size.
- Avoid large session payloads that make command transfer and serialization expensive.
- Choose a serializer that is efficient yet safe and version-compatible.
- Do not scan all session keys in Redis on the request path.
- Check eviction policy and memory headroom to avoid unexpected session loss.
- Monitor replication lag if reading from replicas; sessions need appropriate read-after-write consistency.

Do not combine multiple operations into custom scripts without understanding repository expiration, index, and concurrency semantics. A command optimization can break TTL or the principal index if it skips secondary operations.

## 19. Optimizing JDBC access

For JDBC:

- Use the right database dialect/schema and create indexes matching repository queries.
- Monitor Hikari acquisition time and connection usage duration.
- Keep transactions short; do not hold a connection while calling external services.
- Check execution plans for queries by session ID, expiry, and principal.
- Monitor lock waits, deadlocks, and cleanup queries.
- Sum `maximumPoolSize` across all nodes, not just one JVM.
- Use bounded/batched cleanup if the implementation supports it and it fits your workload.
- Avoid storing oversized session attributes that bloat serialization and SQL payloads.

Do not increase pool size indefinitely when acquisition time is high. If database CPU or locks are already saturated, adding connections can reduce throughput. Find slow queries and long transactions before changing pool size.

## 20. Benchmarking performance with a representative workload

Benchmarks should cover multiple request groups:

1. No session cookie sent and no session created.
2. Cookie present, but endpoint reads no attributes.
3. Reading one small attribute.
4. Reading a session with many attributes.
5. Modifying one small attribute.
6. Modifying multiple attributes in one request.
7. Session with a large payload.
8. Logout/invalidate and delete.
9. Concurrent requests sharing the same session ID.
10. Multiple nodes accessing the store concurrently.

For each group, measure request rate, p50/p95/p99, CPU, allocation/GC, repository operation counts, command/SQL rate, and store latency. Warm up properly, run long enough to stabilize, and keep the dataset/configuration constant when comparing.

Do not benchmark only sequential single requests. Spring Session is normally used under concurrent load; connection pools, locks, network queues, and contention only become visible as concurrency rises.

## 21. Example plan for comparing `SaveMode` and `FlushMode`

You can run the same workload across several configurations:

| Experiment | SaveMode | FlushMode | Question |
|---|---|---|---|
| A | `ON_SET_ATTRIBUTE` | `ON_SAVE` | Baseline when code sets attributes explicitly |
| B | `ON_GET_ATTRIBUTE` | `ON_SAVE` | Cost when attributes are frequently read |
| C | `ALWAYS` | `ON_SAVE` | Write amplification when writing every attribute |
| D | `ON_SET_ATTRIBUTE` | `IMMEDIATE` | Impact of early flush and round-trip count |

Keep session size, attribute count, request mix, node count, and store version identical. Compare:

- Session save latency.
- Repository operations/request.
- Redis commands or SQL statements/request.
- Serialized bytes/request.
- HTTP p95/p99.
- CPU and allocation rate.
- Store CPU/IO and connection pool wait.

Do not choose a configuration based solely on a microbenchmark of a single method. Validate real endpoints and semantics under errors or concurrent requests.

## 22. Regression testing and monitoring

When changing serializers, session models, repositories, or timeouts, compare against the pre-change baseline. Set alert thresholds on p95/p99 session load/save and request latency, but avoid alerting on a short sample or a single outlier.

A regression workflow:

1. Run Redis/JDBC integration tests to confirm functionality.
2. Run a representative workload benchmark with the baseline configuration.
3. Change one factor at a time.
4. Re-measure in the same environment and with the same dataset.
5. Compare latency, throughput, bytes, CPU, GC, and store load.
6. Run concurrency and multi-node tests to ensure optimizations do not drop updates.
7. Deploy a canary and monitor production metrics before full rollout.

Do not lower timeouts or skip saving sessions just to improve latency if doing so breaks login semantics or loses business state.

## 23. Common issues

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| Simple endpoint is still slow when a cookie is present | Security/CSRF/request cache loads session | Compare requests with and without cookie; trace filter chain |
| Load is fast but save is slow | Large serialization, broad dirty tracking, or slow store writes | Measure save separately, bytes, and commands/SQL |
| Save latency grows as attribute count grows | `ALWAYS`/`ON_GET_ATTRIBUTE` or large session payload | Measure dirty attributes and session size |
| High p99 while median is stable | Store queue, pool wait, locks, or large outlier sessions | Analyze percentiles and slow traces |
| Redis CPU is low but session latency is high | Network RTT, client pool, or payload transfer | Measure client wait and network RTT |
| JDBC pool pending count rises | Slow queries, connections held too long, or pool too small | Check Hikari metrics, query plans, and transactions |
| Session-reading requests still write to the store | Last-access/expiration metadata is updated | Count actual SQL/Redis commands |
| Switching to `IMMEDIATE` makes requests slower | Multiple writes within a single request | Compare command count with `ON_SAVE` |
| Increasing pool size worsens latency | Database overloaded or lock contention | Check DB CPU, locks, and active queries |
| Session state lost after `SaveMode` optimization | Mutable object not marked dirty | Call `setAttribute` again or choose an appropriate mode |

## 24. Performance checklist

- Measure `findById`, `save`, and `deleteById` latencies separately.
- Measure both HTTP p50/p95/p99 and the session portion on the critical path.
- Track the number of repository operations per request.
- Measure session size, attribute count, and serialized bytes.
- Identify which filter/security components access the session.
- Choose a `SaveMode` matching how your code mutates attributes.
- Choose a `FlushMode` based on latency requirements and I/O count.
- For Redis, measure command latency, network, client saturation, and memory.
- For JDBC, measure pool wait, query plans, locks, and transaction duration.
- Never use session ID or principal as a metric label.
- Benchmark with session sizes, request mix, concurrency, and node counts close to production.
- Run functional regression and race condition tests after every optimization.

Session latency is the sum of loading data, deserializing, processing changes, serializing, and writing to the repository, plus resource wait time in Redis/JDBC. `SaveMode` affects how much data is written; `FlushMode` affects when and how often writes occur. Measuring load/save separately via metrics and traces, combined with HTTP percentiles, session size, and store metrics, reveals where the real cost lies. Effective optimization usually starts with small sessions, avoiding unnecessary accesses, proper dirty tracking, and tuning connections/queries for the workload; every change should be benchmarked and re-verified for correctness under concurrent requests.
