# Comparing Drivers, Observability Tools, and Existing System Integration

Choosing a NoSQL database for a running production system does not end with asking "is MongoDB, Redis, DynamoDB, or Cassandra faster?". Once the right data model and consistency level are chosen, the engineering team still has to verify three practical realities: **which driver the application connects through**, **how to tell whether the system is working properly**, and **whether the new solution can enter the existing architecture at acceptable cost and risk**.

For example, a database might handle query patterns well on paper while its Java driver lacks full support for the authentication mechanism required by the enterprise. A driver might hit high throughput in an isolated benchmark yet prove difficult to configure for timeouts, retries, and connection-pool observability when integrated with Spring Boot. Another storage option might be easy to code against yet complicate data synchronization flows to Kafka, search, and reporting systems.

This lesson builds an **end-to-end evaluation approach**, illustrated using the Java/Spring ecosystem and several common NoSQL systems. The goal is to produce a **defensible evidence matrix and technical decision**, rather than a generic product ranking table.

## 1. Three Layers That Must Be Evaluated Together

| Layer | Question to Answer | Evidence to Collect |
|---|---|---|
| **Driver / client SDK** | Can the app connect, read, write, retry, paginate, handle errors, and manage resources? | Integration tests, API behavior, version compatibility, latency under load |
| **Observability** | When slowness, errors, or data loss occur, can we pinpoint root cause and blast radius? | Metrics, logs, traces, dashboards, alerts, incident drills |
| **Existing system integration** | Does data flow in and out properly, fitting security, operations, deployment, and cost? | Business-flow PoC, data contracts, dependency map, migration plan |

These three layers depend on one another. A driver with automatic retries that emits no retry metrics makes abnormal latency very hard to explain. Observability tools showing only server metrics without tying back to application requests struggle to separate network failures, pool exhaustion, and slow queries. A CDC connector can move data yet still cause duplicate events or out-of-order delivery if consumption ignores actual delivery guarantees.

A sound decision flow:

```mermaid
flowchart TD
    A["Business requirements and current architecture"] --> B["Mandatory security, consistency, and integration gates"]
    B --> C["Shortlist backends and drivers"]
    C --> D["PoC with representative queries and data"]
    D --> E["Test faults, load, and observability signals"]
    E --> F["Test real integration with dependent systems"]
    F --> G{"Passes mandatory conditions?"}
    G -->|No| H["Reject or redesign option"]
    G -->|Yes| I["Score cost and operability"]
    I --> J["Decision and rollout/migration plan"]
```

## 2. Lock Requirements Before Comparing Tools

Before opening driver docs, describe what the application actually does with data.

### 2.1. Data Access Contract

Suppose a product management service has these operations:

1. `GET /products/{id}`: key-based read needing fast response.
2. `GET /products?category=...`: filtering and pagination with conditions that may evolve.
3. `PATCH /products/{id}/stock`: conditional update to prevent negative inventory.
4. `POST /products`: prevent duplicate creation by business key.
5. `GET /products/changes`: emit update events to search or analytics systems.

Architectural questions from this contract:

- Is the data document, key-value, wide-column, or graph? Do we need flexible queries outside the primary key?
- Must reads immediately reflect just-committed writes? Are stale reads acceptable on certain endpoints?
- Is single-record update enough, or do we need multi-record transactions?
- Does data grow by record count, individual record size, or queries per second?
- Is load evenly spread or concentrated on a few hot keys?
- Where does the authoritative source (*system of record*) live? Can replicas/caches be rebuilt?
- When the service hits a timeout, how do we verify whether a command committed and retry safely?

Do not treat "supports JSON" as proof that every document backend fits. Two products supporting the same payload format can differ dramatically in indexing, querying, conditional updates, transactions, and partitioning.

### 2.2. Mandatory Conditions vs Trade-Off Criteria

Distinguish:

| Category | Example |
|---|---|
| **Mandatory** | Runtime-compatible Java client, TLS, permitted auth mechanism, duplicate/conditional update protection, backup and restorable |
| **Business commitment** | Zero loss of acknowledged records at chosen durability; API freshness met; no out-of-contract duplicate events |
| **Performance target** | p95 under approved threshold at expected load; error rate and operating cost within limits |
| **Preference** | Ergonomic API, team familiarity, ready framework integration, low upgrade effort |

An option failing a mandatory condition must never "compensate" with a fast benchmark or low storage fee.

## 3. How Does a Driver Differ from a Data Access Framework?

An **official driver** implements the datastore wire protocol, encodes requests/responses, manages connections, topology, authentication, and product-specific error handling. A **client SDK** can be broader than a driver: including request builders, retry policies, credential providers, and service management APIs. A **data access framework** adds object mapping, repositories, transaction/exception abstractions, or DI/lifecycle integration.

A typical Java/Spring flow:

```mermaid
flowchart TD
    A["Controller / Consumer"] --> B["Domain Service"]
    B --> C["Application Repository / Adapter"]
    C --> D["Spring Data / Enhanced Client / Low-level SDK"]
    D --> E["Driver / HTTP Client / Connection pool"]
    E --> F[("NoSQL cluster or managed service")]
    B --> G["Metrics and tracing API"]
    E --> H["Driver telemetry"]
    F --> I["Database monitoring"]
```

Not every NoSQL system has all these layers or uses the same protocol. Redis uses a command protocol and client libraries; the DynamoDB Java SDK works primarily over HTTPS service APIs; MongoDB and Cassandra have topology-aware drivers; Spring Data adds repository/template programming models for several datastores.

Abstraction layers accelerate development, yet if they hide foundational concepts like partition keys, consistency levels, transaction limits, or read preferences, the app becomes easy to write yet hard to make correct.

## 4. Comparing Common Java Client Choices

The following table provides a **starting point**, not an implication that one driver is best for every system. When choosing for real, verify version-specific docs matching your Java runtime, framework, and target service.

| Backend / Purpose | Driver, SDK, or Integration Layer | Primary Programming Style | Points Requiring Deep Evaluation |
|---|---|---|---|
| **MongoDB** — document store | MongoDB Java Sync Driver | Blocking, direct API | Sessions, transactions, codecs, read/write concern, pool, server selection |
| **MongoDB** — reactive flows | MongoDB Reactive Streams Driver; Spring Data MongoDB Reactive | Non-blocking publisher/reactive | Genuine reactive need, backpressure, context propagation, callback/error handling |
| **MongoDB** in Spring | Spring Data MongoDB / `MongoTemplate` / repository | Document mapping, repositories and templates | `_id` mapping, optimistic locking, specific queries/indexes, transaction boundaries |
| **DynamoDB** — managed key-value/document | AWS SDK for Java v2 `DynamoDbClient` / `DynamoDbAsyncClient` | Sync or async | Credential chain, region, retries/throttling, conditional writes, pagination |
| **DynamoDB** with Java objects | DynamoDB Enhanced Client | Item and expression mapping | Partition/sort key design, type mapping, degree of native API control |
| **Redis** — cache/key-value | Lettuce or Jedis; Spring Data Redis on appropriate client | Sync/async/reactive per library | Pool/multiplexing, Redis Cluster, timeouts, scripts, pipelines, serializers, failover |
| **Apache Cassandra** — wide-column | Apache Cassandra Java Driver; Spring Data Cassandra where fitting | Sync/async, query-driven statements | Session lifecycle, prepared statements, consistency levels, routing keys, paging |

Library names and lifecycles evolve over time; upgrades should rely on **version-specific documentation/release notes**, not driver names alone. Add "actively maintained and receiving security patches" when finalizing the shortlist.

### 4.1. Blocking vs Reactive Drivers

| Criterion | Blocking / Synchronous | Asynchronous / Reactive |
|---|---|---|
| Execution model | Calling thread waits for I/O completion | Returns future/publisher; callback when result is ready |
| Best suited for | Simple services, sufficient request threads, sequential flows | High concurrent I/O, architecture already async/reactive end-to-end |
| Error handling | `try/catch`, clear exceptions on call stack | Future failure, terminal signals, context and cancellation |
| Common bottlenecks | Exhausted request threads or connection pools | Unbounded queues, missing backpressure, blocked callbacks |
| Testing | Easy to write sequentially | Must test timeouts, cancellation, subscription, and context |

Reactive **does not automatically make database queries faster**. Actual gains depend on concurrency, network round trips, pooling mechanics, how the pipeline is written, and server capacity. If a service uses Spring MVC with modest concurrent I/O, adding reactive may just add complexity. If a service uses WebFlux, calling a blocking driver directly on the event loop can stall the entire app; pick a non-blocking client or isolate blocking work onto a dedicated scheduler.

### 4.2. Low-Level Driver or Framework?

**Low-level drivers** shine when you need direct access to new features, specialized commands, fine-grained tuning, or predictable performance. In return, the team owns more mapping, validation, and repository boilerplate.

**Spring Data / Enhanced Client** cut boilerplate and integrate object mapping, dependency injection, and familiar abstractions. In return, you must understand the exact commands the mapping layer emits—especially for pagination, optimistic locking, transactions, batches, and TTL.

A common choice is using repository abstractions for simple CRUD and direct-command adapters for workflows needing conditional updates or bulk access. Keep conditional logic in the database rather than replacing it with unconditional `find()` then `save()` merely to fit a repository API.

## 5. Driver Capability Verification Matrix

Instead of merely asking "does it support MongoDB/DynamoDB?", verify each capability and prove it with real operations.

| Capability | Technical Question | Verification Test |
|---|---|---|
| Compatibility | Supports Java, Spring Boot, and server/API versions in use? | Build minimal app, connect to test env, run CRUD |
| Authentication | TLS, IAM/roles, credential rotation, secret manager? | Rotate credentials/roles in sandbox, verify reconnect |
| Connections | Pool size, idle timeout, topology discovery, server selection? | Cap pool, burst concurrency, measure wait time |
| Serialization | JSON/BSON/item mapping, dates, decimals, enums, nulls, polymorphism? | Round-trip boundary data and legacy schema compatibility |
| Queries | Projections, pagination, batches, index hints, prepared requests? | Query under realistic load, inspect emitted requests |
| Concurrency | Conditional updates, optimistic locking, atomic ops? | Race two requests for one key; zero lost updates |
| Transactions | Sessions, isolation, retries, unknown commit outcomes? | Fault injection before/after commit in supported env |
| Retries | Retryable error classification, backoff, jitter, deadlines? | Simulate throttles/timeouts, count attempts and side effects |
| Async | Threading, cancellation, backpressure, context? | Concurrent load and mid-flight request cancellation |
| Observability | Callbacks/listeners, metrics, trace instrumentation? | Trace one request to DB and observe wait times |
| Packaging | Dependency conflicts, app footprint, native/AOT if needed? | Build, dependency scan, smoke test in target env |
| Support | Release cadence, API stability, migration guides? | Pin chosen release and rehearse upgrade path |

### 5.1. Retry Behavior Is an Especially Critical Criterion

Retries can occur at multiple layers:

```text
API Gateway retry
   ↓
Service retry
   ↓
Driver/SDK retry
   ↓
Database/storage retry or internal failover
```

If each layer independently retries up to three times, one request can trigger far more attempts than developers expect. Actual amplification depends on retry conditions and coordination, yet **stacked retries** can turn a brief blip into a traffic spike.

Assign retry ownership per error class with an overall deadline, backoff, concurrency limits, and idempotency identifiers. Clearly distinguish **business condition failed / duplicate key** (usually a domain outcome) from **throttling / transient network errors** (retryable). A timeout after sending a command may mean an unknown commit outcome; never assume "not written".

### 5.2. Codecs and Data Types Are Integration Concerns

Do not test only strings and small integers. Frequent pitfalls:

- Monetary decimals: `BigDecimal`, Decimal128, or the service's exact numeric representation; never silently convert to `double`.
- Timestamps: timezones, UTC, milli/micro/nanosecond precision, and serialized format.
- ID keys: `ObjectId`, UUID, strings, composite keys; compatibility between old and new services.
- New enums/states: can older service code safely read an unknown enum value?
- `null` vs missing field: do queries and updates share identical semantics?
- Large documents and batches: backend request-size, item-count, and transaction caps.
- Ordering, pagination, and tokens: do cursors stay stable while data mutates?

Every team should maintain round-trip read/write fixtures across versions, especially when multiple service versions run concurrently during rollouts.

## 6. Java Example: Storage Adapter and Conditional Update

Suppose a Spring Boot app needs to adjust product inventory while isolating domain logic from MongoDB's specific API.

```java
public interface ProductInventoryStore {
    boolean reserve(String sku, int quantity, long expectedVersion);
}
```

An implementation using the MongoDB Java Sync Driver:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.springframework.stereotype.Repository;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

@Repository
public final class MongoProductInventoryStore implements ProductInventoryStore {

    private final MongoCollection<Document> products;

    public MongoProductInventoryStore(MongoDatabase database) {
        this.products = database.getCollection("products");
    }

    @Override
    public boolean reserve(String sku, int quantity, long expectedVersion) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be > 0");
        }

        UpdateResult result = products.updateOne(
                and(eq("_id", sku),
                    eq("version", expectedVersion),
                    gte("available", quantity)),
                combine(inc("available", -quantity),
                        inc("version", 1L)));

        return result.getMatchedCount() == 1;
    }
}
```

This snippet assumes a configured `MongoDatabase` bean in the application. Returning `false` means the write **did not match the condition**, including stale version, insufficient stock, or missing SKU. The app may re-read to explain why, yet must never treat `false` as a network failure and blindly retry.

An adapter is a clean boundary for adding business-level telemetry, though you should not force every backend into one generic "universal CRUD" if it hides partitioning, transactions, or consistency. When swapping backends, re-test **business behavior and consistency guarantees**, not merely the interface implementation.

## 7. Observability Tools: Separating App and Datastore Signals

"Observable" means the engineering team can deduce what is going wrong from collected signals without restarting the system to reproduce bugs. Three primary signal types:

| Signal | What It Measures | What It Cannot Conclude Alone |
|---|---|---|
| **Metrics** | Rates, latency distributions, error rates, pools, retries, resources | Root cause of a specific failing request |
| **Distributed traces** | Request path across API, service, DB, queue; per-step duration | System-wide rates if sampling is very low |
| **Structured logs** | Exceptions, state transitions, request/run IDs, diagnostic context | Quantitative trends without standardization and aggregation |

Combine metrics to detect, traces to localize, and logs to explain failures. Using all three does not mean logging every query body or key value.

### 7.1. Four Places to Instrument Telemetry

```mermaid
flowchart LR
    U["Client"] --> A["API / Domain Service"]
    A --> B["Driver / SDK"]
    B --> C[("NoSQL Database")]
    A --> Q["Queue / Search / Reporting"]
    A -. "API metrics + trace" .-> O["Telemetry backend"]
    B -. "Pool, retries, command duration" .-> O
    C -. "Server health, replication, quota" .-> O
    Q -. "Lag, failures" .-> O
```

Measuring at the application layer captures business requests, while measuring at the driver distinguishes:

- Did the API spend 800 ms in business logic?
- Did it wait 500 ms to acquire a connection from the pool?
- Did server selection / node routing take long?
- Did a DB command take 20 ms yet get retried several times?
- Did the DB server take 5 ms while most time sat in the network?

Looking only at server-side "query execution time" misses connection pools, DNS, serialization, network, retries, and client-side result processing.

### 7.2. Minimum Metrics Set

| Group | Metrics | Purpose |
|---|---|---|
| API | RPS, error rate, p50/p95/p99, in-flight | See user impact |
| Driver | Operation duration, success/error, retry attempts | Know how long backend calls take and why they slow |
| Pool | Active/idle connections, waiting, acquire timeouts | Catch request storms and connection bottlenecks |
| Query | Slow queries, scanned/returned ratio, index usage | Spot inefficient queries |
| Database | CPU, memory, disk I/O, storage capacity, connections | See resource saturation |
| Distributed | Replication lag, elections/failovers, unavailable partitions | Separate local issues from cluster-wide faults |
| Managed service | Throttled requests, consumed capacity, quota errors | Detect service limits or partition design issues |
| Integration | CDC lag, outbox backlog, consumer retries, dead-letter count | Identify stalled sync pipelines |

Not every driver emits all of these metrics out of the box. Evaluations must record **actual sources**, which API or exporter provides them, update lag, units, and access restrictions.

### 7.3. Tools in the Java Ecosystem

- **Micrometer:** metrics instrumentation API in Java apps; typically paired with Spring Boot Actuator and an appropriate registry (such as Prometheus).
- **OpenTelemetry:** standard for instrumenting/propagating traces and metrics; usable via Java agent or manual instrumentation depending on library and version.
- **Prometheus / Grafana:** time-series collection, querying, and visualization; alert rules should track SLOs.
- **Structured logging:** JSON logs carrying trace ID, service, operation, and error category; must mask sensitive fields.
- **Database-native monitoring:** tools, dashboards, and profilers supplied by each database or cloud provider.

What to verify in a PoC is **whether instrumentation actually emits signals for your exact driver/version**. Never assume a Java agent automatically captures every connection-pool gauge or database command; inspect real spans/metrics and add adapter instrumentation where gaps exist.

### 7.4. Micrometer Example at the Adapter Boundary

Timing a business operation right at the data access layer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class MeasuredInventoryStore implements ProductInventoryStore {
    private final ProductInventoryStore delegate;
    private final MeterRegistry registry;

    public MeasuredInventoryStore(
            ProductInventoryStore delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public boolean reserve(String sku, int quantity, long version) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            boolean reserved = delegate.reserve(sku, quantity, version);
            outcome = reserved ? "accepted" : "condition_failed";
            return reserved;
        } finally {
            Timer timer = Timer.builder("app.nosql.operation.duration")
                    .description("Inventory access operation duration")
                    .tag("operation", "reserve")
                    .tag("outcome", outcome)
                    .register(registry);
            sample.stop(timer);
        }
    }
}
```

This example measures *end-to-end* duration of `reserve`. It does not separate pool wait from query execution; add driver-level metrics for root-cause investigation. If the app already has auto-instrumentation at the same boundary, avoid recording redundant metrics serving the same purpose.

**Never put `sku`, `customerId`, `requestId`, or raw query text into metric tags.** Those values explode time-series cardinality (*high cardinality*), drive up cost, and risk leaking private data. Use bounded-domain tags such as `operation`, `backend`, `outcome`, `error_class`, and `service`.

## 8. Comparing Observability Tools by Backend

| Backend | Native Signals / Common Integrations | Scenarios to Verify |
|---|---|---|
| MongoDB | Driver command monitoring, connection pool events, server metrics, database profiler/slow query log, managed monitoring tools | Server selection, elections, slow queries, indexes, connection pools, replication lag |
| DynamoDB | AWS SDK metrics/instrumentation, CloudWatch metrics/logs, and app-side tracing | Throttling, consumed capacity, hot partition keys, retries, conditional check failures |
| Redis | Client events, Redis `INFO`, `SLOWLOG`, `LATENCY`, and exporters/managed metrics | Cache hit/miss, reconnects, evictions, memory pressure, command latency |
| Cassandra | Driver metrics, JMX/`nodetool` or exporters, cluster monitoring | Coordinator latency, pending compactions, tombstones, read/write timeouts, repairs, and consistency |

This list does not imply every managed service exposes full admin commands or profilers. The PoC must verify access permissions and metric retention costs in the target deployment environment.

### 8.1. Intentional Observability Drills

Trigger at least three events in a test environment:

1. **Slow query:** run a small workload with a known expensive query; verify dashboards show latency rising and pinpoint the corresponding operation.
2. **Timeout/reconnect:** make a test endpoint temporarily unreachable; verify driver metrics record errors/attempts and traces identify affected requests.
3. **Conditional conflict/throttling:** trigger an expected error class; verify logs and metrics separate business conflicts from infrastructure faults.

After each drill, operators must be able to answer: "when did it start, how many requests were affected, which layer caused it, and has it recovered?". If not, the option's observability score is deficient even if the database aced benchmarks.

### 8.2. Tracing and Sensitive Data Boundaries

Traces may record service names, operation types, durations, and error codes. For statements/queries, consider disabling or sanitizing literals, credentials, and payloads. Never record access tokens, connection strings with passwords, user document contents, or payment data inside spans.

In async/reactive pipelines, verify trace context propagates across callbacks, schedulers, HTTP clients, and queues. A trace broken into fragments can misattribute DB latency to another service. Sampling rules must also preserve enough traces of rare errors without flooding the observability backend with full payloads.

## 9. Integrating into Existing Systems: Evaluate the Real Path

An application diagram might look like:

```mermaid
flowchart LR
    UI["Web / Mobile"] --> API["Spring Boot API"]
    API --> DB[("Primary NoSQL")]
    API --> R[("Redis cache")]
    DB --> CDC["Change stream / CDC / Outbox"]
    CDC --> K["Kafka / Event bus"]
    K --> S["Search index"]
    K --> W["Data warehouse"]
    API --> OT["Metrics / Traces / Logs"]
    DB --> OT
```

When introducing a new datastore, do not test only API CRUD. Test **cache updates, event publishing, duplicate event handling, search, and reporting**.

### 9.1. Integration Capability Matrix

| Existing System Piece | Integration Question | Verification Method |
|---|---|---|
| Java/Spring Boot | Does the driver fit dependency tree, lifecycle, config, and threading model? | Build real app, startup/shutdown, integration tests |
| Auth/Secrets | TLS, IAM, certificate rotation, secret managers, and policies? | Test login, credential rotation, permission revocation |
| Network/Deploy | VPC/network policies, DNS, service discovery, failover endpoints? | Deploy to staging and rehearse reconnects |
| Schema/Data contract | ID formats, timestamps, enums, decimals, and optional fields? | Multi-version payload round-trips |
| Message bus | Reliable event source, deduplication, and ordering guarantees? | Commit, retry, and consumer restart scenarios |
| Cache | How consistent are invalidation/write-through/cache-aside? | Update DB then read cache; invalidation races |
| Search/Analytics | CDC/exports, backfills, and data freshness? | Compare record counts and sync lag |
| Backups/DR | Backups, restores, PITR if needed, recovery permissions? | Restore copy into isolated environment |
| CI/CD | Test fixtures, Docker/Testcontainers, seeds, and automated migrations? | Pipeline runs cleanly independent of local laptops |
| Operations | Runbooks, alerts, incident escalation, and upgrade paths? | Rehearse selected failure scenarios |
| Cost | Infra, requests, I/O, egress, telemetry, and staffing? | Measure on representative workload, build forecast |

### 9.2. Distinguish Technical Connectivity from Data Guarantees

Connecting to Kafka or having an off-the-shelf CDC connector only proves **a pipe exists**. Clarify:

- Are events emitted **before or after commit**? Can the DB succeed while the event fails to publish?
- Can producers and consumers emit/receive duplicates? Where does deduplication live?
- Is event ordering guaranteed across the whole stream, per partition key, or only per aggregate?
- Does re-processing after a consumer crash mutate business outcomes a second time?
- Can historical data be backfilled and caught up with live changes without gaps?
- Can events be replayed or recovered after a downstream outage?

Never promise "system-wide exactly-once" merely because one component advertises a similarly named feature. End-to-end guarantees must be specified per boundary.

### 9.3. Outbox and CDC for Multi-System Sync

If you must write an entity to NoSQL and emit an event, doing two independent operations creates divergence risk:

```text
1. Order write succeeds
2. App crashes before publishing "OrderCreated"
3. DB has the order; search/warehouse never receives the event
```

**Transactional outbox** is one approach: write the entity and an outbox record inside the same transaction *when the datastore supports that atomic boundary*; a worker/CDC reads the outbox and publishes, while consumers process idempotently. Where multi-entity transactions do not fit, pick another pattern such as change streams on the entity itself and thoroughly test resume/replay behavior.

Every choice must be tested across producer crashes, broker outages, duplicate consumer deliveries, and checkpoint recovery. This is a critical integration criterion—often harder to change later than a CRUD API.

## 10. Migration Plan When Changing Datastores or Drivers

**Upgrading a driver** and **replacing a datastore** differ in scope:

- Driver upgrades typically require checking API compatibility, changed default timeouts/retries, serializers, dependency conflicts, TLS, and protocols.
- Datastore replacement may alter key models, queries/indexes, consistency, transactions, data pipelines, operations, and recovery procedures.

### 10.1. Phased Migration Flow

```mermaid
flowchart TD
    A["Capture current workload, schema, data, and constraints"]
      --> B["Design model/index/partition for target"]
    B --> C["PoC driver, telemetry, and integration flows"]
    C --> D["Backfill historical data into target"]
    D --> E["Catch up live changes via CDC/outbox or suited mechanism"]
    E --> F["Shadow-read / result reconciliation"]
    F --> G{"Meets correctness and freshness?"}
    G -->|No| H["Investigate divergence, fix, and re-measure"]
    H --> F
    G -->|Yes| I["Canary reads and/or writes per plan"]
    I --> J["Ramp traffic gradually and observe"]
    J --> K["Cutover with defined rollback point"]
```

Application-level *dual writes* carry the risk of two backends diverging after timeouts/crashes without distributed transactions. If unavoidable, build reconciliation and designate a single authoritative source. CDC/outbox approaches also do not succeed automatically: backfills need explicit checkpoints so concurrent changes during copy are never dropped.

### 10.2. Verifying Data Equivalence

Compare using business-meaningful checks:

- Entity counts per tenant/partition, including deleted/tombstoned records where applicable.
- Hash/checksum samples over canonicalized data after normalizing numeric types, timezones, and field order.
- Query results across keys, filters, sorts, pagination, and authorization.
- Correctness of conditional updates / unique keys under concurrency.
- Logical data relationships across collections/tables.
- Lag from authoritative source to target, unprocessed events, and duplicate counts.

Never compare `COUNT(*)` alone: two stores with identical row counts can still differ in payloads or miss/duplicate distinct keys.

### 10.3. Rollback Plans Must Be Viable

Before cutover, answer:

1. If the new app is turned off, can the old version read data written during the canary?
2. During rollback, which store is authoritative and how are conflicting parallel writes prevented?
3. Will events emitted by the new datastore cause duplicate processing when switching back to the old one?
4. Can indexes, configs, credentials, and CDC flows be restored in the right order?
5. Which metrics trigger rollback: correctness, latency, error rate, lag, cost, or data integrity?

Rollback is only a safe option when the return path has been tested with clear scope and data boundaries.

## 11. Knockout-Gated Scoring Method

Place **mandatory conditions** first, then use weighted scoring to compare remaining candidates.

Illustrative weights for a transactional Java/Spring service that must synchronize data to downstream systems:

| Criterion | Weight | Level 1 Description | Level 5 Description |
|---|---:|---|---|
| Business operation fit | 25% | Lacks mandatory features or needs heavy workarounds | Clear support and passes correctness tests |
| Driver and Java experience | 20% | Hard-to-integrate API, poor error control | Compatible, configurable, well-tested |
| Observability and operations | 20% | Cannot pinpoint root causes of failures | Metrics/traces/logs and rehearsed runbooks |
| Existing system integration | 20% | Complex data pipeline, hard to sync reliably | CDC/outbox, security, CI/CD proven |
| Total cost and risk | 15% | Unpredictable costs, unclear upgrade path | Measured cost, suitable SLA/rollback |
| **Total** | **100%** | | |

With each criterion scored 1 to 5:

\[
\operatorname{Score}=\sum_{i=1}^{n}w_i\,s_i,\qquad \sum_i w_i=1
\]

**Weights are not universal standards.** A caching service may weight recovery and latency higher than transactions. A financial service with strict consistency rules may treat provable data correctness as a *knockout criterion*.

### 11.1. Hypothetical Decision Table Example

Suppose the team evaluates two **architectural options** for a product service:

- **Option A:** MongoDB with Java Sync Driver, Spring Data for basic CRUD, direct adapter for conditional updates.
- **Option B:** DynamoDB with AWS SDK for Java v2 and Enhanced Client, access-pattern item design with appropriate transactions/conditional writes.

The table below uses **hypothetical PoC scores purely to illustrate the math**, not benchmark results or universal claims about either product.

| Criterion | Weight | A (1–5) | B (1–5) |
|---|---:|---:|---:|
| Business fit | 25% | 5 | 4 |
| Driver and Java | 20% | 4 | 4 |
| Observability | 20% | 4 | 4 |
| Existing system integration | 20% | 5 | 3 |
| Cost and risk | 15% | 3 | 4 |
| **Weighted score** | **100%** | **4.30** | **3.80** |

Computed as \(0.25\times5 + 0.20\times4 + 0.20\times4 + 0.20\times5 + 0.15\times3=4.30\) for Option A. Never conclude A beats B in a real environment without concrete workload results, costs, and mandatory gates.

Score **evidence confidence** too: "stated in docs" differs from "proven on production version", which differs from "tested with fault injection in staging".

### 11.2. Evaluation Sheet Template

```yaml
candidate:
  backend: mongodb
  client: java-sync-driver
  framework: spring-data-mongodb
  target_runtime: "Java and Spring Boot per project baseline"
mandatory_gates:
  tls_and_auth: PENDING
  conditional_update: PENDING
  backup_restore: PENDING
  compatibility: PENDING
criteria:
  - name: application_access_patterns
    weight: 0.25
    score: null
    evidence: []
  - name: driver_integration
    weight: 0.20
    score: null
    evidence: []
  - name: observability
    weight: 0.20
    score: null
    evidence: []
  - name: existing_system_integration
    weight: 0.20
    score: null
    evidence: []
  - name: cost_and_risk
    weight: 0.15
    score: null
    evidence: []
decision: PENDING
risks: []
owner: "application-team"
```

This template is merely a structured record. Never flip `PENDING` to passing just because a few benchmarks ran.

## 12. Designing a PoC for Fair Comparison

A solid PoC holds **the same business contract**, data, and controlled environment constant. Do not force every backend into an identical query API: an access pattern may need an index in MongoDB, a partition/sort key in DynamoDB, or a dedicated query table in Cassandra.

### 12.1. Representative Workload

| Operation Group | Example | What to Observe |
|---|---|---|
| Key-based read | `findById` | p50/p95/p99, request/call count, read consistency |
| Filtered & paged read | By category, sorted by date | Query plan, scanned items, token/scroll behavior |
| Single-item write | Create/update product | Latency, write concern/durability |
| Conditional write | Decrement stock if sufficient | Race correctness, conflict rate |
| Batch | Read/write item batch with failure retries | Partial success, throughput efficiency |
| Varying payload sizes | Small, medium, large up to business cap | Serialization, network, memory |
| Hot keys / skew | Many clients hitting one key group | Throttling, contention, pool wait |
| Transient faults | Throttles, connection resets, env-appropriate failovers | Retry amplification, recovery, commit state |
| Event integration | Write DB then read downstream | Lag, duplicates, missed events, recovery |

Test multiple load tiers: light runs for correctness, normal load, projected peak, and a time-bounded soak. Record both achieved throughput **and** latency/cost at the same service quality; max requests/s as the system starts failing is meaningless if the SLO requires p95 under a committed threshold.

### 12.2. Keeping Comparisons Meaningful

- Identical dataset sizes and distributions, read/write ratios, hot keys, payloads, and run durations.
- Index/partition models must be sensibly optimized per backend, while recording modeling effort and constraints.
- Match consistency and durability to **the same business contract**, rather than equating identically named config flags.
- Separate warm-up, cold start, steady-state, and recovery; never mix results.
- Pin pool sizes, thread counts, retries, timeouts, and concurrency limits; document all values.
- Monitor app, database, and network resources—not just client latency.
- Pin driver, SDK, framework, JVM, cluster/topology, and deployment config versions.
- For cloud services, measure request/capacity, storage, networking, egress, metrics retention, and operating costs.

Run PoCs on authorized test resources and datasets; never inject stress or faults onto shared clusters outside approved scope.

### 12.3. PoC Report Template

```text
Candidate: <backend + driver + framework>
Runtime:   <Java / Spring Boot / SDK versions>
Topology:  <cluster, region, AZ, replica or partition layout>
Dataset:   <item count, average size, key distribution>

Operation: conditional stock update
Concurrency: <N>
Offered load: <RPS>
Accepted throughput: <RPS>
p50/p95/p99: <ms>
Conflict rate: <%>
Timeout rate: <%>
Retry attempts/request: <distribution>
Pool wait p95: <ms>
CPU/memory/storage/network: <measurements>
Invariant: stock >= 0; accepted updates match stock delta

Observability:
  Trace from HTTP to DB: PASS/FAIL
  Distinguishes conflicts vs timeouts: PASS/FAIL
  Dashboards for pools, retries, slow ops: PASS/FAIL
  Partition/replication monitoring: PASS/FAIL

Integration:
  CDC/outbox duplicate handling: PASS/FAIL
  Auth/secret rotation: PASS/FAIL
  Backup/restore rehearsal: PASS/FAIL
  Cost estimate: <method and assumptions>

Decision: ACCEPT / REJECT / NEEDS_MORE_EVIDENCE
```

## 13. Complete Evaluation Scenario

Suppose an organization runs Java/Spring Boot, PostgreSQL for core transactions, Redis for caching, Kafka for events, and Prometheus/Grafana for monitoring. The team wants to add a NoSQL store for product profiles with flexible attributes.

### Step 1: Define the New Datastore's Role

Ask first: will NoSQL be the **system of record** for product profiles or only a read model? If PostgreSQL stays the source of truth and NoSQL serves read queries only, transaction and rollback requirements differ substantially. If NoSQL becomes the source of truth, verify backup/restore, update correctness, and event pipelines.

### Step 2: Build a Viable Shortlist

Example shortlist:

- MongoDB + Java Sync Driver / Spring Data for flexible profiles and document queries.
- DynamoDB + AWS SDK for Java v2 if access patterns fit key design and infrastructure already uses AWS services.

Do not include Redis as a primary source-of-truth candidate for the same requirement merely because it can store JSON/strings. Shortlisting must stem from operations and durability, not product familiarity.

### Step 3: Verify API and Correctness

Write shared application tests: create profile, read by ID, versioned update, duplicate prevention, pagination, and concurrent updates. Each backend's adapter implements these using appropriate native mechanisms. Compare outcomes against identical business invariants.

### Step 4: Verify Telemetry

Trigger a slow query and a timeout in the test environment, tracing from API through driver to database. Verify dashboards catch connection-pool waits, retries, and hot partitions. Record which signals must be manually instrumented.

### Step 5: Verify Integration

Publish `ProductUpdated` events to Kafka and update the search index. Simulate consumer restarts and event replays; verify search holds only the latest state per versioning policy. Test secret rotation, backup/restore, rolling updates, and inter-service data contracts.

### Step 6: Score and Decide

Eliminate any option failing mandatory conditions, then score using PoC evidence, migration effort, operational readiness, and total cost. The outcome might be picking one backend—or keeping PostgreSQL and adding a narrow NoSQL read model if changing the system of record does not yet justify the risk.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Choosing from simple read/write benchmarks | Ignores real queries, conflicts, network, and retries | Use representative workloads and SLOs |
| Asking only whether the driver connects | Misses pool, schema, failover, and transaction bugs | Verify every capability and fault scenario |
| Assuming reactive is always faster | Adds complexity; risks blocking event loops or missing backpressure | Pick by architecture and concurrency measurements |
| Letting frameworks hide all DB traits | Poor queries, lost atomicity on updates | Keep native mechanisms in critical adapters |
| Trusting auto-instrumentation unverified | Missing spans/metrics during real incidents | Inject intentional faults and verify emitted signals |
| Putting user IDs/document keys in metric tags | Cardinality explosion, cost/privacy risks | Use bounded tags and controlled traces/logs |
| Monitoring only the DB server | Blind to pool waits, retries, network, and HTTP impact | Combine app, driver, and DB telemetry |
| Assuming CDC equals accurate sync | Duplicate/lost or out-of-order events | Define checkpoints, idempotency, and reconciliation |
| Dual writes without divergence handling | Backends drift after failures | Pick one authority and design reconciliation/rollback |
| Scoring before setting mandatory gates | Weak guarantees masked by speed points | Gate first, score second |
| Omitting telemetry, egress, migration costs | Underestimated total cost | Measure TCO from real workload and operations |
| Ignoring driver upgrade paths | Security exposure and dependency lock-in | Pin versions, assign owners, test upgrades periodically |

## 15. Practice Lab: Building a Decision Matrix for a Java Service

**Prompt:** Build a service storing product profiles with attributes varying by category. It runs on Spring Boot with Redis cache, Kafka event bus, and shared metrics/traces. It must support ID lookups, category filtering, conditional updates, and syncing updates to a search index.

Complete the following:

1. Write the data contract: access patterns, consistency levels, record counts, hot keys, write/read ratios, and SLOs.
2. Pick **two viable backend + driver options**; for each, specify client type, blocking/async model, mapping, timeouts, retries, and transactions/conditional writes.
3. Write integration tests for CRUD, concurrent updates, duplicate creation, pagination, boundary payloads, and timeouts around commit.
4. Trace telemetry from HTTP request to datastore; list at least five metrics, one expected trace, and three alert conditions.
5. Test the `ProductUpdated` pipeline to Kafka/search, including duplicate events, consumer restarts, and sync-lag checks.
6. Plan backfill, shadow reads, canary, cutover, and rollback if the new datastore replaces an existing system.
7. Build a weighted scorecard, knockout conditions, and evidence per score; clearly mark any areas lacking data.

**Acceptance criteria for the lab:** you can prove business correctness under concurrency and retries, diagnose why the DB slowed down, sync data to downstream systems without dropping consistency conditions, and estimate cost and operational effort for each option. Only when all three pillars—**driver – observability – integration**—have solid evidence is a NoSQL choice ready to enter an existing production system.
