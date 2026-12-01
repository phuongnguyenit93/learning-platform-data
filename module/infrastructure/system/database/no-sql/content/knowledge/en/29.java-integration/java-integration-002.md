# Distinguishing Native Drivers, Data Mapping Layers, Spring Data, and JDBC When Available

## 1. Why Are There Multiple Ways to Connect Java to the Same NoSQL Database?

When a Java application uses MongoDB, Cassandra, Redis, DynamoDB, Elasticsearch, Neo4j, or another NoSQL database, learners often encounter several choices:

- **Native Java driver / SDK** maintained by the vendor or community;
- **Data mapping layer (object mapping, mapper)** that converts database data into Java objects;
- **Spring Data** with `Repository`, `Template`/`Operations`, annotations, and Spring integration;
- **JDBC** if the database provides a JDBC driver or a SQL-compatible interface.

These options are **not necessarily four direct substitutes for one another**. They are usually **different layers of the same data access path**.

For example, a Spring Boot application using `MongoRepository<Customer, String>` still has the MongoDB Java driver underneath. A class using `MongoTemplate` may map objects through `MappingMongoConverter`. A BI tool using JDBC against a NoSQL system's SQL endpoint may bypass Spring Data altogether and may not even use the same protocol as the native driver.

### 1.1. Questions to Answer

1. Which layer actually opens connections and sends requests?
2. Which layer converts a `Document`, row, key-value pair, or JSON into a POJO?
3. Which layer generates queries and manages lifecycle via Spring?
4. Which layer supports specialized features: partition keys, aggregations, TTL, consistency, vector search, change streams?
5. When the application needs transactions, does the driver/API support the right scope?
6. When JDBC is present, is it talking to a real SQL server, a SQL gateway, or a translation layer?
7. When performance is needed, should `Repository` be dropped in favor of the native driver?
8. How do synchronous, asynchronous, and reactive APIs differ?

**Goal:** choose the integration layer based on access patterns and product requirements, not on the assumption that "a higher-level framework is always better."

## 2. Diagram of Java Connection Layers

A typical architecture:

```text
                    Business Service
                          |
         +----------------+----------------+
         |                |                |
         v                v                v
  Spring Data Repo   Template/Operations  Native SDK API
         |                |                |
         +--------+-------+                |
                  |                        |
                  v                        |
          Mapping/Conversion               |
                  |                        |
                  +-----------+------------+
                              |
                              v
                    Native Driver / SDK
                              |
                    Pool / Sessions / Codec
                              |
                              v
                        NoSQL Server
```

A separate JDBC path:

```text
Java application / BI Tool
          |
          v
JDBC API: Connection / PreparedStatement / ResultSet
          |
          v
Vendor JDBC driver / SQL bridge
          |
          v
NoSQL SQL endpoint, query service, or translator
          |
          v
Underlying NoSQL storage/query engine
```

Notes:

- A native SDK may **include its own built-in mapper**.
- Spring Data has multiple modules; not every module provides every abstraction or the same level of support.
- Some products offer JDBC alongside a native driver, but JDBC only makes sense within **that product's SQL/query service scope**.
- Not every NoSQL system has official SQL/JDBC support; you should not force an arbitrary JDBC driver just to keep a familiar API.

## 3. What Is a Native Driver?

A **native driver** is a Java library that speaks directly to a NoSQL system's official protocol/API, typically providing:

- Connection, endpoint, authentication, and TLS management;
- Serialization/deserialization in the wire format;
- Sending and receiving read/write commands;
- Query, paging, or cursor execution;
- Timeouts, retries, routing, and topology discovery;
- Configuration of read/write consistency or write concern where applicable;
- Sessions/transactions per the native API;
- Exposing specific error codes and metadata.

Some examples:

| System | Common native Java interface | Language/features |
|---|---|---|
| MongoDB | MongoDB Java Driver | BSON, find/aggregate, sessions, change streams |
| Cassandra | Apache Cassandra Java Driver / compatible driver branch | CQL, prepared statements, token-aware routing |
| Redis | Lettuce or Jedis | Redis commands, pipelining, pub/sub, scripts |
| DynamoDB | AWS SDK for Java v2 | Item APIs, condition expressions, transactions, streams |
| Elasticsearch | Elasticsearch Java API Client | JSON DSL, search, bulk, aggregations |
| OpenSearch | Appropriate OpenSearch Java client/SDK | Search DSL, index, bulk; version differences |
| Neo4j | Neo4j Java Driver | Cypher, sessions, managed transactions |
| Couchbase | Couchbase Java SDK | KV, SQL++/query, CAS, scopes/collections |
| HBase | HBase Java Client | Get/Put/Scan, filters, column families |
| Cosmos DB | Azure Cosmos DB Java SDK | Container/item, partition key, request options |

Package names and APIs change across versions. When writing real code, choose a **driver compatible with your server/service**, and consult the support matrix and documentation for your exact version.

### 3.1. "Native" Does Not Mean Every Request Goes Directly to One Node

A driver may:

- Use DNS/seed hosts for topology discovery;
- Route by partition key or token;
- Select read replicas based on policy;
- Perform server selection itself;
- Use HTTP transport to a managed service;
- Send queries to a coordinator;
- Retry on transient errors.

Native means using the **product-specific API / official contract**, not "manually opening a socket to a single node."

### 3.2. When to Prefer the Native Driver

- Needing new features not yet abstracted in Spring Data;
- Needing direct control over queries/paging, batches, sessions, hints, or consistency;
- Writing infrastructure libraries independent of Spring;
- Requiring optimized pipelining or bulk ingestion;
- Using async APIs with fine-grained control;
- Reading specific error codes or response structures;
- Avoiding certain framework mapping limitations.

### 3.3. Trade-offs

- More mapping and lifecycle boilerplate;
- Must standardize error handling yourself;
- Harder to keep model conversions uniform across modules;
- Easier to leak infrastructure queries into business code;
- Unit testing may require explicit adapters/fakes;
- The Java team must understand each database's native API.

**A native driver gives more control; it does not automatically make code faster or safer.**

## 4. Do Native Driver and SDK Differ?

In practice, documentation uses the two terms somewhat flexibly.

- **Driver:** usually emphasizes protocol/connections, queries, and serialization.
- **SDK:** usually refers to a broader API package including request builders, credentials, retry strategies, enhanced clients, pagination, and related services.

For example, the AWS SDK for DynamoDB should not be described as a JDBC driver. It calls the **DynamoDB service API**, with its own request models and options.

### 4.1. Do Not Mix Up APIs Just Because All of Them Are Java

```text
MongoDB Driver:
  collection.find(filter)

DynamoDB SDK:
  client.getItem(request)

Redis commands:
  commands.get(key)

Cassandra Driver:
  session.execute(preparedStatement)

Neo4j Driver:
  session.run(cypherQuery)
```

Each API represents a **different data model and access path**. A Java abstraction unifying every NoSQL engine often hides differences that determine performance and correctness.

## 5. What Is a Data Mapping Layer?

**Data mapping** converts between stored data and Java objects.

For example, a document:

```json
{
  "_id": "U42",
  "displayName": "An",
  "address": {
    "city": "Hanoi",
    "country": "VN"
  },
  "createdAt": "2026-11-14T08:30:00Z"
}
```

Java model:

```java
import java.time.Instant;

public record Customer(
        String id,
        String displayName,
        Address address,
        Instant createdAt
) {
    public record Address(
            String city,
            String country
    ) {}
}
```

A mapper handles:

```text
BSON/JSON/Row
     |
     v
Field/Type Conversion
     |
     v
Customer object
```

### 5.1. What a Mapper Can Do

- Field names: `_id` ↔ `id`;
- Null values and missing fields;
- Nested objects or collections;
- Dates/times with `Instant`, `LocalDate`, timezones;
- Enums, UUIDs, BigDecimals, binary data;
- ID types such as `ObjectId`, `String`, `UUID`;
- Custom converters/serializers;
- Polymorphic types and type discriminators;
- Constructor binding / records;
- Version metadata;
- Relationship mapping between entities where supported by the framework.

### 5.2. A Mapper Does Not Replace the Query Engine

If the database lacks an index for an access pattern, a mapper will not magically create an optimal access path. It primarily handles **data representation**, sometimes paired with a query builder.

### 5.3. A Mapper Can Exist Without Spring

The native MongoDB driver has POJO codecs; the DynamoDB Enhanced Client has bean/table schema mapping; Jackson can map JSON; the Couchbase SDK supports serialization.

Therefore, **"mapping" is not synonymous with "Spring Data."**

## 6. Mapping Differs from Relational ORM

**ORM** is typically associated with relational models like JPA/Hibernate: entity lifecycle, persistence context, table relationships, lazy loading, dirty checking, and SQL generation.

A **NoSQL data mapper** can map POJOs to documents/rows/keys, yet it **does not necessarily carry** those semantics.

Examples:

- MongoDB document embedding is not a SQL JOIN.
- Cassandra partition/clustering keys are not foreign keys.
- Redis key-value pairs do not automatically provide relationship traversal.
- A DynamoDB item with access patterns/GSIs is not a normalized relational table.
- Neo4j graph relationships have their own semantics, not relational JPA `@OneToMany`.

### 6.1. Do Not Assume Lazy Loading

If a Spring Data MongoDB entity has an `orders` field, do not assume accessing `customer.getOrders()` will generate an optimal JOIN or unconditionally lazy-load like JPA.

### 6.2. Do Not Assume Cross-Entity Transactions

Saving two POJOs with the same mapper does not guarantee those operations form an atomic transaction. Transaction scope is determined by the **NoSQL engine and API**.

### 6.3. "Object Graph" Differs from "Storage Graph"

A Java object with nested objects might be embedded into one MongoDB document, split across multiple items, or stored as graph nodes; the mapper must align with queries and invariants.

## 7. Mapping Concerns to Design Upfront

### 7.1. ID Types

MongoDB `_id` can be a BSON ObjectId or a string. DynamoDB partition/sort keys have specific types. A Cassandra primary key has composite partition + clustering keys.

Do not force everything into auto-increment `Long` like a relational database if the model does not support it or if it creates hotspots.

### 7.2. Field Names

```java
private String displayName;
```

may map to `display_name` or `displayName`. Establish a consistent naming convention and migration strategy.

### 7.3. `null` Differs from an Absent Field

In document databases, a missing field, a field with value `null`, and a field with a concrete value can interact differently with queries, indexes, and updates.

For example, a patch:

```json
{"phone": null}
```

may mean "remove the phone number," "set to null," or "do not update" depending on the API/schema. Do not leave ambiguous business semantics up to mapper defaults.

### 7.4. Dates and Timezones

Store absolute timestamps using `Instant`/epoch with an explicit unit. `LocalDateTime` carries no timezone; mappers and drivers can apply conversions that produce wrong times if configured inconsistently.

### 7.5. Numeric Precision

Money should use minor units (`long amountMinor`) or an appropriate decimal type. Do not use `double` and expect serializers to preserve exact monetary values.

### 7.6. Unknown Fields

Schema evolution can produce documents containing fields unknown to older models. Decide whether to ignore, preserve, or reject them—especially when full-document replacement risks erasing newer fields.

### 7.7. Type Metadata

Frameworks may store discriminator metadata to reconstruct polymorphic types. Control this so you do not unnecessarily leak Java class names or create fragility when renaming packages.

## 8. What Is Spring Data in the NoSQL Context?

**Spring Data** is a family of projects integrating data access with Spring, offering abstractions whose capabilities vary by module.

Typically includes:

- Mapping and converters;
- `Repository` interfaces;
- `Template`/`Operations` for flexible operations;
- Derived queries or `@Query`;
- Auditing, pagination/sorting;
- Exception translation;
- Transaction integration where supported by the database and module;
- Reactive variants for some modules.

Common NoSQL modules include:

- Spring Data MongoDB;
- Spring Data Redis;
- Spring Data Cassandra;
- Spring Data Elasticsearch;
- Spring Data Neo4j;
- Spring Data Couchbase.

**Not every NoSQL product has an official Spring Data module, and not every module has the same feature set.** DynamoDB commonly uses the AWS SDK / Enhanced Client or third-party integrations; do not assume `spring-boot-starter-data-dynamodb` is a universal core Spring Data starter.

### 8.1. Spring Data Uses the Underlying Driver

```text
Spring Boot Service
       |
       v
MongoRepository / MongoTemplate
       |
       v
MappingMongoConverter
       |
       v
MongoDB Java Driver
       |
       v
MongoDB
```

Using `MongoRepository` **does not eliminate the driver**; the framework builds on top of the driver and mapping infrastructure.

### 8.2. Spring Boot Differs from Spring Data

- **Spring Boot:** auto-configuration, starters, application lifecycle, configuration.
- **Spring Data:** APIs and infrastructure for accessing databases.
- **Native driver:** direct communication with the database.

Spring Boot can auto-configure a `MongoClient`, while business code may still use the native driver, a template, or a repository.

## 9. Repositories in Spring Data

Repositories reduce boilerplate for entity/aggregate operations.

Conceptual example:

```java
interface CustomerRepository
        extends MongoRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);

    List<Customer> findByStatus(String status);
}
```

The framework can derive queries from method names or from `@Query`, depending on the module.

### 9.1. Advantages

- Fast simple CRUD;
- Code shaped around domain repositories;
- Service tests can mock the repository interface;
- Built-in pagination/sorting at an appropriate level;
- Centralized models/converters;
- Less repetitive query-builder code in business logic.

### 9.2. Limitations

- Derived methods may not express complex aggregations, geo, or vector queries;
- Easy to lose sight of the actual query plan;
- A `findByXAndY` method still needs the right index;
- Full-document `save()` can cause lost updates without versioning;
- Transaction/consistency semantics do not become stronger than the native database;
- Repository abstractions may omit database-specific performance knobs.

### 9.3. A Repository Is Not a Network Cache

`findById()` still issues a database request. Do not assume JPA-style first-level caching or lazy relationship semantics.

## 10. Template/Operations in Spring Data

`MongoTemplate`, `RedisTemplate`, `CassandraTemplate`, `ElasticsearchOperations`, and analogous APIs allow more flexible operations than CRUD repositories.

Conceptual comparison:

```text
Repository:
  findByEmail(email)

MongoTemplate:
  Query + Criteria + Update + FindAndModify

Native driver:
  collection.findOneAndUpdate(BsonFilter, BsonUpdate, Options)
```

### 10.1. When to Use Template

- Dynamic queries with variable predicates;
- Conditional updates;
- Aggregations;
- Bulk operations;
- Projections;
- Query tuning or module-supported options;
- Wanting POJO mapping without awkward derived repository method names.

### 10.2. Template Does Not Always Expose Every Native Feature

If a Spring Data module does not yet support a server feature, you can obtain the native client/driver and call it directly through an adapter. You do not need to abandon Spring Data entirely.

### 10.3. A Single Service Can Use Multiple Layers

A practical design:

```text
CustomerRepository        -> CRUD
MongoTemplate             -> dynamic queries
MongoClient               -> new native feature / custom command
```

What matters when mixing APIs is maintaining a shared understanding of transactions, sessions, converters, and consistency.

## 11. What Is JDBC and Why Does NoSQL Sometimes Have JDBC?

**JDBC (Java Database Connectivity)** is the standard Java API for data access modeled around:

```java
Connection
PreparedStatement
ResultSet
```

It is mostly used with relational SQL, yet some NoSQL, search, and analytical engines provide a **JDBC driver or a SQL-compatible endpoint**.

For example, SQL tooling may connect to:

- A search engine's SQL query service;
- A document database's SQL/SQL++ gateway;
- An analytical engine sitting over NoSQL storage;
- A vendor- or third-party-provided bridge/translator.

### 11.1. JDBC Does Not Turn a Database Relational

A JDBC driver might accept:

```sql
SELECT id, status
FROM orders
WHERE customer_id = ?
```

and then:

- Translate it into a native query;
- Send it to a SQL endpoint;
- Execute it against the scan/query service;
- Convert documents into rows.

It **does not automatically create** foreign keys, efficient joins, ACID transactions, or a relational optimizer if the backend does not provide them.

### 11.2. Not Every NoSQL Database Has Official JDBC Support

If a product lacks a matching JDBC driver, you cannot point a PostgreSQL/MySQL JDBC URL at a NoSQL server and expect the protocol to work.

### 11.3. A JDBC Driver Need Not Share the Same Network Path as the Native Driver

A NoSQL JDBC driver may route through a BI connector, gateway, or REST SQL endpoint. Latency, authentication, quotas, and query semantics can differ from the native API.

### 11.4. Specific Things to Verify

- JDBC driver vendor/version;
- Supported SQL dialect;
- Read-only vs read/write;
- DDL, transactions, batches, prepared statements;
- Pagination/streaming;
- Mapping of JSON/array/nested types;
- Authentication, TLS, failover;
- Query cost, limits, indexing;
- JDBC metadata: column types, nullability, catalog/schema.

**Using JDBC is an interface and SQL-semantics requirement, not an automatic upgrade of the underlying NoSQL engine.**

## 12. JDBC vs Spring JDBC, Spring Data JDBC, and R2DBC

These four names are easily confused:

| Technology | Role |
|---|---|
| JDBC | Standard `java.sql` Java API connecting to a JDBC driver |
| Spring JDBC / `JdbcTemplate` | Spring abstraction over JDBC reducing SQL/row-mapping boilerplate |
| Spring Data JDBC | Spring Data module for relational aggregate persistence over JDBC |
| R2DBC | Reactive relational database access API, not JDBC |

### 12.1. Spring Data JDBC Is Not "Spring Data for Any NoSQL with JDBC"

It is designed for relational aggregates and SQL/JDBC semantics. A NoSQL JDBC bridge may lack the SQL, transaction, or DDL behavior that the module expects.

### 12.2. `JdbcTemplate` Is Still JDBC

```text
JdbcTemplate
    |
    v
java.sql.Connection
    |
    v
Vendor JDBC Driver
```

It does not replace native mappers for MongoDB, Cassandra, or DynamoDB.

### 12.3. JPA/Hibernate Is Also Different

JPA/Hibernate ORM generally builds on relational SQL/JDBC infrastructure. Do not assume `JpaRepository` works directly over a NoSQL collection simply because a JDBC bridge exists.

### 12.4. Reactive MongoDB Does Not Need R2DBC

Reactive MongoDB uses the reactive MongoDB driver and Spring Data MongoDB Reactive. R2DBC is a separate specification, not a generic wrapper over all NoSQL drivers.

## 13. Comparison Table of the Four Approaches

| Criterion | Native driver/SDK | Data mapper | Spring Data | JDBC when available |
|---|---|---|---|---|
| Sends requests to DB | Directly via native API | Usually uses driver underneath | Uses driver/module underneath | Via JDBC driver/SQL endpoint |
| POJO mapping | Manual or codec/enhanced client | Core focus | Built-in annotations/converters | RowMapper/manual via ResultSet |
| Querying | Native DSL/API/CQL/Cypher | Depends on mapper | Repository/Template/native escape hatch | Supported SQL dialect |
| NoSQL specificity | High | Preserved per abstraction | High–medium, per module | May be restricted |
| Cross-database portability | Low | Low–medium | Partially shared API, different semantics | Shared interface, SQL dialects still differ |
| Transactions | Native capability | Does not create them | Uses backend capabilities | Depends on driver/SQL service |
| Index/partition awareness | Usually explicit | Depends on design | Can be obscured | Easily hidden by SQL abstraction |
| Mapping cost | Depends on usage | Conversion overhead | Conversion/proxy/repo overhead | Row conversion/SQL translation |
| Query debugging | Follows native commands | Must inspect mapper | Must inspect generated queries | Must inspect SQL explain/backend plan |
| BI/SQL tooling fit | Poor fit | Poor fit | Poor fit | Often a good fit when SQL exists |
| Domain CRUD in Spring | More boilerplate | Depends on library | Usually convenient | Depends on SQL support |
| New feature support | Usually earliest | May wait on mapper | May wait on module | May not be exposed |
| Async/reactive | Depends on driver | Depends on mapper | Depends on module | Standard JDBC is blocking |

No single column is "best" for every use case. Choose based on access patterns, development velocity, compatibility, correctness, and operational cost.

## 14. MongoDB Native Java Driver: Reading/Writing Documents

Java example using the synchronous MongoDB driver:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Filters;
import org.bson.Document;

public final class NativeMongoExample {

    public static void main(String[] args) {
        String uri = System.getenv("MONGODB_URI");

        try (MongoClient client = MongoClients.create(uri)) {
            MongoDatabase db = client.getDatabase("learning");
            MongoCollection<Document> customers =
                    db.getCollection("customers");

            customers.insertOne(new Document("_id", "U42")
                    .append("displayName", "An")
                    .append("city", "Hanoi"));

            Document customer = customers
                    .find(Filters.eq("_id", "U42"))
                    .first();

            if (customer != null) {
                System.out.println(
                        customer.getString("displayName")
                );
            }
        }
    }
}
```

Here:

- `MongoClient` is the native client.
- `MongoDatabase`/`MongoCollection` are native handles.
- `org.bson.Document` is the BSON document representation.
- `Filters.eq` constructs a BSON filter.
- No Spring Data `@Document` is used.
- The client is closed at the end of the demonstration program.

### 14.1. In a Server, Do Not Create a MongoClient Per Request

A production service normally creates **one shared client per configuration**, because the client maintains pools and topology monitoring. Creating and closing a client on every HTTP request causes connection churn, handshake overhead, and easy overload.

### 14.2. Queries Still Need Proper Indexes

```java
customers.find(Filters.eq("email", email)).first();
```

Using the native driver does not make querying by `email` O(1) automatically. You still need the right index, selectivity, and execution plan verification.

### 14.3. The Driver Does Not Know Every Business Rule

Native `insertOne()` does not enforce unique `email` unless the database has a proper unique index/constraint and the application uses the right authority.

## 15. Manual MongoDB Native Mapping

An application can map a `Document` to an object manually:

```java
import org.bson.Document;

public record CustomerView(
        String id,
        String displayName,
        String city
) {
    public static CustomerView fromBson(Document doc) {
        return new CustomerView(
                doc.getString("_id"),
                doc.getString("displayName"),
                doc.getString("city")
        );
    }
}
```

### 15.1. When Is This Reasonable?

- Very small DTOs with few fields;
- Queries returning narrow projections;
- Systems needing exact control over the wire schema;
- Wanting to avoid adding framework dependencies;
- Keeping domain objects decoupled from MongoDB dependencies.

### 15.2. When Does It Become Hard?

- Deeply nested objects;
- `ObjectId`, `Instant`, binary fields;
- Optional/missing fields;
- Polymorphism;
- Schema versions;
- Custom value conversions;
- Bulk operations and partial updates.

At that point, mappers/codecs reduce boilerplate and mistakes.

## 16. MongoDB POJO Codec: Mapping Directly Inside the Native Driver

The MongoDB Java driver supports a codec registry and POJO mapping for eligible classes.

Illustrative configuration:

```java
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.codecs.configuration.CodecProvider;
import org.bson.codecs.configuration.CodecRegistry;

import static org.bson.codecs.configuration.CodecRegistries.*;
import static org.bson.codecs.pojo.PojoCodecProvider.*;

public final class NativePojoCodecExample {

    public static MongoCollection<CustomerPojo> collection(
            MongoClient client
    ) {
        CodecProvider provider = builder()
                .automatic(true)
                .build();

        CodecRegistry registry = fromRegistries(
                MongoClientSettings.getDefaultCodecRegistry(),
                fromProviders(provider)
        );

        MongoDatabase db = client.getDatabase("learning")
                .withCodecRegistry(registry);

        return db.getCollection(
                "customers",
                CustomerPojo.class
        );
    }

    public static final class CustomerPojo {
        private String id;
        private String displayName;

        public CustomerPojo() {}

        public String getId() { return id; }
        public void setId(String id) { this.id = id; }

        public String getDisplayName() {
            return displayName;
        }

        public void setDisplayName(String value) {
            this.displayName = value;
        }
    }
}
```

This is an illustrative example; ID/field conventions must match the actual BSON schema, especially `_id` and the POJO `id` property. In real systems, avoid uncontrolled automatic codec mapping on untrusted data.

### 16.1. Key Takeaway

**POJO mapping can be provided directly inside the driver** and does not necessarily require Spring Data.

### 16.2. Mapping Does Not Automatically Provide Repositories

Having a codec lets you read/write `CustomerPojo`; you still write queries, pagination, and service APIs yourself unless you use a higher layer.

## 17. Spring Data MongoDB: Entity Mapping

A Spring Data MongoDB entity:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.index.Indexed;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document("customers")
public class Customer {

    @Id
    private String id;

    @Indexed(unique = true)
    private String email;

    @Field("display_name")
    private String displayName;

    private Instant createdAt;

    @Version
    private Long version;

    protected Customer() {}

    public Customer(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
    }

    // getters/setters or constructor binding
}
```

Meaning:

- `@Document("customers")`: maps to the collection.
- `@Id`: maps the ID field.
- `@Field`: storage field name differing from the Java property.
- `@Indexed`: describes index metadata; check actual index creation/migration policy.
- `@Version`: supports optimistic locking per the matching Spring Data module/version.

### 17.1. Annotations Do Not Replace Index Management

Having `@Indexed(unique = true)` does not guarantee the deployment created the index in production. Many systems disable automatic index creation or manage indexes via separate migrations.

### 17.2. `save()` Is Not a Patch

Saving the entire entity can overwrite fields the client did not load if version control or partial updates are not used. For PATCH APIs, understand exact mapper/`save()` semantics.

## 18. Spring Data MongoRepository

```java
import java.util.List;
import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerRepository
        extends MongoRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);

    List<Customer> findByDisplayName(String displayName);
}
```

Business service:

```java
import org.springframework.stereotype.Service;

@Service
public class CustomerService {
    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer getByEmail(String email) {
        return repository.findByEmail(email)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Customer not found"
                        ));
    }
}
```

### 18.1. Advantages

- No need to call `getCollection` manually for every CRUD operation.
- Type-safe object model at the repository interface level.
- Easy to keep business logic focused on the aggregate.
- Leverages Spring DI, exception translation, and conversion.

### 18.2. Limitations

- Method names do not guarantee an index exists for the query.
- Less direct control over certain native options.
- Must understand `save()` vs atomic update semantics.
- `Page` may trigger an expensive count query.
- A repository does not create a cross-document transaction automatically just because two methods are called sequentially.

### 18.3. Do Not Assume Every Module Shares Identical Method Semantics

`MongoRepository`, `CassandraRepository`, `ElasticsearchRepository`, and `Neo4jRepository` share similarities, yet **differ in query models and semantics**. Moving an API from MongoDB to Cassandra is not just swapping imports.

## 19. MongoTemplate: Flexible Queries and Conditional Updates

Using `MongoTemplate` for a conditional partial update:

```java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import org.springframework.stereotype.Component;

@Component
public final class CustomerUpdater {
    private final MongoTemplate mongo;

    public CustomerUpdater(MongoTemplate mongo) {
        this.mongo = mongo;
    }

    public boolean changeName(
            String id,
            long expectedVersion,
            String newName
    ) {
        Query query = new Query(
                Criteria.where("_id").is(id)
                        .and("version").is(expectedVersion)
        );

        Update update = new Update()
                .set("display_name", newName)
                .inc("version", 1);

        return mongo.updateFirst(
                query,
                update,
                Customer.class
        ).getModifiedCount() == 1;
    }
}
```

**Important note:** this is an example of a manual atomic conditional update on a version field. When also using `@Version` and Spring Data mapping, verify the version/converter behavior in your exact version so you do not double-increment or mix two inconsistent OCC mechanisms.

### 19.1. Query Mapping

Passing `Customer.class` lets `MongoTemplate` map properties/fields via the model. However, when mixing Java property names with physical field names, inspect the actual generated query.

### 19.2. Do Not Forget Unique Indexes

A version check prevents stale updates on one customer, whereas business uniqueness such as email still requires a unique index or conditional authority.

### 19.3. Why Not Use Repository `save()` for Everything?

For high-contention counters, an atomic field update can be faster and more accurate than reading, modifying, and saving the whole document. The choice depends on mutation semantics, not because repositories are "weak."

## 20. Spring Boot and Client Configuration

A Spring Boot application can configure the MongoDB URI via environment configuration:

```yaml
spring:
  data:
    mongodb:
      uri: ${MONGODB_URI}
```

In production:

- Load the URI from a secret manager or environment;
- Never commit usernames/passwords to Git;
- Enable TLS suitable for the deployment;
- Configure connection/pool/socket timeouts;
- Monitor server selection;
- Configure credential rotation;
- Control read/write concerns per requirements;
- Avoid creating unintended duplicate `MongoClient` instances.

### 20.1. A Starter Does Not Replace the Compatibility Matrix

Using `spring-boot-starter-data-mongodb` does not mean every MongoDB server version and driver combination is compatible. Cross-check Spring Boot, Spring Data, the MongoDB Java Driver, and the server version.

### 20.2. Multiple Clusters

If an application connects to two MongoDB clusters, separate the `MongoClient`, `MongoDatabaseFactory`, `MongoTemplate`, and transaction managers. Default auto-configuration does not know which service method targets which cluster.

### 20.3. Transactions

You can use Spring transaction integration if the MongoDB deployment supports transactions and `MongoTransactionManager` is properly configured. Adding `@Transactional` does not automatically turn two databases or an HTTP call into a single transaction.

## 21. One Local Transaction vs a Multi-Service Workflow

For example, a service saving an Order and an Outbox record in the same MongoDB:

```text
Order Service
  |
  +-- local transaction:
  |      save Order PENDING
  |      insert Outbox Event
  |      COMMIT
  |
  +-- Relay -> Kafka
                 |
                 v
           Inventory Service
```

`MongoTemplate`, `MongoRepository`, or the native driver must all participate in the **same session/transaction context** if operations need to be atomic together.

### 21.1. Spring Data `@Transactional` Has Boundaries

`@Transactional` in the Order Service does not automatically roll back:

- A payment provider HTTP request;
- A Redis command outside the transaction manager;
- A separate Cassandra cluster;
- A separate message broker publish;
- An already-sent email.

### 21.2. Do Not Call External APIs Inside Retryable Transaction Callbacks

The native driver or Spring transaction infrastructure may retry certain operations. If a callback charges a payment, a retry can duplicate the side effect.

### 21.3. Outbox/Inbox

An outbox records the intent event atomically with source state; a relay publishes at-least-once; consumers apply idempotency/inbox checks. This architectural layer is **independent of whether code talks to MongoDB via the native driver or Spring Data**.

## 22. Redis: Native Client vs Spring Data Redis

Redis is a good example showing that NoSQL is not just a document repository.

### 22.1. Lettuce Native API

Conceptual example using Lettuce sync commands:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class LettuceExample {

    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands =
                    connection.sync();

            commands.set("profile:U42:city", "Hanoi");
            System.out.println(
                    commands.get("profile:U42:city")
            );
        } finally {
            client.shutdown();
        }
    }
}
```

Native Lettuce/Jedis expose Redis commands and connection/pipelining/pubsub APIs per version.

### 22.2. Spring `StringRedisTemplate`

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
public final class ProfileCache {
    private final StringRedisTemplate redis;

    public ProfileCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void cacheCity(String userId, String city) {
        redis.opsForValue().set(
                "profile:" + userId + ":city",
                city
        );
    }

    public String getCity(String userId) {
        return redis.opsForValue().get(
                "profile:" + userId + ":city"
        );
    }
}
```

### 22.3. Spring Data Redis Does Not Turn Redis into JPA

- Key design and data types still determine efficiency.
- `RedisTemplate` serializers must match between writers and readers.
- Hashes, strings, streams, and sorted sets have distinct semantics.
- Redis command/script atomicity is not a relational transaction.
- Redis Cluster enforces hash-slot constraints on multi-key operations.
- Replication/failover durability still depends on Redis configuration.

### 22.4. TTL

```java
redis.opsForValue().set(key, value, Duration.ofMinutes(10));
```

A well-placed TTL is useful for caching. However, a cache TTL is not an authoritative inventory-reservation deadline unless specifically designed with recovery.

### 22.5. When Lua or Pipelining Is Needed

You can use `RedisTemplate.execute(...)` with scripts, or native Lettuce/Jedis; understand Redis server atomicity, serialization, and execution blocking. Do not assume a script executes as a cluster-wide transaction across independent Redis Cluster nodes.

## 23. Cassandra: Native CQL Driver vs Spring Data Cassandra

Cassandra emphasizes partition keys, clustering columns, and query-driven data modeling.

### 23.1. Native Java Driver

Example using a DataStax/Apache Cassandra Java Driver 4 style API:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class NativeCassandraExample {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder().build()) {
            PreparedStatement stmt = session.prepare(
                    "SELECT status FROM orders_by_id " +
                    "WHERE order_id = ?"
            );

            var row = session.execute(
                    stmt.bind("O100")
            ).one();

            if (row != null) {
                System.out.println(
                        row.getString("status")
                );
            }
        }
    }
}
```

This snippet assumes contact points, authentication, keyspace, and datacenter are configured in driver config. Production requires secure connections and explicit routing/timeout configuration.

### 23.2. Spring Data Cassandra Entity

```java
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {
    @PrimaryKey
    private String orderId;
    private String status;

    protected OrderById() {}

    // getters/setters
}
```

Repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, String> {
}
```

### 23.3. Limits You Must Not Forget

- Primary/partition keys are part of the access pattern, not just convenience annotations.
- Queries on arbitrary fields are neither always efficient nor valid.
- Secondary indexes and materialized views have distinct semantics and trade-offs.
- Cassandra paging is stateful via driver/protocol page tokens, not offset-based.
- Read/write consistency levels must be selected per operation when needed.
- Regular `QUORUM` writes are not compare-and-set.
- LWT/conditional operations incur coordination costs and serial consistency semantics.

### 23.4. When the Native Driver Helps

When you need control over prepared statements, execution profiles, token-aware routing, paging state, LWT responses, or batch semantics. You can still use Spring Data Cassandra for CRUD on well-modeled tables and the native driver for specialized operations.

## 24. DynamoDB: Native AWS SDK and Enhanced Client

DynamoDB differs from MongoDB in that the Java SDK communicates with the **DynamoDB service API**, with no universal `java.sql.Connection` to a table.

### 24.1. Low-Level SDK v2

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;

public final class DynamoLowLevelExample {

    public static void main(String[] args) {
        try (DynamoDbClient client = DynamoDbClient.create()) {
            GetItemRequest request = GetItemRequest.builder()
                    .tableName("Orders")
                    .key(Map.of(
                            "PK", AttributeValue.fromS("ORDER#O100"),
                            "SK", AttributeValue.fromS("META")
                    ))
                    .build();

            var response = client.getItem(request);
            System.out.println(response.item());
        }
    }
}
```

Requires proper AWS credentials/region/environment. Use least-privilege IAM roles and never hardcode access keys.

### 24.2. Enhanced Client

AWS SDK v2 provides the **DynamoDB Enhanced Client** to map objects to items based on a table schema.

```java
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbBean;
import software.amazon.awssdk.enhanced.dynamodb.mapper.annotations.DynamoDbPartitionKey;

@DynamoDbBean
public class OrderItem {
    private String pk;
    private String status;

    @DynamoDbPartitionKey
    public String getPk() {
        return pk;
    }

    public void setPk(String value) {
        this.pk = value;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String value) {
        this.status = value;
    }
}
```

### 24.3. Enhanced Client Is Not Spring Data

It is an AWS SDK mapping layer providing table schemas and typed operations. A Spring Boot application can inject AWS SDK clients without using Spring Data repositories.

### 24.4. More Important Than Mapping

- Partition/sort keys chosen by access patterns;
- GSIs and hot partitions;
- Query vs Scan;
- `ConditionExpression`;
- `TransactWriteItems`;
- Consistent reads and global tables semantics;
- TTL and Streams;
- Request capacity/throttling;
- Pagination via `LastEvaluatedKey`.

A clean `OrderItem` POJO will not fix a partition key choice that forces full-table Scans.

## 25. Elasticsearch/OpenSearch: A Search Client Is Not a Typical CRUD Repository

A search engine is typically used as a **read/search projection**, not always the transactional source of truth.

### 25.1. Native Java API Client

An example in the style of the Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

public final class ProductSearch {
    private final ElasticsearchClient client;

    public ProductSearch(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> search(
            String keyword
    ) throws java.io.IOException {
        return client.search(s -> s
                        .index("products")
                        .query(q -> q.match(m -> m
                                .field("title")
                                .query(keyword)
                        )),
                ProductDocument.class);
    }

    public record ProductDocument(
            String id,
            String title
    ) {}
}
```

This example assumes `ElasticsearchClient`/transport is configured and the index mapping matches. Client syntax and DTO mapping can change across versions.

### 25.2. Spring Data Elasticsearch

`ElasticsearchRepository` or `ElasticsearchOperations` provides document mapping and querying through the module's abstraction.

### 25.3. A Crucial Difference

- The source database commits a new Product.
- Outbox/CDC emits an event to the Search index.
- Search has not refreshed yet, so the new Product is not visible.

Using Spring Data Elasticsearch does not make a search projection instantaneously consistent with the source DB.

### 25.4. Search Engine JDBC SQL Endpoints

Some search engines provide a SQL interface/JDBC driver. SQL SELECT can suit BI/reporting, yet it does not expose the full native search DSL, vector queries, scoring, aggregations, or index lifecycle.

Do not force every full-text or vector search into a JDBC SELECT just to reuse `JdbcTemplate`.

## 26. Neo4j: Cypher Driver vs Spring Data Neo4j

Neo4j is a graph database: query traversal and relationships are central.

### 26.1. Native Java Driver

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Values;

public final class NativeNeo4jExample {

    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String username = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri,
                AuthTokens.basic(username, password)
        )) {
            try (var session = driver.session()) {
                String name = session.executeRead(tx -> {
                    var record = tx.run(
                            "MATCH (u:User {id: $id}) " +
                            "RETURN u.name AS name",
                            Values.parameters("id", "U42")
                    ).single();
                    return record.get("name").asString();
                });
                System.out.println(name);
            }
        }
    }
}
```

This snippet assumes the node exists; production code handles empty results and driver exceptions, database configuration, and TLS.

### 26.2. Spring Data Neo4j Mapping

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("User")
public class UserNode {
    @Id
    private String id;

    private String name;

    @Relationship(type = "FOLLOWS")
    private java.util.Set<UserNode> follows;

    // constructors/getters/setters
}
```

The repository abstraction is helpful when the graph model and traversals fit. However, graph query cost, cycles, relationship depth, and transaction behavior must be evaluated against Neo4j.

### 26.3. A Graph Model Is Not a JPA Entity Graph

Do not assume every nested object is lazy-loaded with JPA semantics, or that `save()` on a graph aggregate handles every relationship identically across versions and configurations.

### 26.4. JDBC for Neo4j When Supported

Some products/versions offer a dedicated JDBC driver or SQL/Cypher bridge; verify the specific driver's semantics and query dialect. JDBC does not replace the native Cypher driver when full graph traversal behavior is required.

## 27. JDBC Over a NoSQL System with a SQL Endpoint

A Java program using a valid JDBC driver provided by a NoSQL/SQL service vendor:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.Properties;

public final class SqlFacadeExample {

    public static void main(String[] args) throws Exception {
        String jdbcUrl = System.getenv("NOSQL_SQL_JDBC_URL");

        Properties props = new Properties();
        props.setProperty(
                "user",
                System.getenv("NOSQL_SQL_USER")
        );
        props.setProperty(
                "password",
                System.getenv("NOSQL_SQL_PASSWORD")
        );

        try (Connection conn =
                     DriverManager.getConnection(jdbcUrl, props);
             PreparedStatement statement =
                     conn.prepareStatement(
                             "SELECT id, status FROM orders " +
                             "WHERE customer_id = ?"
                     )) {

            statement.setString(1, "U42");

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(
                            rows.getString("id") + ": " +
                            rows.getString("status")
                    );
                }
            }
        }
    }
}
```

**This is a hypothetical JDBC template**, not a SQL statement guaranteed to run on a specific NoSQL database. To execute it, you need:

- A real JDBC driver installed;
- The proper JDBC URL;
- Verified SQL dialect and column names;
- Knowledge of whether SELECT uses an index or a scan;
- Verification of parameter binding support;
- Understanding of how schema metadata is inferred from documents/collections.

### 27.1. Is a PreparedStatement Always Server-Prepared?

Not necessarily. Some JDBC drivers translate/bind parameters at the client or SQL gateway. Verify the vendor's SQL injection protection guarantees and prepared statement semantics.

### 27.2. Does `conn.setAutoCommit(false)` Create a Transaction?

Never assume so. Some SQL endpoints only support reads or do not support relational-style transactions. Check `DatabaseMetaData`, the driver contract, and test against the real deployment.

### 27.3. Joins and GROUP BY

A syntactically valid SQL query with JOIN does not guarantee the join is pushed down efficiently. A SQL bridge may restrict joins, run large scans, or perform costly data conversions.

### 27.4. JSON/Array/Nested Fields

A document with nested arrays does not always map naturally into a flat `ResultSet`. The driver may return JSON text, vendor-specific JDBC types, or flattened rows. Be clear on information loss and type conversions.

## 28. JDBC Metadata and Actual Capabilities

A JDBC tool like DBeaver or a BI platform often queries metadata:

```java
var meta = conn.getMetaData();
boolean transactions = meta.supportsTransactions();
boolean batches = meta.supportsBatchUpdates();
```

Key questions:

- Does the driver fully support `getTables()`/`getColumns()`?
- How are SQL types mapped?
- Does `setFetchSize()` take effect or is it ignored?
- Does the cursor stream or load everything into RAM?
- Does the driver have a read-only mode?
- Are joins, aggregations, casts, and window functions supported?
- Which transaction isolation levels exist?
- Are SSL/SSO/service authentication supported?
- What are the documented row/query limits?

### 28.1. `DatabaseMetaData` Does Not Replace Vendor Docs

Metadata can be incomplete or fail to reflect every scenario. Test real access patterns—especially DDL, transactions, and performance.

### 28.2. A JDBC Bridge May Suit Reporting Without Suiting the Write Path

A reporting tool running SQL SELECT against a NoSQL analytics endpoint can work well. By contrast, a checkout application needing conditional reservation via the native API should not replace it with `UPDATE inventory SET ... WHERE ...` through a bridge that lacks appropriate atomicity guarantees.

## 29. Choosing a Model: Synchronous, Asynchronous, and Reactive

Java offers several API styles:

- **Synchronous/blocking:** invoke a method and wait for the response;
- **Asynchronous/future-based:** APIs returning `CompletionStage`, `CompletableFuture`, or custom futures;
- **Reactive:** data streams with backpressure via Reactive Streams/Project Reactor, where supported by the driver.

### 29.1. Blocking Drivers

Easy to read and suitable for many Spring MVC services. Under high concurrency, calculate thread counts, connection counts, and I/O latency.

### 29.2. Async Drivers

Useful when handling many concurrent I/O requests without tying up a blocking thread per operation. However, you must manage future failures, cancellations, deadlines, and resource lifecycles.

### 29.3. Reactive Spring Data

Reactive repositories/templates are only beneficial when **the underlying driver and pipeline truly support non-blocking/reactive execution**.

```text
HTTP Reactive Handler
        |
        v
Reactive Repository
        |
        v
Reactive NoSQL Driver
        |
        v
Database
```

### 29.4. Do Not "Reactify" Blocking JDBC by Changing the Return Type

If a function calls blocking `ResultSet.next()` and wraps it in a `Mono`, the underlying I/O is still blocking; you can offload blocking work to a separate scheduler, but it does not become native non-blocking JDBC.

### 29.5. Do Not Run Blocking Calls on the Event Loop

In Spring WebFlux or any event-loop stack, calling a blocking native driver or JDBC directly on the event loop can stall all requests. Use a reactive driver or isolate blocking I/O appropriately.

### 29.6. Backpressure Does Not Eliminate Database Limits

A reactive stream does not reduce hot partitions, request cost, or write contention. You still need pagination, batching, rate limiting, connection pools, and capacity planning.

## 30. Connection Pools, Client Lifecycle, and Thread Safety

### 30.1. Shared Clients

Native clients such as MongoDB's `MongoClient`, AWS SDK clients, or the Elasticsearch client are designed to be reused across the application lifecycle (per their contracts). Do not create a new client per request and repeat handshakes constantly.

### 30.2. Sessions Are Not Always Thread-Safe

A `MongoClient` may be shared, yet a transaction session must not be used concurrently from multiple request threads by default. A `ResultSet`/`Connection` also has its own lifecycle/ownership rules.

### 30.3. Cassandra `CqlSession`

`CqlSession` is normally shared and lifecycle-managed rather than created per query. Prepared statements can be cached/reused per driver strategy.

### 30.4. Redis Clients and Connections

Lettuce/Jedis have distinct connection pooling, thread-safety, and sync/async API characteristics. Do not assume any `StatefulRedisConnection` or `Jedis` object can be shared across arbitrary threads without reading the docs, especially with transactions or blocking commands.

### 30.5. Timeouts

Distinguish:

- Connection timeout;
- Server selection timeout;
- Socket/read timeout;
- Query/execution deadline;
- Pool wait timeout;
- Transaction timeout;
- Client request deadline;
- Overall HTTP request timeout.

A request timeout does not prove a write did not commit. Write paths with side effects need operation IDs or conditional idempotency.

## 31. Retries, Idempotency, and Unknown Outcomes

The driver or Spring Data may retry certain transient errors. However, **retries are not automatically safe for every operation**.

### 31.1. Read Retries

An idempotent read can usually be retried, subject to deadlines, read consistency, and cost.

### 31.2. Write Retries

An unconditional `SET K=v` may be state-idempotent; an `INCREMENT` or `INSERT order with new UUID` can multiply business effects if retried as a fresh request.

### 31.3. Unknown Outcomes

```text
Client -> DB: Reserve inventory
DB commits
ACK lost
Client timeout
```

Never assume the operation failed. Look up `reservationId`/`operationId` or retry with a conditional guard and stable identity.

### 31.4. Spring Retry Does Not Replace Business Deduplication

`@Retryable` or driver retry policies do not guarantee exactly-once payment/inventory effects. You need unique constraints, CAS, idempotency keys, and proper reconciliation.

### 31.5. Error Translation

Spring Data may translate native errors into the `DataAccessException` hierarchy. When you need to distinguish duplicate keys, throttling, conditional conflicts, transient network errors, or unavailable quorums, verify the exception mapping and preserve sufficient diagnostic context.

## 32. Transaction Scopes by Product

| Database/API | Transactions/atomicity typically considered | What you must not assume |
|---|---|---|
| MongoDB | Atomic document; multi-document transactions where topology supports | Not automatically atomic with HTTP/Redis/brokers |
| DynamoDB | Atomic item conditions; `TransactWriteItems` within service limits | Not automatically transactional across global tables in every mode |
| Cassandra | Partition writes/regular CL; LWT conditional semantics per version | Regular `QUORUM` or logged `BATCH` is not serializable multi-partition |
| Redis | Single commands/scripts/transaction semantics per node/cluster | Not RDBMS-style rollback transactions; failover durability depends on config |
| Cosmos DB for NoSQL | Transactional batch within the same logical partition scope | Not across multiple partitions or external APIs |
| Firestore | Transactions/atomic batches within limits | Retried callbacks must not contain external side effects |
| Neo4j | Graph transactions per database/API | Does not cover external systems |
| Elasticsearch | Per-document operations/bulk with per-item results | A bulk request is not automatically all-or-nothing |
| SQL gateway/JDBC | Depends on SQL endpoint/driver | Does not assume JDBC commit/rollback support |

The goal of this table is to **remind you to check the exact contract**, not to replace release documentation.

## 33. Performance: Framework Overhead or Query Design?

A common mistake is seeing a slow query and concluding `MongoRepository` is slower than the native driver.

### 33.1. Usually Larger Root Causes

- Queries lacking an appropriate index;
- Scanning many documents/rows;
- Cross-partition fan-out;
- Over-fetching fields;
- Application-side N+1 fetch logic;
- Large JSON/BSON payloads;
- Heavy serialization;
- Stronger read/write concern than necessary;
- Network RTT or cross-region hops;
- Connection pool exhaustion;
- Inefficient pagination;
- Retry storms;
- Hot keys/partitions;
- Aggregation/sort spills.

### 33.2. Mappers Have a Cost Too

Converting millions of documents into POJOs consumes CPU, allocations, and GC. When only a few fields are needed, projections/DTOs or lower-level cursors can reduce overhead.

### 33.3. Measure Before Stripping Out the Mapper

Comparing native vs template vs repository requires **the same query shape, index, result count, connection reuse, warm cache, and consistency level**. If one side uses a covered index while the other scans the whole table, the comparison is meaningless.

### 33.4. A JDBC Bridge Can Add Translation Steps

JDBC SQL translation, schema inference, `ResultSet` conversion, and gateway hops can add latency. Conversely, for batch analytics, a SQL endpoint may execute vectorized/aggregation workloads better than fetching every document into Java. Benchmark the real use case.

## 34. Query Plans, Indexes, and Access Patterns Remain Central

### 34.1. MongoDB

Query:

```java
repository.findByEmail(email);
```

still requires an index on `email` and a unique constraint if required by business logic.

### 34.2. Cassandra

A repository method `findByStatus("PAID")` may not map to a valid or efficient access path if the partition key is `orderId`. You need a query-driven table or an appropriate index for the engine.

### 34.3. DynamoDB

A `Query` with the right partition key is usually far better than a `Scan` filtering lots of data. The Enhanced Client does not make a `Scan` cheap.

### 34.4. Redis

A `GET` by key is efficient, whereas `KEYS *` in production can have severe impact. Spring's `RedisTemplate` does not change command complexity.

### 34.5. Elasticsearch

Search must watch shard fan-out, mappings, analyzers, deep pagination, index refresh, and aggregation cost. Repository queries do not prevent expensive searches.

### 34.6. Neo4j

Graph traversals need appropriate starting points/indexes and bounded expansion. Node mapping does not prevent massive supernode traversals.

## 35. Security and Connection Operations

### 35.1. Credentials

- Secret manager or platform identity;
- Least-privilege database role/IAM policy;
- Never place passwords in Git, stack traces, or production sample configs;
- Credential rotation;
- Separate read-only/reporting users from writers.

### 35.2. TLS and Endpoint Verification

Use product-supported TLS and validate certificates. Never disable hostname verification just to "make it work."

### 35.3. Injection

- MongoDB: avoid accepting uncontrolled raw BSON operators from clients.
- Cassandra: use prepared CQL statements.
- Neo4j: parameterized Cypher, never concatenate user input directly.
- SQL/JDBC: use bind parameters where properly supported by the driver.
- Redis: validate key namespaces and command permissions; do not construct keys/commands unchecked.

### 35.4. Query Budgets

Enforce timeouts, limits, max result sizes, and admission control for expensive queries. JDBC reporting endpoints should not share credentials or quotas with checkout-critical operations if they can cause noisy-neighbor issues.

### 35.5. Observability

Track:

- Connection pool in-use/wait;
- Request latency p50/p95/p99;
- Driver timeouts/retries;
- Error codes/throttling;
- Read/write volume;
- Query plan/scan amplification;
- Mapping conversion errors;
- Active sessions/transactions;
- Reactive backpressure/queue depth;
- Source–projection lag;
- API business conflicts/idempotency.

Never log raw documents containing PII just to debug a mapper.

## 36. Testing the Integration Layer

### 36.1. Unit Tests for Mapping

Test `Document`/row ↔ POJO with:

- Null and missing fields;
- Unknown enum values;
- Dates/times;
- Nested objects;
- Numeric precision;
- Polymorphism;
- Schema evolution;
- ID conversions.

### 36.2. Integration Tests Against a Real Database

Mocking `MongoRepository` only verifies that the service called the right method; **it does not prove the generated query and indexes are right**. Run tests against a database matching the server version.

### 36.3. Testcontainers When Appropriate

Use Testcontainers for MongoDB/Redis/Cassandra/Neo4j in development CI when containers match the environment. For managed cloud APIs, consider local emulators/test accounts while recognizing fidelity limits.

### 36.4. DynamoDB Local Does Not Replace Cloud Behavior

DynamoDB Local is helpful for testing schemas and request patterns, yet it does not fully simulate IAM, global tables, capacity/throttling, latency, or regional failover.

### 36.5. Testing a JDBC Bridge

Test the SQL dialect, `ResultSet` column types, `getMetaData`, transactions, pagination, large-result streaming, and prepared statements against the real driver/service.

### 36.6. Concurrency Tests

If using repository `save()` for a state machine, test two writers concurrently modifying an old version. Verify `@Version`/CAS or unique constraints prevent lost updates.

### 36.7. Failure Injection

Simulate timeouts after commit, replica failover, pool exhaustion, stale reads, retries, and duplicate events. Framework layers do not replace distributed testing.

## 37. Migration: Moving from Native Driver to Spring Data

A team currently uses the MongoDB native driver:

```text
Controller -> Service -> MongoCollection<Document>
```

and wants to move to:

```text
Controller -> Service -> CustomerRepository
                           |
                           +-- MongoTemplate (advanced query)
```

### 37.1. What Must Stay Stable

- Collection names;
- `_id` type;
- Field names;
- BSON numeric/date types;
- Index definitions;
- Write concern/read preference;
- Transaction/session semantics;
- Null/absent field behavior;
- Query results;
- Exception handling;
- Partial update semantics;
- Optimistic concurrency;
- Latency and connection pool behavior.

### 37.2. Avoid "Just Swap the Imports" Migrations

If the old driver stored `_id` as a BSON `ObjectId` and the new Spring model treats it as a `String` under a different convention, reads and writes can break.

If native code used `$inc` to update a counter, switching to `findById` followed by `save()` can introduce lost updates.

### 37.3. Migrate Path by Path

- Simple CRUD → repository;
- Complex aggregations → template/native;
- Special transactions or change streams → native adapter if the abstraction lacks them;
- Common mapping conversions → centralized converter;
- Contract tests to compare before and after.

### 37.4. Do Not Recklessly Remove the Native Driver Dependency

Spring Data modules still rely on the native driver transitively. Removing or mixing versions can trigger runtime binary compatibility failures.

## 38. Can JDBC Be Used to "Avoid Vendor Lock-In"?

JDBC offers a **shared Java interface**, yet it does not resolve all differences:

1. SQL dialects vary across vendors.
2. NoSQL SQL endpoints have distinct semantics and limits.
3. Partition keys, TTL, vector search, consistency, and transactions are not uniform.
4. Nested documents/arrays do not map naturally into flat rows.
5. Index/query execution strategies differ significantly.
6. Authentication and connection topology remain vendor-specific.
7. A JDBC driver may be read-only or omit native features.

### 38.1. Portability Has Multiple Levels

- **Compile-time API portability:** same `Connection`/`PreparedStatement`;
- **Query syntax portability:** same SQL query running across engines;
- **Data model portability:** same schema/nested types;
- **Behavior portability:** same transaction/consistency semantics;
- **Operational portability:** same deployment, recovery, and performance.

JDBC mainly provides the first level and perhaps part of the second; it does not automatically deliver the remaining levels.

### 38.2. A Better Abstraction Is a Business-Oriented Port

For example:

```java
public interface ReservationStore {
    ReservationResult tryReserve(
            String inventoryId,
            String reservationId,
            int quantity
    );
}
```

Implementations may use DynamoDB `ConditionExpression`, MongoDB conditional updates, or Cassandra LWT, but **the `tryReserve` contract must make atomicity/idempotency explicit**.

This is far better than a `GenericNoSqlRepository.save(Object)` that cannot express invariants.

## 39. Ports and Adapters Architecture for Java NoSQL

A maintainable system can separate:

```text
                       Domain
                         |
                    ReservationPort
                         |
                   Application Service
                         |
                 Infrastructure Adapter
                /          |           \
               v           v            v
          Mongo Native   Spring Data   DynamoDB SDK
                \          |           /
                 +---------+----------+
                           |
                      Database
```

The **Domain** does not need to know about `Document`, `Bson`, `ResultSet`, or AWS `AttributeValue`.

### 39.1. Ports Express Business Semantics

```java
public interface InventoryPort {
    ReserveResult reserve(
            String productId,
            String reservationId,
            int quantity
    );

    boolean release(String reservationId);
}
```

### 39.2. Adapters Can Use Lower or Higher Layers

```text
MongoInventoryAdapter:
    MongoTemplate + atomic update

DynamoInventoryAdapter:
    DynamoDbClient + ConditionExpression

CassandraInventoryAdapter:
    CqlSession + LWT
```

### 39.3. Avoid Overly Flat Abstractions

A generic `save(T)` fails to answer:

- Is there a conditional check?
- Which transaction is the data written in?
- On timeout, what is the outcome?
- What is the TTL?
- Which version is expected?
- Is there idempotency by `reservationId`?

Ports should express critical invariants rather than hiding them.

### 39.4. Four Layers Are Not Required for Tiny CRUD

If an internal service simply reads a single collection, calling a Spring Data repository directly from the service may be enough. Adding excessive adapters and generic factories without a real requirement only complicates the code.

## 40. Solution Selection Matrix by Scenario

| Scenario | Starting direction | Reason |
|---|---|---|
| Simple Spring Boot MongoDB CRUD | `MongoRepository` | Concise, typed domain model |
| MongoDB conditional updates/bulk/aggregations | `MongoTemplate` or native driver | Clear control over queries/updates |
| New MongoDB server feature missing in Spring Data | Native Java Driver | Latest API, native options |
| Java service without Spring | Native driver + codec/mapper | Minimal framework dependencies |
| Redis cache in Spring | `StringRedisTemplate`/`RedisTemplate` | Integrated conversion/DI |
| Advanced Redis pipelining/stream commands | Native Lettuce/Jedis or matching Spring API | Fine-grained control |
| Cassandra partition-key queries in Spring | Spring Data Cassandra | Mapping and CRUD |
| Cassandra execution profiles/LWT/custom paging | Native `CqlSession` | Direct control over CQL semantics |
| DynamoDB Java application | AWS SDK v2 | Native API, conditional item writes |
| DynamoDB typed table mapping | Enhanced Client | POJO/table schema mapping |
| Elasticsearch search DSL, bulk, vectors | Native Java API Client | Full feature/native query support |
| Search document CRUD in Spring | Spring Data Elasticsearch | Convenient mapping/repository |
| Neo4j graph domain in Spring | Spring Data Neo4j | Domain graph mapping |
| Advanced Neo4j Cypher | Native Neo4j Driver | Full control over queries/transactions |
| BI/reporting SQL over NoSQL | JDBC if a SQL endpoint exists | Compatibility with SQL tooling |
| Checkout/inventory invariants | Native conditional/transaction API | Do not choose solely by framework |
| Multi-service with external payment | Saga/TCC + outbox/idempotency | No single local transaction across systems |

**Real-world usage typically combines multiple layers** rather than forcing an entire codebase to use only repositories or only native SDKs.

## 41. Case Study: E-Commerce System Using Multiple NoSQL Engines

A system has:

```text
                       Java API
                          |
       +------------------+-------------------+
       |                  |                   |
       v                  v                   v
   Customer DB        Inventory DB        Search Index
    MongoDB             DynamoDB          Elasticsearch
       |                  |                   |
       v                  v                   v
  Spring Data Mongo    AWS SDK v2      Elasticsearch Java Client
       |                  |                   |
       +------------------+-------------------+
                          |
                       Event Bus
                          |
                     Redis Cache
                          |
                 StringRedisTemplate
```

### 41.1. Customer Profile

CRUD and `findByEmail` fit Spring Data MongoDB. Add a unique index on email, optimistic locking for concurrent updates, and partial updates where needed.

### 41.2. Inventory

The `available >= quantity` condition must live at the DynamoDB item authority. AWS SDK v2 or the Enhanced Client invokes conditional writes; a generic mapper does not enforce invariants.

### 41.3. Search

Products are indexed into Elasticsearch via outbox/CDC. The native Search Java API client can use the query DSL and aggregations. Search is a projection, so it needs freshness SLOs and version guards.

### 41.4. Cache

Redis reduces read pressure on the catalog, yet stale cache data must not decide whether to sell the last unit of stock. `StringRedisTemplate` suits simple key-value caching.

### 41.5. BI

Analysts may use a SQL/JDBC endpoint if the search/analytics platform provides one. Never let a SQL bridge use credentials capable of mutating the inventory authority.

### 41.6. Business Workflow

Creating an Order, reserving Inventory, and authorizing Payment require a Saga or orchestrated workflow regardless of whether each service uses Spring Data or a native driver internally.

## 42. Practice Exercises

### Exercise 1 — Layering

`MongoRepository` calls MongoDB and converts BSON into `Customer`.

**Question:** Does this bypass the native Java driver?

**Hint:** No, Spring Data uses the driver underneath.

### Exercise 2 — Mapping vs Query

A `findByEmail` query scans the entire collection.

**Question:** Will swapping the mapper solve it?

**Hint:** Not directly. You need an appropriate index/access path.

### Exercise 3 — Native Feature

MongoDB releases a new feature that the current Spring Data module does not expose yet.

**Question:** How should you handle it?

**Hint:** Use a native driver adapter within the same service and check compatibility.

### Exercise 4 — POJO Codec

Code uses the native MongoDB driver with a POJO codec.

**Question:** Does that mean the code is using Spring Data?

**Hint:** No; mapping can live directly inside the native driver.

### Exercise 5 — Spring Data JDBC

A NoSQL system offers a read-only JDBC bridge.

**Question:** Should you use `Spring Data JDBC` to persist entities as if it were a relational DB?

**Hint:** Do not assume so; the bridge may lack DML/DDL/transaction semantics.

### Exercise 6 — JDBC vs Native

Elasticsearch JDBC supports SQL SELECT, while the application needs a custom vector scoring DSL.

**Question:** Which path should you choose?

**Hint:** The native search API if the JDBC SQL endpoint does not expose that feature.

### Exercise 7 — JDBC Transactions

A NoSQL JDBC driver exposes `Connection.setAutoCommit(false)`.

**Question:** Can you assume it rolls back two documents atomically?

**Hint:** No. Check driver/backend transaction support.

### Exercise 8 — Redis Serializer

One service writes JSON strings while another uses a Java binary serializer on the same Redis key.

**Question:** What happens?

**Hint:** Deserialization failure or incompatible data; standardize the encoding.

### Exercise 9 — Redis Cache TTL

If a cache key expires, does that mean an authoritative Inventory hold has expired?

**Question:** Explain.

**Hint:** Not by default. Use the source authority/deadline protocol.

### Exercise 10 — Cassandra Query

`orders_by_id` has partition key `order_id`, and a developer writes `findByStatus`.

**Question:** Does a derived repository method guarantee a good query?

**Hint:** No. Query-driven modeling and partition keys must match.

### Exercise 11 — DynamoDB Enhanced Client

An application uses `@DynamoDbBean`.

**Question:** Is this a Spring Data annotation?

**Hint:** No; it belongs to the AWS SDK Enhanced Client.

### Exercise 12 — DynamoDB Scan

A table has tens of millions of items, and code runs `Scan` with a filter.

**Question:** Does a mapping library make `Scan` cheap?

**Hint:** No; you need `Query`, a GSI, or a suitable partition model.

### Exercise 13 — Reactive

A Spring WebFlux handler calls synchronous JDBC directly on the event loop.

**Question:** What is the risk?

**Hint:** Blocking the event loop degrades concurrency; use a reactive driver or isolate blocking I/O.

### Exercise 14 — Pooling

An application creates a new `MongoClient` for every request.

**Question:** What is the impact?

**Hint:** Connection churn, handshake overhead, rising connection counts, and loss of pooling benefits.

### Exercise 15 — Transaction Boundaries

A `@Transactional` method in Order Service calls Payment Service over HTTP.

**Question:** If the Order DB rolls back, does the payment charge roll back automatically?

**Hint:** No; you need an idempotent workflow/compensation.

### Exercise 16 — Spring ID Mapping

Existing data stores BSON `ObjectId`, while the new Spring model uses `String id`.

**Question:** What needs checking?

**Hint:** Converter/ID mapping and data compatibility during migration.

### Exercise 17 — `save()` Lost Updates

Two clients read the same Customer and both call `save()` with the full entity.

**Question:** Can an update be lost?

**Hint:** Yes; use versioning/OCC or partial updates.

### Exercise 18 — MongoTemplate

You need to increment `reserved` when `available >= 1`.

**Question:** Use read-modify-save or an atomic update?

**Hint:** An atomic conditional update if the invariant spans a single document.

### Exercise 19 — Query Performance

A native driver benchmark runs faster than a repository, but the two queries use different indexes.

**Question:** Is this comparison valid?

**Hint:** No. Keep query shape, data, indexes, and consistency identical.

### Exercise 20 — JDBC SQL Injection

A vendor JDBC bridge supports `PreparedStatement`.

**Question:** Should you concatenate user input directly into SQL?

**Hint:** No; use parameter binding and verify semantics.

### Exercise 21 — Search Consistency

An Order commits in MongoDB, yet searching via Elasticsearch does not find it immediately.

**Question:** Did Spring Data Elasticsearch break the source transaction?

**Hint:** No; the search projection has its own refresh/CDC lag.

### Exercise 22 — Java Exceptions

Spring Data translates native errors into `DataAccessException`.

**Question:** Should you catch the base exception and retry every failure?

**Hint:** No; distinguish duplicate keys, condition failures, throttling, network errors, and unknown outcomes.

### Exercise 23 — Migration

You replace Mongo driver `$inc` with repository `findById` + `save`.

**Question:** What is the risk?

**Hint:** Lost increments under concurrent writers; preserve atomic update semantics.

### Exercise 24 — Business-Oriented Port Design

A `GenericNoSqlRepository.save(Object)` interface is used for inventory reservation.

**Question:** What information is missing?

**Hint:** Atomic condition, idempotency, expected version, quantity, and outcome.

### Exercise 25 — Multi-NoSQL System

MongoDB for Customers, DynamoDB for Inventory, Redis for Cache, Elasticsearch for Search, and BI using SQL.

**Requirement:** Pick the driver/mapper/Spring Data/JDBC for each part and explain transaction/freshness boundaries.

**Hint:** Spring Data MongoDB for CRUD; AWS SDK for conditional inventory; `StringRedisTemplate` for cache; native Elasticsearch client for DSL; JDBC for BI if a SQL endpoint exists. Cross-system workflows need Saga/outbox/idempotency.

### Exercise 26 — Server Compatibility

Upgrading Spring Boot pulls a driver client incompatible with an older database server.

**Question:** What should be controlled?

**Hint:** Release matrix, dependency management, staging integration tests, and rolling upgrades.

### Exercise 27 — Neo4j Graph Queries

A team uses Spring Data Neo4j, and a traversal through a supernode is too slow.

**Question:** Will switching to the native driver fix the root cause?

**Hint:** Not necessarily; profile the Cypher query, indexes, and fan-out/graph model.

### Exercise 28 — JDBC Nested Types

A document contains nested arrays; SQL JDBC returns JSON text.

**Question:** Can you use a flat `RowMapper` without losing semantics?

**Hint:** You need an explicit decode/type contract; there is no automatic full relational representation.

### Exercise 29 — Async Retries

A driver automatically retries `increment` after the first response is lost.

**Question:** Is there a risk of doubling the effect?

**Hint:** Depends on the retry protocol/driver/database; require idempotency/operation IDs for non-repeatable business effects.

### Exercise 30 — Extensible Architecture

Design `InventoryPort.reserve(productId, reservationId, quantity)` with two implementations for MongoDB and DynamoDB.

**Requirement:** State the contracts that must not change when switching backends.

**Hint:** Atomic condition, reservation identity, idempotency, error outcomes, deadline, version, read freshness, and concurrency behavior.

## 43. Checklist for Choosing Java Layers for NoSQL

- [ ] Identified the database type, query language, and access patterns.
- [ ] Identified the official or supported native Java driver/SDK.
- [ ] Checked the server/driver/Spring compatibility matrix.
- [ ] Understood that the native driver still runs underneath Spring Data.
- [ ] Distinguished POJO mapping from the transaction/query engine.
- [ ] Avoided confusing Spring Data with JPA/Hibernate ORM.
- [ ] Avoided assuming all Spring Data modules share identical APIs/semantics.
- [ ] Chosen repositories for simple CRUD and templates/native drivers when needed.
- [ ] Verified converters for `_id`, nulls, dates, and numeric precision.
- [ ] Defined policies for schema evolution and unknown fields.
- [ ] Created/migrated real indexes, not just annotations.
- [ ] Tracked query plans/scan metrics for critical methods.
- [ ] Avoided full-document `save()` instead of atomic updates under contention.
- [ ] Enforced CAS/versions/unique constraints for business invariants.
- [ ] Scoped transactions/sessions appropriately for the engine.
- [ ] Avoided assuming `@Transactional` spans HTTP calls or message brokers.
- [ ] Verified official or documented support if using a JDBC driver/SQL endpoint.
- [ ] Verified SQL dialect, DML/transactions, metadata, and types on any JDBC bridge.
- [ ] Avoided treating Spring Data JDBC as a universal NoSQL framework.
- [ ] Avoided assuming standard JDBC APIs deliver performance portability.
- [ ] Chosen blocking/async/reactive intentionally without blocking the event loop.
- [ ] Managed shared client and pool lifecycles properly.
- [ ] Enforced TLS, IAM/roles, secrets rotation, and parameterized queries.
- [ ] Applied retries only where safe, with idempotency for unknown-outcome writes.
- [ ] Added integration tests against a compatible real database/service.
- [ ] Added tests for concurrency, stale reads, failover, and timeouts.
- [ ] Monitored pool metrics, retries, latency, query cost, and mapping errors.
- [ ] Preserved data/schema/transaction semantics and verified before/after during migrations.
- [ ] Avoided picking an abstraction layer solely for "shorter code."
- [ ] Designed ports/adapters around business invariants instead of vague `save(Object)`.

## 44. Summary

When connecting Java to NoSQL, four concepts must be clearly separated:

**1. Native Driver / SDK:** the layer communicating directly with the database/service, exposing query/command APIs, sessions, retries, topology, consistency, and native features. It usually sits underneath higher abstractions.

**2. Data Mapping:** converting BSON, JSON, key-value pairs, CQL rows, or graph records to and from POJOs. Mapping may live in a native SDK or in Spring Data. It **does not create transactions and does not fix bad query plans**.

**3. Spring Data:** integrates with Spring via repositories, templates/operations, converters, auditing, and module-specific transaction integration. It **normally uses the native driver underneath** and does not erase the differences among MongoDB, Cassandra, Redis, Neo4j, and Elasticsearch.

**4. JDBC When Available:** the `Connection`–`PreparedStatement`–`ResultSet` Java API, appropriate when a NoSQL engine exposes a **driver/SQL query endpoint** and workloads need SQL/BI integration. JDBC **does not turn NoSQL into a relational database** or add ACID/joins unsupported by the backend. Spring JDBC, Spring Data JDBC, JPA, and R2DBC are distinct stacks and abstractions—never conflate their names.

A practical choice typically combines:

- **Repository** for clear CRUD inside Spring.
- **Template/mapper** for dynamic queries and partial updates.
- **Native driver/SDK** for specialized features, fine-grained control, and write paths carrying strict invariants.
- **JDBC** for SQL reporting/tooling when the product provides a supported contract.
- **Domain ports/adapters** when business invariants must be decoupled from storage technology.

**Most important principle:** *Choose Java layers to match the real data access path, transaction boundaries, and underlying NoSQL characteristics. Good abstractions make code ergonomic; they do not replace the partitioning, indexing, consistency, and idempotency guarantees your application must design.*
