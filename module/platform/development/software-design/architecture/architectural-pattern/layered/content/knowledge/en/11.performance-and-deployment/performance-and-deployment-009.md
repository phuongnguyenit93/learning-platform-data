# Scaling Based on Real Load, Shared State, and Infrastructure Resources

A layered application can run smoothly on a single server when user counts are low, yet run into trouble as traffic increases, concurrent sessions grow, or data expands. Scaling a system is not merely increasing the number of application replicas. You need to identify the bottleneck limiting throughput, know where each piece of state lives, and allocate resources for the application, database, and supporting services.

In layered architecture, presentation, application, domain, and data access are logical boundaries in source code. At deployment time, they can run together inside a single Spring Boot process while the application scales out across multiple replicas behind a load balancer using a shared database, cache, or object storage. **A logical layer is not synonymous with a server or deployment tier.** Replicating application processes also does not automatically turn in-memory state inside each process into shared state.

This lesson explains how to scale according to real load, organize shared state, and manage infrastructure resources in a Java/Spring application. The goal is to choose scaling approaches backed by measured evidence and use-case characteristics, rather than applying a fixed configuration to every system.

## 1. Measure load before deciding to scale

A system can slow down for different reasons: saturated business-logic CPU, heap causing garbage collection pressure, slow database queries, exhausted connection pools, slow external services, or synchronous tasks holding threads too long. Adding instances helps only if the added resources sit on the constrained path.

Before changing architecture, collect metrics reflecting user experience and resource consumption:

| Measurement group | Metrics to track | Questions to answer |
|---|---|---|
| Traffic | Requests/second, concurrent connections, request mix by endpoint | What kind of load is the system receiving and when does it spike? |
| Latency | p50, p95, p99, duration per dependency | Which users experience slowness and which step takes the time? |
| Errors | HTTP 5xx, timeouts, exceptions, retries, error rate per dependency | Is the system overloaded or is a downstream dependency failing? |
| JVM | CPU, heap, allocation rate, GC pauses, thread count | Is the Java process constrained by CPU, memory, or threads? |
| Database | Active/pending connections, query latency, lock waits, CPU, I/O | Is the data layer the bottleneck? |
| Infrastructure | CPU/memory per container, network, disk, replica count | Are allocated resources aligned with actual usage? |

Do not look only at average response time. Averages can mask a subset of very slow requests; p95 and p99 reveal the distribution tail users notice. You must also separate application latency from database or external service latency; otherwise it is hard to tell what needs optimization.

A practical workflow is to define a target load level, run representative traffic, observe metrics, find the first limit hit, and change one factor at a time. After each change, re-measure using the exact same scenario. Test-environment measurements are meaningful only when data, configuration, request mix, and resource limits resemble the target deployment environment.

## 2. Vertical scaling and horizontal scaling

There are two fundamental ways to increase processing capacity:

- **Vertical scaling:** increasing CPU, memory, IOPS, or capacity of a single server/instance. This is usually easy to apply without major application changes, yet is bounded by machine limits and can enlarge a single point of failure.
- **Horizontal scaling:** running multiple application instances and distributing requests via a load balancer. This increases aggregate capacity and supports rolling instance replacements, yet requires managing shared state, data connections, safe retries/idempotency, and downstream dependencies.

```mermaid
flowchart TB
    Client[Clients] --> LB[Load balancer]
    LB --> App1[Spring Boot instance A]
    LB --> App2[Spring Boot instance B]
    LB --> App3[Spring Boot instance C]
    App1 --> DB[(Database)]
    App2 --> DB
    App3 --> DB
    App1 --> Cache[(Shared cache / session store)]
    App2 --> Cache
    App3 --> Cache
    App1 --> Files[(Object storage)]
    App2 --> Files
    App3 --> Files
```

In this diagram, each instance has its own memory and threads, while the database, cache/session store, and object storage are services shared across instances. Logical layers still exist inside each application instance. You can start with a larger single instance, then move to multiple instances when higher availability or throughput is required. There is no requirement for every application to scale horizontally from day one.

### When does adding instances help?

Horizontal scaling usually helps when application CPU or processing capacity is the bottleneck, requests can be distributed independently, and the database plus downstream dependencies have headroom. If the database is already saturated, scaling from two to ten instances can surge concurrent queries and make the system slower.

Vertical scaling can fit when a process needs more heap or CPU, or when operating multiple instances does not yet pay off. Check VM/container limits and fault tolerance: a larger machine does not replace high availability if the entire service still depends on a single point of failure.

## 3. Designing applications to run across multiple instances

For multiple instances to serve requests interchangeably, normal processing should be able to run on any instance. Spring controllers and services are singletons in the application context by default. That does not mean they are allowed to hold mutable per-user business state in bean fields.

Unsafe example under concurrent requests:

```java
@Service
class CheckoutService {
    private String currentCustomerId; // Shared state across requests

    public Receipt checkout(String customerId, Cart cart) {
        this.currentCustomerId = customerId;
        // Another request can overwrite this field before processing completes.
        return createReceipt(currentCustomerId, cart);
    }
}
```

The `currentCustomerId` field belongs to a shared singleton bean, so two requests can overwrite each other's data even with a single instance. Across multiple instances, each replica holds a different value, making state inconsistent across requests.

Pass data via parameters and keep services stateless with respect to request state:

```java
@Service
class CheckoutService {
    public Receipt checkout(String customerId, Cart cart) {
        return createReceipt(customerId, cart);
    }
}
```

Objects mutated during processing should have explicit scope and never be stored in singleton fields. Use immutable objects when suitable, avoid sharing mutable collections across requests, and keep durable state in stores designed for that purpose.

Not all state must live outside the process. Temporary data used only within one call can stay in local variables; local caches can suit reproducible data that tolerates sync lag. Clearly distinguish transient data, cache, session state, and durable business data.

## 4. Classifying state and choosing where to store it

Before replicating an application, inventory where state currently resides and who needs access to it:

| State category | Examples | Typically suitable storage |
|---|---|---|
| Per-request state | Request DTOs, intermediate calculation results | Local variables or request-scoped objects |
| User session state | Login session, multi-step flow data | Shared session store or tokens matching the auth model |
| Durable business data | Orders, balances, customer profiles | Database or durable data store |
| Reproducible cache | Frequently read views, rarely changing config | Local cache or distributed cache depending on consistency needs |
| User files | Images, documents, exported reports | Shared object storage or file service |
| Background jobs | Emails to send, tasks needing retries, integration events | Message broker, outbox table, or durable job store |

Storage choices must weigh durability, sharing scope, latency, consistency, cost, and recovery. Never use a cache as the sole store for critical business data if losing the cache means losing data.

### Sessions should not live solely in one instance's memory

If an application stores sessions in process memory, the next request from the same user can be routed by the load balancer to another instance and lose the session. Sticky sessions can be configured to route a user back to the same instance, yet this is a symptom workaround with limits: if an instance crashes, local sessions are lost, and scaling or load distribution becomes less flexible.

For apps requiring shared sessions, use Spring Session backed by Redis or JDBC. Example configuration with the corresponding Spring Boot starter and version:

```yaml
spring:
  session:
    store-type: redis
  data:
    redis:
      host: redis.internal
      port: 6379
```

Instances read/write sessions through the same store. Configure timeouts, expiration policies, connection security, redundancy, and session size limits. Avoid storing bloated objects or unnecessary sensitive data in sessions. For stateless APIs using access tokens, the server may not need per-client session state; however, token revocation, global logout, or refresh token storage may still require server-side state.

## 5. Shared cache and consistency

Caching reduces reads against slower data sources. A local in-instance cache is simple to deploy, yet each instance holds its own copy. When one instance updates or evicts the cache, other instances may still hold stale values. A distributed cache such as Redis lets multiple instances share a cache space, though it adds network latency, operational overhead, and cache failure handling.

Example with Spring Cache:

```java
@Service
class ProductQueryService {
    private final ProductRepository products;

    ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    @Cacheable(cacheNames = "product", key = "#productId")
    public ProductView find(String productId) {
        return products.findViewById(productId)
                .orElseThrow(ProductNotFoundException::new);
    }

    @CacheEvict(cacheNames = "product", key = "#productId")
    public void evict(String productId) {
        // Evict cache after source data updates successfully.
    }
}
```

This snippet illustrates annotations only; to share caches across instances, configure a `CacheManager` backed by Redis or another distributed provider. Without such a provider, caching may remain local per process. Also design the order of data updates and cache evictions so failures do not leave stale cache entries lingering too long.

Key decisions when caching:

- **TTL:** how long entries live before expiring. Shorter TTLs limit stale windows while increasing origin reads.
- **Invalidation:** when to evict or update cache entries after business changes. Invalidation is harder than read-only caching when multiple write paths exist.
- **Cache key:** must include every factor affecting output, such as tenant, locale, access permissions, or data version if relevant.
- **Cache stampede:** many requests refreshing an expired key simultaneously can hammer the database. Use single-flight, timed locks, proactive refresh before expiry, or stale-while-revalidate depending on staleness tolerance.
- **Cache failure:** define whether requests fall back, fail, or reject cleanly when the cache is unavailable. Unchecked mass fallback to the database can overload it precisely during an incident.

Caching does not replace data protection. For sensitive or permission-scoped data, ensure cache keys and access checks never leak data across users or tenants.

## 6. Files and background jobs in multi-instance environments

If one instance writes uploaded files to a local directory, other instances cannot read them. Files are also lost when containers are replaced or hosts recycled. With multiple instances, store files in shared object storage or a file service, while storing metadata and references in the database.

A file upload flow might look like:

1. The application service authenticates the user and checks upload permissions.
2. The storage adapter writes content to object storage under a unique key or path.
3. The application persists metadata, owner, content type, size, and storage key in the database.
4. On download, the application checks permissions and either streams through the adapter or issues a time-limited URL per policy.

If the storage write succeeds while the database transaction fails, orphan files can appear. Plan a compensating step or cleanup job based on metadata and file age. Do not assume a database transaction can roll back an object storage write.

Background jobs also must not rely on a local scheduler running independently on every instance without coordination. With three replicas, a `@Scheduled` job may run three times. If a job must run once per business key, use a distributed lock with a lease and safe lease-expiry handling, or design the job to be idempotent without duplicate side effects. Message brokers, job queues, or transactional outboxes help distribute and retry work across instances.

With message brokers, assume messages can be redelivered. Consumers should be idempotent: processing the same message multiple times must not produce duplicate charges, emails, or records. You can track processed message IDs, enforce unique constraints, or pass idempotency keys to downstream systems. "Exactly-once" across multiple systems is rarely guaranteed by broker settings alone; business design must still tolerate retries and mid-step failures.

## 7. Managing connection pools and database resources

Each application instance usually owns its own database connection pool, such as HikariCP in Spring Boot. If one instance is configured for up to 20 connections and 8 replicas run, potential connections from the application alone reach 160, excluding workers, admin tasks, and other apps. Scaling replicas without summing pool limits can exhaust database connections before application CPU saturates.

Example configuration:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 3000
      idle-timeout: 600000
      max-lifetime: 1800000
```

These values are illustrative, not universal defaults. Size pools based on database capacity, maximum replica count, query duration, worker threads, and competing workloads. Too small a pool queues requests in the app; too large a pool subjects the database to excessive concurrent queries, context switching, and resource contention.

Initial estimate:

\[
\text{Max total connections} \approx
\text{Replica count} \times \text{maximumPoolSize per replica}
\]

This represents the configurable upper bound, not always-open connections. With autoscaling, calculate using maximum replica count rather than average replicas. Reserve headroom for migrations, reporting, background jobs, and operational tools. Monitor connection acquisition time, active/idle/pending connections, and database load to tune further.

Beyond database connections, each replica consumes heap, direct memory, threads, file descriptors, and network sockets. Container memory limits must cover heap plus native memory, metaspace, thread stacks, and buffers; setting `-Xmx` equal to the full container limit can trigger OOM kills even before the heap fills. Overly tight CPU limits cause throttling and spike p95. Observe resources at both JVM and container layers.

## 8. Resource limits and overload protection

When load exceeds capacity, the system needs a controlled way to shed or slow work. If every request waits indefinitely on the database or an external API, waiting threads and queued requests pile up until the entire application becomes unresponsive.

Common mechanisms:

- Finite timeouts on queries, HTTP clients, and resource acquisitions.
- Bounded concurrent requests or queue sizes to prevent unbounded buildup.
- Bulkheads to isolate resources for slow dependencies, such as capping concurrent calls to a payment gateway.
- Circuit breakers to pause calls to a continuously failing dependency and give it time to recover.
- Bounded retries with backoff and jitter; retry only transient errors and retry-safe operations.
- Rate limiting to protect APIs from a single client or client group generating excessive load.
- Backpressure or bounded queues for work that can be processed asynchronously.

Do not retry every error or retry immediately at every layer. Multiple layers retrying multiply call volume dramatically. Pick one layer responsible for retrying each operation type, bound total duration, and guarantee idempotency when operations have side effects.

## 9. Autoscaling on the right signals

Autoscaling adjusts replica count based on load or operational signals. CPU is a common signal, yet it does not always reflect actual demand. An application may be waiting on the database or external APIs while CPU stays low; scaling on CPU will not fix that latency. Conversely, adding replicas when the database is overloaded can worsen the outage.

Combine multiple signals:

| Signal | When useful | What to check |
|---|---|---|
| CPU utilization | Requests are CPU-bound and work is distributable | CPU throttling, container limits, background workloads |
| Request rate or active requests | Web traffic spikes noticeably | Varying complexity across endpoints |
| Queue depth and oldest message age | Background jobs are backing up | Consumer speed, broker limits, and downstream capacity |
| p95/p99 latency | User experience degrades | Whether latency comes from the app or downstream dependencies |
| Pending database connections | Pool is congested | Whether the database has capacity for additional connections |

Configure scaling thresholds with hysteresis or stabilization windows to avoid flapping replicas up and down. Account for startup time, readiness probes, and maximum replica caps. Scale-down must also let in-flight requests finish or close connections gracefully. For job consumers, scale on queue depth while still respecting database and downstream throughput limits.

## 10. Safe multi-instance deployment

An application running multiple replicas must deploy in a way that lets instances start, become ready for traffic, and shut down without dropping in-flight work. Common practices:

- **Readiness checks:** add an instance to the load balancer only after startup completes and required serving conditions pass.
- **Liveness checks:** detect wedged or unrecoverable processes; avoid turning a transient dependency outage into continuous restarts across every replica.
- **Graceful shutdown:** stop accepting new requests, allow in-flight requests a bounded window to finish, and close pools and resources cleanly.
- **Externalized configuration:** pass endpoints, credentials, and resource limits via environment or secret stores; avoid baking them into images.
- **Compatible migrations:** roll out schema changes that coexist with the older application version during rolling deployments, commonly using expand-and-contract.
- **Instance-tagged logs and traces:** correlate requests across replicas and locate which instance emitted an error.

Never store critical files or sole session state on a local container/instance filesystem when instances can be replaced. Also inspect startup tasks such as database migrations: if every replica runs migrations simultaneously, use locking or extract migrations into a dedicated deployment step.

## 11. Testing scalability

Functional tests do not tell you how much load an application can sustain. Use different load-test types for distinct goals:

| Test type | Purpose | Example |
|---|---|---|
| Load test | Measure behavior at expected load | 300 requests/second with realistic endpoint distribution |
| Stress test | Find limits and degradation modes | Step up load until latency/errors breach thresholds |
| Spike test | Observe sudden traffic bursts | Traffic jumps several-fold over a short window |
| Soak test | Catch time-accumulating issues | Run steady load for hours to spot memory leaks or pool exhaustion |
| Failover test | Verify resilience when a component drops | Terminate a replica or make cache temporarily unavailable |

Scenarios should cover both read and write requests, realistic data sizes, cold/warm caches, user sessions, background jobs, and dependency failures. Measure p95/p99, error rate, CPU, heap/GC, database pools, queue depth, and throughput. A test hitting one trivial endpoint while bypassing the database or external services rarely reflects real system capacity.

After adding replicas, verify throughput increases while the database, cache, and other dependencies stay within bounds. If throughput fails to scale or p99 worsens, look for the next bottleneck instead of adding more instances.

## 12. Scenario-based selection examples

| Observed situation | Option to consider | Rationale and caveats |
|---|---|---|
| High app CPU, database has headroom | Optimize computation or add replicas | Work is distributable; verify no instance-local state dependencies |
| Heap grows with requests, long GC pauses | Find retained object references, cut loaded data, review caches, add memory if justified | Larger heap can delay rather than fix memory leaks |
| Threads waiting on DB, pool pending rises | Optimize queries/transactions and size pools to DB limits | Adding replicas can push total connections past DB capacity |
| Slow requests due to partner API | Timeouts, bulkheads, circuit breakers, caching, or async processing | Adding instances does not make the partner respond faster |
| Users lose sessions across replicas | Use a shared session store or suitable stateless auth | Sticky sessions have failover and load-balancing limits |
| Uploaded files unreadable from other replicas | Move to shared object storage or file service | Local filesystems are not shared across instances |
| Scheduled jobs run repeatedly when scaling out | Use coordinated scheduler or idempotent job design | Each process may trigger its own schedule |

## 13. Decision-making principles

When preparing to scale a layered application, answer these questions in order:

1. Where is real load rising—which endpoints, jobs, or dependencies? Do p95/p99, throughput, and error metrics confirm it?
2. Is the bottleneck CPU, memory, threads, database, network, or external systems?
3. What state currently lives in instance memory? Is it per-request state, session, cache, or durable business data?
4. When adding replicas, which state must be shared via database, session store, cache, object storage, or message broker?
5. Do aggregate connection pools, threads, and memory at maximum replica count fit infrastructure limits?
6. When dependencies slow down or disconnect, does the app enforce timeouts, bounded queues, controlled retries, and safe recovery?
7. Which load-test scenarios prove the change actually improves throughput, latency, and error rate?

Effective scaling results from measuring accurately, placing state in the right stores, keeping instances replaceable, and respecting downstream dependency limits. A layered application can continue running as a single-process monolith or scale across multiple replicas; logical layers still structure responsibilities, while deployment choices follow actual load, availability, and resource constraints.
