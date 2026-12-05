# Customizing the SDK Environment for Application Needs

## 1. Why Customize the Couchbase SDK Environment?

A **Spring Data Couchbase** application can run well with Spring Boot defaults, yet real environments are not always identical. Services running in Kubernetes may need different network handling than a local machine; TLS-enabled clusters require trusted certificate chains; services with strict SLAs need tighter timeout limits; high-throughput transactional systems need per-operation latency visibility.

In the **SPRING_DATA_COUCHBASE** module, the connection infrastructure serves document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, and SQL++ queries. To operate reliably with buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs, you sometimes need to tune the **SDK environment** rather than just changing repositories or entities.

The central object here is `com.couchbase.client.java.env.ClusterEnvironment` from the Couchbase Java SDK.

**Learning objectives:**

- Distinguish settings belonging to the **SDK environment** from **cluster**, **bucket**, and **mapping** settings.
- Choose among default Spring Boot properties, a customizer bean, and manual SDK initialization.
- Tune timeouts, TLS/trust, network connections, I/O parameters, and observability without creating duplicate clients.
- Organize local/staging/production profiles so insecure development settings never reach production.
- Verify configuration through KV/SQL++ operations and operational metrics rather than checking application startup alone.
- Understand impacts on synchronous and reactive APIs, consistency, and resource lifecycles.

The examples follow the common conventions of **Spring Boot 3.x** and compatible Spring Data Couchbase and Couchbase Java SDK 3.x. Advanced API/property names can vary across versions; consult the documentation, configuration metadata, and dependency management of your actual version.

## 2. Placing `ClusterEnvironment` Correctly in the Architecture

Different layers handle different responsibilities:

~~~mermaid
flowchart TD
    A["Spring Boot configuration<br/>application.yml / secrets / profiles"] --> B["ClusterEnvironment<br/>Timeouts, TLS, I/O, logging/tracing"]
    A --> C["Cluster<br/>Connection string + credentials"]
    B --> C
    C --> D["Bucket: inventory"]
    D --> E["Scope: catalog"]
    E --> F["Collection: products"]
    C --> G["CouchbaseClientFactory<br/>Spring Data"]
    D --> G
    G --> H["Converter / Mapping"]
    H --> I["Repository / CouchbaseTemplate"]
    I --> F
~~~

| Component | Primary Decision | Example |
| --- | --- | --- |
| `ClusterEnvironment` | SDK operational policies and resources | Timeouts, transport security, I/O configuration, slow-request logging |
| `Cluster` | Which cluster and how to authenticate | `couchbases://cb.example.internal`, application user |
| `Bucket` / `Scope` / `Collection` | Which data resources are accessed | `inventory.catalog.products` |
| `CouchbaseClientFactory` | Bridge between SDK and Spring Data layer | Supplies cluster/bucket to templates and repositories |
| Entity mapping | Which document a Java object maps to | `@Document`, `@Id`, `@Scope`, `@Collection` |

**Example:** a Query service error due to a missing index is not solved by changing `ClusterEnvironment`. Accessing the wrong collection is also not caused by the environment; check the bucket and entity mapping. The environment is only meant to address **client-side policy and SDK resource** needs.

### 2.1. Do Not Equate the Environment with a TCP Connection

`ClusterEnvironment` is neither a standalone socket nor a connection string. It describes configuration and owns/participates in managing background resources used by the SDK. `Cluster` is the client representing the cluster; from it you obtain bucket/scope/collection handles.

Therefore, "customizing the environment" does not mean creating a new `Cluster.connect(...)` on every request. A long-lived SDK environment and cluster suit applications handling concurrent operations.

## 3. When to Keep Defaults vs. When to Customize?

Not every project needs a new `@Configuration` class. Start by asking: **which requirement actually differs from defaults?**

| Need | Preferred Approach | Why |
| --- | --- | --- |
| Only address, username/password, and bucket | Spring Boot properties | Simple, minimal manual beans |
| Tuning Boot-supported connect/KV/Query timeouts | `spring.couchbase.env.timeouts.*` | Easy to separate by environment |
| SDK builder customizations beyond Boot-supported properties | `ClusterEnvironmentBuilderCustomizer` if supported by your version | Keeps bean lifecycle managed by Spring Boot |
| Writing a pure SDK application without Spring Data | Create `ClusterEnvironment` and `Cluster` directly | Direct control over SDK and shutdown |
| Systems with multiple clusters or differing TLS policies | Intentionally design multiple clients/factories | Avoids mixing credentials, topology, and resource policies |
| Need to change an entity's collection | Mapping/`@Collection` | Not an environment customization need |
| Slow SQL++ queries due to missing index | Index and query design | Increasing timeouts does not solve the root cause |

**Practical rule:** configure at the **highest layer that accurately meets the requirement**, descending to the SDK only with a clear reason. Adjusting the same parameter at multiple layers makes it hard to determine which value actually takes effect.

## 4. Starting Point: Spring Boot Auto-Configuration

For synchronous applications, the dependency is usually:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase")
}
~~~

A baseline `application.yml`:

~~~yaml
spring:
  application:
    name: inventory-service
  couchbase:
    connection-string: "${CB_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${CB_BUCKET:inventory}"
~~~

The two property groups do not replace each other:

- `spring.couchbase.*` configures **the SDK connection to the cluster**, including the SDK environment.
- `spring.data.couchbase.*` configures **the Spring Data layer**, notably the default bucket.

`spring.couchbase.connection-string` specifies the cluster seed nodes. The bucket is not taken from a path segment in the connection string. An entity's scope/collection can be specified via annotations or corresponding mapping configuration.

An entity example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class ProductDocument {
    @Id
    private String id;
    private String sku;
    private String name;

    protected ProductDocument() { }

    public ProductDocument(String id, String sku, String name) {
        this.id = id;
        this.sku = sku;
        this.name = name;
    }

    public String getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
~~~

The environment does not provision buckets/scopes/collections on Couchbase Server; they must already exist, and the user must hold appropriate RBAC permissions.

## 5. Option 1: Customizing via Spring Boot-Supported Properties

When you only need to tune timeouts, you do not necessarily have to construct `ClusterEnvironment` yourself. Example:

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
    env:
      timeouts:
        connect: 10s
        kv: 2s
        query: 8s

  data:
    couchbase:
      bucket-name: inventory
~~~

The `spring.couchbase.env.timeouts.*` group passes the corresponding limits into the SDK configuration using your Boot version's binding mechanism.

| Property | Effect | Cannot Fix |
| --- | --- | --- |
| `connect` | Connection setup/bootstrap budget | Wrong DNS, blocked firewall, untrusted certificates |
| `kv` | KV operation budget by document ID | Missing SQL++ index |
| `query` | Query/SQL++ request budget | Missing bucket, denied KV permissions |

The values `10s`, `2s`, and `8s` are illustrative only; they are not production default recommendations. Choose thresholds based on latency distributions, SLAs, and actual retry budgets.

### 5.1. Why Distinguish KV and Query Timeouts?

Operations like `repository.findById(id)` typically use the Key-Value API; attribute-based methods like `findBySku(sku)` typically use SQL++ and require the Query service/indexes.

An application can read by ID successfully while failing to search by SKU because of a missing secondary index. Increasing `query` alone leaves the underlying problem intact.

### 5.2. Externalizing Thresholds to the Deployment Environment

~~~yaml
spring:
  couchbase:
    env:
      timeouts:
        connect: "${CB_CONNECT_TIMEOUT:10s}"
        kv: "${CB_KV_TIMEOUT:2s}"
        query: "${CB_QUERY_TIMEOUT:8s}"
~~~

`CB_*` are environment variable names **chosen as conventions in this example**, injected by Spring via placeholders. Placing values in profiles/environment variables lets you change policies without editing Java code. Never keep insecure local fallbacks when deploying to production.

Beyond timeouts, some Boot versions add other SDK property groups; **never infer YAML names from Java SDK setter names**. Check the configuration metadata of your exact starter version to know which properties are supported and which must be customized in Java.

## 6. Option 2: Customizing the Builder in Spring Boot

When an SDK setting is not directly exposed by Boot YAML properties, Spring Boot provides a builder extension point in supported versions: `ClusterEnvironmentBuilderCustomizer`.

Illustrative example using timeouts:

~~~java
package com.example.inventory.config;

import java.time.Duration;
import com.couchbase.client.java.env.TimeoutConfig;
import org.springframework.boot.autoconfigure.couchbase.ClusterEnvironmentBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CouchbaseSdkCustomization {

    @Bean
    ClusterEnvironmentBuilderCustomizer customSdkEnvironment() {
        return builder -> builder.timeoutConfig(
                TimeoutConfig
                        .kvTimeout(Duration.ofSeconds(2))
                        .queryTimeout(Duration.ofSeconds(8))
        );
    }
}
~~~

This class **does not** call `ClusterEnvironment.builder().build()` and **does not** invoke `Cluster.connect()` manually. It supplies a customizer so auto-configuration applies it to Spring Boot's SDK environment builder.

**Key cautions:**

1. If thresholds are already supported by YAML, YAML alone is usually sufficient; the customizer above illustrates the extension mechanism.
2. If using a customizer alongside `spring.couchbase.env.timeouts.*`, verify application order and effective values in **your exact Boot version**. Do not rely on "accidental" bean ordering.
3. Calling `timeoutConfig(...)` on the builder can affect previously set timeout settings; inspect how the builder composes configurations.
4. If you declare `ClusterEnvironment`/`Cluster` beans entirely manually, Boot's customizers may not apply as they do under auto-configuration. Verify which beans Spring Data actually uses.
5. Keep customizers few and purposeful; one customizer per parameter is rarely easier to manage than a unified configuration.

Deeper customization APIs — TLS/trust, I/O, telemetry — must use the exact builder methods of the matching Couchbase Java SDK version. Verify changes via logs, health checks, metrics, and real tests rather than just compilation.

## 7. Option 3: Creating `ClusterEnvironment` Directly with the Couchbase Java SDK

For a standalone SDK program, or an architecture genuinely managing connections itself, you can build the environment directly:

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
        )
        .build();
~~~

Then use the environment to create a cluster:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;

Cluster cluster = Cluster.connect(
        connectionString,
        ClusterOptions.clusterOptions(username, password)
                .environment(environment)
);
~~~

`connectionString`, `username`, and `password` come from external configuration/secrets outside source code. The environment is shared across requests; do not instantiate a new one per query call.

### 7.1. Lifecycle of Self-Managed Resources

Because the application creates the environment itself, it must release resources when done:

~~~java
try {
    // Run KV/Query operations through the created cluster.
} finally {
    try {
        cluster.disconnect();
    } finally {
        environment.shutdown();
    }
}
~~~

The example above assumes the cluster was created cleanly before `try`. Production code must also handle errors occurring **while creating the cluster**, preventing environment leaks when bootstrap fails.

A complete conditional cleanup pattern:

~~~java
Cluster cluster = null;
try {
    cluster = Cluster.connect(
            connectionString,
            ClusterOptions.clusterOptions(username, password)
                    .environment(environment)
    );

    // Operate on cluster, bucket, collection...
} finally {
    try {
        if (cluster != null) {
            cluster.disconnect();
        }
    } finally {
        environment.shutdown();
    }
}
~~~

If the SDK environment is created and managed by **Spring**, let the container run its destroy hook. Never call `disconnect()`/`shutdown()` from a business service while other repositories still share the resources.

## 8. Secure Connections: TLS, Trust, and Identity

Production applications typically require TLS:

~~~text
# Local without TLS, when permitted by the environment
couchbase://127.0.0.1

# Endpoint with TLS
couchbases://cb.example.internal
~~~

When using TLS, attend to:

- **Address and hostname:** the hostname in the connection string must match the server's certificate.
- **Trusted CA chain:** the runtime/SDK must trust the server certificate through a supported trust mechanism.
- **Network policy:** Couchbase TLS service ports can differ from non-TLS ports.
- **User authentication:** TLS encrypts and verifies the transport channel; username/password or equivalent auth must still be valid.
- **Secrets:** never commit private keys, passwords, or sensitive trust material to the repository.

Depending on the SDK version, the environment can accept security/trust configuration via its builder or runtime-supported certificate mechanisms. Only use official trust APIs for **your exact version** and deployment policy. Never disable certificate verification in production to bypass a TLS handshake failure.

### 8.1. Errors That Look Like Timeouts Without Being Threshold Issues

A failing TLS connection may report as a handshake/certificate error; an unreachable address may surface as a connect timeout. Inspect the **exception type** and attached error context before raising thresholds. If the trust chain is wrong, waiting longer will not make the certificate valid.

### 8.2. Authorization Cannot Be "Fixed" by Environment Tuning

RBAC lives on Couchbase Server and the application identity. A user may connect to the cluster yet lack read access to `inventory.catalog.products`. Different timeout, I/O, or TLS settings never grant additional permissions to a user.

Apply the least-privilege principle per bucket/scope/collection and business workflow. For SQL++ queries, also check Query service permissions and appropriate indexes.

## 9. Network Topology, Seed Nodes, and Advertised Addresses

A cluster can run on an internal network, inside Kubernetes, or as a managed service. The Couchbase SDK uses initial seed nodes and topology information to locate remaining nodes and services.

~~~mermaid
sequenceDiagram
    participant App as Java SDK Client
    participant Seed as Seed Node
    participant Topo as Cluster Topology
    participant Data as Data/Query Node
    App->>Seed: Bootstrap via connection string
    Seed-->>App: Cluster and node info
    App->>Topo: Update routing
    App->>Data: KV or Query to target node
    Data-->>App: Response
~~~

Common failure modes:

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Reaches seed node, KV times out | Topology nodes advertise unreachable addresses | Advertised addresses, routing, firewall |
| Works locally, fails in container | DNS/NAT/bridge networking differs | Test from inside the actual runtime container |
| TLS enabled, Query service unreachable | TLS/service ports not opened properly | Connectivity to all nodes/services |
| Some requests succeed, others fail | Partial cluster/network unreachability | Node mapping and telemetry |
| Changed endpoint yet still hits old cluster | Client remains alive with old config | Rollout strategy/bean refresh |

Do not assume a developer machine's DNS matches DNS inside production pods or containers. When networks involve NAT, alternate addresses, or DNS SRV records, use the SDK/cluster options recommended by that environment's networking guide. **Do not toggle networking flags just because they exist in the SDK.** Every option should have a clear hypothesis and verification method.

## 10. Tuning Timeouts by *Workload*, Not Guesswork

Setting timeouts is the most visible part of the SDK environment, yet it must align with the operation category:

| Workload | Primary Path | Points to Consider |
| --- | --- | --- |
| Reading product details by ID | KV Get | Data service, network, KV timeout |
| Durable inventory write | KV mutation | Durability level, durable KV budget, mutation outcome |
| Searching products by SKU | SQL++ Query | Query/Index services, query plan, query timeout |
| Read-after-write via SQL++ | Query/Index | Scan consistency and index catch-up time |
| Many concurrent queries | SDK + server | Queues, concurrency level, memory, and throughput |

Timeouts should fit within the request's **overall deadline**:

~~~text
HTTP deadline: 3 s (example)
  ├── Validate: 0.2 s
  ├── KV read: 0.5 s
  ├── Query:   1.5 s
  └── Business/serialization/network: 0.8 s
~~~

This illustrates budget allocation, not a mandatory standard. If a request includes retries, account for the sum of attempts. If multiple operations run in parallel, the critical-path budget differs from the sum of sequential calls.

### 10.1. Overriding One Operation Instead of Changing the Whole Environment

The Java SDK supports per-operation options for many operations:

~~~java
import java.time.Duration;
import com.couchbase.client.java.kv.GetOptions;

var result = products.get(
        "product::SKU-001",
        GetOptions.getOptions().timeout(Duration.ofMillis(700))
);
~~~

For SQL++:

~~~java
import java.time.Duration;
import com.couchbase.client.java.query.QueryOptions;

var rows = cluster.query(
        "SELECT p.sku FROM `inventory`.`catalog`.`products` AS p LIMIT 10",
        QueryOptions.queryOptions().timeout(Duration.ofSeconds(3))
);
~~~

These examples bound **a single request** without altering global configuration for every repository and service. In Spring Data, per-operation hooks depend on the `CouchbaseTemplate`/repository API of the running version.

### 10.2. Do Not Increase Timeouts to Mask Missing Indexes

A query filtering by `sku` may need an index:

~~~sql
CREATE INDEX ix_products_sku
ON `inventory`.`catalog`.`products`(`sku`);
~~~

If `repository.findById(...)` runs fine while `findBySku(...)` is slow, check the Query service, execution plan, and secondary index before modifying the environment. Indexes are never created merely by `ClusterEnvironment` or `CouchbaseClientFactory`.

## 11. I/O Options and Connection Resources

The SDK environment can also govern policies related to network I/O, connections, and internal resources via APIs supported in the respective version.

**Factors to evaluate before tuning:**

1. **Throughput and concurrency:** does concurrent operation volume exceed cluster capacity or application threads/event loops?
2. **Latency:** is the bottleneck in KV, Query, TLS, networking, or business code?
3. **Connection count and resources:** would raising settings exhaust file descriptors, memory, or server capacity?
4. **Network infrastructure:** do NAT, proxies, load balancers, keepalive, and intermediate timeouts affect long-lived connections?
5. **SDK version:** I/O option names, meanings, and defaults can evolve.

Do not set arbitrary thread counts, connection pool sizes, or endpoint counts without before/after measurements. The SDK already manages I/O and routing; often the bottleneck is an unindexed query or undersized server rather than client connection counts.

### 11.1. Never Create a `ClusterEnvironment` per Request

Anti-pattern example:

~~~java
// NOT RECOMMENDED: initializing an SDK client inside every HTTP request
public String loadProduct(String id) {
    var env = ClusterEnvironment.builder().build();
    var cluster = Cluster.connect(
            endpoint,
            ClusterOptions.clusterOptions(username, password)
                    .environment(env)
    );
    try {
        return cluster.bucket("inventory")
                .scope("catalog")
                .collection("products")
                .get(id)
                .contentAsObject()
                .getString("sku");
    } finally {
        try {
            cluster.disconnect();
        } finally {
            env.shutdown();
        }
    }
}
~~~

Even though resources are closed at the end of the call, this pattern continually pays bootstrap, allocation, and teardown overhead. Use the application-scoped SDK/client factory managed by Spring, inject it into services, and reuse it.

## 12. Telemetry: Environment Tuning Must Be Measurable

When changing environment settings, you need to know whether the change **improves** or **degrades** the system.

Useful signals:

- Separate P50/P95/P99 latencies for KV reads, KV mutations, and SQL++.
- Timeout rates broken down by `connect`, `kv`, and `query`; never collapse them into a single number.
- SDK/application retry counts and reasons.
- Load, CPU, memory, queues, and readiness of Data/Query/Index services.
- Slow requests, orphaned responses, and SDK-supported request tracing/observability signals.
- DNS health, topology refreshes, and connectivity transitions during deployments.
- Query latency grouped by keyspace and query pattern.

The Couchbase SDK includes logging/tracing/metrics facilities or integrations with observability systems depending on version. When tuning reporters, threshold tracers, or log settings via the builder, check exact API names and telemetry volume. Enabling verbose logging continuously in production can incur heavy I/O and risk exposing sensitive data.

### 12.1. A Verifiable Tuning Workflow

~~~mermaid
flowchart LR
    A["Define SLA and current errors"] --> B["Measure KV/Query baselines"]
    B --> C["Form a hypothesis"]
    C --> D["Adjust one config group"]
    D --> E["Test load + network faults"]
    E --> F{"Meets target?"}
    F -- "Yes" --> G["Observed rollout"]
    F -- "No" --> H["Rollback / analyze"]
    H --> C
~~~

Changing one configuration group at a time isolates impact. Do not simultaneously raise thread counts, timeouts, retries, and query limits and then claim one specific option solved the problem.

## 13. Reactive and Non-Blocking I/O

Spring Data Couchbase supports `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`; the Couchbase Java SDK also provides reactive APIs. They share the same environment, cluster, bucket, scope, and collection concepts.

Example reading data with the reactive SDK:

~~~java
import com.couchbase.client.java.kv.GetResult;
import reactor.core.publisher.Mono;

Mono<GetResult> result =
        products.reactive().get("product::SKU-001");
~~~

Points to remember:

- Reactive **does not** require creating a `ClusterEnvironment` per `Mono` or subscriber.
- SDK timeout budgets still govern the underlying operations; an application-layer Reactor `timeout` operator caps the pipeline additionally and does not replace SDK settings.
- Avoid calling `block()` on WebFlux event-loop threads; blocking reduces throughput even with a well-tuned SDK I/O setup.
- Retrying or resubscribing to a `Mono` containing a mutation must account for idempotency, as write outcomes can be ambiguous.
- Reactive does not create SQL++ indexes automatically, nor does it guarantee desired scan consistency on its own.

Increasing client-side concurrency does not give the cluster extra CPU or Query service capacity. Under load, monitor backpressure, pending requests, and resources on both the application and Couchbase sides.

## 14. Multiple Clusters, Multiple Environments: When to Separate?

One cluster can hold multiple buckets; the same SDK environment/cluster can serve multiple buckets when policies align. However, for two clusters on different networks, with different TLS trust roots, or with different permissions, consider a multi-client design.

| Scenario | Typical Sound Design |
| --- | --- |
| One cluster, one bucket, multiple collections | One default client/factory, mapping via `@Scope`/`@Collection` |
| One cluster, multiple buckets | Shared `Cluster` if appropriate; distinct factories/templates per bucket |
| Two clusters with different credentials/topology | Separate `Cluster` clients, explicit beans and lifecycles |
| Two cluster groups with different TLS/trust policies | May require separate `ClusterEnvironment` per policy |
| Multi-tenant workloads | Bounded client count, intentional secret management and permission isolation |

If you create two environments manually, track clearly which environment serves which cluster and who shuts each down. Do not add a second `ClusterEnvironment` bean hoping Spring Boot picks the right one automatically by bucket name.

Similarly, a collection name is not a cluster name; `@Collection("orders")` does not switch a repository to bucket `orders` or another cluster.

## 15. Verifying Configuration After Customization

Successfully building a `ClusterEnvironment` does not guarantee data is accessed correctly. Verify layer by layer.

### 15.1. Recommended Verification Path

1. **Properties and beans:** confirm active profile, effective config values, and a single source of truth for the environment and client factory.
2. **Connectivity:** verify DNS, TLS, and reachable nodes/ports in the real runtime.
3. **Authentication/RBAC:** authenticate with the actual application account, never using an admin account just to bypass errors.
4. **Keyspace:** bucket, scope, and collection exist and the user holds permissions.
5. **KV:** run a non-mutating read of a non-existent ID or `exists` on the target collection.
6. **SQL++:** check the Query service, index on the right keyspace, and query plan.
7. **Latency:** measure connect/KV/Query separately and watch error rates under target load.
8. **Shutdown/rollout:** confirm Spring-managed resources are not closed prematurely and secret rotation takes effect across deployments.

### 15.2. Safe Local KV Smoke Test

Assuming the application uses Spring Data Couchbase and has a default `CouchbaseClientFactory`:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;

@Configuration(proxyBeanMethods = false)
@Profile("local")
public class LocalCouchbaseSmokeTestConfig {

    @Bean
    ApplicationRunner checkKv(CouchbaseClientFactory factory) {
        return args -> {
            boolean found = factory.getBucket()
                    .scope("catalog")
                    .collection("products")
                    .exists("smoke::missing")
                    .exists();

            System.out.println("KV reachable; document exists: " + found);
        };
    }
}
~~~

`false` is still a valid result when the document does not exist while the operation succeeds. The smoke test only confirms the KV path to the selected keyspace; it does not prove SQL++ indexes exist or transactions work.

Use `@Profile("local")` to avoid forcing every production startup to execute a synchronous probe. In production, readiness checks should use bounded timeouts/rate limits and sensible probing policies.

## 16. Troubleshooting After Customization

| Symptom | Check First | Fix at the Right Layer |
| --- | --- | --- |
| Works locally, production fails to connect | Endpoint, TLS trust, DNS, node addresses, network policy | SDK connectivity/security |
| Spring creates beans, `findById` times out | Data service, bucket/collection, node routing, KV budget | Connectivity/KV; not just beans |
| `findById` stable, `findBySku` slow | Query service, index, execution plan, consistency | Query/index before raising query timeout |
| Changed YAML timeout, latency unchanged | Is a customizer/manual bean overriding it? | Effective configuration source |
| Customizer has no effect | Does auto-config create the environment, or did a custom bean replace it? | Lifecycle and wiring |
| More timeouts after raising concurrency | SDK queue, server load, pool resources | Measure bottleneck before scaling out |
| One request closing cluster breaks others | Service calls `disconnect()` on shared resource | Let owner/container manage shutdown |
| TLS handshake error | CA, hostname, endpoint, trust chain | Security/trust; never disable verification |
| Query shows stale results after write | Scan consistency and index catch-up | Query consistency, not connect timeout |
| Durable write timed out, data still updated | Mutation outcome can be ambiguous | Idempotency, CAS/`@Version`, reconciliation |

### 16.1. A Write Timeout Does Not Mean the Server Definitely Did Not Write

Especially for mutations, if the SDK returns `AmbiguousTimeoutException`, the application cannot conclude with certainty whether the operation was applied or not. Never blindly retry non-idempotent business operations such as incrementing stock, debiting balances, or creating a new order each time.

Use stable document IDs, idempotency keys, state reconciliation, CAS, or `@Version` as required by the business logic. That is a **data correctness** decision, not merely a property in `ClusterEnvironment`.

## 17. Practice Exercise: Configuring Two Environments

A retail service uses:

~~~text
Bucket: inventory
Scope: catalog
Collection: products
~~~

Local connects to `couchbase://127.0.0.1`; production uses a TLS cluster. Local usually has one node, whereas production has multiple nodes and dedicated Query services. The operations team observes:

- Production occasionally hits TLS handshake errors after an endpoint change.
- `findById` is stable, yet `findBySku` slows down at peak hours.
- The team proposes calling a fresh `Cluster.connect()` per request and setting every timeout to 60 seconds.
- Two places declare the same timeout: YAML and a Java customizer.

**Tasks:**

1. Identify what must be checked before altering the SDK environment: TLS/trust, DNS/topology, Query service, and secondary indexes.
2. Pick **one verifiable configuration source** per timeout; explain why YAML suffices when Boot already supports the properties.
3. Explain why creating a client per request is an anti-pattern and why `Cluster`/factory should be reused.
4. Establish a budget for the overall API instead of raising limits globally without measurement.
5. Propose independent KV smoke tests and SQL++ checks.
6. Specify what to do if a mutation timeout produces an ambiguous write outcome.

Illustrative index for `findBySku`:

~~~sql
CREATE INDEX ix_products_sku
ON `inventory`.`catalog`.`products`(`sku`);
~~~

**Guided solution:** TLS errors require checking certificates/hostnames/trust; slow queries require checking Query service/indexes/plans; clients must be long-lived; timeouts must align with SLAs and have one clear configuration source. For ambiguous mutations, reconcile state and apply idempotency/CAS. An SDK environment change is only proven successful with evidence from KV, Query, and metrics under load.

## 18. Summary

`ClusterEnvironment` is where you tune **Couchbase Java SDK policies and resources**, not where you declare entities, repositories, or business collections. With Spring Boot, prefer supported properties; when deeper customization is genuinely required, use the compatible version's `ClusterEnvironmentBuilderCustomizer` hook or a manual SDK configuration with clear ownership.

Effective customization pairs with TLS security, secret management, topology awareness, workload-driven timeouts, telemetry, shared client lifecycles, and verification of real KV/SQL++ paths. From that foundation, Spring Data Couchbase can implement document mapping, repositories, `CouchbaseTemplate`, indexes, TTL, CAS, transactions, and reactive APIs while meeting performance and consistency requirements.
