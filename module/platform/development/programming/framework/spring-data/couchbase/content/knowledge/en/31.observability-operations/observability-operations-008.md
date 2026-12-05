# Managing Startup Time and Connection Recovery

In a system using **Spring Data Couchbase**, an application can start the JVM and Spring `ApplicationContext` yet **still not be able to read documents from Couchbase**. Even after running smoothly, the network can flicker, a Couchbase node can be replaced, the cluster can rebalance, certificates can expire, or the Query Service can be disrupted. Good operations is not just “calling `Cluster.connect(...)` once and trusting you are connected forever”.

Couchbase Java SDK 3.x initializes connections and fetches topology configuration **asynchronously/lazily**. `Cluster.connect(...)` can return while bootstrap is still running; `cluster.bucket(name)` likewise does not mean all KV sockets are ready. Therefore, **application startup time**, **time to readiness for traffic**, **per-KV/SQL++ operation timeout**, and **post-incident recovery time** are distinct budgets.

This lesson belongs to the **Observability and Operations** chapter of the **SPRING_DATA_COUCHBASE** module: building the Couchbase data access layer with document mapping, Repositories, `CouchbaseTemplate`, and SQL++; understanding buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to optimize availability, consistency, and operability.

> **Principle:** Reuse the Spring-managed `Cluster`; start up under a business-appropriate **readiness policy**; let the SDK orchestrate reconnection/topology on transient errors; classify timeouts and record **ambiguous** mutation states; use probes and telemetry to distinguish an application failure from a degraded Couchbase cluster. **Never create a new `Cluster` for every request or every disconnect.**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the stages from JVM/Spring startup to Couchbase bootstrap, bucket readiness, and serving the first request.
2. Distinguish `Cluster.connect()`, `Cluster.waitUntilReady(...)`, `Bucket.waitUntilReady(...)`, `ping()`, and `diagnostics()`.
3. Configure Spring Boot Couchbase connection strings, credentials, buckets, and timeouts for your target version.
4. Design a **fail-fast startup**, **degraded startup**, or **readiness-gated startup** strategy based on Couchbase criticality.
5. Use an `ApplicationRunner` to await bucket readiness with a **bounded time budget** when needed.
6. Distinguish Kubernetes `startupProbe`, `livenessProbe`, and `readinessProbe`.
7. Avoid putting cluster-wide Couchbase failures into liveness, which triggers restart storms.
8. Analyze DNS/SRV, TLS/truststores, seed nodes, alternate addresses, firewalls, and RBAC when bootstrap fails.
9. Distinguish `connectTimeout`, `kvTimeout`, `kvDurableTimeout`, `queryTimeout`, and business deadlines.
10. Understand SDK retry behavior and recovery limits; never build manual `disconnect/reconnect` loops around every exception.
11. Properly classify `AmbiguousTimeoutException`, `UnambiguousTimeoutException`, `RequestCanceledException`, and CAS/conflicts.
12. Use circuit breakers, bulkheads, backoff, and admission control during prolonged Couchbase outages.
13. Build observability for startup duration, readiness flapping, timeout reasons, endpoint health, and recovery time.
14. Design graceful shutdown, rolling deployments, and fault-injection tests.

## 2. A Startup Timeline Has Multiple “Ready” Milestones

~~~text
T0  JVM started
T1  Spring ApplicationContext creates beans
T2  Couchbase Cluster handle exists
T3  SDK receives cluster configuration/topology
T4  Bucket is opened and KV sockets are sufficient
T5  Data Service can read/write per application policy
T6  Query/Index/Search may become ready per separate needs
T7  Readiness = ACCEPTING_TRAFFIC
T8  First HTTP request flows through Repository/Template/SDK
~~~

T2 **does not equal** T4; T4 **does not equal** T6; T7 is an **application decision**, not a simple Couchbase state.

Metrics to separate:

| Metric | Start | End | Owner |
| --- | --- | --- | --- |
| `process_startup_seconds` | JVM start | Spring context started | JVM/Spring |
| `couchbase_bootstrap_seconds` | Client creation starts | Client has sufficient topology/endpoints per policy | SDK adapter |
| `couchbase_bucket_ready_seconds` | Open Bucket handle | `bucket.waitUntilReady` completes | SDK/application |
| `app_time_to_ready_seconds` | Container start | Readiness flips UP | Platform/application |
| `first_kv_request_latency` | Send first KV get | Response/error | SDK + Data Service |
| `recovery_time_seconds` | Loss of ability to serve | Recovered to SLO | Whole system |

Do not sum these numbers into one single “connect time” and raise every timeout blindly.

## 3. Java SDK Asynchronous Bootstrap

Per the Java SDK documentation, calling:

~~~java
Cluster cluster = Cluster.connect(
        connectionString, username, password);

Bucket bucket = cluster.bucket("shop");
Collection customers = bucket.scope("crm")
        .collection("customers");
~~~

does not necessarily wait for all sockets or topology to become ready before returning. Opening resources can finish **in the background**. The first operation sometimes absorbs remaining bootstrap time.

This explains a common symptom:

~~~text
Start app: logs Spring Boot started
First user request: KV get times out
Later requests: normal
~~~

This situation **may** be caused by incomplete bootstrap, or by DNS, TLS, RBAC, networking, or server overload. Never conclude solely from timing; cross-check SDK diagnostics/error context and logs.

**Note:** The SDK is thread-safe and shared across threads; never create a new client in a Repository/service on each call.

## 4. Reusing the Spring-Managed `Cluster` Is the Prerequisite for Recovery

In Spring Boot with `spring-boot-starter-data-couchbase` or the reactive starter, the framework auto-configures a shared `com.couchbase.client.java.Cluster` used by Spring Data Repositories and `CouchbaseTemplate`.

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import org.springframework.stereotype.Component;

@Component
public final class CustomerSdkGateway {
    private final Collection customers;

    public CustomerSdkGateway(Cluster cluster) {
        this.customers = cluster.bucket("shop")
                .scope("crm")
                .collection("customers");
    }

    public Collection sdkCollection() {
        return customers;
    }
}
~~~

Production should obtain `shop`/`crm`/`customers` from **trusted configuration**, not hardcoded strings if deployments vary.

Never do this:

~~~java
public Customer findById(String id) {
    Cluster cluster = Cluster.connect(url, user, password);
    try {
        return readWith(cluster, id);
    } finally {
        cluster.disconnect();
    }
}
~~~

Because every request starts a fresh bootstrap, burns resources, triggers repeated TCP/TLS handshakes, and turns transient network glitches into a **connection storm**.

**One shared `Cluster` does not mean only one TCP connection**: the SDK manages sockets to multiple internal nodes and services.

## 5. Basic Spring Boot Configuration

Example configuration (using platform-injected secrets/environment variables):

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET}"

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

This configuration applies to Spring Boot versions supporting these properties; check **Common Application Properties** for your pinned version.

- `spring.couchbase.connection-string`: bootstrap address; can use `couchbase://` or `couchbases://`.
- Supply Couchbase credentials via secrets—never commit passwords.
- `spring.data.couchbase.bucket-name` configures Spring Data's default bucket.
- `management.endpoint.health.probes.enabled` enables probe groups if not auto-enabled by the environment.
- `add-additional-paths` exposes `/livez` and `/readyz` on the main server port in supported Boot versions.

Never mix cluster A's connection string with cluster B's bucket name. Having a `Bucket` handle does not prove the bucket actually exists on the Server; run a readiness/operation check.

## 6. `waitUntilReady`: Wait with a Budget, Never Forever

~~~java
import java.time.Duration;
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;

Cluster cluster = /* Spring-managed bean */;

cluster.waitUntilReady(Duration.ofSeconds(15));

Bucket bucket = cluster.bucket("shop");
bucket.waitUntilReady(Duration.ofSeconds(20));
~~~

Differences:

- `Cluster.waitUntilReady` waits for the desired cluster state (online by default) per the SDK.
- `Bucket.waitUntilReady` waits for **that bucket's KV/Data Service** in addition to cluster state, useful for key-based Repository/Template calls.
- Overloads accept `WaitUntilReadyOptions` to pick target states/services per API support.
- `waitUntilReady` is a **bounded wait**, not infinite, and cannot “fix” bad DNS or credentials.
- On timeout, the application must decide whether to fail startup, stay unready, or operate degraded.
- Returning successfully once **does not guarantee** connections will never drop in the future.

The 15/20-second numbers are illustrative only. Choose based on SLOs, networking, deployment, and fleet startup scale.

## 7. Differences Between KV Readiness and Query Readiness

An app using only Repository `findById` by key needs the KV path. An app running SQL++ immediately after startup also needs the Query Service and appropriate indexes.

| Workload | Check to Consider | Do Not Infer |
| --- | --- | --- |
| KV GET/UPSERT | `bucket.waitUntilReady` and small KV request if needed | Indexes/GSIs are built |
| SQL++ read | Query Service reachable, valid query/plan/index | CAS/version unchanged |
| Search | Search Service + FTS index readiness | Zero index lag |
| Analytics | Analytics Service/dataset readiness | Data ingested up to current |
| Transaction | KV, metadata collection/transaction requirements | External brokers are ready |
| Replica read | Replica endpoints/topology | Strong consistency like active |

A successful `Cluster.waitUntilReady` does not prove schema/index/collection names, RBAC, or all business queries work. “Application ready” is a policy dependent on the capabilities **mandatory to serve**.

## 8. Three Startup Policies Worth Considering

| Policy | Behavior | Best For | Risk |
| --- | --- | --- | --- |
| **Fail-fast** | Startup fails if a critical dependency errors | Every request needs DB; no degradation possible | Deployments may fail during brief DB hiccups |
| **Start but unready** | HTTP/main process lives; readiness stays false until checks pass | Want pods alive to self-recover | Needs accurate readiness state/reporting and background checks |
| **Start degraded** | Serve DB-free features; Couchbase paths return controlled error/fallback | Clear cache/read-only/offline behavior exists | Easy to mask incidents or serve stale data |

A batch worker differs from an HTTP server: it can keep its scheduler alive without picking up new jobs while DB is unready, ready to recover. Never choose fail-fast merely because it is easy to code if cluster downtime sends the whole fleet into crash-restart loops.

## 9. Startup Gate with Spring `ApplicationRunner`

If a product **must not accept traffic before the KV bucket is ready**, a simple gate:

~~~java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public final class CouchbaseStartupGate
        implements ApplicationRunner {

    private final Cluster cluster;
    private final String bucketName;

    public CouchbaseStartupGate(
            Cluster cluster,
            @Value("${spring.data.couchbase.bucket-name}")
            String bucketName) {
        this.cluster = cluster;
        this.bucketName = bucketName;
    }

    @Override
    public void run(ApplicationArguments args) {
        Bucket bucket = cluster.bucket(bucketName);
        bucket.waitUntilReady(Duration.ofSeconds(20));
    }
}
~~~

`ApplicationRunner.run` executes before the app is marked **ready** under the standard Spring Boot lifecycle. If the readiness check throws, startup typically fails; **that is a fail-fast choice**, not degraded startup.

Ensure:

- At most one startup gate owns this responsibility (avoid many beans all blocking separately).
- Never block indefinitely; wait duration must fit well within the orchestrator's startup budget.
- Do not call `disconnect` if the gate fails when `Cluster` is Spring-managed.
- If only one bucket is needed, avoid waiting on unused services.
- Do not run heavy migrations/index builds inside the gate if you want predictable startup.
- Never log passwords or secret-bearing connection strings.

## 10. When You Do Not Want Startup to Fail: Decouple Readiness from Lifecycle

A service may need to stay **alive without accepting traffic** while Couchbase is not ready yet. In that case, avoid an `ApplicationRunner` throwing exceptions and killing the application context.

Design:

~~~text
Spring context starts
        |
        v
ReadinessState = REFUSING_TRAFFIC
        |
background bounded probe / state evaluator
        |
    +---+----+
    |        |
  Healthy  Unavailable
    |        |
  ACCEPT   REFUSE
    |
  Routes handle requests
~~~

Real implementations can use Spring `ApplicationAvailability`, `AvailabilityChangeEvent`, or a policy-driven `HealthIndicator`/readiness health group. **Never spin in a busy-loop** or run unbounded schedulers inside health endpoints; use background scheduled checks with backoff and hysteresis.

Consideration: default Spring Boot readiness transitions to `ACCEPTING_TRAFFIC` after startup. If you manage readiness dynamically, coordinate properly with lifecycle events so your custom component and Boot auto-published states do not race.

## 11. Multi-Layer Timeout Budgets

~~~text
HTTP client deadline          2 s
  Application service budget  1.5 s
    SDK KV timeout            1.0 s
      Internal retries        use remaining budget

Or on startup:
  Kubernetes startup budget  90 s
    Spring init              20 s
    Couchbase bucket ready   20 s
    Other startup checks     15 s
    Safety margin            35 s
~~~

These are **example numbers**, not defaults.

Timeout table:

| Timeout | Scope | Tuned For |
| --- | --- | --- |
| `connectTimeout` | Bucket open/connect per SDK | Connection/resource initialization |
| `kvTimeout` | Regular KV operations | Non-durable GET/INSERT/REPLACE |
| `kvDurableTimeout` | Durable KV mutations | Sync-write latency |
| `queryTimeout` | SQL++ Query Service requests | Query plan/index/data volume |
| `disconnectTimeout` | SDK shutdown wait | Drain/cleanup |
| `waitUntilReady(Duration)` | Bootstrap/endpoint readiness wait | Startup gate |
| HTTP/request timeout | Overall business call | Caller SLA |
| Kubernetes probes | Poll intervals/thresholds | Pod lifecycle |

A `kvTimeout` longer than the HTTP caller deadline lets the server process a request the client has already abandoned; for mutations, outcomes become ambiguous. Design **deadlines and idempotency together**.

## 12. Timeout Configuration in Spring Boot

Spring Boot provides SDK environment properties:

~~~yaml
spring:
  couchbase:
    env:
      timeouts:
        connect: 10s
        key-value: 2500ms
        key-value-durable: 10s
        query: 75s
        disconnect: 10s
~~~

These are **illustrative values matching typical defaults** in Spring Boot / Couchbase SDK 3.x docs, not a recommendation to raise timeouts. Verify exact property names and values for your Spring Boot version.

Some operations accept per-operation timeouts in SDK options. If only one reporting query is slow, overriding the timeout on that query makes far more sense than stretching the whole app's global KV budget.

**Warning:** Timeouts are a symptom, not a diagnosis. Raising `key-value` from 2.5s to 30s swells queues and pending HTTP threads without fixing DNS/TLS, index scans, overload, or hot keys.

## 13. Seed Nodes and Topology Discovery

In self-managed Couchbase Server, production should provide **multiple reachable seed nodes** in the connection string when not using a dedicated DNS-SRV endpoint:

~~~text
couchbase://node-a.example.com,node-b.example.com,node-c.example.com
~~~

The SDK contacts one seed node to fetch **cluster configuration and the real endpoint list**. Seeds are entry points, not an exhaustive “only use these nodes” list for the app's entire lifetime.

Consequently:

- One dead seed does not necessarily break bootstrap if another seed is reachable.
- You do not need to list every node, but list enough reliable bootstrap addresses.
- Never use a single static node IP and claim high availability.
- Topology changes (rebalance/failover) require the SDK to receive updated configs.
- Seed hostnames must resolve via DNS and route properly from **where pods actually run**, not just a developer laptop.
- Never put a load balancer/proxy in front that obscures/mutates the protocol in ways the SDK does not support.

For Couchbase Capella, **`couchbases://...` connection strings use DNS-SRV and TLS** per Capella docs; never replace it with static IPs without understanding DNS-SRV resolution.

## 14. DNS-SRV and Couchbase Capella

Capella commonly provides a hostname for DNS SRV lookup. An `UnknownHost` or bootstrap timeout may involve:

1. Pod DNS resolver failing to return large `SRV` records.
2. Broken CoreDNS/forwarders/network policies or stale cached records.
3. Wrong endpoint/region DNS host.
4. Network paths, IP allowlists, or security groups blocking client access to the cluster.
5. Client using `couchbase://` instead of `couchbases://` with Capella.
6. SDK/Java runtime too old for deployment/TLS features.
7. DNS returning hosts while firewalls block required service ports.

Do not blame every DNS-SRV failure on “wrong password”. Diagnose sequentially: **DNS → TCP/TLS → authentication → bucket/collection RBAC → service operation**.

SDK Doctor and DNS lookup commands in an **authorized operational environment** help pinpoint causes; never print passwords/credentials into logs or shell history.

## 15. TLS, Truststores, and Certificate Rotation

A `couchbases://...` connection requires a valid trust chain and certificate hostname. When TLS handshakes fail:

- Verify hostnames in certificate/SAN and connection string.
- Verify the JVM/container CA/truststore.
- Check certificate expiration/rotation dates.
- If a self-managed cluster uses a custom CA, configure root trust per your SDK version.
- Check whether corporate TLS-interception proxies are interfering.
- Verify system clocks/NTP because certificate validation depends on time.
- Never log private keys, passwords, tokens, or PEM contents.
- Never disable certificate verification as a “quick fix” in production.

A certificate change can allow **existing connections to keep working while new connections fail**. If timeouts happen only when the SDK reconnects or opens new sockets, inspect TLS/CA rotation instead of endlessly creating new `Cluster` instances.


## 16. NAT, Kubernetes, and `alternate addresses`

When Couchbase Server runs behind NAT, port forwarding, or inside Kubernetes, a client may bootstrap against a seed yet receive topology listing **unreachable internal addresses**:

~~~text
App pod -> seed.example.com:11207 [OK]
SDK receives cluster config:
  node1.internal.local:11207
  node2.internal.local:11207
Pod cannot resolve/route to the new addresses
=> Partial bootstrap, KV requests time out
~~~

Check Server advertised/alternate addresses, DNS, firewalls, ports, TLS certificate hostnames, and `io.networkResolution` (`default`/`external`) if required by network topology. The SDK usually picks the right network automatically, though complex NAT setups must be verified.

**Never hard-code a single seed IP** to bypass topology: after rebalance/failover the app will break again. Diagnose inside **the pod's network**, not just a developer laptop.

## 17. `ping()` and `diagnostics()` Are Two Different Kinds of Evidence

| API | Network I/O? | When to Use | Limitations |
| --- | --- | --- | --- |
| `cluster.ping()` | Yes | Actively test services/endpoints | Has cost; may open sockets |
| `bucket.ping()` | Yes | Test a bucket's KV endpoints | Does not validate all business queries |
| `cluster.diagnostics()` | No | Inspect socket/endpoint state currently known to SDK | May be stale |
| `waitUntilReady(...)` | Waits for readiness until deadline | Startup gate, controlled recovery | Cannot fix misconfiguration |

~~~java
var ping = bucket.ping();
System.out.println(ping.exportToJson());

var diagnostics = cluster.diagnostics();
System.out.println(diagnostics.state());
~~~

`diagnostics().state()` can be `ONLINE`, `DEGRADED`, or `OFFLINE` based on SDK socket states. This is a **client-side view**, not a guarantee every query/operation will succeed.

Never call active ping on **every HTTP request**, as it adds I/O and load while the cluster is degraded. Use a defined cadence/budget and cache/aggregate when needed.

## 18. Ping the Exact Service Your Workload Depends On

Per SDK documentation, cluster-level `ping` may omit KV services depending on Server version; to verify a **KV bucket**, use `bucket.ping()`.

Example scoping services to Query:

~~~java
import com.couchbase.client.core.service.ServiceType;
import java.util.EnumSet;
import static com.couchbase.client.java.diagnostics.PingOptions.pingOptions;

var queryPing = cluster.ping(
        pingOptions().serviceTypes(
                EnumSet.of(ServiceType.QUERY)));
~~~

Verify signatures/imports against your project's exact SDK version before use. A ping response does not prove Query indexes, schemas, or permissions are correct. A cluster can serve KV fine while Query Service or Search Service errors.

Readiness should bind to the **components actually required** for the capabilities being served.

## 19. Spring Boot Actuator Health and Readiness

With the right dependencies, Spring Boot Actuator can auto-create `CouchbaseHealthIndicator` or `CouchbaseReactiveHealthIndicator` alongside application state indicators `livenessState` and `readinessState`.

Common URLs:

~~~text
/actuator/health
/actuator/health/liveness
/actuator/health/readiness
/livez      (when add-additional-paths=true)
/readyz
~~~

Do not confuse `/actuator/health` with `/actuator/health/readiness`. Spring Boot **does not automatically include every external `HealthIndicator` in the readiness group by default**.

You can configure:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: "readinessState,couchbase"
~~~

This is a **policy choice**, not a default to enable everywhere. Verify that the Couchbase indicator actually exists, its component name, and your Boot version.

If Couchbase is a **shared dependency across all pods**, putting it in readiness can make all pods `UNREADY` simultaneously. Depending on ingress/load balancer, users may see connection refused or HTTP 503; weigh failover/routing/fallbacks carefully.

## 20. `startupProbe`, `livenessProbe`, and `readinessProbe`

| Probe | Question | When Failing Continuously | Should It Query Couchbase? |
| --- | --- | --- | --- |
| Startup | Has the pod finished starting? | Restart after startup budget | Only essential checks |
| Liveness | Is the process stuck/internally broken? | Restart pod | **Never** bind external dependencies |
| Readiness | Should the pod accept traffic now? | Remove from Service endpoints | Depends on critical path/fallbacks |

Kubernetes example with Spring Boot `add-additional-paths=true`:

~~~yaml
startupProbe:
  httpGet:
    path: /livez
    port: 8080
  periodSeconds: 5
  failureThreshold: 30

livenessProbe:
  httpGet:
    path: /livez
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
~~~

When the main web server starts slowly, `startupProbe` prevents liveness from killing the pod early while readiness still blocks traffic. If Actuator uses a separate management port, a UP management probe does not guarantee the main web server can accept requests. Choose paths/ports to match your deployment.

Thresholds like 5/10/30 are examples only; measure startup distributions and SLOs.

## 21. Why Not Put Couchbase in Liveness?

Shared cluster incident:

~~~text
Couchbase unavailable 90 seconds
  |
  +-- Pod A liveness DOWN -> restart
  +-- Pod B liveness DOWN -> restart
  +-- Pod C liveness DOWN -> restart
  +-- All pods simultaneously re-bootstrap while cluster is failing
  +-- Connection storm prolongs recovery
~~~

Restarting pods **cannot fix** external databases or networks, and discards in-flight work. Liveness should reflect JVM/event-loop health and conditions that a restart can actually cure.

Readiness can decide to halt traffic based on workload and fallbacks. Alerts should look at operation latency/timeout/error mix and backlogs, not solely a boolean `ClusterState`.

## 22. “Ready Enough” Differs by Endpoint

Example:

~~~text
GET /products/preview
    Permits stale cache <= 2 minutes if Couchbase errors.

POST /orders/confirm-payment
    Needs accurate KV/transaction; cannot degrade arbitrarily.

GET /health/readiness
    Policy based on the critical routes it must serve.
~~~

If Couchbase is unavailable yet only some routes require DB, pods can stay ready while critical routes return controlled `503`/`Retry-After` or accepted async jobs per contract. If the entire system depends on DB, readiness false may be cleaner.

Never fall back critical writes to “save in memory and return success” without a durable queue and reconciliation.

## 23. After Disconnection: SDK Manages Sockets and Topology

The SDK maintains infrastructure managing connections to Data/Query/Services. When a node goes offline, fails over, or hits a network glitch, the SDK **classifies errors, retries eligible requests, ingests updated topology, and recreates sockets**.

~~~text
T0  Cluster online
T1  KV node/network segment disconnects
T2  Some requests time out/retry/cancel
T3  SDK receives updated topology/vBucket map
T4  Sockets re-establish / traffic uses new endpoints
T5  New requests can succeed again
~~~

There is no guarantee every in-flight request succeeds or that it “reconnects in N seconds” under all conditions.

**Never call `disconnect()` then `Cluster.connect()` per exception.** It breaks Spring's lifecycle, drops in-flight work, multiplies clients/TLS handshakes, and sparks connection storms. Let the SDK manage recovery; rebuild clients only on explicit operational decisions (such as credential/cluster-target swaps under a safe procedure).


## 24. `BestEffortRetryStrategy` Does Not Mean Every Request Will Retry

Java SDK 3.x defaults to `BestEffortRetryStrategy`: requests may retry per `RetryReason` when semantics permit, within the operation's **timeout budget**.

Key points:

- Internal retries are not infinite; requests can still time out.
- `DocumentNotFoundException`, `CasMismatchException`, or RBAC denials **never** turn into “keep trying until it succeeds”.
- The SDK classifies non-idempotent operations safely; depending on request type, certain retry reasons disallow retries.
- A socket reset before/during dispatch can behave differently from an application-level error response.
- `ErrorContext` can reveal retry reasons and elapsed times.
- Adding Spring Retry/Reactor retries outside the SDK can push total attempts/latency higher than intended.
- Never override the retry strategy just to “catch everything”; callbacks on the SDK hot path must never block.

**Do not replace `BestEffortRetryStrategy` with custom logic ignorant of idempotency.** Timeouts/failures may stem from networking, server load, or configuration—not something fixed by retrying harder.

## 25. Classify Errors Before Deciding to Reconnect

| Category | Example | Handling |
| --- | --- | --- |
| Bootstrap/configuration | DNS/SRV broken, wrong TLS CA, wrong credentials | Fix config/network; do not retry infinitely |
| Transient transport | Socket reset, node failover, network flap | SDK manages sockets; bounded retries |
| Data semantics | `DocumentNotFoundException`, `DocumentExistsException` | Business outcome; do not reconnect |
| Optimistic locking | `CasMismatchException` | Re-read/merge preserving invariants |
| Authorization | RBAC denied on scope/collection | Fail closed; fix permissions |
| Query/index | Missing index or invalid SQL++ | Fix index/query; do not recreate `Cluster` |
| Capacity | High p99, rising queues, widespread timeouts | Backpressure/rate caps/capacity plan |
| Canceled | `RequestCanceledException` | Inspect retry/timeout/cancellation source |
| Ambiguous write | `AmbiguousTimeoutException` | Reconcile; do not retry blindly |

An error in **one KV request** does not prove the `Cluster` object cannot recover. Conversely, `diagnostics().state() == ONLINE` does not prove every operation is valid or authorized.

## 26. Mutations Can Succeed Before the Client Times Out

Timeline:

~~~text
T0  Client sends upsert(order::1001)
T1  Server writes successfully, CAS changes
T2  Response lost on network
T3  Client receives AmbiguousTimeoutException
~~~

If the app retries a stale body with a CAS-free `upsert`, it can overwrite another writer's update.

Safety policy:

1. Distinguish `AmbiguousTimeoutException` from `UnambiguousTimeoutException`.
2. Maintain a stable `commandId`/`idempotencyKey` for business writes.
3. On ambiguous writes, read back actual state and compare business events/payload/version.
4. On CAS conflicts, read–merge–replace per invariants with capped attempts.
5. Never report `failed, definitely not written` when the outcome is unknown.
6. When multiple documents must commit together, use a proper transaction context.
7. Never treat SDK reconnection as proof that retrying a write has no side effects.

In Spring Data Couchbase, entities with `@Version` use CAS for optimistic locking when Repositories/Templates update via supported paths. If a recovery job drops down to raw SDK `upsert` without CAS, it bypasses `@Version`: stale data can overwrite another writer's recent update. With direct SDK calls, use conditional `replace` with CAS or transaction/business-idempotency policies—never bypass version checks merely to force retries to succeed.

Read-only GETs can usually retry more simply, while still honoring deadlines, authorization, and capacity policies.

## 27. Application Retries Only with a Budget and Right Semantics

Example of a **read-only GET** permitted to retry:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<GetResult> read =
        Mono.defer(() -> collection.reactive().get(documentId))
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(150))
                    .filter(ex -> ex instanceof
                            UnambiguousTimeoutException))
            .timeout(Duration.ofSeconds(2));
~~~

`UnambiguousTimeoutException` is an illustrative filter choice, not an exhaustive list of transient errors. The SDK already performs internal retries; an extra app-level retry layer is **not needed by default**. Reactor `timeout` cancels the subscription, yet does not guarantee an already-dispatched network request stops executing.

Do not copy this snippet for `increment`, `upsert`, or payment HTTP calls without designing idempotency. Never wrap `retry(3)` around **an entire batch of writes**, as it can re-execute items that already succeeded.

## 28. Circuit Breakers and Bulkheads Keep Resources Stable

During prolonged database outages, thousands of requests waiting on timeouts can overload the process even with nonblocking network I/O in the SDK.

~~~text
HTTP ingress
    |
    +-- Admission/rate limiter
    +-- Circuit breaker per operation/service
    +-- Bulkhead/concurrency cap
    +-- Repository / Template / SDK
    +-- Error mapping / fallback / result
~~~

Design:

- An `OPEN` circuit stops sending every request to an unavailable cluster.
- `HALF_OPEN` admits only bounded probes/requests to check recovery.
- KV/Query/Search may need separate policies.
- 404/CAS conflicts must not trip the circuit as transport outages.
- On recovery, ramp traffic back gradually to avoid thundering herds.
- Rate-limit per tenant/pod/global budget so one tenant cannot hog all sockets.
- Business-critical writes must never “fall back to RAM and report success” without durable queues/reconciliation.
- Circuit breakers do not replace SDK topology/retries; they protect **application capacity**.

## 29. Backpressure: Bounding In-Flight Differs from Bounding Total Queues

Example:

~~~text
Ingress:   2,000 ops/s
DB capacity: 500 ops/s
Backlog:  +1,500 ops/s (if unrejected)
~~~

Even if `Flux.flatMap(..., 16)` limits inner operations to 16 per stream, 100 concurrent HTTP requests still allow 1,600 in-flight across those operators.

You need:

1. Input batch/body size caps.
2. Rate limiters and concurrency caps per service/pod/tenant.
3. Bounded queues with deadlines and rejection policies.
4. Never call `collectList()` on an unbounded stream.
5. Small retry budgets; avoid retrying whole write batches.
6. Measure queue length/oldest item age, timeouts, and OOM/GC.
7. Pause/throttle background jobs when OLTP saturates.
8. Slow-start when circuits close or the cluster recovers.
9. If traffic exceeds capacity long-term, scale resources or shed workload—not just raise timeouts.

## 30. Scheduled Jobs and Consumers Need Dedicated Recovery

A background worker may need to:

- Pause **accepting new work** when Couchbase is unavailable rather than crashing repeatedly.
- Maintain durable checkpoints/job state to resume after crashes.
- Never ack message brokers before business updates commit when required by contract.
- After ambiguous timeouts, reconcile before replaying.
- Use bounded concurrency for backfills when the cluster recovers.
- Set queue/outbox retention long enough to outlast outages.
- Provide `DEAD`/`UNKNOWN` states and human triage when retry budgets exhaust.
- Never create/close a `Cluster` per job.
- Measure backlog drain time and user-traffic p99 during backfills.

When failover outlasts job SLAs, transition to deferred or controlled-failure states per business contract. Never raise `kvTimeout` to minutes so every job holds pending resources indefinitely.

## 31. Observability for Bootstrap and Recovery

Suggested metrics table (application-owned names, not all emitted by the SDK itself):

| Metric | Meaning |
| --- | --- |
| `app_start_to_ready_seconds` | From process start to accepting traffic |
| `couchbase_startup_wait_seconds` | `waitUntilReady` duration in startup gate |
| `couchbase_startup_timeout_total` | Failed bootstrap wait counts |
| `couchbase_connection_state` | Client-side online/degraded/offline state per labeling |
| `couchbase_kv_request_p99` | KV tail latency |
| `couchbase_query_request_p99` | SQL++ tail latency |
| `couchbase_timeout_total` | Timeouts by service/operation/category |
| `couchbase_retry_reason_total` | Aggregated retry reasons |
| `readiness_transition_total` | Readiness UP↔DOWN transitions |
| `couchbase_recovery_duration_seconds` | From outage onset to SLO recovery |
| `sdk_connection_endpoint_count` | Open/degraded endpoints per client diagnostics |
| `client_pending_queue_items` | Backpressure during unavailability |

The Java SDK offers **LoggingMeter** and **Micrometer/OpenTelemetry** integration for operation latency percentiles. It also offers threshold/orphaned request logging and the Event Bus. Combine SDK metrics with Spring Boot Actuator, system/network metrics, and Server dashboards.

`ClusterState.ONLINE` does not replace end-to-end SLOs. Focus on **business request success/latency, pending workloads, and reconnect recovery**.

## 32. Logging and `ErrorContext` to Support Investigation

When a KV get times out, avoid logging only:

~~~text
java.lang.RuntimeException: Couchbase error
~~~

Log in controlled internal logs:

~~~text
operation=get
service=KV
bucket=shop
scope=crm
collection=customers
errorCategory=UNAMBIGUOUS_TIMEOUT
elapsedMs=2500
sdkRetryReason=...
traceId=...
pod=checkout-api-7d4
~~~

This is an **example log schema**; field names may differ from actual SDK `ErrorContext`. Useful sources:

- Exception hierarchy and `ErrorContext` for retry reasons and timings.
- SDK `ping()`/`diagnostics()` for service/endpoint states.
- Threshold Logging Tracer for slow operations.
- Orphaned response logs when responses arrive after the client deadline.
- Spring/Micrometer timers for request/business operations.
- Couchbase server node CPU/memory/disk and failover/rebalance logs.
- Infrastructure DNS/network/TLS handshake telemetry.
- SQL++ `requestId` and `clientContextId` when available.

**Never** log passwords, auth tokens, full connection strings with secrets, raw PII JSON, sensitive document keys, or full `ErrorContext` publicly. Never put document IDs or unique pod IDs into high-cardinality metric labels; keep logs/traces under separate redaction and retention.

## 33. Graceful Shutdown: Do Not Close `Cluster` Too Early

When Kubernetes sends `SIGTERM` / during a rolling deployment:

~~~text
T0  Readiness = REFUSING_TRAFFIC
T1  Stop accepting new requests/jobs
T2  Allow in-flight requests to finish within budget
T3  Flush/commit checkpoints and broker offsets per contract
T4  Spring ApplicationContext closes
T5  SDK Cluster disconnects / drains connections
T6  Process exits before terminationGracePeriod
~~~

Principles:

- For a Spring auto-configured `Cluster`, **let Spring manage shutdown**.
- Never call `disconnect()` inside business requests, `ApplicationRunner`, or health endpoints.
- If the application **manually instantiates** a separate `Cluster`, manage `disconnect` in the proper lifecycle owner.
- SDK `disconnectTimeout` bounds drain waiting; it does not guarantee all pending writes committed.
- A request killed mid-mutation may have an unknown outcome, requiring idempotency/reconciliation.
- Liveness should not flip DOWN merely because graceful shutdown began; readiness is the right signal.
- Order `terminationGracePeriodSeconds`, HTTP graceful shutdown, and job cancellation budgets cleanly.
- Test rolling restarts under active traffic—not only `System.exit(0)` while idle.


## 34. Rolling Deployments and Startup Budgets

A rollout spinning up many pods that bootstrap to Couchbase simultaneously creates connection pressure. If old pods terminate **before new pods become ready**, the app loses capacity even though the database is fine.

Coordinate:

- `maxSurge`/`maxUnavailable` and desired replicas per SLO.
- `startupProbe` with enough budget for cold start, and `readinessProbe` matching policy.
- `terminationGracePeriodSeconds` long enough to drain requests/jobs.
- Sufficient CPU/memory for TLS handshakes, DNS, and initial SDK config.
- Never build GSIs or migrate data on **every replica** inside startup gates.
- Stagger rollouts if the cluster is currently rebalancing or overloaded.
- Keep rollback images/configs ready if new pods fail TLS/RBAC/bucket readiness.
- Track `time_to_ready` p50/p95/p99 per release and cluster topology.

Example:

~~~text
6 pods serving
  -> Start at most 2 new pods
  -> Wait for bucket readiness / HTTP readiness
  -> Shift traffic cleanly
  -> Drain/terminate old pods
  -> Repeat
~~~

## 35. Secret, Certificate, and DNS Rotation at Runtime

| Change | Symptom | Policy |
| --- | --- | --- |
| DB password/account | New connections fail auth | Planned overlapping rotation |
| TLS root CA | Handshakes fail on reconnect | Roll out truststore/bundle first |
| Server certificate | Hostname/expiry mismatch | Check SAN/chain/clock |
| DNS-SRV | New pods fail, old pods still run | Check resolver/TTL |
| Firewall/security group | Certain service ports unreachable | Fix routing/policy |
| RBAC scope/collection | GET/Query get permission denied | Fix permissions; do not raise timeouts |
| Cluster advertised addresses | Seed bootstraps, yet KV times out | Fix alternate addresses |

Do not assume the SDK automatically reloads new credentials from environment variables or JVM truststores when secrets change. Depending on configuration, you may need **controlled client replacement / rolling restarts** with draining—never reconnect the entire fleet at once.

## 36. Runbook: Bootstrap Failure

Root-cause sequence:

1. **Scope:** do all pods fail or only one zone/namespace?
2. **Stage:** Spring bean creation, `waitUntilReady`, or first KV request?
3. **Config:** `couchbase://`/`couchbases://` scheme, bucket, credentials, active profile.
4. **DNS:** do A/AAAA/SRV records resolve from **the same pod network**?
5. **TCP:** are seeds and topology endpoints reachable on the right ports?
6. **TLS:** certificate chain, hostname, truststore, expired CA, system clock.
7. **RBAC:** does the user have rights on the target bucket/scope/collection?
8. **SDK:** check diagnostics, bootstrap logs, and redacted `ErrorContext`.
9. **Server:** node/service status, rebalance, failover, bucket existence, overload?
10. **Decision:** fix the underlying fault, throttle simultaneous bootstrap, or roll back; never raise timeouts blindly.

### Easy-to-Distinguish Signatures

~~~text
UnknownHost / DNS SRV lookup failed
  -> DNS/resolver/endpoint

TLS handshake/certificate exception
  -> CA/truststore/hostname/rotation

Authentication/Authorization
  -> Secrets, RBAC, scope

WaitUntilReady timeout
  -> Endpoints/network/Server capacity; not automatic proof to raise timeout

KV timeout only on first request
  -> Check lazy bootstrap, yet still investigate DNS/TLS/network

KV GET OK, SQL++ fail
  -> Query Service, GSI/index, query syntax/RBAC
~~~

## 37. Runbook: Disconnection While Serving

1. **Never** mass-`disconnect/connect` or restart all pods over a handful of KV timeouts.
2. Slice errors by KV/Query/Search, endpoint, tenant, and availability zone.
3. Use `diagnostics()` (passive) and `ping()` at a sensible cadence; avoid ping floods.
4. Check node failover/rebalance, DNS/TLS/secret rotations, and network events.
5. Shed/bound traffic with circuit breakers and bulkheads; pause low-priority jobs.
6. Log `UNKNOWN` on ambiguous mutation timeouts and reconcile rather than blindly retrying.
7. Preserve worker checkpoints/queue state; never ack brokers before durable business commits.
8. Once endpoints respond, half-open circuits and ramp traffic up in steps.
9. Declare recovery only when p95/p99, success rate, and backlogs return to SLO thresholds.
10. Record incident timeline, root cause, change plan, and runbook follow-ups.

One passing `ping` does not prove the system can handle pre-outage peak load yet.

## 38. Symptom and Action Matrix

| Symptom | Initial Hypothesis | What to Collect |
| --- | --- | --- |
| First request very slow | Lazy bootstrap | First KV request timing, startup milestones |
| New pods fail, old pods OK | DNS/secret/cert rotation | Config/version, TLS, and DNS |
| Cluster `DEGRADED`, GET still OK | Auxiliary endpoint unreachable | Per-service diagnostics |
| Cluster `ONLINE` yet p99 high | Overload/hot key/network | Server CPU, SDK operation percentiles |
| Query fails, KV healthy | Index/Query Service/RBAC | Query error context, `EXPLAIN` |
| CAS mismatches rising | Writer contention | BusinessVersion/CAS logs |
| Unambiguous timeouts rising | Latency/budget/network | Retry reasons, endpoints/queues |
| Ambiguous mutation timeout | ACK lost after write | CommandId/current state |
| Readiness flips UP/DOWN constantly | Sensitive probe / missing hysteresis | Probe history, app load |
| Liveness fails during DB outage | Wrong probe dependency | Health group / probe config |
| Shutdown drops pending writes | Grace period too short | SIGTERM timeline / in-flight requests |

## 39. Integration Tests for Startup and Readiness

Run against a compatible Couchbase Server and Spring Boot environment, not only a mocked `Cluster`.

**A — Healthy start**

~~~text
Given bucket is reachable
When Spring Boot app starts
Then only one shared Cluster bean exists
And startup gate waitUntilReady completes
And readiness transitions UP after startup tasks
~~~

**B — DB unavailable, fail-fast policy**

~~~text
Given seed endpoints are unreachable
When app starts
Then startup fails within bounded budget
And does not loop infinitely or leak clients
~~~

**C — Degraded startup**

~~~text
Given app intentionally supports degraded mode
When Couchbase is unavailable
Then process stays alive
And readiness reflects critical routes
And independent routes keep serving if policy permits
~~~

**D — Health groups**

~~~text
Liveness does not depend on Couchbase outages
Readiness reflects policy
Verify /livez if additional paths are configured on main server port
/readyz works on the main port when enabled
~~~

These Given/When/Then blocks are test specifications; implement them with Testcontainers or a Couchbase test environment per your requirements and authorized access.

## 40. Fault Injection Should Cover Both Bootstrap and Recovery

| Fault | Expected Behavior |
| --- | --- |
| All seeds offline before boot | Bounded startup wait, no hang |
| One seed lost, others up | Bootstrap still succeeds |
| DNS-SRV error | Clear DNS diagnostics, no credential leak |
| Untrusted TLS CA | Fails safely without disabling verification |
| Wrong password/RBAC | No infinite retries |
| Missing bucket | Readiness/gate reports accurately |
| Query Service down, KV OK | Degraded policy works properly |
| Node failover/rebalance | Clear SDK recovery and timeout metrics |
| 30-second network partition | Circuits/queues bound resource usage |
| RTT increases 10x | Rising tail latency/timeouts observed |
| Ambiguous write timeout | No double-apply on retry |
| `SIGTERM` mid-mutation | Drain and reconciliation |
| 50 pods starting simultaneously | No out-of-budget connection storm |
| Certificate rotation | Rolling plan for old/new pods |

Run fault injection only in isolated staging/test clusters; never cut production networks without risk plans and approvals.

## 41. Performance and Measuring Recovery Time

Benchmark at minimum:

~~~text
Cold start, warm start
Normal vs. high network RTT
Lost seed, node failover/rebalance
Query Service down, KV healthy
TLS/DNS rotation
Peak traffic concurrent with backfill
~~~

Track:

- `time_to_ready` p50/p95/p99.
- First KV latency vs. steady-state KV latency.
- Query p95/p99 and Index freshness if required by domain.
- Recovery duration from outage onset back to SLO compliance.
- Readiness flapping, restart counts, and pending work.
- SDK timeouts (ambiguous/unambiguous) and retry reasons.
- JVM heap/GC/CPU, connections, and broker/job backlogs.
- Concurrent booting pods and rolling deployment duration.

Do not “optimize” startup by removing readiness checks and dumping errors onto the first user request. Conversely, do not fire so many active probes that the app overloads itself and boots more slowly.


## 42. Reactive Startup and Recovery Must Not Block the Event Loop

The reactive SDK provides:

~~~java
import reactor.core.publisher.Mono;
import java.time.Duration;

Mono<Void> ready =
        cluster.reactive()
                .waitUntilReady(Duration.ofSeconds(20));
~~~

`Mono<Void>` is a **Publisher**; the application must tie its subscription/lifecycle into readiness state or startup orchestration.

Mistakes:

~~~java
Mono<Void> stillBlocking = Mono.fromRunnable(
        () -> cluster.waitUntilReady(Duration.ofSeconds(20)));
~~~

`Mono.fromRunnable` above **still runs the blocking wait on the subscribing thread**; wrapping blocking code in a Publisher does not magically make I/O nonblocking. Likewise, `Mono.just` does not prevent blocking expressions evaluated before constructing the `Mono`.

Never do this:

~~~java
public Mono<Customer> getCustomer(String id) {
    cluster.waitUntilReady(Duration.ofSeconds(30));
    return repository.findById(id);
}
~~~

because the first line blocks the calling thread, especially when WebFlux handlers run on event loops.

Choose one of two approaches:

1. A synchronous startup gate in `ApplicationRunner` **before** the web app receives traffic, with a clear budget.
2. A nonblocking readiness workflow using `ReactiveCluster.waitUntilReady`, updating app readiness state cleanly in the lifecycle without unsupervised fire-and-forget subscriptions.

Never call `block()` on an event loop; if legacy blocking APIs are unavoidable, isolate them onto a bounded scheduler and do not treat them as true reactive I/O. A `Mono` completing ready **does not guarantee eternal uptime** — continue monitoring runtime health and operation errors.

## 43. Rules for Choosing Timeouts and Probes by Workload

| Workload | Startup Gate | Runtime Timeout | Failure Policy |
| --- | --- | --- | --- |
| Key-only KV API | `bucket.waitUntilReady` or KV readiness gate | KV budget per HTTP SLA | 503/defer when unavailable |
| SQL++ search/sort API | KV + Query/index readiness if mandatory | Separate Query timeout | Query breaker without killing separate KV routes |
| 100k-doc batch import | Flexible worker startup, checkpoints | KV timeout + job deadline | Per-item retry/idempotency |
| Multi-doc transaction | Proper transaction config | Transaction timeout + commit semantics | Reconcile ambiguous |
| Search/Analytics report | Service-specific readiness if critical | Separate Search/Analytics budget | May serve cached/as-of reports |
| Event consumer | Queue retention and nack/defer policy | DB write deadline + broker ack budget | Never ack before durable commit |
| Cache-first read-only API | Intentional degraded mode | Cache TTL + Couchbase fallback policy | Stale label and separate SLO |

**No single global timeout is optimal for every service.** Separate cold-start allowances from steady-state latency, transaction deadlines from KV timeouts, and network bootstrap from business database readiness.

## 44. Anti-Patterns That Trigger Cascading Failures

| Anti-Pattern | Harm | Fix |
| --- | --- | --- |
| `Cluster.connect` per request | TCP/TLS/bootstrap storm | Use Spring-managed `Cluster` |
| `disconnect/reconnect` on every KV timeout | Breaks in-flight, spikes errors | Let SDK recover; classify errors |
| Trusting `cluster.bucket` means KV is ready | First-request timeouts | `bucket.waitUntilReady` when needed |
| Infinite wait inside `@PostConstruct` | Hung startup, probe kills | Bounded gate / clear lifecycle |
| Putting Couchbase indicator in liveness | DB outage → whole fleet restarts | Intrinsic liveness, policy-driven readiness |
| Raising all timeouts when p99 rises | Swelling queues, masked root cause | Analyze logs/metrics/network |
| Query Service errors → restart `Cluster` | Does not fix indexes/schemas | Check Query/index/RBAC |
| Ignoring DNS-SRV / alternate addresses | Half-baked bootstrap | Check real topology from pod |
| Disabling TLS verification for speed | Security breach | Fix certificate/CA/hostname |
| `diagnostics ONLINE` = all operations OK | False-positive readiness | Per-service/critical-op health |
| Pinging entire cluster every 100 ms | Extra load, socket churn | Sampling/cadence/caching |
| Retrying an entire batch of writes | Duplicates, lost updates | Per-key idempotency/reconcile |
| Retrying CAS mismatch with blind `upsert` | Lost updates | Read–merge–replace with CAS |
| Fail-open write “success” when DB down | Data loss | Durable queue/defer/controlled 503 |
| Unbounded `collectList` during outage | OOM/GC | Stream/queue bounds |
| Shutting down `Cluster` before draining | In-flight writes canceled | Spring graceful shutdown |
| Never testing rotation/failover | Works only on happy path | Fault injection + runbooks |

## 45. Pre-Production Deployment Checklist

### Startup and Configuration

- [ ] One owner manages `Cluster`, `Bucket`, and lifecycle; no per-request connect.
- [ ] Connection string and seeds/SRV match the environment.
- [ ] `couchbases://`, TLS/CA, authentication, and RBAC match deployment.
- [ ] NAT/alternate addresses, DNS, and network ports verified **from pods**.
- [ ] Clear fail-fast/degraded/unready policy documented.
- [ ] `waitUntilReady` at Cluster/Bucket level scoped to workload with bounded timeout.
- [ ] Startup budget compatible with Kubernetes `startupProbe` / rolling releases.
- [ ] Spring Boot properties/timeouts verified against actual pinned version.

### Runtime and Recovery

- [ ] Liveness decoupled from external Couchbase outages.
- [ ] Readiness reflects critical dependencies and fallbacks.
- [ ] SDK retries and app retries share a bounded attempt/time budget.
- [ ] Transient errors separated from business conflicts/auth/schema errors.
- [ ] Ambiguous mutations have idempotency/reconciliation.
- [ ] Appropriate circuit breakers, bulkheads, bounded queues, and rate limits in place.
- [ ] Workers/jobs have checkpoints and post-outage recovery.
- [ ] KV/Query/Analytics/Search/transaction timeouts kept separate rather than conflated.
- [ ] Traffic ramps back gradually after failover without a retry storm.

### Observability and Testing

- [ ] Track `time_to_ready`, KV/Query p99, timeouts, retries, and recovery SLOs.
- [ ] SDK `ping`/`diagnostics` used with bounded cost and per-service scope.
- [ ] `ErrorContext`/threshold/orphan logs properly redacted.
- [ ] Secrets and document keys excluded from metric labels.
- [ ] Integration tests cover bootstrap, fail-fast/degraded modes, and readiness.
- [ ] Fault injection covers DNS/TLS/RBAC/network/rebalance.
- [ ] Rolling deployments, graceful shutdown, and cert rotation tested.
- [ ] Runbooks have clear owners, rollback criteria, and incident follow-ups.

## 46. Hands-On Exercises

**Part A — Startup**

1. Connect Spring Boot + Spring Data Couchbase to a test cluster.
2. Configure env `COUCHBASE_CONNECTION_STRING`, username/password, and bucket.
3. Inject `Cluster` into an adapter; verify no new `Cluster` is created per request.
4. Measure Spring startup, `bucket.waitUntilReady`, and first KV get times.
5. Add `CouchbaseStartupGate` with a 20-second budget (example only).
6. Stop the cluster before starting the app; verify bounded fail-fast behavior.
7. Switch to an intentional unready/degraded policy and compare.

**Part B — Probes**

1. Enable Actuator liveness/readiness.
2. Expose `/livez` and `/readyz` on the main port if supported by your Boot version.
3. Create a test deployment with `startupProbe`/`livenessProbe`/`readinessProbe`.
4. Induce a DB outage in staging and verify **liveness does not restart pods** solely over the DB.
5. Test readiness with/without the Couchbase indicator; explain the all-pods-unready trade-off.
6. Measure readiness transitions/hysteresis and traffic router behavior.
7. Verify `/actuator/health` differs from `/actuator/health/readiness`.

**Part C — Reconnect and Retries**

1. Inspect `cluster.diagnostics()` and `bucket.ping()` under normal conditions.
2. Network-partition one node in a test environment.
3. Observe KV p99, timeouts, retry reasons, and server topology.
4. Restore the node and measure recovery time back to SLO without creating a new `Cluster`.
5. Trigger a CAS mismatch and demonstrate that reconnecting does not solve business conflicts.
6. Simulate an ambiguous mutation timeout and design reconciliation.
7. Test background workers/backlogs while the cluster is down, avoiding retry storms.

**Part D — TLS/Rotation and Shutdown**

1. Verify DNS SRV and network endpoints from inside a pod.
2. Test a wrong truststore in staging and observe TLS failure behavior.
3. Write a rolling-deployment plan for CA/credential rotation.
4. Send `SIGTERM` with 100 in-flight operations and verify the shutdown budget.
5. Verify jobs/consumers never ack early before DB commits.
6. Write an incident runbook based on the symptom table in section 38.

## 47. Self-Check Questions

1. Why does `Cluster.connect()` returning not prove the KV bucket is ready?
2. How does `Bucket.waitUntilReady` differ from `Cluster.waitUntilReady`?
3. Does one successful `waitUntilReady` guarantee no future timeouts?
4. Why should the Spring-managed `Cluster` be reused?
5. What can cause a first-request timeout?
6. When should you pick fail-fast, start-but-unready, or degraded start?
7. How can an `ApplicationRunner` gate cause startup to fail?
8. How does `livenessProbe` differ from `readinessProbe` and `startupProbe`?
9. Why should external Couchbase health not be put into liveness?
10. If all pods go unready during a DB outage, how can the load balancer react?
11. How do `cluster.ping()` and `cluster.diagnostics()` differ regarding network I/O?
12. Why consider `bucket.ping()` when checking KV?
13. Does `ClusterState.ONLINE` mean every Query and index is healthy?
14. How do `connectTimeout` and `kvTimeout` govern different phases?
15. Why is raising timeouts not a universal fix?
16. How do DNS SRV and alternate addresses affect bootstrap?
17. When certificates rotate, why might old pods stay OK while new pods fail?
18. Does the SDK automatically retry every error forever?
19. When is `DocumentNotFoundException` not a reason to reconnect?
20. Does `AmbiguousTimeoutException` mean the mutation definitely failed?
21. How can application retries and SDK retries create a retry storm?
22. How does a circuit breaker help during prolonged cluster outages?
23. Why does `flatMap(..., 16)` not cap total system operations at 16?
24. Which metrics prove **true recovery** instead of just an UP ping?
25. Why must traffic drain before Spring shuts down `Cluster`?
26. Which fault tests prove startup and rolling deployments are resilient?

## 48. Official Documentation and Version Cross-Check

- [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): Cluster lifecycle, seed nodes, TLS, alternate addresses, `waitUntilReady`, and resource sharing.
- [Couchbase Java SDK — Hello World](https://docs.couchbase.com/java-sdk/current/hello-world/start-using-sdk.html): lazy bucket open, `bucket.waitUntilReady`.
- [Couchbase Java SDK — Client Settings](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html): `kvTimeout`, `kvDurableTimeout`, `connectTimeout`, `queryTimeout`, and `disconnectTimeout`.
- [Couchbase Java SDK — Health Check](https://docs.couchbase.com/java-sdk/current/howtos/health-check.html): `ping()`, `diagnostics()`, service types, and endpoint states.
- [Couchbase Java SDK API — Cluster](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/Cluster.html): `waitUntilReady`, `ping`, `diagnostics`, `disconnect`.
- [Couchbase Java SDK API — Bucket](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/Bucket.html): `Bucket.waitUntilReady` and KV endpoints.
- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): `BestEffortRetryStrategy`, `RetryReasons`, timeout ambiguity, and idempotency.
- [Couchbase Java SDK — Troubleshooting Cloud Connections](https://docs.couchbase.com/java-sdk/current/howtos/troubleshooting-cloud-connections.html): Capella DNS-SRV, SDK Doctor, allowlists, TLS.
- [Couchbase Java SDK — Metrics Reporting](https://docs.couchbase.com/java-sdk/current/howtos/observability-metrics.html): SDK LoggingMeter, Micrometer/OpenTelemetry.
- [Couchbase Java SDK — Slow Operations Logging](https://docs.couchbase.com/java-sdk/current/howtos/slow-operations-logging.html): threshold/orphaned tracing, operation latencies.
- [Couchbase Java SDK — Logging](https://docs.couchbase.com/java-sdk/current/howtos/collecting-information-and-logging.html): Event Bus, SLF4J, and log redaction.
- [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html): Couchbase auto-configuration, connections, `spring.couchbase.env.timeouts`, bucket.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): current Couchbase property names.
- [Spring Boot — Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): Couchbase HealthIndicator, liveness/readiness, startupProbe, `add-additional-paths`, and external-dependency policies.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): mapping, Repositories, and KV/SQL++ data.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `retryWhen` and cancellation.

**Version constraints:** Examples illustrate Couchbase Java SDK **3.x** with compatible Spring Data Couchbase and Spring Boot. Bean names, properties, `PingOptions` signatures, default timeouts, Event Bus, and Kubernetes probes must be verified against your pinned dependencies. Compile and test against your real topology, network, and Server before deployment. This STEP 4 article **does not replace STEP 6 subject-matter Content QA**.

> **Remember:** **Bootstrap completion, readiness to serve, and post-failure recovery are three distinct states**. Wait for the right `Bucket`/service with a bounded budget, keep `Cluster` managed by Spring, decouple liveness from external outages, let the SDK handle reconnections, cap retries/queues, preserve write idempotency, and measure recovery by user-facing SLOs — not merely an `ONLINE` status in diagnostics.
