# What Is Non-Relational Data Access and Where Does It Sit in Application Architecture?

## 1. What Question Does This Lesson Answer?

In a Java application, data is not always stored as tables linked by foreign keys. A user profile might be a JSON document in MongoDB, login session state might be a key–value pair in Redis, large-scale event history might be organized by partition key in Cassandra, and relationships between users and products might be represented as a graph in Neo4j.

**Non-relational data access** is the work an application performs to **connect, represent, query, read, write, update, and handle errors** when working with these data stores. It encompasses both deciding which data model to use and how to integrate the store into software architecture. A call to MongoDB or Redis is just one step in the entire process.

After this lesson, you should be able to:

- Distinguish the concept of *data access* from *non-relational databases* and from business logic.
- Identify four common model families: **document**, **key–value**, **wide-column**, and **graph**.
- Point out the positions of **port/repository, adapter, driver, and database** in a layered Java application.
- Explain the journey of a read/write request, from the API to the data store and back.
- Ask the right questions when selecting a data store, designing queries, and troubleshooting incidents.

The scope of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module is accessing NoSQL from Java, featuring representative technologies **MongoDB, Redis, Cassandra, and Neo4j**, while also examining indexing, consistency, transactions, scaling, and error handling. This opening lesson focuses on building the architectural picture; how to write queries and optimize specifically for each database engine will be explored in dedicated topics.

## 2. Understanding Non-Relational Data Correctly

### 2.1. Non-Relational Does Not Mean Unstructured

In the relational model, data is typically organized into tables with rows, columns, keys, and relationships; SQL is the common query language. Non-relational systems use other ways of organizing data, such as nested documents, key-based data items, partitioned rows, or nodes and edges in a graph.

A NoSQL system can still have:

- **A schema**, whether enforced in the application, in the database, or both.
- **Indexes, constraints, and data validation rules**, with capabilities varying across products.
- **Transactions and consistency guarantees**, though the scope and mechanism depend on the system, configuration, and operation type.
- **A query language**, for example the MongoDB Query API, Cassandra's CQL, or Neo4j's Cypher.

Therefore, you should not equate the statements “NoSQL”, “no data design needed”, “no transactions”, and “always eventually consistent”. All of these can lead to wrong architectural decisions.

### 2.2. “Access” Is a Chain of Responsibilities

For example, a request to “read a user's UI preferences” passes through the following steps:

1. **API** receives the request, authenticates the user, and validates input data.
2. **Use case/application service** decides which business logic to execute.
3. **Port/repository interface** expresses the needed data operation, such as finding preferences by user ID.
4. **Adapter** translates that call into MongoDB-specific operations.
5. **Driver** manages the protocol, connections, timeouts, and data exchange with the server.
6. **Database** executes the query; the adapter converts the result into a model the application understands.
7. **Application** applies business rules and returns the result to the API.

Along the way, authorization, type mapping, time limits, conditional retries, error observability, and consistency requirements also need to be considered. These are all part of data access design.

## 3. Four Storage Models and Typical Access Patterns

| Model | Representation | Common Access Patterns | Common Java Integrations | Best Suited When |
|---|---|---|---|---|
| **Document** | Documents consisting of fields and nested structures | Find by field, filter, update document, aggregation | **MongoDB** via Java driver or Spring Data MongoDB | Object/aggregate-shaped data with flexible structure, often read together |
| **Key–value** | Keys mapped to values or data structures | GET/SET, TTL, counters, sets, atomic command-level operations | **Redis** via Lettuce, Jedis, or Spring Data Redis | Caches, sessions, temporary state, counters, and fast key-based lookups |
| **Wide-column** | Tables distributed by partition key, with data sorted within a partition by clustering key | Reads/writes based on partition keys and pre-designed queries | **Apache Cassandra** via Java driver | High write volume, distributed across many nodes, queries with clear predictable access paths |
| **Graph** | Nodes, relationships, and properties | Path finding, neighbor expansion, relationship traversal | **Neo4j** via Java driver or Spring Data Neo4j | Multi-hop relationships are central to the problem |

This is a classification by dominant access model, not an absolute boundary. For example, Redis has many data structures beyond simple strings; MongoDB supports aggregation; Cassandra uses CQL which looks like SQL, but query and partition modeling differ significantly.

### Example: One Requirement, Four Representations

Suppose an e-commerce system has the following needs:

- **MongoDB:** stores order records, including line items read together with the order; looks up orders by ID and queries by buyer using appropriate indexes.
- **Redis:** caches active shopping carts using keys with expiration; designs how to refresh or invalidate when source data changes.
- **Cassandra:** stores browsing activity by user and time window, with partition keys and clustering keys serving exact reporting queries.
- **Neo4j:** stores user–product–category relationships to query interaction chains and related recommendations.

There is no requirement to use all four stores in one system. Increasing the number of data stores also increases operational, monitoring, security, and synchronization costs. **Start from actual query patterns, and only then choose a storage model.**

## 4. Where the NoSQL Access Layer Sits in Java Architecture

In layered, hexagonal, or clean architecture, storage technology typically lives in the **infrastructure/data adapter**. The application side expresses access needs through a business-meaningful interface, rather than forcing use cases to know database-specific commands or data types.

~~~mermaid
flowchart TD
    A["HTTP API / Messaging / Scheduled job"] --> B["Application service / Use case"]
    B --> C["Port: data access interface"]
    C --> D["Adapter: MongoDB / Redis / Cassandra / Neo4j"]
    D --> E["Java driver / Spring Data integration"]
    E --> F[("Non-relational data store")]
    B --> G["Domain model and business rules"]
    D --> H["Mapping: domain ↔ storage model"]
~~~

**Source code dependencies** are typically designed as follows:

- **Domain** contains business concepts and rules; avoid depending on `Document` classes, Redis commands, or Neo4j `Node`.
- **Application** orchestrates use cases and depends on port interfaces.
- **Infrastructure** implements ports; holds details of collections, keys, partitions, queries, drivers, and connection configuration.
- **API/controller** translates external protocols into application calls; does not directly execute queries and business decisions itself.

The diagram above illustrates the **runtime call flow**; in terms of source code dependencies, the adapter implements the interface defined by the application/domain side. This allows changing storage mechanisms, writing tests with fake adapters, and keeping business logic easy to understand. For small applications, creating too many layers is not necessary; the core point is keeping responsibility boundaries clear.

### 4.1. How Do Port, Adapter, and Driver Differ?

| Component | Question It Answers | Example |
|---|---|---|
| **Port** | “Which data operations does the application need?” | Find preferences by user ID, save preferences |
| **Adapter/repository implementation** | “On which store and with which queries is that operation executed?” | Read collection and replace document in MongoDB |
| **Driver/client** | “Over which connection and protocol are commands sent to the server?” | MongoDB Java Sync Driver, Neo4j Java Driver |
| **Data model/mapper** | “How do we convert back and forth between application types and storage types?” | UserPreferences ↔ BSON Document |
| **Database** | “Where are commands executed and data persisted?” | MongoDB collection, Redis key, Cassandra table, Neo4j graph |

In Spring Boot, Spring Data libraries can provide repository abstractions and auto-implement many operations. Even when using this abstraction, you still need to understand the actual queries, indexes, network costs, and consistency semantics underneath.

## 5. Java Example: A Use Case with MongoDB

Suppose the application stores a user's UI preferences in a collection. The application side only wants to work with the **UserPreferences** object; persisting it with MongoDB is the adapter's responsibility.

### 5.1. Application-Side Model and Port

~~~java
import java.util.Optional;

// Example uses Java 17+; place these types in appropriate files in your project.
record UserPreferences(String userId, String theme, String locale) {}

interface UserPreferencesStore {
    Optional<UserPreferences> findByUserId(String userId);
    void upsert(UserPreferences preferences);
}

final class ChangeUserPreferences {
    private final UserPreferencesStore store;

    ChangeUserPreferences(UserPreferencesStore store) {
        this.store = store;
    }

    void execute(String userId, String theme, String locale) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }
        if (!"light".equals(theme) && !"dark".equals(theme)) {
            throw new IllegalArgumentException("unsupported theme");
        }
        store.upsert(new UserPreferences(userId, theme, locale));
    }
}
~~~

The **UserPreferencesStore** interface states *what the system needs* without requiring the business layer to know about BSON, collections, or MongoDB commands. In a real system, user identity must be authenticated and ownership verified before changing preferences; the example simplifies HTTP and security to clarify the storage boundary.

### 5.2. Adapter Implemented with MongoDB Java Sync Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.ReplaceOptions;
import org.bson.Document;

import java.util.Optional;

import static com.mongodb.client.model.Filters.eq;

final class MongoUserPreferencesStore implements UserPreferencesStore {
    private final MongoCollection<Document> collection;

    MongoUserPreferencesStore(MongoDatabase database) {
        this.collection = database.getCollection("user_preferences");
    }

    @Override
    public Optional<UserPreferences> findByUserId(String userId) {
        Document doc = collection.find(eq("_id", userId)).first();
        if (doc == null) {
            return Optional.empty();
        }
        return Optional.of(new UserPreferences(
            doc.getString("_id"),
            doc.getString("theme"),
            doc.getString("locale")
        ));
    }

    @Override
    public void upsert(UserPreferences preferences) {
        Document doc = new Document("_id", preferences.userId())
            .append("theme", preferences.theme())
            .append("locale", preferences.locale());

        collection.replaceOne(
            eq("_id", preferences.userId()),
            doc,
            new ReplaceOptions().upsert(true)
        );
    }
}
~~~

Notable points:

1. **Collection and BSON** appear only inside the adapter. The application layer receives back `UserPreferences`.
2. Querying by **_id** uses the unique index automatically created by MongoDB for this field. This is an example with a clear access path; querying by other fields requires considering separate indexes.
3. **replaceOne(..., upsert(true))** creates the document if it does not exist or replaces the entire matching document. The example chooses full-document replacement; when you only want to update a few fields, consider **updateOne** with appropriate operators to avoid unintentionally dropping fields.
4. A single write command has atomic semantics within the scope of one document in MongoDB. That does not automatically guarantee an atomic transaction with publishing an event or writing to another data store.
5. The example does not yet handle versioning, concurrent updates, timeouts, or error mapping. In a system with multiple concurrent writers, you need to clearly define overwrite-protection strategies and retry conditions.

**Where to initialize connections:** applications typically create a configured **MongoClient** and manage its lifecycle at the infrastructure layer (for example, a Spring bean), then pass **MongoDatabase** to the adapter. Do not create a new client for each HTTP request. Credentials and URIs must come from an appropriate configuration/secret mechanism, not hardcoded in source code.

### 5.3. What If You Switch to Another Technology?

The use case and interface can remain unchanged, while the adapter and storage model will change:

- **A Redis adapter** might store serialized data under a key like `user-preferences:{id}`, requiring a defined TTL and a way to read multiple fields.
- **A Cassandra adapter** needs to define the partition key, allowed query forms, and table structure serving read/write cases.
- **A Neo4j adapter** would fit better when the primary data domain consists of nodes and relationships to traverse, and makes little sense if only storing a few simple key–value pairs.

Swapping adapters is not always “swapping a library”: each store has its own update semantics, indexing, consistency, and limits. An overly generic port design, such as “run any query”, often hides these critical differences.

## 6. Access Design Starts from Business Questions

Take a system that needs to store orders as an example:

| Question to Answer | Impact on Design |
|---|---|
| Do we need to read the entire order with its line items by order ID? | Can consider embedding line items in the order document; determine size limits and update style |
| Do we need to list the 20 most recent orders for a user? | Need a query model by user and timestamp, along with an appropriate index/ordering |
| How many orders per second and how long does data grow? | Affects throughput, storage size, partitioning, and retention policy |
| Do concurrent actors update the same order? | Need to consider conditional updates, versioning, and transaction scope |
| After writing, who needs to immediately read the latest result? | Need to determine consistency requirements and acceptable lag |
| Can orders be lost or are they just regenerable cache? | Determines the authoritative data source, durability, backup, and recovery |

Choose based on **access patterns**: which operations are common, which keys are available, which conditions are searched by, what the volume is, and what latency must be met. That is why NoSQL design sometimes starts from concrete queries before selecting the storage structure.

### Not All Data Should Live in One Store

An application may use a relational database as the authoritative source for payments, MongoDB for certain document aggregates, and Redis for caching. Using multiple technologies is called **polyglot persistence**. It is beneficial when each store solves a clear need, but requires corresponding synchronization, error control, and operational mechanisms.

For example, authoritative order data resides in database A, while Redis only holds a copy to speed up reads. When an order changes, the application must decide how to refresh or invalidate the cache. Writing to database A and Redis cannot be treated as an atomic transaction simply because both are called inside the same Java method.

## 7. Technical Differences That Directly Affect Architecture

### 7.1. Data Organization and Querying

**MongoDB:** Documents are convenient when nested data is commonly read/written together. However, embedding too much data bloats documents; referencing too much can increase the number of reads. You need to know which fields are filtered/sorted, indexes, and document size limits.

**Redis:** Common read paths start from a specific key. TTL and eviction policies help manage caches, but also mean data can disappear if designed as cache. You should not assume every Redis configuration guarantees durability like an authoritative source system; persistence and replication modes must be examined.

**Cassandra:** Querying depends heavily on partition keys and clustering keys. Poor partition design can cause hotspots or oversized partitions. CQL has familiar syntax but does not provide the same ad-hoc joins/queries as a typical RDBMS.

**Neo4j:** When questions center around “who is connected to whom across how many hops”, representing data as nodes and edges is convenient. You need to determine traversal starting points, path lengths, constraints, and indexes for entry nodes; unbounded graph queries can be very expensive.

### 7.2. Consistency Is Not a Single Switch

When saying “read the latest data”, you must ask **where, after which operation, with which configuration, and with which read type**. A few examples:

- MongoDB has **read concern/write concern** levels and topology-based read preferences; these options affect durability, visibility, and failure behavior.
- Cassandra allows configuring **consistency level** per operation, trading off replica acknowledgments, latency, and availability; compare-and-set conditional writes use different semantics from regular writes.
- Redis has atomic per-command operations and its own transaction/script capabilities, but updating two independent systems concurrently still requires coordination mechanisms.
- Neo4j supports ACID transactions within the database scope according to the guarantees defined in its documentation.

Do not make blanket claims of “strong consistency” or “eventual consistency” for the entire application based solely on a product name. Actual guarantees must be tied to the read/write path, topology, configuration, and failure cases.

### 7.3. Distributed Transactions and Failures

A flow to “write an order then emit an event” can fail after the database write succeeds but before the broker receives the event. Conversely, the application may time out on write and **not know** whether the database applied the command. Common design approaches include:

- **Idempotency:** retrying the same request multiple times without creating unintended side effects; for example, using a unique business ID.
- **Conditional updates/versioning:** preventing a later writer from silently overwriting an earlier writer's changes.
- **Outbox/event-driven synchronization:** coordinating authoritative source updates with recoverable event publishing when cross-system synchronization is needed.
- **Bounded retries:** retrying only recoverable cases, with backoff and consideration for idempotency; never infinitely retrying all errors.

These are concerns of both the application and infrastructure, not just the driver.

## 8. Read and Write Paths in Real Applications

Reads and writes can have very different characteristics. Example profile read flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant R as Repository adapter
    participant D as Database
    C->>A: GET /profiles/{id}
    A->>R: findById(id)
    R->>D: Query by key/index
    D-->>R: Document or not found
    R-->>A: Optional<Profile>
    A-->>C: Valid data or 404
~~~

During implementation, several cross-cutting decisions must be stated clearly:

| Concern | Design Questions to Answer |
|---|---|
| **Connections** | Are clients shared and lifecycle-managed properly? How are pools, timeouts, and TLS configured? |
| **Data mapping** | How are missing fields, wrong types, and old/new schemas handled? |
| **Performance** | Which keys/indexes does the query use, how many round trips, and are results bounded? |
| **Consistency** | What results must be read immediately after a write? Are caches or replicas in the read path? |
| **Security** | Who is allowed to read/write, are DB accounts granted least privilege, and is sensitive data protected? |
| **Error handling** | How do you distinguish not found from timeouts, connection errors, update conflicts, and invalid data? |
| **Observability** | Are latency, error rate, timeouts, slow queries, saturation, and per-operation traces monitored? |

A **not found** result usually belongs to a valid business flow (e.g., 404); **timeouts** and **connection failures** are access failures. Returning empty data for every exception hides failures. In synchronous APIs, whether to return 5xx, allow retries, or fall back to stale cached data must be based on specific business requirements.

### Difference Between Cache and Authoritative Source

~~~mermaid
flowchart LR
    A["Application"] --> B{"Cache hit?"}
    B -- "Yes" --> C["Return cached data"]
    B -- "No" --> D["Read authoritative source"]
    D --> E["Write cache with appropriate TTL/scope"]
    E --> F["Return result"]
~~~

The diagram shows a simple **cache-aside** pattern. It does not yet depict concurrent writes, cache stampede, stale cache entries, or policies for not caching empty results. For update operations, you must clearly specify cache invalidation and acceptable synchronization lag; Redis does not automatically know that a MongoDB document has just changed.

## 9. Common Mistakes When Starting with NoSQL

| Misconception / Flawed Design | Better Perspective and Approach |
|---|---|
| “NoSQL doesn't need a schema.” | Data still has a contract for fields, types, and versions; design validation and data evolution. |
| “We got a new database, let's move every table to it.” | Compare by query types, transactions, operational capability, existing data, and migration cost. |
| “Using a repository means we don't need to understand queries.” | Inspect generated commands, indexes, round-trip counts, pagination, and result limits. |
| “Just add more nodes to speed things up.” | Skewed partitions, hotspots, bad queries, and network bottlenecks can still limit performance. |
| “A timeout means the write failed.” | A timeout can happen after the server already wrote the data; design idempotency and state verification when needed. |
| “Cached data is identical to the authoritative source.” | Account for/bound stale data, TTL, invalidation, and cache miss scenarios. |
| “Business queries belong in the controller.” | Put use case logic in the application layer and technical access in the appropriate adapter/repository. |

## 10. Self-Practice Exercise

**Context:** You are designing a Java service that stores account profiles, login session tokens, product view history, and a user-follow relationship network.

1. Write down **three primary queries** for each data type, including input keys, search conditions, and latency requirements.
2. Choose the document, key–value, wide-column, or graph model for each need; explain why. You may keep some data in a relational system or consolidate stores if appropriate.
3. Draw the **controller → application → port → adapter → driver → database** flow for one read operation.
4. Identify which data is the **authoritative source**, which data is regenerable, and what happens if the cache fails or a write command times out.
5. Name one required index/partition key and one concurrent update scenario that needs control.

**A reference option:** profiles read as a whole can be stored as documents; short-lived sessions can use key–value with TTL; massive event history can consider wide-column partitioned by query pattern; multi-hop relationship networks can consider a graph. This is an initial architectural hypothesis: the final decision must be based on traffic, data size, transactional business logic, and actual operational requirements.

## 11. Takeaways Before Diving into Drivers

NoSQL access in Java is **an architectural boundary** connecting business requirements with a concrete storage model. Start from what data the application needs to read and write; choose the model, keys, and indexes that serve those questions; express the needs through a meaningful port; implement access in an adapter using the appropriate driver; then verify consistency, durability, security, performance, and failure behavior.

Once you understand the position and responsibility of each layer, you have the foundation to learn MongoDB, Redis, Cassandra, and Neo4j operations without confusing query syntax with architectural decisions.
