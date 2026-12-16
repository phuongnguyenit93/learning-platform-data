# Choosing the Right Data Model for the Problem Domain

## Objectives

After this lesson, you can:

- Describe a business domain using entities, value objects, relationships, and invariants before choosing storage technology.
- Distinguish relational, document, key-value, graph, wide-column, time-series, and columnar analytics models.
- Choose a model based on queries, write patterns, consistency, scale, and how data evolves.
- Understand the role of data types, schemas, and constraints in turning domain rules into verifiable contracts.
- Distinguish schema-on-write and schema-on-read.
- Weigh normalization, denormalization, aggregate boundaries, and derived data.
- Design schemas that can evolve while remaining compatible with running applications.
- Recognize the cost of polyglot persistence and data duplication.
- Test schemas, migrations, invariants, and critical queries with realistic data.

## 1. Start from the problem domain, not from a database name

When designing data, the first question should not be "should we use SQL or NoSQL?". First, you need to understand which concepts the system describes, how those concepts relate, and what the business needs to protect.

For example, a sales system has the following concepts:

- Customer.
- Order.
- Order line.
- Product.
- Warehouse.
- Payment.
- Shipment.

Those concepts have relationships and rules:

- An order belongs to a customer.
- An order has one or more order lines.
- Each order line references a product and records the quantity and unit price at the time of ordering.
- An order cannot be confirmed if required information is missing.
- The total amount must be consistent with the order lines and discount policies.
- A payment must not be recorded twice for the same payment request.

This is the *domain model*. It describes the meaning of data and business rules, independent of how it is stored.

A good data model helps answer:

1. Which events and states does the system need to remember?
2. Which objects have a stable identity?
3. Which values only have meaning inside another object?
4. Which relationships must be protected by constraints?
5. Which operations must be consistent within the same transaction?
6. How do frequent queries need to read data?
7. Which data is updated together and which data has its own lifecycle?

Only after answering these questions do we have a basis for choosing a storage model and schema.

## 2. Data model and schema are related but distinct concepts

A **data model** describes how information and relationships between pieces of data are represented.

For example, the relational model represents data using tables, rows, columns, and keys. The graph model represents nodes and edges. The document model represents data as documents with nested structures.

A **schema** is a set of rules describing the structure and constraints of data according to a specific system.

A schema can specify:

- Field names and data types.
- Required or optional fields.
- Primary keys and foreign keys.
- Default values.
- Value domains.
- Uniqueness.
- Relationships between fields.
- Versioning or compatibility rules.

For example, the same order model can be represented with a SQL schema, JSON Schema, Avro schema, or data types in Java. Each schema expresses part of the contract according to the capabilities of the corresponding tool.

### 2.1. The domain model is not a copy of the storage schema

A domain object can have multiple representations:

~~~text
Domain model
    |
    +--> Relational tables
    |
    +--> JSON API contract
    |
    +--> Event message schema
    |
    +--> Search index document
~~~

For example, `Order` in an application can be stored across multiple relational tables, exposed via an API as JSON, and emitted as an `OrderPlaced` event for other systems.

These representations serve different purposes. There is no need to force them into the same physical structure.

### 2.2. Schema is a contract

A schema establishes a contract between components:

- Application and database.
- Message producer and consumer.
- API server and client.
- Input data and processor.
- Current service and future versions.

If a producer changes a field type or removes a field before the consumer updates, the system can fail even though each component still compiles individually.

Therefore, choosing a data model is also choosing how to manage contracts over time.

## 3. Classifying domain concepts: entity, value object, and relationship

Before choosing tables or documents, identify the nature of each concept.

### 3.1. Entity

An entity is an object with a stable identity over time. Two entities can have identical attributes and still be two different objects because their IDs differ.

For example:

- `Customer` has `customerId`.
- `Order` has `orderId`.
- `Product` has `productId`.

A customer's name can change and their address can change, but `customerId` still identifies the same customer.

### 3.2. Value object

A value object is defined by its value rather than by a separate identity.

For example:

- `Money` consists of `amount` and `currency`.
- `Address` consists of `street`, `city`, and `postal code`.
- `DateRange` consists of `start` and `end`.
- `Percentage` consists of a value within a valid range.

Two `Money` instances with the same `amount` and `currency` are generally considered equal by value.

Value objects are well suited for grouping fields that belong together semantically and protecting invariants in one place.

~~~java
public record Money(
    BigDecimal amount,
    Currency currency
) {
    public Money {
        if (amount == null || currency == null) {
            throw new IllegalArgumentException("Money fields are required");
        }
        if (amount.scale() > currency.getDefaultFractionDigits()) {
            throw new IllegalArgumentException("Unsupported precision");
        }
    }
}
~~~

This example illustrates placing rules inside a domain type. Actual rounding and precision rules must match the currency and the system's accounting policy.

### 3.3. Relationships

Relationships describe how concepts are linked:

- A customer has many orders.
- An order has many order lines.
- A product can appear in many order lines.
- A user can follow many other users.

Relationships can be represented using foreign keys, embedded objects, reference IDs, or graph edges depending on the model.

### 3.4. Aggregate and consistency boundary

In Domain-Driven Design, an aggregate is a cluster of objects managed through an aggregate root. Changes that need to protect invariants inside the aggregate are typically coordinated through the root.

For example, `Order` can be the aggregate root, while `OrderLine` belongs to the lifecycle of `Order`. Adding a line item, changing quantity, or confirming the order is performed through `Order`.

Aggregate boundaries help determine which data must be updated consistently together. They also help avoid designing a massive transaction that updates too many unrelated objects.

An aggregate boundary is a domain modeling decision; it does not automatically dictate using a single document or a single table. Storage should be chosen so that invariants can be protected at a reasonable cost.

## 4. Criteria for choosing a data model

No single storage model is optimal for every workload. Evaluate at least the following criteria.

### 4.1. Query patterns and access patterns

List the important queries:

- Find an order by ID.
- List a customer's orders over time.
- Find in-stock products in a warehouse.
- Calculate total revenue by month.
- Find connection paths between two users.
- Read all events of a device over time.

Each model has different strengths. A model aligned with frequent access patterns reduces unnecessary joins, scans, or fan-out.

### 4.2. Write patterns and update frequency

You need to know:

- Is data written record-by-record or in batches?
- Can multiple writers update the same entity?
- Do multiple tables need to be updated in one transaction?
- Is data mostly append-only or frequently updated?
- Are there very high write-throughput requirements?

A model optimized for reads can incur high write costs, and vice versa.

### 4.3. Relationships and invariants

If data has many tight relationships and must guarantee referential integrity, the relational model is often a natural choice.

If data has nested structure, is read by aggregate, and rarely needs cross-aggregate joins, a document model may fit.

If queries primarily traverse multi-hop relationships, a graph model may be more suitable.

### 4.4. Consistency and transactions

Identify operations that require atomicity:

- Updating a balance and recording a ledger entry.
- Deducting inventory and creating a reservation.
- Creating an order and writing an outbox event.
- Updating multiple components belonging to the same invariant.

If ACID transactions across multiple rows or tables are needed, check whether the database supports them and whether the model can leverage them.

Across multiple services or separate stores, you may need eventual consistency, an outbox, or a saga instead of a global transaction.

### 4.5. Scale and load shape

Estimate:

- Current record count and growth rate.
- Size per record/document.
- Read/write ratio.
- Access distribution skew (hot keys).
- Acceptable latency.
- Number of deployment regions and availability requirements.
- Index, storage, and replication costs.

Do not choose a complex distributed model solely on the assumption that the system will reach massive scale. Measure the workload and forecast real growth before optimizing prematurely.

### 4.6. Schema evolution

Data can outlive the application version that created it. The model must support:

- Adding fields.
- Renaming or changing field types.
- Changing relationships.
- Migrating legacy data.
- Maintaining old consumers during a transition period.
- Reading data created by previous versions.

Schema evolvability is a design criterion from the beginning, not something only addressed when production breaks.

## 5. The relational model

The relational model organizes data into relations, typically implemented as tables consisting of rows and columns.

For example:

~~~sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customer(customer_id),
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL CHECK (total_amount >= 0)
);

CREATE TABLE order_line (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(18, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

Tables use primary keys, foreign keys, and `CHECK` constraints to express part of the invariants.

### 5.1. Advantages

- Clear schema and column types.
- Strong constraint and transaction support.
- `JOIN` enables flexible relational querying.
- SQL is a declarative language for describing result sets.
- Mature migration, backup, and observability tooling.
- Well suited for business data with important relationships and invariants.

### 5.2. Limitations and costs

- Requires deliberate schema and migration design.
- Multi-table `JOIN`s can be costly if queries are not properly indexed.
- Major structural changes may require data migrations.
- Scale-out and sharding can be complex depending on the database.
- Denormalization may be needed for certain read patterns.

The relational model does not mean all data must be strictly normalized or every query must join many tables. Choose the normalization level that matches invariants and workload.

### 5.3. When is it appropriate?

- Transactional systems such as orders, finance, and inventory.
- Relationships and data constraints are critical.
- Many queries require filtering, joining, and aggregation.
- ACID transactions within a single database are needed.
- Ad hoc reporting or flexible queries are required.

## 6. The document model

A document database stores data as documents, typically structured as JSON/BSON or similar.

Example of an order:

~~~json
{
  "orderId": "ORD-1042",
  "customerId": "CUS-19",
  "createdAt": "2026-10-02T09:30:00Z",
  "status": "PENDING",
  "lines": [
    {
      "productId": "P-7",
      "productName": "Keyboard",
      "quantity": 2,
      "unitPrice": 45.00
    },
    {
      "productId": "P-9",
      "productName": "Mouse",
      "quantity": 1,
      "unitPrice": 18.00
    }
  ],
  "currency": "USD"
}
~~~

Order lines are embedded in the document because they are usually read together with the order and belong to the order's lifecycle.

### 6.1. Advantages

- Natural representation of nested structures.
- Reading an aggregate can take a single query.
- Can allow different documents to have certain optional fields.
- Fits data whose structure varies by record type.
- Can scale by choosing an appropriate partition/shard key.

### 6.2. Limitations and costs

- Embedded data may be duplicated.
- Updating shared data across many documents can be hard to keep consistent.
- Complex relational queries may require multiple steps or denormalization.
- Large documents can increase read/write overhead.
- A flexible schema does not mean data needs no validation.

### 6.3. Embed or reference?

Embed when:

- Child data belongs to the parent document's lifecycle.
- They are frequently read together.
- Child size and count have reasonable bounds.
- Updating together is the common case.

Reference when:

- Child data is used independently in many places.
- The relationship has high cardinality or grows unboundedly.
- Shared data needs to be updated in a single place.
- Queries need independent access to child objects.

For example, an order storing `productName` and `unitPrice` at the time of purchase is an intentional business snapshot. Historical orders should not automatically change price when the catalog updates. This is meaningful duplication, different from accidental duplication.

## 7. The key-value model

A key-value store represents data as pairs of keys and values. Keys are usually identifiers for direct access.

~~~text
"session:8f2a" -> serialized session data
"rate-limit:user:42" -> counter and expiry
"feature:checkout" -> enabled
~~~

### 7.1. Advantages

- Simple and fast lookup by key.
- Easy-to-understand operational model for caches, sessions, and counters.
- Can support TTL.
- Fits data with clear key-based access patterns.
- Some systems support atomic operations on keys.

### 7.2. Limitations

- Querying by multiple attributes can be limited.
- Relationships between keys are typically managed by the application.
- Hard to express ad hoc queries without secondary indexes or additional structures.
- Cross-key invariants can be difficult to protect.
- The value schema still needs management even if the store does not enforce a strict schema.

### 7.3. When is it appropriate?

- Caching query results.
- Sessions.
- Rate limiting.
- Tokens or short-lived state.
- Lookup by identifier.
- Ephemeral data with TTL.

Do not use a key-value store as the source of truth for complex relational data if the application ends up reimplementing transactions, constraints, and queries that a relational database already provides.

## 8. The graph model

A graph database represents data using nodes and edges. Nodes represent entities, and edges represent directed or undirected relationships; both can carry properties.

Example social network:

~~~text
(Alice) -[FOLLOWS]-> (Bob)
   |
   +----[LIKES]----> (Post 17)

(Bob) -[WORKS_AT]-> (Company X)
~~~

### 8.1. Advantages

- Relationships are first-class citizens of the model.
- Multi-hop edge traversals are natural.
- Suited for path finding, recommendations, and network analysis.
- Can represent relationships with properties and multiple edge types.

### 8.2. Limitations

- Tabular aggregation queries may not be its strong suit.
- Requires designing appropriate indexes and traversal directions.
- Distributed graph partitioning costs can be complex.
- Not all graph databases provide the same transaction semantics or query language.

### 8.3. When is it appropriate?

- Social networks and follow relationships.
- Fraud detection across account/transaction networks.
- Knowledge graphs.
- Software dependency management.
- Path, neighborhood, and multi-hop relationship queries.

If the application mainly looks up a profile by ID and updates a few attributes, a graph model may not provide commensurate benefits.

## 9. Wide-column and partition-distributed data models

Wide-column stores organize data by partition key and columns or column families, typically optimized for distributed access with well-defined workloads.

Conceptual example:

~~~text
Partition key: device_id = sensor-42

Rows ordered by event_time:
  10:00:01 -> temperature = 23.1
  10:00:02 -> temperature = 23.2
  10:00:03 -> temperature = 23.4
~~~

### 9.1. Advantages

- Can support high write throughput.
- Distributes data by partition key.
- Optimized for pre-designed queries.
- Can scale horizontally according to the system's architecture.

### 9.2. Limitations

- Tables must be designed around specific queries.
- Arbitrary queries may be restricted.
- Skewed partition keys can create hot partitions.
- Cross-partition relationships and transactions may have limitations.
- Denormalization is often used to serve multiple access patterns.

This model fits when the workload is large and stable, and the engineering team clearly understands how partitioning, replication, and consistency work.

## 10. Time-series and chronological event data

A time-series database or time-series model focuses on timestamped data that is typically ingested continuously.

Examples:

- Sensor temperature.
- CPU utilization.
- Market prices over time.
- Requests per minute.
- Device state.

A record typically contains:

- Timestamp.
- Measurement or metric.
- Tags/labels for grouping.
- Numeric or structured fields.

### 10.1. Common access patterns

- Retrieve data within a time range.
- Aggregate by minute, hour, or day.
- Compute average, min/max, or percentiles.
- Downsample older data.
- Detect anomalies over time series.

### 10.2. Storage strategies

Time-series systems typically support retention policies, compression, time-based partitioning, and aggregation. Older granular data can be downsampled or deleted according to policy.

Distinguish time-series metrics from event logs. Metrics are usually periodic measurements or aggregates; event logs record business-meaningful events. They can have different schemas and retention policies.

## 11. Columnar and analytical models

Columnar storage stores data by column rather than by row, making it well suited for analytical queries that read a subset of columns across a large volume of records.

For example, a revenue query only needs:

- `created_at`.
- `region`.
- `total_amount`.

A columnar engine can read the relevant columns without loading every field of each record.

### 11.1. When is it appropriate?

- Data warehouses.
- BI and reporting.
- Large data scans.
- Aggregations and `GROUP BY` queries.
- Read-heavy workloads with batch or stream ingestion.

### 11.2. Not a replacement for transactional models

Columnar analytics engines are typically optimized for analytical queries and are not necessarily suitable as the primary transactional database for small, frequent updates requiring cross-row constraints.

A common architecture uses an operational database as the source of truth and moves data through a pipeline into an analytical store. In that setup, latency, lineage, and schemas across both places must be managed.

## 12. Comparison table of models

| Model | Primary structure | Query strengths | Considerations |
|---|---|---|---|
| Relational | Tables, rows, columns, keys | JOIN, filter, aggregate, transactions | Schema and migrations must be managed |
| Document | Nested documents | Read/write aggregates by key | Duplication, document growth, cross-document relations |
| Key-value | Keys and values | Lookup by key | Multi-key queries and invariants are limited |
| Graph | Nodes and edges | Multi-hop relationship traversal | Partitioning and analytical queries can be hard |
| Wide-column | Partitions and column families | Queries by partition/access pattern | Query-first design, avoid hot partitions |
| Time-series | Timestamp, measurement, tags | Range queries and time aggregation | Retention, cardinality, downsampling |
| Columnar analytics | Column-oriented data | Scan, group, aggregate | Not optimal for all OLTP updates |

This table is a guide, not a rigid classification. Many modern databases support multiple data types and query capabilities. Evaluate the specific features, consistency model, transaction boundaries, and operational costs of the chosen product.

## 13. Data types and schemas help protect domain meaning

Choosing a storage model is only part of the work. Fields need data types that accurately reflect their meaning.

For example, do not represent everything as strings:

~~~java
class Order {
    String id;
    String status;
    String total;
    String createdAt;
}
~~~

This forces application code to parse and validate in many places. Malformed values can propagate deep into the system.

Clearer types can be used:

~~~java
record OrderId(UUID value) {}

enum OrderStatus {
    DRAFT,
    PENDING,
    CONFIRMED,
    CANCELLED
}

record OrderTotal(BigDecimal amount, Currency currency) {}

record Order(
    OrderId id,
    OrderStatus status,
    OrderTotal total,
    Instant createdAt
) {}
~~~

Data types express the valid value domain better and help the compiler catch certain errors before runtime.

### 13.1. Primitive obsession

Primitive obsession occurs when distinct domain concepts are all represented using the same primitive type.

For example:

~~~java
void transfer(String fromAccount, String toAccount, long amount);
~~~

All parameters are `String` or `long`, so arguments can be passed in the wrong position or unit.

Using dedicated types helps express the contract:

~~~java
record AccountId(String value) {}
record Money(long minorUnits, Currency currency) {}

void transfer(AccountId from, AccountId to, Money amount);
~~~

`Money` needs a clear unit convention, such as minor units per currency, or `BigDecimal` with controlled scale and rounding policy. Do not use `float`/`double` for monetary amounts requiring decimal precision.

### 13.2. Nullability and optionality

Distinguish between:

- Required field.
- Field that may be absent.
- Field that may be present with a `null` value.
- Field that is unknown because it has not been loaded.
- Field that has been deleted.

These states are not always synonymous. In JSON APIs, `absent` and `null` can have different semantics. In SQL, `NULL` follows three-valued logic and is not equivalent to an empty string.

Schemas should explicitly define the semantics of each field instead of leaving consumers to guess.

### 13.3. Units and value domains

Numeric types alone are insufficient to express all rules:

- `10` could be seconds, minutes, or bytes.
- `100` could be a percentage or basis points.
- `1.5` could be kilograms or meters.
- A timestamp could be a UTC instant or a local date-time.

Use field names, domain types, and validation to express units, valid ranges, and timezone semantics.

## 14. Schema-on-write and schema-on-read

Two common approaches to enforcing schemas.

### 14.1. Schema-on-write

Data is validated against the schema when written into the system.

~~~text
Incoming data
     |
     v
Validate against schema
     |
  +--+--+
  |     |
Valid  Invalid
  |     |
  v     v
Store  Reject / report error
~~~

Advantages:

- Stored data has controlled structure.
- Errors are detected close to the write point.
- Consumers can easily predict types and fields.
- Constraints can protect integrity.

Costs:

- Schema changes require migrations or a compatibility plan.
- Semi-structured data needs extension rules.
- Multiple producers must coordinate versions.

Relational databases typically enforce strong schema-on-write via column types and constraints, though they can also store JSON or semi-structured data.

### 14.2. Schema-on-read

Data is stored with fewer structural constraints and is interpreted or validated when read.

~~~text
Stored raw data
      |
      v
Consumer selects schema / parser
      |
      v
Validate and interpret
      |
      v
Application result
~~~

Advantages:

- Flexible when ingesting diverse data.
- Raw data can be preserved for re-analysis.
- Producers do not need tight schema synchronization at every moment.

Costs:

- Errors may surface late when consumers read.
- Different consumers may interpret data differently.
- Dirty data accumulates over time.
- Queries and analytics may need repeated normalization processing.

Data lakes often have raw and curated zones with different schema levels. Schema-on-read does not mean skipping validation; it shifts the timing and responsibility of validation to consumers or processing pipelines.

### 14.3. Combining both approaches

Many systems use a hybrid model:

- Ingest raw data with minimal checks.
- Store raw records to preserve original evidence.
- Normalize and validate inside a pipeline.
- Promote validated data to a curated zone or operational model.
- Consumers only read published contracts.

This enables flexible ingestion while still providing a reliable data layer for business operations.

## 15. Normalization and denormalization

### 15.1. Normalization

Normalization organizes data to reduce duplication and avoid anomalies during insert, update, or delete.

For example, if a customer's name is stored in every order line, renaming the customer may require updating many rows. If only a subset is updated, the data becomes inconsistent.

Separating `customer` and `orders` keeps customer data managed in one place, linked via a foreign key.

Benefits:

- Reduces unnecessary duplication.
- Protects consistency.
- Prevents update anomalies.
- Simplifies managing relationships and constraints.

Costs:

- Queries may require `JOIN`s.
- Some read patterns require multiple accesses.
- Requires appropriate index and transaction design.

### 15.2. Denormalization

Denormalization intentionally duplicates or transforms data to serve specific queries.

For example, `Order` stores a snapshot of `productName` and `unitPrice` at order placement time. A read model can store `customerDisplayName` alongside order data for fast list rendering.

Benefits:

- Reduces joins or fan-out.
- Optimizes frequent queries.
- Fits read models or document aggregates.
- Can reduce read latency.

Costs:

- Multiple copies must stay synchronized.
- Updates may require emitting events or running pipelines.
- Stale data can occur.
- Requires defining the source of truth and a repair policy.

Intentional denormalization differs from uncontrolled duplication. Every copy needs a clear rationale, owner, and update mechanism.

### 15.3. CQRS and read models

Command Query Responsibility Segregation (CQRS) separates the model that handles write commands from the model that serves read queries.

~~~text
Command
   |
   v
Write model
   |
   v
Database transaction
   |
   v
Domain event / outbox
   |
   v
Projection
   |
   v
Read model
   |
   v
Query
~~~

The write model protects invariants and business rules. The read model is organized around queries and may be denormalized.

CQRS does not require using two databases. You can use two schemas or two projections within the same system. On the flip side, read models may lag behind writes and need handling for replays, duplicate events, and projection rebuilds.

Apply CQRS only when access patterns or complexity justify the operational cost.

## 16. Schema evolution and compatibility

Schemas outlive a single application version. Producers and consumers may be deployed at different times, so schema changes require a compatibility strategy.

### 16.1. Common compatibility characteristics of changes

Depending on the contract and consumers:

- Adding an optional field with an appropriate default is usually easier to make compatible.
- Adding an enum value can break consumers using exhaustive switches.
- Renaming a field is usually a breaking change without a transition phase.
- Deleting a field can break old consumers.
- Narrowing a value domain can invalidate legacy data.
- Changing a numeric type to a string or vice versa usually breaks compatibility.

There is no universal compatibility rule for every format. Determine whether old consumers ignore unknown fields, whether all fields are required, and how enums are handled.

### 16.2. Expand-and-contract migration

A safe way to roll out changes is to split them into phases:

~~~text
Phase 1: Expand
  Add new column / field
  Keep old representation

Phase 2: Dual compatibility
  Application can read old and new
  Write new representation (possibly both)

Phase 3: Backfill
  Migrate historical data

Phase 4: Switch
  Consumers read new representation

Phase 5: Contract
  Remove old field after all consumers move
~~~

This avoids requiring all application instances and consumers to switch at the exact same moment.

### 16.3. Versioning APIs and message schemas

For APIs or event messages, define a versioning strategy:

- Additive changes if consumers can ignore new fields.
- Version endpoints or media types for major changes.
- Schema registries and compatibility policies for event streams.
- Consumer-driven contract tests to ensure producers do not break consumers.
- Recording a schema version or event type version when needed.

Do not bump a version just to hide a minor change, nor assume every small change is compatible.

### 16.4. Data migrations and application migrations

Schema migrations must be coordinated with application releases:

- Does the migration run before or after deploy?
- Can the migration be rolled back?
- Can the old application read new data?
- Can backfill run in batches?
- Will indexes or constraints cause long locks?
- Must code compatible with both schemas be deployed during the transition?

A successful SQL migration alone does not guarantee the running application is compatible with the new schema.

## 17. Schema contracts between producer and consumer

In distributed systems, producers and consumers may use different languages, runtimes, or release cadences.

For example, a producer sends an event:

~~~json
{
  "eventType": "OrderPlaced",
  "eventVersion": 2,
  "eventId": "evt-901",
  "orderId": "ord-1042",
  "total": {
    "amount": "108.00",
    "currency": "USD"
  }
}
~~~

Consumers need to know:

- Which fields are required?
- Can unrecognized fields be ignored?
- Can events be delivered more than once?
- Is event ordering guaranteed?
- Are decimals represented as strings or numbers?
- Do timestamps use UTC or a specific timezone?
- Do versions 1 and 2 share the same semantics?

### 17.1. Contract tests

Contract tests can verify:

- Producers emit valid schemas.
- Consumers accept valid messages.
- Consumers handle optional or new fields.
- Invalid types are rejected or routed to a dead-letter path.
- Older versions remain supported during transition periods.

Contract tests do not replace integration tests, but they help catch incompatibilities before two services are deployed independently.

### 17.2. Schema registry

A schema registry can manage schema versions for Avro, Protobuf, JSON Schema, or other formats. The registry can enforce compatibility rules such as backward, forward, or full compatibility.

Understand how each registry defines them:

- Backward compatibility typically asks whether a new consumer can read old data.
- Forward compatibility typically asks whether an old consumer can read new data.
- Full compatibility requires both directions within the registry's rules.

Exact terminology and check details depend on the tool. Do not assume a registry checks every business invariant.

## 18. Data types can express valid choices

A good schema or type system reduces invalid states.

For example, modeling payment with multiple booleans:

~~~java
class Payment {
    boolean pending;
    boolean approved;
    boolean rejected;
    boolean refunded;
}
~~~

This can produce nonsensical combinations such as `approved` and `rejected` both being `true`.

Using an enum or algebraic data type makes state clearer:

~~~java
enum PaymentStatus {
    PENDING,
    APPROVED,
    REJECTED,
    REFUNDED
}
~~~

If each state carries different data, a sealed interface can be used:

~~~java
sealed interface PaymentState
    permits Pending, Approved, Rejected, Refunded {}

record Pending(Instant createdAt) implements PaymentState {}
record Approved(String authorizationId) implements PaymentState {}
record Rejected(String reason) implements PaymentState {}
record Refunded(String refundId, Money amount) implements PaymentState {}
~~~

These types make clear which data must exist in each state. They do not replace boundary validation because data deserialized from JSON, databases, or messages can still be invalid.

### 18.1. Sum types and product types

- Product types combine multiple components: e.g., `Address` consists of `street`, `city`, and `postalCode`.
- Sum types represent one of several variants: e.g., `PaymentState` is `Pending` or `Approved` or `Rejected`.

Different languages express these two ideas with records, structs, tuples, unions, sealed classes, or tagged unions.

Choosing types based on the real value domain helps compilers and validators eliminate many invalid combinations.

## 19. Defining constraints in the right place

An invariant can be protected at multiple layers, with each layer having a different scope.

For example, order line quantity must be greater than 0:

- Type/domain constructors validate inputs inside the application.
- API schemas validate requests before invoking business logic.
- Database `CHECK` constraints protect data regardless of the writer.
- Consumer validation checks messages arriving from other services.

Place protections where invariants can be guaranteed before every critical write path.

Do not rely solely on frontend validation because requests can come from other clients or be modified. Also do not push every rule into the database if the application needs clear domain error messages and behavior control before writing.

### 19.1. Database constraints

For example:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
~~~

`CHECK` protects against negative `quantity` for write operations executed by the database. However, an invariant spanning sums across multiple rows may not be protected by a simple `CHECK`; it requires appropriate transactions, triggers, unique constraints, or concurrency control.

### 19.2. Boundary validation

External data should be parsed and validated before entering the domain model:

~~~text
External payload
      |
      v
Parse syntax
      |
      v
Validate schema and types
      |
      v
Validate domain invariants
      |
      v
Create domain object
      |
      v
Execute business operation
~~~

Distinguishing syntax errors, schema errors, and business errors helps return accurate messages and prevents invalid data from propagating deep into the system.

## 20. Polyglot persistence and the cost of multiple models

A system may use multiple storage models:

- Relational database for core transactions.
- Key-value store for caches/sessions.
- Search index for text search.
- Graph database for multi-hop relationships.
- Columnar warehouse for analytics.

This is polyglot persistence. It lets each workload use an appropriate model, but increases costs:

- Multiple systems to operate and back up.
- Data must be synchronized.
- Eventual consistency must be handled.
- Multiple schemas and migrations exist.
- Debugging a business flow across stores is harder.
- A source of truth must be defined for each data type.

Add another database only when there is a concrete, measurable benefit. A relational database with appropriate indexes, materialized views, or partitioning may serve better than a premature multi-store architecture.

### 20.1. Source of truth and derived data

For each piece of data, determine:

- Which store is the source of truth?
- Which copies are read-only?
- Is synchronization synchronous or asynchronous?
- When copies drift, how are they detected and rebuilt?
- Can consumers tolerate stale data?

Search indexes and analytics warehouses are typically derived data. They can be rebuilt from the source or event log if pipelines and retention are properly designed.

## 21. Security and privacy in data modeling

Schemas do not only describe structure; they also affect how sensitive data is collected, stored, and accessed.

When designing, determine:

- Which fields are PII or sensitive data?
- Is storing that field truly necessary?
- Who is allowed to read or update it?
- Does it need encryption at rest and in transit?
- What is the retention period?
- How do deletion requests affect replicas, caches, search indexes, and backups?
- Could logs or events inadvertently contain sensitive data?

Do not include secrets, plaintext passwords, or sensitive payment details in event schemas if consumers do not need them. Schemas should reflect the principle of data minimization.

## 22. Testing data models and schemas

Testing does not only confirm the application can serialize or persist an object. It must verify that the schema protects the contract and workload.

### 22.1. Domain model tests

Verify:

- Entity identity is stable.
- Value objects cannot be constructed with out-of-domain values.
- Aggregates maintain invariants.
- State transitions are valid.
- Equality and ordering follow domain semantics.

### 22.2. Schema validation tests

Create payloads that are:

- Minimally valid.
- Missing required fields.
- Wrong types.
- `null` in non-nullable fields.
- Unrecognized enum values.
- Out-of-range values.
- New or unknown fields.
- Old schema versions.

Verify parsing results, validation outcomes, and error messages.

### 22.3. Migration tests

Run migrations on:

- Empty databases.
- Snapshots resembling real data.
- Data containing `null` values or edge cases.
- Old schema versions.
- Large enough volumes to catch slow migrations or prolonged locks.

Verify both upgrades and rollback capability if policy supports rollbacks.

### 22.4. Query workload tests

Use realistic queries and production-like data distributions:

- Check index usage.
- Measure latency and rows scanned.
- Inspect query plans.
- Check for hot keys or hot partitions.
- Measure join costs, aggregations, and document sizes.
- Check transaction contention.

Do not pick a model solely from generic microbenchmarks. Your application's workload and data distribution are the real basis for evaluation.

### 22.5. Compatibility tests

Test producers and consumers across different versions:

- New producer with old consumer.
- Old producer with new consumer.
- Event replay from historical data.
- Added optional fields.
- Enums or tagged unions with new variants.
- Consumers ignoring or handling unknown fields according to contract.

## 23. Process for choosing a data model

When starting a new business domain, follow these steps:

1. **Describe domain concepts**: entities, value objects, relations, events, and invariants.
2. **Define consistency boundaries**: which operations must commit together?
3. **List access patterns**: which queries are frequent, and which are latency-critical?
4. **List write patterns**: updates, appends, batches, or streams?
5. **Evaluate relationships**: do you need `JOIN`s, nested aggregates, traversals, or key lookups?
6. **Choose candidate models**: relational, document, key-value, graph, wide-column, time-series, or analytical.
7. **Define types and schemas**: types, nullability, constraints, versions, and serialization formats.
8. **Decide on normalization**: define the source of truth and intentional duplication.
9. **Design schema evolution**: expand-and-contract, compatibility, and migrations.
10. **Define boundary validation**: parsing, schema validation, and domain invariants.
11. **Evaluate consistency**: transactions, replicas, caches, and read models.
12. **Test the workload**: query plans, concurrency, migrations, and compatibility.
13. **Evaluate operations**: backup, restore, observability, retention, and access control.
14. **Add another store only with justification**: measure benefits and account for synchronization costs.

## Conclusion

Choosing the right data model starts from domain meaning, invariants, and access patterns. The relational model excels at relationships, constraints, and transactions; the document model fits nested aggregates; key-value optimizes key lookups; graphs highlight multi-hop relationships; wide-column and time-series serve distributed or chronological workloads; columnar fits large-scale analytics.

Schemas and type systems turn models into checkable contracts. They specify structure, types, nullability, value domains, and relationships between components. Normalization reduces unnecessary duplication; intentional denormalization optimizes read models but requires a source of truth and synchronization mechanism. Schema evolution must account for producers, consumers, and existing historical data.

No single model is best in all cases. Choose based on real queries, write patterns, invariants, consistency needs, and operational costs; then test schemas, migrations, and workloads. A sound data model accurately describes the problem domain, protects valid states, and allows the system to evolve without breaking consumers' ability to understand data.
