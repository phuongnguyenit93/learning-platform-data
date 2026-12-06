# Separating Data Model Decisions from Driver Call Details

## 1. Why Separate These Two Types of Decisions?

When building Java applications with MongoDB, Redis, Cassandra, or Neo4j, developers often start by asking: "Which API should I call to save and read data?" The more critical question comes first: **"How does the business need to access data, and with what guarantees?"**

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we learn how Java accesses four NoSQL families—document, key-value, wide-column, and graph—choosing drivers, designing reads/writes, and analyzing indexes, consistency, transactions, scalability, and error handling. The **Access Models** topic here focuses on one architectural boundary: **data model decisions must be driven by queries and business invariants; driver calls are merely the execution mechanism for those decisions**.

For example, a sales system needs to:

- Look up an order by order ID.
- List a customer's 20 most recent orders.
- Prevent two concurrent payment requests from overwriting each other's status.
- Find products related through co-purchasing behavior.
- Cache popular lookups while keeping an explicit authoritative source.

From these requirements, a team might pick MongoDB for orders, Redis for caching, Cassandra for high-volume customer activity streams, and Neo4j for relationship queries. Never choose a data model just because you know how to call <code>insertOne</code>, <code>GET</code>, <code>session.execute</code>, or <code>tx.run</code>.

After this lesson, learners will be able to:

1. Distinguish data access contracts, storage models, and driver APIs.
2. Select document/key-value/wide-column/graph models from access patterns, consistency needs, and scale.
3. Design **ports** (access capability interfaces) and **adapters** (datastore/driver implementations) in Java applications.
4. Keep driver types, query statements, physical schemas, and connections at the proper boundary.
5. Identify what must surface in the contract: conditional outcomes, data freshness, transaction limits, pagination, and errors.
6. Test business contracts independently of drivers, then test adapters against real databases.

## 2. Distinguishing Three Decision Layers

| Decision Layer | Primary Question | Artifacts to Produce | Example |
|---|---|---|---|
| **Business rules and access patterns** | Who reads/writes what? Which invariants must always hold? | Use cases, input/output conditions, consistency criteria | "Transition order CREATED to PAID only if version equals 7" |
| **Data model and datastore capabilities** | Organize as document, key, partition, or graph? What index and transaction scope? | Key/schema/index designs, consistency strategy, choice docs | Order document with unique index; atomic single-document update |
| **Adapter and Java driver** | Which API executes the requirement? How are sessions, timeouts, mapping, and errors handled? | Adapters, mappers, client config, integration tests | <code>MongoCollection.updateOne(...)</code> with version filter |

Dependency flow diagram:

~~~mermaid
flowchart TD
    U[Java use case: pay order] --> P[Port: OrderAccess]
    U --> C[Port: OrderViewCache]
    A[MongoOrderAdapter] -. implements .-> P
    R[RedisOrderCacheAdapter] -. implements .-> C
    A --> M[MongoDB Java Driver]
    R --> L[Lettuce Redis Client]
    M --> DB[(MongoDB)]
    L --> RD[(Redis)]
~~~

Source-code dependencies point from use cases to ports and from adapters to ports. Use cases know **what capability** they need; adapters know how to talk to drivers.

This does **not** mean data models are completely database-agnostic. Cassandra partitions, MongoDB indexes, or Neo4j traversals are architectural choices that shape access contracts. What must be protected is that swapping driver calls or client libraries does not silently alter business rules; real semantic differences must be made explicit and evaluated.

### Examples Separating Scope Properly

| Statement | Belongs To |
|---|---|
| "A retried order-creation request must not create two orders" | Business invariant |
| "Use a unique index on requestId to back this constraint" | MongoDB model/schema choice |
| "Catch duplicate-key errors and look up requestId" | MongoDB adapter |
| "Cache may lag authoritative data by up to 30 seconds" | Freshness contract and cache design |
| "Write Redis key using <code>SET key value EX 30</code>" | Redis adapter |
| "Activity list read by accountId and month, newest first" | Access pattern |
| "Partition key combines accountId and monthBucket" | Cassandra design |
| "Bind parameters in a prepared statement" | Cassandra adapter |

## 3. Start from an Access Pattern Table, Not CRUD Methods

Before picking drivers, list the questions the system must answer. For an order app:

| Access | Lookup Key | Order / Output | Scale and Correctness Questions |
|---|---|---|---|
| <code>getOrder</code> | <code>orderId</code> | Single order or not found | Must reads right after an update see fresh state? |
| <code>getOrdersOfCustomer</code> | <code>customerId</code> | Newest first; paginated | How many orders per customer? Must pagination survive concurrent writes? |
| <code>createOrder</code> | <code>requestId</code> | Return created ID | Can timeout retries create duplicates? |
| <code>markPaid</code> | <code>orderId</code>, <code>version</code> | Succeeded or not applied | How should two concurrent writers be handled? |
| <code>getRecentActivity</code> | <code>customerId</code>, time range | Latest N events | Write rate, retention, and partition width? |
| <code>recommendRelatedProducts</code> | <code>productId</code> or customer–product edges | List of related vertices | Are traversal depth and branching bounded? |

Beside each access path, note frequency, data growth, target latency, retention, payload size, and acceptable consistency. For writes, specify invariants, race conditions, and retry semantics. This document guides both **datastore choice** and **port design**.

### A Verifiable Decision Workflow

1. **Write queries in business terms.** E.g., "Fetch customer A's 20 latest activities in November."
2. **State data bounds.** Activities/customer/day, TTL, target latency, concurrent requests.
3. **Analyze guarantees.** Are read-your-writes, conditional writes, deletes, or multi-object transactions needed?
4. **Pick a storage model.** Document for reading an aggregate; key-value for key lookups; wide-column by partition/query; graph for paths/relationships.
5. **Design keys and indexes around queries.** Verify access paths and growth costs.
6. **Define business-oriented ports.** Express outcomes, errors, and read/write traits explicitly.
7. **Implement adapters using drivers.** Choose APIs, client settings, mapping, retries, and observability.
8. **Test semantics against real datastores.** Verify code honors the committed contract.

Switching from a sync driver to an async driver within the same datastore preserves most business and data model decisions, though async types on the port may need redesign. Switching from MongoDB to Cassandra significantly alters query design and transaction guarantees—do not treat it as a trivial adapter swap.

## 4. Choosing Data Models by Queries and Guarantees

### 4.1. Document: When the Access Unit Resembles an Aggregate

An order bundles customer info, shipping address, line items, and status. When most accesses read/update the whole order by ID, a single document offers a convenient atomic boundary.

Illustrative BSON representation:

~~~json
{
  "_id": "ord-101",
  "requestId": "req-abc",
  "customerId": "cus-7",
  "status": "CREATED",
  "version": 1,
  "createdAt": "2026-11-29T08:00:00Z",
  "items": [
    {"productId": "p-1", "quantity": 2, "unitPrice": 120000}
  ]
}
~~~

To enforce invariants, consider a unique index on <code>requestId</code>; to list orders by customer, design an index matching <code>customerId</code>, <code>createdAt</code>, and a sort tie-breaker. <code>createdAt</code> in JSON above is shown as a string; real MongoDB adapters should store BSON Date types suited for sorting and indexing.

**Model decisions** cover which fields belong in one aggregate, which keys to use, and what atomicity scope is needed. **Driver details** cover building <code>Document</code>, <code>Filters</code>, <code>Updates</code>, <code>Codec</code>, or calling <code>find()</code> and <code>updateOne()</code>.

### 4.2. Key-Value: When Keys and Expiration Rules Are Known

For a cached copy of order details, the model might be:

~~~text
Key:   order-view:ord-101
Value: {"id":"ord-101","status":"CREATED","version":1}
TTL:   30 seconds
~~~

Decisions must specify: whether the cache is a copy or source of truth, criteria for choosing TTL, how the app handles cache misses, stale data, or Redis outages, and whether source updates invalidate cache.

Choosing Lettuce vs. Jedis, calling <code>SETEX</code> vs. <code>SET ... EX</code>, or selecting JSON codecs are adapter details. However, **maximum acceptable staleness** belongs to the access contract; never bury it behind a generic <code>get(String)</code> interface.

### 4.3. Wide-Column: When Queries Follow Partitions

For a customer activity stream, a Cassandra design might look like:

~~~sql
CREATE TABLE customer_activity_by_month (
    customer_id text,
    month_bucket text,
    occurred_at timestamp,
    activity_id uuid,
    kind text,
    PRIMARY KEY ((customer_id, month_bucket), occurred_at, activity_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, activity_id ASC);
~~~

Each partition holds one customer's events for one month. Queries fetch newest events from a known partition:

~~~sql
SELECT occurred_at, activity_id, kind
FROM customer_activity_by_month
WHERE customer_id = ? AND month_bucket = ?
LIMIT 20;
~~~

Picking <code>customer_id</code> and <code>month_bucket</code> stems from write distribution and partition size bounds, not the driver's <code>execute</code> method name. If one customer emits excessive events, partitions can still overload; measure and narrow buckets if needed. Reading across multiple months requires the adapter or access layer to specify multi-partition querying, merging, and pagination.

Specify appropriate consistency levels, tombstone/TTL policies, and LWT costs if conditional writes are required. Never jam every query into one table or lean on <code>ALLOW FILTERING</code> to compensate for unmodeled access patterns.

### 4.4. Graph: When Questions Center on Relationships and Paths

With Neo4j, business logic may ask: "Which products are frequently bought by customers who bought product X?" Modeling uses <code>Customer</code> nodes, <code>Product</code> nodes, and purchase relationships; accuracy also depends on how individual purchases, duplicate edges, and time are represented.

Illustrative query listing products bought by a customer:

~~~cypher
MATCH (c:Customer {id: $customerId})-[:BOUGHT]->(p:Product)
RETURN p.id AS productId, count(*) AS purchaseCount
ORDER BY purchaseCount DESC, productId ASC
LIMIT $limit
~~~

To define "bought together," specify grouping rules by order or by customer; adding one <code>BOUGHT</code> edge does not guarantee the right answer. Node identifiers, uniqueness constraints, edge directions, traversal hops, and time rules are modeling choices. <code>session.executeRead()</code>, Cypher parameters, <code>Result</code> cursors, and transaction management are Neo4j Java Driver details.

### 4.5. Do Not Turn Four Datastores into Four Implementations of One Generic CRUD

A <code>Repository&lt;T&gt;</code> interface with <code>save/findAll/delete</code> helps in tiny prototypes, yet obscures core differences:

| Capability | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Common access unit | Documents and indexes | Keys and per-key data structures | Partitions and clustering | Nodes, relationships, patterns |
| Conditional writes | Atomic document filter/update; transactions when needed | <code>NX</code>, scripts, or command-model transactions | LWT for conditions, costlier than normal writes | Transactions, constraints, and Cypher predicates |
| Lists/pagination | Cursors, indexes, keysets per query | Key scans or specialized data structures, no arbitrary SQL-like queries | Driver paging state per query/partition | <code>SKIP/LIMIT</code>, keysets, or traversal design per case |
| Multi-hop relationships | Queryable/aggregatable in its own model | Must maintain structures manually | Usually precomputed read models | Native graph traversal capability |
| Freshness and transactions | Depends on concern/topology/transactions | Depends on replication/persistence and cache role | Depends on consistency level and design | Depends on transactions, cluster, and causal consistency needs |

Good abstractions express required capabilities; overly broad abstractions promise behaviors an adapter cannot guarantee.

## 5. Designing Intent-Driven Java Ports

### 5.1. Name Methods After Business Questions

The interface below contains zero driver classes, and each method carries concrete semantics:

~~~java
import java.time.Instant;
import java.util.Optional;

enum OrderStatus {
    CREATED, PAID, CANCELLED
}

record Order(
        String id,
        String customerId,
        OrderStatus status,
        long version,
        Instant createdAt
) {}

enum TransitionResult {
    APPLIED,
    NOT_APPLIED
}

interface OrderAccess {
    Optional<Order> findById(String orderId);

    // Transition CREATED -> PAID only when version matches expectedVersion.
    TransitionResult markPaidIfCreated(
            String orderId,
            long expectedVersion
    );
}
~~~

Naming <code>markPaidIfCreated</code> states the status precondition; <code>expectedVersion</code> makes concurrency control explicit. Returning <code>NOT_APPLIED</code> indicates the write did not apply, whether due to a missing record, a different status, or a changed version. Do not assert it is definitely <code>NOT_FOUND</code> without further evidence.

A use case consuming the port:

~~~java
final class PayOrder {
    private final OrderAccess orders;

    PayOrder(OrderAccess orders) {
        this.orders = orders;
    }

    TransitionResult execute(String orderId, long expectedVersion) {
        return orders.markPaidIfCreated(orderId, expectedVersion);
    }
}
~~~

<code>PayOrder</code> does not need to know whether MongoDB calls <code>updateOne()</code> or Neo4j runs Cypher. What matters is that the adapter implements the **semantics** "transition only while still CREATED and version matches."

### 5.2. Implementing the MongoDB Adapter

This example uses the MongoDB Java Sync Driver, assuming collection <code>orders</code> stores <code>_id</code>, <code>customerId</code>, <code>status</code>, <code>version</code> as BSON 64-bit integer, and <code>createdAt</code> as BSON Date. Client lifecycle is managed at application startup.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import java.util.Optional;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class MongoOrderAdapter implements OrderAccess {
    private final MongoCollection<Document> orders;

    MongoOrderAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    @Override
    public Optional<Order> findById(String orderId) {
        Document document = orders.find(eq("_id", orderId)).first();
        if (document == null) {
            return Optional.empty();
        }
        return Optional.of(new Order(
                document.getString("_id"),
                document.getString("customerId"),
                OrderStatus.valueOf(document.getString("status")),
                document.getLong("version"),
                document.getDate("createdAt").toInstant()
        ));
    }

    @Override
    public TransitionResult markPaidIfCreated(
            String orderId, long expectedVersion) {

        UpdateResult result = orders.updateOne(
                and(
                    eq("_id", orderId),
                    eq("status", "CREATED"),
                    eq("version", expectedVersion)
                ),
                combine(
                    set("status", "PAID"),
                    inc("version", 1L)
                )
        );

        return result.getModifiedCount() == 1
                ? TransitionResult.APPLIED
                : TransitionResult.NOT_APPLIED;
    }
}
~~~

Here one document updates atomically; status and version conditions are checked **inside the write command**, eliminating the race of "read CREATED then overwrite after someone else updated." Acknowledged writes are assumed. If stronger durability or post-write visibility is required, configure matching write/read concerns and topology.

Regarding <code>getLong("version")</code>, older documents might store a different numeric type. That is a schema/mapping issue solved by uniform conventions or migration—not an error to swallow and treat as "not found."

If <code>updateOne()</code> returns 0, do not immediately guess conflict vs. missing ID: either causes the filter to miss. A follow-up read can help pick an informative message, yet its state could already have shifted due to concurrency; APIs should reflect this boundary.

### 5.3. Keeping Mapping Boundaries Clean

With MongoDB, convert <code>Document</code> or driver POJOs to <code>Order</code> inside the adapter. With Cassandra, convert <code>Row</code> to business result types. With Neo4j, convert <code>Record</code>, <code>Node</code>, and <code>Relationship</code> to DTOs/records. With Redis, decode byte/string payloads into versioned representations.

**Do not leak** these types into domain/service code without an intentional reason:

~~~text
MongoCollection<Document>, ObjectId, Bson
RedisCommands<String, String>, RedisURI
CqlSession, PreparedStatement, Row, PagingState
org.neo4j.driver.Session, Result, Node, Record
~~~

For identifiers, if the system adopts MongoDB ObjectId or UUID as public IDs, consider representing them in the domain as dedicated ID types. An <code>OrderId</code> wrapper validates format without pulling driver dependencies into the core.

### 5.4. Placing Asynchrony at the Right Layer

If services run synchronously, ports can return <code>Optional&lt;Order&gt;</code>. In non-blocking architectures, ports can return <code>CompletionStage&lt;Optional&lt;Order&gt;&gt;</code> or the stack's reactive type.

Never block async calls with <code>join()</code> on event loops. Conversely, do not force every business layer onto reactive types simply because one adapter exposes reactive APIs. Align execution models with concurrency, framework, and operational requirements; standardize deadlines, cancellation, and error semantics at the port boundary.

## 6. Different Ports for Different Capabilities

Many systems need more than one read model. Define specialized ports rather than forcing everything behind <code>OrderAccess</code>:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

record OrderView(String orderId, String status, long version) {}

interface OrderViewCache {
    Optional<OrderView> get(String orderId);
    void put(OrderView order, long ttlSeconds);
    void evict(String orderId);
}

record Activity(
        String activityId, Instant occurredAt, String kind) {}

record ActivityPage(
        List<Activity> items, String nextCursor) {}

interface CustomerActivityReader {
    ActivityPage recentActivities(
            String customerId, String monthBucket,
            String cursor, int limit);
}

record ProductLink(String productId, long purchaseCount) {}

interface ProductRelationshipReader {
    List<ProductLink> purchasedProducts(
            String customerId, int limit);
}
~~~

These interfaces reflect distinct query shapes:

- <code>OrderViewCache</code> has TTLs and cache misses; it does not promise the latest state.
- <code>CustomerActivityReader</code> accepts a month bucket and cursor because Cassandra requires partition-scoped access and query pagination. Encoding details of paging state can stay hidden, while query limits must not be disguised.
- <code>ProductRelationshipReader</code> asks about relationships, letting the Neo4j adapter run Cypher and cap traversal.

In the cache interface, <code>ttlSeconds</code> is just an illustrative parameter; real APIs should use <code>Duration</code>, validate bounds, and centralize default TTL control. For activities, <code>nextCursor</code> is an **opaque** token generated by the adapter; callers must never parse it or assume it stays valid forever.

### Cache-Aside with an Authoritative Primary Store

~~~mermaid
sequenceDiagram
    participant API as Order Service
    participant C as Redis Cache Adapter
    participant M as MongoDB Order Adapter

    API->>C: get(orderId)
    alt Cache hit within acceptable freshness
        C-->>API: OrderView
    else Cache miss or cache unusable
        C-->>API: empty / cache error
        API->>M: findById(orderId)
        M-->>API: Order
        API->>C: put(view, TTL) when appropriate
        API-->>API: use authoritative source data
    end
~~~

This cache flow translates into explicit policy:

1. **Source of truth:** MongoDB holds authoritative order state.
2. **Cache miss:** read MongoDB; never conclude an order does not exist merely because the Redis key is absent.
3. **Cache hit:** accept staleness within published SLAs; if read-your-writes is mandatory, use invalidation, bypass, or version checks.
4. **Update:** after MongoDB writes succeed, evict or refresh cache; handle invalidation failures with TTLs, outbox/events, or reconciliation matching required guarantees.
5. **Redis outage:** decide fail-open to MongoDB vs. fail-closed based on business impact and load; prevent cache outages from stampeding the primary store.

The two adapters share no atomic transaction. Designs must tolerate the gap between source writes and cache refreshes, with monitoring, detection, and repair in place.

## 7. Where Differences in Consistency and Transactions Must Be Explicit

### 7.1. Which Guarantees Belong in Contracts?

You do not need every method to accept a store-neutral <code>ConsistencyLevel</code> parameter. That produces meaningless options for Redis or Neo4j. Instead, express observable requirements:

- "After successful payment, the caller must see status PAID on the next GET."
- "Leaderboards may lag live events by up to 60 seconds."
- "Status transitions succeed only if version and prior status still match."
- "Activity lists may have replication lag; pagination tokens are valid only for that query and duration."

Adapters select read/write concerns, consistency levels, transaction modes, session routing, and caching mechanisms to meet those commitments. For critical requirements, document **deployment configurations** required and integration tests proving them.

### 7.2. Guarantee Comparison Table

| Business Expectation | Available Mechanism | Do Not Infer |
|---|---|---|
| One order is never created twice per request ID | MongoDB unique index; conditional write or idempotency table | "Driver retried, so duplicates are impossible" |
| Only one writer advances state at a given version | MongoDB conditional filter, Cassandra LWT, or Neo4j transaction/condition | "I read it first, so writing afterward is safe" |
| Fast reads within acceptable staleness | Redis cache with TTL and invalidation | "Cache hits are always up to date" |
| Partition reads in a distributed cluster | Cassandra consistency level matching RF/topology | "Higher CL alone guarantees global linearizability for all ops" |
| Relationship queries over a consistent snapshot | Appropriately scoped Neo4j transaction | "One graph query syncs transactionally with MongoDB" |

If consistency is needed across aggregates, partitions, or datastores, analyze actual supported transactions or design asynchronous workflows with idempotency and reconciliation. Never promise cross-store atomicity simply by naming an interface method <code>saveAll</code>.

### 7.3. Timeouts and Indeterminate Outcomes

A hard case occurs when a driver sends a write that succeeds on the database, yet the response is lost. The adapter may throw a timeout even though data persisted. Business logic then faces an **unknown outcome** and must not blindly treat it as a failure.

A sound order-creation contract can require a stable <code>requestId</code>, uniqueness enforcement, and lookup by <code>requestId</code>. On retry, the adapter must prevent extra side effects; generating a new ID per retry breaks that guarantee.

Never collapse every driver exception into <code>Optional.empty()</code>. Only "absent" is an empty result; dropped connections, denied permissions, missed deadlines, constraint violations, and uncertain write states are distinct conditions.

## 8. Placing Driver Mechanics Where They Belong

### 8.1. Connections and Lifecycles

The application tier configures, manages, and closes clients/sessions per driver docs:

- MongoDB <code>MongoClient</code> is usually shared across the app lifecycle; obtain collection handles from it.
- Redis Lettuce <code>RedisClient</code> and connections require lifecycle management, appropriate sharing, and sync/async modes.
- Cassandra <code>CqlSession</code> is usually reused; configure contact points, local datacenter, credentials, and TLS.
- Neo4j <code>Driver</code> is usually shared; open sessions per unit of work and transactions as needed.

Never open a new connection per list item. Never embed long-lived sessions inside domain entities. Secrets, TLS, pooling, timeouts, and retries sit in composition/configuration and adapters, yet affect runtime behavior and belong in decision records.

### 8.2. Parameterized Statements and Mapping

- MongoDB: use filter/update builders or POJO codecs; manage unique constraints/indexes deliberately.
- Redis: establish clear key namespaces, versioned encoding/decoding, TTLs, and eviction policies.
- Cassandra: prepare CQL and bind parameters; target the right partition key and paginate with driver paging state.
- Neo4j: use Cypher parameters instead of concatenating user input; transaction callbacks must be safe to re-execute.

Never build queries via raw string concatenation with inputs. Keep physical field names like <code>_id</code>, <code>month_bucket</code>, or graph labels out of use cases unless they carry business meaning.

### 8.3. Categorizing Errors at the Boundary

Adapters can translate driver exceptions into stable categories for services:

| Meaningful Error Category | Service Response | Adapter Example |
|---|---|---|
| Not found | Return missing-data outcome | Missing document or cache miss after valid lookup |
| Not applied / conflict | Return conflict or prompt version reload | MongoDB update matched 0; Cassandra LWT <code>[applied]=false</code> |
| Bad data or schema | Record error, do not retry blindly | Missing required field, wrong version type, legacy JSON shape |
| Transient failure | Bounded retry if operation is safe | Dropped connection, node role failover |
| Indeterminate write outcome | Reconcile by operation/request ID | Timeout before receiving response |
| Auth / configuration error | Fix config/permissions, avoid retry loops | Invalid credentials, invalid TLS |

Check built-in driver retries before adding service-level retries. Multi-layer retries multiply request volume and side effects. Total deadlines, exponential backoff with jitter, and concurrency caps must be coordinated at application design time.

## 9. When Should Datastore Details Not Be Hidden?

Separating boundaries does not mean hiding everything at all costs. These capabilities may warrant **specialized ports** or explicit contract notes:

### 9.1. Cassandra: Partitions and Paging

<code>recentActivities(customerId, monthBucket, cursor, limit)</code> exposes <code>monthBucket</code> because it is a vital access constraint of the table design. Hiding partition keys behind an unconstrained <code>findAllByCustomer()</code> invites callers to trigger multi-partition fan-out and rising latency over time.

Paging state can be encoded by the adapter into an opaque token, signed and time-bounded per system policy. Callers must not treat tokens as fixed page numbers or reuse them across different query filters.

### 9.2. Neo4j: Traversals and Expansion Cost

Graph queries can fan out across many branches. Ports should express depth caps, node/edge budgets, or result limits whenever they affect SLAs. Do not return an unbounded subgraph under a promise of "all friends of friends."

### 9.3. Redis: TTL and Stale Data

For caches, TTLs and freshness must appear in contracts or API docs. Naming an interface <code>AuthoritativeOrderStore</code> misleads callers if the adapter only reads Redis without checking the source of truth.

### 9.4. MongoDB: Document Atomicity and Transaction Scope

A method saving an order and updating inventory in another document is not automatically atomic just because both go through <code>OrderRepository</code>. When business rules require multi-document atomicity, evaluate supported MongoDB transactions or redesign aggregates; document transaction limits and costs clearly.

**Practical rule:** abstract away a difference only if the system genuinely delivers **identical observable behavior** to callers. Surface real differences in consistency, keys, transactions, and cost in contracts or architecture decisions.

## 10. Testing: Proving Both Ports and Adapters

### 10.1. Testing Use Cases with Fakes

For <code>PayOrder</code>, a fake <code>OrderAccess</code> returning <code>APPLIED</code> or <code>NOT_APPLIED</code> verifies business branching without booting a database.

However, fakes do not verify that <code>updateOne()</code> predicates are right, unique indexes exist, or concurrent requests behave safely.

### 10.2. Port Contract Tests

Write a test suite per explicit contract:

| Contract | Key Tests | Observable Evidence |
|---|---|---|
| <code>OrderAccess</code> | Read existing/missing ID; update CREATED with matching version; repeated update | Exact <code>APPLIED/NOT_APPLIED</code> results, accurate version increment |
| <code>OrderViewCache</code> | Hit, miss, TTL, invalidation, legacy encoded payloads | Never silently serves corrupt payloads; expired TTL yields miss |
| <code>CustomerActivityReader</code> | Partition by customer/month; chronological order; cursors | Zero cross-customer leakage, page size respected |
| <code>ProductRelationshipReader</code> | Present edges, absent edges, duplicate writes | Lists and counts match business definition |

Sharing one contract test suite across two adapters makes sense **only when** both commit to equivalent semantics. Never force a Redis cache fake and an authoritative MongoDB store through identical strong-consistency assertions if their guarantees differ.

### 10.3. Integration Tests Against Real Datastores

Run isolated MongoDB/Redis/Cassandra/Neo4j containers, apply expected schemas/indexes/constraints, and exercise real drivers. Critical cases:

1. Create an order document; verify BSON mapping of <code>version</code>, <code>createdAt</code>, and status enums.
2. Two writers with the same <code>expectedVersion</code> update one order: only one succeeds.
3. Two requests with the same idempotency key: create exactly one order per policy.
4. Cache key expiration, source update before invalidation, simulated temporary Redis outage.
5. Cassandra reading exact partitions/buckets, pagination, and query bounds.
6. Neo4j uniqueness constraints and parameterized relationship queries.
7. Connection timeouts / dropped responses producing unknown outcomes; verify retries avoid duplicates.

Besides pass/fail results, record consistency configs, datastore/driver versions, index/constraint definitions, datasets, and p95/p99 measurements for typical queries.

### 10.4. Checking Dependency Structure

A simple architecture rule restricts package dependencies:

~~~text
domain/
  Order.java
  OrderAccess.java

application/
  PayOrder.java

infrastructure/
  mongo/
    MongoOrderAdapter.java
    MongoOrderMapper.java
  redis/
    RedisOrderViewCache.java
  cassandra/
    CassandraActivityReader.java
  neo4j/
    Neo4jProductRelationshipReader.java

configuration/
  DataAccessConfiguration.java
~~~

Enforce via build/architecture tests: <code>domain</code> and <code>application</code> never import driver packages; adapters may import ports and drivers. This is a helpful guardrail, though never a substitute for behavioral tests.

## 11. Controlled Migrations and Driver Changes

Distinguish three kinds of changes:

| Change | Typically Impacts | Verification Needed |
|---|---|---|
| Upgrade MongoDB Java Driver | Adapters, codecs, timeout and connection config | Test mapping, queries, transactions, errors, and timeouts |
| Swap Redis client library while keeping Redis and cache model | Adapters and resource lifecycle | TTL, encode/decode, concurrency, and fallback |
| Move activity history from MongoDB to Cassandra | Data model, read/write paths, ports, migration | Partition keys, consistency, historical data, pagination, operational cost |
| Replace multi-join/lookup queries with Neo4j | Relationship model, data sync, query APIs | Edge definitions, projection consistency, traversal limits |

When switching datastores, the process usually requires:

1. Document current contract: inputs, outputs, freshness, ordering, invariants, and errors.
2. Design schemas/queries natively for the target engine rather than translating driver commands mechanically.
3. Implement the new adapter and integration tests for committed semantics.
4. Migrate/backfill data; verify counts, versions, relationships, and duplicate keys.
5. Run shadow reads or sampled comparisons; distinguish allowed lag from real data bugs.
6. Roll out with monitoring and rollback plans; note that writing new formats may make rollback non-trivial.
7. Retire old paths only after proving consumers and data have fully transitioned.

Direct dual writes to two datastores do not form a shared transaction; one store may succeed while the other fails. If maintaining projections, design outbox/events, idempotent handling, and reconciliation matching real guarantees.

## 12. Short Decision Record Example

> **ADR: Store Orders in MongoDB; Use Redis Strictly as Cache**
>
> **Context:** APIs fetch orders by ID, update status by version, and list orders per customer. Reads exceed writes; cache invalidation is needed on updates, while brief stale reads on non-critical screens are acceptable.
>
> **Decision:** MongoDB stores order documents with a unique index on request ID, list-query indexes, and conditional updates on status/version. <code>OrderAccess</code> expresses business behavior. Redis caches <code>OrderView</code> with TTL via <code>OrderViewCache</code>; services fall back to the authoritative source.
>
> **Consequences:** Must manage BSON mappings and index schemas; read-your-writes requires cache bypass or handling. No assumed transactions across MongoDB and Redis. Concurrency tests on MongoDB and TTL/fallback tests on Redis are mandatory.
>
> **Limits:** If time-series queries surge or deep graph queries are needed, open a new ADR to evaluate another read model and sync mechanism.

A good ADR captures rationale, consequences, and verification criteria. Saying "chose MongoDB Java Driver because it was easy to write" is only a tiny piece of the decision.

## 13. Common Design Mistakes

| Symptom | Issue | Fix |
|---|---|---|
| Domain services accept <code>Document</code> or <code>Row</code> | Business logic coupled to driver formats | Map inside adapters, return domain types |
| Repository only exposes <code>save(T)</code> despite overwrite protection needs | Cannot express concurrency preconditions | Name operations explicitly, take version params, check write outcomes |
| All databases implement <code>CrudRepository</code> as interchangeable | Masks consistency/transaction/partition differences | Split ports by real capability and contract |
| Blindly retrying every exception | Duplicate writes or request storms | Retry only when safe, with idempotency keys and retry budgets |
| Treating Redis cache miss as <code>NOT_FOUND</code> | Confuses cache with source of truth | Fall back to authoritative datastore |
| Cassandra <code>findAll()</code> scanning unbounded data | Access pattern detached from partitions | Define buckets, limits, cursors, and cost bounds |
| Unbounded Neo4j traversals | Load spikes as the graph grows | Cap depth/results and verify query plans |
| Services embedding Cypher/CQL across endpoints | Queries, mapping, and error handling scattered | Centralize access logic in adapters/query components |
| Mocking everything so tests always pass | Misses schemas, indexes, and concurrency semantics | Run integration tests against real databases |
| Assuming swapping a driver equals "changed data model" | Confuses technical plumbing with design | Re-evaluate access patterns, invariants, and cost models first |

## 14. Practice Exercise and Assessment Criteria

**Task:** Implement a Java order API with <code>GET /orders/{id}</code> and <code>PATCH /orders/{id}/pay</code>. Authoritative data lives in MongoDB; add a Redis cache for GET queries. Extend with one of two options: monthly activity history in Cassandra, or customer–product relationships in Neo4j.

**Deliverables:**

1. Build an access pattern table covering lookup keys, ordering, result size, consistency, and concurrency conditions.
2. Draw the dependency diagram service → port ← adapter → driver; define business-named ports.
3. Create indexes/constraints and design Redis keys; if using Cassandra, define partition/clustering keys; if using Neo4j, define nodes/edges and constraints.
4. Implement <code>MongoOrderAdapter</code> using conditional updates on <code>status=CREATED</code> and <code>version=expectedVersion</code>.
5. Implement cache-aside with TTL, invalidation, and fallback policy; state when GET may observe stale data.
6. Write use-case unit tests and real-datastore integration tests covering two competing writers, cache misses, and timeouts.
7. Author an ADR explaining model choices, transaction/consistency consequences, and limits to monitor.

**Acceptance criteria:** business code imports zero MongoDB/Redis/Cassandra/Neo4j libraries; port contracts reflect read/write semantics; tests prove only one conditional status transition succeeds; cache misses are never treated as lost orders; queries use proper index/partition/traversal plans; reports state costs and limits of the chosen model.

### Self-Evaluation Questions

1. If switching MongoDB Sync Driver to an async client, what must change? When must the port itself become async?
2. If a new requirement fetches all orders of a customer totaling millions of rows, is <code>findAllByCustomer()</code> still a sound contract?
3. Why is <code>updateOne()</code> returning 0 insufficient to conclude a record does not exist?
4. Why does moving from MongoDB to Cassandra usually demand redesigning queries and schemas even if the Java interface keeps the method name <code>findById</code>?
5. When Redis and MongoDB reflect different versions, what business rules govern which result the app returns?
6. Can an abstraction preserve identical method names while changing the consistency level callers observe? How do you catch that before release?

**Expected lesson outcome:** learners can decide **which data model satisfies queries and invariants**, implement it with the right Java drivers, and maintain clear architectural boundaries for testing, debugging, optimization, and technology changes while knowing precisely which guarantees must be upheld.
