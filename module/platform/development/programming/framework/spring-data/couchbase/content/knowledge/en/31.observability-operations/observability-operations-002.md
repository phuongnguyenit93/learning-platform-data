# Distinguishing Health Checks from Per-Service Couchbase Readiness

## 1. Fundamental Question: What Does “Couchbase UP” Mean?

A Spring Boot application returns `{"status":"UP"}` at `/actuator/health`. Calling `orderRepository.findById("order::1001")` succeeds normally, yet `orderRepository.findByCustomerId("c-1001")` fails because the Query Service or secondary index is not ready. In another application, SQL++ returns results while full-text search fails. These are not necessarily contradictory outcomes.

A **health check** is a test with a **specific scope**. **Readiness** is the decision about **what kind of work an instance or a service can accept and serve at that moment**. One passing check does not prove other access paths work.

This lesson belongs to the **Observability and Operations** chapter of the **SPRING_DATA_COUCHBASE** module, where we build the data access layer using document mapping, Repositories, `CouchbaseTemplate`, SQL++, reactive API selection, buckets/scopes/collections, indexes, TTL, CAS, transactions, and operational practices.

**Learning objectives:**

1. Distinguish process liveness, application readiness, SDK connectivity, per-service Couchbase readiness, and functional readiness of a use case.
2. Recognize how Data/KV, Query, Index, Search, Analytics, Eventing, and replication/XDCR dependencies appear in each API.
3. Explain what `ping`, `diagnostics`, `waitUntilReady`, KV `exists`, `SELECT RAW 1`, and queries on a named index actually prove.
4. Build Spring Boot health indicators and health groups suited to serving capability without making liveness depend on the database.
5. Decide how to handle partial failures, shared-dependency outages, and Kubernetes routing.
6. Measure service availability, latency, index freshness, and Eventing/Analytics backlog as separate quantities.
7. Write tests/operational scenarios that can diagnose incidents without generating unnecessary load.

> Rule: For every green `UP` light, answer: “UP **for which operation**, via **which service and keyspace**, within **what time budget**?”

## 2. A Couchbase Cluster Has Multiple Capabilities

~~~mermaid
flowchart TD
    APP["Orders API / Spring Data Couchbase"] --> SDK["Couchbase Java SDK"]
    SDK --> KV[("Data Service: KV")]
    SDK --> Q[("Query Service: SQL++")]
    Q --> IDX[("Index Service: GSI")]
    SDK --> S[("Search Service: full-text")]
    SDK --> ANA[("Analytics Service if deployed")]
    KV --> EVT[("Eventing Service if deployed")]
    KV --> REPL["XDCR/cross-cluster replication"]
~~~

This diagram illustrates **conceptual business dependencies**; it does not assert that every arrow is a direct network connection or that every cluster runs every service.

- **Data/KV:** `get`, `insert`, `upsert`, `replace`, `remove` by document key metadata.
- **Query:** executes SQL++, and can run statements unrelated to any collection.
- **Index:** maintains and serves GSIs so SQL++ queries can locate documents by fields; each index has its own lifecycle.
- **Search (FTS):** full-text queries and Search indexes, distinct from GSI.
- **Analytics:** analytical/dataset queries and ingestion progress if the application uses this service.
- **Eventing:** executes functions upon mutations; has deployment state, errors, and backlog.
- **XDCR/replication:** synchronizes data across clusters with its own lag; health at the source does not prove the target has caught up.

A Java SDK `Cluster` may reach some service endpoints while other services are unavailable. **Do not model everything as a single `databaseReady` flag.**

## 3. Distinguishing Liveness, Readiness, Service Health, and Functional Health

| Signal | Question Answered | Example | Does Not Prove |
| --- | --- | --- | --- |
| **Process liveness** | Is the JVM/HTTP process still running properly? | `/actuator/health/liveness` | Couchbase is able to serve |
| **Application readiness** | Should the pod receive new traffic? | `/actuator/health/readiness` | Every feature works |
| **SDK connectivity** | Can the client communicate with a service endpoint? | `ping`, `diagnostics` | Specific RBAC/keyspace/index |
| **Service readiness** | Can KV/Query/Search/... process a class of operations? | KV `exists`, SQL++ `SELECT RAW 1` | All business queries are correct |
| **Functional readiness** | Does a capability on a real keyspace/index work properly? | `findByCustomerId` with a valid GSI | Other capabilities also work |
| **Data freshness** | How far have indexes/read models caught up with mutations? | Consistent-with mutation, lag metrics | Transaction/CAS correctness |

### 3.1. Deeper Checks Usually Cost More

A `HealthIndicator` issuing a lightweight read-only KV call may be appropriate for readiness. A synthetic test that creates an Order, runs a `REQUEST_PLUS` query, checks a Search index, waits for Eventing, and deletes the fixture must run separately at low frequency with cleanup.

### 3.2. Every Health Check Is Time-Bounded

Health `UP` at 09:00:00 does not prove a request at 09:00:01 will succeed. A Query Service may be ready to accept `SELECT RAW 1` yet fail to meet the latency SLO for a query sorting millions of rows.

## 4. Case Study: Order Detail, Order List, and Extended Capabilities

Suppose an application uses bucket `shop`, scope `sales`, collection `orders`:

~~~text
Keyspace:     shop.sales.orders
Document ID:  order::o-1001
~~~

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 245000
}
~~~

Several endpoints:

| Endpoint/Feature | Couchbase Path Needed | When That Path Fails |
| --- | --- | --- |
| `GET /orders/{id}` | Data KV read by ID | Cannot read document if there is no fallback |
| `POST /orders` | Data KV write; CAS/idempotency per domain | Must not report creation success before write confirmation |
| `GET /customers/{id}/orders` | Query + GSI Index, possibly Data fetch | Field-based listing fails/delays |
| `GET /products/search?q=...` | Search Service + Search index | Full-text search fails even while KV works |
| `GET /reports/sales` | SQL++/Analytics/read model | Reports degrade per separate SLO |
| Order event processing | Eventing function or worker | Projections/notifications may lag |
| Reading data in another region | Target cluster + replication | Target region data may lag |

If the Query Service fails while KV still serves Order detail, marking **every** Orders pod NotReady could block features that are still functional. This decision must be driven by **the deployment and route contract**.

## 5. Partial Failure: “Some Services Healthy, Some Failing”

~~~text
Spring Boot process  : LIVENESS UP
Data/KV              : can get/insert
Query Engine         : unavailable or timing out
One named GSI        : offline/building
Other GSIs           : online
Search               : required Search index missing
Analytics            : not deployed
Eventing             : function backlog growing
XDCR                 : target cluster lagging
~~~

The situation above can occur within one cluster or across related systems. Describe each separately:

1. **Service unused/not deployed** — not an application outage.
2. **Service exists but unavailable** — dependency failure.
3. **Service available but specific feature/query fails** — wrong index/keyspace/RBAC or query plan.
4. **Service available but slow** — latency/capacity degradation.
5. **Service available but data is stale** — backlog/freshness issue, not a connectivity failure by default.

### 5.1. Specifically for the Index Service

The Index Service may be running while just one index is not online yet. Other queries using other indexes continue to succeed. Do not infer from “Index node UP” that `ix_orders_customer_created` is usable.

### 5.2. Specifically for Eventing

An Eventing function may be deployed yet fall behind processing mutations or fail when calling downstream systems. Deployment state only proves part of serving capability.

## 6. Capability-Based Readiness Model Instead of a Single Global Flag

Declare concrete capabilities:

~~~text
orders.kv.read          = Data + shop.sales.orders + RBAC read
orders.kv.write         = Data + RBAC write + write policy
orders.list.sqlpp       = Query + GSI + keyspace + Query RBAC
products.search         = Search + named Search index
reports.analytics       = Analytics dataset/link + Query
orders.event.projection = Eventing function + downstream sink
regional.read           = target cluster + replication freshness
~~~

A capability can span multiple services. Querying by field usually uses Query + Index, and sometimes Data fetch; hence checking `SELECT RAW 1` is insufficient to prove it works.

| Capability | Lightweight Evidence | Deep Functional Evidence |
| --- | --- | --- |
| Orders KV read | KV `exists` on exact collection | KV get of a managed fixture |
| Orders KV write | No read-only check proves full write capability | Synthetic conditional insert, cleanup, idempotency |
| Orders list SQL++ | Read-only SQL++ on right keyspace/index | Derived Spring Data query + `EXPLAIN` + assertions |
| Products full-text | Search request/index path | Fixture term hit within freshness SLO |
| Reports analytics | Lightweight query if Analytics is present | Dataset query + ingestion lag |
| Event projection | Function state/backlog | Synthetic mutation → observe side effect |
| Cross-region read | Target-cluster connectivity | Replication lag + target KV test |

Document **which capabilities are mandatory before a pod receives traffic** and which only require alerts/degradation.

## 7. Evidence Matrix: What Does a Passing Check Mean?

| Check | Valid Conclusion | Invalid Conclusion |
| --- | --- | --- |
| Liveness HTTP 200 | Health handler/process responds | Database is healthy |
| `Cluster` bean initialized | SDK object was created | Network/RBAC is already correct |
| SDK KV ping succeeds | Some KV endpoints respond | Full write/collection/index permissions |
| KV `exists` on Orders succeeds | Collection can serve a KV operation | Query/Index/Search work |
| SQL++ `SELECT RAW 1` succeeds | Query engine can execute a tiny query | GSI on `customerId` is online |
| SQL++ by `customerId` succeeds | Query/index path executed | All indexes and data freshness meet SLO |
| Search query returns response | Search endpoint/index path responds | Any arbitrary term must match |
| Analytics query succeeds | Analytics path for that query works | Dataset ingestion is always fresh |
| Eventing function deployed | Deployment state reached a certain level | All events have finished processing |
| Replication stream active | Replication mechanism is running at reported level | Target already has every source mutation |

### 7.1. A Request Failing Due to Permissions Differs from an Outage

If SDK KV reads work but Query returns permission denied, do not simply log “database down”. This may be wrong RBAC or an un-updated security policy. Increasing timeouts cannot fix missing permissions.

## 8. SDK Ping and Diagnostics: Endpoint Observation Tools

The Couchbase Java SDK provides `ping` and `diagnostics` APIs to inspect the status of endpoints/services known to the client depending on version and options.

~~~java
import com.couchbase.client.java.Cluster;

public class CouchbaseClientStatus {
    private final Cluster cluster;

    public CouchbaseClientStatus(Cluster cluster) {
        this.cluster = cluster;
    }

    public void sample() {
        var pingReport = cluster.ping();
        var diagnosticSnapshot = cluster.diagnostics();

        // Convert per-endpoint/service statuses into controlled
        // metrics/logs. Do not reduce everything to a single boolean.
    }
}
~~~

**Meaning:**

- `ping` can attempt to contact supported service types/endpoints as configured.
- `diagnostics` provides a snapshot of endpoint/client state at call time, not necessarily equivalent to a live functional query.
- The scope of probed services, report structure, and `ServiceType` selection must be verified against your exact SDK version.
- One endpoint ping succeeding does not prove all other nodes/services are responsive.
- Ping/diagnostics do not automatically verify generated SQL++, index state, or `customerId` data.

### 8.1. Do Not Open a New Connection for Every Probe

Use the Spring-managed `Cluster`. Calling `Cluster.connect(...)` repeatedly inside a health endpoint causes DNS/TLS/bootstrap/connection churn and can amplify incidents.

### 8.2. Do Not Expose Raw Reports to the Internet

Reports may contain host/port/topology details. Record metrics or high-level status; reserve detailed diagnostics for authenticated administrative channels.

## 9. waitUntilReady: Startup Does Not Replace Runtime Checks

Example in SDK 3.x to wait for a bucket to become ready:

~~~java
import java.time.Duration;

var bucket = cluster.bucket("shop");
bucket.waitUntilReady(Duration.ofSeconds(10));
~~~

`10s` only illustrates a timeout. Key points:

- `waitUntilReady` only waits for the API's condition at that moment.
- Does not prove every collection/index/Search/Analytics/Eventing resource is ready.
- Does not replace RBAC checks for business operations.
- Should not be repeated on every HTTP request or every Kubernetes probe.
- After startup succeeds, dependencies can still fail at runtime.

Depending on requirements, a startup failure from a misconfigured bucket may need fail-fast; a transient disconnection may warrant staying NotReady until recovery. Choose a clear policy.

## 10. Data Service: Health via a Collection-Specific KV Operation

Read-only `Collection.exists` on a dummy key is one way to verify KV access to the exact collection.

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

    public void check() {
        var result = orders.exists(
                "__orders_health_probe__",
                ExistsOptions.existsOptions()
                        .timeout(Duration.ofSeconds(1)));

        // result.exists() == false can still indicate success:
        // the check only needs the operation to complete without error.
    }
}
~~~

**What this check proves:** a KV operation on that collection and current account completed within timeout. If the key does not exist, `false` is a valid result.

**What this check does not prove:** write permissions, CAS/transactions, high durability, Query Service, Index, Search, or other replicas/regions.

### 10.1. Why Not Insert Then Delete in Readiness?

When many pods run concurrently, synthetic mutations on every readiness poll:

- Generate write load and index maintenance overhead.
- Can trigger Eventing and downstream side effects.
- Leave garbage data if writes/deletes time out or produce ambiguous results.
- Worsen outages when the system is already overloaded.

Move write tests to smoke/integration checks in an isolated namespace, at low frequency, with cleanup and dedicated permissions.

## 11. Query Service: What Does SELECT RAW 1 Prove?

A minimal SQL++ statement:

~~~sql
SELECT RAW 1;
~~~

It can execute without touching the Orders collection/GSI.

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.query.QueryOptions;

public class QueryEngineProbe {
    private final Cluster cluster;

    public QueryEngineProbe(Cluster cluster) {
        this.cluster = cluster;
    }

    public void check() {
        cluster.query(
                "SELECT RAW 1",
                QueryOptions.queryOptions()
                        .timeout(Duration.ofSeconds(1)));
    }
}
~~~

**A passing result shows** the Query Service can execute a tiny query, but does not verify:

1. Query permissions on `shop.sales.orders`.
2. That the index on `customerId` is online.
3. That the query planner has an appropriate index.
4. Data Service body fetches during query execution.
5. That the index reflects recent mutations.
6. Whether business queries meet latency SLOs.

A cluster with a healthy Data Service but a failing Query Service can still serve `findById`. That is why separate capability health signals are needed.

## 12. Index Service: Process State and Named GSIs Differ

The Index Service maintains Global Secondary Indexes. One index may be offline/building while others are online. Do not just ask “Is Index Service UP?”—ask:

- Is named index `ix_orders_customer_created` deployed on `shop.sales.orders`?
- Is the index state ready for query use per your Server version?
- Which index does the SQL++ planner pick, and is there an unwanted fallback?
- Do query scans/fetches finish within timeout?
- Does the index have mutation backlog or lack data freshness?

Illustrative index:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

Query path:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

With a query-plan test:

~~~sql
EXPLAIN
SELECT META(o).id AS documentId,
       o.customerId, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = "c-probe"
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

**Do not run CREATE INDEX or rebuild indexes inside a health handler.** Schema/index provisioning belongs to migration/deployment. Index state metadata can be inspected via management/system keyspaces with proper permissions, used in authorized smoke tests/monitors rather than requiring every application service account to be cluster admin.

### 12.1. Online Does Not Mean Fresh

A GSI can be online yet not caught up to the latest mutation. `REQUEST_PLUS` on SQL++ may force waiting for the index up to the request watermark; it can increase latency/timeouts. Freshness SLOs require dedicated metrics/tests rather than inferring from online index status.

## 13. Field-Based SQL++ Often Requires Multiple Services Together

~~~mermaid
flowchart LR
    APP["OrderRepository.findByCustomerId()"] --> Q[("Query Service")]
    Q --> IDX[("Index Service")]
    IDX --> Q
    Q --> DATA[("Data Service if fetching body")]
    DATA --> Q
    Q --> MAP["Spring Data converter / entity mapping"]
~~~

`SELECT RAW 1` proves the Query Engine responds, whereas `findByCustomerId` also depends on:

- A GSI capable of looking up the field.
- `SELECT` permissions on the exact keyspace.
- Data Service serving body fetches when required by the query plan.
- Spring Data type discriminators, mapping, and entity converters.
- `WHERE`, `ORDER BY`, `LIMIT`, and tenant filters.
- Server capacity to meet deadlines under load.

If the goal is readiness for the **Order list capability**, verify that exact path. If the goal is merely Query Engine connectivity, the minimal SQL++ query stays close to that scope.

## 14. Read-Only Diagnostic for a Business Index Path

A deeper check can run read-only SQL++ against the exact collection and field:

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

public class OrderIndexPathDiagnostic {
    private final Cluster cluster;

    public OrderIndexPathDiagnostic(Cluster cluster) {
        this.cluster = cluster;
    }

    public void check(String customerId) {
        String sql = """
            SELECT RAW META(o).id
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
            LIMIT 1
            """;

        cluster.query(sql,
                QueryOptions.queryOptions()
                        .parameters(JsonObject.create()
                                .put("customerId", customerId))
                        .scanConsistency(
                                QueryScanConsistency.NOT_BOUNDED)
                        .timeout(Duration.ofSeconds(2)));
    }
}
~~~

**Zero rows can still be a successful query** if the test `customerId` does not exist. Only assert non-empty rows when using a sentinel fixture and when that check is a dedicated functional test.

Notes:

- Verify via `EXPLAIN` that the query actually uses the intended index.
- `NOT_BOUNDED` does not enforce index freshness; it is suited to checking *query executability*, not read-after-write.
- `REQUEST_PLUS` may wait for the index; do not set it by default in every readiness check.
- The `2s` timeout is illustrative only and must be tuned to SLOs and probe budgets.
- Raw SDK SQL++ may differ from Repository-generated SQL++ regarding type discriminators/projections.

Place this diagnostic in a low-frequency synthetic monitor or startup/smoke check unless the business contract mandates verifying this path in readiness.

## 15. Search Service: Full-Text Readiness Is Independent of GSI

Search (FTS) serves queries such as finding products by keywords. KV `get(productId)` and SQL++ `SELECT RAW 1` can be UP while the Search index `products_text` is not online or has not ingested new documents yet.

Classification:

| Check | What It Proves |
| --- | --- |
| Search endpoint/connectivity check | Communication path to the checked Search service exists |
| Read-only Search query on named index | The index path can execute a query |
| Query for expected sentinel fixture term | Fixture data is reflected in the Search index |
| Measure mutation→Search visibility | Search freshness under the specific workload |
| Search latency/error/backlog | Performance and operational SLOs |

**Do not copy SQL++ GSI `QueryScanConsistency.REQUEST_PLUS` onto Search and assume identical semantics.** Search has its own consistency options depending on SDK/Server version; verify the exact API when writing synthetic freshness tests.

### 15.1. Zero Search Hits Does Not Automatically Mean Service Down

If a query succeeds but the term matches no documents, an empty result is normal. Checking sentinel data requires a managed fixture and explicit expectations.

### 15.2. Absence of Search Can Also Be Normal

An Orders deployment that does not use full-text Search should not treat the absence of deployed Search nodes as a readiness failure.

## 16. Analytics Service: Engine UP Can Still Have Ingestion Lag

Analytics (if deployed and used by the app) typically serves analytical/data reads in a separate model. Distinguish:

1. Does the Analytics Service accept and execute queries?
2. Are datasets/links configured with proper permissions?
3. Has ingestion from the source reached the expected watermark?
4. Do aggregate queries finish within latency SLOs?

A simple query may succeed even while the dataset lacks recent mutations. In that case **availability** is good, yet **freshness** misses its SLO.

| Situation | Right Conclusion |
| --- | --- |
| Cluster does not deploy Analytics, app does not use it | Not a dependency failure |
| Analytics endpoint unavailable while KV/Query work | Analytics capability DOWN; evaluate other capabilities separately |
| Analytics query returns stale numbers | Check ingestion lag/caching/logic; do not assume engine DOWN |
| Report query times out on large scan | Check workload/plan/capacity, not just connectivity |

Do not run heavy reports continuously inside Kubernetes readiness. Separate Analytics synthetic monitors and ingestion metrics dashboards.

## 17. Eventing Service: Function Deployed Does Not Prove Events Processed

A typical Eventing flow:

~~~text
Order KV mutation ACKed
  -> Eventing receives mutation via pipeline
  -> Function processes/transforms
  -> Downstream projection/notification/read model updated
~~~

Observe independently:

- Function state: deployed, paused, stopped, or equivalent state for your version.
- Event processing backlog/lag.
- Handler errors/retries and downstream callability.
- Successful throughput and end-to-end latency to target side effects.
- Recovery behavior after downtime.
- Idempotency if events are retried/replayed.

**An UP KV health check does not prove Eventing has processed mutations**, and a deployed function does not mean projections are updated.

Synthetic Eventing tests can cause side effects (emails, payments, downstream events). Never run such tests in liveness/readiness; if needed, use a test namespace, guard logic, cleanup, and low frequency.

Eventing incidents should be reported per pipeline/function rather than blocking healthy KV routes by default.

## 18. XDCR and Multi-Cluster: Healthy Source Does Not Guarantee Healthy Target

A writer writes Orders to cluster A while a reader in another region reads from cluster B via XDCR/replication:

~~~mermaid
flowchart LR
    W["Writer region A"] --> A[("Cluster A")]
    A --> R["XDCR / replication"]
    R --> B[("Cluster B")]
    C["Reader region B"] --> B
~~~

An ACKed mutation at A does not mean B immediately has the record. Monitor independently:

- KV connectivity and serving state at cluster A.
- Availability and read permissions at cluster B.
- Replication stream state, backlog, lag, and conflict handling.
- Query/Index readiness **at B** if the reader uses SQL++.
- Cross-region read-after-write SLO; this is generally not the same contract as local active KV reads.

SQL++ `QueryScanConsistency.REQUEST_PLUS` at A does not replicate data to B. For topologies without XDCR, **do not make replication health a mandatory application dependency**.

## 19. Spring Boot Actuator: Global Health and Health Groups Have Different Purposes

Spring Boot Actuator can expose:

~~~text
GET /actuator/health
GET /actuator/health/liveness
GET /actuator/health/readiness
GET /actuator/health/{custom-group}
~~~

Example configuration:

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

- **Global health:** aggregates registered contributors according to policy.
- **Liveness:** process/application state; typically excludes Couchbase.
- **Readiness:** decides whether the pod should accept new traffic per the service contract.
- **Custom groups:** health/metric groupings for KV, Query, or specific capabilities for diagnostics.

### 19.1. Auto-Configured Couchbase Contributor Also Has a Scope

Some Spring Boot versions provide a Couchbase health contributor when classpath/bean conditions are met. Before including `couchbase` in a health group, verify that the contributor actually exists and inspect what check it runs, its timeout, and whether it touches collections/SQL++.

**Never assume `couchbase: UP` means all of KV, Query, GSI, Search, Analytics, and Eventing are ready.**

### 19.2. Do Not Leak Diagnostics via HTTP Health

Public health responses should return only the necessary status. Exceptions, hostnames, TLS/credential details, or topology specifics belong in access-controlled logs/metrics systems.

## 20. Writing a Collection-Specific KV HealthIndicator

A read-only check on `shop.sales.orders` can use `exists` on a key that need not exist.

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
                    .withDetail("capability", "orders.kv.read")
                    .build();
        } catch (RuntimeException failure) {
            // Safe logging: categorize the error, never output credentials.
            return Health.down()
                    .withDetail("capability", "orders.kv.read")
                    .build();
        }
    }
}
~~~

**`exists(false)` is still UP** if the SDK completes the operation; the sentinel key does not need to exist. The contributor name `ordersKv` supports group configuration.

Limitations:

- Does not prove write permissions, CAS, transactions, durability, or TTL workflows.
- Does not check Query/Index/Search/Analytics.
- Does not guarantee the next request will always succeed.
- The `1s` timeout is illustrative and must be chosen from the actual budget.

Avoid infinite retries in `health()` or opening a new `Cluster.connect` on every probe.

## 21. Separate Query Service HealthIndicator

Another contributor can run `SELECT RAW 1` to check the SQL++ engine **without requiring a GSI**.

~~~java
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.query.QueryOptions;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("queryEngine")
public class QueryEngineHealthIndicator implements HealthIndicator {
    private final Cluster cluster;

    public QueryEngineHealthIndicator(Cluster cluster) {
        this.cluster = cluster;
    }

    @Override
    public Health health() {
        try {
            cluster.query("SELECT RAW 1",
                    QueryOptions.queryOptions()
                            .timeout(Duration.ofSeconds(1)));

            return Health.up()
                    .withDetail("capability", "query.engine")
                    .build();
        } catch (RuntimeException failure) {
            return Health.down()
                    .withDetail("capability", "query.engine")
                    .build();
        }
    }
}
~~~

You can now observe statuses like:

~~~text
ordersKv      UP
queryEngine   DOWN
liveness      UP
~~~

There is no contradiction when the Query Service fails while Data/KV remains operational.

**Query engine UP still does not prove the named Orders GSI is online**; the business SQL++ path in section 14 is a distinct capability. Do not force that deep query to run on every liveness probe.

## 22. Configuring Health Groups by Contract

Example assuming the Orders API treats KV as a vital dependency while Query Service is monitored separately:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ordersKv
        query-path:
          include: queryEngine
~~~

Endpoints:

~~~text
/actuator/health/liveness
/actuator/health/readiness
/actuator/health/query-path
~~~

- `liveness`: process remains responsive.
- `readiness`: availability state plus read-only KV check per the example contract.
- `query-path`: monitors the Query Engine without directly controlling pod readiness.

If every route in a deployment strictly requires SQL++, you may consider including `queryEngine` in readiness. However, if a shared Query cluster fails, **all pods may go NotReady**, including routes that could still serve KV; evaluate this policy carefully.

### 22.1. Health Group IDs Must Match Real Contributors

If there is no `ordersKv` or `queryEngine` bean, Spring Boot may report an invalid include configuration depending on version. Do not disable validation to hide typos; test the context and endpoints in a test environment.

### 22.2. A Single Boolean Readiness Can Be Too Coarse

If an Orders KV API and a Search API have different routing needs, consider splitting deployments/services or implementing degradation mechanisms and per-capability metrics.

## 23. Kubernetes: Probes for Routing, Synthetic Monitors for Deep Functionality

Example Deployment with Actuator on the same main HTTP port 8080:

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

These numbers are examples, not universal latency standards.

- `startupProbe` gives the app time to finish starting up.
- `livenessProbe` can trigger a restart when the process is genuinely broken.
- `readinessProbe` removes/adds the pod in Service endpoints.

### 23.1. Do Not Put Couchbase into Liveness

A temporary Couchbase outage must not be treated by default as a broken JVM. Mass restarts can trigger DNS/TLS/bootstrap/reconnect storms without recovering the database.

### 23.2. Management Port May Not Reflect the Main Application Port

If Actuator runs on a separate port, the management port may report UP while the business port fails. Whenever possible, expose health checks on the main serving port or use additional health paths supported by your Spring Boot version.

### 23.3. Readiness Does Not Replace Runtime Error Handling

Outages can still start between two probes. Controllers/services need timeouts, backoff/circuit breakers, idempotency, and meaningful HTTP errors.

## 24. Drop Readiness or Just Alert?

| Situation | Reasonable Option | Criterion |
| --- | --- | --- |
| JVM broken, not serving HTTP | Liveness DOWN | Restart helps recovery |
| App not done initializing | Readiness DOWN | Not accepting traffic yet |
| Wrong KV credentials, all APIs need KV | Readiness DOWN + alert | Configuration error |
| Shared Data Service outage | Readiness per contract + alert | Are there fallbacks / DB-free routes? |
| Query fails while KV detail still works | Query capability DOWN | Not necessarily drop every pod |
| One named GSI not online yet | Orders list DOWN, Query engine may be UP | Do other routes still work? |
| Search index fails | Search-specific alert/degradation | Search criticality |
| Analytics ingestion lag | Freshness alert | Query engine may be UP |
| Eventing backlog | Processing-lag alert | Projection/notification criticality |
| XDCR lag at B | Replication/target alert | Source A is still healthy |

**Do not hide real failures by always reporting UP.** If you choose not to include a dependency in readiness, you still need error handling and alerts for failing features.

### 24.1. Consider Cascade Effects When All Pods Go NotReady

A shared dependency outage can make every pod lose readiness at once. That must be an **intentional decision**, not an accidental side effect of including every health contributor.

## 25. Security and RBAC Also Affect Check Results

An account might experience:

~~~text
SDK ping KV endpoint        SUCCESS
KV exists on orders         SUCCESS
SQL++ SELECT on orders      PERMISSION DENIED
Search query on index       PERMISSION DENIED
~~~

This is not evidence that the Couchbase Data Service is DOWN. Identify:

- Permissions per bucket/scope/collection and operation.
- Identity/secrets of Spring Data Repositories, Templates, and the SDK.
- Query/Index/Search RBAC for your version.
- Recent changes to secrets, TLS certificates, or network policies.

Do not fix this by granting full admin to the application. Synthetic monitors needing deep permissions should use a separate, scoped identity.

Each contributor answers a narrow question; only combine them in routing contracts after measuring the impact.

## 26. Availability, Latency, Freshness, and Correctness Are Different Contracts

A service can be **available** yet still **slow**, **stale**, or **violating business invariants**.

| Property | Question | Appropriate Evidence |
| --- | --- | --- |
| **Availability** | Does the operation succeed? | Scoped health check, success/error rate |
| **Latency** | How fast does it respond, and do p95/p99 meet SLO? | SDK/HTTP durations |
| **Capacity** | Under higher concurrency/write rate, are there backlogs/timeouts? | Load tests, CPU, memory, queues |
| **Freshness** | How caught up are GSI/Search/Analytics/replicas with mutations? | Lag metrics, mutation-aware tests |
| **Correctness** | Do CAS, transactions, auth, and idempotency preserve invariants? | Integration/concurrency tests |

Example:

~~~text
query.engine         UP
orders.list.sqlpp    UP but p99 = 2200ms, breaching SLO
orders.namedIndex    online but backlog still rising
products.search      UP but index still missing new products
eventing.projection  running but processing events slowly
~~~

This table does not mean you must merge those states into a single enum. It shows that **each conclusion requires its own metric**.

### 26.1. Query Readiness Is Not a Consistency Guarantee

The SQL++ query `SELECT RAW 1` does not use a GSI. A GSI query with `NOT_BOUNDED` may not see recent mutations yet. `REQUEST_PLUS` or `consistentWith(MutationState)` addresses index freshness requirements; that choice can raise latency and does not make the Query Service healthier.

### 26.2. Caches Can Completely Mask Database Operations

A `@Cacheable` hit can return a response without touching KV/Query at all. When measuring service readiness or query freshness, bypass the result cache and hit the SDK/DAO directly. Conversely, caching can be an intentional fallback in a degraded-mode contract.

## 27. Metrics and Tracing by Service/Capability Name

| Source | Metrics and Events to Track |
| --- | --- |
| Spring Boot | Liveness/readiness transitions, HTTP 5xx, pod restarts |
| Couchbase SDK | KV/Query/Search timeouts, retries, connection endpoint status |
| Data/KV | Read/write latency, mutation rate, ambiguous errors, CAS conflicts |
| Query | Request count, p50/p95/p99, timeouts, scan/fetch/sort cost |
| Index | Index online state, mutation backlog/lag, update/scan utilization |
| Search | Query latency/errors, Search index state, indexing lag |
| Analytics | Query errors, dataset/link status, ingestion progress |
| Eventing | Function state, backlog, handler failures/retries, event processing latency |
| XDCR | Replication stream state, backlog/lag, target visibility |
| Synthetic monitors | Capability pass/fail, last success, duration, fixture errors |

Exact metric names vary by Couchbase Server, SDK, Micrometer, or monitoring stack. Never invent a metric name and claim it exists in every deployment.

### 27.1. Diagnostic Trace Example

~~~text
requestId=req-921
route=GET /customers/{id}/orders
capability=orders.list.sqlpp
keyspace=shop.sales.orders
kv.health=UP
query.engine.health=UP
index.path.health=DEGRADED
db.query.elapsed_ms=2510
db.error.category=timeout
http.status=503
~~~

This is a custom illustrative format, not default SDK output. Never log passwords, bearer tokens, payment details, or full customer JSON payloads.

### 27.2. Log State Transitions Rather Than Every Probe

If hundreds of pods print full SDK ping reports every 5 seconds, logs explode and expose topology details. Prefer metrics/histograms, and log UP/DOWN state transitions, error categories, and bounded diagnostic samples.

## 28. Reactive Health: Only UP After Real I/O Completes

A WebFlux application may use `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate`. In a reactive health indicator, **creating a Publisher does not mean the dependency was checked**.

~~~java
// Pseudocode: reactiveKvReadOnlyCheck() is an I/O Publisher
// injected per your SDK/Spring Data version's API.
Mono<Health> health() {
    return reactiveKvReadOnlyCheck()
            .thenReturn(Health.up().build())
            .onErrorResume(error ->
                    Mono.just(Health.down().build()));
}
~~~

Anti-patterns:

~~~java
// Wrong: blocking call runs before Mono is created.
Mono.just(blockingCollection.get(id));

// Wrong: stalls the event loop.
reactiveCollection.get(id).block();

// Wrong: fire-and-forget then immediately returns UP.
reactiveCollection.get(id).subscribe();
return Mono.just(Health.up().build());
~~~

`ReactiveHealthIndicator` keeps the health pipeline non-blocking when both the application and SDK are reactive. If using a synchronous `HealthIndicator` in WebFlux, verify threading/offloading and timeouts rather than assuming blocking calls on the event loop are safe.

Reactive programming coordinates I/O; **it does not make Data/Query/Index Services self-heal** and does not eliminate index wait times when queries demand high consistency.

## 29. Timeout Budgets and Readiness Flapping

A 2-second readiness timeout with a custom Query probe taking up to 5 seconds causes kubelet to fail the probe before the Java SDK returns.

Example budget, **not a fixed number to apply everywhere**:

~~~text
Kubernetes readiness timeout: 2s
  + HTTP/Actuator overhead
  + one KV exists with 1s timeout
  + margin for scheduler/network
~~~

Principles:

1. Align SDK operation timeouts with the probe deadline.
2. Keep readiness lightweight with no infinite retries.
3. Choose `periodSeconds`, `timeoutSeconds`, and `failureThreshold` based on startup/runtime behavior and tolerable spikes.
4. Move long Query/Index deep checks to synthetic monitors.
5. Track readiness transitions, not only current state.
6. Limit probe frequency/concurrency so probes do not amplify outages.
7. When a dependency is slow, request-level circuit breakers, rate limits, and backpressure are still essential.

### 29.1. Shared Dependency Outages Are a Special Case

If every pod is impacted by a failing Query cluster, readiness including Query can strip all endpoints from the Kubernetes Service. That **may be appropriate** for a SQL++-only service, but should not accidentally block still-healthy KV routes.

### 29.2. Do Not Increase Timeouts to Hide Misconfiguration

Permission denied, a missing collection, or a missing index will not become valid by waiting 30 seconds instead of 2 seconds. Classify the error before tuning timeouts and retries.

## 30. Testing Health Policy Separately from Real Couchbase State

A reliable test suite should have two layers.

### 30.1. Contract/Unit Tests Can Use Fake Operations

~~~text
Scenario A: KV succeeds, Query fails
  ordersKv = UP
  queryEngine = DOWN
  liveness = UP
  readiness = depends on group policy

Scenario B: KV fails, Query succeeds
  ordersKv = DOWN
  queryEngine = UP
  readiness includes ordersKv = DOWN

Scenario C: KV exists returns false
  ordersKv = UP (operation succeeded)

Scenario D: SELECT RAW 1 succeeds but named GSI missing
  queryEngine = UP
  orders.list.sqlpp = DOWN / DEGRADED
~~~

Unit tests only verify health policy, not real SDK/Server connectivity.

### 30.2. Spring Boot Health Endpoint Integration Test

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
class CapabilityHealthIT {

    @Autowired
    private TestRestTemplate http;

    @Test
    void kvReadinessIsUpInPreparedTestCluster() {
        ResponseEntity<String> result = http.getForEntity(
                "/actuator/health/readiness", String.class);
        assertEquals(HttpStatus.OK, result.getStatusCode());
    }

    @Test
    void queryGroupCanBeCheckedIndependently() {
        ResponseEntity<String> result = http.getForEntity(
                "/actuator/health/query-path", String.class);
        assertEquals(HttpStatus.OK, result.getStatusCode());
    }
}
~~~

Preconditions: Actuator/probes enabled, matching contributor IDs, configured test `Cluster` bean, and ready Orders collection and Query Service. This test does not measure GSI freshness nor prove Search/Analytics/Eventing.

### 30.3. Testing Partial Outages in a Lab Cluster

| Scenario | KV | Query Engine | Order Index Path | What to Observe |
| --- | --- | --- | --- | --- |
| Baseline | UP | UP | UP | Health groups match design |
| Query service unavailable | May be UP | DOWN | DOWN | Liveness is not pulled DOWN |
| Named index offline | UP | UP | DOWN | Query engine differs from index readiness |
| Wrong KV permission | DOWN | May be UP | Depends | Distinguish RBAC from outage |
| Search index missing | UP | UP | Unrelated | Search capability DOWN separately |
| Analytics ingestion lag | UP | May be UP | Unrelated | Freshness alert |
| Eventing backlog | UP | May be UP | Unrelated | Processing lag metrics |
| XDCR target lag | Source UP | May be UP | Unrelated | Target freshness SLO |

Never inject faults in production; node/network disruptions require an isolated cluster, operational authorization, and a rollback runbook.

## 31. Runbook: Health Is Green but Business Requests Fail

~~~mermaid
flowchart TD
    A["Business request fails"] --> B{"Which service does the capability use?"}
    B --> K["KV / Data"]
    B --> Q["SQL++ Query + Index"]
    B --> S["Search / Analytics / Eventing / XDCR"]
    K --> C["Read-only KV on right collection and RBAC"]
    Q --> D["SELECT RAW 1; real query; EXPLAIN"]
    S --> E["Index/function/dataset/replication status, lag"]
    C --> F{"Network/auth/timeout error?"}
    D --> F
    E --> F
    F -->|Yes| G["Classify root cause, recover, re-measure"]
    F -->|No| H["Mapping, cache, data freshness, CAS/transaction"]
~~~

Recommended sequence:

1. Identify the route and operation type: KV, Query, Index, Search, Analytics, Eventing, or replication.
2. Check process liveness and application readiness **by actual group**.
3. Inspect SDK endpoint diagnostics, DNS/TLS networking, credentials, and RBAC.
4. For KV: run a read-only operation against the exact bucket/scope/collection.
5. For Query: separate `SELECT RAW 1` (engine) from field queries (GSI).
6. For Index: inspect named index online state, `EXPLAIN`, backlog, and consistency mode.
7. For Search: inspect Search index, query path, and freshness/lag.
8. For Analytics: separate query engine from ingestion/dataset freshness.
9. For Eventing: check function state, backlog, and handler errors.
10. For XDCR: compare source, target, and replication lag.
11. Distinguish cache/mapping bugs from stale source/index data.
12. After remediation, measure request error rate, p95/p99, readiness transitions, and user impact.

**Do not restart every pod or raise every timeout as a default reflex.** Those actions do not fix an uncreated named index or broken RBAC.

## 32. Health Does Not Guarantee CAS, Durability, TTL, or Transactions

Even when `ordersKv` is UP, these questions still need independent verification:

- **CAS/optimistic locking:** does `@Version` prevent lost updates on Orders?
- **Durability:** do mutations satisfy the durability/replication level chosen by the business?
- **TTL/expiry:** do sessions expire via metadata rather than just having a JSON `expiresAt` field?
- **Transactions:** do creating an Order and deducting Inventory commit/roll back together when required?
- **Idempotency:** can a write timeout followed by a retry create an Order or charge twice?
- **Scan consistency:** has the GSI seen the mutation per `REQUEST_PLUS` or `MutationState`?
- **Cache invalidation:** is Redis/Caffeine/CDN stale even though Couchbase is fresh?
- **Authorization:** is the tenant/user allowed to read the row?

Health routing does not replace write conditions or access controls. An `UP` status is only meaningful within **the scope of the executed check**.

## 33. Design Mistakes to Avoid

1. Collapsing all of Couchbase into one `databaseReady` flag and hiding partial failures.
2. Assuming SDK ping UP means all services/keyspaces/indexes work.
3. Treating `SELECT RAW 1` as a Global Secondary Index test.
4. Failing to check named indexes and `EXPLAIN` when SQL++ business queries fail.
5. Assuming an online GSI is already caught up to the latest mutation.
6. Putting full-text Search failures into liveness of an Orders KV API.
7. Treating missing Analytics nodes as an outage when the app does not use Analytics.
8. Assuming a deployed Eventing function has finished processing all events.
9. Assuming a source cluster ACK means the XDCR target already has the document.
10. Treating KV `exists(false)` as proof that Data Service is DOWN.
11. Adding every contributor to readiness without checking route dependencies.
12. Binding database connectivity to liveness and causing restart storms.
13. Inserting/deleting synthetic fixtures on every readiness probe.
14. Running heavy `REQUEST_PLUS` queries continuously in readiness.
15. Opening a new SDK `Cluster` connection on every health check.
16. Raising timeouts instead of fixing RBAC, collection names, or missing indexes.
17. Turning timeout errors into empty lists and reporting the API as UP.
18. Failing to track tail latency, error rates, index backlog, and data freshness.
19. Exposing full diagnostics, certificates, or credentials in health responses.
20. Using `Mono.just(blockingCall())` thinking health is non-blocking.
21. Probing only the management port while the main application port is not serving.
22. Not testing partial outages and recovery in a lab environment.
23. Treating a cache hit as proof that a fresh SQL++ query ran.
24. Using liveness/readiness as a substitute for transaction/CAS/idempotency protections.

## 34. Hands-On Exercises

### Exercise A — KV Still Works, SQL++ Fails

`findById` succeeds, while `findByCustomerId` times out.

**Solution guide:** Data/KV may still be operational. Check Query Service, Index Service, index path, `EXPLAIN`, and Query timeouts. Do not jump to concluding Data Service is DOWN.

### Exercise B — Query Engine UP, Named Index Missing

`SELECT RAW 1` runs fine, while queries by `customerId` report a missing index.

**Solution guide:** `queryEngine = UP`, yet `orders.list.sqlpp = DOWN`; fix index provisioning/query plan rather than raising timeouts.

### Exercise C — Search Returns No Hits

A Search request against `products_text` completes, but a random keyword yields no matches.

**Solution guide:** Zero hits does not mean the service is down. Use a fixture term if you need to verify data visibility.

### Exercise D — Eventing Backlog

An Order mutation is ACKed, yet the dashboard projection has not updated.

**Solution guide:** Monitor Eventing function processing lag and downstream sinks; do not force Orders API liveness DOWN.

### Exercise E — Analytics Not Deployed

Neither the cluster nor the app uses Analytics, yet readiness insists on checking Analytics every time.

**Solution guide:** Remove unused dependencies from readiness and keep capability checks aligned with the real app.

### Exercise F — KV Permitted, Query Permission Denied

An account can run KV `exists` but SQL++ `SELECT` is rejected.

**Solution guide:** Separate RBAC by operation and keyspace; do not solve with retries or indiscriminately granting admin.

### Exercise G — Too Many Readiness Queries

A large deployment runs a `REQUEST_PLUS` SQL++ query sorting thousands of Orders every two seconds.

**Solution guide:** The probe is too expensive and can cause index waits/timeouts/flapping. Use a lightweight check and separate synthetic Query/Index checks.

### Exercise H — Stale Replication Target

The writer in cluster A gets an ACK, while a reader in B does not see the Order yet.

**Solution guide:** XDCR and target freshness are separate; Query scan consistency at A does not synchronize B.

### Exercise I — Liveness During a Shared Outage

Couchbase is unavailable, yet the JVM is healthy and able to recover connections.

**Solution guide:** Liveness usually stays UP. Readiness/degradation depends on the traffic contract, paired with alerts and error handling.

### Exercise J — Reactive HealthIndicator

A developer uses `Mono.just(blockingSdkPing())` and reports UP.

**Solution guide:** The blocking call already ran before creating the `Mono`. Use the reactive SDK or offload blocking work, awaiting real success/error signals.

## 35. Pre-Production Review Checklist

- [ ] Separated process liveness, app readiness, SDK connectivity, and per-service capabilities?
- [ ] Identified which Couchbase services are actually deployed and used by the app?
- [ ] Does every route have a Data/Query/Index/Search/Analytics/Eventing/XDCR dependency map?
- [ ] Is the readiness contract clearly documented per route and degradation capability?
- [ ] Is liveness independent of shared Couchbase outages?
- [ ] Evaluated all-pods-NotReady and cascading failure scenarios?
- [ ] Does the KV probe target the right bucket/scope/collection with a read-only operation?
- [ ] Is `exists(false)` treated as a valid response?
- [ ] Is the SQL++ Query Engine check distinct from the named index path check?
- [ ] Are index online status and query plan/`EXPLAIN` checked in smoke/deploy workflows?
- [ ] Is Search index readiness/freshness monitored separately from SQL++ GSI?
- [ ] Is Analytics not marked DOWN when unused, and is ingestion lag separated from the engine?
- [ ] Are Eventing function state and processing backlog measured separately?
- [ ] Are XDCR source/target health and lag tracked independently?
- [ ] Are SDK ping/diagnostics interpreted per endpoint/service rather than as a single boolean?
- [ ] Avoided creating a new `Cluster.connect` on every probe?
- [ ] Verified Spring Boot contributor names/health groups on the actual framework version?
- [ ] Do Kubernetes probe paths/ports/timeouts match the main serving path?
- [ ] Do probes have reasonable timeouts, frequencies, and concurrency limits?
- [ ] Avoided writing/deleting documents and triggering side effects inside readiness?
- [ ] Do alerts cover p95/p99, errors, backlog, and freshness beyond UP status?
- [ ] Do health responses avoid leaking credentials, PII, topology, or stack traces?
- [ ] Does reactive health avoid blocking the event loop or fire-and-forget subscriptions?
- [ ] Do tests cover partial failures and recovery in an isolated environment?
- [ ] Are there per-service runbooks instead of a blanket restart reaction?
- [ ] Do CAS, TTL, durability, transactions, caching, idempotency, and freshness have separate tests?

## 36. Conclusion

**A Spring Boot health check does not mean every Couchbase service is ready.** An SDK ping, KV `exists`, SQL++ `SELECT RAW 1`, a business query using a GSI, or a Search query are checks with **different scopes**. The Data Service can work while Query fails; Query can work while a named index is offline; Search, Analytics, Eventing, and replication each have their own states and lags.

In **SPRING_DATA_COUCHBASE** systems, organize observability around each use case's **capabilities**, keep liveness strictly for the process, use readiness for routing decisions on essential dependencies, and reserve deep checks for bounded monitoring/smoke/integration tests. Measure availability, tail latency, capacity, and data freshness separately; do not turn health endpoints into a source of load, restart storms, or false guarantees about CAS/transactions.

An `UP` status is only useful when everyone knows **which operation was checked, on which service, and with what timeout**. Then operations teams can pinpoint exactly where to intervene — Data, Query, Index, Search, Analytics, Eventing, or XDCR — instead of staring at a single aggregated green light.
