# Connection, Key-Value, and Query Timeouts

## 1. Why Distinguish Different Timeout Types?

In **Spring Data Couchbase**, the same application can encounter three situations: failing to bootstrap the cluster at startup, slow document reads by ID, or incomplete SQL++ queries. All three can surface as a *timeout*, yet their scopes differ. Adjusting the wrong one only makes the application wait longer without resolving the cause.

This lesson belongs to the **Connection Configuration** chapter of the **SPRING_DATA_COUCHBASE** module. Mastering timeouts helps build a data layer based on document mapping, repositories, `CouchbaseTemplate`, and SQL++, while preparing for decisions on indexes, TTL, CAS, transactions, and reactive APIs according to performance, consistency, and operational requirements.

After this lesson, you can:

- Explain **connect timeout**, **Key-Value (KV) timeout**, and **query timeout**.
- Configure timeouts through Spring Boot and the Couchbase Java SDK.
- Set a per-operation limit for a KV read or a SQL++ query.
- Design a time budget for an entire HTTP request, including retries and result handling.
- Distinguish timeouts from DNS, TLS, RBAC, bucket/collection, or missing-index errors.
- Understand why a **timed-out write does not guarantee the write was not applied**, avoiding retries that corrupt data.

The examples use **Spring Boot 3.x** with compatible Spring Data Couchbase and Couchbase Java SDK 3.x. Advanced configurations, defaults, and APIs can vary by version; always consult the configuration metadata of the deployed version.

## 2. Three Timers at Three Different Layers

Suppose a product management application accesses the keyspace:

~~~text
Couchbase Cluster
└── Bucket: inventory
    └── Scope: catalog
        └── Collection: products
~~~

A request passes through logical layers:

~~~mermaid
flowchart TD
    A["HTTP / Service"] --> B["Spring Data Repository or CouchbaseTemplate"]
    B --> C["Couchbase Java SDK"]
    C --> D{"Operation group?"}
    D --> E["Bootstrap / Connection<br/>connect timeout"]
    D --> F["KV: get, upsert, remove<br/>KV timeout"]
    D --> G["SQL++: SELECT, JOIN<br/>query timeout"]
    E --> H["Cluster / topology"]
    F --> I["Data service"]
    G --> J["Query / Index service"]
~~~

| Type | Scope | When Involved? | Example |
| --- | --- | --- | --- |
| Connect | Establishing connection, SDK bootstrap to cluster | Opening client/communication and topology | Cannot reach seed node |
| KV | Read/write operations by document key | `get`, `exists`, `insert`, `upsert`, `replace`, `remove` | `repository.findById(id)` waits too long |
| Query | SQL++ request | Attribute queries, aggregations, joins | `findBySku(...)` or `cluster.query(...)` waits too long |

**Do not equate the three timeouts.** Increasing `connect` does not make SQL++ run faster. Increasing `kv` does not fix a Query missing an index. Increasing `query` does not fix a wrong password or unreachable TLS endpoint.

### 2.1. A Timeout Is Not a Fixed Execution Time

Configuring `kv: 2s` does not mean every KV request waits a full two seconds; a healthy request can finish in a few milliseconds. It is the time budget for that category of operations. When the limit expires, the SDK raises an error even though the application may not know the final outcome on the server side.

Observed latency can include multiple stages such as dispatch queuing, network transit, internal retries, and service execution. Therefore, inspect the **error context** and metrics rather than looking only at the exception class name.

### 2.2. An HTTP Request Deadline Is a Separate Limit

An API endpoint might perform a KV read, run a query, and return a response. If the gateway enforces a 3-second deadline for the whole request, you must account for the entire execution chain:

~~~text
HTTP request budget: 3.0 seconds (illustrative only)
├── Input processing and validation: 0.2 s
├── KV read budget:                  0.5 s
├── SQL++ budget:                    1.5 s
└── Serialization / network / buffer: 0.8 s
~~~

The numbers above illustrate **time budget** allocation, not a standard SLA. If there are retries or multiple sequential operations, include extra budget; if tasks run in parallel, budget along the critical path. Timeout choices must fit total response time.

## 3. Configuring Timeouts via Spring Boot

With Spring Boot, the common synchronous dependency is:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
~~~

Example `src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: inventory-service

  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
    env:
      timeouts:
        connect: 10s
        kv: 2s
        query: 8s

  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET:inventory}"
~~~

Three properties to remember:

| Property | Function | Example Value |
| --- | --- | --- |
| `spring.couchbase.env.timeouts.connect` | SDK connect/connection setup budget | `10s` |
| `spring.couchbase.env.timeouts.kv` | Default budget for standard KV operations | `2s` |
| `spring.couchbase.env.timeouts.query` | Default budget for Query/SQL++ requests | `8s` |

`spring.couchbase.connection-string` and `spring.couchbase.username/password` specify the cluster and access identity; `spring.data.couchbase.bucket-name` selects the default bucket for Spring Data. They are not the same category as timeouts.

**About values:** `10s`, `2s`, and `8s` are only lesson examples. Do not copy them into production without measuring real load latency, business expectations, and limits from gateways or downstream dependencies.

### 3.1. Time Units and Configuration Sources

Spring Boot supports explicit units such as `500ms`, `2s`, and `1m` for `Duration` properties. Write explicit units instead of bare numbers whose units are ambiguous.

Externalizing timeouts to environment variables:

~~~yaml
spring:
  couchbase:
    env:
      timeouts:
        connect: "${COUCHBASE_CONNECT_TIMEOUT:10s}"
        kv: "${COUCHBASE_KV_TIMEOUT:2s}"
        query: "${COUCHBASE_QUERY_TIMEOUT:8s}"
~~~

`COUCHBASE_CONNECT_TIMEOUT`, `COUCHBASE_KV_TIMEOUT`, and `COUCHBASE_QUERY_TIMEOUT` are **variable names chosen by the example application**, referenced via placeholders. Check the active profile and property source precedence if runtime uses values different from YAML.

Never log the entire environment to debug timeouts: environment variables may contain passwords and secrets.

### 3.2. Timeout for Durable KV

A mutation with durability requirements typically waits for stronger confirmation conditions than a standard KV operation. The Couchbase SDK has the `kvDurableTimeout` concept for this group. Some Spring Boot versions support a corresponding property under `spring.couchbase.env.timeouts`; verify the exact property name in your version's metadata.

**Do not assume** KV reads and durable writes should share the same time budget, and do not guess YAML property names without checking the running API.

## 4. Connect Timeout: Bootstrap and Cluster Reachability

The connection string can list one or more seed nodes:

~~~text
# Local, without TLS
couchbase://127.0.0.1

# Two internal seed nodes
couchbase://cb-node-a.internal,cb-node-b.internal

# TLS
couchbases://cb.example.internal
~~~

The SDK contacts a seed node, retrieves the topology, and uses the appropriate node/service addresses for subsequent operations. One seed node may be reachable while the addresses advertised by the cluster are unreachable from the application's Kubernetes, Docker, or private/public network environment.

Common causes:

1. DNS does not resolve or the endpoint is wrong.
2. Network policy, firewall, routing, or service ports are blocked.
3. The cluster advertises private addresses unreachable from the application container.
4. TLS handshake or certificate/hostname verification fails.
5. The cluster is overloaded or not yet ready when the application starts.

**Increasing `connect: 30s` will not fix DNS, firewalls, or trust chains.** In production, never disable certificate verification to bypass TLS errors.

### 4.1. Creating a Client Does Not Prove Read/Write Readiness

SDK example:

~~~java
import java.time.Duration;
import com.couchbase.client.java.Bucket;

Bucket bucket = cluster.bucket("inventory");
bucket.waitUntilReady(Duration.ofSeconds(10));
~~~

`waitUntilReady` checks bucket readiness according to SDK conditions; it does not replace checking permissions on `catalog.products` and does not verify the Query service/indexes. An application can build the Spring context cleanly yet only throw errors on the first I/O call.

Testing KV access by document ID helps separate Data service errors from SQL++ errors:

~~~java
boolean present = bucket.scope("catalog")
        .collection("products")
        .exists("probe::missing")
        .exists();

// false is a valid result when the key does not exist.
~~~

This test does not write data; it succeeds only when the keyspace exists and the user has KV permissions.

## 5. KV Timeout: Operations by Document ID

The Couchbase KV API operates directly on document keys. When a Spring Data repository reads via `findById`, the access path is usually KV; when querying via `findBySku`, the path is usually SQL++.

| KV Operation | Purpose | Note |
| --- | --- | --- |
| `get(id)` | Retrieve document by ID | No secondary index needed |
| `exists(id)` | Check if ID exists | Useful for smoke tests |
| `insert(id, content)` | Create a new document | Fails if ID already exists |
| `upsert(id, content)` | Create or replace entire content | Mind overwrite semantics |
| `replace(id, content)` | Update an existing document | Can be combined with CAS |
| `remove(id)` | Delete by ID | Write/delete timeouts may require reconciliation |

With configuration:

~~~yaml
spring:
  couchbase:
    env:
      timeouts:
        kv: 2s
~~~

The SDK has a default budget for standard KV within the version's supported scope. If a specific business flow needs a custom limit, the Couchbase Java SDK lets you set a timeout on *operation options*:

~~~java
import java.time.Duration;
import com.couchbase.client.java.kv.GetOptions;
import com.couchbase.client.java.kv.GetResult;

// products is the selected com.couchbase.client.java.Collection.
GetResult result = products.get(
        "product::SKU-001",
        GetOptions.getOptions().timeout(Duration.ofMillis(800))
);
~~~

This example only changes the limit of **one `get` call**. It does not change the cluster-wide default `kv` timeout, nor does it automatically alter the limits of every Spring Data repository method.

### 5.1. Why Can KV Time Out Even Without Running SQL++?

Reasons worth investigating include a slow Data service or node, queued requests, unstable networking, topology transitions, excessive concurrency, or a timeout set too low for the latency distribution. Creating a secondary index is not required for `get(id)` to work.

If raising the timeout still yields high error rates, inspect cluster load, queues, retries occurring underneath, and network conditions. A larger budget lets requests wait longer, but does not increase Data service capacity.

### 5.2. Durable Mutations Need Their Own Budget

Example upsert requiring durability:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.DurabilityLevel;
import com.couchbase.client.java.kv.UpsertOptions;

products.upsert(
        "product::SKU-001",
        JsonObject.create().put("sku", "SKU-001"),
        UpsertOptions.upsertOptions()
                .durability(DurabilityLevel.MAJORITY)
                .timeout(Duration.ofSeconds(5))
);
~~~

`DurabilityLevel.MAJORITY` requires stricter confirmation semantics than an operation without durability. The 5-second threshold only illustrates setting a timeout on a single mutation. Actual execution depends on cluster state and durability constraints; never assume durable writes are as fast as KV reads.

## 6. Query Timeout: SQL++ Queries and Indexes

In Spring Data Couchbase, attribute-based queries normally run through the Query service. Example:

~~~sql
SELECT p.sku, p.name
FROM `inventory`.`catalog`.`products` AS p
WHERE p.sku = "SKU-001";
~~~

This operation is unlike `products.get("product::SKU-001")`. SQL++ requires Query service permissions and a suitable index on the exact keyspace. Illustrative index:

~~~sql
CREATE INDEX ix_products_sku
ON `inventory`.`catalog`.`products`(`sku`);
~~~

Indexes should be created and maintained via migration/infrastructure workflows with an appropriately privileged account, not created automatically by the business account on every startup.

### 6.1. Setting SQL++ Timeout via Boot

~~~yaml
spring:
  couchbase:
    env:
      timeouts:
        query: 8s
~~~

Query timeout is the budget of a **SQL++ request**, not a TCP connection limit. Queries can be slow due to unsuitable indexes, scanning too many documents, large sorts/joins, strong consistency, an overloaded Query service, or networking.

When encountering query timeouts, inspect the execution plan, server resources, and index selectivity before relaxing `query`.

### 6.2. Overriding Timeout for One SQL++ Query via SDK

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;

String sql = """
    SELECT p.sku, p.name
    FROM `inventory`.`catalog`.`products` AS p
    WHERE p.sku = $sku
    LIMIT 20
    """;

QueryResult result = cluster.query(
        sql,
        QueryOptions.queryOptions()
                .parameters(JsonObject.create().put("sku", "SKU-001"))
                .timeout(Duration.ofSeconds(3))
);
~~~

`$sku` is a SQL++ named parameter, separating input data from query syntax. `QueryOptions.timeout` limits that specific request per the SDK API.

When using `CouchbaseRepository` or `CouchbaseTemplate`, per-query options depend on the Spring Data API in the running version. Do not invent an annotation unsupported by Spring Data expecting it to adjust timeouts automatically.

### 6.3. Inspecting Indexes and Query Plans

~~~sql
EXPLAIN
SELECT p.sku, p.name
FROM `inventory`.`catalog`.`products` AS p
WHERE p.sku = "SKU-001"
LIMIT 20;
~~~

Check:

- Does the query target the right bucket/scope/collection and a suitable index?
- Does the query use the expected index or scan too many documents?
- Are there unnecessary joins, sorts, groupings, or oversized payloads returned?
- Does the Query service have sufficient resources or is it overloaded?
- Does scan consistency require waiting for index updates?
- After optimization, do p95/p99 latencies meet the SLA?

**A successful `findById` does not prove SQL++ will succeed.** The two paths may rely on different services, permissions, and indexes.

## 7. Timeouts and Read-After-Write Consistency

A successful KV mutation and a SQL++ query immediately seeing the new data **are not governed by the exact same guarantee**. The Query service and indexes have their own update pipelines. A scan consistency level demanding fresher data visibility can incur extra waiting time.

| Scenario | Primary Infrastructure | Budget Implication |
| --- | --- | --- |
| `get(id)` given a known document key | KV / Data service | No SQL++ index needed |
| `SELECT ... WHERE sku = ...` | Query + Index services | Needs an index and Query budget |
| SQL++ requiring stronger consistency | Query and index catch-up time | May consume additional Query budget |

If a query misses a newly written document or times out waiting on an index, do not try fixing it with `connect: 30s`. Verify read-your-own-write requirements, select scan consistency per business needs, and measure real latency. Transactional workflows have their own deadlines and requirements and cannot be designed solely around three basic properties.

## 8. Configuring Timeouts via SDK `ClusterEnvironment`

When not using Boot auto-configuration, you can construct the SDK environment directly:

~~~java
import java.time.Duration;
import com.couchbase.client.java.env.ClusterEnvironment;
import com.couchbase.client.java.env.TimeoutConfig;

ClusterEnvironment environment = ClusterEnvironment.builder()
        .timeoutConfig(
                TimeoutConfig
                        .connectTimeout(Duration.ofSeconds(10))
                        .kvTimeout(Duration.ofSeconds(2))
                        .queryTimeout(Duration.ofSeconds(8))
                        .kvDurableTimeout(Duration.ofSeconds(5))
        )
        .build();
~~~

Create the SDK client using this environment:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;

Cluster cluster = Cluster.connect(
        connectionString,
        ClusterOptions.clusterOptions(username, password)
                .environment(environment)
);
~~~

If you **create** the environment and cluster yourself in a standalone SDK program, disconnect the cluster first and then shut down the environment once no operations remain:

~~~java
try {
    // Use the SDK client.
} finally {
    try {
        cluster.disconnect();
    } finally {
        environment.shutdown();
    }
}
~~~

The closing block above assumes both objects initialized cleanly; real programs must also handle errors during client creation. With Spring Boot, prefer `spring.couchbase.env.timeouts.*` and container-managed beans. Do not spin up a new `ClusterEnvironment` or `Cluster` just to change a timeout, as repositories may end up using a different client and introduce lifecycle/bean issues.

**Durable KV:** `kvDurableTimeout` in the SDK is a separate boundary for durability requests. For Spring Boot YAML, verify the exact property group and name supported by your version instead of guessing property names from Java method names.

## 9. A Timed-Out Mutation May Already Have Been Applied

This is the most critical point when combining timeouts with data consistency. For `upsert`, `replace`, or `remove`, a request can reach Couchbase Server while the response is delayed or lost. The SDK cannot be certain whether the server applied the operation.

Two error types worth knowing:

- `UnambiguousTimeoutException`: the SDK can determine the timeout state unambiguously regarding execution likelihood per the error contract.
- `AmbiguousTimeoutException`: the SDK **cannot confirm with certainty** whether the mutation was applied or not.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant SDK as SDK
    participant DB as Couchbase Server
    App->>SDK: upsert(order::123)
    SDK->>DB: mutation
    DB->>DB: Data may already be written
    Note over DB,SDK: Response delayed or lost
    SDK-->>App: AmbiguousTimeoutException
    Note over App,DB: Must not conclude the mutation definitely failed
~~~

Therefore:

1. **Reads** can generally be retried within bounds if the operation and context permit.
2. **Writes** must consider business idempotency. Upserting the same key/content differs fundamentally from decrementing inventory, deducting funds, or creating a new order with a fresh ID.
3. When a write outcome is ambiguous, reconcile state via the document key/idempotency key before deciding to retry.
4. **CAS** or Spring Data `@Version` protects concurrent updates, but does not make every mutation safe for blind retries.
5. A timeout is not a rollback mechanism for a mutation already processed.

TTL controls document expiration; transactions have their own timeouts, commit/rollback semantics, and requirements. Do not use KV timeout to stand in for all of these timing concepts.

## 10. Timeouts, Retries, and Overall Deadlines Must Align

An HTTP request involves multiple limits:

~~~text
HTTP calling client
└── Gateway / API deadline
    └── Service logic
        ├── KV call (SDK KV timeout)
        ├── SQL++ call (SDK Query timeout)
        └── Retry / business processing
~~~

If the SDK timeout exceeds the HTTP deadline, the client may give up while the database operation is still running. If the timeout is too short, normal requests may fail under minor load spikes.

| Layer | Illustrative Value | How to Reason |
| --- | --- | --- |
| API deadline | 3 s | Must cover all work and returning the response |
| KV read timeout | 800 ms | Based on p95/p99 and business budget |
| Query timeout | 1.5 s | After a proper index/plan is in place |
| Retry | Bounded | Counted inside the total budget; check idempotency |
| Connect timeout | 10 s | Primarily tied to client startup/lifecycle |

These thresholds only illustrate allocation thinking. When setting real time budgets, include queuing, network, serialization, retry attempts, sequential calls, and SLA requirements.

**Do not open a `Cluster.connect(...)` per request to "refresh" timeout budgets.** SDK clients and Spring Data factories are designed for sharing. If per-call limits are needed, use operation options or service-level boundaries.

## 11. Reactive: SDK Timeout vs. Reactor Timeout

Spring Data Couchbase supports `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`, while the SDK offers reactive APIs. There are two layers of timeouts:

- **SDK timeout**: for the specific Couchbase operation.
- **Reactor `timeout(...)`**: for the application-layer reactive pipeline, which may span multiple steps.

Example:

~~~java
import java.time.Duration;
import com.couchbase.client.java.kv.GetOptions;
import com.couchbase.client.java.kv.GetResult;
import reactor.core.publisher.Mono;

Mono<GetResult> lookup = products.reactive()
        .get(
                "product::SKU-001",
                GetOptions.getOptions().timeout(Duration.ofMillis(900))
        )
        .timeout(Duration.ofSeconds(1));
~~~

Here the SDK get has a 900 ms budget, and the Reactor pipeline has a 1-second limit. Whichever expires first shapes the observed error. `timeout` or cancelling a subscription **does not guarantee a mutation was not executed by the server**.

In WebFlux, avoid calling `block()` on event-loop threads. When adding `retryWhen`, remember the total budget and distinguish idempotent reads from mutations with ambiguous outcomes. Reactive does not create indexes or optimize SQL++ automatically.

## 12. Diagnosing Timeouts Along the Execution Path

~~~mermaid
flowchart TD
    A["Timeout in application"] --> B{"Which operation group?"}
    B -- "Connect" --> C["DNS, network, TLS, topology<br/>connect budget"]
    B -- "KV" --> D["Data service, queue, node,<br/>KV / durable KV budget"]
    B -- "SQL++" --> E["Query service, index,<br/>plan, consistency, query budget"]
    C --> F["Inspect error context and metrics"]
    D --> F
    E --> F
    F --> G{"Ambiguous mutation outcome?"}
    G -- "Yes" --> H["Reconcile state, idempotency,<br/>CAS; avoid blind retries"]
    G -- "No" --> I["Fix root cause,<br/>re-measure budget"]
~~~

| Symptom | What to Check | What Not to Do First |
| --- | --- | --- |
| Timeout during bootstrap | Connection string, DNS, TLS, firewall, topology | Create a new index |
| `get(id)` times out | Data service, queues, network, `kv` | Increase `query` |
| Durable upsert times out | Durability level, cluster state, write budget | Assume it definitely did not write |
| `findById` works, `findBySku` times out | Query service, index on right keyspace, plan, consistency | Increase `connect` |
| Slow under heavy load | Concurrency, p95/p99, node metrics, retries | Raise all timeouts across the board |
| HTTP deadline expires before SDK | Total time budget, cancellation/retry flow | Open a new client per request |
| Mutation timed out yet data changed | Ambiguous timeout, document state | Retry without checking |

### 12.1. Data to Monitor

Record the operation category, actual duration, configured limit, retry count, request/error context, bucket/scope/collection (without secrets), error rate, and P50/P95/P99 latencies per operation type. For queries, also capture the execution plan and index state during investigation.

Never log username/password, sensitive query parameters, or full user document contents. Especially avoid dumping all environment variables.

### 12.2. Hypothesize, Then Re-Measure

If `findBySku` times out:

1. Verify `findById` works on the right bucket/collection.
2. Check the Query service, RBAC, and indexes.
3. Analyze `EXPLAIN` and index selectivity.
4. Measure latency under low load and realistic load.
5. Only adjust `query` if the budget does not fit an already optimized query.

If `get(id)` times out, do not fix it with a primary index: KV lookup by ID does not require a SQL++ secondary index.

## 13. Deployment Scenario: Three APIs Sharing One Client

Suppose an inventory service exposes:

| Endpoint | Behavior | Most Relevant Timeout |
| --- | --- | --- |
| `GET /products/{id}` | KV read by ID | KV timeout |
| `GET /products?sku=...` | SQL++ by attribute | Query timeout |
| `PUT /products/{id}` | Mutation, possibly durability/CAS | KV or durable KV budget; write outcome |

An initial configuration:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
    env:
      timeouts:
        connect: "${COUCHBASE_CONNECT_TIMEOUT:10s}"
        kv: "${COUCHBASE_KV_TIMEOUT:2s}"
        query: "${COUCHBASE_QUERY_TIMEOUT:8s}"
  data:
    couchbase:
      bucket-name: inventory
~~~

Suppose under load `GET /products/{id}` stays stable while the SKU search query frequently exceeds 8 seconds: inspect index `ix_products_sku`, the query plan, and Query service resources. There is no direct reason to raise connect or KV timeouts.

If `PUT` encounters `AmbiguousTimeoutException`, avoid concluding the data was not written. Use stable document keys, reconcile outcomes, and design idempotency and CAS where appropriate.

## 14. Practice Exercise

An order application uses bucket `orders`, scope `sales`, and collection `order_documents`, with an API target of under 4 seconds. Under load testing:

- `findById` typically finishes in under 100 ms.
- A SQL++ query by `customerId` occasionally takes 9 seconds.
- A durable mutation returns a timeout, yet reading afterward shows the document changed.
- New container instances occasionally fail to bootstrap the cluster.

Carry out the following:

1. Classify the four symptoms into connect, KV, durable KV, or SQL++.
2. Write YAML configuration containing `connect`, `kv`, and `query` with explicit time units.
3. Check DNS, networking, TLS, and topology for new containers before raising the connect budget.
4. Check the index on keyspace `orders.sales.order_documents` and the query plan before raising the query budget.
5. Explain why you must reconcile the mutation and build idempotency/CAS instead of retrying immediately.
6. Compare the 4-second deadline against internal operation budgets; if the query cannot meet the SLA, consider optimization or an alternative processing design.

Illustrative index:

~~~sql
CREATE INDEX ix_order_customer
ON `orders`.`sales`.`order_documents`(`customerId`);
~~~

**Guided answer:** bootstrap issues belong to the connect layer; `findById` belongs to KV; querying by `customerId` belongs to Query; durable mutations carry ambiguous-outcome risk. Indexes and query plans relate to SQL++, while the HTTP deadline must cover total operation and processing time. Timeouts should only be tuned after finding and measuring the root cause.

## 15. Summary

**Connect timeout** bounds the SDK connection stage, **KV timeout** applies to operations by document ID, and **query timeout** applies to SQL++ via the Query service. With Spring Boot, these settings typically reside under `spring.couchbase.env.timeouts.*`; `spring.data.couchbase.bucket-name` still only sets the default bucket.

An effective operational timeout strategy combines a shared client, appropriate SQL++ indexes, read-after-write consistency awareness, end-to-end deadlines, metrics, bounded retries, and safe handling of ambiguous mutation outcomes. Understanding these boundaries lets you design repositories, `CouchbaseTemplate`, TTL, CAS, transactions, and reactive APIs effectively without trading data correctness for a larger timeout.
