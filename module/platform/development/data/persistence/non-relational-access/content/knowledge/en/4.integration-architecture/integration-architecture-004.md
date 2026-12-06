# Distinguishing Domain Objects, Persistence Objects, and Query Result DTOs

In a Java application accessing NoSQL datastores, an “order” can appear in several forms: a Java object holding business rules, a BSON document in MongoDB, a summary row in Cassandra, a cached value in Redis, or a cluster of nodes and relationships in Neo4j. Meanwhile, an API might only return the order code, status, and total amount. **These are representations serving different purposes**; trying to use a single Java class for every purpose often couples business logic to the database, leaks data, and makes query optimization harder.

This lesson belongs to the **Integration Architecture** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. Its goal is to design boundaries among business logic, storage mechanics, and query results for Java applications that may use MongoDB (document), Redis (key–value), Cassandra (wide-column), or Neo4j (graph), while controlling indexes, consistency, transactions, scalability, and data-access errors.

After this lesson, you will be able to:

- Identify **domain objects**, **persistence objects**, and **query result/read DTOs** within the same processing flow.
- Define the responsibilities of each model and write mappers between them without introducing storage details into business rules.
- Distinguish data used to **rehydrate domain state** from data **meant solely for display or reporting**.
- Design repository and query service classes for Java, including cases where data is replicated, denormalized, or fetched across multiple NoSQL systems.
- Recognize the impacts of concurrent updates, sensitive data, schema changes, driver errors, and synchronization lag.

## 1. Three Ways of Viewing One Entity

| Representation | Primary purpose | Example for an order | Who should depend on it? |
| --- | --- | --- | --- |
| **Domain object** | Expresses business concepts, state, and invariants | `Order` with `markPaid()`, checks against paying twice, computes total from line items | Domain services, use cases, repository interfaces |
| **Persistence object** | Matches the format, keys, indexes, and constraints of a datastore | `OrderDocument` with `_id`, `tenantId`, `schemaVersion`; or a Cassandra row with partition key | Adapters, drivers, mappers, migrations |
| **Query result / read DTO** | Returns the exact subset of data a query or consumer needs | `OrderSummary` containing `id`, `status`, `totalVnd`, `createdAt` | Query services, application services, API presenters |

**The same business concept does not require the same structure.** `Order` may carry behavior and rules; `OrderDocument` carries extra storage metadata; `OrderSummary` may carry only four fields and have no capability to mutate an order.

Also distinguish two terms often lumped together as “DTO”:

- **Projection/read DTO**: the internal result of a query, such as a summary retrieved from MongoDB or Cassandra.
- **Response DTO**: the data contract of an HTTP/gRPC API. A projection can be mapped to a response to stabilize field names, date formatting, status codes, currency units, and access controls.

In small applications, projection and response DTOs may share a type if responsibilities do not conflict. When APIs are versioned, serve multiple clients, or have differing security rules, separate them more cleanly.

### A Comparative Example

Order `O-100` has three representations:

```text
DOMAIN
Order(id="O-100", status=PAID, lines=[...], version=3)
  - validateTransition(...)
  - totalVnd()
  - markPaid()

MONGODB STORAGE (example)
{
  "_id": "T-1:O-100",
  "tenantId": "T-1",
  "orderId": "O-100",
  "statusCode": "PAID",
  "lineItems": [...],
  "totalVnd": 300000,
  "createdAt": ISODate(...),
  "version": 3,
  "schemaVersion": 1
}

QUERY RESULT (example)
{
  "orderId": "O-100",
  "status": "PAID",
  "totalVnd": 300000
}
```

Here `totalVnd` is data that **can be derived from the domain** and **may be stored redundantly** to speed up queries. If stored redundantly, the write adapter must keep this value in sync with line items. Never assume that every field present in a persistence object is safe to return via an API.

## 2. Domain Objects: Protecting Business Meaning and Invariants

Domain objects express what the system *knows and permits* regarding business rules. For example:

- An order must have at least one line item.
- Item quantities must be positive, and unit prices non-negative.
- An order may transition from `CREATED` to `PAID` only under defined rules.
- The total amount is computed consistently from line items, rather than accepting an arbitrary number from the client.

An illustrative Java version:

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

enum OrderStatus { CREATED, PAID, CANCELLED }

record OrderLine(String sku, int quantity, long unitPriceVnd) {
    OrderLine {
        if (sku == null || sku.isBlank()) throw new IllegalArgumentException("sku");
        if (quantity <= 0) throw new IllegalArgumentException("quantity");
        if (unitPriceVnd < 0) throw new IllegalArgumentException("unitPriceVnd");
    }

    long totalVnd() {
        return Math.multiplyExact(quantity, unitPriceVnd);
    }
}

final class Order {
    private final String tenantId;
    private final String id;
    private final List<OrderLine> lines;
    private final OrderStatus status;
    private final long version;
    private final Instant createdAt;

    Order(String tenantId, String id, List<OrderLine> lines,
          OrderStatus status, long version, Instant createdAt) {
        if (tenantId == null || tenantId.isBlank()) throw new IllegalArgumentException("tenant");
        if (id == null || id.isBlank()) throw new IllegalArgumentException("id");
        if (lines == null || lines.isEmpty()) throw new IllegalArgumentException("lines");
        if (version < 0) throw new IllegalArgumentException("version");
        this.tenantId = tenantId;
        this.id = id;
        this.lines = List.copyOf(lines);
        this.status = Objects.requireNonNull(status);
        this.version = version;
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    Order markPaid() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException("Cannot pay from " + status);
        }
        return new Order(tenantId, id, lines, OrderStatus.PAID,
                         Math.addExact(version, 1), createdAt);
    }

    long totalVnd() {
        long sum = 0L;
        for (OrderLine line : lines) sum = Math.addExact(sum, line.totalVnd());
        return sum;
    }

    String tenantId() { return tenantId; }
    String id() { return id; }
    List<OrderLine> lines() { return lines; }
    OrderStatus status() { return status; }
    long version() { return version; }
    Instant createdAt() { return createdAt; }
}
```

This is a simplified example: real products require rules for payments, refunds, pricing, currencies, and minor currency units. Using `long` suits integer VND amounts within expected ranges; `Math.addExact` and `Math.multiplyExact` help detect overflow. If supporting multiple currencies or decimals, use a `Money` model that explicitly specifies currency and scale.

**Notable point:** `Order` knows nothing about `_id`, collections, partition keys, TTLs, or Cypher/CQL syntax. It enforces business logic even if the system switches from MongoDB to another storage mechanism. This separation is not mandatory for every trivial CRUD case; its value grows with richer invariants and multiple storage styles.

Domain objects are usually **not** what should be returned over HTTP: methods like `markPaid()` carry business semantics, while fields like cost prices, metadata, internal versions, or sensitive data must not be exposed by default.

## 3. Persistence Objects: Reflecting Each Database's Characteristics

Persistence objects are designed to store and retrieve data efficiently, matching the engine's format and constraints. They may include:

- Access keys (`_id`, partition keys, Redis keys, application graph node IDs) and fields serving indexes.
- A version field to prevent overwrites, and `schemaVersion` for reading legacy data.
- Derived fields such as `totalVnd`, `customerNameSnapshot`, or `lastUpdatedAt` to avoid joins or support filtering/sorting.
- Embedding/splitting and normalization/denormalization suited to read and write operations.
- Type conversions for `Instant` to BSON datetime, UUID, numbers, lists, or graph properties.

For instance, an order can be stored in MongoDB as a document:

```json
{
  "_id": "T-1:O-100",
  "tenantId": "T-1",
  "orderId": "O-100",
  "statusCode": "PAID",
  "lineItems": [
    {"sku": "BOOK-1", "qty": 2, "priceVnd": 150000}
  ],
  "totalVnd": 300000,
  "version": 3,
  "createdAt": {"$date": "2026-11-20T08:15:00Z"},
  "schemaVersion": 1
}
```

This structure deliberately differs from the domain: `qty` and `priceVnd` are storage field names, `totalVnd` is materialized, and `_id` combines tenant and order ID to prevent collisions when IDs are unique only within a tenant. If the application uses globally unique IDs, a different key may be chosen. Key and index choices depend on actual queries.

### MongoDB Adapter Translating Between Domain and Document

Place mappers inside the infrastructure layer, where depending on the MongoDB Java Driver is permitted:

```java
import java.util.Date;
import java.util.List;
import org.bson.Document;

final class MongoOrderMapper {
    Document toDocument(Order order) {
        List<Document> items = order.lines().stream()
            .map(line -> new Document("sku", line.sku())
                .append("qty", line.quantity())
                .append("priceVnd", line.unitPriceVnd()))
            .toList();

        return new Document("_id", order.tenantId() + ":" + order.id())
            .append("tenantId", order.tenantId())
            .append("orderId", order.id())
            .append("statusCode", order.status().name())
            .append("lineItems", items)
            .append("totalVnd", order.totalVnd())
            .append("version", order.version())
            .append("createdAt", Date.from(order.createdAt()))
            .append("schemaVersion", 1);
    }

    Order toDomain(Document stored) {
        List<Document> items = stored.getList("lineItems", Document.class);
        List<OrderLine> lines = items.stream()
            .map(item -> new OrderLine(
                item.getString("sku"),
                ((Number) item.get("qty")).intValue(),
                ((Number) item.get("priceVnd")).longValue()))
            .toList();

        return new Order(
            stored.getString("tenantId"),
            stored.getString("orderId"),
            lines,
            OrderStatus.valueOf(stored.getString("statusCode")),
            ((Number) stored.get("version")).longValue(),
            stored.getDate("createdAt").toInstant()
        );
    }
}
```

These two methods illustrate the *translation boundary*. `toDomain` assumes data has passed schema version checks and contains all required fields; production adapters need rules for missing fields, `null` values, legacy/invalid statuses, overflow, dates, and migrations. If a document is malformed, fail with a clear data error rather than silently constructing an `Order` that violates invariants. On updates, you may `$set` only changed fields or perform a conditional replacement, depending on requirements and lost-update prevention.

In a single-database architecture, the repository can read the document → convert to `Order` → execute business logic → write back valid state. If multiple services share a database, align on schema ownership and update strategies.

### One Domain Concept May Require Multiple Persistence Objects

A single `Order` in the domain can have multiple query-serving representations:

| Storage system | Typical persistence representation | Why it differs from the domain |
| --- | --- | --- |
| **MongoDB** | `orders` document with `_id`, `lineItems`, `version`, data read together | Bounded embedding; query-driven indexes; BSON document size limits |
| **Redis** | `order-summary:T-1:O-100` → cached JSON/hash with TTL | Keys and TTLs serve fast access; does not hold full domain rules |
| **Cassandra** | `orders_by_id` and `orders_by_customer_month` with distinct partition/clustering keys | Data duplication per query, potentially requiring multi-table writes |
| **Neo4j** | `(:Customer)-[:PLACED]->(:Order)-[:CONTAINS]->(:Product)` with properties | Stores relationships for graph traversal instead of embedding every link in an object |

**Redis:** cached values may hold a serialized summary and `expiresAt`; they should not be treated as the sole source for verifying balances or payment status unless the system is explicitly designed with durability for that purpose. Key counts, TTLs, eviction behavior, and serialization are storage decisions, not `Order` rules.

**Cassandra:** storing by `orders_by_customer_month` means a summary row might only contain `customerId`, `createdAt`, `orderId`, `statusCode`, and `totalVnd`. One domain aggregate may be written across multiple tables; redundant writes speed up reads but require handling updates, retries, and reconciliation. Partition keys and clustering columns dictate supported queries.

**Neo4j:** an `Order` domain object could be reconstructed from an `Order` node and `CONTAINS` relationships. Nodes/relationships are storage representations; the domain does not need `Node` or `Relationship` classes. When multi-hop relationships are the primary operation, the adapter can return projections directly from Cypher without hydrating full aggregates.

There is no need to use all four technologies in one system. Choose stores and read-model counts using real workload data and operational costs.

## 4. Query Result Data: Minimal Contracts for Consumers

An order-list screen usually does not need to rehydrate the entire `Order` to enforce invariants. It only needs data for a specific question:

```java
import java.time.Instant;

public record OrderSummary(
    String orderId,
    String status,
    long totalVnd,
    Instant createdAt
) {}
```

`OrderSummary` is a read DTO: it has no `markPaid()` operation, owns no line items, and has no permission to write back to the database. It also must not contain internal-only fields (tokens, cost prices, storage keys, sensitive customer data).

A read adapter can **project directly** from MongoDB to the DTO without building `Order`:

```java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.fields;
import static com.mongodb.client.model.Projections.include;

import com.mongodb.client.MongoCollection;
import java.util.Optional;
import org.bson.Document;

final class MongoOrderSummaryQueries {
    private final MongoCollection<Document> collection;

    MongoOrderSummaryQueries(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    Optional<OrderSummary> find(String tenantId, String orderId) {
        String storageId = tenantId + ":" + orderId;

        Document doc = collection.find(eq("_id", storageId))
            .projection(fields(include("statusCode", "totalVnd", "createdAt")))
            .first();

        if (doc == null) return Optional.empty();

        return Optional.of(new OrderSummary(
            orderId,
            doc.getString("statusCode"),
            ((Number) doc.get("totalVnd")).longValue(),
            doc.getDate("createdAt").toInstant()
        ));
    }
}
```

This example assumes `_id` was indeed constructed as `tenantId + ":" + orderId` on the write path and that documents contain the expected fields. In production, enforce ID normalization/validation, tenant authorization, schema evolution, handling of missing projection fields, and index/query testing. Passing `tenantId` as a parameter alone does not replace authorization; the tenant must come from a trusted context.

**Benefits:** fewer bytes read, fewer object allocations, and no hydrating unused fields. Still, DTOs do not bypass security rules: the API must still control which orders callers may view and which fields are exposed.

### Distinguishing Database Projections from API Responses

A projection may carry storage code `statusCode = "PAID"`, while the response requires localized labels or a different contract:

```json
{
  "id": "O-100",
  "state": "paid",
  "amount": {
    "currency": "VND",
    "minorUnits": 300000
  }
}
```

The presentation layer can convert `OrderSummary` into JSON fitting the contract. Lowercasing status to `paid`, adding currency, and renaming `orderId` to `id` are **API decisions** and should not force database schema changes every time a client updates its design.

Some queries may return **streams, paginated results, or aggregations** rather than a single object. With Cassandra, DTOs can be built from each `Row` via `CqlSession`; with Neo4j, from `RETURN` columns of a `Record`; with Redis, from a cached hash or JSON payload. Never pass driver `Row`, `Document`, or `Record` objects directly to controllers or external clients.

## 5. Application Flows: When Do You Need Domain Objects vs. DTOs Only?

```mermaid
flowchart TD
    A[HTTP command: pay order] --> B[Application use case]
    B --> C[Repository interface]
    C --> D[MongoDB adapter]
    D --> E[(Order document)]
    E --> D
    D --> F[Map document to Order domain]
    F --> G[Check business rules]
    G --> H[Conditional write with version]
    H --> E

    Q[HTTP query: order summary] --> R[Query service]
    R --> S[Read adapter]
    S --> E
    E --> S
    S --> T[Project fields to OrderSummary]
    T --> U[Map to API response]
```

**Command flow:** the application receives an intent to change state, loads the aggregate via a repository, invokes `markPaid()`, writes the result with a version condition, and returns the outcome or reports a conflict. State-transition rules live in the domain; driver-level conditional update logic lives in the adapter.

**Query flow:** the application receives a display request, performs projection, pagination, and maps to a DTO/response; it usually does not need the full `Order` because no state transition is being validated.

Reasonable exceptions exist. A query serving a complex business decision may need domain objects. Conversely, simple CRUD can reuse a single data type within a narrow scope. The architectural rule is **never let one type represent conflicting responsibilities**.

### Using Repository Interfaces to Maintain Dependency Boundaries

```java
import java.util.Optional;

interface OrderRepository {
    Optional<Order> findById(String tenantId, String orderId);

    // Save new state if current stored data still matches expected version.
    boolean saveIfVersion(Order updated, long expectedVersion);
}

interface OrderSummaryQueries {
    Optional<OrderSummary> find(String tenantId, String orderId);
}
```

Repository interfaces describe required business capabilities. Adapters can implement them with the MongoDB Java Driver, Spring Data, or another engine. `saveIfVersion` must translate into a true conditional update, not a read followed by two independent write commands.

Example MongoDB update approach:

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

boolean savePaid(
        MongoCollection<Document> collection, Order original, Order paid) {
    UpdateResult result = collection.updateOne(
        and(
            eq("_id", original.tenantId() + ":" + original.id()),
            eq("tenantId", original.tenantId()),
            eq("version", original.version())
        ),
        combine(
            set("statusCode", paid.status().name()),
            set("version", paid.version())
        )
    );
    return result.getModifiedCount() == 1;
}
```

This snippet assumes `paid` was created via `original.markPaid()` and no line items changed. The version condition prevents **lost updates** between concurrent writers, though only across write paths that respect the version check. If multiple documents/collections must be updated atomically, evaluate an appropriate transaction. When a timeout occurs, you cannot deduce for certain whether the write succeeded; re-read state or use idempotent operation identifiers before retrying.

## 6. One Domain Object Can Have Multiple Representations and Read Models

In real systems, mapping cardinality is often **1-to-N or N-to-1**, not strictly 1-to-1:

```text
Order domain
   |
   +--> orders MongoDB (source of state)
   |
   +--> orders_by_customer Cassandra (paginated lists)
   |
   +--> order_summary Redis cache (fast key lookup)
   |
   +--> graph relationships Neo4j (if relationship queries exist)

Query questions:
  GET /orders/O-100          -> OrderDetailsResponse
  GET /customers/C-7/orders  -> Page<OrderSummaryResponse>
  GET /analytics/revenue     -> RevenueReportRow
```

This diagram only illustrates deployment possibilities; it does not recommend using four stores by default. If MongoDB alone satisfies queries and operational goals, projecting directly from MongoDB may be enough.

The **source of truth** is where authoritative business state is decided. Read models, caches, and reports are derived views that may lag. Whenever caches or replicas exist in other stores, clarify:

1. **Who writes:** a single write owner or multiple services? Are direct edits to read models allowed?
2. **When sync happens:** same transaction, events via outbox/CDC, asynchronous updates, or periodic recomputation?
3. **Ordering and duplicates:** does each change carry `eventId`, `aggregateId`, `version`; are consumers safe on replay?
4. **Lag:** how long might a customer who just paid see an older status in list views?
5. **Recovery:** if the cache is wiped, read table corrupted, or events fail processing, is there a rebuild and reconciliation path?

If the write model lives in MongoDB and summaries live in Cassandra/Redis, simultaneous writes to two stores from Java have no cross-system atomic transaction guarantee. One option is writing an outbox record in the same transaction as the source change (when feasible), then publishing events to consumers updating projections. Consumers must be idempotent and handle out-of-order delivery. This trades off for eventual consistency; it is **unsuitable** when a business invariant strictly requires atomicity across two stores at commit time.

## 7. Common Architectural Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Returning `Document`/Cassandra `Row`/Neo4j `Record` directly from APIs | Leaks internal keys, sensitive fields, database schemas, and codecs | Map to response DTOs, filter fields by authorization, test API contracts |
| Attaching storage annotations and driver dependencies to every domain object | Couples business rules to the engine, hard to test and switch storage models | Separate mappers/adapters when business complexity and change needs justify it |
| Using `OrderSummary` to update orders | Missing line items, version, invariants; easily overwrites unloaded fields | Commands load the aggregate or perform conditional updates preserving all invariants |
| Always hydrating full aggregates for list queries | Over-reading, wasted memory and extra queries, awkward pagination | Query projections directly, use query-aligned read models |
| Letting read DTOs carry `passwordHash`, tokens, or cost data | Risk of leaking data to clients | Field allowlisting, tenant/object authorization, and serialization tests |
| Using `enum.name()` as an unversioned API contract | Renaming enums breaks clients or legacy data | Stable codes, conversion mappers, and compatibility policies |
| Denormalizing across tables/keys without reconciliation | Stale/wrong display state when one write fails | Outbox/CDC, idempotency, versioning, replay/rebuild, and lag monitoring |
| Mappers silently turning nulls/invalid values into “valid” data | Masks corruption, violates business invariants | Validation, versioned migrations, explicit errors, and alerts |
| Controllers building raw CQL/Cypher/Mongo queries | Mixes business logic with driver details, hard to enforce tenant/timeouts | Query services + dedicated adapters with testable queries |

Not every system needs three class sets for every entity. Layer separation is a tool to reduce coupling and risk when responsibilities diverge; apply it selectively to complex aggregates or APIs with notably different response shapes.

## 8. Technical Decisions When Implementing with Java and NoSQL

### 8.1. Data Types, Nulls, and Versioning

- **Identifiers:** standardize strings/UUIDs/longs and uniqueness scopes; never let clients forge tenant-prefixed composite keys.
- **Money:** define minor units, currency, and exact storage types; avoid `double` for business monetary totals.
- **Timestamps:** store `Instant` in UTC for comparison/sorting and convert timezones at presentation; mind differing engine precisions.
- **Optional fields:** distinguish `missing`, `null`, and defaults; use deliberate migrations or mappers.
- **Schema evolution:** include `schemaVersion` for long-lived data; migrate legacy data safely rather than assuming uniform structure across all documents.
- **Concurrent updates:** use optimistic locking/versions or properly scoped transactions; keep invariant checks on the command path.

### 8.2. Choosing Queries and Indexes Based on DTOs

Design DTOs from business questions, then derive queries. For instance, a customer order list page needs `customerId`, `createdAt`, `status`, and `totalVnd`; filtering/sorting needs drive MongoDB indexes or Cassandra partition/clustering keys. In Neo4j, `RETURN` only needed properties and start from indexed/constrained nodes. With Redis, decide whether one key returns all needed values or multiple keys must be combined.

You cannot optimize performance solely by trimming DTO fields if the query still scans collections or traverses excessive relationships; inspect execution plans, partition fan-out, latency, and actual bytes read.

### 8.3. Distinguishing Errors at the Right Layer

| Scenario | Primary handling layer | Reasonable behavior |
| --- | --- | --- |
| Invalid business state transition | Domain | Return specific business error |
| Record does not exist | Repository/query adapter + application | `Optional.empty()` or controlled not-found error |
| Two writes on same version | Detected by adapter, decided by application | Conflict and deliberate re-read/retry |
| Database timeout or lost connection | Adapter/infrastructure | Classify transient/unknown outcome, retry per idempotency |
| Legacy data missing fields or codec error | Mapper/migration | Version translation, log/metric recording, or data error |
| Read model lagging | Query service/application | Reflect eventual consistency policy, measure lag, offer source read when required |
| Unauthorized read of another tenant's order | Authentication/authorization in application and query | Reject without leaking record existence even if ID is known |

Specific drivers influence how exceptions, timeouts, transactions, sessions, and retries map. The domain should not depend directly on `MongoException`, `DriverException`, `RedisCommandTimeoutException`, or Neo4j-specific result types; adapters translate them into error signals the application can handle cleanly.

## 9. Design Workflow Starting from a Concrete Query

For `GET /customers/{customerId}/orders?status=PAID`, walk through this decision sequence:

1. **Identify what must be returned:** each row has `orderId`, `createdAt`, `totalVnd`, `status`; with pagination and sorting.
2. **Identify invariants:** GET does not mutate order state; no need to hydrate `Order` to invoke business behaviors.
3. **Design DTOs:** `CustomerOrderListItem` and `Page<...>`, omitting shipping addresses or line-item details.
4. **Choose storage representations:** in MongoDB, evaluate indexing by tenant/customer/status/createdAt; in Cassandra, consider a table by customer, bucket, and status if it fits query patterns; for caching, define refresh policies.
5. **Implement the adapter:** query with filters, sorting, page size, and projection; map driver-specific results to DTOs.
6. **Enforce access checks:** derive tenant and customerId from trusted security context, not merely trusting URL parameters.
7. **Measure and verify:** test with high-order-count customers; measure P95/P99 latency, bytes transferred, partition counts, indexes, retries, and newly updated statuses not yet synced to read models.

Quick pre-merge checklist for a feature:

| Question | Expectation |
| --- | --- |
| Are business rules kept outside mappers/drivers? | Domain or use case owns clear responsibility |
| Can database schema change without breaking the API? | Mappers and DTOs act as translation boundaries |
| Do queries return only needed fields? | Justified projections or read models |
| Do DTOs lack fields required for updates? | Never used as command models if missing invariants |
| Are there policies for versions, nulls, parse errors, timeouts? | Concrete examples and testable behaviors |
| Does replicated data have sync, idempotency, reconciliation? | Concrete workflow and monitoring metrics |
| Are authorization, tenant scope, and sensitive fields checked? | Enforced across all read/write paths |

## 10. Applied Exercise

A Java post-management service has these features:

- Authors edit titles and content, and may publish only when content is valid.
- `GET /posts/{id}` shows the post and the author's name.
- `GET /feeds?topic=java` returns the 20 latest posts with title, summary, thumbnail image, and like count.
- Each post can receive hundreds of thousands of comments; users paginate chronologically.
- `GET /recommendations/{userId}` finds posts liked by people the user follows.

**Tasks:**

1. Define the domain object and at least two invariants for `Post`; explain why comments should not automatically live inside every `Post` aggregate.
2. Propose a document persistence object for post content, a read model for feeds, and a way to store comments supporting paginated queries.
3. State possible roles for MongoDB, Redis, Cassandra, and Neo4j without assuming all must be used.
4. Design DTOs for the feed and for post details; specify sensitive/internal fields excluded from responses.
5. Describe how to handle cases where a post is published but the feed does not yet show the new item.

**Solution hints:** domain `Post` holds `authorId`, content, status, and publishing rules; `version` guards against overwrites. Content documents have `_id`, `authorId`, `content`, `statusCode`, `version`, and query indexes. Comments are stored separately by `postId` and timestamp, avoiding unbounded arrays. `FeedItem` needs only ID, title, summary, thumbnail, timestamp, and like count; feeds can be MongoDB projections or topic-partitioned read models if load warrants it. Redis can cache feeds with TTL/invalidation; Cassandra fits certain event streams or query-driven read tables; Neo4j can assist `FOLLOW`/`LIKES` traversals if recommendations rely on graph queries. When feeds update asynchronously, use identifiable events, idempotent consumers, lag monitoring, and source-read fallback strategies when immediate consistency is required.

**Remember:** domain objects answer **“what is valid in the business?”**; persistence objects answer **“how is data organized for efficient reads/writes?”**; query result DTOs answer **“what exactly does the caller need to know?”** Clearly mapping these three responsibilities is the foundation for integrating NoSQL in Java while preserving invariants, performance, and architectural adaptability.
