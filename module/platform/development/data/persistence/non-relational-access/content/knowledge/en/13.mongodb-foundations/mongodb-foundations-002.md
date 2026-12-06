# Initializing `MongoClient` and Obtaining `MongoDatabase` and `MongoCollection`

## 1. Context: Three Java Objects, Three Distinct Roles

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn to access NoSQL storage models including document, key-value, wide-column, and graph; **MongoDB** represents the document database model. The **MongoDB Foundations** chapter starts with an operation that looks deceptively simple: **initializing <code>MongoClient</code>, obtaining <code>MongoDatabase</code>, and obtaining <code>MongoCollection</code>**.

Here is the most basic snippet using the **MongoDB Java Sync Driver**:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

try (MongoClient client =
        MongoClients.create("mongodb://localhost:27017")) {

    MongoDatabase database = client.getDatabase("shop");
    MongoCollection<Document> orders =
            database.getCollection("orders");

    Document pong = database.runCommand(new Document("ping", 1));
    System.out.println(pong.toJson());
    System.out.println(orders.getNamespace().getFullName());
}
~~~

This program involves three key objects:

| Object | Role | Should it be recreated per HTTP request? |
|---|---|---|
| <code>MongoClient</code> | Entry point to a MongoDB deployment; manages configuration, topology monitoring, and connection pools | **No**; typically created once for the application lifecycle |
| <code>MongoDatabase</code> | Handle representing a database by name, used to obtain collections or execute database commands | Typically reused or obtained from the client; not a new connection |
| <code>MongoCollection&lt;T&gt;</code> | Handle representing a collection, document type, and access options | Typically reused; does not create a separate pool |

The snippet uses <code>try-with-resources</code> to close the client in a short-lived program. In an HTTP server, rather than closing the client after every operation, the application typically **retains a single client and closes it on shutdown**.

### Learning Objectives

After this lesson, you will be able to:

1. Install and import the correct Java Sync Driver instead of mixing sync, reactive, or legacy APIs.
2. Understand MongoDB URIs, authentication credentials, TLS, database names, and client creation.
3. Distinguish a **handle** from an **established network connection**.
4. Structure client lifecycle and connection pooling for multi-request applications.
5. Obtain <code>MongoDatabase</code> and <code>MongoCollection&lt;Document&gt;</code> with the right types.
6. Know when to use <code>Document</code> and when to register a POJO codec.
7. Verify connectivity with an actual operation such as <code>ping</code> rather than treating <code>getDatabase()</code> as a health check.
8. Configure timeouts, permissions, and basic error handling.
9. Write integration tests verifying real reads and writes against MongoDB.

## 2. Relationship Model Among Client, Database, and Collection

~~~mermaid
flowchart TD
    A["Java application"] --> B["MongoClient<br/>thread-safe, connection pools"]
    B --> C["MongoDatabase: shop"]
    C --> D["MongoCollection<Document>: orders"]
    C --> E["MongoCollection<Document>: customers"]
    B --> F["MongoDatabase: audit"]
    F --> G["MongoCollection<Document>: events"]
    B -.-> H["MongoDB deployment<br/>standalone / replica set / sharded cluster"]
~~~

<code>MongoClient</code> represents a **MongoDB deployment**, not a single TCP socket. In practice, the driver maintains connections per server/topology to serve commands while managing one or more connection pools according to configuration.

One client can provide many database handles. Each database handle can provide many collection handles. These handles carry **configuration context and target names**—they do not mean a database has already been opened on the server.

### 2.1. A Useful Mental Model

~~~text
MongoClient
  ├── Connection settings
  ├── Authentication / TLS / topology
  ├── Monitoring and connection pools
  ├── MongoDatabase("shop")
  │     ├── MongoCollection<Document>("orders")
  │     └── MongoCollection<Document>("customers")
  └── MongoDatabase("audit")
        └── MongoCollection<Document>("events")
~~~

A common design mistake is treating each object as a physical connection:

~~~java
// Wrong mental model: calling getDatabase does not "open a new socket".
MongoDatabase shop = client.getDatabase("shop");
MongoCollection<Document> orders = shop.getCollection("orders");
~~~

These calls only obtain handles. Actual connections are managed by the driver when an operation needs to communicate with the server.

### 2.2. A Client Is Not a Transaction Session

A shared <code>MongoClient</code> **does not automatically turn all queries into a single transaction**. If you need transactions, you must create a <code>ClientSession</code> and pass that session properly to the operations in the transaction. This lesson focuses on establishing the initial access path; transactions are an additional mechanism with specific deployment requirements.

## 3. Choosing the Right MongoDB Java Driver and Dependency

MongoDB offers several Java API options. Throughout this lesson, examples use the **MongoDB Java Sync Driver 5.x series** in the <code>com.mongodb.client</code> package.

| Option | Characteristics | When to Use |
|---|---|---|
| **Sync Driver** | Operations like <code>find()</code> and <code>insertOne()</code> block for results via synchronous API | Synchronous Java services, batch jobs, CLI tools, traditional worker threads |
| Reactive Streams Driver | Publishers and asynchronous execution following Reactive Streams | Applications using reactive pipelines with backpressure |
| Spring Data MongoDB | Repository/template abstraction, bean management, and integrated utilities | Spring projects adopting this abstraction |
| Legacy MongoDB Java API | Older class/method names | Only when maintaining legacy systems with an upgrade plan |

Do not mix a <code>com.mongodb.client.MongoClient</code> with a <code>com.mongodb.reactivestreams.client.MongoCollection</code>. The two APIs have different return types and execution models.

### 3.1. Maven

~~~xml
<dependencies>
    <dependency>
        <groupId>org.mongodb</groupId>
        <artifactId>mongodb-driver-sync</artifactId>
        <version>5.3.1</version>
    </dependency>
</dependencies>
~~~

The version above is an **illustrative example from the 5.x line**, not a claim of the latest release. In real projects, choose a supported version aligned with your project's dependency management/BOM and verify compatibility with your MongoDB server and JDK.

If using Spring Boot, check transitively managed dependencies before pinning versions manually to avoid conflicting BSON/driver versions on the classpath.

### 3.2. Gradle

~~~groovy
dependencies {
    implementation 'org.mongodb:mongodb-driver-sync:5.3.1'
}
~~~

You only need one build tool. Some projects use a version catalog or dependency management instead of declaring versions directly.

### 3.3. Standard Imports

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
~~~

Specifically, <code>MongoClients</code> (plural) is the **factory** with <code>create(...)</code> methods; <code>MongoClient</code> (singular) is the interface/handle that the application holds, uses, and closes.

## 4. Preparing MongoDB Before Running Java

You need an accessible MongoDB deployment, such as:

- MongoDB on a development machine listening on <code>localhost:27017</code>.
- MongoDB in Docker or Kubernetes, at an address reachable from the application's network.
- A MongoDB replica set or sharded deployment.
- MongoDB Atlas or a driver-compatible managed service.

Never assume every deployment uses the same host, port, authentication database, or TLS configuration. A URI that works from the host terminal may **fail from inside an application container** because <code>localhost</code> inside the container points to the container itself.

### 4.1. Basic Connection String

~~~text
mongodb://localhost:27017
~~~

This URI suits a **learning environment** with local MongoDB allowing such connections. It does not automatically enable authentication, TLS, or remote cluster discovery.

Example URI with fuller connection details:

~~~text
mongodb://app_reader:REDACTED@mongo.example.internal:27017/shop?authSource=admin&tls=true
~~~

In this example, <code>REDACTED</code> is only a placeholder; never use it as a real password. <code>shop</code> in the URI path plays a role in the default database / authentication setup per connection string semantics; <code>authSource=admin</code> specifies the database storing credentials, **not that data queries must target admin**.

For deployments using DNS SRV:

~~~text
mongodb+srv://app_user:REDACTED@cluster.example.mongodb.net/shop
~~~

The <code>mongodb+srv</code> syntax performs DNS SRV/TXT lookups and enables TLS defaults appropriate for that URI scheme unless explicitly overridden. Verify DNS, network allowlists, CA trust, authentication, and infrastructure security.

### 4.2. Never Hardcode Passwords in Source Code

One design approach is reading the URI from an environment variable:

~~~java
String uri = System.getenv("MONGODB_URI");

if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("MONGODB_URI is required");
}

MongoClient client = MongoClients.create(uri);
~~~

In production, use a secret manager or equivalent secure configuration mechanism; never print full connection strings containing credentials in uncontrolled logs or exception messages. If a username or password contains special URI characters, percent-encode them according to URI rules. Avoid manual string concatenation of usernames/passwords without proper escaping.

## 5. Simplest Way to Create `MongoClient`

Basic factory API:

~~~java
MongoClient client = MongoClients.create(
        "mongodb://localhost:27017");
~~~

From the connection string, the driver parses seed hosts, authentication method, TLS options, replica-set discovery, and related settings to create the client. Constructing the object does not mean the driver has already completed a successful command exchange with the server.

### 5.1. Use `MongoClientSettings` When Fine-Grained Control Is Needed

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

ConnectionString connectionString =
        new ConnectionString(System.getenv("MONGODB_URI"));

MongoClientSettings settings = MongoClientSettings.builder()
        .applyConnectionString(connectionString)
        .build();

MongoClient client = MongoClients.create(settings);
~~~

<code>MongoClientSettings</code> is appropriate when you need controlled customization of timeouts, pools, codec registries, retry policies, or listeners.

### 5.2. Do Not Create a Client Per Request

Anti-pattern:

~~~java
// ANTI-PATTERN: new connections/pool created on every request.
OrderView findOrder(String id) {
    try (MongoClient client =
            MongoClients.create(System.getenv("MONGODB_URI"))) {
        MongoDatabase db = client.getDatabase("shop");
        // Read data and return.
        // ...
    }
}
~~~

This incurs repeated topology discovery, authentication, pool creation, and socket setup costs as load increases. High concurrency can also open more connections than the server can handle.

The proper design is to use a **singleton client tied to the application lifecycle**, inject handles into repositories, and close the client on application shutdown.

## 6. Obtaining `MongoDatabase`

Once you have a <code>MongoClient</code>:

~~~java
MongoDatabase shopDb = client.getDatabase("shop");
~~~

This returns a named database handle. You can inspect it:

~~~java
String databaseName = shopDb.getName();
System.out.println(databaseName); // shop
~~~

### 6.1. `getDatabase` Is Not `CREATE DATABASE`

In MongoDB, databases and collections are typically created physically upon a qualifying write operation or an explicit creation command. <code>client.getDatabase("shop")</code> **does not prove that the `shop` database exists on the server**.

Likewise, MongoDB does not require the Java driver to hold a "dedicated connection for shop." The client uses its shared topology/pools to execute operations on database handles.

### 6.2. Do Not Treat the URI Path and `getDatabase` as the Same Action

You can read the database declared in the connection string:

~~~java
ConnectionString cs =
        new ConnectionString(System.getenv("MONGODB_URI"));

String databaseFromUri = cs.getDatabase();
// May be null if the URI does not specify a database.
~~~

Applications still typically specify the **target data database** explicitly via <code>getDatabase("shop")</code> or a configuration setting like <code>MONGODB_DATABASE</code>. Specifying <code>authSource</code> does not alter the chosen <code>MongoDatabase</code> object.

### 6.3. Database Names Are Configuration Data

Do not accept an arbitrary database name from an HTTP request and pass it directly to <code>getDatabase(requestParameter)</code> unless your architecture includes strict multi-tenancy and authorization controls. Creating a handle by name is easy, but enforcing permissions, tenant isolation, quotas, backups, and metadata management are separate responsibilities.

## 7. Obtaining `MongoCollection<Document>`

~~~java
MongoCollection<Document> orders =
        shopDb.getCollection("orders");
~~~

When using <code>Document</code>, each document is a BSON/JSON-like structure with typed fields. For example:

~~~java
Document order = new Document("_id", "ord-1001")
        .append("customerId", "cust-01")
        .append("status", "CREATED")
        .append("totalCents", 259000L);
~~~

<code>MongoCollection&lt;Document&gt;</code> provides operations such as <code>insertOne</code>, <code>find</code>, <code>updateOne</code>, and <code>deleteOne</code> against the target collection.

### 7.1. `getCollection` Also Does Not Create the Collection on the Server

~~~java
MongoCollection<Document> events =
        shopDb.getCollection("events");

System.out.println(events.getNamespace().getFullName());
// shop.events
~~~

<code>getNamespace()</code> returns the target name configured in the handle. No network call occurs, so it cannot verify whether the collection exists or whether the user has access privileges. To confirm the database can serve operations, you must send a command or query.

### 7.2. Collection Handles Carry Operation-Level Settings

You can derive a differently configured handle:

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;

MongoCollection<Document> importantOrders = shopDb
        .getCollection("orders")
        .withReadPreference(ReadPreference.primary())
        .withReadConcern(ReadConcern.MAJORITY)
        .withWriteConcern(WriteConcern.MAJORITY);
~~~

<code>withReadPreference</code>, <code>withReadConcern</code>, and <code>withWriteConcern</code> return a **reconfigured handle**; they do not open a transaction or change server-wide settings for other users.

Do not pick stricter or weaker consistency levels merely from the example above: analyze fault tolerance, latency, replication, and business requirements per use case.

## 8. When Does the Driver Actually Open Connections and Send Commands?

The crucial distinction:

~~~text
MongoClients.create(uri)
        |
        v
    MongoClient handle
        |
        +-- getDatabase("shop")  -> MongoDatabase handle
                                  |
                                  +-- getCollection("orders")
                                        -> MongoCollection handle
        |
        +-- runCommand({"ping": 1})
              -> select server, acquire connection,
                 communicate over network, receive result or error
~~~

The driver may start topology monitoring and background connections after the client is created, but **creating a client or handle must not be treated as a successful connection**. When a real operation runs, the driver selects an eligible server and exchanges data over a connection.

### 8.1. Checking with `ping`

~~~java
import org.bson.Document;

Document result = shopDb.runCommand(
        new Document("ping", 1));

System.out.println(result.toJson());
~~~

<code>ping</code> is a basic check for connectivity, authentication, and server availability. It does not prove the user has write permissions on <code>orders</code>, that indexes exist, that desired write concerns can be satisfied, or that all replicas are healthy.

### 8.2. Errors That May Only Surface During Operations

Real-world failure modes include:

- Invalid DNS/seed host; server unreachable.
- TLS handshake failure or untrusted CA.
- Bad authentication credentials or missing read/write privileges.
- Replica set name/topology mismatch.
- Server selection timeout because the driver cannot find an eligible server.
- Exhausted connection pool or excessive concurrent requests.
- Slow operations caused by server load, network issues, missing indexes, or lock/resource contention.

Therefore, a <code>ping</code> preflight check is useful but does not replace **functional health checks** aligned with critical operations.

## 9. Configuring Connection Pools and Timeouts in `MongoClientSettings`

The MongoDB Java Driver manages connection pooling; applications **should not manually manage per-collection sockets**. Common settings:

| Group | Parameter | Meaning |
|---|---|---|
| Pool | <code>maxSize</code> | Maximum connections in the pool per server per driver mechanics |
| Pool | <code>minSize</code> | Target minimum connections maintained per pool policy |
| Pool | <code>maxWaitTime</code> | Maximum wait when checking out a connection from an exhausted pool |
| Cluster | <code>serverSelectionTimeout</code> | Maximum wait to find a server matching read/write criteria |
| Socket | <code>connectTimeout</code> | Limit for establishing a network connection to a server |
| Socket | <code>readTimeout</code> | Limit for waiting to read socket data where applicable |
| Operation | <code>maxTimeMS</code> | Server-side execution time limit for supported operations |
| Request | End-to-end deadline | Overall service budget managed by the application, not automatically equal to any single driver parameter |

These parameters interact across **different phases**. For instance, server selection timeout does not mean a query must return within that duration; pool wait is not TCP connect time; server-side <code>maxTimeMS</code> does not cover Java HTTP serialization work.

### 9.1. Bounded Configuration Example

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

import java.util.concurrent.TimeUnit;

ConnectionString cs =
        new ConnectionString(System.getenv("MONGODB_URI"));

MongoClientSettings settings = MongoClientSettings.builder()
        .applyConnectionString(cs)
        .applyToConnectionPoolSettings(pool -> pool
                .maxSize(50)
                .minSize(0)
                .maxWaitTime(2, TimeUnit.SECONDS))
        .applyToClusterSettings(cluster -> cluster
                .serverSelectionTimeout(5, TimeUnit.SECONDS))
        .applyToSocketSettings(socket -> socket
                .connectTimeout(3, TimeUnit.SECONDS))
        .build();

MongoClient client = MongoClients.create(settings);
~~~

These are **illustrative values**, not universal production recommendations. Measure load, latency, concurrency, MongoDB server connection limits, workload patterns, and the number of Java instances.

Settings applied **after** <code>applyConnectionString</code> can override matching options declared in the URI per driver builder semantics. Maintain **a single intentional source of configuration** instead of scattering overrides across both URIs and code.

### 9.2. Why `maxSize` Should Not Be Huge

If 20 service instances each maintain a pool of up to 100 connections per server in the topology, total connection demand becomes enormous. Large pools increase potential concurrency but can also saturate server CPU/I/O, lengthen database queues, and worsen tail latency.

The goal is **overall system capacity**, not giving every client as many connections as possible. Use checkout wait metrics, pool saturation, query latency, server connection counts, and JVM pressure to tune sizes.

### 9.3. One `MongoClient` May Have Multiple Pools

In a replica set or sharded deployment, the driver manages connections to multiple servers as needed. Therefore, never interpret <code>maxSize(50)</code> as "at most 50 sockets across the entire application regardless of topology." Account for the number of servers, monitoring connections, client processes, and other connection types.

## 10. Proper `MongoClient` Lifecycle Design for Java Applications

A core rule: <code>MongoClient</code> is designed to be thread-safe and shared. Create it once, inject it or its handles into repositories, and close it once when the application shuts down.

### 10.1. Composition Root with `AutoCloseable`

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

import java.util.Objects;
import java.util.concurrent.TimeUnit;

public final class MongoRuntime implements AutoCloseable {
    private final MongoClient client;
    private final MongoDatabase database;
    private final MongoCollection<Document> orders;

    private MongoRuntime(
            MongoClient client,
            MongoDatabase database,
            MongoCollection<Document> orders) {
        this.client = client;
        this.database = database;
        this.orders = orders;
    }

    public static MongoRuntime fromEnvironment() {
        String uri = requireEnv("MONGODB_URI");
        String databaseName = requireEnv("MONGODB_DATABASE");

        MongoClientSettings settings = MongoClientSettings.builder()
                .applyConnectionString(new ConnectionString(uri))
                .applyToConnectionPoolSettings(pool ->
                        pool.maxSize(50)
                            .maxWaitTime(2, TimeUnit.SECONDS))
                .applyToClusterSettings(cluster ->
                        cluster.serverSelectionTimeout(
                                5, TimeUnit.SECONDS))
                .build();

        MongoClient client = MongoClients.create(settings);
        try {
            MongoDatabase database =
                    client.getDatabase(databaseName);

            // Real network operation: fail fast on startup.
            database.runCommand(new Document("ping", 1));

            return new MongoRuntime(
                    client,
                    database,
                    database.getCollection("orders"));
        } catch (RuntimeException failure) {
            client.close();
            throw failure;
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(name + " is required");
        }
        return value;
    }

    public MongoDatabase database() {
        return database;
    }

    public MongoCollection<Document> orders() {
        return orders;
    }

    @Override
    public void close() {
        client.close();
    }
}
~~~

In this example, <code>MongoRuntime</code> owns the client and is closed via a **shutdown hook or application lifecycle manager**. Never invoke <code>MongoRuntime.fromEnvironment()</code> per request. In Spring, register <code>MongoClient</code> as a singleton bean with proper lifecycle/close management.

A short CLI program could look like:

~~~java
public class MongoCli {
    public static void main(String[] args) {
        try (MongoRuntime mongo = MongoRuntime.fromEnvironment()) {
            System.out.println(
                    mongo.orders().getNamespace().getFullName());
        }
    }
}
~~~

Seeing <code>getNamespace()</code> print the expected name does not replace <code>ping</code>; here <code>MongoRuntime.fromEnvironment()</code> already ran ping before returning.

### 10.2. Separating Configuration and Repositories

~~~mermaid
flowchart TD
    C["App startup / DI container"] --> M["MongoClient singleton"]
    M --> D["MongoDatabase: shop"]
    D --> O["OrdersRepository"]
    D --> U["CustomersRepository"]
    O --> S["OrdersService"]
    U --> S
    S --> H["HTTP handlers / jobs"]
~~~

Repositories only receive pre-configured collection/database handles; they do not open clients, read secrets directly, or close pools. This separation simplifies testing and connection management.

### 10.3. Lazy Initialization or Ping at Startup?

There are two policies:

| Policy | Benefits | Risks / Decisions Needed |
|---|---|---|
| **Fail fast**: ping at startup | Detects invalid URI/auth/network before serving traffic | If the database is temporarily unavailable, the service may fail to start |
| **Lazy operation**: no ping | Startup is less coupled to immediate database availability | First failure surfaces when a user sends a request |

In Kubernetes or systems with readiness probes, separate liveness from readiness. Do not let a transient database outage cause unnecessary liveness restart loops; readiness can report that MongoDB-dependent queries cannot yet be served. Explicitly define behavior if MongoDB drops after startup rather than checking only once.

## 11. Minimal Reads and Writes to Prove a Collection Handle Works

Once you have a collection handle:

~~~java
MongoCollection<Document> orders =
        mongoRuntime.orders();
~~~

### 11.1. Inserting a Document

~~~java
import org.bson.Document;
import java.util.Date;

Document order = new Document("_id", "ord-1001")
        .append("customerId", "cust-01")
        .append("status", "CREATED")
        .append("totalCents", 259000L)
        .append("createdAt", new Date());

orders.insertOne(order);
~~~

In MongoDB, <code>_id</code> must be unique in the collection; re-running the insert with the same ID does not automatically become idempotent. It may throw a duplicate-key error. When an API supports retries, design an operation ID or appropriate upsert/conditional update instead of swallowing exceptions and claiming success.

### 11.2. Finding by `_id`

~~~java
import com.mongodb.client.model.Filters;
import org.bson.Document;

Document found = orders.find(
        Filters.eq("_id", "ord-1001")).first();

if (found == null) {
    System.out.println("Order does not exist");
} else {
    System.out.println(found.getString("status"));
}
~~~

<code>first()</code> returns <code>null</code> when no document matches. Do not treat <code>null</code> as a network error: if a query fails, the driver typically throws an exception. Adapters must distinguish "not found" from "read failed," especially when deciding whether to retry.

### 11.3. Conditional Update

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

var result = orders.updateOne(
        and(
            eq("_id", "ord-1001"),
            eq("status", "CREATED")),
        set("status", "CONFIRMED"));

if (result.getMatchedCount() == 0) {
    System.out.println("Order missing or status already changed");
}
~~~

Putting the condition in the single-document update—rather than "read status → check in Java → unconditional update"—reduces the risk of two writers overwriting each other based on stale reads. To prevent lost updates more generally, add a <code>version</code> field and an expected-version predicate.

### 11.4. Projection to Reduce Returned Data

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;

Document view = orders
        .find(Filters.eq("_id", "ord-1001"))
        .projection(Projections.include(
                "_id", "status", "totalCents"))
        .first();
~~~

Projection returns only the fields required by the use case, reducing network transfer and deserialization cost. It does not replace authorization: the application still needs to verify that the caller is permitted to access the document.

### 11.5. Distinguishing a Query from a Collection Handle

~~~java
MongoCollection<Document> orders =
        db.getCollection("orders"); // Does not execute a query.

Document result =
        orders.find(Filters.eq("_id", "ord-1001")).first();
// This call requires server execution.
~~~

Other methods may return lazy cursors/iterables; understand when iteration occurs and when resources are allocated. Do not materialize huge lists of documents solely to count or filter in Java.

## 12. BSON `Document` vs. POJO: Choosing the Representation Layer

<code>MongoCollection&lt;Document&gt;</code> is easy to learn because fields are flexible. However, when a system has a well-defined domain schema, POJOs improve type safety and centralize mapping inside the adapter.

### 12.1. When Using `Document`

~~~java
Document raw = new Document("status", "CONFIRMED")
        .append("totalCents", 259000L);

String status = raw.getString("status");
Long total = raw.getLong("totalCents");
~~~

The trade-off is that field name typos or BSON type mismatches may only surface at runtime. MongoDB distinguishes between <code>Integer</code>, <code>Long</code>, <code>Decimal128</code>, <code>Double</code>, <code>Date</code>, and other BSON types. Document the schema, enforce validation, and run round-trip tests.

### 12.2. Registering a POJO Codec

JavaBean-style class example:

~~~java
import org.bson.codecs.pojo.annotations.BsonId;

public class OrderRecord {
    @BsonId
    private String id;
    private String status;
    private Long totalCents;

    public OrderRecord() {}

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Long getTotalCents() {
        return totalCents;
    }

    public void setTotalCents(Long totalCents) {
        this.totalCents = totalCents;
    }
}
~~~

In real Java source files, a public class resides in a matching file name such as <code>OrderRecord.java</code>.

Registering the codec registry:

~~~java
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.codecs.configuration.CodecRegistry;
import org.bson.codecs.pojo.PojoCodecProvider;

import static org.bson.codecs.configuration.CodecRegistries.*;
import static org.bson.codecs.pojo.PojoCodecProvider.builder;

CodecRegistry pojoCodecRegistry = fromRegistries(
        MongoClientSettings.getDefaultCodecRegistry(),
        fromProviders(
                PojoCodecProvider.builder()
                        .automatic(true)
                        .build()));

MongoDatabase typedDb = client
        .getDatabase("shop")
        .withCodecRegistry(pojoCodecRegistry);

MongoCollection<OrderRecord> typedOrders =
        typedDb.getCollection("orders", OrderRecord.class);
~~~

This snippet uses the automatic POJO codec configuration of the 5.x driver line. Class mapping rules, constructors, getters/setters, annotations, generic types, and Java records must be checked against your driver version, as not all Java class styles map identically out of the box.

A POJO with an <code>id</code> field does not inherently map to <code>_id</code> without proper configuration or annotations; this example uses <code>@BsonId</code> to specify it explicitly.

### 12.3. `MongoDatabase` Carries a Codec Registry and `MongoCollection` Selects the Target Class

~~~java
MongoCollection<OrderRecord> typed =
        typedDb.getCollection("orders", OrderRecord.class);

MongoCollection<Document> dynamic =
        typedDb.getCollection("orders", Document.class);
~~~

These are two differently typed handles pointing to the **same collection name**, not two separate collections. The class parameter determines how the codec serializes/deserializes data. Avoid letting POJO mappings and `Document` mappings disagree on money types, date/time types, IDs, or nulls.

### 12.4. BSON Points to Watch

| Business Type | Representation to Consider | Risk |
|---|---|---|
| Identifier | <code>ObjectId</code>, <code>String</code>, UUID with explicit codec | Inconsistent <code>_id</code> types across records |
| Currency | Integer cents or <code>Decimal128</code> | Rounding errors with floating point |
| Timestamp | BSON Date / Java <code>Date</code>, or appropriate time codec | BSON Date preserves millisecond precision only and drops timezone |
| Status | Standardized string enum | Legacy values or casing mismatches |
| Optional fields | Missing/null per schema | <code>getString()</code> may return null, causing mapper failures |
| Lists | BSON array | Large documents, updates, and multikey indexes |

MongoDB is schemaless at the storage level, but business applications **should not be schemaless**. Apply validators/schema validation and explicit mapping tests.

## 13. Secure Configuration: Credentials, TLS, Permissions, and Secrets

### 13.1. Development URIs Are Not Production Config

A simple <code>mongodb://localhost:27017</code> URI works for local experimentation, whereas production requires considering:

- Dedicated user/service identities.
- Least-privilege roles scoped to exact databases, collections, and operations.
- TLS and server certificate verification.
- Secret management, rotation, and audit logging.
- Network egress restrictions and IP allowlists.
- Access patterns via DNS SRV, replica sets, and failover.
- Separating application runtime accounts from administrative privileges such as index creation or dropping databases.

Never set <code>tls=false</code> or accept invalid certificates to "quickly fix" a production connection error. If a TLS handshake fails, fix the CA trust, DNS hostname, and network configuration at the root cause.

### 13.2. Notes on `authSource`

A URI may look like:

~~~text
mongodb://app_user:REDACTED@db.internal:27017/shop?authSource=admin
~~~

<code>authSource=admin</code> specifies the database against which credentials are authenticated; <code>shop</code> is the intended data database. Never assume a user has write permissions on <code>shop</code> just because authentication succeeded against <code>admin</code>. Authentication and authorization are two separate steps.

### 13.3. Collection Names Should Not Come from Uncontrolled Input

In multi-tenant or collection-per-tenant designs, maintain a safe tenant → database/collection mapping with quota and access controls. Never accept arbitrary user parameters as collection names to prevent unauthorized data access or unbounded collection/index proliferation.

## 14. Error Handling During Connection and Operations

### 14.1. Common Errors

| Symptom | Possible Cause | What to Verify |
|---|---|---|
| <code>MongoTimeoutException</code> on server selection | Server unreachable, mismatched topology or replica set | URI, DNS, port, network, logs, server selection |
| Authentication failed | Wrong credentials, authSource, or auth mechanism | Account, secret, permissions; do not log passwords |
| TLS handshake failure | CA trust, certificate, hostname, or TLS config | Certificate chain, DNS, config |
| Authorization error | Authenticated, but lacks permission for command | Database/collection roles |
| Duplicate key | Existing <code>_id</code> or unique index value | Idempotency key, pre/post-retry queries |
| High pool checkout wait | Saturated pool, slow queries holding connections | Pool metrics, query latency, concurrency |
| Write concern timeout | Required acknowledgement not met within deadline | Replication health, write concern, result state |
| Codec error | Missing codec or incompatible BSON schema | CodecRegistry, POJO mapping, field types |
| Query returns null | No matching document (if operation succeeded) | Filter, database name, collection name, read preference |

Exact exception classes and when they are thrown depend on the driver, version, and method invoked. Never classify every <code>RuntimeException</code> as "MongoDB offline."

### 14.2. Write Timeout Outcomes Can Be Ambiguous

Consider:

~~~text
Client sends INSERT
  -> Server applies write
  -> Server response never reaches client
  -> Java sees timeout
~~~

On timeout, the caller cannot assume the insert **did not happen**. Generating a new ID on every retry can create business-level duplicate documents even though each has a different <code>_id</code>.

Solution: stable operation/document IDs, unique indexes, conditional updates, appropriate retry policies, and outcome reconciliation when uncertain. Never blindly replay every write on exception.

### 14.3. Which Layer Should Retry?

The MongoDB driver provides retryable reads/writes for eligible operations on supported deployments. Applications should not wrap them in an unbounded outer retry loop. If service-level retries are needed:

1. Determine whether the operation is idempotent.
2. Respect an overall deadline and bounded attempt count.
3. Use exponential backoff with jitter when appropriate.
4. Distinguish transient errors from validation, authorization, or duplicate-key conflicts.
5. Track retry attempts and unknown outcomes.
6. Never perform external side effects inside callbacks retried automatically by the driver or transaction manager.

## 15. Choosing MongoDB Databases/Collections by Module Architecture

Using MongoDB in **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** must reflect document database access patterns, not merely knowing <code>getCollection()</code> syntax.

### 15.1. Collection Boundaries Aligned to Aggregates

Example ordering system:

~~~text
MongoDB database: shop

collections:
  orders            -> state and details of the Order aggregate
  customers         -> customer info managed independently
  outbox_events     -> events committed in the same Mongo transaction as Order
  product_catalog   -> product documents for category queries
~~~

Not every relational table name needs to become a MongoDB collection. Embedding vs. referencing depends on read/write paths, document size, concurrency, and invariants to preserve.

If related data is regularly updated atomically together and remains bounded in size, embedding in the same document can reduce the need for multi-document transactions. If data grows without bound or has an independent lifecycle, consider splitting collections.

### 15.2. Do Not Share One `MongoClient` Across All Four Technologies

<code>MongoClient</code> manages MongoDB connections only. Redis uses clients like Lettuce, Cassandra uses <code>CqlSession</code>, and Neo4j has its own <code>Driver</code>. Each has its own lifecycle and connection pool.

~~~text
Java Service
  ├── MongoClient ── MongoDatabase ── MongoCollection
  ├── RedisClient / StatefulRedisConnection
  ├── CqlSession
  └── Neo4j Driver / Session
~~~

Even if you wrap adapters behind a unified repository interface or application service, that does not create a cross-store transaction across all four engines. Projections in Redis, Cassandra, or Neo4j require dedicated synchronization, retry, and reconciliation strategies.

## 16. Sample Java Repository with an Injected Collection

A clean repository does not instantiate a new client:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.result.InsertOneResult;
import org.bson.Document;

import java.util.Optional;

public final class MongoOrderRepository {
    private final MongoCollection<Document> orders;

    public MongoOrderRepository(
            MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public void create(String id, String customerId) {
        Document document = new Document("_id", id)
                .append("customerId", customerId)
                .append("status", "CREATED");
        orders.insertOne(document);
    }

    public Optional<Document> findById(String id) {
        Document found = orders
                .find(Filters.eq("_id", id))
                .first();
        return Optional.ofNullable(found);
    }
}
~~~

This snippet returns <code>Optional&lt;Document&gt;</code> for brevity. In clean architecture, the adapter maps <code>Document</code> to an <code>Order</code> or dedicated DTO so the domain does not depend on BSON classes.

### 16.1. Composition Root Instantiating the Repository

~~~java
try (MongoRuntime mongo = MongoRuntime.fromEnvironment()) {
    MongoOrderRepository repository =
            new MongoOrderRepository(mongo.orders());

    repository.create("ord-1002", "cust-01");
    repository.findById("ord-1002")
            .ifPresent(doc -> System.out.println(doc.toJson()));
}
~~~

In a web application, <code>MongoRuntime</code> must live across requests; this snippet only demonstrates a CLI app.

### 16.2. Why Injecting a Handle Beats Injecting a Connection String

If each repository reads URIs and creates clients itself, managing secrets, pools, and lifecycles becomes difficult. Injecting handles brings clear advantages:

- Unit tests can isolate mapping logic from connection setup.
- Integration tests can pass collections from a test MongoDB deployment.
- Read/write concerns for groups of operations can be configured at the composition root.
- Multiple repositories share one client, reducing pool counts and resource leaks.
- Shutdown calls <code>MongoClient.close()</code> in exactly one place.

Never turn a <code>MongoCollection</code> handle into a global mutable object holding per-request state; filters and DTOs belong to each individual repository call.

## 17. Integration Testing Against a Real MongoDB

### 17.1. Why Mocking the Client Is Not Enough

Mocking <code>MongoDatabase.getCollection()</code> can prove that a repository calls the right method, but it cannot prove:

- Whether the URI works.
- Whether codecs serialize/deserialize BSON types properly.
- Whether the user has read/write privileges.
- Whether the server supports the configured write concern.
- Whether real documents insert and read back accurately.
- Whether collections and databases exist after operations.

Therefore, you need integration tests running real MongoDB. Use Testcontainers in projects with a Docker test environment or a dedicated MongoDB instance managed for CI.

### 17.2. JUnit 5 + Testcontainers Example

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Filters;

import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;

import static org.junit.jupiter.api.Assertions.*;

class MongoClientIntegrationTest {
    @Test
    void createsClientGetsHandlesAndPersistsDocument() {
        try (MongoDBContainer mongo =
                new MongoDBContainer("mongo:7.0")) {

            mongo.start();

            try (MongoClient client =
                    MongoClients.create(mongo.getReplicaSetUrl())) {

                MongoDatabase db = client.getDatabase("test_shop");
                MongoCollection<Document> orders =
                        db.getCollection("orders");

                // getDatabase/getCollection only create handles.
                assertEquals("test_shop", db.getName());
                assertEquals(
                        "test_shop.orders",
                        orders.getNamespace().getFullName());

                // Subsequent commands talk to real MongoDB.
                db.runCommand(new Document("ping", 1));

                orders.insertOne(
                        new Document("_id", "ord-test-1")
                            .append("status", "CREATED"));

                Document loaded = orders.find(
                        Filters.eq("_id", "ord-test-1")).first();

                assertNotNull(loaded);
                assertEquals(
                        "CREATED",
                        loaded.getString("status"));
            }
        }
    }
}
~~~

This example requires JUnit 5, Testcontainers MongoDB dependencies, and a compatible Docker runtime; pin image tags per CI/security policy. Testcontainers provides an isolated environment to avoid hitting production databases, though you should still verify compatibility between the MongoDB version and your driver/JDK.

### 17.3. Never Let Tests Modify Production by Mistake

Key safeguards:

- Test URIs and database names must be strictly isolated from production.
- Use clearly scoped test data or dedicated test databases.
- Never write tests calling <code>dropDatabase()</code> on a client built from a user-supplied URI pointing to a real environment.
- Role/permission, TLS, and replica-set behavior tests require dedicated environments with matching topologies.
- Close clients, containers, and cursors properly according to their lifecycles.

## 18. Testing Configuration and Initialization Failure Scenarios

| Case | Setup | Expected Outcome |
|---|---|---|
| Missing <code>MONGODB_URI</code> | Blank environment variable | Fail fast with a clear config error; do not log secrets |
| Missing <code>MONGODB_DATABASE</code> | No DB specified | Fail fast; do not silently pick the wrong database |
| Malformed URI | Invalid ConnectionString | Configuration error thrown when building settings/client |
| Unreachable host | URI points to unreachable address | <code>ping</code> fails during server selection/connection |
| Wrong credentials | Authentication enabled, bad secret passed | Operation throws auth error; do not report as "order missing" |
| User lacks write permission | Read-only user on collection | <code>ping</code> may pass, while <code>insertOne</code> fails |
| Non-existent collection | Calling <code>getCollection()</code> for a new name | Handle is still returned; write can create collection if permitted |
| BSON type mismatch | <code>totalCents</code> is String instead of Long | Mapping/validation detects mismatch |
| High concurrency | Many concurrent requests, small pool | Pool wait and latency rise; do not create client per request |
| Shutdown | App stops, <code>client.close()</code> called | Driver pools and resources are released |
| Retry insert with same ID | Insert succeeded, client retries | Duplicate key properly classified |
| Server lost after startup | Startup ping passed, MongoDB later fails | Runtime operations fail; readiness/monitoring reflects outage |

You can unit test <code>requireEnv()</code> and config parsers by extracting configuration into an injectable object rather than mutating process environment variables in every unit test.

## 19. Troubleshooting: From Symptoms to Root-Cause Layers

### 19.1. "MongoClient Created Successfully, but Queries Hang for Seconds"

Usually the Java client constructed the object fine, but cannot select a server or connect when a query starts. Check URI, DNS, firewall, replica set discovery, TLS, credentials, and <code>serverSelectionTimeout</code>. Do not "fix" this by opening multiple `MongoClient` instances, which only multiplies pools and connection pressure.

### 19.2. "Ping Succeeds, but Insert Fails with Unauthorized"

Ping only checks the ping command and its minimal preconditions; it does not prove the user has <code>insert</code> permissions on the collection. Check user roles, the exact database targeted, and least-privilege policies.

### 19.3. "Read Document Is Missing Expected Fields"

Check database/collection names, field paths, projections, BSON types, POJO codecs, <code>_id</code> mapping, read concern/read preference, and legacy data. Do not jump to concluding data was lost if you queried the wrong collection.

### 19.4. "Closing Client After One Request Breaks Other Requests"

Ensure the application lifecycle owns <code>MongoClient</code>. Repositories and individual requests must never call <code>close()</code> on the shared client. In Spring/containers, let the framework close the bean during application shutdown.

### 19.5. "Increasing Pool Size Does Not Reduce Latency"

Measure timeouts, queueing, CPU, indexes/query plans, connection checkout wait, and server overload. If queries are doing collection scans, adding more connections simply runs more scans concurrently and makes the system slower.

### 19.6. "Works Locally, Fails in Docker/Kubernetes"

<code>localhost</code> inside a container is not the MongoDB host. Use service DNS, network policies, hostnames covered by TLS certificates, and environment-provided URIs. In replica sets, member hostnames discovered by the driver must also be reachable from the application, not just the seed host.

## 20. Pre-Production Readiness Checklist

### 20.1. Lifecycle and Configuration

- [ ] Select the right MongoDB Java Sync Driver and pin a compatible version.
- [ ] Share a single <code>MongoClient</code> across the application lifecycle; close on shutdown.
- [ ] Load URIs/secrets from secure configuration; never hardcode credentials.
- [ ] Enable TLS and verify server identity per policy.
- [ ] Configure the database name explicitly rather than relying on ambiguous defaults.
- [ ] Inject <code>MongoDatabase</code>/<code>MongoCollection</code> into adapters/repositories.
- [ ] Size pools and timeouts within SLA budgets.
- [ ] Classify retry policies, duplicate keys, and unknown write outcomes.

### 20.2. Correctness and Operations

- [ ] Maintain contract tests for BSON/POJO schemas, <code>_id</code> mapping, and field types.
- [ ] Create essential indexes based on access patterns; verify query plans for key endpoints.
- [ ] Choose read/write concerns suited to business data requirements.
- [ ] Separate liveness and readiness in health checks; do not treat ping as a full permissions test.
- [ ] Emit metrics for pool checkout, server selection, query latency, retries, and errors.
- [ ] Run integration tests against real databases without risking production data.
- [ ] Maintain runbooks for unreachable servers, TLS/auth errors, failovers, and write timeouts.
- [ ] Configure backup/restore and retention aligned with data criticality.

This checklist does not replace thorough security, fault-tolerance, or distributed architecture reviews, but it prevents the most common MongoDB initialization mistakes.

## 21. Capstone Lab: MongoDB Order Repository

**Scenario:** A Java service manages orders. MongoDB is the authoritative document store; fast reads in Redis, history in Cassandra, or graphs in Neo4j will be built in subsequent modules. Here, your task is to establish and manage a reliable MongoDB access path.

### Part A — Initialization

1. Add <code>mongodb-driver-sync</code> to your project's dependency management.
2. Start a MongoDB test deployment and configure <code>MONGODB_URI</code> and <code>MONGODB_DATABASE=shop</code>.
3. Implement <code>MongoRuntime</code> holding one <code>MongoClient</code>, obtaining <code>MongoDatabase</code> and <code>MongoCollection&lt;Document&gt;</code>.
4. Execute <code>ping</code> on startup and cleanly handle bad URIs/auth failures.
5. Close the client once when the application exits.

### Part B — Repository

1. Create <code>MongoOrderRepository</code> injecting the <code>orders</code> collection.
2. Implement <code>create</code> with a stable ID, <code>findById</code>, <code>confirmIfCreated</code>, and <code>findRecentByCustomer</code>.
3. Filter by <code>customerId</code>/<code>status</code> on the server and project only required fields.
4. Create indexes tailored to common queries and evaluate them with <code>explain</code>.
5. Add contract tests covering BSON String/Long/Date mapping and duplicate key behavior.

### Part C — Configuration and Failures

1. Measure latency/pool behavior with a single shared client.
2. Write a test-only variant that intentionally creates a client per request to compare; never use it in production.
3. Configure bounded server selection, connect, and pool wait timeouts; simulate an unreachable MongoDB.
4. Verify that ping succeeds while an unauthorized insert fails using a read-only user.
5. Trigger a write timeout and verify that non-idempotent business operations are not blindly retried.
6. Verify that <code>getDatabase</code>/<code>getCollection</code> do not substitute for server health checks.

### Part D — Deliverables

| Artifact | Criteria |
|---|---|
| Dependencies | Correct driver and imports, no mixing with reactive API |
| Configuration | URI/TLS/auth/database name managed properly |
| Lifecycle | Single shared client, closed at the right time |
| Handles | Properly obtained <code>MongoDatabase</code>, <code>MongoCollection</code> |
| Live execution | Ping, insert, find, conditional update succeed |
| Mapping | Round-trip BSON/POJO and properly typed IDs |
| Errors | Auth/authorization/timeout/duplicate failures classified |
| Performance | Proven server-side filtering and connection reuse |
| Safety | No hardcoded secrets or tests corrupting production data |

**Pass Criteria:** Your Java program initializes and manages a MongoDB client with proper lifecycle handling, resolves database/collection names explicitly, never confuses handles with physical connections, knows when commands actually reach the server, and includes integration tests proving basic reads and writes.

## 22. Self-Assessment Questions

1. How does <code>MongoClients</code> differ from <code>MongoClient</code>?
2. Why does successfully creating a <code>MongoClient</code> not prove that the host and credentials work?
3. Do <code>MongoDatabase</code> and <code>MongoCollection</code> own separate connection pools?
4. Does calling <code>client.getDatabase("shop")</code> create the database on the server?
5. Does calling <code>database.getCollection("orders")</code> create the collection or run a query?
6. When should you use <code>try-with-resources</code> on a client, and why does this differ between a CLI tool and an HTTP server?
7. What is <code>MongoClientSettings</code> used for compared to <code>MongoClients.create(uri)</code>?
8. Distinguish <code>connectTimeout</code>, <code>serverSelectionTimeout</code>, and <code>maxWaitTime</code>.
9. Why can raising pool <code>maxSize</code> unboundedly slow the server down?
10. Does <code>authSource=admin</code> automatically grant write permissions on the <code>shop</code> database?
11. What does a successful ping prove, and what does it not prove?
12. How do <code>MongoCollection&lt;Document&gt;</code> and <code>MongoCollection&lt;OrderRecord&gt;</code> differ?
13. If a POJO lacks a codec or fails to map <code>_id</code> properly, where might errors appear?
14. Why should you not create a <code>MongoClient</code> inside each repository's constructor?
15. What happens when two requests insert the same <code>_id</code>? Where does idempotency belong?
16. Why does a write timeout not guarantee that data was not written?
17. If <code>mongodb://localhost:27017</code> works on the host machine but fails inside a container, what should you check?
18. Why does a shared MongoDB client not form a joint transaction with Redis, Cassandra, and Neo4j?
19. What can an integration test against real MongoDB verify that a mocked collection cannot?
20. For production, why must you explicitly define databases/collections, write concern, schemas, and indexes per access pattern instead of just calling <code>getCollection()</code> and stopping there?

**Conclusion:** <code>MongoClient</code> is the entry point and lifecycle/pool owner in the Java MongoDB Sync Driver; <code>MongoDatabase</code> and <code>MongoCollection&lt;T&gt;</code> are **lightweight, reusable handles** representing target databases and collections. Calling <code>getDatabase()</code> or <code>getCollection()</code> does not prove the server is reachable or that the collection exists. Building reliable NoSQL applications requires creating the client once, configuring URIs/TLS/auth/timeouts/pools properly, enforcing explicit BSON/codec type contracts, verifying connectivity with real commands, and closing resources at the proper lifecycle boundary. This establishes the foundation for query design, indexing, consistency, transactions, and error handling in subsequent MongoDB topics.
