# SDK Logs, Diagnostics, and Connection Endpoints

## 1. Why Is a Connection Error Harder to Diagnose Than “database down”?

A **Spring Data Couchbase** application has started and is serving HTTP, yet `findById` occasionally times out while `findByCustomerId` reports a Query Service error. Another pod still reads Orders normally. If you only log `Couchbase unavailable`, operations will struggle to tell whether the failure is in:

- DNS / seed / bootstrap addresses.
- TCP connection, TLS, or certificate trust.
- Authentication or authorization on the bucket/scope/collection.
- Endpoints of **Data/KV**, **Query**, or another service.
- An index not online yet or a bad query plan, even while the Query Service is running.
- Timeouts caused by resource contention, retries/cancellations, or rising load.
- Caches/mapping producing wrong results despite healthy Couchbase connectivity.

This lesson belongs to the **Observability and Operations** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase data access layer with document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, and SQL++; while paying attention to buckets/scopes/collections, indexes, TTL, CAS, transactions, reactive APIs, and performance.

**Objectives:** You will learn how to collect structured logs, enable bounded SDK logging, use `ping()` and `diagnostics()` with proper semantics, understand how the SDK connects to service endpoints, correlate with Actuator/metrics/traces, classify timeout–TLS–RBAC–index errors, build a runbook, and write safe diagnostic tests.

**Principle:** Do not log “Couchbase DOWN” if the evidence only proves **one operation on one endpoint failed at a single point in time**.

## 2. Running Scenario: Orders API on a Multi-Service Cluster

Suppose an order-management application has:

~~~text
Bucket       : shop
Scope        : sales
Collection   : orders
Document ID  : order::o-1001
~~~

An illustrative document:

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 540000
}
~~~

Key access paths:

| Feature | Spring API | Couchbase Path |
| --- | --- | --- |
| Order detail | `repository.findById(id)` | KV by key |
| Create Order | `repository.save(order)` | KV mutation, possibly with CAS/durability |
| Order history | `findByCustomerId(id)` | SQL++ via Query and typically GSI |
| Dynamic query | `CouchbaseTemplate.findByQuery(...)` | SQL++, mapper/converter |
| Full-text search | Search SDK/API if deployed | Search Service, separate Search index |
| Analytical reports | Analytics if used | Analytics Service/dataset |

On each path, logs must say enough to answer **which operation**, **which keyspace**, **which service**, **what outcome/error**, and **how much latency**, without exposing full documents or user details.

## 3. Diagnostic Map: From HTTP Request to Service Endpoint

~~~mermaid
flowchart LR
    CLIENT["HTTP client"] --> API["Controller / Service"]
    API --> REPO["Repository / CouchbaseTemplate"]
    REPO --> SDK["Java SDK ClusterEnvironment"]
    SDK --> BOOT["Bootstrap / config"]
    BOOT --> KV[("Data/KV endpoints")]
    BOOT --> Q[("Query endpoints")]
    Q --> IDX[("Index Service / GSI")]
    SDK --> SEARCH[("Search endpoints, if used")]
    SDK --> ANA[("Analytics endpoints, if used")]
    API --> LOG["App logs / trace spans"]
    SDK --> D["SDK events, diagnostics, metrics"]
~~~

Not every API calls every service. A KV `get` **does not need SQL++**; a `SELECT RAW 1` statement can run **without using a GSI on the collection**. When an error appears, start from **the path actually executed** instead of immediately blaming the whole cluster.

An application can return Order details successfully while failing order history due to Query/Index. Likewise, a successful ping to a KV endpoint does not prove the Query Service or Search index is usable.

## 4. Five Complementary Evidence Sources

| Source | Primary Question | Limitation |
| --- | --- | --- |
| **Application structured logs** | Which request, business flow, operation, elapsed time, and outcome? | Does not directly know the state of every SDK endpoint |
| **SDK/core event logs** | How are bootstrap, connections, retries, timeouts, or transport unfolding? | Does not prove business correctness |
| **SDK ping result** | Did the tested endpoints/services respond at check time? | Does not replace queries on the right index/keyspace |
| **SDK diagnostics snapshot** | Which endpoints and connection states does the client know about? | A snapshot is not necessarily a successful live request |
| **Metrics/tracing/server dashboards** | Are errors widespread, are p95/p99 rising, is Index Service backlogged? | Requires correlation by timestamp/topology |

There is no single “silver bullet” source for every incident. A timeout log is only a starting point; combine **request timing, error type, endpoint, server metrics, and other check results**.

### 4.1. “Connection Succeeded” Must Be Scoped

`Cluster.connect(...)` creates the client / starts bootstrap according to SDK semantics; having a `Cluster` object in the Spring Context does not automatically confirm that every network request, collection, or index is ready. Even a startup health UP does not guarantee a request one second later will not hit an outage.

### 4.2. Negative Signals Also Need Context

The absence of Query Service logs in a `findById` request does **not** mean the Query Service is healthy or broken; KV requests simply do not use Query. Similarly, a query returning 0 rows can be a successful response rather than a connection failure.

## 5. Understanding Java SDK Components in Spring

Suppose connections are managed by Spring Boot via `spring-boot-starter-data-couchbase`. The Java SDK 3.x includes concepts such as:

- **ClusterEnvironment:** holds client environment configuration such as timeouts, I/O, and tracing/metrics/logging options depending on version.
- **Cluster:** entry point for cluster access and cluster-level operations like SQL++ queries.
- **Bucket, Scope, Collection:** locates the data namespace for KV and corresponding operations.
- **Service endpoints:** addresses the SDK discovers after bootstrap/discovery, which may differ from the initial seed nodes.
- **Error context / diagnostics:** details about the operation/endpoint/error captured by the SDK depending on API and version.

**Do not create a new `Cluster` or `ClusterEnvironment` per HTTP request.** Spring manages the lifecycle for connection pools, bootstrap, and I/O resources; creating many clients adds overhead and can make incidents worse.

### 5.1. Bootstrap Seeds Are Not Necessarily All Endpoints

The connection string may list one or a few seed addresses. After fetching cluster configuration, the SDK connects to the appropriate node/service endpoints. Thus, only testing TCP to **one seed node** and concluding everything works is insufficient.

### 5.2. When Is `waitUntilReady` Useful?

The SDK provides APIs to wait for resources to become ready within a timeout, such as `bucket.waitUntilReady(Duration)`. They are useful when startup or an integration-test fixture needs to wait for a specific condition; they **do not** replace permission/query/index checks and should not be called repeatedly in business requests or readiness probes.

## 6. Configuring Spring Boot and Java SDK Logging Safely

In versions using SLF4J or a compatible logging facade, Spring Boot controls logger levels via configuration:

~~~yaml
logging:
  level:
    root: INFO
    org.springframework.data.couchbase: INFO
    com.couchbase.client: WARN
~~~

During a time-boxed investigation, you can raise the level for the required scope, for example:

~~~yaml
logging:
  level:
    org.springframework.data.couchbase: DEBUG
    com.couchbase.client.core: DEBUG
~~~

This is a **common logger-category pattern**; verify actual logger names and output on your Spring Data/SDK version. Do not assume all SDK generations use identical categories or emit identical logs.

### 6.1. DEBUG/TRACE Is a Temporary Tool, Not a Permanent State

- Log volume can grow rapidly under load.
- I/O, serialization, and backend log ingestion can hurt latency.
- Some logs may contain endpoints, query parameters, metadata, or sensitive information depending on the API.
- TRACE can incur even heavier overhead than DEBUG.
- Do not set the entire root logger to DEBUG just to investigate a Query timeout.

**Practice:** Bound duration, pod count, and logger scope; assign someone responsible for turning it back off, and never commit long-term debug config to shared environments.

### 6.2. Use Exactly One Logging Backend

Spring Boot integrates Logback by default. If the application uses Log4j2 or another backend, ensure bindings and formats are compatible; avoid having multiple logging bindings simultaneously causing unexpected output. Do not patch SDK internals just to enable loggers.

## 7. Application Logs: Must Include Correlation ID and Operation Boundary

SDK logs describe transport and operations from the client's perspective. Application logs add context the SDK cannot know on its own: request ID, endpoint, service method, and user-visible outcome.

An **illustrative** structured record:

~~~text
ts=2026-11-25T08:00:00Z
requestId=req-a83
route=GET /orders/{id}
dependency=couchbase
service=kv
operation=get
keyspace=shop.sales.orders
elapsedMs=47
outcome=success
~~~

For a Query timeout:

~~~text
requestId=req-b24
route=GET /customers/{id}/orders
dependency=couchbase
service=query
operation=sqlpp
keyspace=shop.sales.orders
elapsedMs=1510
outcome=timeout
errorClass=UnambiguousTimeoutException
~~~

Both records are **application-chosen illustrative formats**, not automatic Couchbase logs. Do not treat a sample exception name as proof the SDK throws that exact class; at runtime, extract it from the actual exception.

### 7.1. Useful and Safe Fields

| Field | Value in Practice |
| --- | --- |
| `requestId/traceId` | Links the HTTP request with DB operations/spans |
| `route` | Route template, **not** raw URLs containing PII |
| `operation` | `kv_get`, `kv_upsert`, `query`, `search` |
| `service` | KV/Query/Search/... to categorize dependency |
| `keyspace` | Policy-approved namespace name |
| `durationMs` | Measured with a monotonic clock |
| `outcome/errorCategory` | success, timeout, auth, missing index... |
| `retryAttempt` | When the app actively retries per policy |
| `queryShape` | Fixed query template name, not raw SQL++ with data |

**Avoid** logging document bodies, passwords, access tokens, login usernames, user-linked raw document IDs, or full query parameters without valid need and authorization.

## 8. Example Spring Service Safely Logging KV Timing

A minimal service wrapper using SLF4J and measuring duration with `System.nanoTime()`:

~~~java
import java.util.NoSuchElementException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class OrderDetailService {
    private static final Logger log =
            LoggerFactory.getLogger(OrderDetailService.class);

    private final OrderRepository repository;

    public OrderDetailService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderDocument getById(String documentId) {
        long startedNs = System.nanoTime();
        try {
            return repository.findById(documentId)
                    .orElseThrow(NoSuchElementException::new);
        } catch (RuntimeException failure) {
            long durationMs =
                    (System.nanoTime() - startedNs) / 1_000_000;

            log.warn(
                    "dependency=couchbase service=kv operation=get"
                    + " keyspace=shop.sales.orders durationMs={}"
                    + " errorClass={}",
                    durationMs,
                    failure.getClass().getSimpleName());

            throw failure;
        }
    }
}
~~~

This code assumes `OrderRepository` exists and Order entity mapping is valid. It **does not log IDs or bodies**; in a real project, use traces/MDC to correlate requests.

### 8.1. Document-Not-Found Errors Differ from Connection Errors

`NoSuchElementException` in the example can occur when the KV read succeeded but the document does not exist. Logging every `RuntimeException` as `couchbase down` is **misclassification**. In production, separate:

- `document_not_found`: data/API condition, can return 404.
- `timeout`: operation exceeded deadline.
- `permission/authentication`: credentials/RBAC.
- `transport/service_unavailable`: network/endpoint.
- `business_validation` or optimistic-lock conflict: domain handling.

This example is intentionally simple to illustrate logging scope; handlers and exception types should be standardized per project.

### 8.2. Do Not Swallow Exceptions into Empty Lists

If SQL++ times out, returning `Collections.emptyList()` can mislead users into thinking “there are no orders”. Preserve clear error semantics so logs, metrics, API statuses, and SLOs can detect outages.

## 9. Logging a SQL++ Query Without Exposing Parameters

Queries by `customerId` should use parameter binding and a fixed query template name:

~~~sql
SELECT META(o).id AS documentId, o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

At the service layer:

~~~text
operation=query
queryShape=orders_by_customer_recent
consistency=NOT_BOUNDED
parameterCount=1
returnedRows=20
durationMs=85
outcome=success
~~~

**Do not log `customerId` verbatim**, especially when it is PII or a sensitive correlation key. Avoid storing raw SQL++ if it embeds literal values; prefer stable template/plan IDs.

### 9.1. Spring Data Generated SQL++ Differs from Hand-Written Queries

Derived queries or `CouchbaseTemplate` may add type discriminators, aliases, or mapping/projections. When results differ from raw SDK SQL++, compare the generated query and mapping before blaming network/index errors. Temporarily enable detailed SQL++ logging in a controlled environment, then turn it off.

## 10. Classifying Timeouts: Know Which Operation Did Not Complete

Situations to distinguish:

| Scenario | Example | Handling Direction |
| --- | --- | --- |
| **KV get timeout** | No response for a known key | Check Data endpoints, network, load, deadline |
| **Query timeout** | SQL++ did not finish | Query/Index plan, scan consistency, capacity |
| **Ambiguous write timeout** | Unclear if server applied the mutation | Verify via key/idempotency; avoid retrying with new ID |
| **Bootstrap/discovery timeout** | Could not fetch cluster config | DNS, TCP/TLS, seeds, firewall, alternate addresses |
| **Application HTTP timeout** | Client canceled before SDK finished | Inspect timeout budgets/cancellation |
| **Prolonged SDK retries** | Multiple attempts due to transient failures | Inspect retry reasons and total request latency |

The Couchbase SDK distinguishes several timeout types and failure contexts by version. **Do not assume every timeout means the operation did not execute.** Especially for writes, the client may miss the ACK even though the server processed it. Establish idempotency keys and result-verification policies against an authoritative source.

### 10.1. Retries Can Amplify Incidents

An overloaded Query Service can get hammered by concurrent client retries, worsening p99 and backlogs. Do not retry endlessly, do not generate a new UUID when retrying Order creation, and do not “raise timeouts to infinity” as a fix for missing indexes/RBAC.

## 11. Error Context: Useful, but Inspect and Redact Information

An SDK exception may carry error context, retry reasons, service/endpoint/request IDs, or timing details depending on operation type and version.

**When reading an exception:**

1. Confirm the exception class/category and the called operation.
2. Check wait time, request lifecycle, and whether retries occurred.
3. Distinguish errors before vs. after a mutation may have been sent.
4. Identify the involved endpoint and service, without **assuming one failing node means the cluster is down**.
5. Correlate server logs and metrics for the same timestamp.
6. Put only **redacted fields** into public-facing logs.

Do not expose `failure.toString()` or full exception contexts where external users can read them. Stack traces and contexts are helpful in secure internal systems, provided retention, access control, and sensitive-field stripping rules exist.

### 11.1. Exception Type Does Not Replace Root-Cause Analysis

`TimeoutException` is just a symptom. A query can time out due to Index backlog, insufficient Query capacity, a large sort, network latency, or too tight a client timeout budget. Correlate with Query Service/Index Service metrics and query plans.

## 12. Ping and Diagnostics: Two Different Questions

The Java SDK 3.x exposes convenient entry points on `Cluster`:

~~~java
import com.couchbase.client.java.Cluster;

public final class CouchbaseDiagnosticSampler {
    private final Cluster cluster;

    public CouchbaseDiagnosticSampler(Cluster cluster) {
        this.cluster = cluster;
    }

    public void sample() {
        var ping = cluster.ping();
        var snapshot = cluster.diagnostics();

        // Analyze reports per service/endpoint using the exact version's API.
        // Publish only sanitized metrics/statuses.
        // Do not put raw reports in public HTTP responses.
    }
}
~~~

**Ping:** performs reachability/responsiveness checks against service types and endpoints supported by the SDK within the call/options scope.

**Diagnostics:** captures the state of endpoints/connections currently known to the SDK; useful for inspecting the client's view, though it does not necessarily issue fresh KV/SQL++ queries to every service.

### 12.1. Inspect Results Per Service/Endpoint

Do not just read an `allHealthy` boolean if the API does not actually promise that. A report may show:

~~~text
KV endpoint A        responsive
KV endpoint B        timeout
QUERY endpoint C     responsive
QUERY endpoint D     unavailable
SEARCH endpoint E    not observed / not configured
~~~

This is an **illustrative diagram**, not a fixed SDK JSON output or enum. `not observed` differs from `DOWN`: the service may be unused by the client or outside the check's scope.

### 12.2. Ping Response Does Not Prove Index Readiness

A Query endpoint may ping fine while named GSI `ix_orders_customer_created` is not online. Check Indexes via metadata/management/query plans and real queries. `SELECT RAW 1` does not touch Orders' GSI either.

### 12.3. Diagnostics Is a Snapshot, Not a Forecast

An endpoint healthy at snapshot time does not rule out a failure immediately afterward. An endpoint with no prior requests may have an inconclusive state; do not interpret lack of observations as a confirmed outage.

## 13. Connection Endpoints: Seeds, Bootstrap, Discovery, and Network Paths

An illustrative connection string:

~~~yaml
spring:
  couchbase:
    connection-string: couchbases://couchbase.example.internal
    username: YOUR_COUCHBASE_USERNAME
    password: YOUR_COUCHBASE_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

`couchbase://` generally indicates a non-TLS connection by configuration, whereas `couchbases://` indicates TLS; configure environment trust/certificates properly. Use a secret manager/environment injection for credentials—never commit them to a repository.

**Conceptual flow:**

~~~mermaid
flowchart TD
    A["Connection string seeds / DNS"] --> B["TCP and TLS handshake if enabled"]
    B --> C["Cluster bootstrap/config discovery"]
    C --> D["SDK learns topology and service endpoints"]
    D --> E["KV requests to Data nodes"]
    D --> F["SQL++ requests to Query nodes"]
    D --> G["Search/Analytics requests when used"]
~~~

A seed host may be only the **starting point**; the SDK must reach the node/service endpoints advertised in the cluster config. A successful network path to a seed does not automatically prove the app can reach every discovered endpoint.

## 14. DNS, TLS, NAT, and Alternate Addresses

When running on Kubernetes, VMs, VPNs, or private cloud networks, common issues include:

- Seed DNS fails to resolve or resolves to unroutable addresses.
- DNS/SRV records and service discovery do not match the topology.
- Firewalls/NetworkPolicies open only a bootstrap port while blocking KV/Query endpoints.
- The cluster advertises **internal addresses** that apps outside the network cannot route to.
- NAT/load balancers require proper **alternate addresses/external network configuration**.
- TLS server certificates are untrusted or hostnames fail SAN verification.
- Credentials are valid, but the user lacks permissions on the right collection.

### 14.1. Be Careful with Port Examples

Couchbase services use different default ports for TLS vs. non-TLS and can vary by deployment. Do not treat a port list copied from another environment as absolute truth. Retrieve **the actual advertised endpoints/ports, Server version, and network policy** in your target cluster.

### 14.2. Network Paths Can Differ Across Pods

A pod on node A may reach KV endpoints while a pod on node B cannot; or a proxy/service mesh may apply only to one namespace. Compare request/connection diagnostics across pods rather than concluding a cluster-wide outage from a single pod.

### 14.3. TLS Errors Differ from Authentication Errors

TLS handshake/trust failures happen before or during secure channel setup. Authentication failures involve login credentials/mechanisms. Authorization failures happen when identity is accepted yet **lacks permissions** for the operation. These three error classes lead to three different fixes.

## 15. Minimal, Bounded Connectivity Checks

| Check | What It Verifies | Limitation |
| --- | --- | --- |
| Seed DNS lookup | Name resolution | Does not confirm TCP/TLS or SDK config |
| TCP connect to endpoint | Network reachability at transport layer | Does not prove auth or operations |
| Proper TLS handshake | Trust/hostname/certificate path | Does not prove RBAC/query |
| SDK KV ping | Some Data endpoints respond | Does not prove right collection |
| SDK `Collection.exists` | A KV operation on the collection | Does not prove Query/index or write permissions |
| SQL++ `SELECT RAW 1` | Query Engine responds | Does not verify named GSIs |
| Read-only field SQL++ | Specific Query/Index path executes | Does not prove recent mutations are indexed |
| Read-only Search query | Relevant Search path/index | Does not replace GSI/Analytics checks |

Use the cheapest check that still answers the question under investigation. In production, prefer **read-only, timeout-bounded checks that create no data**, and never run DDL in health checks.

## 16. Example KV Diagnostic with the Java SDK

An `exists` check with a sentinel key that does not need to exist:

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.ExistsOptions;

public class OrdersKvProbe {
    private final Collection orders;

    public OrdersKvProbe(Cluster cluster) {
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    public void checkConnectivity() {
        // An exists=false response still proves the KV operation succeeded.
        orders.exists(
                "__readiness_orders_probe__",
                ExistsOptions.existsOptions()
                        .timeout(Duration.ofSeconds(1)));
    }
}
~~~

**Advantages:** Targets the exact collection; avoids writing/deleting fixtures; needs no index; bounded by timeout.

**Limitations:** Does not prove `insert/replace` write permissions, CAS, durability, transactions, or SQL++ query availability. One successful KV operation at time T does not guarantee T+1 is outage-free.

### 16.1. Do Not Treat `exists() == false` as DOWN

When the sentinel is absent from the database, a `false` response is a **connectivity success**. If you want to assert a sentinel always exists, that is a separate functional check with managed fixtures.

## 17. Example Query Engine and Index Path: Two Separate Checks

**Query Engine check**, no GSI required:

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.query.QueryOptions;

public class QueryEngineProbe {
    private final Cluster cluster;

    public QueryEngineProbe(Cluster cluster) {
        this.cluster = cluster;
    }

    public void checkConnectivity() {
        cluster.query(
                "SELECT RAW 1",
                QueryOptions.queryOptions()
                        .timeout(Duration.ofSeconds(1)));
    }
}
~~~

**Query/Index path check**, using the right keyspace and GSI:

~~~sql
SELECT RAW META(o).id
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
LIMIT 1;
~~~

This can run with `QueryOptions.scanConsistency(QueryScanConsistency.NOT_BOUNDED)` to verify the ability to **execute the field-based query** without forcing the index to wait for the request watermark. Verify with `EXPLAIN` which index is actually chosen.

If the Query Engine check passes while the `customerId` query fails, investigate online index/plan, Query RBAC on the keyspace, Data fetch path, or query logic—do not assume DNS/bootstrap failure.

### 17.1. Do Not Use `REQUEST_PLUS` for Every Health Query

`REQUEST_PLUS` can wait for the Index Service to catch up with mutations. It is useful for freshness/read-after-write requirements, but a frequently polled health probe can raise latency and cause readiness flapping during GSI backlogs. Move freshness validation into controlled integration/synthetic tests when appropriate.

## 18. Spring Boot Actuator: Health Checks Are Not All Diagnostics

Spring Boot Actuator typically provides:

~~~text
GET /actuator/health
GET /actuator/health/liveness
GET /actuator/health/readiness
~~~

Example enabling probes and limiting details:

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

**Distinguish:**

- **Liveness:** JVM/process still running; should not go DOWN on a temporary Couchbase outage.
- **Readiness:** whether the instance should receive new traffic per the business contract.
- **Couchbase auto health contributor:** depends on Spring Boot version/classpath; verify the scope of the `couchbase` contributor if present.
- **Custom indicator:** use when you need to check the exact Orders KV collection or a specific capability.
- **Admin diagnostics:** may use ping/diagnostics, but must never expose full SDK reports to public users automatically.

If a shared Couchbase failure marks every pod NotReady, the Kubernetes Service may lose all endpoints. That is a routing decision to weigh carefully, not a cure for the database.

## 19. Custom HealthIndicator Checking the Right Orders KV Collection

When KV is a mandatory dependency for most of the Orders API, you can write a short, read-only, timeout-bounded `HealthIndicator`.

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
                    "__orders_health_probe__",
                    ExistsOptions.existsOptions()
                            .timeout(Duration.ofSeconds(1)));

            return Health.up()
                    .withDetail("check", "orders-kv")
                    .build();
        } catch (RuntimeException failure) {
            // Error category and timing belong in secure internal logs only.
            return Health.down()
                    .withDetail("check", "orders-kv")
                    .build();
        }
    }
}
~~~

`exists(false)` is still a **successful KV operation**: the sentinel key need not exist. This is not a test of write permissions, SQL++ queries, transactions, CAS, or durability.

Include the custom indicator in readiness **if** policy requires KV:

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

The contributor ID must be registered properly. Do not put heavy queries, document create/delete, or `REQUEST_PLUS` in liveness. If a Query Service serving only secondary features fails, expose a separate health group/alert rather than taking down all Orders pods.

## 20. Reading an Incident with App Logs and SDK Diagnostics

Suppose at 10:05 AM users report order history timeouts while order details still work.

### 20.1. Application Log, Illustrative Format

~~~text
10:05:01 requestId=req-581 route=/customers/{id}/orders
        service=query operation=sqlpp
        elapsedMs=1550 outcome=timeout

10:05:02 requestId=req-582 route=/orders/{id}
        service=kv operation=get
        elapsedMs=18 outcome=success
~~~

These fields follow a custom logging convention, **not automatic SDK logs**.

### 20.2. Illustrative SDK Diagnostics Snapshot

~~~text
sampleAt=10:05:03
KV endpoint A      responsive
KV endpoint B      responsive
QUERY endpoint C   degraded / unavailable
QUERY endpoint D   responsive
~~~

This is a state diagram, not a fixed SDK enum or JSON format. One failing Query endpoint does not prove all Query nodes are failing.

### 20.3. Correlating Metrics and Query Plans

Check SQL++ p95/p99, timeout rates, Query Service load, Index Service mutation backlog, named index state, and `EXPLAIN`. If KV is healthy while the Query path is degraded, investigate Query/Index first—do not restart all pods before identifying the cause.

### 20.4. When There Are No Recent SDK Logs

A cache hit can return stale data without touching Couchbase. If HTTP responses are wrong yet no KV/SQL++ spans appear, check Spring Cache/Redis/HTTP caches/frontend state and **whether instrumentation is enabled** before concluding the Query Service did not run.

## 21. Distributed Tracing: Linking Requests to the Right SDK Operation

A request traverses multiple layers:

~~~mermaid
sequenceDiagram
    participant H as Controller
    participant S as OrderService
    participant R as Repository
    participant C as Couchbase Java SDK
    participant Q as Query Service

    H->>S: GET history [traceId]
    S->>R: findByCustomerId
    R->>C: SQL++ query
    C->>Q: request
    Q-->>C: rows or timeout
    C-->>R: result/error
    R-->>S: entities/error
    S-->>H: HTTP response
~~~

Useful tracing attributes:

- `traceId`, `spanId`, route template, and service/operation name.
- `db.system`/dependency type per your project's conventions.
- Normalized `keyspace`, containing no personal data.
- `duration` and error category.
- Query template name/shape, without logging raw parameters.
- SDK retry/timeout information if instrumentation actually provides it.

**Do not assume** Spring Data, the SDK, and OpenTelemetry/Micrometer automatically propagate full context across all versions. Test a request end-to-end. A missing span does not prove the operation never happened; it may be a tracing config gap.

### 21.1. Avoid High-Cardinality Labels

Do not put full document IDs, customerIds, UUIDs, raw SQL++, or ID-bearing URLs into metric labels. High cardinality explodes storage costs and risks data leaks. Use `service=kv`, `operation=get`, `outcome=timeout`, `route=/orders/{id}`.

## 22. Metrics Complement Logs and Ping/Diagnostics

| Group | What to Observe | Meaning |
| --- | --- | --- |
| HTTP | 5xx rate, p50/p95/p99 per route | How severely users are impacted |
| KV | Request latency, timeouts, mutation rate | Whether Data path is healthy/slow |
| Query | Query count, latency, errors, scan/fetch/sort | Query Service and query plans |
| Index | Index online state, mutation backlog, update pressure | GSI readiness/freshness |
| SDK client | Retries, endpoint reachability, timeouts | Connectivity from the client side |
| Network | DNS/TLS errors, round-trip latency | Failures before business operations |
| JVM/pod | CPU/GC, threads, readiness flaps, restarts | App and probe overhead |
| Search/Analytics | Endpoint errors, index/dataset lag if used | Individual capabilities |

Exact metric names, units, and SDK instrumentation APIs vary by Server/SDK/observability stack version. Verify them in your real environment—**do not assume metric names are universal**.

### 22.1. Tail Latency Matters More Than Averages During Backlogs

A `REQUEST_PLUS` query may wait on indexes when mutation backlogs grow. Averages look fine if most requests are fast, while p99 and timeouts degrade sharply. Report successful counts, timeouts, and p95/p99 together; never drop timeouts from charts and claim SLOs are met.

### 22.2. Availability Differs from Freshness

An online named index has not necessarily caught up to recent mutations. A responsive SDK `ping` does not mean GSI/Search/Analytics have updated data. Freshness has its own SLOs and tests and must not be inferred from `UP` health.

## 23. Timeout Budgets and Retries on Unstable Connections

An illustrative budget:

~~~text
HTTP deadline                2.0s
  Controller/validation      a portion
  SQL++ SDK timeout          1.2s
  Serialization/network      the remainder
~~~

These numbers are illustrative only; derive them from real SLOs.

Things to inspect in logs:

1. Did the HTTP timeout fire before or after the SDK timeout?
2. How many times did the SDK retry, and for which error?
3. Do queries/publishers remain running after the client cancels the request?
4. Is the query waiting on Index Service due to `REQUEST_PLUS`, or slow during scan/fetch/sort?
5. Are network errors coming from one pod or the entire cluster?
6. Has the application caught a timeout and wrongly returned success or an empty list?

### 23.1. Write Timeouts Can Be Ambiguous

An `insert`/`replace`/`upsert` timeout does not prove the server did not process the mutation. Retrying with a new UUID can create duplicate orders. Use stable IDs/idempotency keys, verify outcomes at the authoritative source when appropriate, and define a policy for ambiguous states.

### 23.2. Retry Storms

A congested Query Service hit by continuous retries across many pods gets worse rapidly. Bound retries/concurrency, use backoff and total budgets; do not raise every timeout or enable infinite retries to mask configuration/permission errors.

## 24. Operator Diagnostics Endpoint: Never Open to the Public

Checks can be tiered as follows:

- **Actuator health:** lightweight status for routing.
- **SDK ping/diagnostics:** controlled endpoint state collection during investigations.
- **Synthetic monitors:** periodic Query/Index/Search path checks at bounded frequency.
- **Business APIs:** never let external users trigger SDK debug mode or raw diagnostics arbitrarily.

A **custom-designed** output schema stripping hosts/secrets:

~~~json
{
  "sampledAt": "2026-11-25T08:00:00Z",
  "checks": [
    {"service": "kv", "state": "UP"},
    {"service": "query", "state": "DEGRADED"}
  ]
}
~~~

Here `DEGRADED` must be defined by operations based on endpoint counts, response times, and serving capacity; **it is not a built-in default field in `cluster.diagnostics()`**.

If an admin endpoint is implemented, enforce RBAC/network isolation, auditing, rate limiting, retention, and field allowlists. Never return raw `pingReport.toString()`, exception contexts, or credential-bearing connection strings to unauthorized browsers.

### 24.1. Do Not Mutate Data Inside Health Handlers

An `insert → query → delete` probe triggers GSI updates, Eventing side effects, garbage data on timeouts, and system pressure. Move write-path checks into isolated smoke/integration tests.

## 25. Diagnosing on Windows, Linux, and Kubernetes

The following commands verify **one layer** of connectivity. They are examples run from the relevant machine/pod/network namespace; they do not prove Couchbase is completely ready.

### 25.1. Seed DNS

~~~powershell
Resolve-DnsName couchbase.example.internal
~~~

~~~bash
getent hosts couchbase.example.internal
nslookup couchbase.example.internal
~~~

Successful DNS resolution does not prove TCP/TLS and SDK discovery to every node succeed.

### 25.2. TCP Endpoint

~~~powershell
Test-NetConnection -ComputerName couchbase.example.internal -Port 11207
~~~

~~~bash
nc -vz couchbase.example.internal 11207
~~~

`11207` only illustrates a common KV TLS port; **verify the actual cluster ports/endpoints and TLS mode in use**. Reaching a seed over TCP does not prove discovered Data/Query endpoints are reachable.

### 25.3. Pod Logs

~~~bash
kubectl logs deployment/orders-api --since=15m
~~~

In real clusters, specify the right namespace/container and have RBAC. Distroless images may lack a shell or `nc`; use an authorized debug container/pod. Never export logs containing secrets to public channels.

### 25.4. Comparing Pod A and Pod B

If only one pod fails, compare image versions, secrets, DNS resolution, trust stores, network policies, service mesh rules, SDK endpoint snapshots, and resource pressure. Never conclude the cluster is dead because one pod timed out.

## 26. Reactive WebFlux: Logs Must Follow Actual I/O Signals

In WebFlux, a request can hop across threads/schedulers. A `ThreadLocal MDC` set in the controller does not automatically follow every Reactor pipeline signal unless context propagation is configured.

**Principles:**

1. Use traces/`Reactor Context` and context propagation compatible with your Spring Boot–Reactor–Micrometer versions.
2. Verify request IDs in the Controller, Repository/Template, and actual SDK operations.
3. Measure duration until the Publisher finishes with success or error, not right when creating the `Mono`.
4. Never call `subscribe()` and log “save succeeded” before receiving an ACK.
5. Never run blocking SDK operations on the event loop just to call `ping` or `get`.
6. Keep timeouts, cancellation, and retries bounded in reactive chains.

Anti-patterns:

~~~java
// Wrong: blocking call runs right before the Mono is created.
Mono.just(blockingRepository.findById(id));

// Wrong: blocks the event loop.
reactiveRepository.findById(id).block();

// Wrong: subscribes without managing completion/error.
reactiveRepository.save(order).subscribe();
log.info("Saved order");
~~~

A tracing gap can break correlation between SDK logs and HTTP request logs, yet **a missing span does not prove the DB request did not happen**. Check instrumentation.

### 26.1. Reactive Does Not Erase Couchbase-Side Latency

A `REQUEST_PLUS` query can still wait for GSI to catch up. Reactive programming avoids blocking threads while waiting for I/O by design, yet end-to-end latency and Query/Index Service load remain.

## 27. Testing Diagnostics: Separate Policy from Real Connectivity

A test suite should have **unit/contract tests** and **integration tests**.

### 27.1. Unit Tests for Error Classification

Fake gateways can simulate:

~~~text
A: KV success, Query timeout
  -> log service=query, errorCategory=timeout
  -> do not report Data Service DOWN

B: KV exists returns false
  -> operation success, do not report DOWN

C: Query engine success, named index missing
  -> query-engine UP, orders-index-path FAILED

D: Write outcome ambiguous
  -> do not retry Order creation with a new UUID

E: Cache hit
  -> no new SDK call; test cache separately
~~~

Mocks only prove the application's **classification, logging, and health policy**, not that a real Couchbase server is healthy.

### 27.2. Spring Boot Integration Test for the KV Path

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.ExistsOptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrdersConnectivityIT {
    @Autowired
    private Cluster cluster;

    @Test
    void kvOperationCompletesAgainstTestCollection() {
        Collection orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");

        var result = orders.exists(
                "__it_connectivity_probe__",
                ExistsOptions.existsOptions());

        assertNotNull(result);

        // Do not assert result.exists() == true:
        // the sentinel key does not need to exist.
    }
}
~~~

**Fixture requirements:** A dedicated test cluster with the bucket/scope/collection and a user with appropriate KV permissions; never use production. If you need to guarantee key absence, use a random UUID. Tests do not have to mutate a document every run.

### 27.3. Integration Test for Query Engine and GSI Path

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class QueryConnectivityIT {
    @Autowired
    private Cluster cluster;

    @Test
    void queryEngineAndOrdersIndexAreReachable() {
        assertNotNull(cluster.query("SELECT RAW 1"));

        String sql = """
            SELECT RAW META(o).id
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            LIMIT 1
            """;

        assertNotNull(cluster.query(
                sql,
                queryOptions()
                        .parameters(JsonObject.create()
                                .put("customerId", "it-missing-customer"))
                        .scanConsistency(
                                QueryScanConsistency.NOT_BOUNDED)));
    }
}
~~~

The first query tests the engine; the second tests the collection/index path. Zero rows returned from the second query can still pass. **Prepare the online GSI** and SELECT permissions beforehand; if the raw SDK query differs from generated Spring Data queries due to type discriminators, do not automatically assume an endpoint error.

### 27.4. Avoid Flaky Freshness Tests

Do not assert that a `NOT_BOUNDED` query right after an insert **must** be stale. The index may catch up before the query runs. When testing read-after-write via GSI, use `REQUEST_PLUS` or `MutationState/consistentWith` with proper fixtures/conditions; that is a freshness test, **distinct** from connectivity.

## 28. Matrix of Symptoms and Possible Causes

| Observation | Hypotheses to Verify |
| --- | --- |
| App starts fine, first request times out | Lazy I/O/bootstrap, DNS, SDK topology, networking |
| Seed DNS fails | Resolver/config/NetworkPolicy |
| TCP to seed OK, KV operation fails | Discovered endpoints, TLS, auth, Data service, keyspace |
| TLS handshake fails | CA trust, hostname/SAN, certificate rotation |
| Authentication fails | Secret/credentials/identity |
| Authorization fails | Bucket/scope/collection RBAC, Query role |
| KV `findById` OK, SQL++ fails | Query/Index path, missing index, query timeout |
| `SELECT RAW 1` OK, list query fails | GSI, WHERE/type mapping, index plan, Query RBAC |
| Query latency climbs after peak hours | Index lag, sort/fetch, CPU, network, concurrency |
| One pod fails, others OK | Node routing, trust store, DNS, secrets, config |
| SDK ping OK, browser still shows stale data | Stale cache, index freshness, frontend state |
| Write timeout, client retry creates duplicates | Ambiguous mutation and lack of idempotency |
| Liveness DOWN when Couchbase fails | Health policy couples dependency to process liveness |
| Actuator health UP yet SQL++ fails | Health check does not cover the Query/Index capability |

**Do not use this table as a substitute for root-cause analysis.** Each row is a hypothesis; verify with scoped read-only operations, logs, query plans, and relevant metrics.

## 29. Runbook for Investigating “Couchbase connection failed”

~~~mermaid
flowchart TD
    A["HTTP API fails using Couchbase"] --> B{"Operation: KV or SQL++?"}
    B --> K["KV: right collection and Data endpoints"]
    B --> Q["Query: engine + named GSI"]
    K --> C["DNS / TCP / TLS / auth / RBAC"]
    Q --> D["SELECT RAW 1, real query, EXPLAIN"]
    C --> E["SDK ping/diagnostics per endpoint"]
    D --> E
    E --> F["Client & server metrics, latency, backlog"]
    F --> G["Fix root cause, measure recovery"]
~~~

**On-call steps:**

1. Determine impact: routes, error rates, start time, affected pods, regions/tenants.
2. Pull correlation IDs and operation types from application logs.
3. Classify timeout, authentication, authorization, missing index, network, or application bug.
4. Inspect SDK logs and ping/diagnostics **per service/endpoint**, never treating a single health boolean as enough.
5. If bootstrap fails, inspect seeds, DNS/SRV, TLS trust, advertised/alternate addresses, and actual ports.
6. If KV fails, run a read-only KV operation on the exact bucket/scope/collection.
7. If SQL++ fails, separate `SELECT RAW 1` from GSI-dependent queries; check `EXPLAIN`/index online status.
8. If latency is high, inspect Query Service p95/p99, Index backlog, retry concurrency, and SDK/HTTP timeout budgets.
9. If the browser shows stale data, check caches, mapping, and scan consistency; do not blame everything on the network.
10. If only one pod fails, compare images, credentials, endpoint reports, and networking from that exact pod.
11. For write timeouts, do not retry blindly if ambiguous; use idempotency keys.
12. Remediate the root cause: fix config/RBAC/network, tune indexes or capacity, or roll back changes if needed.
13. Post-recovery, re-measure error rate/p95/p99, readiness transitions, and user impact.
14. Turn off DEBUG/TRACE, store investigation notes safely, and update alerts and runbooks.

Avoid mass restarts during a shared dependency outage, since bootstrap/connection storms can make matters worse.

## 30. Securing SDK Logs and Diagnostics

Information that must be treated as sensitive or useful to attackers:

- Passwords, bearer tokens, connection strings containing secrets.
- Usernames/identities, client certificates, trust material.
- Customer IDs, emails, addresses, payment details, document bodies.
- Query text containing literal data or parameters carrying PII.
- Private IPs, hostnames, topology, service/port mappings.
- Raw exceptions/stack traces exposed in public API responses.

**Minimum policy:**

1. Log query template names, service names, timing, and error categories.
2. Never log raw document bodies or SQL++ parameter values.
3. Redact raw SDK contexts before sharing.
4. Only allow operators to enable DEBUG/TRACE and view deep diagnostics.
5. Enforce retention and access controls on the logging backend.
6. Use sampling at high traffic; do not print every ping report.
7. Separate internal logs from HTTP messages returned to users; responses only need a safe error code and correlation ID.
8. Never store secrets in config files or tests.

### 30.1. Draw Proportionate Conclusions from Logs

An error log from a Query endpoint does not prove Data Service is down; a successful KV ping does not prove Search/Analytics/Eventing are healthy. Express status strictly in terms of **the exact capability the check exercised**.

## 31. Operational Mistakes to Avoid

1. Seeing Spring Boot started and concluding all Couchbase services are connected.
2. Treating one reachable seed TCP port as proof every discovered endpoint is reachable.
3. Lumping TLS handshake, authentication, and authorization failures together.
4. Treating SDK ping as a business query test.
5. Treating a diagnostics snapshot as a guarantee the next request will succeed.
6. Treating `SELECT RAW 1` as a GSI/index readiness test.
7. Treating query timeouts as equivalent to zero rows.
8. Assuming a write timeout definitely did not write and retrying with a new ID.
9. Leaving DEBUG/TRACE enabled cluster-wide indefinitely.
10. Printing passwords/query parameters/document bodies into logs.
11. Using documentId/customerId as high-cardinality metric labels.
12. Creating a new `Cluster` on every health probe.
13. Binding Query Service into liveness and triggering restart storms.
14. Running heavy `REQUEST_PLUS` queries too frequently inside readiness.
15. Inserting/deleting a sentinel every few seconds to “test everything”.
16. Ignoring Query/Index metrics when SQL++ p99 climbs.
17. Failing to separate stale caches from index lag.
18. Assuming a non-blocking Publisher being created means I/O has finished.
19. Ignoring correlation IDs between HTTP and SDK logs.
20. Treating a single pod's failure as a cluster-wide outage.
21. Trusting mock tests as proof that real connections work.
22. Forgetting to reset debug log levels after an incident closes.

## 32. Case Exercises and Self-Check Questions

### A. KV Works, SQL++ Times Out

`findById` succeeds, `findByCustomerId` times out.

**Hint:** Inspect Query endpoints, `SELECT RAW 1`, named indexes, `EXPLAIN`, Query latency, Index backlog, and consistency mode. There is no evidence Data/KV is dead.

### B. TLS Fails on One Pod

Pod A works, pod B logs a TLS handshake failure.

**Hint:** Compare B's trust store, certificate SAN/rotation, image, network proxy, and DNS. Do not touch CAS/indexes before fixing the transport layer.

### C. SDK Ping Returns Endpoints Yet the App Still Errors

**Hint:** Ping only checks the selected endpoint scope. Test a real operation on the exact collection/query path, RBAC, timeouts, and service-specific metrics.

### D. A Query Returns an Empty List

**Hint:** That can be a successful query. Check `WHERE`/`LIMIT`/type discriminators; do not assume empty results mean the Query Service is down.

### E. Log Files Grow Too Large

Enabling SDK DEBUG across hundreds of pods causes log volume to explode.

**Hint:** Scope by category/pod/time, add sampling and redaction; turn it off after the incident and measure log ingestion overhead.

### F. Write Timeout Creates Duplicate Orders

**Hint:** The operation may be ambiguous; use a stable Order ID/idempotency key and verify the outcome rather than retrying with a new UUID.

### G. All Pods Go NotReady When Index Backlog Grows

**Hint:** Readiness is running an expensive `REQUEST_PLUS` query. Separate lightweight readiness from synthetic freshness checks; bound concurrency and watch Index backlog.

### H. SDK Logs Lack Trace IDs

**Hint:** Check Micrometer/OpenTelemetry propagation and Reactor context for your exact version; do not simply set ThreadLocal MDC and assume it crosses every thread.

### I. HTTP Responses Contain Raw SDK Exceptions

**Hint:** Return a safe error code + request ID; keep redacted context in access-controlled internal logs.

### J. Data Is Fresh Yet the UI Still Shows Old Data

**Hint:** Distinguish KV source, SQL++ GSI lag, Spring Cache/Redis, HTTP caches, and frontend state. SDK ping cannot diagnose all of those.

## 33. Production Checklist: SDK Logs and Endpoint Diagnostics

- [ ] Does every KV/Query/Search operation record name, outcome, duration, and correlation ID?
- [ ] Do application logs distinguish not found, timeout, RBAC, and business errors?
- [ ] Are timeouts prevented from silently turning into empty results or fake HTTP successes?
- [ ] Do ambiguous writes have idempotency and a verification workflow?
- [ ] Are Spring Data/SDK logger levels controlled for the exact version?
- [ ] Are DEBUG/TRACE enabled only time-boxed, narrowly scoped, and with a turn-off process?
- [ ] Are credentials, PII, payment data, and raw query parameters excluded from logs?
- [ ] Do metric labels avoid high-cardinality document IDs/customer IDs?
- [ ] Are `Cluster`/`ClusterEnvironment` reused across the application lifecycle?
- [ ] Are `ping()` and `diagnostics()` understood with their exact scopes?
- [ ] Is ping avoided as proof that all Index/Search/Analytics services are ready?
- [ ] Is evidence gathered from the right pod/network namespace during local failures?
- [ ] Are seed DNS, TCP/TLS, cluster topology, and discovered endpoints clearly distinguished?
- [ ] Is RBAC verified for the exact bucket/scope/collection and operations?
- [ ] Is KV `exists` returning `false` not treated as DOWN?
- [ ] Is `SELECT RAW 1` not mistaken for a business GSI test?
- [ ] Does the query index path verify `EXPLAIN`/index state?
- [ ] Do SDK/HTTP probe timeouts share a coherent budget and bounded retries?
- [ ] Is liveness independent of shared Couchbase outages?
- [ ] Do readiness dependencies match the traffic contract without heavy queries per probe?
- [ ] Do diagnostics endpoints enforce RBAC, auditing, rate limits, and redaction?
- [ ] Is tracing/MDC context propagation tested if using WebFlux?
- [ ] Do dashboards include p95/p99, errors, retries, Index backlog, and HTTP impact?
- [ ] Does the test suite have separate KV and Query connectivity tests against a test cluster?
- [ ] Are there per-operation/service/endpoint runbooks instead of restarting everything?
- [ ] Are CAS, durability, TTL, transactions, data freshness, and cache coherence tested separately?

## 34. Conclusion

**SDK logs, diagnostics, and connection endpoints are three complementary sources of evidence—not substitutes for one another.** Application logs explain requests and business context; SDK logs help investigate bootstrap, transport, retries, and timeouts; `ping()`/`diagnostics()` reveal reachability and endpoint states within the probed scope; and metrics/tracing plus server dashboards quantify impact and bottlenecks.

In **Spring Data Couchbase**, diagnose in order: **request → KV/SQL++ operation → seed/discovered endpoints → DNS/TLS/auth/RBAC → query/index plan → timeout/latency and data freshness**, while isolating caching and business logic errors. Keep logs structured with correlation IDs, redaction, budgeted timeouts, and safe retries; never turn health probes into mutation sources or restart storms.

An operable system is not the one that writes the most logs, but the one where **every log, diagnostic, and probe answers one clear question safely and verifiably**.
