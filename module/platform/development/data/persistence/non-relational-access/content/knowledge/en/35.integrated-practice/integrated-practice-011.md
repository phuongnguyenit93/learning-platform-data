# Integration Testing, Load Testing, and Access Metrics Monitoring

A product read endpoint can pass manual checks yet still lose updates under concurrent writes, exhaust connection pools under load, or serve stale cache values. Evaluating a NoSQL access layer requires testing data contracts, concurrency behavior, and metrics simultaneously under realistic traffic.

This lab in module DATA_PERSISTENCE_NON_RELATIONAL_ACCESS establishes a workflow for Java applications using MongoDB, Redis, Cassandra, or Neo4j. You do not need all four engines behind one endpoint. Pick the backend your application actually uses, follow the same verification principles, and layer in specifics for document, key-value, wide-column, or graph stores.

Deliverables are an integration test suite, a load scenario with clear contracts, and metric interpretation explaining observed behavior. Never treat "zero exceptions" or "low CPU" as proof the system meets requirements.

## 1. Define What to Prove Before Running Tools

Separate three distinct questions:

| Question | Primary verification | Example |
|---|---|---|
| Is data correct? | Invariant-driven integration tests | Only one update succeeds from the same version |
| How much load can it sustain? | Load tests with representative traffic and data | 50 reads/s for 3 minutes stays within p95 targets |
| When slow or failing, where is the bottleneck? | Correlated metrics, logs, and traces across the same window | Pool wait time rises alongside p99 |

Load tests never replace correctness tests. Conversely, passing JUnit suites never proves throughput under contention. Keep them aligned: identical app version, access settings, data types, and consistency rules.

### Lab Application Contract

Assume two read endpoints:

- `GET /products/{id}`: returns HTTP 200 with a product matching the requested `id`.
- `GET /products?category=accessories&page=0&size=20`: returns HTTP 200 with an `items` array of at most 20 elements in defined order.

If caching is enabled, the primary backend is the product source and Redis caches reads. When testing Cassandra or Neo4j for another access pattern, adapt endpoints and contracts to match; never test one catalog read and generalize to all query types.

These thresholds are illustrative lab assumptions, not measured numbers or universal standards:

| Metric | Illustrative target |
|---|---:|
| Measurement phase rate | 50 reads/s |
| Measurement duration | 3 minutes post warm-up |
| HTTP error rate | Under 0.1% |
| Contract violation rate | Under 0.1% |
| Detail read p95 | Under 200 ms |
| Detail read p99 | Under 500 ms |
| List read p95 | Under 300 ms |
| List read p99 | Under 800 ms |
| Dropped iterations due to VU starvation | 0 |

In real services, certain data corruptions must target zero errors. Error thresholds here illustrate load benchmarks and never excuse returning wrong products or losing updates.

## 2. Build a Reproducible Test Environment

Integration tests must exercise real adapters and drivers. Mocks validate unit logic yet cannot prove BSON decimal types, Redis key expiration, Cassandra consistency levels, or Neo4j relationship rollbacks.

Use ephemeral containers, Testcontainers, or dedicated test environments. Align Testcontainers and driver versions with your project rather than mixing config across incompatible versions.

Before every run, record:

- App commit, JDK, driver, and framework versions.
- Server version plus image digest or deployment build ID.
- Topology, replication, sharding if any, consistency, and timeouts.
- CPU, RAM, disk, container limits, and network placement of app, DB, and load generator.
- Record counts, document/value sizes, edge counts, key distributions, and indexes.
- Seeding method, test namespaces, and cache state.
- Scenario parameters, iteration counts, and measurement start/end timestamps.

Use run-scoped database names, key prefixes, or test tenants. Grant test credentials least-privilege access inside that scope. Clean up only resources created by that run; never run sweeping wipes across shared environments.

### Topology Must Match What You Claim to Verify

| Backend | What a minimal setup checks | What cannot be inferred from it alone |
|---|---|---|
| Single-node MongoDB | Mapping, indexes, basic CRUD | Multi-node fault tolerance or quorum behavior on node loss |
| Lab MongoDB replica set | Replica-set features, transactions per config | High availability if running only one member |
| Standalone Redis | TTLs, value formats, single-instance atomics | Failover, replication write loss, multi-shard routing |
| Single-node Cassandra | CQL, schema, partition queries | Fault tolerance and meaningful `LOCAL_QUORUM` across replicas |
| Single-instance Neo4j | Cypher, constraints, transactions, graph model | Cluster routing and causal read-after-write across members |

For instance, `LOCAL_QUORUM` at replication factor 1 does not model a three-replica cluster losing a replica. Connection string flags never conjure topology by themselves.

Verify readiness via real connections and a lightweight probe operation, not merely open TCP ports. Wait until schemas, indexes, or migrations complete before seeding and measuring. Measuring reads while indexes build answers a completely different question.

## 3. Design Integration Tests Around Invariants

Start with a small yet meaningful suite:

| Category | Data or action | Assertion required |
|---|---|---|
| Round-trip | Write and read money, timestamps, IDs | Types and precision match contract |
| Uniqueness | Two creates with same business key | Never two records with same identity |
| Contention | Two updates from identical version | No silent overwrite |
| Not found | Valid key absent from store | Missing result distinguished from connection errors |
| Pagination | Multiple items sharing sort key | Deterministic tie-breaker ordering |
| Input bounds | Page size, line counts, payload length | Rejected before running oversized queries |
| Transactions | Inject failure mid-multi-step operation | No partial writes outside contract |
| Replayed commands | Resend fixed command ID | Honors idempotency or reports conflict clearly |
| Connection faults | Refused connection or controlled timeout | Never returns fake business success |

Never verify behavior simply by calling a method and asserting a mock was invoked. Integration tests must observe real persisted state or outcomes distinguishing valid behavior from bugs.

### Choose Bug-Exposing Test Data

For products, seed two records sharing identical `updatedAt` to verify secondary sort keys. For graphs, have one customer buy the same candidate across two orders to catch path-multiplication bugs. For Cassandra, seed at least two partitions to catch accidental cross-partition leaks. For caches, test one populated key and one absent key to distinguish hits from misses.

Isolate namespaces or data per test. Never depend on execution order between tests. When running tests in parallel, isolate resource names, seed data, and cleanup hooks.

## 4. JUnit Example: SKU Uniqueness and Conditional Updates in MongoDB

This example uses the synchronous MongoDB Java Driver and JUnit 5. It verifies real store semantics: unique indexes and versioned compare-and-set. This checks the driver/database contract; in projects, pair it with tests invoking your real adapter or API to prove app code supplies those conditions.

Provide `IT_MONGO_URI` pointing to a test MongoDB instance via environment variables. Scope credentials to the test database. Each test class creates a randomized database and drops only what it created.

```java
import com.mongodb.MongoWriteException;
import com.mongodb.WriteConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.IndexOptions;
import org.bson.Document;
import org.bson.types.ObjectId;
import org.junit.jupiter.api.*;

import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Indexes.ascending;
import static com.mongodb.client.model.Updates.*;
import static org.junit.jupiter.api.Assertions.*;

class MongoProductContractIT {
    private static MongoClient client;
    private static MongoDatabase database;
    private MongoCollection<Document> products;

    @BeforeAll
    static void connect() {
        String uri = System.getenv("IT_MONGO_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("IT_MONGO_URI is required");
        }
        String name = "it_catalog_"
            + UUID.randomUUID().toString().replace("-", "");
        client = MongoClients.create(uri);
        database = client.getDatabase(name)
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadPreference(ReadPreference.primary());
        database.runCommand(new Document("ping", 1));
    }

    @BeforeEach
    void prepareCollection() {
        products = database.getCollection(
            "products_" + UUID.randomUUID().toString().replace("-", ""));
        products.createIndex(
            ascending("sku"), new IndexOptions().unique(true));
    }

    @AfterAll
    static void close() {
        try {
            if (database != null) {
                database.drop();
            }
        } finally {
            if (client != null) {
                client.close();
            }
        }
    }

    @Test
    void duplicateSkuDoesNotCreateAnotherProduct() {
        products.insertOne(new Document("sku", "KB-001")
            .append("name", "Original"));

        MongoWriteException failure = assertThrows(
            MongoWriteException.class,
            () -> products.insertOne(new Document("sku", "KB-001")
                .append("name", "Duplicate"))
        );

        assertEquals(11000, failure.getError().getCode());
        assertEquals(1, products.countDocuments(eq("sku", "KB-001")));
        assertEquals("Original",
            products.find(eq("sku", "KB-001")).first().getString("name"));
    }

    @Test
    void onlyOneWriterCanUpdateTheSameVersion() throws Exception {
        ObjectId id = new ObjectId();
        products.insertOne(new Document("_id", id)
            .append("sku", "KB-002")
            .append("name", "Before")
            .append("version", 0L));

        CountDownLatch start = new CountDownLatch(1);
        var executor = Executors.newFixedThreadPool(2);

        Callable<Long> writerA = () -> {
            start.await();
            return products.updateOne(
                and(eq("_id", id), eq("version", 0L)),
                combine(set("name", "A"), inc("version", 1L))
            ).getMatchedCount();
        };
        Callable<Long> writerB = () -> {
            start.await();
            return products.updateOne(
                and(eq("_id", id), eq("version", 0L)),
                combine(set("name", "B"), inc("version", 1L))
            ).getMatchedCount();
        };

        try {
            var a = executor.submit(writerA);
            var b = executor.submit(writerB);
            start.countDown();

            long accepted = a.get(10, TimeUnit.SECONDS)
                + b.get(10, TimeUnit.SECONDS);
            assertEquals(1L, accepted);

            Document stored = products.find(eq("_id", id)).first();
            assertNotNull(stored);
            assertEquals(1L, stored.getLong("version").longValue());
            assertTrue(
                "A".equals(stored.getString("name"))
                    || "B".equals(stored.getString("name"))
            );
        } finally {
            executor.shutdownNow();
        }
    }
}
```

`CountDownLatch` releases both tasks concurrently, though it cannot force exact nanosecond arrival at the server. The test remains valid: regardless of scheduling order, only one `version=0` filter matches and final version becomes 1.

Do not insist writer A must win. Asserting `name == "A"` turns OS thread scheduling into a flaky pass condition. The 10-second `Future.get` timeout stops hung tests rather than acting as a MongoDB performance threshold.

In Spring Data `@Version` apps, add tests calling your real repository or service verifying one caller gets an optimistic locking exception. The driver test above does not prove app annotations are active or not bypassed by custom updates.

## 5. Adding Backend-Specific Scenarios

### 5.1. Redis: TTLs, Formats, and Cache-Aside

TTL tests should poll an eventual condition within a bounded window instead of sleeping 2 seconds assuming exact scheduler/expiration alignment.

Example with Spring `StringRedisTemplate` and Awaitility in test dependencies:

```java
String key = "it:" + java.util.UUID.randomUUID() + ":product:p-001";
try {
    redisTemplate.opsForValue().set(
        key, "{\"id\":\"p-001\"}", java.time.Duration.ofSeconds(5));

    org.junit.jupiter.api.Assertions.assertEquals(
        "{\"id\":\"p-001\"}",
        redisTemplate.opsForValue().get(key)
    );

    org.awaitility.Awaitility.await()
        .atMost(java.time.Duration.ofSeconds(20))
        .pollInterval(java.time.Duration.ofMillis(100))
        .until(() -> redisTemplate.opsForValue().get(key) == null);
} finally {
    redisTemplate.delete(key);
}
```

This snippet belongs inside a test method where `redisTemplate` connects to a test instance. The 20-second wait is a test-runner budget, not the key's actual TTL. If host stalls blow the budget, inspect environment logs to separate CI glitches from functional bugs.

Confirming `GET` stops returning values is what matters for cache contracts. Do not assert exact byte-reclamation timestamps; key expiration and memory reclamation run separately.

For cache-aside, test through the real service:

1. Write product to primary source; cache has no entry.
2. Read via app; verify data and cache miss counter.
3. Read again; verify data and cache hit counter.
4. Edit product through the normal app write flow.
5. Verify behavior per contract: invalidation or cache refresh, within accepted staleness.
6. Inject controlled Redis failure; verify fallback to source or defined error per design.

Specifically, stage a race where a reader loads stale data while a writer updates and deletes cache. If the reader writes stale data back post-delete, stale values return. Make this reproducible via intentional test synchronization hooks or infrastructure proxies rather than random `sleep`s hoping a race appears.

Never count cache hits as MongoDB reads. Distinguish API reads, cache lookups, and backend reads so you can explain why API request counts diverge from database command counts.

### 5.2. Cassandra: Exact Partitions and Consistency

Suppose a table stores daily product events:

```sql
CREATE TABLE product_events_by_day (
    product_id text,
    event_day date,
    event_id timeuuid,
    event_type text,
    PRIMARY KEY ((product_id, event_day), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

A meaningful test suite must:

- Write rows across two distinct `product_id`s and two distinct days.
- Query by full partition key and verify strict partition scoping.
- Verify row limits and clustering key order.
- Use prepared statements and the exact consistency level used in production adapters.
- For TTLs, verify write timing, expiration duration, and disappearance within a bounded wait.
- For LWTs, check `[applied]` outcomes and contention behavior rather than merely expecting no thrown exception.

Sample read query:

```sql
SELECT product_id, event_day, event_id, event_type
FROM product_events_by_day
WHERE product_id = ? AND event_day = ?
LIMIT ?;
```

Never add `ALLOW FILTERING` just to turn a poorly keyed test green. Integration tests should expose mismatches between required queries and partition schemas.

For replica-fault tests, document replication factor, datacenter topology, read/write consistency levels, and surviving replicas. A single-node test cannot prove "survives one node outage under `LOCAL_QUORUM`". Nor assume every write is safe to mark idempotent; counters, TTLs, and statement types can change semantics on retry.

### 5.3. Neo4j: Rollbacks and Avoiding Path Double-Counting

Seed a small graph where one customer buys the same candidate across multiple orders. Recommendation queries must test `count(DISTINCT customer)` if scoring counts unique peers; checking only that one product appears in the list misses path-multiplication scoring bugs.

For write transactions, throw an intentional error after creating a node:

```java
String orderId = "it-" + java.util.UUID.randomUUID();

try (var session = driver.session(
        org.neo4j.driver.SessionConfig.forDatabase(database))) {
    org.junit.jupiter.api.Assertions.assertThrows(
        IllegalStateException.class,
        () -> session.executeWrite(tx -> {
            tx.run(
                "CREATE (:Order {orderId: $id})",
                org.neo4j.driver.Values.parameters("id", orderId)
            ).consume();
            throw new IllegalStateException("SIMULATED_FAILURE");
        })
    );

    // Use executeWrite for verification read to route to writer.
    long count = session.executeWrite(tx -> tx.run(
        "MATCH (o:Order {orderId: $id}) RETURN count(o) AS count",
        org.neo4j.driver.Values.parameters("id", orderId)
    ).single().get("count").asLong());

    org.junit.jupiter.api.Assertions.assertEquals(0L, count);
}
```

`driver` and `database` are initialized by test fixtures. Throwing inside the callback rolls back the managed transaction. Full business tests should verify neither nodes nor edges persist partially, alongside a positive control proving normal writes commit.

In clusters, if verifying newly written data in a separate read session, manage bookmarks or routing per consistency requirements. Never let reading a lagging replica make a "data absent" assertion pass falsely.

## 6. Preparing Load Test Data by Access Distribution

Sending 1,000 requests to one product vs. 1,000 requests across 1,000 products creates vastly different cache, index, and memory profiles. Load scripts must reflect that distribution.

Recommended three datasets for this lab:

| Dataset | Characteristics | Question answered |
|---|---|---|
| Small deterministic | A few dozen records with edge cases | Are functionality and contracts right? |
| Representative | Sizes, key distributions, and payloads matching target traffic | What are latency and throughput under normal conditions? |
| Intentional stress | Hot keys, oversized partitions, or high-degree nodes | Where do bottlenecks appear? |

Record seeds or key lists so distributions reproduce cleanly. With random choices, save selection rules and run long enough; never claim tiny variations between two runs prove a real improvement.

A representative dataset should specify:

- Active product ratio and category skew.
- Document or value byte sizes, not just row counts.
- Hot-key vs. long-tail key ratios.
- Rows per partition for Cassandra.
- Node degree and path-count distributions for Neo4j.
- Cache hit, miss, expiration rates, and Redis memory usage.
- Index count and associated write overhead.

Measure cold-cache and warm-cache runs separately. Use fresh key namespaces or fresh instances for cold runs. Warm up using the exact dataset and config under measurement. Restarting the app rarely clears shared Redis caches; never run `FLUSHALL` on shared environments containing unrelated data.

## 7. k6 Script for Two Read APIs

The following script sends one request per iteration. With `constant-arrival-rate`, `rate` sets the target start rate per second. Traffic splits 80% detail reads and 20% list reads.

Set environment variables:

```text
BASE_URL=http://localhost:8080
PRODUCT_IDS=<real-id-1>,<real-id-2>,<real-id-3>
CATEGORY=accessories
RATE=50
```

`PRODUCT_IDS` must be seeded IDs accessible in your test environment. If the API requires tokens, pass headers via environment variables and never hardcode tokens in scripts, URLs, or logs.

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Rate } from 'k6/metrics';

const baseUrl = (__ENV.BASE_URL || '').replace(/\/$/, '');
const ids = (__ENV.PRODUCT_IDS || '')
  .split(',').map(x => x.trim()).filter(Boolean);
const category = __ENV.CATEGORY || 'accessories';
const targetRate = Number(__ENV.RATE || '50');

if (!baseUrl || ids.length === 0 ||
    !Number.isInteger(targetRate) || targetRate < 1) {
  throw new Error('Require BASE_URL, seeded PRODUCT_IDS and positive RATE');
}

const businessErrors = new Rate('business_errors');

export const options = {
  scenarios: {
    warmup: {
      executor: 'constant-arrival-rate',
      exec: 'readProduct',
      rate: Math.min(targetRate, 20),
      timeUnit: '1s',
      duration: '30s',
      preAllocatedVUs: 20,
      maxVUs: 100,
      gracefulStop: '5s',
    },
    measure: {
      executor: 'constant-arrival-rate',
      exec: 'readProduct',
      startTime: '35s',
      rate: targetRate,
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 50,
      maxVUs: 200,
      gracefulStop: '10s',
    },
  },
  thresholds: {
    'http_req_failed{scenario:measure}': ['rate<0.001'],
    'business_errors{scenario:measure}': ['rate<0.001'],
    'dropped_iterations{scenario:measure}': ['count==0'],
    'http_req_duration{scenario:measure,operation:product_detail}':
      ['p(95)<200', 'p(99)<500'],
    'http_req_duration{scenario:measure,operation:product_list}':
      ['p(95)<300', 'p(99)<800'],
  },
};

export function readProduct() {
  const detail = Math.random() < 0.8;
  const id = ids[Math.floor(Math.random() * ids.length)];
  const operation = detail ? 'product_detail' : 'product_list';

  const url = detail
    ? baseUrl + '/products/' + encodeURIComponent(id)
    : baseUrl + '/products?category=' + encodeURIComponent(category)
      + '&page=0&size=20';

  const response = http.get(url, {
    timeout: '3s',
    tags: {
      operation,
      name: detail ? 'GET /products/:id' : 'GET /products',
    },
  });

  let valid = false;
  try {
    const body = response.json();
    valid = response.status === 200 && (
      detail
        ? body.id === id
        : Array.isArray(body.items) && body.items.length <= 20
    );
  } catch (_) {
    valid = false;
  }

  businessErrors.add(!valid, { operation });
  check(response, {
    'response matches read contract': () => valid,
  }, { operation });
}
```

The `name` tag normalizes route labels so per-`productId` metric cardinality doesn't explode. Thresholds scope to `scenario:measure` to keep warm-up out of pass/fail verdicts. The 35s `startTime` places measurement right after the 30s warm-up plus 5s graceful stop; adjust if changing timeouts or durations.

The script omits `sleep` inside iterations because the executor schedules start rates. Switching to fixed VU counts with think time changes measurement semantics: as the server slows down, each VU finishes fewer iterations and offered load drops automatically.

### What This Script Does Not Prove

The list check verifies response shape and item limit, not sort order, individual item accuracy, or cache freshness. Those belong to deterministic integration tests. You can extend contract checks, while avoiding turning each load request into extra verification queries that distort backend traffic.

This script is read-only and proves nothing about write throughput or contention control. To benchmark writes, supply unique test data and command IDs per iteration, follow idempotency rules, and define expected conflicts explicitly. Never let all VUs write to one version and count every 409 as an infrastructure failure.

The load generator itself needs ample CPU, RAM, and sockets. `dropped_iterations` means VUs or generator resources saturated, so target rate was never actually reached. Never claim "handles 1,000 req/s" solely because `RATE=1000` was configured.

## 8. Measure at Three Boundaries Instead of One "DB Latency" Number

Capture at least three perspectives:

```mermaid
flowchart LR
    K["Load Generator: throughput, HTTP, contract"]
    A["Java App: requests, queues, cache, adapter"]
    D["Backend: execution, locks, I/O, replication"]
    K -->|"HTTP"| A
    A -->|"driver & pool"| D
```

1. **Client side:** observed latency, errors, and actual completed throughput.
2. **Application side:** request processing, resource wait times, cache hits/misses, and backend calls.
3. **Data server side:** execution times, disk I/O, locks, compaction, replication, and store-specific limits.

A timer wrapping a repository method normally includes connection pool waits, network travel, server execution, and decoding. Never label or interpret it as pure server-side execution time.

Conversely, driver command timers may exclude time requests spent queued in thread pools beforehand. When comparing measurements, always record start boundary, end boundary, and units.

### Micrometer Example for an Adapter Call

This helper registers two fixed timers for `success` and `error`. Instantiate it once per operation over the app lifecycle; never create meters per `productId` or per request.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

public final class ObservedAccess {
    private final MeterRegistry registry;
    private final Timer success;
    private final Timer error;

    public ObservedAccess(
            MeterRegistry registry, String store, String operation) {
        this.registry = registry;
        this.success = Timer.builder("learning.data.access")
            .tags("store", store, "operation", operation, "outcome", "success")
            .publishPercentileHistogram()
            .register(registry);
        this.error = Timer.builder("learning.data.access")
            .tags("store", store, "operation", operation, "outcome", "error")
            .publishPercentileHistogram()
            .register(registry);
    }

    public <T> T record(Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        try {
            T value = action.get();
            sample.stop(success);
            return value;
        } catch (RuntimeException failure) {
            sample.stop(error);
            throw failure;
        }
    }
}
```

Example: instantiate once with `store=mongodb` and `operation=find_product`. On reads, call `observed.record(() -> repository.findById(id))`. `store` and `operation` values must come from a controlled vocabulary, never user input.

Returning `Optional.empty()` is still a successful database call. Whether that maps to HTTP 404 or a domain error belongs to upper layers. Never lump "record absent" into infrastructure error timers.

With drivers supporting transaction retries, wrap the timer outside the full managed transaction to measure one app-level adapter call. Count individual attempts via driver telemetry or dedicated counters. One business call can span multiple attempts; never mix denominators when computing error rates.

Histograms consume memory and time-series capacity. Pick buckets aligned with latency targets, bound label cardinality, and configure exporters properly. Never attach `customerId`, `orderId`, `productId`, raw query text, unnormalized URLs, or exception messages as metric tags. Put detailed diagnostics in controlled logs or traces instead of unbounded metric dimensions.

### PromQL Examples for Prometheus

With standard Micrometer Prometheus registry naming, the timer exports series such as `learning_data_access_seconds_bucket` and `learning_data_access_seconds_count`. Verify exact endpoints because exporter configs and naming conventions can vary.

p95 by store and operation over a 1-minute window:

```promql
histogram_quantile(
  0.95,
  sum by (le, store, operation) (
    rate(learning_data_access_seconds_bucket[1m])
  )
)
```

Adapter call error rate:

```promql
sum by (store, operation) (
  rate(learning_data_access_seconds_count{outcome="error"}[1m])
)
/
sum by (store, operation) (
  rate(learning_data_access_seconds_count[1m])
)
```

Interpret ratios only when traffic and sample counts are sufficient; zero traffic does not mean zero error rate. One-minute windows show rolling trends, not automatically the p95 across a full 3-minute phase.

To aggregate an entire measurement phase, query histogram buckets covering that exact window or use your load report tool. Never average per-minute, per-instance, or per-pod p95 values to derive an overall p95. Aggregate histogram bucket counts first before computing quantiles.

## 9. Minimal Metric Set to Explain Outcomes

| Layer | Metrics to track | Questions answered |
|---|---|---|
| Load generator | Actual requests, dropped iterations, CPU, network | Did we generate the intended load? |
| HTTP | p50, p95, p99, errors by route and class | What did callers observe? |
| Java | CPU, heap, GC pauses, threads, executor queues | Did the app saturate before the database? |
| Driver pool | In-use, waiting, acquisition time, timeouts | Are connections bottlenecked or leaking? |
| Adapter | Call counts, duration, errors, retry attempts | How much DB work does the API generate? |
| Cache | Hits, misses, source loads, errors, evictions | Is caching reducing load or amplifying misses? |
| Backend | Engine-specific resource and internal metrics | Where is work bounded inside the store? |

### MongoDB

Track command latency, client pools, timeout rates, server resources, and replication lag if reading secondaries. When investigating a query, inspect plans, keys/docs examined, returned counts, and in-memory sorts.

Never run heavy `explain` or full profiling on every load request. Inspect representative queries outside measurement runs or sample lightly, noting any profiler overhead if enabled during runs.

### Redis

Track command latency, connections, memory, evicted keys, hits/misses, and replication where relevant. Measure deltas or rates over the run window rather than cumulative counters since server boot.

Server-wide hit/miss stats can mix unrelated apps or non-catalog keys. Track application-level cache counters for true business hit ratios. High hit ratios also do not prove freshness; verify staleness contracts separately.

When Redis fails and traffic falls back to the primary source, watch source calls and source connection pools. A fallback working for one request can trigger cascading overload when thousands of requests miss simultaneously.

### Cassandra

Track read/write latencies, timeouts, unavailable errors, pending compactions, tombstones, and dropped messages/mutations per your deployment's telemetry. Tie numbers to consistency levels and accessed partitions.

A few giant partitions can dominate p99 while most requests stay fast. Total table row counts hide skew. Read retry and speculative execution metrics alongside baseline request counts to spot amplified traffic.

### Neo4j

Track active transactions, lock wait times, memory, page cache, and query durations per edition/provider visibility. For graph queries, inspect intermediate rows, db hits, and where expansions fan out sharply.

A query returning 10 products can still traverse millions of edges before `LIMIT`. Thus identical endpoints and output sizes can have drastically different costs depending on node degrees.

Server metric names and availability vary by exporter, edition, and managed provider. This list describes what to observe; map each item to real metrics before building dashboards.

## 10. Running Phased Experiments

Suggested sequence:

1. Run functional integration tests against the right topology.
2. Seed benchmark datasets and verify counts, indexes, namespaces, and cache state.
3. Record an idle baseline to capture background load and running tasks.
4. Warm up the app, pools, JIT, and caches per scenario.
5. Run steady-state load, e.g., 50 reads/s.
6. Step up load in separate runs while holding other variables constant.
7. Stop load and observe recovery: do queues, pools, retries, GC, and latencies return to baseline?
8. Inspect metrics alongside logs and traces for the exact time window; archive reports and configs.

Starting rates of 5, 25, 50, and 100 req/s work well as lab steps, not universal machine sizing recommendations. Run long enough to observe steady state; add soak tests when hunting memory leaks, leaked connections, or growing background backlogs.

Never bundle multiple changes in one comparison. Changing pool sizes, adding caching, and altering indexes together prevents attributing gains to any single change. Repeat runs when deltas are small and note variance.

### Reading p95, p99, and Throughput Together

A p95 below 200 ms means roughly 95% of measured samples did not exceed 200 ms per the tool's quantile estimator; it does not mean every request was fast. p99 exposes tail latency yet needs sufficient samples and fluctuates on small sets.

For example, 50 req/s for 3 minutes generates ~9,000 samples if no iterations drop. The 20% list slice gets only ~1,800 samples, leaving fewer points in the extreme tail. Report sample counts alongside quantiles rather than quoting a bare p99 number.

Mean latency helps yet hides slow outliers. Conversely, low tail latency on a handful of accepted requests means nothing if most traffic gets rejected. Always present latency, error rate, and completed throughput side by side.

### Separating k6 Timing Components

`http_req_duration` measures sending, waiting, and receiving HTTP responses per k6 definitions. It excludes steps such as blocked connection waiting, TCP handshakes, or TLS negotiation. For full end-to-end insight, inspect `iteration_duration`, `http_req_blocked`, `http_req_connecting`, and related metrics.

Never subtract server p95 from client p95 to claim "network p95". Those two quantiles can represent different requests. To break down one request, use distributed traces or correlated per-request timestamps.

## 11. Evidence-Driven Diagnosis

| Symptom | Hypothesis to test | Next evidence to inspect |
|---|---|---|
| p99 spikes, pool waits rise, server lightly loaded | Pool too small, connections held too long, or leaks | Pool wait time, active sessions, Result/stream lifecycles |
| High Java CPU, light DB load | Mapping, JSON parsing, GC, or app logic | CPU profiles, allocation rates, GC pauses |
| Backend latency rises, high I/O or background tasks | Disk saturation, compaction, or overly broad scans | Disk I/O metrics and query plans |
| Cache hits drop, backend calls surge | Synchronized TTL expiry, evictions, or cache errors | Miss/eviction deltas, cache load counts, memory usage |
| Graph queries slow for certain customers | High-degree seeds or peers | `PROFILE` on representative cases, intermediate row counts |
| Cassandra slow on certain keys | Oversized partitions or excessive tombstones | Partition sizes and per-key read metrics |
| HTTP 200 yet business checks fail | Wrong payload, stale data, or wrong endpoint | Controlled response samples and traces |
| Completed throughput low, dropped iterations rising | Saturated load generator or insufficient VUs | Generator CPU, VU counts, start schedules, timeouts |

Symptoms guide investigation, not automatic conclusions. Low CPU never rules out I/O waits, locks, or pool contention. Enlarging pools can push more concurrent queries onto the database and worsen latency instead of fixing it.

Use Little's Law approximately, $L = \lambda \times W$, to sanity-check in-flight concurrency during steady state. For instance, an average of 50 req/s with 0.2 s average duration corresponds to ~10 concurrent requests at that measured boundary. This relates averages—never multiply p95 by RPS as a formula for optimal pool size.

## 12. Testing Faults as a Separate Group

Only after establishing normal baselines, inject controlled faults in the lab:

- Refuse connections prior to request dispatch.
- Add latency or drop responses via a test proxy.
- Take one replica offline within your defined topology.
- Constrain pools or run a controlled slow command to verify timeouts.
- Trigger bulk Redis misses to observe fallback and stampede protection.

Never mix random faults into baseline runs and compare p95 as if conditions were normal. Record start time, end time, fault type, and expected behavior for every test.

For reads, distinguish infrastructure failures from not-found outcomes. For writes, lost replies near commit leave unknown outcomes: data may have persisted. Keep command IDs stable, reconcile state, and test idempotency rather than minting new unguarded commands.

Observe recovery afterward too. When Redis returns, does primary source load drop back down? When a replica recovers, do retry storms subside? Once connection faults clear, are pools reused cleanly instead of creating fresh clients per request?

Run failover tests only in team-owned lab environments. Scenarios carry meaning only when topology and invariants are declared upfront; "killing a random container" alone does not verify availability.

## 13. Reporting Results So Others Can Audit Them

A minimal report needs:

| Section | Data to record |
|---|---|
| Run identity | Timestamp, commit, scenario name, environment |
| Configuration | Driver, server, pools, timeouts, consistency, topology |
| Dataset | Scale, key skew, seeds, indexes, cache state |
| Load | Target vs. actual rate, mix ratios, duration, VUs, dropped iterations |
| Outcomes | Sample counts, p50/p95/p99 per operation, HTTP and contract errors |
| Backend | Call counts, retries, cache hits, pool waits, resource usage during measure phase |
| Correctness | Passing and failing integration tests and invariant checks |
| Assessment | Bottleneck evidence, remaining unknowns, next experiments |

If a metric wasn't measured, write "not measured"; never put target goals in the results column. Keep failing thresholds visible in reports. Lowering targets after seeing results without documented justification invalidates acceptance criteria.

Distinguish clearly:

- **Functionally verified:** expected invariants and failure modes tested.
- **Load targets met:** actual throughput and thresholds met under documented conditions.
- **Limits understood:** evidence shows saturation points or unhandled data skew.
- **Unproven:** untested topologies, dataset scales, or failure modes.

Never claim "NoSQL is faster" by comparing a warm Redis single-key lookup against multi-hop Neo4j traversals or large MongoDB document reads. Meaningful comparisons serve identical requirements and disclose differences in data models, work performed, and guarantees.

## 14. Integrating Tests into Development Workflows

Keep deterministic integration suites in CI pipelines with diagnostic logs on failures. Tests needing containers or real engines must fail loudly if infrastructure is unavailable; never skip them silently and report a fully verified build.

Run performance benchmarks in controlled environments with documented data and configs. Never enforce tight p99 thresholds on a busy developer laptop and treat every failure as a code regression.

Whenever drivers, indexes, schemas, consistency, serialization, or pools change, re-run affected scenarios. Changing money types demands round-trip checks; adding caching requires freshness and fallback tests; changing partition keys requires query-scope checks; changing graph queries requires scoring and intermediate-row checks.

The lab is complete when you can point to what integration tests proved, what load runs observed, and which metrics explain that behavior. A dependable data access layer requires both accurate results and visibility whenever latency, load, or infrastructure drift outside serving contracts.