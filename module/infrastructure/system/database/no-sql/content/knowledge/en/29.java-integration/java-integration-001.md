# Choosing a Driver/SDK by Product, Protocol, and Supported Version

## 1. Opening Scenario: A Successful Connection Does Not Mean Application Compatibility

A Java team is building an order storage service. The development environment runs MongoDB, while production runs a managed service advertised as compatible with the **MongoDB wire protocol**. The team adds the MongoDB Java Driver dependency, runs a `ping` check that succeeds, and concludes the entire application is compatible.

After deployment, several operations expose problems:

- Connections and `find` work, but an aggregation stage or transaction is not supported by the target service.
- A newer driver uses a protocol feature that an older server does not understand.
- The URI specifies `mongodb+srv`, but the production network cannot resolve DNS SRV records.
- The application runs on JDK 17, yet another library pulls in an incompatible Netty/codec version and triggers a runtime error.
- The write path may be retried automatically, but the business operation generates a new ID on each attempt and creates duplicate data.

These incidents share the same root cause: **picking a library whose name matches is not enough to choose the right driver/SDK for the NoSQL system in use**.

At least five things must be verified: **the actual product, the endpoint API/protocol, the server/managed service version, compatibility with Java and the driver version, and the features the application actually uses**.

This lesson belongs to the **NoSQL Database → Java Integration** topic and focuses on the client library selection decision before writing hundreds of lines of repository code.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **database product**, **API model**, **wire protocol**, **driver**, **SDK**, **framework abstraction**, and **protocols emulated by a service**.
2. Build a support matrix covering JDK, driver, server/API version, TLS, authentication, topology, and business features.
3. Choose an appropriate Java library for MongoDB, Cassandra, Redis, DynamoDB, Elasticsearch/OpenSearch, Couchbase, Neo4j, and several managed services.
4. Understand why **the same query syntax** or **the same connection protocol** does not imply support for every feature.
5. Choose a blocking, asynchronous, or reactive client based on the concurrency model and backpressure.
6. Manage dependencies/BOMs/transitive dependencies in Maven, Gradle, and Spring Boot.
7. Configure connections, timeouts, retries, security, and client lifecycle at the right scope.
8. Verify compatibility through integration/contract tests rather than just "client initialization succeeded."
9. Establish a driver upgrade process with rollback, observability, and risk control.
10. Avoid common runtime errors such as `NoSuchMethodError`, handshake failure, authentication mismatch, and unsupported feature errors.

## 3. Seven Layers to Distinguish When Choosing a Library

A Java application reaches data through multiple layers:

```mermaid
flowchart TD
    A["Business code: OrderRepository"] --> F["Framework adapter / data access abstraction"]
    F --> D["Java driver or cloud SDK"]
    D --> P["Wire protocol / HTTP / gRPC / binary transport"]
    P --> E["Endpoint: server, proxy, managed gateway"]
    E --> S["Database engine / cluster / service"]
    S --> M["Storage, replication, and query semantics"]
```

These layers are often lumped together as "the driver," but they are not one thing.

| Layer | Question | Examples |
| --- | --- | --- |
| **Product/service** | Which system actually manages the data? | MongoDB, Cassandra, DynamoDB, Redis |
| **Data/API model** | Which model does the application operate against? | Document, key–value, wide-column, graph, search |
| **Endpoint/protocol** | How does the client talk to the server? | MongoDB wire protocol, CQL native protocol, RESP, HTTPS, Bolt |
| **Driver/SDK** | Which Java library directly implements the protocol/API? | MongoDB Java Driver, Lettuce, AWS SDK |
| **Framework integration** | Repository mapping, templates, DI, transactions? | Spring Data MongoDB, Spring Data Redis |
| **Runtime/dependencies** | JDK, classpath, TLS, and event loop? | Java 17, Netty, Reactor, Jackson |
| **Operational contract** | Timeouts, consistency, retries, pooling, and auth? | Majority write, conditional write, IAM, TLS |

A framework can make code more convenient to write, yet it still relies underneath on a specific driver/SDK and a compatible version.

### 3.1. How Does a Driver Differ from an SDK?

A **driver** is typically a library that speaks a database's protocol or API directly.

An **SDK** may include a network communication client, request/response models, credential chain, retry, pagination, signing, discovery, and cloud service utilities.

For example, the AWS SDK for Java connects to DynamoDB via AWS service APIs and request signing; you do not open a CQL socket or MongoDB wire protocol connection to DynamoDB.

In practice, the two terms can overlap. What matters is understanding **which library owns HTTP/TCP calls, retries, serialization, and topology**.

### 3.2. Spring Data Does Not Make Every NoSQL System Identical

A repository interface may look nearly identical:

```java
interface OrderRepository {
    Optional<Order> findById(String id);
    void save(Order order);
}
```

Yet the same interface does not make every backend support:

- Multi-entity transactions.
- JOINs and arbitrary sorting.
- Strong reads across every secondary index.
- Atomic increments with identical conditions.
- Configurable consistency/quorum.
- Query filtering without costly scans.
- Global unique constraints.

**Abstractions hide syntax; they do not erase storage engine semantics.**

## 4. Gather Requirements Before Opening Maven Central

Before selecting a dependency, write down a short profile:

```yaml
databaseProduct: MongoDB
deployment: managed
endpointApi: MongoDB wire protocol
serverOrCompatibilityVersion: per deployment documentation
javaRuntime: Java 17
framework: Spring Boot (specific version)
executionStyle: blocking
topology: multi-node replica set
authentication: SCRAM or mechanism supported by endpoint
tls: required
operations:
  - find by tenantId
  - conditional upsert
  - aggregate by day
  - change stream
  - multi-document transaction
consistency:
  write: majority
  read: per business requirements
network:
  - private endpoint
  - DNS SRV availability
```

This is an **example of input information**, not a valid configuration for every system.

### 4.1. Ten Decision Questions

1. What is the real **product/service** name?
2. Which **API/protocol** does the endpoint expose?
3. What **version/feature level** is the server or compatibility layer at?
4. Which **JDK** must the client run on?
5. Which **Spring Boot/Data version** does the application use?
6. Are you using sync, async, reactive, or virtual threads?
7. Which specialized APIs are needed: transactions, CDC, vector search, bulk writes, TTL?
8. How is authentication handled: username/password, SCRAM, IAM, x.509, TLS client cert, OAuth?
9. What consistency, retry/idempotency, and latency do reads/writes require?
10. Who is responsible for applying security patches and tracking the driver lifecycle?

Without answering these questions, it is very easy to pick a library based solely on a product name or an outdated tutorial example.

## 5. Product, Protocol, and Java Library Orientation Table

| System / service | Primary endpoint or protocol | Common Java choices | Notes |
| --- | --- | --- | --- |
| **MongoDB** | MongoDB wire protocol | MongoDB Java Driver sync / Reactive Streams | Server support, auth, topology, transactions |
| **Apache Cassandra** | CQL native protocol | Cassandra Java Driver matching release | CQL protocol, local DC, paging, LWT |
| **Redis** | RESP over TCP/TLS | Lettuce or Jedis | Cluster, Sentinel, async, pooling, blocking commands |
| **Amazon DynamoDB** | AWS HTTPS service API | AWS SDK for Java v2 | Region, credential chain, capacity, GSI/transactions |
| **Elasticsearch** | HTTP/JSON REST | Compatible Elasticsearch Java API Client | Client/server version and endpoint capabilities |
| **OpenSearch** | HTTP/JSON REST | Compatible OpenSearch Java Client | Not unconditionally identical to Elasticsearch |
| **Couchbase** | Native SDK protocols and query services | Couchbase Java SDK | KV, SQL++ query, TLS, cluster feature set |
| **Neo4j** | Bolt | Neo4j Java Driver | `bolt`/`neo4j` URI, routing, transactions |
| **Apache HBase** | HBase client RPC APIs | HBase Java Client per cluster version | Hadoop dependencies and server version |
| **Cloud Bigtable** | Google Cloud service APIs/gRPC | Google Cloud Bigtable Java libraries | Not automatically identical to HBase in all cases |
| **Cloud Firestore** | Google Cloud service API/gRPC | Google Cloud Firestore Java client | Transactions, indexes, IAM, emulator differences |
| **Azure Cosmos DB for NoSQL** | Cosmos DB NoSQL service API | Azure Cosmos Java SDK | Distinct from Cosmos MongoDB/Cassandra APIs |
| **Azure Cosmos DB MongoDB API** | MongoDB-compatible endpoint | MongoDB Java Driver if mode supports it | Trust only the mode's feature/version matrix |
| **Azure Cosmos DB Cassandra API** | Cassandra-compatible endpoint | Cassandra driver per service guidance | API compatibility is not full Cassandra |
| **Aerospike** | Native protocol | Aerospike Java Client | Client/server compatibility, policies, TLS |
| **Document-oriented REST service** | HTTP/JSON | Official SDK or supported HTTP client | Auth, ETag, pagination, retries owned by SDK/app |

Product names and supported capabilities change by version, service tier, and deployment mode. This table is only an **initial orientation**; the final decision must be checked against the release notes and compatibility documentation for the exact deployment.

### 5.1. There Is No Universal "NoSQL Driver"

NoSQL is a family of storage models, not a unified wire protocol.

You cannot assume:

```text
NoSQL Driver -> MongoDB + Redis + DynamoDB + Cassandra
```

and that all operations share the same consistency/transaction semantics.

An HTTP/JDBC wrapper library can provide a common interface, but you must ask: **which features does it translate, which limits does it hide, and who owns the errors?**

## 6. Choose the Right API Before Choosing the Library

A single provider may expose multiple APIs.

For example, a multi-model database service may have different endpoints:

```text
Account / service instance
   |
   +--> Native document API
   +--> MongoDB-compatible API
   +--> Cassandra-compatible API
   +--> Graph API
```

A driver can only connect when **the endpoint actually speaks the protocol the driver understands**.

### 6.1. Confusing Product with Protocol

Flawed mindset:

> "The service name has MongoDB in it, so it must support every latest MongoDB command."

More accurate:

> "The endpoint speaks a MongoDB-compatible protocol at a published level; command/feature support, server API level, auth, and returned errors must be verified."

`ping`, `find`, and `insert` may all succeed while transactions, change streams, or specific aggregation stages are unavailable.

### 6.2. One Protocol Has Multiple Generations

A server speaking the same protocol family at an older version may:

- Not understand a newer command.
- Not accept a newer option.
- Require a different authentication mechanism.
- Not support a newer compression codec.
- Not provide transactions or a watch API.
- Have different BSON/JSON/CQL limits.

**A successful protocol handshake is necessary, but not sufficient for feature compatibility.**

## 7. Compatibility Matrix: More Axes Than Version Numbers

A compatibility matrix should span multiple axes:

| Axis | Examples to record | Verification question |
| --- | --- | --- |
| **Java runtime** | JDK 11/17/21 | Does the driver run on the target JDK? |
| **Driver/SDK** | Version and artifact | Which version is still supported/patched? |
| **Database server** | Major/minor/patch or service mode | Is it within the supported range? |
| **Wire/API version** | CQL/REST/Mongo compatibility | Do negotiation and commands work? |
| **Framework** | Spring Boot/Data/Reactor | Are dependencies and mapping compatible? |
| **Transport/TLS** | TLS policy, proxy, cert | What does the endpoint require? |
| **Authentication** | IAM/SCRAM/OAuth/cert | Does the driver support the mechanism and refresh? |
| **Topology** | Standalone, replica, cluster, region | Does the driver discover/route properly? |
| **Features** | CDC, transactions, change streams | Actually available on this server/mode? |
| **Deployment** | Managed/VPC/air-gapped | What are DNS, egress, port, and proxy rules? |
| **Operational policy** | Consistency, timeouts, retries | Do defaults match business needs? |

A cell stating "driver version X is compatible with server Y" usually describes only **general support**. Specific features may still depend on **server capabilities, service tier, and configuration**.

### 7.1. Columns That Should Not Be Missing

In upgrade decisions, record separately:

```text
Minimum supported Java
Supported driver branch
Target server API range
Deprecated APIs
End-of-support date
Security/CVE status
Known incompatibilities
Recommended migration notes
Proof from integration tests
```

Do not rely on old blog examples to infer current support policies.

## 8. SemVer Does Not Replace Compatibility Notes

A library publishes `major.minor.patch`, but that does not guarantee all server/API interactions follow the same compatibility rules.

Separate these dimensions:

1. **Source compatibility:** does existing code compile against the new API?
2. **Binary compatibility:** does already-compiled bytecode run against the new JAR?
3. **Wire compatibility:** can client and server exchange protocol messages?
4. **Behavioral compatibility:** do retries, queries, and serialization preserve semantics?
5. **Operational compatibility:** do TLS, pooling, observability, and resource usage change?
6. **Framework compatibility:** are Spring/Netty/Jackson/Reactor versions misaligned?

An update that "only changes a dependency" can let an application **compile cleanly yet fail on a rare code path in production**.

### 8.1. Binary Compatibility Example

An error that can appear:

```text
java.lang.NoSuchMethodError:
  some.library.SomeClient.someMethod(...)
```

The cause may be that the runtime loads a different JAR version than the compiler used, or transitive libraries conflict.

Do not rush to blame the database server. Inspect the dependency graph, the actual packaged artifacts, and the runtime classpath.

### 8.2. Even Minor Patches Need Testing

A patch release can change security or behavior. For network-facing SDKs, test:

- Handshake/authentication.
- Basic read/write.
- Query/paging.
- Retry/timeout.
- TLS/proxy.
- Serialization.
- Background refresh/threads.
- Shutdown.

## 9. A Process for Finding Trustworthy Compatibility Sources

When selecting a **specific version**, follow a sensible reference order:

1. Official documentation for the **exact database/service version**.
2. Compatibility matrix of the **official driver/SDK**.
3. Release notes and migration guides for both server and client.
4. Framework dependency management/BOM of Spring Boot or the platform in use.
5. CVE/security advisories and end-of-support dates.
6. Tests against a server/managed service matching production.

Do not treat a package repository search result as proof of feature support. A repository only shows that an artifact exists and its metadata; **it does not confirm command X is supported by server Y**.

### 9.1. When Documentation Conflicts

For example, an overview page says "supports the MongoDB protocol," while the per-mode compatibility page says transactions are absent.

Prefer **narrow-scope, version-specific, and service-mode-specific documentation**. If it remains unclear, run a feature probe in an approved test environment and open a vendor ticket rather than guessing.

### 9.2. Do Not Hardcode "Latest Version" into Architecture Lessons

A durable guide should describe how to choose versions and verify support rather than recommending fixed version numbers that become outdated within months.

In a real project, you must still **pin versions** or use controlled BOMs/lockfiles so builds remain reproducible.

## 10. MongoDB Java Driver: Choosing Sync or Reactive for the Right Goal

MongoDB provides both a synchronous Java driver and a Reactive Streams-based driver. Common artifacts in modern releases:

```text
org.mongodb:mongodb-driver-sync
org.mongodb:mongodb-driver-reactivestreams
```

Along with the core/BSON modules for the corresponding version family.

### 10.1. When to Use the Synchronous Driver

Suitable for applications with:

- Blocking Servlet/REST handlers.
- Sequential, easy-to-read business logic.
- Moderate throughput and concurrency.
- Codebases using blocking Spring Data MongoDB.
- Controlled connection pools and timeouts.

Java console example (sync driver; URI read from environment):

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

public final class MongoDemo {
    public static void main(String[] args) {
        String uri = System.getenv("MONGODB_URI");

        try (MongoClient client = MongoClients.create(uri)) {
            MongoCollection<Document> orders =
                client.getDatabase("shop").getCollection("orders");

            Document order = orders.find(
                new Document("tenantId", "T01")
                    .append("_id", "O1001")
            ).first();

            if (order != null) {
                System.out.println(order.getString("status"));
            }
        }
    }
}
```

**Important:** this example creates and closes the client inside `main`. In a web service, `MongoClient` is typically **shared long-lived**; do not call `create()` and `close()` on every HTTP request.

### 10.2. When to Use the Reactive Streams Driver

Suitable when the entire processing pipeline:

- Is built on Reactive Streams/Reactor.
- Needs non-blocking I/O at appropriate scale.
- Has mechanisms to regulate demand and backpressure.
- Does not arbitrarily mix blocking calls onto the event loop.

A Reactive Streams publisher **does not execute on its own** until a proper subscription occurs. The application must manage cancellation, error signals, resource scope, and timeouts.

### 10.3. Do Not Mix Sync and Reactive Unintentionally

If WebFlux is used while a repository calls the Mongo sync driver and executes on the event loop, it can block the loop. Conversely, dropping a reactive driver into a purely synchronous codebase does not automatically increase throughput.

Choose according to the overall concurrency model, and verify that the Spring Data adapter requires the matching driver generation.

### 10.4. Verify Server Capabilities

Before using:

```text
Transactions
Change streams
Aggregation stages
Retryable writes
Read/write concern
Collation
Atlas/managed features
```

cross-check against the MongoDB server version or compatible endpoint. A modern driver can expose valid client-side APIs that the target server does not support.

### 10.5. Connection URI

You may encounter:

```text
mongodb://host:27017
mongodb+srv://cluster.example.net
```

`mongodb+srv` depends on DNS SRV/TXT resolution and the corresponding TLS/URI semantics. Production URIs must handle percent-encoding for special characters, authentication database, TLS CA, and network routes.

Never hardcode usernames/passwords into source code, logs, or exception traces.

## 11. Cassandra Java Driver: CQL Native Protocol and Local DC

Apache Cassandra uses the CQL native protocol. The Java driver manages connections, topology, node discovery, load balancing, prepared statements, paging, and consistency policies.

Artifact/group names can differ across **driver lineages and release eras**; a project should select one supported lineage and avoid mixing two major generations.

### 11.1. Basic Java Example

Example using the `CqlSession` API from a compatible Java Driver lineage:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.net.InetSocketAddress;
import java.util.UUID;

public final class CassandraDemo {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
            .addContactPoint(
                new InetSocketAddress("127.0.0.1", 9042)
            )
            .withLocalDatacenter("dc1")
            .build()) {

            PreparedStatement ps = session.prepare(
                "SELECT name FROM app.users WHERE user_id = ?"
            );

            Row row = session.execute(
                ps.bind(UUID.fromString(
                    "73c65b1a-8630-44fa-b8c2-0a861d62a130"
                ))
            ).one();

            if (row != null) {
                System.out.println(row.getString("name"));
            }
        }
    }
}
```

Replace the contact point, local data center, keyspace, and schema according to your cluster. This example does not cover configuring credentials/TLS/cloud bundles.

### 11.2. Local DC Is Not a Decorative Detail

The driver generally needs to know the **local data center** or equivalent topology profile to route requests appropriately and avoid accidentally sending traffic across a WAN.

A misconfigured DC can cause timeouts, unavailable hosts, or elevated cross-region costs even when DNS and ports are reachable.

### 11.3. Prepared Statements and Protocol Version

Prepared statements, paging, and query options depend on the driver API and the server's CQL protocol/capabilities. **Do not force a newer protocol version just to "go faster"** if the deployment does not support it.

### 11.4. Cloud Cassandra-Compatible Endpoints

Managed services may require:

- A secure connect bundle or special TLS profile.
- Provider-documented authentication tokens/mechanisms.
- Proxies/ports different from self-managed clusters.
- A subset of CQL features.
- Restricted consistency levels.
- Specific prepared statement behavior.

Seeing the label "Cassandra-compatible" does not guarantee `ALTER TABLE`, LWT, batches, or all system tables behave identically to self-managed Cassandra.

## 12. Redis: Lettuce, Jedis, and Connection Models

Redis uses the RESP protocol with variants depending on server version and capabilities. Two common Java clients:

```text
io.lettuce:lettuce-core
redis.clients:jedis
```

Choose based on:

- Actual sync/async/reactive needs.
- Redis standalone, Sentinel, or Cluster.
- TLS and auth/ACL.
- Pipelining and blocking commands.
- Threading/pooling.
- Redis server/module commands in use.
- Spring Data Redis integration.

### 12.1. Lettuce

Lettuce supports sync/async/reactive models appropriate to the driver version and is typically built on Netty.

Standalone example:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class LettuceDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create(
            "redis://127.0.0.1:6379"
        );

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            String value = connection.sync().get("product:P100");
            System.out.println(value);
        } finally {
            client.shutdown();
        }
    }
}
```

In a service, `RedisClient` and connections are designed to be shared over an appropriate lifecycle. **Do not open a new connection per request** when the library provides a suitable pooling/concurrency model.

### 12.2. Jedis

Jedis offers a familiar synchronous API and connection/client types for standalone, pooled, and cluster setups depending on the generation.

A legacy application using Jedis can remain reasonable if:

- The driver version is still supported.
- Required RESP/TLS/Cluster features are available.
- The pool is sized properly and connections are not shared unsafely.
- Dependencies/frameworks have no conflicts.

Do not switch to another client solely because "reactive is more modern" if the real workload does not need it and migration carries high risk.

### 12.3. Blocking Commands and Pub/Sub

Blocking commands or Pub/Sub may require dedicated connections per the client API. Using a single connection for every kind of operation can cause head-of-line blocking or lifecycle failures.

### 12.4. Redis Cluster and Hash Slots

A Redis client working fine against standalone **does not prove** it is configured properly for Redis Cluster. Verify:

- Slot discovery.
- `MOVED`/`ASK` redirects.
- Reconnect/failover.
- TLS and auth per node.
- Multi-key commands sharing the same hash slot when required.
- Topology refresh.
- Cross-slot scripts.

**A Cluster-capable client** is a necessary condition; the application schema must also respect hash-slot semantics.

## 13. DynamoDB: AWS SDK v2 Is Not a JDBC Driver

DynamoDB is a managed service accessed via AWS APIs. Java applications commonly use:

```text
software.amazon.awssdk:dynamodb
software.amazon.awssdk:dynamodb-enhanced
```

within the AWS SDK for Java v2 ecosystem, alongside modules for the HTTP client, auth, region, and retries.

### 13.1. Synchronous GetItem Example

```java
import java.util.Map;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;

public final class DynamoDemo {
    public static void main(String[] args) {
        try (DynamoDbClient client = DynamoDbClient.builder()
            .region(Region.AP_SOUTHEAST_1)
            .build()) {

            GetItemRequest request = GetItemRequest.builder()
                .tableName("Orders")
                .key(Map.of(
                    "PK",
                    AttributeValue.builder().s("ORDER#O1001").build()
                ))
                .consistentRead(true)
                .build();

            var response = client.getItem(request);
            System.out.println(response.item());
        }
    }
}
```

This example assumes the table has **only a partition key PK**; if the table uses a sort key, the request must pass the full key schema. Region and table name must match reality.

In production, share a single `DynamoDbClient` across the application lifecycle. By default, the SDK can resolve credentials via the **default credentials provider chain**, and IAM policies should grant least privilege for the workload.

### 13.2. Why the Enhanced Client?

The Enhanced Client supports mapping Java beans/records according to the SDK's API, reducing `AttributeValue` boilerplate for suitable use cases.

However, the Enhanced Client does not change:

- Capacity models.
- Partition key query requirements.
- GSI consistency.
- Transaction limits.
- Filter-after-read semantics.
- Conditional write rules.

### 13.3. Sync or Async?

The AWS SDK provides `DynamoDbClient` and `DynamoDbAsyncClient`. Async requires a compatible HTTP transport/runtime and proper future management.

Do not block on a `CompletableFuture` with `.join()` inside an event loop and still assume the pipeline is non-blocking.

### 13.4. `consistentRead` Does Not Apply to Every Read Path

A GetItem/Query on a base table can request a strong read where supported by the API and configuration. However, **GSIs do not support strongly consistent reads in the same way**, and global/multi-region semantics depend on the mode.

Choosing the right SDK does not alter the service's guarantees.

## 14. Elasticsearch and OpenSearch: Do Not Pick a Client Just Because JSON Looks Similar

Both Elasticsearch and OpenSearch expose many operations over HTTP/JSON REST, yet they have **distinct product lines, APIs, and clients**.

Commonly seen artifacts:

```text
co.elastic.clients:elasticsearch-java
org.opensearch.client:opensearch-java
```

Choose according to the **actual endpoint and compatibility matrix**, rather than swapping the two clients because both use JSON or HTTP.

### 14.1. Types of Libraries

- Typed Java client with request/response models.
- Low-level REST/HTTP client.
- Community- or vendor-provided framework integrations.
- Legacy high-level clients that may be deprecated in their respective product lines.

A low-level HTTP client can help call endpoints without typed models, but the application then owns more of the request JSON, versioning, and error handling.

### 14.2. Check the APIs the Application Actually Uses

```text
Bulk indexing
Search + aggregations
Scroll / search_after / PIT
Index templates / mappings
Aliases
Vector or k-NN search
Security/auth
Index lifecycle
Task APIs
```

A managed fork or older version may differ in endpoint paths, request fields, or responses. Never declare "compatibility" after a single `GET /`.

### 14.3. JSON Shape Still Matters

Changes across generations can affect:

- Typed request models.
- Jackson or JSON-P mappers.
- Response variants.
- HTTP transport classes.
- Deprecations.
- Authentication setup.
- Error mapping.

If an important feature is not yet supported by the typed client, consider a **compatible client/library version or a controlled call to a supported HTTP API**, instead of trying to invoke a nonexistent API.

### 14.4. Search Is Not the Default Business System of Record

A Search SDK returning indexing success does not necessarily mean the document is searchable before refresh. A search index is usually a projection of an authoritative source and needs revisions, retries, and rebuilds.

## 15. Couchbase Java SDK: KV and Query Are Two Different Paths

Couchbase provides a Java SDK for cluster/bucket/scope/collection access and query services. Conceptual example:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public final class CouchbaseDemo {
    public static void main(String[] args) {
        String user = System.getenv("COUCHBASE_USER");
        String password = System.getenv("COUCHBASE_PASSWORD");

        Cluster cluster = Cluster.connect(
            "couchbase://127.0.0.1", user, password
        );

        try {
            Collection collection = cluster
                .bucket("shop")
                .defaultCollection();

            JsonObject data = collection.get("ORDER#O1001")
                .contentAsObject();

            System.out.println(data.getString("status"));
        } finally {
            cluster.disconnect();
        }
    }
}
```

Production configuration may use TLS (`couchbases://` when supported by the endpoint), a truststore, multiple bootstrap nodes, and appropriate timeouts.

### 15.1. KV vs SQL++

Calling `collection.get(id)` differs from running a SQL++ query on the query service. They have distinct performance, index, and consistency semantics.

A passing CRUD demo does not prove:

- Query indexes are ready.
- Multi-document transactions work.
- Durability levels meet targets.
- Scope/Collection access is authorized.
- The server supports features of the SDK version.

### 15.2. The SDK Environment Has a Lifecycle

The cluster/client object typically manages connections and background resources. Recreating it per request causes handshakes, pool pressure, CPU/GC overhead, and high cost.

## 16. Neo4j: Bolt Driver and Routing URIs

The Neo4j Java Driver communicates over Bolt, not a standard JDBC query API.

A pattern:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;

public final class Neo4jDemo {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password))) {
            driver.verifyConnectivity();

            try (Session session = driver.session()) {
                String name = session.executeRead(tx ->
                    tx.run(
                        "MATCH (u:User {id: $id}) RETURN u.name AS name",
                        java.util.Map.of("id", "U01")
                    ).single().get("name").asString()
                );

                System.out.println(name);
            }
        }
    }
}
```

Production code must handle queries that return no rows rather than blindly calling `single()`.

### 16.1. `bolt` and `neo4j` Schemes

URI schemes can express different routing behaviors depending on the driver/server. Choose according to topology documentation:

- Single server.
- Cluster routing.
- TLS certificate scheme.
- Managed endpoint.
- Read/write transactions.

Do not change the URI scheme without testing discovery and failover.

### 16.2. Session and Driver Do Not Share the Same Lifecycle

`Driver` is typically shared at the application level; `Session`/transaction scope is much shorter. Do not create a Driver per query, and do not share a session concurrently beyond its thread-safety contract.

## 17. Managed Services with Multiple Compatibility Modes

Key points to recognize:

### 17.1. Cosmos DB

If the endpoint is **Azure Cosmos DB for NoSQL**, the choice is the corresponding SDK for that API.

If the endpoint is **Cosmos DB MongoDB-compatible API**, you can use the MongoDB driver per the mode/version supported by the service.

If the endpoint is **Cassandra-compatible API**, you can use the Cassandra driver with the configuration published by the service.

**These three options are not interchangeable just because all of them are Cosmos DB.**

### 17.2. Google Cloud Firestore

Use the client library designed for the Firestore API and Google Cloud credentials. Do not choose a MongoDB driver simply because Firestore also stores documents.

Pay attention to:

- Firestore transaction/batch semantics.
- Compound indexes.
- Emulator behavior.
- IAM/service accounts.
- Region.
- Timestamp types.
- Pagination.

### 17.3. Cloud Bigtable and HBase

Bigtable and HBase belong to the wide-column family, yet not every Java API, filter, admin command, or cluster behavior is equivalent.

Choose the exact client for the **service endpoint** and the vendor-published compatibility scope. Do not assume any arbitrary HBase Java client can connect to managed Bigtable across versions.

### 17.4. A Protocol Bridge Is a New Risk Layer

If a gateway/proxy/compatibility layer sits between the driver and the database, verify:

```text
Java Driver -> Protocol Bridge -> Storage Engine
```

The bridge can differ from the original engine in:

- Error codes.
- Transactions.
- Query parsing.
- Pagination.
- Consistency.
- Server-side timeouts.
- Authentication.
- Compression.
- Topology discovery.

Compatibility must be verified **end-to-end**, not only against the driver or only against the native database.

## 18. Choosing Libraries for Spring Applications

A Spring Boot service may use:

```text
spring-data-mongodb
spring-data-redis
spring-data-cassandra
spring-data-elasticsearch
```

or the direct SDK depending on the use case.

### 18.1. What Does Spring Data Provide?

- Repository abstractions.
- Object mapping.
- Template operations.
- Dependency injection.
- Some transaction integration.
- Derived query creation.
- Configuration/lifecycle management.

### 18.2. Spring Data Cannot Replace Server Capabilities

For example, a repository method:

```java
List<Order> findByTenantIdOrderByCreatedAtDesc(
    String tenantId
);
```

is only helpful if the backend has an appropriate index/access path. Automatic method generation does not mean the query will be targeted or fast.

### 18.3. Check Dependency Management

The Spring Boot BOM manages compatible dependencies within its published set. When you **individually override a driver version** inside a framework stack, you can break compatibility across:

```text
Spring Data module
Driver core
Codec/serialization
Reactive Streams/Reactor
Netty/HTTP transport
```

If an override is required for a CVE or new feature, verify exact compatibility and run sufficiently deep integration tests.

### 18.4. Blocking vs Reactive at the Framework Level

- Spring MVC/blocking: a synchronous driver is usually natural.
- Spring WebFlux: prefer a non-blocking I/O path when designed reactively.
- Virtual threads: can help handle blocking I/O under modern Java designs if supported by the library/framework, yet do not turn a driver async or eliminate server bottlenecks.

**Do not choose a reactive driver just for "more speed" if the application calls `.block()` everywhere.**

## 19. Maven: Managing Coordinates and Versions

Do not add three MongoDB driver lines from incompatible generations at once simply because all dependencies contain `mongodb`.

Maven example with **a single dependency whose version is managed by an appropriate parent/BOM**:

```xml
<dependencies>
    <dependency>
        <groupId>org.mongodb</groupId>
        <artifactId>mongodb-driver-sync</artifactId>
    </dependency>
</dependencies>
```

If no dependency management is present, declare a **verified chosen version** and keep related artifacts aligned.

### 19.1. Use a BOM When Vendor-Supported

A BOM helps coordinate modules from the same ecosystem:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>software.amazon.awssdk</groupId>
            <artifactId>bom</artifactId>
            <version>${aws.sdk.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>software.amazon.awssdk</groupId>
        <artifactId>dynamodb</artifactId>
    </dependency>
    <dependency>
        <groupId>software.amazon.awssdk</groupId>
        <artifactId>dynamodb-enhanced</artifactId>
    </dependency>
</dependencies>
```

Here `${aws.sdk.version}` is a project property that must be set to an approved release, not a default placeholder.

### 19.2. Inspect the Dependency Tree

```bash
mvn dependency:tree
```

To locate conflicts, filter by the relevant artifact group. Check both the **effective POM** and the final packaged artifact, because parents, BOMs, and transitive dependencies can alter the resolved version.

### 19.3. Do Not Add Drivers by Copying Raw JARs

Manually copying JARs into an unmanaged `lib/` directory easily causes:

- Version drift.
- Missing CVE/license metadata.
- Omitted transitive dependencies.
- Non-reproducible builds.
- Classpath shadowing.

Prefer dependency management with locking and inventory aligned with project policy.

## 20. Gradle: Controlled Dependency Configuration

Gradle Kotlin DSL example using a library coordinate managed via a version catalog:

```kotlin
dependencies {
    implementation(libs.mongodb.driver.sync)
}
```

A version catalog may contain the selected name:

```toml
[versions]
mongo-driver = "VERSION_APPROVED_BY_PROJECT"

[libraries]
mongodb-driver-sync = {
    module = "org.mongodb:mongodb-driver-sync",
    version.ref = "mongo-driver"
}
```

`VERSION_APPROVED_BY_PROJECT` is only a descriptive placeholder. In a real project it must be replaced with **a valid verified version**; this snippet is not runnable TOML until a version is configured.

### 20.1. Inspect the Dependency Tree

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Find why a particular version was selected:

```bash
./gradlew dependencyInsight \
  --dependency netty \
  --configuration runtimeClasspath
```

These are reference commands for development and are **not required to be executed against this lesson module**.

### 20.2. Dependency Constraints and Locking

When reproducible builds are required:

- Pin/lock resolved dependencies.
- Use a version catalog or platform/BOM.
- Review conflict-resolution rules.
- Avoid `latest.release` or dynamic versions in critical artifacts without control.
- Review transitive updates in PRs.
- Test the final fat JAR/container image rather than compilation alone.

## 21. Transitive Dependencies: An Often-Overlooked Pitfall

A driver/SDK can pull in:

```text
Netty
Jackson / JSON-P
Reactive Streams
Reactor
Netty tcnative/OpenSSL
gRPC / Protobuf
HTTP client
SLF4J / logging
Compression libraries
```

An application already using those dependencies for another framework can experience conflicts.

### 21.1. Common Symptoms

```text
NoSuchMethodError
NoClassDefFoundError
ClassCastException
UnsupportedClassVersionError
ServiceLoader configuration error
SSL handshake error
```

Not every error comes from the driver. An `UnsupportedClassVersionError` can mean **a JAR was compiled with a newer Java version than the runtime JRE**.

### 21.2. Fat JARs and Shading

A build using shadow/shading can relocate packages or accidentally strip metadata/resources needed by `ServiceLoader`, codecs, HTTP providers, and native transports.

Test the **final packaged artifact** in a container runtime resembling production. Successful compilation in an IDE is not enough.

### 21.3. Do Not Blindly Bump Individual Netty Modules

When a driver/framework publishes a compatible dependency set, overriding `netty-common` alone without aligning related modules can cause binary mismatches.

Consult the BOM/platform version and vendor guidance when remediating CVEs rather than mixing modules by highest version name.

## 22. Java Runtime and Deployment Targets

Key factors:

- Minimum Java language/runtime level.
- JPMS/module path support.
- Java 17/21 reflection and encapsulation.
- Virtual threads where applicable.
- Container CPU/memory limits.
- GraalVM native image support.
- Differences across Android/Quarkus/Micronaut/Spring if used.
- TLS provider/certificate store.

### 22.1. Compile-Time vs Runtime Java Version

For example:

```text
Build JDK = 21
Gradle toolchain target = 17
Production JRE = 17
```

This can be valid if the build target and all dependencies truly support Java 17. However, if a driver JAR requires Java 21 bytecode, a Java 17 runtime will still fail even though the application source compiled targeting 17.

### 22.2. Native Image

Some SDKs rely on reflection, dynamic proxies, native transports, or runtime serialization. Native images require explicit configuration or official support. Do not assume a driver that runs on the JVM works unchanged in a native image.

### 22.3. Virtual Threads

Virtual threads are useful for many blocking tasks under an appropriate Java design, yet:

- The server still has finite connections and IOPS.
- The driver may have its own pinning/blocking semantics.
- They do not increase per-partition write capacity.
- They do not remove the need for timeouts/backpressure.
- They do not make an incompatible SDK compatible.

## 23. Choosing Blocking, Asynchronous, or Reactive

| Style | Typical mechanism | Best fit | Points to watch |
| --- | --- | --- | --- |
| **Blocking sync** | Thread waits for result | Sequential business code, blocking frameworks | Thread/connection budgets |
| **Async future** | `CompletableFuture` or callbacks | Many independent I/O calls, async SDKs | Error/cancellation propagation |
| **Reactive Streams** | Publisher + demand | Reactive pipelines with backpressure | Do not block the event loop |
| **Virtual threads + blocking I/O** | Many virtual threads | Suitable workloads with Java/runtime support | Connection pool/server saturation still exists |

### 23.1. A Decision Flow

```mermaid
flowchart TD
    A["What is the application using?"] --> B{"Is there a true reactive pipeline?"}
    B -->|Yes| C["Use a compatible reactive/async driver"]
    B -->|No| D{"Does the blocking API meet the SLO?"}
    D -->|Yes| E["Keep the synchronous driver with an appropriate pool"]
    D -->|No| F["Measure the bottleneck first: pool, I/O, server, GC"]
    F --> G["Consider async/virtual threads and test"]
    C --> H["Backpressure, cancellation, retry"]
    E --> H
    G --> H
```

### 23.2. Async Does Not Make the Query Engine Process Less Data

If a query must scan 10 million records, an async client only changes how **the application waits**; it does not reduce scan cost. You must separately optimize shard keys, filters, indexes, pagination, and query models.

### 23.3. Avoid Unbounded Chained Callbacks

With many async requests, bound concurrency. Firing 100,000 futures simultaneously can cause pool queueing/throttling and worsen p99 latency.

## 24. Connection Lifecycle and Pooling

A modern driver typically manages:

- TCP/TLS connections.
- Pools per node/endpoint.
- Topology discovery.
- Heartbeats/health checks.
- Credential refresh.
- Event-loop threads or worker pools.
- Buffers/serialization.
- Retries/circuit breakers.

A **client-level object** is normally created once at application startup and closed on shutdown. **Request/session/transaction objects** have shorter lifetimes.

### 24.1. Anti-Pattern: Client Per Request

```java
public Order findById(String id) {
    // AVOID: initializing a new SDK/connection pool
    // for every request in a web service.
    try (SomeDatabaseClient client = createClient()) {
        return query(client, id);
    }
}
```

This snippet is conceptual and not a compilable class. The problems: handshakes, TLS, DNS, thread creation, pool warmup, and resource churn.

### 24.2. Singleton Does Not Mean Every Object Is Thread-Safe

A `MongoClient` or `DynamoDbClient` designed to be shared at the service level differs from:

- A transaction session.
- A Redis blocking connection.
- A cursor/result iterator.
- A mutable query builder.
- A per-request auth context.

Always verify the thread-safety contract of **each object type**, not only classes named `Client`.

### 24.3. Close and Graceful Shutdown

When stopping a service:

1. Stop accepting new requests.
2. Allow in-flight operations to finish within an appropriate deadline.
3. Close cursors/sessions/streams.
4. Close the client/pool.
5. Ensure background retry/outbox checkpoints are handled cleanly.

Never `close()` a singleton client while concurrent requests are actively using it.

## 25. TLS and Certificate Validation

A production endpoint typically requires TLS.

Verify:

- TLS-enforcing scheme/flag.
- CA truststore.
- Server certificate hostname.
- Client certificate/mTLS if applicable.
- TLS protocol/cipher policy.
- Proxy/load balancer termination.
- Certificate rotation.
- JDK truststore and runtime image.
- Whether the DNS name in the certificate matches the connection address.

### 25.1. Do Not Disable Certificate Verification as a "Quick Fix"

Settings like "trust all certificates" or disabling hostname verification can turn a deployment error into a MITM vulnerability.

In test environments with an internal CA, the proper approach is adding the approved trust material, not disabling TLS verification globally.

### 25.2. Classify Handshake Errors

An `SSLHandshakeException` may result from:

- Untrusted CA.
- Hostname mismatch.
- Expired certificate.
- Non-overlapping TLS versions/ciphers.
- Missing mTLS client cert.
- Proxy intercepting or replacing the certificate.
- Transport-level SNI/ALPN/protocol mismatch.

Do not assume upgrading the driver fixes every TLS error.

## 26. Authentication and Credential Lifecycle

Mechanisms vary by product:

| Category | Examples | What to verify |
| --- | --- | --- |
| User/password | MongoDB SCRAM, Redis ACL, Neo4j | Auth database, roles, rotation |
| Cloud identity | AWS IAM, Google service account, Azure identity | Scope, region/project, token refresh |
| Certificates | mTLS/x.509 | CA, keystore, expiration |
| Bearer tokens | Cloud managed gateway | Expiry, refresh, audience |
| API keys | Search/cloud services | Header, privilege, rotation |
| Kerberos/enterprise | Certain clusters | Ticket renewal, Java config |

### 26.1. SDK Credential Chain

Cloud SDKs typically use a credential provider chain. Do not hardcode access keys "to be safe" when the workload supports workload identity/IAM roles.

Test:

- Local dev credentials.
- CI credentials.
- Workload identity in the cluster.
- Permissions scoped strictly to required tables/indexes/collections.
- Token refresh across multi-day runs.
- Auth failure mapping and log redaction.

### 26.2. Never Log Full URIs

A `mongodb://user:password@host` string or URL containing a key can appear in exceptions. Logs and traces must scrub credentials, connection strings, and sensitive request payloads.

### 26.3. Credential Rotation

A long-lived client must plan for credential rotation: provider refresh, reconnects, secret rotation signals, and behavior for in-flight requests.

A successful connection at startup does not guarantee the service can still authenticate 30 days later.

## 27. Timeouts Must Be Classified

Do not use a single `timeout=5000` variable for every layer.

| Timeout | Meaning |
| --- | --- |
| DNS/connect timeout | How long establishing a connection may take |
| TLS handshake timeout | How long TLS negotiation may take |
| Pool acquisition timeout | Waiting for an idle connection |
| Request/read timeout | Waiting for the operation result |
| Server execution timeout | Bounding server-side work |
| Transaction timeout | Bounding transaction scope |
| Cursor/socket idle timeout | How long a stream may stay idle |
| Retry total deadline | Overall budget across attempts |
| HTTP API deadline | User-facing request SLO |

### 27.1. A Timeout Does Not Prove the Write Failed

A write may have committed while the response was lost. If the driver or application retries, it needs a stable operation ID, conditional write, or idempotency matching business semantics.

Dangerous example:

```text
Attempt 1: increment inventory reservation count -> committed
Network timeout
Attempt 2: increment again -> duplicate business effect
```

Choosing a driver with retryable writes does not automatically make an arbitrary `INCREMENT` idempotent.

### 27.2. Deadlines Must Propagate Across Layers

If an HTTP API has a 2-second deadline while the driver waits 20 seconds and retries multiple times, the backend may keep writing after the client has given up.

Designs need a coherent timeout budget, cancellation propagation where supported by the SDK, and outcome lookup when effects are ambiguous.

## 28. Retries: Understand Defaults and Classify Errors

A driver/SDK may retry:

- Transient network errors.
- Throttling.
- Replica failover.
- Idempotent reads.
- Certain writes per protocol/transaction semantics.
- Redirects/topology refreshes.

Behavior can vary by **SDK version, mode, operation, and configuration**.

### 28.1. Never Enable Unbounded Retries

Ensure you have:

- Bounded attempt count.
- Bounded total deadline.
- Backoff + jitter.
- Respect for retry-after hints when present.
- Per-operation idempotency.
- Observability of retry attempts.
- Circuit breakers/admission control when appropriate.

### 28.2. Exception Classification

| Error category | Action |
| --- | --- |
| Validation/invalid payload | Do not retry |
| Unauthorized/auth failure | Fix config/credentials; do not hot-retry |
| Conditional write failed | Re-read state, handle business conflict |
| Timeout/network after write | Outcome unknown; lookup/retry with same ID |
| Throttle/capacity | Bounded backoff; check hot partitions |
| Unsupported command/protocol | Pick compatible feature/client/server |
| Cursor expired | Re-establish pagination per contract |
| Transient topology/failover | Driver routing/retry per capability |
| Schema/serialization error | Fix mapping; do not blindly retry |
| Transaction unknown commit | Follow the engine's commit retry protocol |

Never use `catch (Exception) { retry(); }` across all NoSQL operations.

## 29. Consistency and Transactions Are Backend Properties

A Java driver may expose methods like:

```text
transaction()
readConsistency()
writeConcern()
consistentRead()
```

but that does not mean those methods carry identical semantics across every database.

Examples:

- MongoDB read/write concern and transactions.
- Cassandra consistency levels, LWT/Paxos semantics.
- DynamoDB eventual/strong reads and transaction APIs.
- Redis command atomicity, replication, and failover.
- Elasticsearch refresh/search visibility.
- Couchbase durability/transaction support.

### 29.1. `read your writes` Is Not Always the Default

A client writing to a leader and reading from a replica/secondary may see stale state depending on policy. If an API must immediately return the write result within the same session, choose the appropriate read path/consistency.

### 29.2. `majority` Is Not a Universal Syntax

Do not equate:

```text
MongoDB majority
Cassandra QUORUM
DynamoDB strongly consistent read
```

into a generic "level 2" concept. They rest on different topologies, replication models, and contracts.

### 29.3. Transaction Capability Must Be Tested for the Exact Use Case

If business logic requires atomically updating two entities, run a real test:

```text
Write A
Write B
Inject failure
Verify both-or-neither per contract
```

Marketing docs saying "supports transactions" may refer to a narrow scope or require specific topology/versions.

## 30. Data Mapping: BSON, JSON, CQL, and Java Types

Even the right driver can suffer from incorrect schema mapping.

| Java type | Risk |
| --- | --- |
| `String` ID | Mismatch with ObjectId/UUID/binary key |
| `UUID` | Binary representation/ordering differences across drivers |
| `Instant` | Timezone, precision, server timestamp conversion |
| `BigDecimal` | Decimal precision/range |
| `long` | Overflow or numeric magnitude |
| `byte[]` | Binary handling and encoding |
| `List`/`Map` | Nested representation and ordering |
| Enum | Enum renames or unknown values |
| Optional/null | Missing field vs explicit null |
| Timestamp | Different source clocks and resolution |

### 30.1. MongoDB ObjectId

If `_id` stores an `ObjectId`, querying with a hex string does not automatically match:

```java
new Document("_id", "64...hex...")
```

because the BSON type differs. Use the proper codec/mapping for the ID type.

### 30.2. DynamoDB `AttributeValue`

DynamoDB has types such as `S`, `N`, `B`, and list/map/set/boolean/null. Some values are represented as strings in the SDK API, so serializers must enforce valid decimal/numeric precision.

### 30.3. Cassandra CQL Types

CQL partition keys, clustering columns, collections, and timestamp/UUID mappings depend on driver codecs. Do not coerce every Java DTO field into a String just to save code if it compromises correctness.

### 30.4. Schema Evolution

During rolling upgrades, old and new code may run concurrently:

```text
Writer v2 adds field
Reader v1 sees unknown field
```

The chosen codec/mapper needs policies for unknown fields, default values, and migrations.

## 31. Pagination and Streaming: SDK APIs Differ

| System | Common mechanisms |
| --- | --- |
| MongoDB | Cursor/batch size, sort/index, close cursor |
| Cassandra | Page size, paging state, row iterator |
| DynamoDB | `LastEvaluatedKey`, Query/Scan paginators |
| Elasticsearch/OpenSearch | `search_after`, PIT, scroll depending on purpose |
| Redis | SCAN cursor, stream/group APIs |
| Couchbase | Query row streaming/KV operations per SDK |
| Neo4j | Result cursor/stream, session transaction scope |

### 31.1. Do Not Load All Results by Default

Code such as:

```java
List<Order> all = queryEverything().toList();
```

can blow up the heap when a query returns millions of rows.

Inspect:

- Page size/fetch size.
- Buffer limits.
- Cursor lifecycle.
- Backpressure.
- Cancellation.
- Timeouts.
- Retries and duplicate pages.
- Snapshot/sort stability.

### 31.2. Cursors Have Different Natures

Redis SCAN is **not a snapshot traversal** by default; DynamoDB pagination has specific semantics regarding evaluated items and filters; search `search_after` needs a stable sort tuple.

Do not build a `nextPage()` interface assuming every backend guarantees no duplicates and no missing items while data mutates.

## 32. Topology: Standalone, Cluster, Proxy, and Multi-Region

A driver may need to know:

```text
Seed nodes
Replica set members
Data center/region
Cluster slots
Shard metadata
Leader/read replica routing
DNS SRV
Proxies
```

### 32.1. Local Endpoints Differ from Production

Local:

```text
127.0.0.1:27017
```

Production:

```text
private DNS endpoint + TLS + multi-node topology
```

An application may connect cleanly locally yet fail when the server returns internal node addresses that the client cannot route to.

### 32.2. Region Locality

Placing a client in Region A while the driver defaults to routing reads/coordination to Region B can increase latency, cost, and data sovereignty concerns.

Distinguish:

- Client region.
- Leader region.
- Replica placement.
- Consistency policy.
- Failover routing.
- Multi-region write conflict handling.

### 32.3. DNS Failover

An SDK may cache DNS/topology longer than expected. Test region failover/reconnects and verify that the driver version supports appropriate service discovery.

Do not treat `connect OK` at startup as a guarantee of failover behavior.

## 33. Verify Feature Support with Contract Tests

A "smoke test":

```text
Client starts
Ping succeeds
```

verifies only a fraction of transport and auth.

A fuller contract test suite for an Order application might include:

1. Connecting over TLS with production-like credentials.
2. Creating a document/item with the right schema.
3. Reading by primary key.
4. Conditional updates preserving invariants.
5. Paginating across multiple pages.
6. Queries/aggregations actually used in production.
7. Transactions or batch atomicity per requirements.
8. Retries after network timeouts.
9. Failover/leader changes.
10. Timestamp/decimal/UUID codecs.
11. Delete/TTL and read model visibility.
12. Cursor/session closure.
13. Concurrent writes causing conflicts.
14. Authentication rotation.
15. Reconnecting after idle periods.
16. Observability logs/traces leaking no secrets.

### 33.1. Test the Exact Version

A test container running the latest server does not prove compatibility with an older production server. A cloud emulator does not automatically mirror all semantics and limits of a managed service.

Maintain:

```text
Local unit tests
Integration tests on supported local server version
Staging tests on same managed mode/version as production
Feature-specific fault tests
Canary on production
```

### 33.2. Should You Build a Dedicated Feature Probe?

You can use a set of non-destructive queries or approved test fixtures to verify API support. Do not run risky write commands in production just because a client wants to "auto-discover capabilities" at startup.

## 34. Testing Across Multiple Versions

When an SDK must support multiple database versions, build a matrix:

| Test case | Older supported server | Current server | Managed compatible API |
| --- | --- | --- | --- |
| Connect/auth/TLS | Must pass | Must pass | Must pass |
| Basic CRUD | Pass | Pass | Pass |
| Conditional writes | Per feature contract | Per feature contract | Per mode |
| Bulk operations | Per API | Per API | Per mode |
| Pagination | Pass | Pass | Pass |
| Transactions | Yes/no per support | Yes/no | Yes/no |
| CDC/change stream | Yes/no | Yes/no | Yes/no |
| Retry/failover | Dedicated test | Dedicated test | Dedicated test |
| Codec/time/numeric | Pass | Pass | Pass |
| Security/credential rotation | Pass | Pass | Pass |

Never mark an untested cell green. If an API is unsupported, mark it **NOT_SUPPORTED** rather than **PASS**.

### 34.1. Test Both Backward and Forward

- **New driver + old server:** check minimum server support and negotiation.
- **Old driver + new server:** basic operations may work while missing new features or security fixes.
- **New driver + old framework:** compile/runtime conflicts.
- **Server upgrade + same driver:** behavior, protocol, or authorization may change.

## 35. Observability: Seeing What the Client Is Doing

Drivers/SDKs can expose metrics, events, or instrumentation hooks. Useful metrics:

| Metric | Purpose |
| --- | --- |
| Connection pool size/in-use/wait | Isolate pool bottlenecks |
| Connection creation/close | Churn, leaks |
| Request p50/p95/p99 | User experience and tail latency |
| Server execution vs client wait | Locate where time is spent |
| Retry attempts by reason | Retry storms |
| Throttled operations | Partition/service capacity |
| Cursor/stream count | Resource leaks |
| Failed TLS/auth attempts | Security/config issues |
| Topology changes/failover | Routing behavior |
| Request timeout count | Deadline misses |
| Operation outcome unknown | Ambiguous writes |
| Pagination pages per request | Fan-out/data volume |
| Bytes sent/received | Cost and amplification |
| Codec/serialization errors | Schema drift |
| Client version deployed | Investigating rolling upgrades |

Metric names depend on the SDK/instrumentation; systems do not literally emit the exact labels in this table.

### 35.1. Do Not Log Full Query Secrets

For instance, a query containing a tenant ID, email, access token, or PII. Driver debug logs can inadvertently expose them.

Before enabling verbose wire logging/profiling in production, check data classification, sampling, access controls, and retention.

### 35.2. What Should a Trace Span Contain?

A NoSQL span can record:

```text
db.system
db.operation.name
db.collection.name
peer.service
server.address
retry.count
error.type
```

Follow the OpenTelemetry semantic conventions version in use; avoid putting raw user IDs into high-cardinality tags.

### 35.3. Distinguish Driver Latency from Server Latency

If:

```text
Client latency p99 = 900 ms
Server execution p99 = 20 ms
Pool wait p99 = 800 ms
```

changing indexes or shard keys is not the first move; inspect pool sizing, concurrency, and retries.

## 36. Security and Multi-Tenancy

Choosing an SDK is not purely a performance decision.

### 36.1. Least Privilege

- Database users only have permissions on required tables/collections.
- Cloud roles only allow valid actions/resources.
- Read-only analytics services do not need delete rights.
- An outbox publisher does not need permission to modify the payment ledger.
- Tenant context is enforced server-side.

### 36.2. Do Not Trust Client-Supplied Tenant IDs

A method:

```java
repository.findByTenantId(userInputTenantId);
```

can leak data if the API does not validate ownership. Framework query derivation **does not automatically enforce tenant authorization**.

### 36.3. Managed Identity and Rotation

For cloud SDKs, prefer temporary credentials, workload identity, and the provider chain where infrastructure supports it. Ensure long-running services refresh tokens reliably.

### 36.4. Supply Chain Concerns

A heavily downloaded library is not automatically secure. Ensure:

- Source/release provenance.
- Signed artifacts/checksums if required by workflow.
- CVE assessment.
- License review.
- End-of-support tracking.
- SBOM and inventory.
- Update cadence and rollback readiness.
- Trusted repository mirrors/proxies.

## 37. Signs of a Wrong Driver Choice

| Symptom | Hypothesis | What to check |
| --- | --- | --- |
| `NoSuchMethodError` | JAR mismatch | Dependency tree/runtime classpath |
| `UnsupportedClassVersionError` | Runtime JDK too old | Bytecode level, runtime image |
| Unknown command/option | Unsupported by server/API | Compatibility matrix, feature probe |
| TLS handshake failure | CA/cipher/hostname/mTLS | Transport config, cert chain |
| Authentication failed | Mechanism/roles/credentials | Auth configuration, rotation |
| Connect local OK, cluster fails | Topology discovery/routing | SRV, node addresses, seed list |
| Query timeouts after deploy | Pool, routing, server plan | Metrics + execution plan |
| Async callback never runs | Missing subscribe/await | Reactive/future semantics |
| Application deadlocks/pins | Blocking on event loop | Thread dumps, scheduler |
| High p99 despite fast server | Connection wait/retries | Pool metrics, traces |
| Missing fields | Codec/schema mismatch | Serialized representation |
| Duplicate order after timeout | Non-idempotent retry | Operation IDs, write semantics |
| Redis multi-key CROSSSLOT | Different hash slots | Cluster/key design |
| Cassandra unavailable/local DC issue | Wrong DC/profile | Topology and CL |
| Search query feature fails | Client/server API mismatch | Endpoint/version release notes |
| DynamoDB filter too expensive | Wrong access pattern | Query vs Scan, read capacity |
| Throttling spikes after upgrade | Changed concurrency/retry defaults | SDK config and workload |
| Memory leak | Cursor/session/client lifecycle | Heap, resource counts |

This table helps generate hypotheses, not sufficient proof. Gather logs, metrics, and reproductions.

## 38. Sample Decision: Java Order Service and MongoDB

Requirements:

```text
JDK 17
Spring MVC
MongoDB replica set
CRUD and per-tenant aggregations
Transaction creating Order + outbox
500 RPS
P99 under defined SLO
```

### 38.1. Choice

- Compatible MongoDB synchronous driver or blocking Spring Data MongoDB.
- Connection pool sized for actual concurrency.
- Driver version within the server/JDK/framework compatibility matrix.
- Majority write concern or durability policy matching business needs.
- Transaction scoped only to Order + outbox within the DB.
- Operation ID idempotency for CreateOrder.
- Separate outbox publisher.

### 38.2. Why Not Jump to Reactive Immediately?

If the bottleneck is a database query plan or a missing index, a reactive driver will not scan fewer documents. With concurrency and p99 within budget, synchronous code can be simpler to maintain.

### 38.3. Things Still Requiring Testing

- Crash after DB commit / lost ACK.
- Transaction callback retries.
- Replica failover.
- Connection pool acquisition.
- TLS and credential rotation.
- Query sorts/indexes.
- BSON codecs and schema migrations.

## 39. Sample Decision: Redis Cache in WebFlux

Requirements:

```text
Spring WebFlux
Reactive request chain
Redis Cluster
Hot read keys
TTL and cache invalidation
```

### 39.1. Choice

- Compatible Spring Data Redis reactive adapter, typically backed by a reactive-capable client.
- Redis Cluster connection configured for proper topology.
- TLS, ACL, and timeouts.
- Key design avoiding CROSSSLOT when multi-key operations require co-location.
- Cache expiry/invalidation semantics aligned with the freshness contract.
- Request coalescing when hot keys expire.

### 39.2. Verification

- No `.block()` on the event loop.
- Proper subscription/cancellation in the reactive pipeline.
- Keyspace/slot discovery after failover.
- Connection reconnect and auth rotation.
- Cache stampede load testing.
- Redis does not become the authoritative source for stock/payments if consistency is insufficient.

## 40. Sample Decision: DynamoDB and Serverless Java

Requirements:

```text
Java service on managed compute
DynamoDB in a specific region
Get/Put/Query by partition key
Conditional reservation
Burst traffic
```

### 40.1. Choice

- AWS SDK for Java v2 matching the runtime and deployment.
- IAM role/workload identity, no hardcoded keys.
- Client reuse within the execution environment, avoiding creation per invocation when supported by the platform.
- Sync or async per concurrency model.
- Conditional writes with stable operation IDs.
- Retry budget and capacity/throttling metrics.

### 40.2. Mistakes to Avoid

- Using Scan + FilterExpression instead of a proper key Query.
- Assuming `consistentRead(true)` works on every GSI.
- Running a full table scan on every API request.
- Merging timeout and conditional conflict into the same retry branch.
- Assuming raising total capacity always fixes a hot partition.
- Failing to test SDK HTTP transport behavior during cold starts.

## 41. Sample Decision: Migrating Elasticsearch to OpenSearch

A team has an application using a typed Java client and wants to point the endpoint at a new system.

Do not simply change:

```text
https://old-search.example
->
https://new-search.example
```

and consider the migration complete.

Follow a checklist:

1. Confirm product/engine version and API compatibility.
2. Select the matching official client.
3. Compare query DSL, aggregations, templates, and mappings.
4. Compare authentication and TLS.
5. Compare index lifecycle/aliases and task APIs.
6. Compare sorting/pagination and consistency.
7. Test typed request/response decoding.
8. Test bulk indexing retries/idempotency.
9. Rebuild indexes and run CDC catch-up if required.
10. Canary search traffic; measure relevance and latency.
11. Keep a rollback plan and dual-read comparison where appropriate.

**Basic HTTP/JSON compatibility does not prove equivalent query behavior, ranking, and aggregations.**

## 42. Upgrading a Driver/SDK Step by Step

### Step 1 — Inventory Current State

```text
Driver artifact and version
Transitive transport/codec versions
JDK version
Framework version
Database product + server/API mode
Critical features used
TLS/auth configuration
Connection topology
Retry and timeout policies
```

### Step 2 — Read Official Compatibility and Migration Notes

Review minimum/maximum support, changed defaults, deprecations, security fixes, client config, and server capabilities.

### Step 3 — Pick a Verified Target

Do not upgrade the framework, server, driver, and schema in one change when they can be separated, as it obscures the root cause on failure.

### Step 4 — Run Static/Dependency Checks

Review BOM, classpath, duplicate classes, CVEs, licenses, and Java bytecode requirements.

### Step 5 — Run Contract Tests

CRUD, pagination, codecs, aggregations, transactions, timeouts, TLS, auth, and failover on a production-like deployment.

### Step 6 — Compare Retry/Consistency Behavior

A changed default retry policy can increase load or duplicate business effects if the app lacks idempotency.

### Step 7 — Stage with Realistic Simulated Traffic

Include realistic data distribution, hot partitions, large documents, and concurrency—not just a handful of test records.

### Step 8 — Canary

Roll out to a small percentage of instances and compare:

```text
Error rate
P95/P99
Pool wait
Retry amplification
DB read/write load
CPU/memory/GC
Business correctness
```

### Step 9 — Keep Rollback Ready

Preserve previous artifacts/configs for rapid redeployment. For new schemas or event protocols, maintain backward compatibility during rolling upgrades.

### Step 10 — Document the Support Matrix

Once verified, update the dependency inventory, runbooks, ADRs, and EOL/CVE tracking schedule.

## 43. Sample ADR for a Driver Selection Decision

You can write an Architecture Decision Record:

```markdown
# ADR: Java client for Order MongoDB

## Context
- Java runtime:
- Framework:
- Database product and API version:
- Required features:
- Topology and region:
- Security requirements:

## Options
1. MongoDB sync driver
2. MongoDB Reactive Streams driver
3. Spring Data MongoDB adapter

## Compatibility evidence
- Official matrix:
- Migration/release notes:
- Contract tests:
- Known unsupported features:

## Decision
- Chosen library and pinned version:
- Reasoning:
- BOM/dependency constraints:

## Operational configuration
- Pool/lifecycle:
- TLS/auth:
- Timeouts/retry:
- Read/write concern:
- Metrics/tracing:

## Risks
- Failover:
- Schema/codec:
- Framework upgrades:
- Managed compatibility gaps:

## Rollback
- Previous version:
- Deployment and validation plan:
```

An ADR does not have to be long, but it must state **version evidence and test verification**. If reviewers only see "using the latest version because it is popular," product/protocol justification is missing.

## 44. Condensed Decision Workflow

```mermaid
flowchart TD
    A["Identify database product / service mode"] --> B["Identify endpoint API and protocol"]
    B --> C["Record JDK + framework + execution model"]
    C --> D["List features actually required"]
    D --> E["Check official compatibility matrix and EOL"]
    E --> F{"Is there a supported client?"}
    F -->|No| G["Change API/client/feature or service design"]
    F -->|Yes| H["Choose appropriate sync/async/reactive"]
    H --> I["Pin BOM/dependencies and verify TLS/auth"]
    I --> J["Integration + fault + version tests"]
    J --> K{"Passes the full behavior contract?"}
    K -->|No| G
    K -->|Yes| L["Canary, observe, rollback plan"]
```

### 44.1. Comparison Table Template

| Criterion | Candidate A | Candidate B |
| --- | --- | --- |
| Official support | Yes/no, scope | Yes/no, scope |
| Java version | Compatible? | Compatible? |
| Server API range | Documented? | Documented? |
| Required features | Pass/fail | Pass/fail |
| Framework integration | Easy/hard | Easy/hard |
| Sync/async behavior | Per workload | Per workload |
| Security/auth/TLS | Pass/fail | Pass/fail |
| Retry/consistency | Suitable? | Suitable? |
| CVE/EOL posture | Risk | Risk |
| Operations/support | Who owns it? | Who owns it? |
| Contract test | Result | Result |

What matters is not "counting checkmarks," but **eliminating candidates that violate a mandatory requirement**, such as needing transactions when the backend API does not support them.

## 45. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "NoSQL has a universal driver." | Each product/API/protocol has its own client |
| "Same document model means the same driver works." | Firestore does not automatically speak the MongoDB wire protocol |
| "Service name contains MongoDB, so every MongoDB feature works." | Compatibility layers have feature subsets |
| "Ping succeeds means the application is compatible." | Real features and semantics must be tested |
| "Latest driver always works best with old servers." | Minimum server/API support can change |
| "Semantic versioning guarantees wire compatibility." | Consult docs and compatibility matrices |
| "Spring Data makes every database identical." | Abstractions do not change storage semantics |
| "Reactive drivers are always faster than sync." | Depends on the whole pipeline and workload |
| "Async clients avoid all timeouts." | Servers still have capacity limits and deadlines |
| "Virtual threads replace async drivers in every case." | Transport, pool, and backend limits still apply |
| "Creating a client per request is safer." | Causes connection churn and pool pressure |
| "Every client object is thread-safe." | Sessions, connections, and cursors have distinct contracts |
| "Swapping Elastic→OpenSearch endpoint is enough." | API/client versions, mappings, and behavior differ |
| "Redis Cluster = standalone Redis with more IPs." | Slots, redirects, and multi-key limits apply |
| "DynamoDB is SQL over JDBC." | Distinct service API and access-pattern model |
| "DynamoDB GSIs have strong reads like the base table." | GSIs are eventually consistent |
| "Cassandra driver discovers every DC from one localhost." | Topology/local DC must be configured properly |
| "BOMs are unnecessary because Maven picks the latest." | Dependency mediation can choose unwanted versions |
| "Compiling is enough to confirm compatibility." | Runtime, classpath, TLS, and features can still fail |
| "Disabling TLS verification fixes connections." | Introduces security vulnerabilities |
| "Retrying on timeout is safe for all writes." | The write may have already committed |
| "SDK transaction support includes the message broker." | Transactions have specific engine boundaries |
| "With a cache driver, the source needs no indexes." | Caches do not replace query/storage design |
| "Passing on an emulator means passing in production." | Emulators can differ from managed services |
| "Same API version means identical error mapping." | Managed gateways can differ |
| "Increasing pool size always raises throughput." | Can overload the backend |
| "Adding more nodes fixes hot keys." | A single item/partition can still bottleneck |
| "Logging the full connection URI helps debugging." | Can leak credentials |
| "One smoke test is enough for a release." | Compatibility contracts and fault tests are required |

## 46. Implementation Checklist

Before approving a Java driver/SDK for NoSQL, confirm:

- **Have the exact database product and endpoint API been identified?**
- **Which protocol, version, and capabilities does the endpoint expose?**
- **Is the driver vendor-supported for that server/mode?**
- **Does the JDK runtime meet minimum requirements?**
- **Does the framework/BOM support the chosen driver generation?**
- **Are multiple major versions mixed on the classpath?**
- **Have the dependency tree and final artifact been inspected?**
- **Are there unresolved CVE/EOL/license issues?**
- **Do critical features have contract tests?**
- **Are TLS/hostname/cert/auth enabled properly without leaking secrets?**
- **Are region, topology, DNS, proxy, and local DC configured properly?**
- **Are client/pool lifecycles and thread safety clear?**
- **Does the blocking/async/reactive style match the framework?**
- **Are timeout/connection wait/retry budgets defined?**
- **Do write retries handle idempotency and unknown outcomes?**
- **Are consistency/transaction/read-replica semantics well understood?**
- **Have BSON/CQL/JSON/UUID/Decimal/Instant mappings been tested?**
- **Do pagination/cursors/streams bound memory and close resources?**
- **Have cluster failover/reconnect/credential rotation been tested?**
- **Does telemetry capture pool wait, retries, error reasons, and p99?**
- **Does deployment rollout include canary and rollback plans?**
- **Are the ADR and support matrix documented with exact versions?**

## 47. Practice Exercises

### Exercise 1 — Choose Client by Protocol

A managed document service exposes a proprietary HTTP/JSON endpoint and does not advertise the MongoDB wire protocol.

**Question:** Should you choose the MongoDB Java Driver simply because the data is document-shaped?

**Hint:** No. Choose the SDK/HTTP API matching the endpoint.

### Exercise 2 — Mongo-Compatible Service

`ping`, `find`, and `insert` succeed; transactions are rejected.

**Question:** Is this a library bug or a compatibility gap that needs verification?

**Hint:** Check the API compatibility mode and transaction support rather than inferring from ping.

### Exercise 3 — JDK Mismatch

The app compiles on JDK 21, but production JRE 11 throws `UnsupportedClassVersionError`.

**Question:** What should you check?

**Hint:** Java bytecode level of the app and driver/dependencies, runtime image, and toolchain.

### Exercise 4 — Binary Dependency Mismatch

After upgrading the driver, the application throws `NoSuchMethodError` in Netty.

**Question:** Should you replace the database server?

**Hint:** Inspect the dependency tree, BOM, and packaged runtime classpath first.

### Exercise 5 — Mongo Sync or Reactive?

A Spring MVC application uses blocking repositories and meets its SLO.

**Question:** Is migrating to the reactive driver mandatory?

**Hint:** No. Weigh workload and complexity; measure bottlenecks first.

### Exercise 6 — WebFlux `.block()`

A team uses the reactive driver, yet every controller calls `.block()` directly on the event loop.

**Question:** What is the risk?

**Hint:** Blocking the event loop, losing non-blocking benefits, and potentially causing latency spikes.

### Exercise 7 — Cassandra Local DC

The cluster has DC1/DC2. The driver selects DC2 even though the API runs near DC1.

**Question:** What could be affected?

**Hint:** WAN latency/cost, consistency routing, and timeouts; configure local DC/load balancing.

### Exercise 8 — Cassandra-Compatible Endpoint

A managed service accepts CQL but does not support certain LWT/DDL statements.

**Question:** Is picking the Cassandra driver sufficient?

**Hint:** No. Verify the feature subset and protocol/auth behavior.

### Exercise 9 — Redis Cluster

Jedis/Lettuce connects fine to standalone, but Redis Cluster returns `CROSSSLOT`.

**Question:** Is the server broken?

**Hint:** Check hash slots, multi-key semantics, and cluster client configuration.

### Exercise 10 — Redis Blocking Commands

A service uses the same connection for regular GETs and long blocking pops.

**Question:** What problem can occur?

**Hint:** Head-of-line blocking; separate connections/lifecycles are needed.

### Exercise 11 — DynamoDB Strong Read

The application sets `consistentRead=true` on a GSI query and gets an error.

**Question:** Why?

**Hint:** GSIs do not support strongly consistent reads in the standard API.

### Exercise 12 — DynamoDB Scan

A team chose the right SDK, yet the API runs Scan+Filter on every request.

**Question:** Will a newer driver automatically fix performance?

**Hint:** No. It requires partition-key Queries, GSIs, or a dedicated read model.

### Exercise 13 — AWS Credential Chain

Local runs succeed using a personal profile, while production has no access keys in environment variables.

**Question:** What needs to be done?

**Hint:** Provision a workload identity/IAM role with least privilege and test the provider chain.

### Exercise 14 — Elasticsearch vs OpenSearch

An older typed Elasticsearch client is pointed at a new OpenSearch cluster.

**Question:** What points must be verified?

**Hint:** Product-specific client, API versions, query models, security, mappings, and feature tests.

### Exercise 15 — Couchbase SDK

KV GetItem works, but a SQL++ query fails due to a missing index/permission.

**Question:** Does that prove the Java SDK is incompatible?

**Hint:** No; check the query service, indexes, and RBAC.

### Exercise 16 — Neo4j Routing

The application uses a single-instance URI while production runs cluster routing.

**Question:** What is the risk?

**Hint:** Failure to route properly to leaders/read replicas or handle failover; check URI scheme and driver support.

### Exercise 17 — URI and TLS

`mongodb+srv` fails in production whereas `mongodb://localhost` runs locally.

**Question:** What needs checking?

**Hint:** DNS SRV/TXT, network/proxy, TLS CA, hostname, URI options.

### Exercise 18 — Client Per Request

A service creates a `DynamoDbClient` inside every HTTP request.

**Question:** What issues might appear?

**Hint:** HTTP connection churn, cold setup overhead, threads/buffers, GC/latency; reuse the client.

### Exercise 19 — Session Thread Safety

A team shares one transaction session across 100 concurrent requests.

**Question:** Can you assume it is thread-safe because `Client` is thread-safe?

**Hint:** No. Check the specific thread-safety contract of sessions/transactions.

### Exercise 20 — Timeout and Retry

The driver times out after sending a conditional write; the API generates a new request ID for the retry.

**Question:** What is the risk?

**Hint:** The original write may have already committed; retries must preserve operation identity.

### Exercise 21 — `Instant` Serialization

Java writes timestamps with nanosecond resolution, while the DB stores milliseconds.

**Question:** Can every digit round-trip accurately?

**Hint:** No, if storage truncates precision; test mapping and comparisons.

### Exercise 22 — Emulator

DynamoDB Local tests pass; production throttles on a hot key.

**Question:** Why are local tests insufficient?

**Hint:** Managed capacity/partition throttling and topology differ from the emulator.

### Exercise 23 — Gradle Version Conflict

The build has two dependencies pulling two versions of `netty-common`.

**Question:** How do you trace which version was selected?

**Hint:** `dependencies`, `dependencyInsight`, BOM/constraints, and `runtimeClasspath`.

### Exercise 24 — Testing Latest Server Only

CI only tests the latest MongoDB version, while production runs an older supported version.

**Question:** Is that sufficient?

**Hint:** No; test the exact target version/capabilities and migration path.

### Exercise 25 — Security

To get past a TLS error, a developer enables trust-all certificates.

**Question:** Should this go to production?

**Hint:** No. Fix CA/hostname/mTLS/cipher configuration properly.

### Exercise 26 — Canaries

An SDK upgrade succeeds in staging, yet production p99 rises and DB QPS increases.

**Question:** What should you investigate?

**Hint:** Changed retry defaults, concurrency/pool settings, timeouts, query behavior, traces.

### Exercise 27 — Managed API Mismatch

A service named Cosmos DB offers a native NoSQL API and a MongoDB-compatible API.

**Question:** Can you use the same Java SDK for both?

**Hint:** Not automatically; choose the client matching the endpoint API/mode.

### Exercise 28 — Pagination

Both a MongoDB cursor and DynamoDB `LastEvaluatedKey` return pages of data.

**Question:** Can both be treated as identical snapshot cursors?

**Hint:** No; semantics differ, requiring separate consistency and pagination contracts.

### Exercise 29 — ADR

A team picked a library because it has many GitHub stars.

**Question:** What is missing from the ADR?

**Hint:** Support matrix, protocol/API, server version, JDK/framework, security, feature tests, rollback plan.

### Exercise 30 — Real-World Design

A Java application needs MongoDB for Orders, Redis Cluster for caching, DynamoDB for user preferences, and OpenSearch for search.

**Question:** Propose the SDK/driver, lifecycle, sync/async choice, secrets/TLS, consistency, retry, and test plan for each.

**Hint:** Choose official libraries per API; use one client/pool per backend, idempotent writes, a slot-aware Redis client, DynamoDB SDK v2, eventual and versioned projections for the search index, BOM/dependency tests, and staging/canary validation.

## 48. Conclusion

**Choosing a Java driver/SDK for NoSQL is a multi-layer compatibility decision, not just searching for a dependency whose name matches the database.** Before deciding, you must identify the **real product and API endpoint**, wire protocol/feature level, JDK/framework, runtime style, topology, TLS/auth, and the transaction/consistency guarantees the application requires.

MongoDB, Cassandra, Redis, DynamoDB, Elasticsearch/OpenSearch, Couchbase, Neo4j, and managed services each have **distinct client libraries, pagination models, retries, security mechanisms, and semantics**. A passing `ping` or a working CRUD demo does not guarantee aggregations, failover, change streams, or idempotent business writes will behave properly. Beyond the driver version, you must also inspect BOMs, transitive dependencies, and the actual runtime artifact.

A durable process is to **build a compatibility matrix from official docs, pin dependencies, test feature-specific contracts against the matching deployment, manage client lifecycles properly, configure security and retries deliberately, monitor errors in canary rollouts, and always keep a rollback path**. Picking the right library lets Java connect to NoSQL; understanding the **protocol, versions, and behavioral guarantees** is what keeps the application running safely.
