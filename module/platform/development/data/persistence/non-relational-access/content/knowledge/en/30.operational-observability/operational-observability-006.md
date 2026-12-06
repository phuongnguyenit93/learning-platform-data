# Health Checks and Readiness Checks Reflecting True Serviceability

## 1. Real-World Problem: Running Process, Unserviceable App

A Java API can still return HTTP 200 on `/health` even while every `POST /orders` request fails because no MongoDB primary can be found. Conversely, a Pod may be repeatedly restarted by Kubernetes because Redis Cluster briefly loses connectivity, even though the Java process is completely healthy and only needs to wait for Redis to recover. Both cases stem from **misdefining what a health check means**.

In the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, Java applications access NoSQL engines: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). These systems differ in routing, replication, consistency, and error handling, so **a successful TCP connection does not automatically prove the API can execute its expected business operations**.

This lesson focuses on designing probes to answer three separate questions:

1. **Is the Java process still alive, or does it need to be restarted?**
2. **Has the process finished initializing and is it ready to receive new traffic?**
3. **Are critical capabilities (reads, writes, keyed queries, transactions) actually serviceable under current failure conditions?**

A good design detects degraded states, reduces false positives and false negatives, avoids adding extra load to NoSQL stores, and gives operators clear, actionable signals.

## 2. Separating Liveness, Readiness, Startup, and Dependency Health

| Signal | Core Question | Consumer | Typical Action |
|---|---|---|---|
| **Liveness** | Is the process stuck in an unrecoverable state? | Kubernetes or watchdog | Restart the container after consecutive failures reach threshold |
| **Readiness** | Should this instance receive new requests **right now**? | Service/load balancer | Add instance to or remove it from traffic-receiving endpoints |
| **Startup** | Has the application completed its startup phase? | Kubernetes | Delay liveness/readiness checks during allowed startup window |
| **Dependency health** | Which check criteria do MongoDB/Redis/Cassandra/Neo4j meet? | Application, dashboards, alerts | Investigate, route, evaluate capabilities |
| **Business capability** | Do specific read/write endpoints satisfy business and consistency requirements? | Service, SLOs, synthetic monitoring | Enable degraded mode, pause a feature, or reroute |

**Liveness should not depend on external service availability.** If a shared database disconnects, restarting Java Pods en masse usually will not fix the database and creates connection storms when the system recovers.

**Readiness is an instance-level traffic-acceptance decision.** If an instance lacks required configuration, has not finished initializing, or has a broken pool preventing request handling, readiness should fail. If *all* Pods depend on the same failing database, marking every Pod NotReady can leave the Service with zero endpoints. That may be appropriate when every endpoint is truly unserviceable, or it may block endpoints that could still operate. Define the service contract and shared-failure behavior upfront.

**Dependency health does not always equal readiness.** For instance, `GET /catalog` may still serve from cache while `POST /checkout` requires a writable database. You can keep the Pod ready for read traffic while returning controlled errors on the write endpoint, firing alerts, and exposing detailed health diagnostics for operations.

### 2.1. Decision Flowchart

```mermaid
flowchart TD
    A[Java process starts] --> B{Sufficiently initialized?}
    B -- No --> C[Startup incomplete / do not receive traffic]
    B -- Yes --> D{Can process still self-recover?}
    D -- No --> E[Liveness DOWN / may restart]
    D -- Yes --> F{Can it meet the accepted traffic contract?}
    F -- No --> G[Readiness DOWN / stop receiving new traffic]
    F -- Yes --> H[Readiness UP]
    H --> I{Are secondary capabilities degraded?}
    I -- Yes --> J[Record DEGRADED, metrics, and alert]
    I -- No --> K[Normal operation]
```

Here `DEGRADED` is an **operational concept**. Standard Kubernetes readiness probes still decide via HTTP success/failure; they do not automatically interpret a JSON payload containing `"DEGRADED"` as ready to receive traffic. If you add custom statuses in Spring Boot Actuator, clearly define status-to-HTTP-code mappings and how consumers interpret them.

## 3. Health Endpoints Must Have a Clear Contract

Example endpoint design:

| Endpoint | Purpose | Checks | Avoid |
|---|---|---|---|
| `/livez` | Liveness probe | Process state and self-recovery signals | Calling MongoDB/Redis/Cassandra/Neo4j on every check |
| `/readyz` | Readiness probe | Initialization, ability to accept requests, and contract-required conditions | Running a heavy write business flow on every probe |
| `/actuator/health` | Application overview | Configured health groups and contributors | Using the raw aggregate status directly as liveness |
| `/internal/diagnostics` | Authenticated internal ops | Per-dependency health, read/write capability, topology, latency | Exposing connection strings, keys, credentials, or stack traces |

One pitfall to avoid: `/readyz` returning HTTP 200 with JSON `{"status":"DOWN"}`. Kubernetes HTTP probes treat status codes **200–399** as success; to report NotReady, the endpoint must return a code outside the success range, typically **503**. Conversely, an endpoint that hangs past `timeoutSeconds` is counted as a probe failure even if internal logic would have returned `UP`.

Expose probe endpoints on the main application serving port when you want to verify the primary HTTP path. If probes run only on a separate management port, the management port may keep responding while the API port is saturated or misconfigured. A separate management port can be used for diagnostics, provided that constraint is accounted for in readiness design.

## 4. Precisely Defining "Serviceability"

Before writing code, list the service's required capabilities and their dependencies.

Suppose a Java application exposes these endpoints:

| API | Dependency | Required Guarantee | When Partially Failing |
|---|---|---|---|
| `GET /products` | MongoDB or Redis cache | Read list within acceptable freshness | May use cache with an explicit expiration bound |
| `GET /orders/{id}` | Cassandra | Read by partition at chosen consistency | Can succeed if enough replicas satisfy CL |
| `POST /orders` | MongoDB primary or Cassandra | Persist one order, acknowledged per write policy | Never confirm success when write cannot be acknowledged |
| `GET /recommendations` | Neo4j | Traversal with proper permissions and resources | May return a degraded subset if contract allows |
| `GET /version` | In-process | Return build metadata | Continues answering even if databases are down |

Questions to answer:

1. Is operation success defined as **being connected**, **executing a query**, or **data meeting freshness/consistency requirements**?
2. Is any traffic still serviceable when a dependency is down, read-only, or experiencing temporary replica failure?
3. Will marking a Pod NotReady route traffic to other healthy Pods, or do all Pods share the same failing component?
4. Will driver recovery resume automatically once infrastructure recovers, or does an unrecoverable error state require a process restart?

A simple model for required capability:

```text
readiness(instance) =
    startupComplete
    AND canAcceptTraffic
    AND requiredLocalResourcesUsable
    AND any dependency requirement that truly blocks this instance's traffic contract
```

This is a design expression, not a mandatory formula for every service. For systems with multiple independent capabilities, a single binary readiness check cannot express every state. Use service splitting, traffic routing, or application-level capability checks instead of forcing everything into one Boolean.

## 5. Dependency Check Levels: From Cheap to Deep

Deeper checks reflect business behavior more faithfully, but they usually consume more resources and risk side effects.

| Level | Check | What It Proves | What It Does Not Prove |
|---|---|---|---|
| L0 | Process and HTTP listener respond | Process/probe endpoint is responsive | Database is reachable |
| L1 | Open connection or `PING`/`verifyConnectivity` | Connectivity/path to at least one eligible node | Read/write permissions and business queries |
| L2 | Small representative keyed/indexed read query | Read path and query permissions work | Writes, or that all shards/slots/partitions are healthy |
| L3 | Idempotent write transaction with cleanup | Write, commit, and acknowledgment work for the test scope | Does not represent all partitions or consistency conditions |
| L4 | End-to-end synthetic transaction via API | Java integration, routing, database, serialization | Does not guarantee every user request succeeds |

**Do not run L3/L4 inside every Kubernetes liveness or readiness probe.** Run these on an appropriate schedule in a dedicated observer or synthetic monitoring process, with bounded timeouts and dedicated test data. Sampled results can optionally feed into readiness if the operational contract calls for it.

### 5.1. Avoiding False Positives

A MongoDB `PING` probe succeeds, yet a majority write concern cannot be satisfied: application writes still fail. Redis returns `PONG` from one node, while several hash slots are unserviceable. Cassandra returns `SELECT * FROM system.local`, while partition queries requiring `LOCAL_QUORUM` fail. Neo4j returns `RETURN 1`, while the writer is unavailable for write transactions.

**Probes should test the critical execution path**, or explicitly document that they only verify connectivity.

### 5.2. Avoiding False Negatives

A probe querying a canary record may fail simply because the canary data was deleted, even though the database is healthy. A single random read timeout can also cause readiness to flap continuously.

Reduce bias by:

- Using managed test data with a stable key and minimal overwrites; isolate permissions and namespaces.
- Limiting queries to explicit keys; avoid scans or full traversals.
- Setting reasonable timeouts, short enough not to tie up probe threads.
- Using multiple samples, consecutive failure thresholds, and recovery windows.
- Recording timestamp, latency, and error type to distinguish check failures from genuine service unreachability.

## 6. Tailoring Checks for Each NoSQL System

### 6.1. MongoDB: Ping Does Not Equal Write Capability

MongoDB may run as a replica set or sharded cluster. In a replica set, many write operations depend on the primary and write concern; reads may hit primary or secondaries depending on read preference and read concern. In a sharded cluster, one shard's health does not represent all data.

| Probe | What It Measures | Limitations |
|---|---|---|
| `runCommand({ ping: 1 })` | Server is reachable under current routing/config | Does not test collection queries, write permissions, or write concern |
| Bounded `find({_id: canaryId})` | Collection access along a read pattern | Does not prove all shards or the write path work |
| Write to dedicated collection with proper acknowledgment | Canary write path | Has side effects; requires TTL/cleanup and low frequency |
| Read + write with business-matching read/write concern | Partial consistency contract capability | Does not represent all shards, keys, or transactions |

Example with the MongoDB Java Sync Driver:

```java
import com.mongodb.client.MongoClient;
import org.bson.Document;
import com.mongodb.MongoException;

// Checks connectivity only; run periodically, not as a substitute for verifying the write path.
boolean reachable;
try {
    mongoClient.getDatabase("orders")
        .runCommand(new Document("ping", 1));
    reachable = true;
} catch (MongoException ex) {
    reachable = false;
}
```

In practice, do not rely on the snippet alone as a full readiness contract: handle driver exceptions and timeouts, server selection time, pool state, and endpoint read/write requirements. If the service requires writes, a deeper probe following the write policy (such as `majority` write concern) catches failures that `ping` misses.

**Scenario:** primary just failed over; ping to a secondary succeeds, yet writes lack a valid target. Liveness must remain UP; readiness switches DOWN only if the service truly cannot handle any required requests and removing the Pod from traffic helps. Metrics `write_capability=0`, error codes, and primary election duration must still be recorded for operational decisions.

### 6.2. Redis: A Node Can Be Healthy While Hash Slots Fail

Across Redis standalone, Sentinel, or Cluster, `PING` tests connectivity to a single server; it does not prove every key or replica is functional.

- In Redis Cluster, keys map to hash slots; only a subset of slots may be affected during node disconnection or failover.
- A connected client might still hold stale routing topology, hitting `MOVED`/`ASK` or retries.
- A replica may serve stale reads depending on configuration; evaluate freshness if business logic requires it.
- A simple `GET` does not test `SET`, `INCR`, streams, or Lua scripts used by the application.

Java example with Lettuce (given an initialized `StatefulRedisConnection<String, String> connection`):

```java
String pong = connection.sync().ping();
boolean reachable = "PONG".equals(pong);

// Test a small read path using a representative key (outside liveness).
String value = connection.sync().get("health:known-key");
```

If `health:known-key` does not exist, `GET` returning `null` is still a successful command; correctness verification needs explicit canary data expectations. In a cluster, test representative slots and track routing errors rather than inferring from one key. Never run `KEYS *` or full keyspace scans in readiness checks.

### 6.3. Cassandra: Consistency Level Matters More Than Socket Connectivity

In Cassandra, a client/driver can connect to a coordinator even when there are too few replicas for the target partition to meet the consistency level (CL).

| Check | Meaning |
|---|---|
| `session.isClosed() == false` | Session is open in Java; does not prove database health |
| Querying `system.local` | Basic CQL path works | Does not represent business table consistency |
| `SELECT` by partition key with real CL | Reads a partition at the chosen CL |
| Conditional write/LWT per business rules | Tests a specific CAS/transaction path | Should not run frequently inside probes |

DataStax Java Driver 4 example (assuming `session` and `customerId` are provided):

```java
import com.datastax.oss.driver.api.core.ConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement probe = SimpleStatement.builder(
        "SELECT order_id FROM orders_by_customer " +
        "WHERE customer_id = ? LIMIT 1")
    .addPositionalValue(customerId)
    .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM)
    .setTimeout(java.time.Duration.ofMillis(400))
    .build();

var result = session.execute(probe);
var row = result.one();
boolean canReadKnownCanary = row != null;
```

In this example, `customerId` should point to a managed canary partition containing data. If the query throws an exception, the CQL path failed; if it returns `null`, distinguish genuinely missing canary data from test misconfiguration. Do not use `wasApplied()` to evaluate a `SELECT`; that method checks whether conditional statements such as LWT were applied.

Also monitor timeouts/unavailable errors and actual replication status. With replication factor 3 in the local data center and `LOCAL_QUORUM`, responses from two eligible replicas are typically required. A live coordinator node does not guarantee quorum.

### 6.4. Neo4j: Routing and Writer Availability

A Neo4j cluster can have distinct read and write paths. Driver connectivity checks do not prove a business transaction can commit.

Neo4j Java Driver example with a read session:

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.SessionConfig;

try (var session = driver.session(
        SessionConfig.builder()
            .withDefaultAccessMode(AccessMode.READ)
            .build())) {
    boolean readRouteWorks = session.run("RETURN 1 AS ok")
        .single()
        .get("ok")
        .asInt() == 1;
}
```

This query proves only a trivial query path works; it does not test traversals, user roles, indexes, or write transactions. If the business flow requires writes, run an idempotent canary transaction on a deep-check schedule while measuring routing update latency when the writer changes. With retryable managed transactions, guard any external side effects inside the callback against duplication.

### 6.5. Summary Table

| NoSQL | Why "Connected" Is Insufficient | Additional Capability Signals to Check |
|---|---|---|
| MongoDB | Primary, write concern, or relevant shards may be unavailable | Server selection errors, read/write capability, failover duration |
| Redis | One node may be healthy while slots fail | Per-slot read/write paths, routing, failover, freshness |
| Cassandra | Coordinator is up but replicas fall short of CL | Partition + CL queries, unavailable/timeouts |
| Neo4j | Readers are reachable while writer/transactions fail | Read/write routing, commit capability, transient transaction errors |

## 7. Implementing in Java with Spring Boot Actuator

Spring Boot Actuator provides health endpoints and separate **liveness/readiness health groups**. For Kubernetes, corresponding probe paths can be enabled. Verify property names and features against your Spring Boot version.

Example `application.yml`:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState,orderStore
  endpoints:
    web:
      exposure:
        include: health,info
```

In this example, `orderStore` is a custom `HealthIndicator` representing minimum read capability per the service contract. If a service has multiple independent APIs, do not add a shared dependency to readiness without analyzing traffic-routing impact.

### 7.1. Cached, Time-Bounded, Minimal-Info HealthIndicator

Kubernetes probes can be invoked repeatedly across many Pods. Running live queries on every HTTP health request adds load to the database, especially during incidents. Separate scheduled **health sampling** from fast **health responses** served from short-lived cached snapshots.

Java Spring Boot 3 example with the MongoDB sync driver:

```java
import com.mongodb.MongoException;
import com.mongodb.client.MongoClient;
import org.bson.Document;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;
import org.springframework.scheduling.annotation.Scheduled;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

@Component("orderStore")
public final class OrderStoreHealthIndicator implements HealthIndicator {
    private final MongoClient mongoClient;
    private final AtomicReference<Snapshot> latest =
        new AtomicReference<>(new Snapshot(false, 0L));

    public OrderStoreHealthIndicator(MongoClient mongoClient) {
        this.mongoClient = mongoClient;
    }

    // Requires @EnableScheduling in application configuration.
    @Scheduled(fixedDelay = 10000)
    public void sample() {
        boolean ok;
        try {
            mongoClient.getDatabase("orders")
                .runCommand(new Document("ping", 1));
            ok = true;
        } catch (MongoException ex) {
            ok = false;
            // Record metric with error-type label; do not expose credentials.
        }
        latest.set(new Snapshot(ok, System.nanoTime()));
    }

    @Override
    public Health health() {
        Snapshot s = latest.get();
        boolean fresh = s.sampledAtNanos() != 0L
            && System.nanoTime() - s.sampledAtNanos()
                < TimeUnit.SECONDS.toNanos(25);

        return fresh && s.ok()
            ? Health.up().build()
            : Health.down().build();
    }

    private record Snapshot(boolean ok, long sampledAtNanos) {}
}
```

**Important limitation of the example:** `ping` only reflects connectivity, so `orderStore` above is appropriate for readiness only if the service contract confirms that level is sufficient for accepting traffic. For endpoints requiring actual reads/writes, replace `sample()` with a corresponding capability check or combine in-app signals. Changes must avoid heavy queries and unintended side effects.

With synchronous drivers, configure finite **server selection/connect/read timeouts** aligned with the health budget, and run sampling on a bounded executor. If I/O hangs for a long time, `@Scheduled(fixedDelay = 10000)` can block and let the snapshot go stale; returning `DOWN` after 25 seconds acts as a fail-safe, though stuck sampling must still be monitored. Do not share one unbounded synchronous callback across multiple dependencies.

### 7.2. When Should Readiness Depend on the Database?

Two common strategies exist, chosen based on application characteristics:

**Strategy A – Readiness includes required dependencies.** Useful when an instance cannot process any meaningful request without the database, and other instances/paths may still operate. When a shared dependency fails, all instances may go NotReady—a limitation operations must understand and monitor.

**Strategy B – Readiness reflects only the instance's ability to accept traffic, while dependencies have separate health.** Useful when a shared database outage affects all Pods identically, or the service still offers useful cached/read-only APIs. The application must return proper errors on unserviceable endpoints with appropriate circuit breaking/load shedding. Keeping Pods ready while all live requests fail uncontrollably violates serviceability goals.

Do not pick via a rigid rule like "always ping the DB in readiness" or "never check the DB". Base the choice on traffic contracts, topology, routing mechanisms, and fault-tolerance goals.

## 8. Configuring Kubernetes for Meaningful Probes

Example Deployment fragment where Actuator exposes `/livez` and `/readyz` on the application's **main HTTP port**:

```yaml
containers:
  - name: orders-api
    image: example/orders-api:1.0.0
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 6
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 2
```

Explanation:

- **Startup probe** allows up to roughly 2 minutes for startup completion (`24 × 5s`) before failing; while it has not succeeded, kubelet does not run liveness/readiness checks.
- **Liveness** is configured conservatively to avoid restarts from brief spikes; HTTP call timeouts still count as probe failures.
- **Readiness** removes the Pod from traffic endpoints after consecutive failures; `successThreshold: 2` requires enough consecutive passes to become Ready again after NotReady. Actual transition timing also depends on probe scheduling and endpoint propagation.
- **Threshold numbers are examples** and must be tuned to boot time, p99 latency, rolling deployment plans, and real recovery times. Never treat these numbers as universal defaults.

Kubernetes removes a NotReady Pod from standard endpoints, but propagation to every load balancer is not instantaneous; in-flight requests may continue or fail depending on shutdown handling. Readiness does not replace **graceful shutdown, connection draining, and safe retries**.

If Actuator is exposed only on a management port, verify that probes cover the application serving port or add a check on the actual serving listener; otherwise green probes can mask failures on the user-facing HTTP listener.

## 9. Controlling Load Generated by Health Checks

Suppose 200 Pods exist, kubelet calls readiness every 10 seconds, and each probe executes 1 database query:

```text
Average extra load = 200 / 10 = 20 queries/second
```

20 queries/s may be negligible for a healthy system, but during failover or cluster-wide slowdowns they compete for pools and CPU with live traffic. If each Pod exposes 4 probe endpoints running independent queries, load climbs further.

Practical safeguards:

1. **Lightweight health for kubelet:** read local state or short-lived snapshots instead of requiring a DB round-trip per HTTP probe.
2. **Bounded sampler:** timeouts, a dedicated executor/bulkhead, concurrency limits; never let sampling exhaust the main pool.
3. **Jitter:** stagger check timings across Pods; avoid synchronized bursts every exact 10-second mark.
4. **Hysteresis:** transition states only after enough consecutive failures/successes to reduce readiness flapping.
5. **Bounded data:** no scans, no large graph traversals, no creating thousands of canary records.
6. **Avoid multi-layer retries in probes:** if both service and driver retry, one readiness check can exceed its budget.
7. **Separate deep checks:** run less frequently, monitor them, and feed results into readiness only when aligned with business requirements.

### 9.1. Handling Stale Samples and Flapping Errors

An `UP` snapshot that has expired no longer represents current state. Define a sample TTL and fallback state when sampling fails to refresh:

- For capabilities required to accept traffic, a stale sample can transition readiness to DOWN to avoid routing requests to an unknown-state instance.
- For shared dependencies where the service has fallback capabilities, a stale sample can be reported as `UNKNOWN` in diagnostics without immediately dropping readiness.
- For LIVENESS, never turn a stale dependency sample into DOWN.

Application-level hysteresis combined with kubelet's `failureThreshold`/`successThreshold` creates **two layers of delay**; measure total detection and recovery times to prevent overly sluggish reactions.

## 10. Measuring Health Check Quality as a Feature

Do not monitor only the database. Probes themselves need metrics:

| Metric | Meaning |
|---|---|
| `probe_requests_total{type,outcome}` | Number of health endpoint invocations and outcomes |
| `probe_http_duration_seconds` | HTTP response time of the probe endpoint |
| `dependency_probe_duration_seconds` | Duration of deep checks per dependency |
| `dependency_probe_error_total{type}` | Connectivity, auth, timeout, routing, quorum errors, etc. |
| `readiness_transition_total{from,to}` | Count of Ready/NotReady state transitions |
| `readiness_state` | 1 if Ready, 0 if NotReady per contract |
| `probe_snapshot_age_seconds` | Age of the cached health snapshot |
| `capability_state{operation}` | Read/write/recommendation capability per functional group |
| `api_success_ratio` and `api_latency_p95` | Verify whether readiness correlates with actual serviceability |

Use only bounded-cardinality labels such as `operation=read|write`, `db=mongo|redis|cassandra|neo4j`, `error=timeout|unavailable|auth`. Never place raw keys, user IDs, connection strings, or exception messages containing secrets into metric labels.

A critical quality measure:

```text
False Ready:
  Readiness = UP while required operations continuously fail/breach SLO.

False NotReady:
  Readiness = DOWN while the instance can still serve traffic per contract.
```

Record both in incident reviews. The system becomes untrustworthy if probes look "stable" while falsely green, or if overly sensitive probes trigger cascading NotReady states.

### 10.1. Measuring Reaction Time

Separate the checkpoints:

```text
T0: dependency begins failing
T1: sampler detects failure
T2: readiness returns DOWN
T3: Pod removed from traffic-ready endpoints
T4: dependency recovers
T5: readiness returns UP
T6: Pod resumes receiving traffic
```

Measure `T3 - T0` as the time to remove an unserviceable instance, and `T6 - T4` as the time to resume handling traffic. Do not infer directly from `periodSeconds × failureThreshold`, because timeouts, sampling, caching, jitter, endpoint propagation, and success thresholds all contribute.

## 11. Failure Scenarios That Must Be Tested

| Scenario | Expected Liveness | Expected Readiness | Evidence to Verify |
|---|---|---|---|
| Java still initializing | Not yet evaluated while protected by startup probe | DOWN / not ready | No traffic arrives before config/pools are ready |
| Brief external dependency outage | UP | Depends on traffic contract | Pods do not restart en masse solely because a DB went down |
| MongoDB primary failover | UP | Follows required write capability; reads may continue | Ping may stay green even while writes fail |
| Redis loses a hash slot | UP | Per key group/traffic; do not infer from a single PING | Errors scoped by slot and key group |
| Cassandra lacks quorum | UP | DOWN if that CL is required for all traffic | CQL at real CL returns unavailable |
| Neo4j writer changes node | UP | Follows write and routing capability | Managed transaction/retry, leader switch latency |
| Expired DB auth or wrong permissions | UP | May go DOWN if all critical ops are blocked | Real queries fail despite successful connect |
| DB pool exhausted by overload | May stay UP if process can recover | May go DOWN when unable to accept new work | Pool wait, queue depth, tail latency |
| Only management port healthy, API port broken | Must not infer health from the other port | Must reflect actual request path | Probe targeting the real serving listener |
| Deep check causes write side effects | UP | Should not depend on frequent writes | No junk records or repeated side effects |
| Pod receives SIGTERM, draining | Process remains alive briefly | DOWN to stop receiving new requests | In-flight requests complete within grace period |

Each scenario must run under representative load. If tests only show `/readyz` green when no real requests are running, proof of serviceability is insufficient.

## 12. Hands-On Exercise: Readiness for a Java Order Service

**Context:** the `orders-api` service runs 3 instances in Kubernetes. MongoDB stores orders; Redis caches products. Endpoints:

- `GET /products` allows fallback when Redis is unavailable, but requires accurate MongoDB reads.
- `POST /orders` requires MongoDB writes under the agreed acknowledgment policy.
- `GET /health-summary` serves operational monitoring info only.

### 12.1. Implementation Requirements

1. Define the service contract: when `orders-api` may continue receiving traffic, when an API must return a controlled 503, and when an entire instance must go NotReady.
2. Create `/livez` reflecting only process state; `/readyz` reflecting initialization plus required conditions.
3. Build separate diagnostic components for MongoDB read capability, MongoDB write capability, and Redis cache capability.
4. For deep probes, enforce finite timeouts, rate limits, and dedicated canary data; never create real product transactions.
5. Configure startup, liveness, and readiness in Kubernetes; measure HTTP status codes and endpoint transition times.
6. Generate controlled read/write load and sequentially inject Redis failure, Mongo primary failure, network delay, and credential errors.
7. Record successful request counts, errors, recovery times, Pod restart counts, and health states in each phase.

### 12.2. Sample Expectation Matrix

| Situation | `GET /products` | `POST /orders` | Readiness Decision |
|---|---|---|---|
| Normal system | Succeeds | Succeeds | UP |
| Redis failing, Mongo healthy | Succeeds via Mongo (possibly slower) | Succeeds | UP, cache capability DOWN |
| Mongo loses read/write, Redis still cached | May serve cached data per contract | Cannot confirm write | Depends on allowed traffic; report degraded and write errors |
| Single instance fails to connect to Mongo | Fails on that instance | Fails on that instance | DOWN for that instance if Mongo is required |
| All Pods lose Mongo simultaneously | Depends on fallback | Fails | Decide per contract and impact of all Pods turning NotReady |

### 12.3. Completion Criteria

- `/livez` does **not** depend directly on Redis/Mongo state and never restarts Pods solely for external outages.
- `/readyz` returns accurate HTTP status codes matching defined traffic-acceptance capability; never returns 200 when the instance itself cannot fulfill its required contract.
- A single Mongo/Redis node failure does not automatically mark the entire service NotReady if defined requests remain serviceable.
- Probe responses are fast, bounded, and do not generate heavy load as Pod count scales.
- Charts/readbacks demonstrate correlation between health state, read/write capability, and live request outcomes across failure scenarios.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Putting DB ping in liveness | Database outage triggers application restart loops | Use only process/self-recovery state in liveness |
| Using aggregate health as readiness without defining a contract | Cache outage pulls Pods out of traffic even when reads/writes work | Separate health groups and capabilities |
| Checking only TCP or `PING` | False green despite missing permissions, quorum, writer, or shard | Test queries/capabilities along business paths |
| Running deep probes on every HTTP request | Causes query storms and adds latency during DB issues | Cache results, rate-limit, and bound concurrency |
| No probe timeout | Health endpoint hangs, blocking threads/pools | Bounded deadlines and stale-sample policies |
| Returning 200 with JSON DOWN | Kubelet treats the probe as passing | Return HTTP codes aligned with the health contract |
| Probing only the management port | Misses broken API HTTP listener | Probe the application serving port |
| No hysteresis | Pods flap Ready/NotReady continuously | Tune thresholds using real data |
| Marking all Pods NotReady when a shared dependency fails | Zero endpoints left, potentially blocking useful traffic | Design around service capabilities and fallbacks |
| Equating "node healthy" with data consistency | Differences in read/write concern, CL, routing | Verify capabilities and SLOs under the exact policy |

## 14. Operational Takeaways

A trustworthy health check is an **actionable signal**, not merely an endpoint returning `"UP"`. Clearly define what requires a process restart, what should stop an instance from receiving new traffic, and what simply degrades a capability.

For Java applications accessing MongoDB, Redis, Cassandra, and Neo4j, verify **read/write capability matching actual topology, consistency, and permissions**, while keeping frequent probes lightweight, time-bounded, and observable. Correlating readiness with request success rates and latency during failure scenarios is what proves probes truly reflect serviceability.
