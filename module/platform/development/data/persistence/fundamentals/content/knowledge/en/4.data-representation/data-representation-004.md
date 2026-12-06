# Distinguishing Object Serialization from Storage Schema Design

## 1. Two Different Jobs in the Same Data Flow

Suppose a Java application receives a request to create an order. In memory, the order is an object holding an order ID, creation date, status, and a list of order lines. When sending an HTTP response, the application can **serialize** the object into JSON. When storing the order long-term, the application must decide the **storage data structure**: which tables, which columns, which data types, what relationships and constraints, which keys to query by, and which transaction performs updates.

These two activities can look similar because both transform data:

- **Serialization** converts a value or object graph into a transmittable or writable representation, such as JSON, Protocol Buffers, CBOR, or a binary format.
- **Storage schema design** defines how data is organized, identified, validated, linked, queried, updated, and durably maintained in a storage system.

**Valid JSON is not yet an adequate persistence schema.** It may lack unique keys, referential constraints, efficient querying paths, concurrent update rules, and data evolution policies. Conversely, a well-designed database schema does not automatically dictate the JSON shape returned by an API.

For example, Java might hold this data:

```java
record OrderLine(
    int lineNo,
    String sku,
    int quantity,
    java.math.BigDecimal unitPrice
) {}

record Order(
    java.util.UUID id,
    String status,
    String currency,
    java.time.Instant createdAt,
    java.util.List<OrderLine> lines
) {}
```

The JSON for exchange might look like:

```json
{
  "id": "9d5c9672-196f-4ac2-96fb-3b2c5e6281f2",
  "status": "NEW",
  "currency": "USD",
  "createdAt": "2026-04-10T09:30:00Z",
  "lines": [
    {
      "lineNo": 1,
      "sku": "BOOK-01",
      "quantity": 2,
      "unitPrice": 19.90
    },
    {
      "lineNo": 2,
      "sku": "PEN-01",
      "quantity": 3,
      "unitPrice": 2.50
    }
  ]
}
```

In a relational database, the design might use an `orders` table and an `order_lines` table. Each table serves its own storage, keys, and queries. **There is no requirement that the number of Java classes, JSON objects, and database tables be equal.**

This topic belongs to the **Data Representation** part of persistence fundamentals: choosing storage models based on business rules, queries, indexes, transactions, scalability, and data lifespan. Serialization is a tool within that system; it does not replace data design.

## 2. Definitions and Responsibility Boundaries

| Aspect | Object Serialization | Storage Schema Design |
|---|---|---|
| Core question | How do we represent a value as bytes/text and read it back? | How is data stored, linked, validated, and retrieved over time? |
| Typical inputs | Java objects, DTOs, messages, data structures | Business requirements, invariants, query patterns, lifecycle, data volume |
| Outputs | JSON, XML, CBOR, Protobuf, bytes, snapshots | Tables/columns/types, document collections, keys, indexes, constraints, migrations |
| Primary mechanisms | Encoder/decoder, field mapping, transport format schema | DDL, primary/foreign keys, constraints, indexes, transactions, policies |
| Time horizon | A single encode/decode pass or one message version | Multiple application versions and the lifetime of persisted data |
| Duplicate handling | Can encode two objects with identical values | Can enforce `PRIMARY KEY`, `UNIQUE`, or appropriate identity mechanisms |
| Concurrency handling | A serializer itself does not coordinate writers | DB and application choose locking, versions, isolation, atomic updates |
| Querying | Often requires decoding or specialized tools to filter fields | Has query structures and indexes tailored to access needs |
| Durability | Producing bytes does not guarantee bytes are durably saved | Must define commits, logs, backups, recovery, and failure scope |
| Security | Controls exposed fields, type/input limits | Access control, encryption, data filtering, retention, and auditing |

We must also distinguish between a **transport data schema** and a **storage schema**. A JSON Schema or Protobuf contract can specify field names, types, required fields, and compatibility rules across messages. That is a **message schema**, not automatically a relational schema or persistence rule set.

Three layers can coexist:

1. **Domain model / Java object:** represents business meaning, behavior, and object state.
2. **Transport contract / serialized message:** represents data exchanged over APIs, files, queues, or events.
3. **Storage model / persisted schema:** represents data in the storage system to preserve invariants, support queries, and evolve long-term.

Separating these three layers lets you evolve an API without forcing changes across the entire database, or optimize the database without breaking client contracts.

## 3. What Does Serialization Actually Do?

The typical flow consists of:

```mermaid
flowchart LR
    A["Java object / DTO"]
    B["Serializer / Encoder"]
    C["JSON / byte representation"]
    D["Transport or file / storage"]
    E["Deserializer / Decoder"]
    F["New Java object"]
    A --> B --> C --> D --> E --> F
```

A serializer must know how to convert fields, collections, identifiers, numbers, dates/times, nulls, and possibly polymorphic types. A deserializer does the reverse: reconstructing **an in-memory value** from an external representation.

### 3.1. Round-Trip Does Not Mean the Same Object

```java
Order original = buildOrder();
String json = mapper.writeValueAsString(original);
Order restored = mapper.readValue(json, Order.class);
```

Even when `original` and `restored` hold equivalent values, they are **two distinct objects** in the JVM. Memory references, database connections, locks, threads, caches, and open resources generally cannot or should not be serialized.

Round-trip values are also not guaranteed to be strictly equal if the serializer drops fields, rounds numbers, alters types, changes timezones, or encounters unsupported structures. To claim equivalence, define which properties matter and test against the actual format and library version.

### 3.2. An Object Graph Is Not Necessarily a JSON Tree

Java can have bidirectional relationships:

```text
Order -> List<OrderLine>
OrderLine -> Order
```

If a serializer follows every reference, it can trigger infinite loops or huge payloads. Choices such as emitting only relationship IDs, breaking one direction, using dedicated DTOs, or configuring reference handling solve representation issues. Those choices **do not by themselves dictate** which tables are used in the database or how foreign keys are structured.

Two separate Java objects can share the same business ID. Conversely, multiple reference paths can point to the same Java instance. Distinguish:

- **Object identity:** is it the same instance in memory (`a == b`)?
- **Value equality:** are they equal by `equals()` logic or another definition?
- **Persistent identity:** do they reference the same record or aggregate in stored data?

A standard serializer does not enforce database primary key rules.

### 3.3. Decisions Embedded in the Format

JSON is a popular interchange format, yet it has limitations that must be managed:

- JSON numbers do not force parsers to keep `BigDecimal`; a client using floating-point can lose precision.
- JSON has no dedicated standard types for `UUID`, `Instant`, money, or enums; the contract must establish representation conventions.
- An **absent** field and a field with `null` may carry different meanings during partial updates.
- JSON objects carry no general semantic guarantee on field order; never rely on JSON key order for business logic.
- Some serializers skip default values or `null` fields, changing meaning on read unless explicitly contracted.

Other formats like Protobuf, Avro, or CBOR differ in type systems, schemas, and compactness. Pick a format matching exchange and compatibility needs; **never assume switching formats solves storage design**.

## 4. Why Does a Database Need Its Own Schema Design?

A storage schema must answer many questions that JSON does not:

1. **Keys and identity:** how do we ensure two operations do not create the same order?
2. **Data types:** does money use `DECIMAL/NUMERIC` or integer minor units? What type represents timestamps?
3. **Relationships:** which order does each line belong to? Should deleting an order delete its lines?
4. **Constraints:** quantity must be positive, status must belong to a valid set, SKU cannot be blank.
5. **Queries:** how do we find orders by customer, date, and status using proper indexes?
6. **Transactions:** must creating an order and all its lines commit together?
7. **Concurrency:** if two users edit the same order, how do we prevent lost updates?
8. **Evolution:** when changing statuses, splitting tables, or adding fields, how do we read old data?
9. **Security and retention:** who may read sensitive data, and how long is it retained or deleted?
10. **Durability:** under what targets is data committed, backed up, and restored?

Storing raw JSON in a single `TEXT` column satisfies **storing a payload**, but does not automatically answer all of the questions above.

### 4.1. Example Relational Schema for Orders

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'CONFIRMED', 'CANCELLED')),
    currency CHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

CREATE TABLE order_lines (
    order_id UUID NOT NULL REFERENCES orders(id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    sku TEXT NOT NULL CHECK (length(btrim(sku)) > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(19, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE INDEX ix_orders_customer_created
    ON orders (customer_id, created_at DESC);
```

This example uses PostgreSQL and assumes all prices in one order share the same `currency`; a two-decimal limit only suits currencies and rounding rules where that applies. Real multi-currency systems must design per-currency scales, rounding, and verified reconciliation.

Notable design decisions:

- `orders.id` is the persistent identity; `order_lines` uses a composite key `(order_id, line_no)`.
- `FOREIGN KEY` requires lines to reference an existing order according to transactional rules.
- `CHECK` prevents storing zero or negative quantities.
- `NUMERIC(19, 2)` provides exact decimals at the chosen scale; `float`/`double` are typically unsuitable for monetary math.
- `version` supports optimistic locking when users edit an order concurrently.
- The index `(customer_id, created_at DESC)` targets querying a customer's orders chronologically; verify with query plans and realistic workload metrics.
- `ON DELETE CASCADE` is omitted because order deletion must follow business rules and retention policies, not be inferred from object composition.

Totals can be computed at query time:

```sql
SELECT o.id,
       o.currency,
       SUM(l.quantity * l.unit_price) AS total_amount
FROM orders AS o
JOIN order_lines AS l ON l.order_id = o.id
WHERE o.id = :order_id
GROUP BY o.id, o.currency;
```

Total amount is a **derived** value; if `total_amount` is also stored in `orders` for optimization, there must be a mechanism keeping it consistent with `order_lines` on every insert, update, or delete. Not every field in Java requires a corresponding column.

### 4.2. What a Schema Does That a Serializer Cannot

The same JSON can be submitted twice. A serializer will encode it twice without issue. A database with a `PRIMARY KEY` and transaction rules prevents inserting two `orders` rows with the same `id`.

If a client sends a line with `quantity = -5`, the JSON may still be syntactically valid. Bean Validation in Java and `CHECK(quantity > 0)` in the database enforce rules at different layers. API validation improves error feedback; write-boundary constraints protect data even from other ingestion paths.

A SQL schema also supports selective querying:

```sql
SELECT o.id, o.created_at
FROM orders AS o
WHERE o.customer_id = :customer_id
ORDER BY o.created_at DESC
LIMIT 20;
```

Needing only the key and a couple of columns, the database avoids reading and decoding all order lines into full `Order` objects. A store holding only compressed JSON blobs may have to read far more data without suitable indexing or content-querying features.

## 5. Java Example: DTOs and JSON Are the Interchange Contract

For APIs, use DTOs tailored to what clients need instead of serializing JPA entities directly:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record OrderLineView(
    int lineNo,
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}

record OrderView(
    UUID id,
    String status,
    String currency,
    Instant createdAt,
    List<OrderLineView> lines
) {}
```

Example using Jackson 2 with the Java time module:

```java
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

JsonMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .build();

String json = mapper.writeValueAsString(orderView);
OrderView copy = mapper.readValue(json, OrderView.class);
```

This snippet assumes `orderView` is declared with a valid value and uses a Jackson version supporting Java records. The actual library and configuration determine date/time formatting, numbers, nulls, and unknown-field handling. Therefore, maintain a **JSON contract and compatibility tests** rather than relying blindly on default serializer settings.

### 5.1. Why Not Return JPA Entities Directly?

Entities often contain persistence-only details:

- Bidirectional relationships can trigger circular reference errors during serialization.
- `LAZY` associations may be accessed outside a transaction or cause unwanted extra queries.
- Internal fields like version, foreign keys, approval flags, or sensitive data can leak.
- Changing schemas or ORM mappings can accidentally break the public API.
- Deserializing JSON straight into an entity lets clients bind fields the server must control (such as `status`, `ownerId`, `role`).

Separating input DTOs, domain models, and persistence entities keeps each layer's rules clear. DTOs accept only mutable input fields; services enforce permissions, invariants, and issue appropriate writes.

### 5.2. Do Not Equate "Decodable" with "Business-Valid"

```json
{
  "sku": "BOOK-01",
  "quantity": -10,
  "unitPrice": -0.01
}
```

The JSON above is syntactically valid and deserializes cleanly into an object. Yet negative quantities and prices violate purchasing rules. After decoding, the application must run business validation alongside database constraints.

Similarly, JSON carrying a syntactically valid UUID `customerId` does not prove the caller is authorized to read or create orders for that customer.

## 6. From Java Objects Down to Tables: Mapping and Transactions

An `Order` object holds a list of lines. Under the schema above, persisting a new order requires:

1. Validating the input and permission to create an order.
2. Inserting one row into `orders`.
3. Inserting rows into `order_lines` with the same `order_id`.
4. Committing **a single transaction** so no order exists with only a subset of its lines.

All operations require a transaction boundary when the business rule is **create the entire order or nothing**.

### 6.1. JDBC Pattern for Writing an Order and Its Lines

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.*;
import java.util.List;
import java.util.UUID;

record NewOrderLine(int lineNo, String sku, int quantity,
                    BigDecimal unitPrice) {}

record CreateOrder(
    UUID id,
    UUID customerId,
    String currency,
    List<NewOrderLine> lines
) {}

public final class OrderWriter {
    private final DataSource dataSource;

    public OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void create(CreateOrder command) throws SQLException {
        if (command == null || command.id() == null
                || command.customerId() == null
                || command.currency() == null
                || !command.currency().matches("[A-Z]{3}")
                || command.lines() == null || command.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid order");
        }

        for (NewOrderLine line : command.lines()) {
            if (line == null || line.lineNo() <= 0
                    || line.sku() == null || line.sku().isBlank()
                    || line.quantity() <= 0 || line.unitPrice() == null
                    || line.unitPrice().signum() < 0
                    || line.unitPrice().scale() > 2) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                try (PreparedStatement header = c.prepareStatement("""
                    INSERT INTO orders(id, customer_id, status, currency)
                    VALUES (?, ?, 'NEW', ?)
                    """)) {
                    header.setObject(1, command.id());
                    header.setObject(2, command.customerId());
                    header.setString(3, command.currency());
                    header.executeUpdate();
                }

                try (PreparedStatement lineInsert = c.prepareStatement("""
                    INSERT INTO order_lines(
                        order_id, line_no, sku, quantity, unit_price)
                    VALUES (?, ?, ?, ?, ?)
                    """)) {
                    for (NewOrderLine line : command.lines()) {
                        lineInsert.setObject(1, command.id());
                        lineInsert.setInt(2, line.lineNo());
                        lineInsert.setString(3, line.sku());
                        lineInsert.setInt(4, line.quantity());
                        lineInsert.setBigDecimal(5, line.unitPrice());
                        lineInsert.addBatch();
                    }
                    lineInsert.executeBatch();
                }

                c.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

This snippet is a PostgreSQL JDBC example on a Java version supporting text blocks and records. It is not a complete order-creation system: it lacks inventory checks, API idempotency keys, customer authorization, payment rules, taxes, or list size bounds. Those must be designed per the business contract.

Notice the **mapping between two layers**—there is no magical "serialize object to SQL" function:

- `id` and `customerId` from the command become parent table keys.
- Each `NewOrderLine` becomes a row in the child table.
- `BigDecimal` is bound via `setBigDecimal()` into `NUMERIC`; the database still enforces its own type and constraints.
- If one line violates the composite key, data type, or constraints, the transaction rolls back both the header and all lines.
- Batching reduces SQL round-trips across multiple lines, yet still requires transactions and proper error handling.

`commit()` returning successfully is the milestone applications typically use to confirm persistence per database settings. If the connection drops right inside `commit()`, the outcome **may be indeterminate**; never retry with a new order ID and accidentally create duplicate business records.

### 6.2. Reading into Objects Is a Reverse Mapping

To reconstruct `OrderView`, a repository can:

- Query a single `orders` row by `id`.
- Query all `order_lines` with that `order_id`, ordered by `line_no`.
- Convert SQL types into `UUID`, `Instant`, `BigDecimal`, and the DTO list.
- Return the DTO to the JSON serializer.

Some queries can be combined with joins; however, guard against **N+1 queries** when an ORM or manual code fetches many orders and loads lines one by one.

The external JSON format can remain stable even as queries are optimized using joins, projections, or batching. That is the core benefit of decoupling the transport contract from the storage schema.

## 7. JPA/Hibernate Is Mapping, Not the Entire Data Design

JPA lets you describe correlations between Java entities and database tables:

```java
@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    private java.util.UUID id;

    @Column(name = "customer_id", nullable = false)
    private java.util.UUID customerId;

    @Version
    private long version;

    protected OrderEntity() {}
}
```

This snippet is condensed to illustrate annotations; real entities also need proper constructors, methods, and mappings for all other columns.

Annotations like `@Table`, `@Column`, `@OneToMany`, or `@Version` tell the ORM how to read/write, yet **do not replace schema design, migrations, constraints, and indexes**. For instance:

- A `List<OrderLine>` property must be mapped to a child table, join table, JSON column, or another representation based on requirements.
- `@Column(nullable = false)` can assist DDL generation or ORM metadata, yet the running database must still be verified to carry the actual `NOT NULL` constraint.
- `@Version` detects conflicting updates when the ORM issues updates properly; it does not prevent races from write paths bypassing the ORM.
- Automatic schema generation at startup is handy for samples or test environments, while production systems need versioned changes, impact analysis, and legacy data verification.

When using an ORM, **managed** entity state, flushed (`flush()`), and committed (`commit()`) are distinct milestones. An ORM can emit `INSERT` or `UPDATE` on flush, yet uncommitted data can still roll back. Serializing a managed object immediately after mutating a field does not prove that state has been durably saved.

## 8. When Is Storing JSON in the Database Reasonable?

Do not assume "proper schema" always means splitting every single attribute into relational columns. PostgreSQL `JSONB` and document databases can fit flexible data very well.

Example carrier metadata:

```sql
CREATE TABLE shipments (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    carrier TEXT NOT NULL,
    external_tracking_code TEXT,
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Frequently searched attributes such as `order_id`, `carrier`, and tracking code can be strongly typed and constrained columns. `attributes` holds variable auxiliary details per carrier.

If a JSON field is queried often, consider an index suited to the actual queries:

```sql
-- Illustrative expression index supporting comparisons on a JSONB key.
CREATE INDEX ix_shipments_external_region
    ON shipments ((attributes ->> 'region'));
```

This index helps only for queries able to use that expression; verify with `EXPLAIN`, index size, and real data. Before adding an index, ensure the field is sufficiently stable, selective, and that write amplification is acceptable.

### 8.1. Limitations of Storing an Entire Object as One Blob

```sql
CREATE TABLE order_payloads (
    id UUID PRIMARY KEY,
    payload JSONB NOT NULL
);
```

This schema may still be valid for use cases like snapshots or documents rarely queried internally. Yet if all of an order lives only in `payload`, questions arise:

- To filter by customer and creation date, what indexes are needed?
- How do you enforce `quantity > 0` for every order line?
- How do you maintain referential links to customers, products, and access permissions?
- If two processes edit different fields in the same document concurrently, how are conflicts resolved?
- When renaming `unitPrice`, how are legacy JSON records read and migrated?
- Do partial document updates increase write overhead, WAL size, or contention?

A document DBMS may support document-level validation, indexing, and atomic operations. The point is not that JSON is "inferior to SQL," but rather **choosing a storage model whose invariant protection and query capabilities match the workload**.

### 8.2. Selection Guidelines

| Data Characteristics | Commonly Considered Model | Reason |
|---|---|---|
| Orders, balances, invoices, rich relationships and constraints | Relational tables with keys/transactions | Suits querying, relationships, and consistency rules |
| Flexible metadata, low cross-entity coupling | `JSONB`/document | Easy field additions, preserves custom attributes |
| Emitted events read in business order | Event store or log with event contracts | Preserves change history; requires schema/version and retention |
| Large images/documents | Object storage + DB metadata | Suits large footprints and distribution; requires cross-store consistency |
| Short-lived cache or session state | Key-value store + TTL | Optimized for fast access; does not replace durable source of truth |

Never choose a model merely because a Java object "looks like a document." Start from queries, update frequency, correctness guarantees, security, backups, and scalability.

## 9. Object Schemas and Storage Schemas Change at Different Cadences

Java applications can release weekly, APIs serve older clients, and databases hold years-old records. Thus a field in an object can be added, renamed, or removed without being able to update everywhere simultaneously.

Suppose the initial version uses:

```json
{
  "orderId": "9d5c9672-196f-4ac2-96fb-3b2c5e6281f2",
  "status": "NEW"
}
```

A later version adds `requestedDeliveryDate`:

```json
{
  "orderId": "9d5c9672-196f-4ac2-96fb-3b2c5e6281f2",
  "status": "NEW",
  "requestedDeliveryDate": "2026-04-20"
}
```

This change involves **three independent decisions**:

1. **Java model:** add the field, type it as `LocalDate`, define whether it can be absent.
2. **JSON contract:** do old clients tolerate the new field? How does the new server interpret legacy payloads missing it?
3. **Storage schema:** is a new column, default, index, constraint, backfill, or JSONB entry needed?

You cannot simply add a field to a Java record and assume all persisted data is compatible.

### 9.1. Expand–Migrate–Contract for Databases

A safe rollout plan typically spans multiple phases:

**Expand — extend the schema compatibly:**

```sql
ALTER TABLE orders
ADD COLUMN requested_delivery_date DATE;
```

Initially allow `NULL` so existing rows and older application versions continue working. If querying by delivery date needs an index, schedule index creation based on query telemetry; on large tables, assess DDL impact and safe PostgreSQL indexing strategies.

**Migrate — applications and legacy data:**

- Deploy code that **tolerates the field being missing**.
- For new orders, write the delivery date when business rules require it.
- Backfill old records only if a reliable source and clear conversion rule exist; avoid fabricating delivery dates for orders lacking data.
- Monitor remaining missing rows and active application versions.
- If renaming a field, run an intentional dual-compatibility window; avoid letting two code versions disagree on the authoritative source.

**Contract — tighten constraints or drop old paths:**

Only after verifying all required rows have values and no old writers remain should you consider enforcing `NOT NULL` or dropping legacy columns. Never apply constraints solely because a new Java entity carries `@NotNull`.

### 9.2. Message Versions Differ from Database Versions

An event retained long-term in a broker might use:

```json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "eventId": "a3a57e91-44cc-4b0b-a5ec-90a5b38a9900",
  "orderId": "9d5c9672-196f-4ac2-96fb-3b2c5e6281f2",
  "createdAt": "2026-04-10T09:30:00Z",
  "currency": "USD"
}
```

`schemaVersion` above describes the **event payload** contract, which need not match SQL migration numbers or application release versions. Consumers must be able to read every version still present within broker retention, event stores, or archives.

Rules to consider:

- Adding optional fields is more compatible with readers configured to ignore unknown fields.
- Removing/renaming fields or altering semantics can break consumers; version and transition carefully.
- New required fields can make old messages fail deserialization without valid defaults.
- Persisted data does not magically convert itself when a new Java version deploys.
- Where schemas carry strict contracts, run automated compatibility checks on schemas/messages during release.

## 10. Data Types Requiring Deliberate Design

### 10.1. Money and Numbers

`BigDecimal("19.90")` represents exact decimal numbers in Java; a database can store `NUMERIC(19,2)`. JSON only has a generic number type that clients may parse as `double`, so the system needs an explicit contract for **precision, units, rounding, and bounds**.

Another option is storing money as integer minor units, though conversion scales vary by currency. Pick one approach, document it in the schema, and test across Java/JSON/database boundaries; never mix representations without explicit conversion.

### 10.2. Time

- Java `Instant`: an absolute point in time.
- PostgreSQL `TIMESTAMPTZ`: stores a point in time with timezone semantics per the DBMS; display output depends on session timezone.
- JSON ISO 8601: format and offset rules must be explicit.
- `LocalDate`: a calendar date, not a UTC instant.

Never use timezone-less strings to represent events requiring accurate global ordering. Conversely, data like "date of birth" or "local calendar delivery date" fits `DATE` better than `TIMESTAMPTZ`.

### 10.3. Null, Missing, and Default

In Java, reference fields can be `null`. In JSON, a **missing key** differs from `"key": null`. In SQL, `NULL` uses three-valued logic and interacts with `DEFAULT`, `NOT NULL`, and `UNIQUE` according to DBMS rules.

Example address PATCH:

```json
{}
```

may mean "leave address unchanged," whereas:

```json
{"addressLine2": null}
```

may mean "clear secondary address." If both deserialize into the same Java `null` field and overwrite the database, the API loses distinction. Use update DTOs capable of distinguishing *absent* from *explicit null* when business logic requires it.

### 10.4. Enums and Business Rules

Java enum `OrderStatus.NEW` can serialize as `"NEW"`. Yet the database still needs to restrict valid values and enforce state transitions, such as `NEW → CONFIRMED` or `NEW → CANCELLED`.

If an older application reads `REFUNDED` written by a newer release, deserializing into the old enum can fail. Design enum extension rules, fallback display behavior, or contract versioning rather than treating enum edits as merely editing a class.

## 11. Correctness and Security at Every Boundary

Passing through a serializer does not prove data is safe to store or publish.

### 11.1. Never Arbitrarily Deserialize Untrusted Data with Java Native Serialization

Java native serialization (`Serializable`, `ObjectInputStream`) carries security risks when reading bytes from untrusted sources: deserialization can trigger unintended class/gadget behavior, causing denial of service or severe vulnerabilities when exploitable dependencies and configurations are present.

For external APIs and messages, prefer formats and decoders with explicit data contracts, size/depth bounds, type allowlists if polymorphic, and post-decode validation. If a system must read legacy native-serialized data, evaluate the source, restrict allowed classes, and plan a format migration.

### 11.2. Preventing Data Exposure and Mass Assignment

If an entity has `passwordHash`, `internalNote`, or `isAdmin`, letting a serializer auto-export all getters can leak secrets. Conversely, binding incoming JSON directly into an entity with setters for `ownerId` or `role` can let clients overwrite server-controlled fields.

Use DTOs with explicit field allowlists, validators, and authorization checks before writing. Use prepared statements/parameter binding in SQL; **serializing to strings and concatenating SQL** is never a safe way to persist data.

### 11.3. Encryption, Retention, and Recovery Belong to Persistence Design

JSON or Protobuf only defines representation, not data encryption by default. Define encryption in transit, encryption at rest, access controls, key management, backups, auditing, and deletion timelines based on sensitivity.

Data can replicate into caches, logs, events, search indexes, backups, and exports. Data deletion policies must address all those copies. Switching to JSONB or BSON does not automatically make data "more secure" or "deletable everywhere."

## 12. Performance: Optimize Both Representation and Access

Some serialization options shrink message size and speed up encoding, yet **do not necessarily** make database queries and updates faster.

| Goal | What to Examine | Appropriate Metrics |
|---|---|---|
| Shrink message size | JSON vs. binary formats, field naming, compression | Byte size, serialization/deserialization CPU, bandwidth |
| Speed up single-order reads | Indexes, projections, joins, query count, caching | p50/p95/p99 latency, rows/pages read |
| Safe multi-row updates | Transactions, batching, locks, constraints | Successful throughput, lock wait, rollbacks, contention |
| Filter on JSONB attributes | Expression or GIN indexes matching predicates | `EXPLAIN ANALYZE`, index size and write overhead |
| Load order lists | Batching, projections, N+1 control | SQL/request count, memory, latency |
| Manage long-term footprint | Retention, archiving, partitioning, compression | Table/index/WAL growth and backup duration |

Storing an entire order as one document may cut joins when reading a full order, yet raise partial-update overhead, contention on a large document, and filtering difficulty across dimensions. Relational schemas support diverse queries and constraints while requiring joins/mappings. Base decisions on **real access patterns**, not visual JSON size alone.

Over-indexing a schema also carries a cost: every `INSERT`/`UPDATE` may have to update many index structures, increasing I/O and commit times. Design for a balance across reads, writes, and operations.

## 13. Testing Three Independent Layers

A strong test suite separates serialization, schema, and transactions:

| Test Group | Setup | What Must Be Proven |
|---|---|---|
| **Serialization round-trip** | Encode/decode an `OrderView` with dates, decimals, nulls, and lines | Fields preserved per contract; internal fields not leaked |
| **JSON compatibility** | Read old payloads missing new fields; new payloads with extra fields | Reader behavior is deterministic and preserves business meaning |
| **Validation** | Pass `quantity = -1` or blank SKU into DTO | API rejects with appropriate error |
| **Database constraints** | Attempt inserting a negative line directly via SQL | `CHECK` blocks invalid state even bypassing Java |
| **Atomicity** | Inject a failure on the second order line during creation | Header and first line both roll back |
| **Uniqueness** | Two requests attempt to insert the same `id` | Only one record with that key commits |
| **Concurrency** | Two writers read the same `version` and edit concurrently | Locking/versioning detects or prevents lost update |
| **Mapping** | Read from DB in a fresh connection/context after commit | DTO reflects actual data, including DB-generated defaults |
| **Migration** | Run new code against records created under old schema | Old data reads cleanly without fabricated bogus values |
| **Security** | Send server-only fields; oversized/unexpected polymorphic payloads | No mass assignment, secret leaks, or unbounded resource usage |
| **Performance** | Realistic data volume and real queries | Indexes/mappings meet latency, throughput, and resource targets |

Do not merely write tests like:

```java
String json = mapper.writeValueAsString(orderView);
assertTrue(json.contains("BOOK-01"));
```

This test only proves the JSON string contains a substring. It proves nothing about foreign keys, invariants, commits, locking, or reading persisted data. Test each boundary separately plus end-to-end integration scenarios with intentional faults.

### Real-World Scenario: Valid JSON That Cannot Be Saved

A client sends:

```json
{
  "id": "9d5c9672-196f-4ac2-96fb-3b2c5e6281f2",
  "status": "NEW",
  "currency": "USD",
  "lines": [
    {"lineNo": 1, "sku": "BOOK-01", "quantity": 2, "unitPrice": 19.90},
    {"lineNo": 1, "sku": "PEN-01", "quantity": 1, "unitPrice": 2.50}
  ]
}
```

The payload is syntactically valid JSON and decodes into a Java list. Yet both lines use `lineNo = 1`. In the sample schema, `PRIMARY KEY (order_id, line_no)` rejects the second line. When saved properly inside a transaction, the whole order rolls back.

From this example we can distinguish:

- **Syntactically valid:** decoder can read it.
- **Structurally valid:** fields have accepted types, bounds, and shapes.
- **Business-valid:** violates no invariants.
- **Durably persisted:** transaction committed per database guarantees.

These four outcomes require distinct verification mechanisms.

## 14. Practice Exercises

### Exercise A — One Object, Two Storage Models

A Java object `CustomerProfile` has `customerId`, `name`, `email`, `addresses`, and `preferences`. Design:

1. A JSON DTO exposing only client-permitted fields.
2. A relational schema with business-appropriate email/address constraints.
3. A `JSONB` option for rarely queried preferences.
4. Indexes for "find profile by customerId" and "filter customers by region."
5. Deletion rules covering derived copies.

Explain why the `addresses` list in Java does not have to live inside a single column.

### Exercise B — Adding a Field Across Versions

The application needs to add an optional `deliveryInstructions` field. Legacy clients remain on the API for some time, the DB holds many old orders, and `OrderCreated` events are retained for 90 days.

Describe the schema expansion plan, reader rules for missing/null values, writing new data, any needed migration, and criteria for removing backward-compatibility code.

### Exercise C — Valid Types, Invalid Invariant

An order has two lines with the same `lineNo` and one line with `quantity = 0`. Across JSON Schema/DTO validation, domain validation, `PRIMARY KEY`, `CHECK`, and transactions, indicate where each fault can be caught and where it must be enforced.

### Exercise D — Model Selection by Query Pattern

A system stores millions of orders, each with multiple lines. Users regularly:

- Filter orders by `customer_id` and `created_at`.
- Find orders containing a given SKU.
- Fetch full details of one order.
- Update payment status independently of order lines.

Compare storing a single JSON blob against the `orders + order_lines` schema, propose justified indexes, and explain how to verify under realistic workloads.

### Exercise E — Security Flaw at the JSON Boundary

An API accepts JSON containing `customerId` and `isAdmin` sent by the client and deserializes straight into an entity. Identify the risks, design a request DTO allowing only permitted fields, and specify what authorization/constraints must be enforced at the service and database layers.

## 15. Checklist for Designing Data Representation for Persistence

Before shipping a persistence feature to production, answer:

1. **Meaning:** which data is the authoritative source of truth, and which is a DTO, cache, or derived copy?
2. **Format:** using JSON, Protobuf, Avro, or another format for interchange? Are there explicit contracts for numbers, timestamps, enums, nulls, and versioning?
3. **Storage:** which tables/documents, primary keys, foreign keys, and list/relationship structures are used?
4. **Rules:** which invariants are enforced by domain validation, SQL constraints, or transactions?
5. **Transactions:** which changes must commit together? On commit timeout, can you reconcile via ID/idempotency key?
6. **Concurrency:** are lost updates, write skew, or concurrent edits to one aggregate possible? Which versioning/locking/isolation mechanism is chosen?
7. **Queries:** what are the primary query patterns? Have indexes, projections, joins, or JSONB queries been measured on realistic data?
8. **Evolution:** is there an expand–migrate–contract plan, legacy data reading, and compatibility with older clients/events?
9. **Safety:** are input bounds, mass-assignment defenses, sensitive-field exclusions, encryption, and access controls in place?
10. **Lifecycle:** are retention, archiving, backup, restore, and copy deletion aligned with actual stored data?
11. **Testing:** are serialization, schema constraints, transactions, migrations, security, and performance tested separately?

**Principle to remember:** Serialization answers *"what does the data look like when transmitted or reconstructed?"*. Storage schema design answers *"how does data survive, stay accurate, remain queryable, and evolve over the long term?"*. Effective Java persistence requires both, bridged by explicit mapping contracts and constraints enforced at the right boundaries.
