# Distinguishing Storage Model, Database Engine, Driver, and Access Library

When programming Java with NoSQL, phrases like “using MongoDB”, “using MongoDB Java Driver”, and “using Spring Data MongoDB” refer to **different decisions**. MongoDB is a database management system; MongoDB Java Driver is the component that enables Java to communicate with that database; Spring Data MongoDB provides a higher-level API and mapping mechanism. Meanwhile, **document** is the data model that MongoDB implements.

Distinguishing these four concepts helps you select technologies based on query requirements, understand what a library actually does, anticipate operational costs, and pinpoint the true root cause when a program encounters errors.

After this lesson, learners can:

- Identify the **data model**, **database engine**, **driver**, and **access library** in a Java application.
- Explain the relationships between document/MongoDB, key-value/Redis, wide-column/Cassandra, and graph/Neo4j.
- Distinguish replacing a Java library from replacing a database engine or changing a data model.
- Determine which layer governs indexing, consistency, transactions, scaling, and error handling.
- Choose a reasonable starting point between using a driver directly and using a higher-level access library.

## 1. Four Concepts Answering Four Different Questions

| Concept | Primary Question | Nature | Examples in Java/NoSQL |
| --- | --- | --- | --- |
| **Storage model / data model** | What logical structure is data organized and queried under? | Conventions for representing data and suitable query operations | Document, key-value, wide-column, property graph |
| **Database engine / server** | What software actually receives queries, manages data, and executes operations? | A system running as a process or cluster with storage, indexing, concurrency, replication, and recovery mechanisms | MongoDB, Redis, Apache Cassandra, Neo4j |
| **Native driver / client** | How does the Java program connect to and exchange requests with the engine? | A Java-side library that understands the protocol, sends commands, receives results, manages connections, and converts data types | MongoDB Java Driver, Lettuce, Apache Cassandra Java Driver, Neo4j Java Driver |
| **High-level access library** | How do developers want to interact with data via APIs, object mapping, or repositories? | An abstraction layer aiding application integration, query construction, data mapping, and lifecycle management | Spring Data MongoDB, Spring Data Redis, Spring Data Cassandra, Spring Data Neo4j |

**Terminology note:** Here, “storage model” refers to how data is organized *at the logical level*. It is not synonymous with an **internal storage engine** or on-disk write structures such as B-tree, LSM-tree, or SSTable. For example, MongoDB is a document-model database engine; WiredTiger is an internal storage engine that MongoDB may use. They sit at different conceptual levels.

An application can use a driver directly or use a high-level library built on top of the driver:

~~~mermaid
flowchart LR
    A["Java application"] -->|"Direct API"| D["Driver / client"]
    A -->|"High-level API"| L["Access library"]
    L -->|"uses driver or client"| D
    D <-->|"protocol and data"| E["MongoDB / Redis / Cassandra / Neo4j"]
    E -.->|"implements logical model"| M["Document / key-value / wide-column / graph"]
~~~

In the diagram, the **logical model is a concept**, not a network service that the application calls. Both the driver and the library are code running inside or alongside the Java application; the database engine typically runs as a separate process or service cluster.

## 2. Storage Model: Choosing Representation by Query Pattern

A data model suggests how to group information, define identifiers, express relationships, and satisfy queries. It is not the name of a product.

| Model | Data Unit and Typical Access | Example Needs | Early Design Points |
| --- | --- | --- | --- |
| **Document** | Documents containing fields, nested objects, and arrays; read/write by document, filter and aggregate by field | Customer profiles, orders with multiple line items | Embedding vs. referencing, document size, indexes on queried fields |
| **Key-value** | Look up values or data structures based on a key; operations usually start from a known key | Sessions, caches, counters, rate limiting | Key naming, TTL, value size, uniqueness, and expiration mechanism |
| **Wide-column** | Rows organized by partition key and clustering columns; optimized for reads within a designed partition | Events by device and time, activity history by account | Which partition queries start from, order within partition, load distribution |
| **Graph** | Nodes, relationships, and properties; querying relationships and paths in a graph | Connection recommendations, service dependencies, detecting linked transaction chains | Relationship types, edge direction, traversal starting point, and traversal depth |

For example, the same business scenario “customer purchases product” can be represented in multiple ways:

- Document: an order containing a list of purchased products.
- Key-value: key **cart:customer-42** holding a temporary shopping cart and expiration time.
- Wide-column: partitioned by **customer_id**, with order rows sorted by timestamp.
- Graph: **Customer** and **Product** nodes connected by a **PURCHASED** relationship to query connections.

The four options serve **different query patterns and data lifecycles**. There is no rule that all enterprise data must reside in a single model or a single database engine.

**NoSQL does not mean no schema is needed.** Documents can have flexible fields, but applications still need structural conventions and data validation. Cassandra requires clear table, primary key, and column type design. Graphs also need agreed-upon node labels, relationship types, and properties.

## 3. Database Engine: Where Operations Actually Happen

The database engine receives commands from clients, handles storage, manages indexes, enforces access control, processes concurrency, and coordinates across nodes (if configured as distributed).

| Database Engine | Prominent Model | Common Query Language / Protocol | Notable Capabilities |
| --- | --- | --- | --- |
| **MongoDB** | Document stored as BSON | MongoDB wire protocol; query/aggregation commands | Field indexes, aggregation, replica set/sharding, transactions under supported deployment conditions |
| **Redis** | Key-value and data structures (string, hash, list, set, sorted set, etc.) | RESP; commands such as GET, SET, INCR, EXPIRE | TTL, fast key-based operations, persistence/replication options depending on configuration |
| **Apache Cassandra** | Wide-column by partition and clustering | Native protocol; CQL | Partition-based distribution, multi-node replication, per-operation consistency level selection |
| **Neo4j** | Property graph | Bolt; Cypher | Relationship queries, traversal, indexes and constraints, ACID transactions within supported scope |

An engine typically includes internal components for disk/memory storage, a query optimizer, connection management, and replica synchronization. The driver **does not replace** these components.

For example: when sending a Cypher query to find a person's friends, Neo4j decides how to locate nodes and traverse relationships; Neo4j Java Driver only sends the query, passes parameters, and receives results. When using Cassandra, how partitions are distributed based on keys is a property of the data design and Cassandra cluster; the Java Driver only helps the application access the cluster following the right protocol and configuration.

## 4. Driver: The Bridge Between Java Code and the Engine

A driver is a Java library, but it is called a **driver** because its central role is native communication with the database engine. Depending on the product, a driver typically handles:

1. Opening and reusing connections, authenticating, discovering appropriate nodes, and communicating over the engine's protocol.
2. Encoding requests and decoding responses; mapping raw data into Java types such as BSON `Document`, `Row`, or `Value`.
3. Providing APIs to send commands, parameterize queries, manage sessions/transactions, and configure timeouts.
4. Reporting connection errors, query errors, and server errors; possibly supporting retries under **specific conditions**, without guaranteeing by default that every write is safe to retry.

Common examples:

| Database Engine | Common Java Driver / Client | Recognizable Signs in Code |
| --- | --- | --- |
| MongoDB | MongoDB Java Driver (sync/async/reactive depending on variant) | **MongoClient**, **MongoCollection**, **find**, **insertOne** |
| Redis | Lettuce or Jedis | **RedisClient**, **StatefulRedisConnection** (Lettuce), **Jedis** (Jedis) |
| Cassandra | Apache Cassandra Java Driver | **CqlSession**, **PreparedStatement**, **ResultSet** |
| Neo4j | Neo4j Java Driver | **Driver**, **Session**, **executeRead**, **executeWrite** |

**The driver does not determine the data model.** Switching from Lettuce to Jedis is still accessing Redis; switching MongoDB Java Driver from sync to reactive is still working with documents in MongoDB. Such a change may affect synchronous/asynchronous programming style, resource management, and error handling, but it does not automatically move data to a different model.

## 5. High-Level Access Library: Convenience for Application Development

High-level libraries typically add one or more capabilities:

- **Object mapping:** converting Java objects to documents, hashes, rows, or nodes and vice versa.
- **Template/client API:** operating through a framework-consistent API instead of calling every driver command manually.
- **Repository:** expressing read/write operations via interfaces and query methods.
- **Application integration:** configuration, dependency injection, transaction integration, exception translation, and testing support.

In the Spring ecosystem, common pairs include:

| Engine | Driver Layer | High-Level Library | Illustrative High-Level API |
| --- | --- | --- | --- |
| MongoDB | MongoDB Java Driver | Spring Data MongoDB | **MongoTemplate**, **MongoRepository** |
| Redis | Lettuce/Jedis | Spring Data Redis | **RedisTemplate**, **StringRedisTemplate** |
| Cassandra | Apache Cassandra Java Driver | Spring Data Cassandra | **CassandraTemplate**, **CassandraRepository** |
| Neo4j | Neo4j Java Driver | Spring Data Neo4j | **Neo4jClient**, **Neo4jRepository** |

A high-level library normally **relies on a driver** to communicate with the engine. Both can be dependencies in Maven/Gradle, so do not distinguish them simply because both are packaged as `.jar` files.

**Spring Data does not turn NoSQL engines into a uniform relational database.** Repository syntax may look similar, but filtering, pagination, joins, transactions, consistency, and performance depend on the specific product and data design. Java Persistence API (JPA) is a different API, primarily for object-relational mapping with relational databases; you cannot implicitly apply all JPA behaviors to the four NoSQL systems above.

## 6. Complete Example: Same MongoDB, Two Access Approaches

Suppose the application needs to store a customer with id **cus-42** and email **an@example.com** in the **customers** collection of the **shop** database. The data model and MongoDB engine **stay the same**; what differs is the Java API.

### Approach A: Using MongoDB Java Driver Directly

Example using the synchronous MongoDB Java Driver, with a MongoDB server already running at the illustrative address:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.ReplaceOptions;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

try (MongoClient client =
         MongoClients.create("mongodb://localhost:27017")) {
    MongoCollection<Document> customers = client
        .getDatabase("shop")
        .getCollection("customers");

    Document customer = new Document("_id", "cus-42")
        .append("email", "an@example.com");

    customers.replaceOne(
        eq("_id", "cus-42"),
        customer,
        new ReplaceOptions().upsert(true)
    );

    Document found = customers.find(eq("_id", "cus-42")).first();
    System.out.println(
        found == null ? "Not found" : found.getString("email")
    );
}
~~~

Here:

- **Document** belongs to the driver's BSON representation API; **customers** is the collection in MongoDB.
- **replaceOne** and **find** are operations sent to MongoDB; the upsert makes the example re-runnable without adding a new document with the same id.
- **MongoClient** is a client that needs to be closed when the application shuts down; in long-running services, a single shared client is typically created rather than opening a client per request.
- There is no **MongoTemplate** or repository; the code constructs commands directly through the driver API.

### Approach B: Using Spring Data MongoDB

In a Spring application with MongoDB connectivity configured and **MongoTemplate** injected, a Java type can be mapped to a collection:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public record Customer(@Id String id, String email) {}
~~~

In a service with a Spring-injected **mongoTemplate**:

~~~java
Customer saved =
    mongoTemplate.save(new Customer("cus-42", "an@example.com"));

Customer found =
    mongoTemplate.findById("cus-42", Customer.class);
~~~

Spring Data handles mapping the **id** field to **_id**, converting objects to MongoDB data, and invoking the underlying driver. This approach is more convenient when the application requires many entities, services, and repositories. Switching to **MongoTemplate** does not mean MongoDB starts supporting a query that the engine does not inherently support.

Both snippets describe the same write/read-by-id goal. They do not necessarily produce the **exact same wire protocol commands** or identical mapping metadata; what they share is the document model and the target MongoDB engine.

## 7. Quick Comparison Across Redis, Cassandra, and Neo4j

### Redis: Keys and Expiration Time

Example using Lettuce directly to write a session key with a 30-minute TTL:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

RedisClient client = RedisClient.create("redis://localhost:6379");
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    connection.sync().setex("session:42", 1800, "active");
} finally {
    client.shutdown();
}
~~~

With Spring Data Redis's injected **StringRedisTemplate**, the corresponding operation can be:

~~~java
stringRedisTemplate.opsForValue().set(
    "session:42",
    "active",
    java.time.Duration.ofMinutes(30)
);
~~~

Both rely on the **Redis engine** to store the key and enforce TTL. The **setex** command or template **set** operation is simply the Java way of requesting it. TTL must be designed around the session lifecycle; using a template does not by itself give every key a TTL.

### Cassandra: Querying by Partition

Suppose the **orders_by_customer** table is designed with **customer_id** as the partition key. With a shared application-wide **CqlSession**, driver code can prepare a CQL query:

~~~java
PreparedStatement statement = cassandraSession.prepare(
    "SELECT order_id, total FROM orders_by_customer "
        + "WHERE customer_id = ?"
);

ResultSet result = cassandraSession.execute(
    statement.bind(customerId)
);
~~~

**PreparedStatement** and **ResultSet** in the example belong to the Apache Cassandra Java Driver (assuming the corresponding types are imported). Spring Data Cassandra's **CassandraTemplate** or repositories can reduce mapping boilerplate, but they do not eliminate the constraint of designing partition keys around queries. In real applications, frequently used statements should be prepared and reused rather than prepared on every request.

### Neo4j: Querying by Relationships

Suppose the graph has **Person** nodes with property **id**, and **KNOWS** relationships. With a shared application-wide **Driver neo4jDriver**:

~~~java
try (Session session = neo4jDriver.session()) {
    List<String> friendNames = session.executeRead(tx ->
        tx.run(
            "MATCH (p:Person)-[:KNOWS]->(f:Person) "
                + "WHERE p.id = $id RETURN f.name AS name",
            Values.parameters("id", personId)
        ).list(row -> row.get("name").asString())
    );
}
~~~

**Session** and **Values** belong to the Neo4j Java Driver (assuming **java.util.List** and driver types are imported). The Cypher statement expresses traversal in the **graph model**; Spring Data Neo4j can support entities/repositories or **Neo4jClient**, but does not alter the meaning of relationships.

## 8. Assigning Responsibility for Performance and Reliability

Many decisions span **more than one layer**. You need to separate “the layer that provides the capability” from “the layer that configures or invokes the capability”.

| Aspect | Who Determines Core Capability? | What Can Java Control? |
| --- | --- | --- |
| **Indexes** | The engine supports index types, maintenance, and query plans; data design determines which fields/paths need indexing | Call index creation APIs, pass filter conditions, inspect query plans, avoid unsuitable queries |
| **Consistency** | The engine and replica/quorum deployment provide guarantees; guarantees differ by system | Select supported options like MongoDB read/write concern or Cassandra consistency level |
| **Transactions** | The engine defines scope, atomicity, and execution mechanism | Driver/library opens transactions, sends operations, and commits/rolls back via supported APIs |
| **Scaling** | The engine's partitioning model and clustering capabilities; key/partition design affects load distribution | Configure cluster-aware clients, pools, routing; cannot automatically fix a hot partition |
| **Latency** | Query plan, data, network, load, and system architecture | Configure pools/timeouts, reduce round-trips, batch/pipeline appropriately, choose sync vs. reactive |
| **Errors** | The engine raises errors such as constraint violations or insufficient replicas; the network can also fail independently | Driver translates errors into exceptions, supports retry policies; high-level libraries may translate to framework exceptions |

Do not infer from the word “NoSQL” that all products have identical consistency or **no transactions**. For example:

- MongoDB supports several transaction modes, including multi-document transactions under suitable deployment conditions.
- Redis has atomic single-command operations and the **MULTI/EXEC** mechanism, though you cannot assume SQL-like rollback semantics in all scenarios.
- Cassandra has tunable consistency levels and conditional operations like lightweight transactions, not equivalent to general SQL transactions across arbitrary partitions.
- Neo4j supports transactions for graph operations; query modeling and traversal cost still require separate evaluation.

These capabilities must be checked against the **specific version, cluster configuration, and operation type** at deployment time. An access library cannot create ACID or consistency properties that the engine does not provide.

## 9. Direct Driver or High-Level Library?

| Situation | Usually Reasonable Starting Point | Reason |
| --- | --- | --- |
| Plain Java app, small tool, or needing engine-specific commands | **Direct driver** | Easy to see the exact commands sent, fewer abstraction layers |
| Spring app with many entities, services, and repositories | **Spring Data** if it fits the needs well | Reduces boilerplate mapping, manages configuration, integrates with ecosystem |
| Need custom optimized queries/methods poorly expressed by repositories | **Template or driver**, can be combined | Controls queries and parameters at the needed level |
| Pipeline needing explicit backpressure control and asynchronous programming | **Reactive/async driver or suitable reactive library** | Java processing model must match load management; must verify capabilities of each stack |
| Goal is migrating from MongoDB to Cassandra or Redis | **Redesign model and queries first** | This changes the engine and data access characteristics, not just a dependency |

You can **combine** repositories for routine CRUD and lower-level APIs for specialized queries, provided transactions, contexts, and mapping are managed consistently. Choose libraries based on application needs; prior to that, choose the model and database engine based on access patterns, load, reliability, and operations.

### A Brief Decision Process

1. List actual operations: key reads, attribute filters, time-range events, relationship traversals, concurrent updates.
2. Choose the data model satisfying the primary operations and identify required schemas/keys/indexes.
3. Evaluate engines on consistency, transactions, capacity, replication, partitioning, operations, and cost.
4. Choose a driver compatible with the engine version, Java version, and sync/async/reactive model.
5. Decide whether to use a high-level library based on mapping needs, framework, and query control requirements.
6. Measure with representative datasets and queries, checking query plans, failure scenarios, and retries.

## 10. Pinpointing Errors by Layer

| Symptom | Check First |
| --- | --- |
| **Connection refused**, connection timeout, TLS or authentication errors | Endpoint/network, whether engine is serving, client/driver config, pool, credentials |
| Java reports class not found, version conflicts, property mapping errors | Dependencies and mapping/driver libraries, codec or mapping configuration |
| Cassandra query filtering outside partition key is rejected or overly expensive | Table/partition design and query shape, not just driver call syntax |
| MongoDB query slows down as data grows | Indexes, query plan, document shape, data distribution, server load |
| Duplicate writes after a timeout and retry | Idempotency of the operation, engine write semantics, and client retry policy |
| Neo4j traversal returns more results than expected | Relationship direction/type, Cypher pattern, and data cardinality |

For example: **a timeout does not confirm that a write operation failed on the server**. The client may lose connection after the server has already executed the command. If you retry an **insert** without a unique key or idempotency rule, duplicate records can be created. This is a combined problem of engine semantics, chosen command form, and driver/library retry policy.

When investigating errors, trace the path **business code → high-level library → driver → network → engine → data/indexes**, and verify what actually happened before swapping technologies.

## 11. Common Misconceptions

**“Spring Data MongoDB is MongoDB.”** False. Spring Data MongoDB runs on the Java side and uses the driver to interact with the MongoDB engine.

**“Any driver can access any NoSQL model.”** False. Drivers are built for the protocol and capabilities of a specific database engine. JDBC is a standard Java API for relational/SQL access; it is not a universal default driver for every NoSQL system.

**“Flexible documents mean no schema or index design is needed.”** False. Structural flexibility in documents does not eliminate query costs, data rules, or indexing needs.

**“Switching repositories means switching databases.”** False. For instance, moving from direct MongoDB Java Driver calls to **MongoRepository** can still use the exact same MongoDB server and collection.

**“High-level libraries are always faster than drivers.”** There is no such guarantee. Libraries can reduce development effort, but they still go through the driver, network, and engine. Performance comparisons must look at actual commands, serialization, batching, connection pooling, and query plans.

## 12. Self-Check

**Scenario 1.** A Java Spring application has a **redisTemplate** field and calls **opsForValue().get("session:42")**. Identify the model, engine, driver/client, and access library.

**Scenario 2.** A team uses **MongoRepository**. They want to switch to **MongoTemplate** to write clearer aggregations. Do they need to migrate data to a different database type?

**Scenario 3.** A Cassandra application reads events by **device_id** and time range, but queries get slower because one device emits too many events. Will switching from **CassandraRepository** to the direct driver definitely solve the problem? Which factors need inspection?

**Scenario 4.** A service finds “who user A knows” using Cypher via the Neo4j Java Driver. Which component interprets the relationship pattern, and which component transmits the query from Java?

<details>
<summary>Suggested Answers</summary>

1. Key-value/data-structure model of Redis; Redis engine; client is typically Lettuce or Jedis depending on configuration; high-level library is Spring Data Redis via **RedisTemplate**.
2. No. Both APIs work against MongoDB; you need to verify query logic, mapping, and outputs, but do not inherently have to change models or migrate data.
3. No. You need to inspect the partition key, clustering, partition size, load distribution, query time range, and table design around access patterns. The driver only controls how calls are made.
4. The Neo4j engine interprets Cypher and traverses the graph; the Neo4j Java Driver sends the query/parameters and receives the results.

</details>

## Takeaways When Building Java Applications

The **data model** determines how data is organized and queried; the **engine** executes, stores, and provides guarantees; the **driver** connects Java to the engine; and the **access library** makes coding and integration easier. Choose the model and engine based on the problem first, then pick the driver and library to fit the Java implementation. When optimizing or troubleshooting, trace back to the right layer instead of assuming changing the API will change what the database can do.
