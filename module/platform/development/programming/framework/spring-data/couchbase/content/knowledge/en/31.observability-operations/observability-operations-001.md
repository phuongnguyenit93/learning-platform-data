# Checking Application Connectivity and Readiness

## 1. Problem: The Application Has Started but Cannot Serve Users Yet

A Spring Boot service prints `Started OrdersApplication` and HTTP port 8080 is open, yet `GET /orders/order::1001` returns an error because Couchbase is unreachable. Another time, Couchbase Key–Value (KV) works, but the SQL++ query `findByCustomerId(...)` times out because the Query Service or an index is not ready yet.

These two symptoms raise the core question of the **Observability and Operations** chapter:

> How do you verify that an application is alive, eligible to receive traffic, and able to use the Couchbase capabilities the business actually needs — without turning health check endpoints into a source of overload or pointless restarts?

This lesson belongs to the **SPRING_DATA_COUCHBASE** module: building a Couchbase data access layer with Spring Data using document mapping, Repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, indexes, TTL, CAS, transactions, and choosing reactive APIs to balance performance, consistency, and operability.

**After this lesson, you should be able to:**

1. Distinguish **connectivity**, **liveness**, **readiness**, **startup**, and **deep functional checks**.
2. Understand the meaning of Spring Boot Actuator `/actuator/health`, `/actuator/health/liveness`, and `/actuator/health/readiness`.
3. Configure health groups with or without Couchbase depending on business contracts and topology.
4. Verify the right bucket/scope/collection, KV permissions, Query Service, secondary indexes, and network/TLS path when needed.
5. Understand the assurance level of a KV `exists`, SDK ping, `SELECT RAW 1`, and a real business query.
6. Create Kubernetes startup/liveness/readiness probes that do not use a database outage to decide to restart the process.
7. Write a minimal KV `HealthIndicator` and test health endpoints in an isolated environment.
8. Build a runbook for investigating connection failures, appropriate alerts, timeouts, and safe degradation.
9. Distinguish connectivity from CAS, durability, TTL, scan consistency, transactions, and index freshness.

**Principle:** A health endpoint must answer **one well-defined question**; an `UP` result is not a certification that all business operations will always succeed.

## 2. Three-Plane Model: Application, Couchbase, and Traffic Routing Path

~~~mermaid
flowchart TD
    LB["Kubernetes Service / Load Balancer"] --> WEB["Spring Boot HTTP API"]
    WEB --> CACHE["Optional: cache / circuit breaker"]
    WEB --> REPO["Spring Data Repository / CouchbaseTemplate"]
    REPO --> SDK["Couchbase Java SDK"]
    SDK --> KV[("Data Service / KV")]
    SDK --> QUERY[("Query Service / SQL++")]
    QUERY --> INDEX[("Index Service / GSI")]
    SDK --> OTHER["Other services if used"]
    K8S["Kubernetes probes"] --> LIVE["Liveness / Startup"]
    K8S --> READY["Readiness"]
    READY -. "May check dependencies" .-> SDK
~~~

An API can accept HTTP requests yet fail to process an Order. An SDK client can be initialized successfully in memory without completing the required network operations. A KV probe can succeed while a field-based query lacks a secondary index.

You must identify **the path the application actually needs to verify**, rather than only asking “Is Couchbase up?” at too coarse a level.

## 3. Five Concepts That Must Not Be Confused

| Concept | Question | Common Operational Reaction |
| --- | --- | --- |
| **Startup** | Has the application completed the initialization required to serve? | Prevents liveness/readiness from being evaluated too early during slow startup |
| **Liveness** | Is the process stuck to the point where it needs to be restarted? | The orchestrator can restart the container when it is truly not alive |
| **Readiness** | Should this instance receive new requests right now? | Temporarily removes the instance from endpoint routing when not ready |
| **Dependency health** | Are KV, Query Service, or external systems responding within the check budget? | Affects readiness/alerting depending on criticality |
| **Deep functional check** | Does an operation with the right keyspace, permissions, index, and business logic work? | Synthetic monitor, smoke/integration test, controlled diagnostics |

### 3.1. Liveness Is Not a Couchbase Check

If Couchbase is temporarily unavailable while the JVM still handles requests, logs, performs bounded retries, and recovers when connectivity returns, restarting every Spring Boot pod usually **does not make Couchbase recover**. On the contrary, simultaneous restarts can trigger a connection storm and worsen the outage.

Liveness should reflect the health of **the process itself**. If dependency awareness is needed, it is usually placed in readiness or a dedicated diagnostic endpoint.

### 3.2. Readiness Is Not Simply “The Database Must Always Be UP”

If every endpoint of the Orders service depends on Couchbase, losing KV connectivity may render the instance unable to serve useful traffic. However, if some endpoints can still serve from cache or the service can degrade intentionally, lowering the readiness of **the entire pod** may be inappropriate.

Moreover, if many pods depend on the same failing Couchbase cluster, marking every pod NotReady may leave the Service with **no endpoints to receive traffic**. That might be the desired behavior for an API with a strict data-source requirement, or it might trigger a cascading outage in neighboring systems. You must decide from the service contract rather than imposing a one-size-fits-all configuration.

### 3.3. Health-Check Success Does Not Equal Business Correctness

A successful KV `exists("__probe__")` only proves that a KV request was processed under the current context/credentials. It does not prove that a CAS `save` succeeds, a multi-document transaction commits, SQL++ has an index, or the Query Service has sufficient throughput.

## 4. Define the Readiness Contract Before Configuring

Suppose an application managing customers and orders exposes these endpoints:

| Endpoint | Minimum Dependency | Impact When Dependency Fails |
| --- | --- | --- |
| `GET /orders/{id}` | Active KV path, right collection and read permissions | May return an error if no alternative source exists |
| `POST /orders` | KV mutation, write permissions, idempotency | Must not report success before write confirmation |
| `GET /customers/{id}/orders` | Query Service, GSI, right scope/collection and query plan | May time out / lose ability to search by field |
| `GET /reports/orders` | SQL++ or separate read model/reporting store | May degrade depending on SLO |
| `GET /public/config` | May not need Couchbase | Can still serve |
| `GET /actuator/health/liveness` | Spring Boot process/availability | Should not depend on Couchbase |

From this table, state clearly:

- **Minimum readiness:** the instance can accept requests and connect to KV if most traffic strictly requires KV.
- **Query-path readiness:** can be measured separately when SQL++ is a core dependency; it is not necessary to hit the Query Service every few seconds in liveness.
- **Deep business probe:** verifies permissions, indexes, and mapping results in a periodic synthetic or smoke test, **not on every Kubernetes probe**.

Every decision must have a **timeout budget**, error handling, and a clear consequence if all instances simultaneously mark themselves NotReady.

## 5. Connection Configuration: The Right Address Is Not Enough

Example Spring Boot application using the Spring Data Couchbase starter:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Illustrative configuration:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: YOUR_COUCHBASE_USERNAME
    password: YOUR_COUCHBASE_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

Actual parameters must come from a secret manager/environment variables—never commit real credentials. For appropriate TLS connections, the connection string can use the `couchbases://` scheme along with the environment's required certificate/trust configuration.

**What the configuration above does not guarantee:**

- Scope `sales` and collection `orders` already exist.
- The user has KV read/write permissions on the intended collection.
- The Query Service is available and the user has SQL++ permissions.
- The secondary index serving `findByCustomerId(...)` is online.
- The TLS chain, hostname, DNS, and network policy from the pod to every node/service are valid.
- Queries meet latency SLOs during an Index Service backlog.

Do not treat Spring reading YAML and creating a `Cluster` bean as proof that every access path is actually clear.

## 6. Network Connectivity Is a Multi-Stage Process

A sensible investigation chain:

~~~mermaid
flowchart TD
    A["Spring initializes SDK"] --> B["DNS resolution / seed nodes"]
    B --> C["TCP / TLS handshake"]
    C --> D["Cluster bootstrap/config"]
    D --> E["Authenticate and open bucket"]
    E --> F["KV request to collection"]
    F --> G["SQL++ query to Query Service"]
    G --> H["Access required GSI"]
~~~

Each stage can fail independently:

1. **DNS/seed:** wrong address, DNS fails to resolve, private endpoint unreachable.
2. **Firewall/network policy:** TCP connect to one or more services/endpoints is blocked.
3. **TLS:** invalid certificate chain, hostname verification, or trust configuration.
4. **Authentication:** invalid username/password or authentication mechanism.
5. **Authorization:** user logs in but lacks permissions on the bucket/scope/collection.
6. **Bucket/collection:** wrong name, does not exist yet, or is not open in the current environment.
7. **Query/Index:** KV works, but SQL++ service is unavailable, index is offline, or query permissions are missing.
8. **Timeout/capacity:** connection is not completely broken, but responses exceed the budget.

Because the SDK uses background bootstrap/connection mechanisms depending on the version, the real error may only surface when performing an **I/O operation**, not necessarily in the constructor or when the app logs its started message.

## 7. Spring Boot Actuator Health Endpoints

When using Spring Boot Actuator, health endpoints typically take the form:

~~~text
GET /actuator/health
GET /actuator/health/liveness
GET /actuator/health/readiness
~~~

Liveness/readiness paths must be enabled/supported according to the framework version and application configuration. A basic configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info
~~~

With an appropriate configuration, a request returns a summary payload such as:

~~~json
{
  "status": "UP"
}
~~~

Or when not ready:

~~~json
{
  "status": "OUT_OF_SERVICE"
}
~~~

How statuses map to HTTP codes is configurable; typically unhealthy statuses like `DOWN` or `OUT_OF_SERVICE` return HTTP 503. **Do not build orchestration logic by parsing JSON text while ignoring the HTTP status.**

### 7.1. Why Should You Not Expose All Health Details?

Detailed responses can leak dependency names, versions, hosts, exceptions, or topology. Probe endpoints should return only the needed status; deep diagnostics and metrics must be authenticated/authorized and never exposed publicly to the Internet.

### 7.2. Simple Availability Checks via CLI

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/health/liveness
curl -i http://localhost:8080/actuator/health/readiness
~~~

If 404 is returned, verify the Actuator dependency, probe configuration, context path, and version. If 401/403 is returned, review security configuration; do not disable security across the entire application just to let Kubernetes probes work. If 503 is returned, inspect the health group/availability state and the failing contributor.

## 8. Spring Boot Availability States and When to Accept Traffic

Spring Boot has the concept of availability states, including:

- **LivenessState:** whether the process is in a correct or broken state according to application signals.
- **ReadinessState:** whether the process is accepting traffic or refusing traffic.

Spring Boot can reflect these states via the `livenessState` and `readinessState` health indicators, which are included in the corresponding health groups when probe support is enabled.

Conceptually, during startup an application may flow through:

~~~text
JVM start
  -> Spring context creates beans
  -> application runs initialization steps
  -> readiness state transitions to ACCEPTING_TRAFFIC
  -> Kubernetes can add pod to Service endpoints
~~~

This is a conceptual model; the exact order of callbacks, runners, and availability signals depends on the actual Spring Boot lifecycle. Do not emit a “ready” signal before mandatory resources finish initialization.

### 8.1. Ready Now Does Not Guarantee Dependencies Stay Up

An application that was ready at 10:00 can lose Couchbase at 10:05. Subsequent health checks must reflect runtime policy. Do not place a check only at startup and assume readiness is permanently guaranteed.

### 8.2. Readiness Does Not Replace API Error Handling

Kubernetes polls readiness periodically; between probes, a real request can still hit a Couchbase error. Controllers/services need proper timeouts, dependency error handling, idempotency, and appropriate responses. A health endpoint does not replace properly categorized runtime error handling.

## 9. Couchbase Health Indicator Provided by Spring Boot

In Spring Boot versions with Couchbase Actuator auto-configuration, the application may have a Couchbase health contributor (typically named `couchbase`). This contributor performs a check defined by the framework/SDK version.

**Things to verify directly in your actual environment:**

1. The Actuator starter is on the classpath.
2. The SDK/`Cluster` bean and Couchbase auto-configuration are created.
3. A `couchbase` health contributor is actually registered.
4. What kind of connectivity this check measures and what its timeout is.
5. Does it verify the **bucket/collection/Query Service/index** the application needs, or only part of the service?

**Do not infer that `CouchbaseHealthIndicator` reporting `UP` means every SQL++ repository query can run.** A generic health contributor usually does not prove that a specific query has an index, access permissions, or correct type mapping.

### 9.1. Avoid Configurations That Assume a Health Contributor Always Exists

If a project does not enable Couchbase auto health or uses a very different configuration, adding `couchbase` to a health group may cause Spring Boot to report a missing contributor in that group depending on version/validation. Always verify the contributor before deploying to production; do not disable validation to hide misconfiguration.

## 10. Readiness Health Group: Choosing Dependencies Intentionally

A minimal readiness health group can rely solely on application state:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState
~~~

If the **service contract** requires Couchbase to be available before accepting traffic, and your version has the `couchbase` contributor, you can include it in readiness:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,couchbase
~~~

These two blocks are **two policy choices**, not blocks to be merged blindly. Do not copy the second block if the `couchbase` contributor does not exist.

### 10.1. When Should You Include Couchbase?

Consider it when most requests genuinely cannot succeed if KV is unavailable and the application has no meaningful fallback. Lowering readiness avoids continuing to route traffic to an instance that cannot fulfill its contract.

### 10.2. When Should You Not Include It Directly?

Consider keeping readiness based on application state if:

- Losing Couchbase is a **shared failure across all pods**, so removing all pods only creates a state with zero endpoints.
- The application can still serve critical APIs from another source or degrade safely.
- Dependency health is too slow/flaky, causing instances to flap Ready/NotReady.
- Each probe is expensive or risks contributing to database overload.

In these cases, you need **independent metrics/alerts and error handling**; this does not mean hiding outages is acceptable.

### 10.3. One Endpoint May Need Two Kinds of Readiness

If the same service hosts two groups of routes with different dependencies, a single boolean readiness for the entire pod may be too coarse. Consider splitting deployments/services, running functional checks in a synthetic monitor, or designing intentional degradation. Do not try to cram an entire list of business workflows into a multi-second health check.

## 11. Minimal KV Operation to Check a Collection

A simple check can call KV `exists` on an unimportant sentinel key. The goal is **not** to find a real document, but to verify that a request reaches the right collection and receives a response from the KV Service.

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.ExistsOptions;
import com.couchbase.client.java.kv.ExistsResult;

public class OrdersKvProbe {

    private final Collection orders;

    public OrdersKvProbe(Cluster cluster) {
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    public void check() {
        ExistsResult response = orders.exists(
                "__orders_readiness_probe__",
                ExistsOptions.existsOptions()
                        .timeout(Duration.ofSeconds(1)));

        // false can still be a healthy KV response:
        // the sentinel key does not need to exist.
        boolean documentExists = response.exists();
    }
}
~~~

This is an example using the 3.x SDK API. `documentExists` only matters if the application wants to check sentinel data; for connectivity purposes, **completing without an error** is what counts. Do not treat `exists() == false` as DOWN.

### 11.1. Advantages of a Read-Only KV Probe

- Does not write/delete test data every few seconds.
- Does not require the Query Service or secondary indexes.
- Can target the exact scope/collection that the Orders API uses.
- Can use a short timeout, low frequency, and controlled load.

### 11.2. Limitations of a KV Exists Probe

- Does not prove **write** permissions or that CAS/transactions work.
- Does not prove SQL++ queries have indexes.
- Does not prove caches/replicas/cross-region data are fresh enough.
- A successful response at time T does not guarantee subsequent requests will always succeed.
- If proper KV permissions are missing or the SDK times out, the check reports failure even if the application might still serve some other routes.

Therefore, only use it in readiness if KV is genuinely a required dependency for the instance.

## 12. Writing a Read-Only HealthIndicator for Spring Boot

A custom `HealthIndicator` is appropriate when you need to check **the exact collection** required by the business, rather than relying only on the generic Couchbase health contributor.

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.ExistsOptions;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("ordersKv")
public class OrdersKvHealthIndicator implements HealthIndicator {

    private final Collection orders;

    public OrdersKvHealthIndicator(Cluster cluster) {
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    @Override
    public Health health() {
        try {
            orders.exists(
                    "__orders_readiness_probe__",
                    ExistsOptions.existsOptions()
                            .timeout(Duration.ofSeconds(1)));

            return Health.up()
                    .withDetail("check", "orders-kv")
                    .build();
        } catch (Exception failure) {
            // Internal logging is sanitized at the appropriate place.
            return Health.down()
                    .withDetail("check", "orders-kv")
                    .build();
        }
    }
}
~~~

This is a **synchronous** demo. In a real system, examine exception types, logging, and SDK timeouts, and consider instrumentation/circuit breakers so a network incident does not hang many health-check threads.

### 12.1. Including the Custom Indicator in Readiness

If `ordersKv` is indeed registered with that ID and readiness must verify that collection:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ordersKv
~~~

There is no need to also include `couchbase` if that creates duplicate checks that add no new information; it depends on how deep the existing health contributor is. If you want both, measure the cost and verify the actual configuration.

### 12.2. Do Not Confuse a HealthIndicator with an Application Service

A health endpoint needs to be simple, fast, read-only, and have a clear budget. It should not invoke a real order-placement workflow unless running as a **separate synthetic test** with controlled permissions, test data, and cleanup.

## 13. Why Should You Not Perform an INSERT in Every Readiness Probe?

A seemingly “most reliable” solution is to create a document, query it, and delete it every few seconds. Yet in Kubernetes with 50 pods and three probes/pod, this strategy can hit the database with:

- Thousands of unnecessary mutations in every interval.
- Secondary index maintenance overhead.
- Leftover garbage data if a write/delete times out or yields an ambiguous result.
- Races between probes and key collision risks.
- Cascading failures when the database is already overloaded.
- Overly broad write permissions required for the health endpoint.

**Recommendation:** Readiness usually only needs the minimal check that satisfies the service contract. Move end-to-end CRUD/SQL++ consistency checks with mutations into a **synthetic monitor or integration test** running at low frequency, in a dedicated namespace, with cleanup.

## 14. What Do SDK Ping, Diagnostics, and waitUntilReady Mean?

The Couchbase Java SDK provides mechanisms to check service reachability, endpoint status, and wait for resources to become ready. Depending on the version, you may encounter these concepts:

- **Ping:** sends a responsiveness check to the service types supported by the SDK.
- **Diagnostics:** provides the state/details of endpoints the client currently knows about at call time.
- **Wait until ready:** waits for a resource/client to reach a ready state within the API's conditions/timeout.

These mechanisms are **not synonymous**:

| Check | Can Help Answer | Does Not Automatically Prove |
| --- | --- | --- |
| SDK ping | Do the selected services/endpoints respond? | Business queries, indexes, full RBAC |
| SDK diagnostics | What state does the client see its connections/endpoints in? | All business operations will succeed |
| `Bucket.waitUntilReady(...)` | Did the bucket/client meet the requested ready condition within timeout? | Every collection/index and transaction works |
| KV `exists` | Can the right collection serve a KV operation? | SQL++ permissions or sufficient indexes |
| SQL++ `SELECT RAW 1` | Can the Query Service execute a tiny query? | The GSI/index on `customerId` is online |
| Business query with `EXPLAIN` and read-only SQL++ | Can the corresponding query/index/keyspace/permissions work? | Writes, transactions, and other indexes |

Example of a controlled warm-up step using the current SDK API:

~~~java
import java.time.Duration;

var bucket = cluster.bucket("shop");
bucket.waitUntilReady(Duration.ofSeconds(10));
~~~

This is a **bounded wait** operation, not a promise that every connection across every service completes after 10 seconds. Check the exact signature and conditions of your SDK version. Do not call `waitUntilReady` on every HTTP request or every health probe.

### 14.1. Why Is “new Cluster Succeeded” Not Enough?

Client initialization may set up bootstrap/connections in the background. Only the first real request exposes bad networking, certificates, or permissions. You must test a **real operation** when the readiness contract requires it, and document which services the check traverses.

## 15. Checking the Query Service Is Not Checking Secondary Indexes

A minimal SQL++ query:

~~~sql
SELECT RAW 1;
~~~

Can be tried in a test/diagnostic environment to check the path to the Query Service. However, it **does not force scanning an index on the Orders collection**.

To verify the application's actual query path, use a read-only query against the indexed keyspace/field:

~~~sql
SELECT RAW META(o).id
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
LIMIT 1;
~~~

For example, `$customerId` is a safe test ID that may have no matching rows. **Zero rows does not mean the query is unhealthy**, as long as the query executes as expected. You need to:

1. Check that the index is online.
2. Use `EXPLAIN` to see which index is selected.
3. Verify the user has the right Query permissions.
4. Log the query timeout and error clearly.
5. If using `REQUEST_PLUS`, recognize that the health check may have to **wait for the index**, making it unsuitable as a very frequent readiness probe.

### 15.1. Query Service Works but the Index Is Not Online Yet

A startup process may see KV UP and `SELECT RAW 1` succeed, while queries by `customerId` fail due to a missing index or a recovering Index Service. In that case, you need a separate **query-path check or synthetic monitor**, rather than altering a KV health check to claim it checks everything.

## 16. Java SDK Query Probe with Timeout and Parameter Binding

Code illustrating a read-only SQL++ diagnostic, **not to be run on every liveness check**:

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public class OrdersQueryDiagnostic {
    private final Cluster cluster;

    public OrdersQueryDiagnostic(Cluster cluster) {
        this.cluster = cluster;
    }

    public QueryResult checkIndexPath(String customerId) {
        String sql = """
            SELECT RAW META(o).id
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            LIMIT 1
            """;

        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(
                        QueryScanConsistency.NOT_BOUNDED)
                .timeout(Duration.ofSeconds(2));

        return cluster.query(sql, options);
    }
}
~~~

Using `NOT_BOUNDED` here aims to **test executability of the Query/Index path** without forcing the probe to wait for every prior mutation; it does not measure index freshness. `2s` is an **illustrative value** that must be tuned to SLOs and resource limits.

If the deeper requirement is verifying read-after-write, build a separate integration/synthetic test using mutation tokens or `REQUEST_PLUS`, safe fixtures, and cleanup.

### 16.1. Do Not Mark DOWN Just Because Zero Rows Returned

If the test `customerId` does not exist in the dataset, the query may return an empty list **while already proving that the Query Service, permissions, and index path execute**. A DOWN status should be based on unacceptable errors/timeouts; checking sentinel data should be a separate contract with managed data.

### 16.2. Health Probes and Query Diagnostics Have Different SLOs

A readiness probe must finish quickly so the orchestrator can make routing decisions. A deep SQL++ diagnostic may take longer or consume more resources. Separate them so an Index Service recovery is not amplified into hundreds of heavy queries per second.

## 17. Choosing Health Scope: KV, Query, Index, or End-to-End?

| Need | Where to Place the Check | Suggested Frequency/Cost |
| --- | --- | --- |
| Pod process is alive | Liveness state | Lightweight Kubernetes probe |
| Instance finished initialization | Readiness state | Lightweight Kubernetes probe |
| KV is a mandatory dependency | Couchbase contributor / read-only KV check | Readiness with timeout/limit |
| Query Service serves critical endpoints | Separate query diagnostic or controlled readiness | Weigh cost carefully; do not repeat heavy queries |
| Orders index is online and usable | Read-only SQL++ with `EXPLAIN` at deploy/synthetic | Low frequency, appropriate permissions |
| CRUD + SQL++ read-after-write correctness | Separate synthetic/integration test | Isolated data/cluster, cleanup |
| CAS/transaction correctness under contention | Integration/concurrency test | Unsuitable for health probes |
| Replica/Search freshness | Separate probe per that service's API | Do not infer from KV/SQL++ health |

**Deeper checks are usually more expensive** and may depend on data/traffic. Do not turn liveness into a long list of every API needing to succeed.

## 18. Kubernetes Startup, Liveness, and Readiness Probes

Deployment excerpt for an application serving on port 8080, where **Actuator also uses the same port**:

~~~yaml
containers:
  - name: orders-api
    image: registry.example.invalid/orders-api:TAG
    ports:
      - containerPort: 8080

    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 2
      timeoutSeconds: 2
      failureThreshold: 30

    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3

    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
~~~

These timing values are **examples only**; choose them based on startup time, query/health budget, and sensitivity to transient errors. `startupProbe` protects slow startups from premature liveness restarts. Readiness determines **whether to add the pod to endpoints to receive traffic**, whereas liveness can lead to a restart.

### 18.1. Do Not Bind Couchbase to Liveness

During a Couchbase cluster outage, liveness should still reflect that the process is running. A dependency-linked readiness probe can transition to DOWN/OUT_OF_SERVICE according to policy. Putting a Couchbase check in liveness means losing the dependency can cause mass restarts, cache warm-up/connection storms, and worsen the situation.

### 18.2. Be Careful When Using a Separate Management Port

If Actuator is served on a **management port different from the application HTTP port**, the health endpoint may still report UP even when the main application port is stuck or rejecting requests. When possible, route probes through **a serving path similar to real HTTP traffic**, or use your Spring Boot version's feature to expose health paths on the main port.

### 18.3. Network Policy and Security

Kubernetes kubelet must be able to reach the probe path/port, yet health endpoints do not need to be exposed to the entire Internet. Use appropriate network policies, security configurations, and HTTP status codes; avoid exposing all Actuator endpoints.

## 19. Startup Check: When Should You Wait for the Bucket to Be Ready?

An application may need to complete configuration/validation before accepting traffic. Steps to consider:

- Connect to the cluster and verify credentials.
- Bucket exists and required permissions are present.
- Critical collections are already available.
- Migration/index deployment has been executed by a separate process.
- Required caches/read models have finished loading if needed by the app.
- Warm-up or lazy init does not cause the first request to time out.

**You should not necessarily force the Spring application to fail startup whenever Couchbase is temporarily unavailable.** If the dependency can recover automatically, keeping the process alive while readiness refuses traffic is an option. If a missing schema/keyspace is an unrecoverable configuration error without redeployment, fail-fast may be appropriate.

### 19.1. Distinguishing Transient Errors from Configuration Errors

| Failure | Appropriate Startup Behavior |
| --- | --- |
| Temporary DNS/network unavailability | Bounded retry or NotReady, no restart storm |
| Misconfigured username/password | Clear alert, may fail startup/deployment |
| Non-existent bucket/scope/collection | Fail deployment validation or stay NotReady until provisioned |
| Index not created yet due to migration | Do not silently create indexes in health; run migration separately |
| Query Service rebalancing | Degrade/wait per SLO, monitor recovery |
| Application cannot bind port | Liveness/startup fails; fix application error |

Do not lump every exception into `DOWN: database` without sufficient internal details for investigation.

## 20. Readiness and Cascading Outage Risk

Consider a scenario:

~~~text
Couchbase cluster temporarily congested
   -> every pod calls DB health check continuously
   -> all pods become NotReady
   -> zero Kubernetes endpoints remain
   -> clients retry aggressively / traffic piles onto other systems
   -> when DB recovers, pods simultaneously reconnect
~~~

Not every system follows this exact chain, but it is a **design risk**.

Mitigations:

1. Keep health checks lightweight with clear timeouts.
2. Keep liveness independent of dependencies.
3. Define whether readiness fails or degrades based on how critical Couchbase is to requests.
4. Limit frequency, concurrent checks, retries, and connection warm-up.
5. Maintain separate alerts for the cluster, Query/Index Service, and API error rates.
6. Test recovery behavior when the DB comes back.
7. Avoid having every instance create indexes or alter schemas inside a health handler.
8. Do not use an expensive SQL++ endpoint as a probe for hundreds of replicas.

Remember: if every pod loses the same dependency, **a load balancer cannot make the database healthy again** simply by removing those pods from routing.

## 21. Observing with Metrics, Logs, and Traces

A health endpoint is a simple signal; diagnosis requires richer observability data.

| Signal | Question |
| --- | --- |
| Availability state transitions | When did the pod transition Ready/NotReady? |
| Actuator health contributor failures | Which check is reporting failure? |
| Couchbase SDK timeout/error categories | Is the failure DNS, TLS, auth, KV, or Query? |
| KV request latency p50/p95/p99 | Is the data path slow? |
| Query latency, timeout, and error rate | Is SQL++ working and meeting SLOs? |
| Index state, update backlog/lag | Is the index keeping up with mutations? |
| HTTP 5xx and latency | How are users actually impacted? |
| SDK connection pool/endpoint health | Is the client recovering connections? |
| Pod restart count and readiness flaps | Is the health policy causing a restart loop? |
| Network DNS/TLS errors | Is the problem in networking/certificates? |

Exact metric names depend on Spring Boot, Micrometer, SDK, and Couchbase Server versions; obtain them from your dashboard/runtime rather than inventing fixed metric names.

### 21.1. An Illustrative Trace

~~~text
requestId=demo-123
endpoint=GET /customers/c-1001/orders
dependency=couchbase
operation=SQL++
keyspace=shop.sales.orders
query.timeout=true
http.status=503
readiness.state=ACCEPTING_TRAFFIC
~~~

This is an example of log fields, not the default SDK format. It shows that point-in-time readiness can still be accepting traffic while a query request fails; you must watch **runtime errors**, not only health.

### 21.2. Do Not Log Secrets

Do not log passwords, connection strings containing credentials, bearer tokens, session IDs, full customer JSON payloads, or payment details. You can log operation names, normalized keyspaces, error categories, duration, correlation IDs, and status after redacting sensitive information.

## 22. Categorizing Errors for Proper Handling

| Symptom | Likely Cause | Verification Step |
| --- | --- | --- |
| `/health/liveness` returns 503 | Application liveness state broken / handler failure | Spring logs, JVM, startup |
| `/health/readiness` returns 503 | Not accepting traffic yet or contributor DOWN | Health group, availability events |
| Actuator health UP, `findById` fails | Health does not check the right collection/permissions, or new error | KV exists/get on keyspace |
| KV OK, SQL++ times out | Query Service/index/plan/timeout | Query logs, EXPLAIN, index metrics |
| KV OK, SQL++ reports missing index | Index not created/online or query plan issue | Index deployment, EXPLAIN |
| Connection timeout at bootstrap | DNS, network, endpoint/port | Resolver, NetworkPolicy, firewall |
| TLS handshake error | Cert chain/trust/hostname | TLS config, certificate validity |
| Authentication error | Credential/secret mismatch | Check secret/rotation and RBAC |
| Authorization error | User lacks keyspace/Query permissions | RBAC per bucket/scope/collection |
| One pod fails, others OK | DNS route, node network, config, stale credentials | Compare topology/versions |
| All pods NotReady simultaneously | Shared dependency or overly sensitive health policy | Cluster metrics, probe config |
| Health check always times out under high DB load | Probe too expensive / unreasonable timeout | Lighten check, reduce frequency |

### 22.1. Do Not Fix Every Error by Increasing Timeouts

If the user lacks permissions or the bucket name is wrong, increasing timeouts does not help. If an index is not online, infinite retries only flood the logs. If there is only a brief spike, a timeout that is too low causes readiness flapping. Categorize the error before choosing retry, timeout, alerting, or fail-fast policies.

## 23. Relationship Between SQL++ Scan Consistency and Readiness

In the consistency chapter, `NOT_BOUNDED`, `REQUEST_PLUS`, and mutation-based `consistentWith` express **the progress watermark of the secondary index before a query scans**.

They are not the same as connectivity:

- A successful KV probe does not mean a `REQUEST_PLUS` SQL++ query will complete quickly.
- A successful `SELECT RAW 1` does not mean GSI reflects recent writes.
- A `NOT_BOUNDED` query returning rows does not mean the index has zero lag.
- A `REQUEST_PLUS` query timeout may stem from index backlog, not necessarily all Data Service nodes being down.
- A query wrapped in `@Cacheable` can return cached results without calling Couchbase.
- A working Query Service does not guarantee Search indexes, Analytics, or cross-region replication are fresh enough.

**Proper layering:**

~~~text
Liveness           : Can the JVM/process continue operating?
Readiness          : Should the pod receive traffic right now?
KV dependency      : Can the right collection serve KV?
SQL++ dependency   : Is the Query Service/index path executable?
Data freshness     : Has the index seen the required mutations?
Business invariant : Are writes safe under CAS/transactions/idempotency?
~~~

Do not use a single check for all of these questions.

## 24. TTL, CAS, Transactions, and Durability: Outside Basic Health Scope

### 24.1. CAS

`@Version` in Spring Data Couchbase can support optimistic locking via CAS. A successful KV health probe does not prove two staff members updating concurrently handle conflicts properly. You need integration/concurrency tests on the write path.

### 24.2. Durability

A mutation with high durability may require persistence/replication acknowledgments per option. Health `UP` does not say subsequent mutations will definitely meet durability SLOs; you must configure write options and handle timeouts/ambiguous results.

### 24.3. Transactions

An API that creates an Order and deducts Inventory needs a transaction or compensation/idempotency workflow if both changes must succeed together. A health endpoint should not run real transactions every few seconds to “prove the system is OK”.

### 24.4. TTL

Sessions have expiry metadata; document TTL is not a JSON `expiresAt` field that expires on its own. A KV exists health check on a sentinel key does not prove the entire TTL/session revocation workflow is correct. TTL testing must be separated from readiness.

### 24.5. Reactive

A reactive client/Repository can help avoid blocking threads on I/O, but a query timeout or index lag still exists at the database. Do not treat switching to WebFlux as a “cure” for NotReady states caused by dependency failures.

## 25. Reactive HealthIndicator Must Avoid Blocking the Event Loop

In a Spring WebFlux application, a health check handled on an event loop should not directly invoke multi-second blocking SDK operations. You can:

- Use `ReactiveHealthIndicator` and the truly reactive API of the Couchbase SDK for your version.
- If a blocking library must be used, isolate it off the event loop onto a dedicated bounded blocking scheduler.
- Set a timeout and return an accurate status instead of calling `subscribe()` and immediately returning UP.
- Observe cancellations, exceptions, and retries.
- Avoid generating thousands of background requests while the dependency is failing.

Flow pseudocode:

~~~java
// Structural illustration, not a standalone compiling class.
// Reactive client and operations depend on SDK version.
Mono<Health> health() {
    return reactiveKvProbe()
            .thenReturn(Health.up().build())
            .onErrorResume(error ->
                    Mono.just(Health.down().build()));
}
~~~

A `Mono<Health>` should only be considered successful after **I/O has completed**; do not return UP as soon as the Publisher is created. Spring Boot provides `ReactiveHealthIndicator` and corresponding health endpoint mechanisms when using the reactive stack. Verify signatures and threading on your exact version.

## 26. Timeout Budget: Reducing Noise Without Hiding Real Failures

Example purely to illustrate a budget:

~~~text
Kubernetes readiness timeout: 2 s
  |
  +-- health handler overhead: small
  +-- KV exists timeout: 1 s
  +-- response serialization: small
  +-- buffer for scheduling/network
~~~

If the SDK operation timeout exceeds the Kubernetes timeout, kubelet may abort the probe before the health handler finishes. If every probe uses too tight a deadline during a cluster spike, the pod may continuously flap Ready/NotReady.

**There is no single standard configuration**. Measure normal p95/p99 of KV operations and acceptable fault tolerance. Also:

- A health check should not retry many times within a single probe.
- General SDK retries can affect total duration.
- Set an appropriate failure threshold before transitioning to NotReady.
- Limit concurrency of health checks.
- Alerts/diagnostics should distinguish brief spikes from prolonged outages.

### 26.1. Readiness Is Not the Only Way to Prevent Overload

When Couchbase is slow yet still serving some traffic, add circuit breakers, rate limiting, backpressure, timeouts on business operations, and load shedding. Readiness only governs pod-level routing and does not replace other resiliency mechanisms.

## 27. Post-Deploy Smoke Test: Different from Liveness/Readiness

After deploying a new version or creating new indexes, run a **controlled smoke test**:

1. Call `/actuator/health/liveness`: the app process is alive.
2. Call `/actuator/health/readiness`: health policy allows receiving traffic.
3. Read a known document by ID in a test namespace: verify mapping and KV permissions.
4. Run read-only SQL++ against the actual keyspace/index: verify Query Service and index.
5. Verify a Repository derived query or `CouchbaseTemplate` method returns correct entity mapping.
6. Check `EXPLAIN`/index state right after changing an index definition.
7. If read-after-write is required, run a separate integration/synthetic test with mutation ACK and scan consistency.
8. Verify logs/metrics and error handling, not only status codes.
9. Clean up test data by design, even when a write outcome is ambiguous.

Do not mix data-writing smoke tests into Kubernetes readiness probes. Smoke tests should run with separate permissions and cadence, with auditing and timeouts.

## 28. Integration Testing Health Endpoints in Spring Boot

Example JUnit/Spring Boot Test for an application configured with Actuator and a Couchbase **test cluster**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HealthEndpointIT {

    @Autowired
    private TestRestTemplate http;

    @Test
    void livenessIsAvailable() {
        ResponseEntity<String> response = http.getForEntity(
                "/actuator/health/liveness", String.class);

        assertEquals(HttpStatus.OK, response.getStatusCode());
    }

    @Test
    void readinessIsUpWhenDependenciesAreReady() {
        // The test fixture must have a real Couchbase instance and health contributors
        // compatible with the configured readiness group.
        ResponseEntity<String> response = http.getForEntity(
                "/actuator/health/readiness", String.class);

        assertEquals(HttpStatus.OK, response.getStatusCode());
    }
}
~~~

**Environment-dependent test patterns:**

- Provision the test cluster/bucket/scope/collection beforehand.
- Use credentials with the least required privilege.
- Do not rely on a production database.
- The health group must be enabled and the Actuator HTTP path must match.
- When the Couchbase health contributor times out due to unstable CI infrastructure, report the environment failure clearly; do not delete assertions just to “turn it green”.
- If you need to test the DOWN state, use a mocked dependency/indicator or an isolated lab cluster; never take down production Couchbase.

### 28.1. Testing the Not-Ready State

In a test context where availability can be controlled, you can publish a readiness event from accepting to refusing traffic and verify the endpoint transitions accordingly. If the readiness group also includes a Couchbase contributor, separate tests for availability state from dependency failure tests; do not conflate both causes in the same assertion.

### 28.2. Query Failure Tests Differ from Readiness Tests

An integration test where `findByCustomerId` fails because an index is missing is a **query/index error**, and should not automatically turn the health endpoint DOWN unless the readiness policy explicitly designates Query Service/indexes as mandatory dependencies and the relevant check is actually run.

## 29. Scenario-Based Testing for Connection Failures and Recovery

Operations teams can run scenarios on an **isolated lab cluster**:

| Scenario | Observable Behavior | Evidence |
| --- | --- | --- |
| Temporary KV unavailability | Categorized business API errors, readiness per policy | KV timeouts, health group status |
| Query Service unavailable | KV may still work, SQL++ fails | Query errors, index state |
| Wrong secret | Clear authentication failure, readiness/fail-fast per design | Sanitized logs |
| Scope/collection not created | Corresponding KV check/Repository fails | Keyspace/RBAC diagnostics |
| Index offline | Queries needing GSI fail/slow down, KV still works | EXPLAIN, index metrics |
| Increased network latency | Higher health latency, readiness flaps if budget is poor | SDK/pod/network timings |
| Database recovers | Pod/SDK recovers without a restart storm | Readiness transitions, connection recovery |
| Pod truly killed/stuck | Liveness/startup may trigger restart | Kubernetes events, restart count |

Do not intentionally break Couchbase nodes serving live customers. Failover/network-partition tests should only be run with a dedicated environment, proper operational authorization, and a rollback plan.

## 30. Runbook for Diagnosing “Pod Ready but Cannot Reach Couchbase”

~~~mermaid
flowchart TD
    A["API errors on Couchbase operation"] --> B{"Did health/readiness include the dependency?"}
    B -->|No| C["Health UP does not rule out DB errors"]
    B -->|Yes| D["Read contributor/status and timeout"]
    C --> E["Verify DNS, TLS, auth, network"]
    D --> E
    E --> F{"KV operation on the right collection succeeds?"}
    F -->|No| G["Check RBAC, bucket/scope/collection, SDK endpoints"]
    F -->|Yes| H{"Right SQL++ query works?"}
    H -->|No| I["Query Service, online index, EXPLAIN, timeout"]
    H -->|Yes| J["Mapping, cache, CAS, transaction, business logic"]
    G --> K["Measure request errors / latency and recovery"]
    I --> K
    J --> K
~~~

**Practical investigation sequence:**

1. **Scope the blast radius:** one instance, one network zone, or the whole cluster? KV or SQL++ endpoints?
2. **Confirm recent deployments:** what image/config/secret/version just changed?
3. **Inspect HTTP health and availability:** what status do liveness/readiness return, and who is in the group?
4. **Read sanitized SDK logs:** DNS, TLS, auth, timeout, permission, or index issue?
5. **Run a read-only KV operation on the exact keyspace.**
6. **Run a read-only SQL++ query and EXPLAIN** if field-based query APIs are failing.
7. **Correlate Couchbase and pod metrics:** CPU/memory, query p99, index backlog, connection recovery.
8. **Classify the root cause:** misconfiguration, missing permissions, dependency outage, index lag, or stale cache.
9. **Remediate based on root cause:** fix secrets/network/RBAC, adjust indexes, control load, or roll back deployment if needed.
10. **Monitor post-recovery:** stable readiness, dropping error rates, queries meeting SLOs, no retry storm.

Do not use “restart all pods” as a default reflex before identifying the root cause.

## 31. Health Design Matrix by Business Goal

| Deployment Pattern | Liveness | Readiness | Deep Diagnostics |
| --- | --- | --- | --- |
| Orders API depending on KV for most routes | Process state | App state + lightweight KV/Couchbase | Separate SQL++/index/CRUD smoke test |
| Reporting service mainly reading a read model | Process state | App state; consider separate report dependency | Query/aggregate/read model freshness |
| Gateway with fallback when Couchbase fails | Process state | App state if fallback still meets contract | Dependency alerts and degrade metrics |
| Batch worker receiving no HTTP traffic | Process/worker state | Appropriate protocol/job scheduler check | Batch source/sink checks |
| WebFlux API using reactive SDK | Process state | Reactive/lightweight dependency check | Separate reactive SQL++ synthetic test |
| Multiple routes with differing dependencies | Process state | Consider splitting deployments/services | Endpoint-specific functional monitors |

Do not copy one template for every service; derive it from traffic characteristics, acceptable failure modes, and SLOs.

## 32. Common Health-Check Design Mistakes

1. **Seeing `Started` and assuming it is ready:** the SDK may not have performed required I/O yet.
2. **Putting Couchbase in liveness:** a DB outage triggers a restart storm.
3. **Running heavy SQL++ queries continuously in health checks:** the probes themselves add load.
4. **Skipping the real keyspace:** cluster connection works, yet the app's collection or permissions are missing.
5. **Treating `SELECT RAW 1` as an index check:** that query does not need Orders' GSI.
6. **Treating health `UP` as a guarantee every request will succeed:** availability changes over time.
7. **Serving health and app HTTP on different ports but probing only the management port:** the main app port may be broken.
8. **Exposing stack traces/topology/credentials in health responses:** a security risk.
9. **Creating and deleting a document on every probe:** creates write load and fixture leaks.
10. **Setting no timeout:** probes can wait too long or pile up threads.
11. **Setting timeouts too short:** readiness flaps even on minor dependency spikes.
12. **Lacking alerts on runtime errors:** readiness is UP while Query APIs continually time out.
13. **Equating SQL++ consistency with connectivity:** index lag differs from connection errors.
14. **Equating cache with Couchbase:** the app may serve cached results even when the backend is down.
15. **Dropping readiness on all pods during a DB outage without considering degradation:** the service can lose all endpoints.
16. **Not testing recovery:** when the dependency returns, the app stays NotReady due to stale state or connection errors.
17. **Infinite retries inside a health indicator:** multiplies load precisely when the system is weak.
18. **Not version-pinning configuration:** copying properties from another Spring Boot generation without verifying.
19. **Keeping synchronous health checks on the reactive event loop:** blocks other requests.
20. **Treating permission errors as transient:** retries cannot fix RBAC.

## 33. Hands-On Exercises

### Exercise A — Choosing Liveness and Readiness

The Couchbase cluster is unavailable for three minutes, while the JVM remains healthy and able to accept HTTP.

**Question:** Should liveness report DOWN?

**Solution guide:** Usually no. Keep liveness reflecting the process; decide readiness from the dependency contract. If a DB outage affects all pods, assess cascading risk and degradation mechanisms.

### Exercise B — Cluster UP but Order Queries Fail

The Actuator Couchbase contributor is UP. `findByCustomerId` fails due to a missing secondary index.

**Question:** Is health contradicting itself?

**Solution guide:** No. The contributor may only check connectivity at a basic level; it does not prove index/query plans. You need a Query Service/index diagnostic or a separate smoke test.

### Exercise C — Choosing a KV Check

A service only needs to verify that `shop.sales.orders` can perform KV reads. A developer calls `Collection.exists("__probe__")` and gets `exists() == false`.

**Question:** Should it report DOWN?

**Solution guide:** No, if the KV command completed normally. A non-existent key is a valid response; testing sentinel data is a separate contract.

### Exercise D — Putting SQL++ in Readiness

A Kubernetes deployment has 100 pods. Every 2 seconds, each pod runs a complex `REQUEST_PLUS` SQL++ query in readiness.

**Question:** What is the problem?

**Solution guide:** The check is too expensive, may wait on indexes, increases concurrency, and leads to timeouts/flapping. Use a lightweight probe; move query-depth validation to a rate-limited synthetic monitor.

### Exercise E — Two Dependency Layers

KV get succeeds, but SQL++ `SELECT RAW 1` fails.

**Question:** Can you conclude the Index Service is offline?

**Solution guide:** Not yet. Check the Query Service, RBAC, and networking; `SELECT RAW 1` does not necessarily use GSI. Only when a real query and index state are inspected do you have evidence about the Index Service.

### Exercise F — Actuator on a Separate Port

Kubernetes probes only the management port; the main app port is misconfigured while the management port still reports UP.

**Question:** How do you fix this?

**Solution guide:** Configure health probes on the main serving port or add an end-to-end check on the main HTTP path according to your framework/version capabilities.

### Exercise G — Reactive Health

A developer writes `Mono.just(blockingSdk.get(...))` to build a reactive health indicator.

**Question:** Is this non-blocking?

**Solution guide:** No. The blocking call executes before the Publisher is created. Use the reactive SDK API or isolate blocking I/O off the event loop and bound timeout/concurrency.

### Exercise H — Broken Secret

The Couchbase secret is rotated incorrectly; pods stay liveness UP and readiness DOWN.

**Question:** How should you handle it?

**Solution guide:** Inspect auth errors and rollout/secret rotation; do not increase timeouts or restart endlessly. Keep process liveness and treat misconfiguration as a deployment failure.

### Exercise I — Improving Observability

The application only logs `DB down` when SQL++ times out.

**Question:** What should be added?

**Solution guide:** Operation type, keyspace, query vs. KV, error category, timeout, duration, correlation ID, cluster/index metrics, and health contributor status—without logging secrets.

## 34. Production Deployment Checklist

- [ ] Clearly defined liveness, readiness, startup, and deep diagnostics?
- [ ] Is liveness independent of Couchbase and non-process dependencies?
- [ ] Is readiness policy based on actual route contracts?
- [ ] Have you evaluated the risk of all pods going NotReady during a shared dependency outage?
- [ ] Are Spring Boot Actuator/probes enabled on an appropriate version?
- [ ] Does the health group include existing contributors accurately without guessing names?
- [ ] Do probes hit the port/path the orchestrator actually uses?
- [ ] Do health endpoints expose only the needed status and have proper protection?
- [ ] Are Couchbase connection string, TLS, DNS, and secrets configured correctly?
- [ ] Do bucket/scope/collection and RBAC match the application path?
- [ ] Is the KV check read-only, bounded by timeout, and free of requiring sentinel existence?
- [ ] Are query/index checks separated from liveness and run at an appropriate cadence?
- [ ] Is `SELECT RAW 1` not mistaken for a GSI check?
- [ ] Have secondary indexes been verified online and checked with `EXPLAIN` for critical queries?
- [ ] Does startup avoid creating indexes or writing/deleting documents in health handlers?
- [ ] Is the timeout budget reasonable relative to Kubernetes probe timeouts?
- [ ] Do SDK retries/concurrency avoid causing load storms when dependencies fail?
- [ ] Does reactive health avoid blocking the event loop?
- [ ] Do health outputs/logs avoid leaking credentials, tokens, or PII?
- [ ] Are metrics in place for KV latency, Query Service, index backlog, and API 5xx?
- [ ] Have dependency down/up transitions been tested in a lab cluster?
- [ ] Is health `UP` not used as a substitute for CAS/TTL/transaction integration tests?
- [ ] Is there a post-deploy smoke test for Repository/Template and Query paths?
- [ ] Is there a runbook for when pods are ready yet Couchbase API calls still fail?
- [ ] Have readiness flapping, startup duration, and recovery behavior been measured?

## 35. Self-Check Questions

**1. Should liveness report DOWN when Couchbase loses connectivity?** Usually no; a dependency outage does not necessarily mean the JVM is dead or hung.

**2. Should readiness include Couchbase in every application?** No. You must weigh traffic dependency, fallbacks, and cascading outage risks.

**3. Does the `couchbase` health contributor being UP mean every SQL++ query will succeed?** No. It does not necessarily check the right index, permissions, or keyspace.

**4. Does `Collection.exists(key)` returning false mean KV is unavailable?** No. A completed request for a non-existent document is still a valid KV response.

**5. What does `SELECT RAW 1` prove?** That the Query Service can execute a minimal query; it does not prove the Orders GSI is online.

**6. Why shouldn't you write/delete a sentinel on every readiness probe?** It increases mutation/index load, causes fixture leaks, and risks races during outages.

**7. How do readiness and liveness differ in Kubernetes actions?** Readiness controls endpoint routing; liveness can trigger restarts.

**8. Is successful SDK initialization enough to confirm connectivity works?** No. You must account for background bootstrap/lazy I/O and execute an appropriate check.

**9. Why is `REQUEST_PLUS` unsuitable by default for heavy health queries?** It may wait for GSI to catch up with mutations, increasing probe latency and flapping.

**10. Can missing auth credentials be fixed by increasing timeouts?** No. You need to fix secrets/RBAC/configuration.

**11. Should a reactive health indicator call blocking SDK methods directly inside `Mono.just`?** No. That still executes blocking work before creating the Publisher.

**12. Does readiness health UP rule out all runtime errors between two probes?** No. Availability and dependencies change continuously.

## 36. Conclusion

**Checking Couchbase connectivity and application readiness are related but not identical concerns.** In Spring Data Couchbase, an instance may have started, pass liveness, and listen on its HTTP port while still unable to use KV, the Query Service, or a required index. Conversely, a temporary Couchbase outage is not a reason to automatically restart every Spring Boot process.

Use **Spring Boot Actuator availability groups** to reflect liveness/readiness according to your service contract; include a **lightweight, read-only, timeout-bounded KV health check** in readiness when truly needed, and separate **SQL++/GSI/CRUD smoke tests** into controlled deep checks. Always verify DNS/TLS/RBAC, the right bucket/scope/collection, SDK/Boot versions, and monitor runtime errors, tail latency, and Index Service metrics alongside health status. For business invariants such as CAS, TTL, transactions, durability, or read-after-write, test them explicitly rather than inferring them from an `UP` result.

A solid health policy helps the orchestrator route traffic to the right instances **without causing overload, restart storms, or a false sense of security**; that is the foundation of reliable operations for **SPRING_DATA_COUCHBASE** applications.
