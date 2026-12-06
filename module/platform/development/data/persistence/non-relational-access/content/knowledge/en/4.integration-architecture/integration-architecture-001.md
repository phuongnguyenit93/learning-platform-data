# The Role of Native Drivers, SDKs, Spring Data, and Custom Access Layers

When building a Java application that accesses NoSQL databases, the same operation—**saving a customer**, **reading a session**, **writing an event**, or **finding relationships**—can be implemented using a direct driver, a vendor SDK, Spring Data, or a custom data-access layer written by the team. These components do not completely replace one another: each solves a different scope and is often **layered** along the same request path.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, understanding that boundary helps integrate MongoDB, Redis, Apache Cassandra, and Neo4j while maintaining control over queries, indexes, consistency, transactions, scalability, and errors. This lesson belongs to the **Integration Architecture** chapter and focuses on how to divide responsibilities in Java code and how to choose the appropriate abstraction level for each need.

After this lesson, you will be able to:

- Distinguish native drivers, SDKs, Spring Data libraries, and custom access layers by their **practical roles**.
- Place database communication APIs at the right boundary of a Java application.
- Implement the same business contract using either the MongoDB Java Driver or Spring Data MongoDB.
- Choose an appropriate access level for Redis, Cassandra, and Neo4j without hiding important characteristics of each system.
- Handle connection lifecycle, configuration, retries, transactions, observability, and testing at the appropriate layer.

## 1. Looking from the Java Application: Layers Can Coexist

~~~mermaid
flowchart TB
    U["HTTP API / Job / Message Consumer"] --> S["Application service / Use case"]
    S --> P["Team-defined data access port"]
    P --> A["Custom data access adapter"]
    A -->|Approach 1| T["Spring Data Repository / Template / Client"]
    A -->|Approach 2| D["Native driver or client"]
    T --> D
    D <-->|DB protocol, auth, results| E["MongoDB / Redis / Cassandra / Neo4j"]
    M["Vendor management SDK / API (if needed)"] -.->|"Control plane: provision clusters, configure services..."| I["Infrastructure / managed service"]
    I -.-> E
~~~

The diagram illustrates a common architecture, **not a mandatory framework**. A simple application can call a driver or repository directly from a service. If Spring Data is used, it typically uses a driver/client underneath. A custom access layer can call the driver directly or wrap a repository; there is no need to reimplement the protocol.

The easiest point of confusion is **SDK**: this term is broader than **driver**, and sometimes vendor documentation itself refers to a query client package as an SDK. Therefore, you must check **whether that SDK is used for querying data (data plane), managing the service (control plane), or both**, rather than relying on the name.

## 2. Native Drivers: Connecting, Executing Commands, and Receiving Results

A driver is a Java library that enables an application to communicate using the appropriate protocol for a database management system. Typical responsibilities include:

1. Establishing connections, authentication, TLS, timeouts, pooling, and topology or routing awareness depending on the database engine.
2. Encoding requests, passing parameters, sending commands, and decoding results; supporting engine-specific data types such as BSON or CQL rows.
3. Executing read/write operations, sessions, transactions, or consistency options supported by the engine and driver.
4. Returning errors from the database engine or connection layer; sometimes automatically retrying **certain** types of operations based on configuration and safety conditions.

| Database engine / primary model | Common native driver or client in Java | Common APIs |
| --- | --- | --- |
| **MongoDB / document** | MongoDB Java Driver | **MongoClient**, **MongoCollection**, **find**, **insertOne**, **updateOne** |
| **Redis / key-value** | Lettuce, Jedis | **RedisClient**, **StatefulRedisConnection** in Lettuce; **Jedis** in Jedis |
| **Apache Cassandra / wide-column** | Apache Cassandra Java Driver | **CqlSession**, **PreparedStatement**, **ResultSet** |
| **Neo4j / graph** | Neo4j Java Driver | **Driver**, **Session**, **executeRead**, **executeWrite** |

Example of using the MongoDB Java Driver to query by identifier key:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

try (MongoClient client =
         MongoClients.create("mongodb://localhost:27017")) {
    MongoCollection<Document> customers = client
        .getDatabase("shop")
        .getCollection("customers");

    Document found = customers.find(eq("_id", "cus-42")).first();
    System.out.println(found == null
        ? "Customer not found"
        : found.getString("name"));
}
~~~

This self-contained example opens and closes the client once for demonstration. In a long-running Java server, you should **reuse an application-managed client** rather than creating a new client for every request. The driver executes commands according to its API; it **does not automatically choose** the right collection, index, partitioning model, or business contract for you.

Using a driver directly often makes sense when you need engine-specific commands, tight control over queries, integration with a minimal framework, or exact understanding of database errors and consistency options. In return, application code may have to handle object mapping, repeated query conditions, error classification, and client lifecycle management itself.

## 3. SDKs: Toolkits Whose Scope Depends on the Vendor

**Software Development Kit (SDK)** is an umbrella term for one or more development support packages, which may include a data query client, management APIs, authentication configuration, pagination utilities, type converters, retries, metrics, and documentation. There is no universal rule that an “SDK always sits on top of a driver.”

### 3.1. Two Purposes to Separate

| Purpose | What an SDK/client may provide | Questions when integrating |
| --- | --- | --- |
| **Data plane**: read/write business data | Dedicated client, commands over DB protocol or service API, type converters, retries | What protocol does it use? To what extent are commands/transactions/consistency compatible? |
| **Control plane**: manage resources | Create/delete clusters, manage service tiers, accounts, networking, backups, monitoring via vendor API | Does it need to be called in the service runtime, or should deployment/IaC tools handle it? |

For example, a Java service uses **Neo4j Java Driver** to execute Cypher over Bolt. A management API/SDK for a managed Neo4j service, if used, may serve resource provisioning; it is not an automatic replacement for the driver running Cypher. Similarly, a Redis application uses Lettuce/Jedis to send Redis commands, while a management API for a managed Redis service may serve cluster provisioning or administration operations.

Do not grant permissions to **create/delete database clusters** to the same credentials used by business APIs just because an SDK bundles those capabilities together. Separate permissions according to need and keep administrative operations within controlled operational or deployment workflows.

### 3.2. How to Determine What an SDK Actually Does

When reading the documentation for a package, answer five questions:

- Does this API execute **CRUD/queries** on business data or control service infrastructure?
- Does it communicate with the server over a native protocol, HTTP/REST, or a proprietary protocol?
- Does the package manage connection pooling, retries, and serialization itself, or delegate to another driver?
- Are there limitations by server version, features, authentication method, or service tier?
- If you switch managed providers, which parts of the code must change: configuration, query client, adapter, or the data model itself?

Practical conclusion: **a driver can be part of an SDK; an SDK is not necessarily a layer sitting between the driver and Spring Data**. The name matters less than the functionality and actual guarantees.

## 4. Spring Data: Data Mapping and Spring Integration

Spring Data is a collection of modules providing high-level APIs for data operations. It is commonly used in Spring Boot applications because it supports:

- **Object mapping:** maps Java entities/records to documents, Redis hashes, Cassandra rows, or graph nodes/relationships depending on the module and configuration.
- **Repositories:** defines save, find, delete, and certain query methods via interfaces.
- **Template/Client APIs:** expresses specific queries with a convenient API, avoiding writing every operation at the driver level.
- **Framework integration:** dependency injection, configuration, exception translation, paging, and partial transaction support depending on the datastore.
- **Reactive APIs** in supported modules, when the application actually uses an appropriate reactive stack.

| Database engine | Spring Data module | Representative APIs | Key points to remember |
| --- | --- | --- | --- |
| MongoDB | Spring Data MongoDB | **MongoRepository**, **MongoTemplate**, **ReactiveMongoTemplate** | Document model and aggregations still follow MongoDB semantics |
| Redis | Spring Data Redis | **RedisTemplate**, **StringRedisTemplate**, Redis repositories when appropriate | Redis is a set of key-based commands/data structures; repositories do not apply uniformly to every case |
| Cassandra | Spring Data Cassandra | **CassandraRepository**, **CassandraTemplate** | Queries must respect partition keys, clustering, and CQL constraints |
| Neo4j | Spring Data Neo4j | **Neo4jRepository**, **Neo4jClient** | Graph relationship mapping, Cypher queries, and Neo4j transactions |

**Having the same repository interface does not mean having a unified persistence model.** For example, querying by an attribute outside the partition key in Cassandra has very different costs and constraints than querying by an indexed field in MongoDB. A repository method cannot automatically create indexes, expand transaction capabilities, or change how the engine partitions data.

### Repository or Template?

**Repositories** fit relatively stable queries, CRUD operations, and domain code that needs clear interfaces. **Template/Client APIs** are often more convenient for dynamic queries, aggregations, batches, or engine-specific operations. You can combine both approaches within one module, provided you control transactions, mapping, and query consistency.

For instance, using **MongoRepository** to look up customers by ID and **MongoTemplate** for daily revenue aggregation is a reasonable choice. There is no need to force every specialized query into a very long repository method name.

## 5. Custom Access Layer: Setting Boundaries Around Business Needs

A custom access layer (data-access layer, adapter, repository implementation) is **team-owned code** placed between application services and the SDK/driver/Spring Data. It serves three goals:

1. **Express business contracts:** save profile, find active session, append event, find related accounts, instead of exposing the entire database API to services.
2. **Isolate infrastructure details:** collections/keyspaces/labels, queries, type mapping, timeouts, and exceptions live centrally in the adapter.
3. **Limit blast radius of changes:** changing how MongoDB is accessed or adopting a new Redis setup mainly modifies the adapter, while services keep calling the same contract if business semantics are preserved.

This layer **does not need to exist in every application**. Creating an interface for every small GET/SET command or trivial CRUD operation without logic or isolation needs can increase class count without delivering value. Conversely, when services contain scattered queries, document mappings, and error-handling branches, moving them into an adapter can improve testability and maintainability.

~~~mermaid
flowchart LR
    UC["CustomerService"] --> PORT["CustomerProfileStore"]
    PORT --> ADAPTER["MongoCustomerProfileAdapter"]
    ADAPTER --> DRV["MongoDB Java Driver"]
    DRV --> DB[("MongoDB")]
    PORT -.-> OTHER["SpringDataCustomerProfileAdapter"]
    OTHER -.-> SPRING["MongoRepository"]
    SPRING -.-> DRV
~~~

The **CustomerProfileStore** interface is the application's contract. The adapters are alternative implementations selectable by configuration/architecture; at runtime, the service only needs one appropriate implementation. The diagram does not mean every request runs through both adapters simultaneously.

## 6. Java Example: One Contract, Two Implementations with MongoDB

Suppose the business needs to save and read customer profiles by ID. We want the service to call the same interface regardless of whether the database code uses the driver directly or Spring Data.

### 6.1. Business Data Type and Contract

~~~java
// CustomerProfile.java
public record CustomerProfile(String id, String name) {}

// CustomerProfileStore.java
import java.util.Optional;

public interface CustomerProfileStore {
    void save(CustomerProfile customer);
    Optional<CustomerProfile> findById(String id);
}
~~~

**CustomerProfile** has no MongoDB or Spring Data annotations. It represents the data the service needs; the adapter converts it to and from the database representation. If future requirements introduce rules on ID validation, protected data, or access control, place those rules in the appropriate domain/application service and enforce checks at the boundary.

### 6.2. Adapter Using the MongoDB Java Driver Directly

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.ReplaceOptions;
import org.bson.Document;

import java.util.Optional;
import static com.mongodb.client.model.Filters.eq;

public final class MongoCustomerProfileAdapter
        implements CustomerProfileStore {

    private final MongoCollection<Document> customers;

    public MongoCustomerProfileAdapter(
            MongoCollection<Document> customers) {
        this.customers = customers;
    }

    @Override
    public void save(CustomerProfile customer) {
        Document doc = new Document("_id", customer.id())
            .append("name", customer.name());

        customers.replaceOne(
            eq("_id", customer.id()),
            doc,
            new ReplaceOptions().upsert(true)
        );
    }

    @Override
    public Optional<CustomerProfile> findById(String id) {
        Document doc = customers.find(eq("_id", id)).first();
        if (doc == null) {
            return Optional.empty();
        }
        return Optional.of(new CustomerProfile(
            doc.getString("_id"), doc.getString("name")
        ));
    }
}
~~~

The adapter decides that documents are stored in the **customers** collection, uses **_id** as the key, maps the **name** field, performs an **upsert** on save, and converts results into the domain record. The driver handles connections, MongoDB commands, and BSON. The engine executes reads/writes and maintains the index on **_id**.

The **save** contract in this example uses the semantics of *replacing the document with the same ID*. If you need to update a few fields while preserving others, design an appropriate **update** statement; do not assume all backend save operations behave identically.

### 6.3. Adapter Using Spring Data MongoDB

In a Spring environment already configured for MongoDB, define a dedicated storage type and repository:

~~~java
// CustomerDocument.java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public record CustomerDocument(
    @Id String id,
    String name
) {}
~~~

~~~java
// CustomerMongoRepository.java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerMongoRepository
        extends MongoRepository<CustomerDocument, String> {}
~~~

~~~java
// SpringDataCustomerProfileAdapter.java
import java.util.Optional;

public final class SpringDataCustomerProfileAdapter
        implements CustomerProfileStore {

    private final CustomerMongoRepository repository;

    public SpringDataCustomerProfileAdapter(
            CustomerMongoRepository repository) {
        this.repository = repository;
    }

    @Override
    public void save(CustomerProfile customer) {
        repository.save(
            new CustomerDocument(customer.id(), customer.name())
        );
    }

    @Override
    public Optional<CustomerProfile> findById(String id) {
        return repository.findById(id)
            .map(doc -> new CustomerProfile(doc.id(), doc.name()));
    }
}
~~~

Spring Data handles mapping **CustomerDocument** to a document, implements the repository, and invokes the driver underneath. The business service still knows only **CustomerProfileStore**:

~~~java
public final class CustomerService {
    private final CustomerProfileStore store;

    public CustomerService(CustomerProfileStore store) {
        this.store = store;
    }

    public CustomerProfile rename(String id, String newName) {
        CustomerProfile current = store.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Customer does not exist"));

        CustomerProfile renamed =
            new CustomerProfile(current.id(), newName);
        store.save(renamed);
        return renamed;
    }
}
~~~

This example demonstrates **separation of responsibilities**, not a concurrency-safe implementation. Two requests could read the same profile and overwrite each other. If the business requires preventing lost updates, design optimistic locking/versioning or an appropriate atomic update operation; do not assume that using a repository automatically resolves write contention. In a Spring application, configure injection so that only one appropriate adapter is selected for the contract.

### 6.4. Comparing the Two Adapters

| Criterion | Driver adapter | Spring Data adapter |
| --- | --- | --- |
| Control over MongoDB operations | Explicitly exposes filters, commands, and MongoDB options | Higher abstraction; use template or custom queries when needed |
| BSON ↔ Java mapping | Manual mapping or configured codecs | Spring Data mapping and converters |
| Code volume for simple queries | Usually higher | Usually shorter via repository |
| MongoDB characteristics | Uses driver API directly | Still depends on engine capabilities and module/driver versions |
| Framework dependency | Does not require Spring | Depends on Spring Data and Spring configuration |
| Contract seen by service | **CustomerProfileStore** | **CustomerProfileStore** |

Compatibility at the Java contract level must be proven through **behavioral tests**, including duplicate ID writes, missing fields, record not found, concurrency, exceptions, and business constraints. Do not rely solely on both adapters compiling cleanly.

## 7. Placing the Right Access Layer for Each NoSQL Model

There is no generic “NoSqlRepository” adapter that works well enough for every case. You must preserve the semantics of the data model.

### 7.1. Redis: Key-Based Commands and TTL

For sessions, the business contract might look like:

~~~java
import java.time.Duration;
import java.util.Optional;

public interface SessionStore {
    void put(String token, String userId, Duration ttl);
    Optional<String> findActiveUser(String token);
    void revoke(String token);
}
~~~

An adapter using **Lettuce/Jedis** can invoke **SET** with TTL, **GET**, and **DEL** directly. An adapter using Spring Data Redis's **StringRedisTemplate** can invoke:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSessionStore implements SessionStore {
    private final StringRedisTemplate redis;

    public RedisSessionStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public void put(String token, String userId, Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        redis.opsForValue().set("session:" + token, userId, ttl);
    }

    @Override
    public java.util.Optional<String> findActiveUser(String token) {
        return java.util.Optional.ofNullable(
            redis.opsForValue().get("session:" + token)
        );
    }

    @Override
    public void revoke(String token) {
        redis.delete("session:" + token);
    }
}
~~~

Redis enforces key expiration according to its TTL policy. Switching to a different access library does not change the requirement that sessions must expire according to business rules. If you switch backends entirely to MongoDB, a TTL index may clean up documents asynchronously; the new adapter must check the expiration timestamp on read to preserve the semantics of “unusable after expiration.”

### 7.2. Cassandra: Contracts Should Reflect Access Patterns and Partitions

Instead of defining an arbitrary API to “filter by any field,” explicitly define access paths such as **findByDeviceAndTimeRange(deviceId, from, to)**, then design a table with partition keys and clustering columns supporting that query.

The native driver can use **CqlSession** and **PreparedStatement**:

~~~java
// Assume table events_by_device has PRIMARY KEY
// ((device_id), occurred_at, event_id).
PreparedStatement query = session.prepare(
    "SELECT event_id, payload FROM events_by_device "
        + "WHERE device_id = ? "
        + "AND occurred_at >= ? AND occurred_at < ?"
);

ResultSet rows = session.execute(
    query.bind(deviceId, fromInstant, toInstant)
);
~~~

In this example, **session** is a shared Apache Cassandra Java Driver **CqlSession**, **fromInstant/toInstant** are timestamps matching the column type, and **query** should be prepared and reused across the application lifecycle. Keeping **PreparedStatement** inside the adapter centralizes CQL commands; Spring Data Cassandra can help with row mapping and repositories, but **it does not eliminate partition key constraints** or hot partition issues.

### 7.3. Neo4j: Relationship Queries Should Have Clear Business Names

Contracts such as **findDirectContacts(personId)** or **findDependencies(serviceId, maxDepth)** clearly express the type of traversal required. The native driver sends Cypher, Spring Data Neo4j assists with mapping and repositories, and the adapter holds the business boundary:

~~~java
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class Neo4jContactQuery {
    private final Driver driver;

    public Neo4jContactQuery(Driver driver) {
        this.driver = driver;
    }

    public List<String> findDirectContacts(String personId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (p:Person)-[:KNOWS]->(c:Person) "
                        + "WHERE p.id = $id RETURN c.id AS id",
                    Values.parameters("id", personId)
                ).list(row -> row.get("id").asString())
            );
        }
    }
}
~~~

The **Neo4j engine** parses Cypher, plans, and traverses the graph; the **Neo4j Java Driver** transports commands and receives results; **Neo4jContactQuery** defines the business question. Consider an index or constraint on the traversal starting point **Person.id**, traversal depth, and cardinality to avoid overly large queries.

## 8. Cross-Layer Decisions: Connections, Consistency, Transactions, and Errors

A good integration architecture does not push all responsibility down to the driver or framework.

| Concern | What does the engine provide? | What does the driver/SDK/Spring Data handle? | What must the custom access layer and service decide? |
| --- | --- | --- | --- |
| **Connections** | Endpoints, authentication, and topology | Pooling, TLS, routing, timeouts, encode/decode | Instantiate clients with proper lifecycle, avoid leaking secrets, bound network dependencies |
| **Indexes / partitions** | Indexing or partitioning mechanisms and query optimization | Index creation APIs, sending appropriate queries/commands | Choose access patterns, keys/fields, and measure query plans/load |
| **Consistency** | Guarantees per engine and configuration | Expose read/write concern, consistency level, and session options if available | Choose levels matching business needs, verify behavior during failover |
| **Transactions** | Atomicity and actual supported transaction scope | Begin, commit/rollback, propagation depending on library | Choose transaction boundaries, do not assume multi-system ACID |
| **Retries / timeouts** | Error responses and actual write state | Exceptions, timeouts, automatic retries for some operations | Determine idempotency, retry budgets, and behavior when outcome is unknown |
| **Observability** | Server metrics, slow queries, and replication health | Connection metrics, tracing hooks, exceptions | Logging/tracing per business operation, SLOs, alerts, and request correlation |

### 8.1. Client Lifecycle and Threading Model

- Maintain **MongoClient**, **CqlSession**, **RedisClient/connections**, or **Neo4j Driver** with an appropriate lifecycle; avoid creating new connections per request. Whether **connections/sessions** can be shared depends on each API; do not assume every session type is thread-safe.
- Close clients/drivers on application shutdown; close or return sessions/connections within the appropriate scope. Do not leave connections held indefinitely by threads.
- Choose **synchronous**, **asynchronous**, or **reactive** APIs according to your load-handling architecture; do not attach a promise that “reactive is automatically faster” without measuring CPU, threads, pools, backpressure, and latency.
- Configure timeouts so requests do not wait forever; pools that are too small can cause bottlenecks, while pools that are too large can overload the database.

### 8.2. Retries Must Understand Write Semantics

Consider a “create order” operation. The driver encounters a timeout after sending the command; the server may have **already written successfully**, but the response never reached Java. If the adapter retries by issuing a new create command with a different ID, the system may create two orders.

Before retrying, classify the operation:

| Operation type | Safety level for retries |
| --- | --- |
| Pure reads, no side effects | Usually safe for bounded retries, considering consistency and load |
| Idempotent writes by fixed key | Can be retried under a tested policy if uniqueness/semantics are guaranteed |
| Incrementing counters, money transfers, appending events without deduplication | Risk of duplicate side effects; requires operation ID, unique constraint, deduplication, or business safeguards |
| Multi-operation transactions | Must follow engine/driver retry rules and account for ambiguous commit outcomes |

**Spring Data does not automatically make non-idempotent operations safe to retry.** A custom access layer can accept an **operationId** and translate it into an appropriate write condition; the engine and data design must support duplicate detection.

### 8.3. Transaction Boundaries Do Not Arbitrarily Span Multiple Databases

In MongoDB, multi-document transactions can be supported under appropriate deployment conditions. Neo4j provides transactions for graph operations. Cassandra provides consistency levels and conditional writes/LWT with distinct semantics; Redis provides operation-level atomicity and MULTI/EXEC, which are not equivalent to all SQL transaction behaviors.

A Spring **@Transactional** annotation only takes effect for the **configured transaction manager and resource**. It does not by default create an atomic transaction across MongoDB, Redis, Cassandra, and Neo4j simultaneously.

For example, suppose a service saves an order in MongoDB and writes a cache key in Redis: if MongoDB succeeds and Redis fails, there is no default shared commit to roll back both. You should identify the **primary source of truth**, treat the cache as regenerable data when appropriate, and design invalidation/retries or asynchronous synchronization with reconciliation mechanisms. For cross-system business flows requiring stronger guarantees, consider outbox/event workflows or purpose-built compensation models.

### 8.4. Translating Exceptions Without Obscuring Root Causes

High-level libraries can translate driver exceptions into a unified framework exception hierarchy. The adapter, in turn, can surface business-meaningful errors such as **CustomerNotFound**, **OptimisticConflict**, or **StoreTemporarilyUnavailable**. Translation must preserve meaning:

- Data not found is a valid outcome of many read operations, usually represented by **Optional.empty()**, not a system error.
- Duplicate key or constraint violations can be translated into business conflict errors when appropriate.
- Timeouts or lost connections may be transient errors, but specifically for writes you must preserve the fact that the “outcome is uncertain.”
- Query/schema/programming errors must be detected and fixed at the root; they should not be retried indefinitely.
- Never expose passwords, tokens, or sensitive data through exceptions and logs.

Placing consistent error mapping in the adapter prevents services from needing to know specific exception names from MongoDB/Redis/Cassandra/Neo4j, while technical logs/traces retain the details needed for investigation.

## 9. Choosing the Abstraction Level: Driven by Requirements, Not Habit

| Context | Suitable starting point | Why |
| --- | --- | --- |
| Small Java tool, few queries, no Spring | **Direct driver/client** | Easy to understand actual operations, minimal framework dependencies |
| Spring application mostly doing document/entity CRUD | **Spring Data Repository** | Reduces boilerplate mapping and routine operations |
| Need specialized aggregations/Cypher/CQL/Redis commands | **Template or driver** inside an adapter | Controls queries and engine options |
| Multiple services sharing access logic, risk of scattered persistence code | **Port + custom adapter** | Centralizes business contracts, errors, mapping, and testing |
| Need to manage vendor cluster/tier | **Management SDK/API**, preferably in deployment/operations layer | Separates infrastructure provisioning permissions from business read/write permissions |
| Planning to migrate between two NoSQL engines with different models | **Re-evaluate data model and queries first**, then design adapter | Each engine has its own semantics, transactions, and scalability characteristics |

In practice, these can be combined: **business port → custom adapter → Spring Data Template → driver → engine**. Other adapters may call the driver directly. The goal is not to maximize the number of layers, but to keep decisions **where there is sufficient context**.

### A Quick Test to Decide Whether a Separate Port Is Needed

Ask: if the connection method, schema, or backend changes, how many services must be modified? If only one small service contains one query and has no isolation requirement, adding an interface may not yet be necessary. If the same access decision is scattered across multiple services, or the domain needs a stable contract such as **findActiveSession**, **appendDeviceEvent**, or **listDirectContacts**, port/adapter usually brings practical benefits.

## 10. Configuration, Security, and Observability in Java Applications

### 10.1. Configuration Should Live Outside Code

Drivers require endpoints, credentials, certificates, timeout options, local datacenters, or routing depending on the system. Fetch them from configuration/secret managers and provide them to the client at initialization:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

String uri = System.getenv("MONGODB_URI");
if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("Missing MONGODB_URI");
}

MongoClient mongoClient = MongoClients.create(uri);
// Register mongoClient as a shared dependency;
// close on application shutdown.
~~~

This initialization snippet omits closing the client because its lifecycle is delegated to the application container or bootstrap; when using try-with-resources in short-lived programs, the client is closed at the end of the scope. Avoid logging URIs that contain passwords. Timeout, TLS, identity, truststore, and consistency level configurations must be verified against the specific database engine, version, and deployment environment.

### 10.2. Capturing the Right Operational Signals

For every access operation, measure **query latency**, error counts by category, retry counts, pool wait latency, queued requests, and success/failure per use case. Where appropriate, attach a correlation ID to logs/traces to link HTTP requests or messages to database queries, while avoiding logging personal data and secrets.

Metrics from Java alone are not enough: combine them with engine metrics such as slow queries, replication status, Redis memory usage, Cassandra compaction/partition pressure, and Neo4j traversal/index plans. A query that is fast on small data can still fail as partitions or graphs grow.

## 11. Testing Each Boundary According to Its Purpose

| Scope | What needs to be proven | Appropriate testing approach |
| --- | --- | --- |
| **Service/use case** | Business rules, not-found branches, authorization checks, and error reactions | Unit tests with fake/mock **CustomerProfileStore** |
| **Adapter + library** | Mapping, filters, transactions, TTL, exceptions, and actual queries used | Integration tests against an engine or test service with matching semantics |
| **Engine + schema** | Indexes, partitions, consistency, query plans, latency, concurrency | Tests with representative datasets and contention scenarios |
| **Operations** | Failover, timeouts, network partitions, reconnects, backup/restore | Fault drills in a test environment |
| **Swapping implementations** | Two adapters implementing the same critical business contract | A contract test suite re-run for each applicable implementation |

A unit test with a mock repository only proves the service calls the mocked API; it will not detect a CQL query with the wrong partition key or a Redis key missing a TTL. Conversely, integration tests hitting a real database do not replace verifying business logic in the service.

### Suggested Cases to Include in Contract Tests

1. Save a profile with a new ID, read back the exact data.
2. Save the same ID again following the defined update rules; no unintended records created.
3. Reading a non-existent ID returns a clear result.
4. A missing or null field is mapped according to a consistent convention.
5. Concurrent updates are handled according to version/atomic update rules if required by the business.
6. A timeout during a write does not lead to retries causing duplicate data.
7. After failover, connections recover and retries respect time limits.

Not every contract can be shared across all backends: for Redis sessions, test TTL and revocation; for Cassandra, partition distribution and event ordering; for Neo4j, relationship direction and traversal results. These tests should focus on **the semantics the service relies on**, not merely mirror how the adapter happens to be coded.

## 12. Design Scenario: User Activity Tracking System

Suppose a Java system serves these needs:

- **Profile:** look up customer profiles and search by indexed attributes, stored in MongoDB.
- **Session:** access by token, expire by TTL, and revoke quickly, stored in Redis.
- **Events:** read activity history by user and time at large scale, considering Cassandra if the access pattern fits.
- **Relationships:** query which accounts a user is connected to along edges, considering Neo4j.

In the application service, instead of mixing BSON, Redis keys, CQL, and Cypher in one method, separate contracts can be used:

~~~java
public interface CustomerProfileStore {
    java.util.Optional<CustomerProfile> findById(String customerId);
    void save(CustomerProfile profile);
}

public interface SessionStore {
    java.util.Optional<String> findActiveUser(String token);
    void revoke(String token);
}

public interface ActivityHistory {
    void append(String userId, String eventId, java.time.Instant at);
}

public interface RelationshipQueries {
    java.util.List<String> findDirectContacts(String userId);
}
~~~

These interfaces are examples describing requirements, not a mandate to use four databases. Deciding to use multiple datastores only makes sense when the benefits for access patterns outweigh the costs of operations, data synchronization, security, observability, and error handling.

A “user registration” workflow does not automatically have a transaction spanning all four systems. You should determine where primary data lives, which projections/caches can be regenerated, the event synchronization path, and behavior when a dependency is temporarily unavailable.

## 13. Common Misconceptions to Avoid

**“Driver, SDK, Spring Data, and custom repository are four mutually exclusive options.”** False. They can sit along the same access path; SDKs vary in scope depending on the vendor.

**“If Spring Data Repository works, there is no need to understand database commands.”** False. Engine partitions, indexes, TTLs, consistency, transactions, and query plans still determine performance and correctness.

**“Writing a custom repository means writing a custom driver.”** False. A custom adapter typically uses a driver or Spring Data, without reimplementing protocols or connection pools.

**“Using an interface gives complete freedom to swap databases.”** Insufficient. An interface isolates the Java API; migrating from MongoDB to Cassandra or Redis to MongoDB may require redesigning the data model, queries, and semantics.

**“Adding @Transactional guarantees atomicity across multiple NoSQL systems.”** False. Guarantees depend on the specific transaction manager, resource, and engine; there is no default shared commit.

**“Enabling retries in the SDK solves all timeouts.”** False. For non-idempotent writes, retrying when the outcome is uncertain can duplicate business side effects.

## 14. Practice Questions

**Question 1.** A Spring Boot application uses **MongoRepository** to store customers. Identify the roles of the repository, the driver, and the MongoDB engine; where should the rule “a locked customer cannot be renamed” be placed?

**Question 2.** A cloud platform provides an SDK to provision Redis clusters and manage backups. The Java application already uses Lettuce for session operations. Does that SDK necessarily replace Lettuce on the session read/write path?

**Question 3.** A service uses **CassandraRepository** but queries by a field outside the partition key, returning slow results. Does switching directly to **CqlSession** guarantee fixing the issue?

**Question 4.** Two concurrent requests read the same old customer, each modifies one attribute, and both call **replaceOne** on the entire document. What problem occurs, and at which layer should it be fixed?

**Question 5.** A service saves an order to MongoDB, then updates a cache key in Redis. Redis fails after MongoDB has written successfully. Does **@Transactional** on the service ensure both roll back together?

**Question 6.** A team wants to replace Neo4j Java Driver with Spring Data Neo4j to reduce mapping code. What must still be checked regarding Cypher, relationships, and transactions?

### Suggested Answers

1. **MongoRepository** is the Spring Data API; the driver sends operations to MongoDB; the engine executes them and stores data. The customer-lock rule is a business rule, so it belongs in the domain/application service and should be enforced with an appropriate update design if guarantees under write contention are needed.
2. No. A management SDK and a data client serve different purposes; Lettuce can continue communicating with Redis. Check the API scope and permissions of each component.
3. No. You must re-examine the data model, partition/clustering keys, and access patterns. The driver or repository is only how Java sends commands.
4. A **lost update** can occur. Design an atomic update or optimistic locking/versioning according to engine semantics; the adapter must issue the appropriate command, and the service defines the conflict policy.
5. There is no default atomic transaction across MongoDB and Redis. You need to define the primary data source, safe retry/invalidation, synchronization mechanisms, and handling of divergent states.
6. You still need to verify query semantics, relationship directions, cardinality, indexes, transaction boundaries, concurrency, and error handling; changing frameworks does not change Neo4j's graph engine mechanics.

## Conclusion

**Native drivers** handle communication with the engine; **SDKs** are toolkits whose scope must be verified; **Spring Data** raises the level of data operations within the Spring ecosystem; **custom access layers** define business-aligned boundaries and isolate infrastructure details. When integrating NoSQL in Java, choose just enough abstraction, place queries and mappings in the right place, manage client lifecycles properly, and verify consistency, transactions, retries, and errors on the actual database management system being used.
