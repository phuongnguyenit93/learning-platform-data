# Key Referencing vs. Data Embedding

An order needs to display the product name and unit price at the time the customer placed the order. Meanwhile, product information in the catalog can change many times: renamed, repriced, discontinued, or removed from the storefront. If the order stores only **productId** and reads everything from the current catalog, old invoices risk displaying wrong details. If the order copies the entire product record, the system risks data redundancy and synchronization headaches. This is the classic problem behind two ways of organizing relationships between data: **key referencing (reference)** and **data embedding (embedding)**.

This lesson belongs to the **Identity and Relationships** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. Learners will design durable relationships between entities, compare relational and document models, organize persistence access in Java, handle concurrent updates, schema evolution, security, and performance. The focus is understanding **data semantics and lifecycles** before choosing storage structures.

## 1. Two Ways to Represent Relationships

Consider two entities: product **P17** and order **O101**.

**Key referencing:** the order record or order line stores the product identifier and looks up the product when needed.

~~~json
{
  "orderId": "O101",
  "lines": [
    {"productId": "P17", "quantity": 2}
  ]
}
~~~

**Data embedding:** the parent object directly holds the information it needs, typically a child value or a snapshot of another entity.

~~~json
{
  "orderId": "O101",
  "lines": [
    {
      "productId": "P17",
      "quantity": 2,
      "productSnapshot": {
        "name": "Notebook A5",
        "unitPriceMinor": 45000,
        "currency": "VND"
      }
    }
  ]
}
~~~

In the second example, the order still **references** the product via **productId**, while **embedding a snapshot** of the name and price at checkout time. The two techniques are not mutually exclusive.

Distinguish three questions:

- **Who owns the data?** The catalog product has its own lifecycle; the price snapshot inside the order belongs to the order context.
- **Which state does the application need?** Current product details or details confirmed in the past?
- **Where is the relationship enforced?** Does the database have foreign keys, or must the application validate and reconcile?

A field named **productId** does not create an integrity constraint on its own. Actual enforcement depends on the storage engine's capabilities and how the program is designed.

## 2. Key Referencing: Keeping Identifiers to Connect Data

A reference is usually a stable ID like **customer_id**, **product_id**, or a composite key such as **tenant_id + entity_id**. Relational models use foreign keys; document stores may store an ID field and perform secondary lookups.

Logical example:

~~~text
PRODUCTS
P17 -> name="Notebook A5", currentPrice=45000

ORDER_ITEMS
(O101, line 1) -> productId=P17, quantity=2
(O102, line 1) -> productId=P17, quantity=1
~~~

When renaming the product in the catalog record, every place **actively reading current data** by ID sees the new name. There is no need to rewrite thousands of order lines.

### Advantages

1. **Single source of current state:** avoids out-of-sync copies of frequently changing data.
2. **Entity reuse:** many orders reference one product, or many articles reference one author.
3. **Clean many-to-many relationships:** uses join tables or identifier sets instead of duplicating full entities.
4. **Reasonable updates:** editing a product does not force rewriting every order containing it.
5. **Integrity enforcement:** relational databases can use **FOREIGN KEY** constraints to prevent orphan references.

### Costs and Limitations

- Reading both parent and related details may require **JOINs**, extra queries, or extra service calls.
- **N+1 queries** occur when fetching N orders and then querying each product individually.
- In distributed systems, referencing another service introduces network dependencies, latency, and transient failure risks.
- If the referenced entity is deleted or access is revoked, the reference ID may become unresolvable.
- Referencing **current data** does not preserve historical state at transaction time.

**Note:** When storing relationships, avoid mutable natural keys (such as email or product name) by default. An immutable ID usually keeps links more stable. When using composite keys, protect all key components—especially tenant boundaries.

## 3. Data Embedding: Keeping Values Beside Where They Are Used

Embedding stores dependent data inside the parent record. In document databases, embedding usually appears as nested objects or arrays. In an RDBMS, child data may sit in columns of the same table, in **JSON/JSONB** columns, or in a dependent table managed within the same transaction. Distinguish **conceptual modeling embedding** from **physical representation** in a given DBMS.

Example order document:

~~~json
{
  "_id": "O101",
  "tenantId": "T42",
  "customerId": "C88",
  "placedAt": "2026-11-20T09:30:00Z",
  "lines": [
    {
      "lineNo": 1,
      "catalogProductId": "P17",
      "productSnapshot": {
        "displayName": "Notebook A5",
        "unitPriceMinor": 45000,
        "currency": "VND"
      },
      "quantity": 2
    }
  ]
}
~~~

The name and unit price are **captured when placing the order**. They no longer act as copies requiring catalog synchronization. If the product name changes a week later, the invoice keeps the confirmed name. This is **intentional embedding for historical semantics**.

### When Embedding Usually Fits Well

- Child data is a **value object** meaningful within the parent entity's scope, such as shipping address at order placement.
- Children have a **lifecycle dependent** on the parent—typically created, edited, and deleted together with it.
- The number of children is **reasonably bounded**, such as a few configuration entries or a small array.
- Most reads need the **entire data group** and the backend handles reading/updating it as one unit efficiently.
- Consistency requirements center on a single **atomic update unit** supported by the backend.

### When Embedding Causes Problems

- Child lists grow unboundedly, e.g., embedding all comments inside an article that receives millions of comments.
- Multiple processes concurrently edit different parts of a large document, increasing contention and rewrite cost.
- Child entities need to be queried, paginated, authorized, or managed independently of the parent.
- A rapidly changing value is duplicated across too many parents, such as a product's **current stock level**.
- Values bloat past backend record/document size limits or waste bandwidth when only a small field is needed.

**Do not treat embedding as "copy more to go faster."** Every copy carries storage, update, security, migration, and recovery costs.

## 4. Entities, Value Objects, and Lifecycle Boundaries

A useful design criterion is distinguishing an **entity** from a **value object**.

- **Entity:** has its own identity and lifecycle. Two products with the same name and price can still be two different products. Entities are usually referenced by ID.
- **Value object:** defined by its attribute values, such as an **amount + currency** pair or a **confirmed shipping address**. Value objects usually embed naturally inside their owning entity.

For example, **Product** in the catalog is an entity. **ProductSnapshot** inside an order is historical data: it should not update when Product changes price. **OrderLine** can be treated as a component with local identity inside Order (such as **lineNo**) to handle line edits/removals before confirmation.

~~~mermaid
flowchart LR
    P["Product P17<br/>Current catalog"] -->|Referenced ID| L["OrderLine 1<br/>productId=P17"]
    L -->|contains| S["ProductSnapshot<br/>Name & price at purchase"]
    O["Order O101"] -->|owns| L
~~~

Ownership boundaries dictate change rules: updating **Product** is no reason to modify **ProductSnapshot** on a finalized order. If business rules allow editing an order, that is a dedicated **order-amendment operation** with its own rules and audit trail.

## 5. Comparing Access, Updates, and Integrity

| Aspect | Key Referencing | Data Embedding |
|---|---|---|
| Reading related info | JOIN, lookup, or extra service call; optimizable with batching | Usually present when reading parent |
| Updating shared data | One place holds current state | May require updating many copies if they must stay synced |
| Preserving historical state | Requires separate snapshot/versioning | Naturally suits capturing point-in-time values |
| Large one-to-many | Usually easy to paginate and manage separately | Large arrays cause bloat and contention |
| Many-to-many | Clear join table / ID lists | Easily duplicates both sides if full entities are embedded |
| Referential integrity | FKs in RDBMS; some stores require application checks | Internal parent-child is simple; external references still need checks |
| Transactions | May require cross-table/multi-key transactions | If contained in one atomic unit, internal updates can be convenient |
| Schema evolution | One table or entity can evolve independently | Older embedded snapshots/documents may need compatible readers |
| Security | Authorization needed even when following references | Sensitive data can get copied into many records |
| Performance | Depends on indexes, JOINs, network, batching | Depends on document size, field projection, update frequency |

These are **tendencies**, not universal guarantees. A well-indexed JOIN in a relational database can outperform loading a huge document. Conversely, in a distributed system, calling 4 services to assemble one response may be slower than embedding a small snapshot.

## 6. One-to-One, One-to-Many, and Many-to-Many

### One-to-One (1:1)

For example, **User** and **UserPreferences**. If preferences are small and always read/written with the user, embedding can be simple. If preferences have distinct access permissions or lifecycles, separating tables/documents and referencing via **userId** may make more sense.

Do not conclude "1:1 always means embed": permissions, differing update frequencies, and partitioning can make separation preferable.

### One-to-Many (1:N)

For example, an **Order** with a few **OrderLine** items: embedding lines inside one order can work depending on order size limits. A **Post** with millions of **Comment** items: give comments their own IDs and access them via foreign key / postId for pagination, filtering, and load control.

A critical boundary is **whether growth is bounded**. Data that grows unboundedly over time should not be embedded forever merely because initial API views need a few elements.

### Many-to-Many (N:M)

For example, **Student** and **Course**. When both have independent lifecycles and a student takes multiple courses, an association model is usually clearer:

~~~text
students (student_id)
courses  (course_id)
enrollments (student_id, course_id, enrolled_at, status)
~~~

**Enrollment** can be a relational entity holding study status. Embedding the full Course list inside every Student and the full Student list inside every Course duplicates data and creates two places to keep in sync.

## 7. Hybrid Design: Reference Current Data, Embed Historical Snapshots

In ordering workflows, there are two distinct needs:

1. **Reference to know which product was bought:** store stable **productId** and verify the product belongs to the right tenant.
2. **Embed to know what was confirmed at purchase:** store display name, unit price, currency, taxes/discounts, and configuration attributes affecting fulfillment obligations.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Java Order Service
    participant DB as Database
    C->>A: Place order (productId, quantity)
    A->>DB: Read valid product and price
    DB-->>A: ID, name, price, currency
    A->>A: Build order line + snapshot
    A->>DB: Write Order and OrderLine in transaction
    DB-->>A: Commit succeeds
    A-->>C: orderId
    Note over A,DB: Later catalog price changes do not alter confirmed order snapshots
~~~

**Business note:** displayed catalog prices can differ from final paid amounts due to promotions, taxes, shipping, rounding, or agreements. Snapshots must capture **the actual confirmed price** and sufficient breakdown to explain the amount, not solely catalog list price. Choose appropriate rounding rules and numeric types; never use **double** for monetary calculations.

**On concurrency:** if prices can change between reading and committing the order, the application must define a price-lock moment or version check. The SQL example below uses row share locking suited to a minimal flow; real checkout systems also address quotes, inventory, payment, and idempotency.

## 8. Relational Database Example with Foreign Keys and Snapshots

Below is a PostgreSQL schema. Each tenant owns its own products and orders; composite keys ensure an order line cannot point to a product belonging to another tenant.

~~~sql
CREATE TABLE products (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    name TEXT NOT NULL,
    current_price_minor BIGINT NOT NULL CHECK (current_price_minor >= 0),
    currency VARCHAR(3) NOT NULL
        CHECK (currency ~ '^[A-Z]{3}$'),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE order_items (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    product_name_at_order TEXT NOT NULL,
    unit_price_minor_at_order BIGINT NOT NULL
        CHECK (unit_price_minor_at_order >= 0),
    currency_at_order VARCHAR(3) NOT NULL
        CHECK (currency_at_order ~ '^[A-Z]{3}$'),
    PRIMARY KEY (tenant_id, order_id, line_no),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id)
        REFERENCES products (tenant_id, id)
);

CREATE INDEX idx_order_items_product
    ON order_items (tenant_id, product_id);
~~~

**Part-by-part explanation:**

- **product_id** references the Product entity; **product_name_at_order**, **unit_price_minor_at_order**, and **currency_at_order** are the business snapshot stored alongside OrderItem.
- The composite foreign key **(tenant_id, product_id)** enforces tenant scope in the database. Merely adding a **tenant_id** column without pairing it in the FK would be insufficient.
- The PK of **order_items** includes **line_no** to distinguish multiple lines in one order, even if two lines share the same productId with different options.
- The FK to Product blocks deleting a Product while referenced, unless configured otherwise. You can use **discontinue/soft delete** in the catalog and retain the Product record to preserve historical links.
- The secondary index on **(tenant_id, product_id)** aids reverse queries from product to order lines; choose indexes based on real workloads.

Query example to read an invoice:

~~~sql
SELECT oi.order_id,
       oi.line_no,
       oi.product_id,
       oi.quantity,
       oi.product_name_at_order,
       oi.unit_price_minor_at_order,
       oi.currency_at_order
FROM order_items AS oi
WHERE oi.tenant_id = $1 AND oi.order_id = $2
ORDER BY oi.line_no;
~~~

No JOIN to Product is needed to build **confirmed order details**. If the UI also links to the live catalog, fetch Product separately and clearly distinguish snapshot fields from latest-record fields.

Query example when the current name is also needed:

~~~sql
SELECT oi.line_no,
       oi.product_name_at_order,
       p.name AS current_product_name
FROM order_items AS oi
JOIN products AS p
  ON p.tenant_id = oi.tenant_id
 AND p.id = oi.product_id
WHERE oi.tenant_id = $1 AND oi.order_id = $2
ORDER BY oi.line_no;
~~~

PostgreSQL uses **$1, $2** parameter syntax at the SQL prepared-statement level. In standard JDBC **PreparedStatement**, use **?**; do not pass **$1, $2** literally in Java code.

### Consistent Reads and Updates

A standalone SELECT does not guarantee catalog data won't change right before the snapshot is written. If the product price must be locked to the exact row inspected, you can use **SELECT ... FOR SHARE** inside the same transaction as the INSERTs so concurrent UPDATEs on that product row must wait. Database isolation levels and locking policies must match the application's exact accuracy requirements.

~~~sql
BEGIN;

SELECT name, current_price_minor, currency
FROM products
WHERE tenant_id = $1 AND id = $2 AND active = TRUE
FOR SHARE;

-- Build the snapshot from the exact data just read in the transaction.
INSERT INTO orders (tenant_id, id) VALUES ($1, $3);

INSERT INTO order_items (
    tenant_id, order_id, line_no, product_id, quantity,
    product_name_at_order, unit_price_minor_at_order, currency_at_order
) VALUES ($1, $3, 1, $2, $4, $5, $6, $7);

COMMIT;
~~~

Values **$5, $6, $7** must be populated from the server-verified SELECT result; never trust client-submitted prices. If no valid active Product is found, abort the transaction. This is a single-product flow omitting taxes, discounts, inventory, and payment logic. Multi-product ordering requires consistent lock ordering and deadlock-avoidance strategies at real scale.

## 9. Embedding in Document Databases and Atomicity Limits

A document model may store Order and OrderLine in one document while keeping Product in another document. Conceptual example:

~~~json
{
  "_id": "order:T42:O101",
  "tenantId": "T42",
  "version": 3,
  "customerId": "C88",
  "lines": [
    {
      "lineNo": 1,
      "productId": "P17",
      "snapshot": {
        "name": "Notebook A5",
        "unitPriceMinor": 45000,
        "currency": "VND"
      },
      "quantity": 2
    }
  ]
}
~~~

If the backend supports atomic **single-document** updates, changing fields within the same Order commits as one unit. However, the **Product document** remains a separate unit. When updating both Product and Order, check whether the backend supports multi-document transactions or whether a different design is required.

Never generalize that all NoSQL systems lack transactions, nor assume all multi-document writes are atomic. Read the actual guarantees on atomicity scope, isolation, replicas, and write acknowledgments of your specific product.

### Warning About Unbounded Embedded Arrays

Suppose a Customer document stores all placed orders:

~~~json
{
  "_id": "C88",
  "orders": [
    {"orderId": "O1", "totalMinor": 120000},
    {"orderId": "O2", "totalMinor": 95000}
  ]
}
~~~

Once a customer has tens of thousands of orders, the document bloats; pagination, appending new orders, and recovery become cumbersome. A more practical approach gives **Order** its own ID and **customerId**, then indexes by **(tenantId, customerId, placedAt)** for purchase history pages. Only embed **bounded summaries** if the UI truly requires them and an explicit update policy exists.

### References in Document Databases Do Not Imply FKs

If an Order document stores only **productId**, the backend may not verify Product existence automatically. The application can check before creation, yet the Product could still be deleted between operations without appropriate synchronization. Choose a policy: keep historical Products, soft delete, periodic reconciliation, or supported transactions. Never treat "GET Product succeeded" as a guarantee of eternal existence.

## 10. Implementation in Java: Separating Identity and Snapshots

A domain layer can represent referenced IDs and embedded values using dedicated types. Java 17 **records** fit DTOs and value objects that do not need mutable entity identity.

~~~java
import java.util.List;
import java.util.UUID;

record ProductId(UUID value) {}

record Money(long minorUnits, String currency) {
    public Money {
        if (minorUnits < 0) throw new IllegalArgumentException("negative amount");
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("invalid currency");
        }
    }
}

record ProductSnapshot(String name, Money unitPrice) {
    public ProductSnapshot {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("missing name");
        }
    }
}

record OrderLine(int lineNo, ProductId productId,
                 ProductSnapshot snapshot, int quantity) {
    public OrderLine {
        if (lineNo <= 0 || quantity <= 0 || productId == null ||
            snapshot == null) {
            throw new IllegalArgumentException("invalid order line");
        }
    }
}

record Order(UUID id, UUID tenantId, List<OrderLine> lines) {
    public Order {
        if (id == null || tenantId == null || lines == null ||
            lines.isEmpty()) {
            throw new IllegalArgumentException("invalid order");
        }
        lines = List.copyOf(lines);
    }
}
~~~

Here:

- **ProductId** holds the identity of the referenced Product. It carries neither current name nor current price.
- **ProductSnapshot** is a value object inside OrderLine. Its value is locked at transaction creation time.
- **Order** owns the OrderLine list; with an immutable design, updates construct a new Order state and the repository handles safe persistence.
- **Money** uses minor units as a **long** for illustration. In real systems, currency decimal precision, rounding rules, and overflow bounds must be handled explicitly; **BigDecimal** may be more appropriate for business calculations.

Never let a controller blindly accept **productName** or **price** from the request to populate snapshots: the order service must consult verified pricing sources and apply promotion, tax, and payment rules.

### JDBC Repository Example with Transactions

The following example shows a Java service reading Product and saving **Order + OrderItem** in one transaction using the PostgreSQL schema above:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

final class JdbcOrderWriter {
    private final DataSource dataSource;

    JdbcOrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    UUID placeOneItemOrder(UUID tenantId, UUID productId, int quantity)
            throws SQLException {
        if (tenantId == null || productId == null || quantity <= 0) {
            throw new IllegalArgumentException("invalid request");
        }

        UUID orderId = UUID.randomUUID();
        try (Connection c = dataSource.getConnection()) {
            boolean originalAutoCommit = c.getAutoCommit();
            try {
                c.setAutoCommit(false);

                String name;
                long price;
                String currency;
                try (PreparedStatement ps = c.prepareStatement("""
                        SELECT name, current_price_minor, currency
                        FROM products
                        WHERE tenant_id = ? AND id = ? AND active = TRUE
                        FOR SHARE
                        """)) {
                    ps.setObject(1, tenantId);
                    ps.setObject(2, productId);
                    try (ResultSet rs = ps.executeQuery()) {
                        if (!rs.next()) {
                            throw new IllegalArgumentException("product not found");
                        }
                        name = rs.getString("name");
                        price = rs.getLong("current_price_minor");
                        currency = rs.getString("currency");
                    }
                }

                try (PreparedStatement ps = c.prepareStatement("""
                        INSERT INTO orders (tenant_id, id) VALUES (?, ?)
                        """)) {
                    ps.setObject(1, tenantId);
                    ps.setObject(2, orderId);
                    ps.executeUpdate();
                }

                try (PreparedStatement ps = c.prepareStatement("""
                        INSERT INTO order_items (
                          tenant_id, order_id, line_no, product_id, quantity,
                          product_name_at_order, unit_price_minor_at_order,
                          currency_at_order
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """)) {
                    ps.setObject(1, tenantId);
                    ps.setObject(2, orderId);
                    ps.setInt(3, 1);
                    ps.setObject(4, productId);
                    ps.setInt(5, quantity);
                    ps.setString(6, name);
                    ps.setLong(7, price);
                    ps.setString(8, currency);
                    ps.executeUpdate();
                }

                c.commit();
                return orderId;
            } catch (SQLException | RuntimeException ex) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
                throw ex;
            } finally {
                c.setAutoCommit(originalAutoCommit);
            }
        }
    }
}
~~~

**Example limitations:** this single-product write flow highlights **referential constraints** and **snapshots**. Real systems need framework- or application-managed transaction boundaries; tenant authorization tied to authenticated identities; handling timeouts/unknown commit outcomes, idempotency, quantity caps, inventory, quotes, taxes, discounts, payments, and constraint errors. If the connection drops at commit time, **the client may not know whether the transaction committed**, so retrying the same request needs an idempotency key rather than simply generating a new orderId.

### Avoiding N+1 When Reading References

Suppose an API returns 100 orders, each with 5 lines. Fetching each **productId** individually can generate hundreds of queries in the repository layer. Alternatives include:

- Use a JOIN when the target data sits in the same RDBMS with suitable indexes.
- Collect unique **productId**s and batch-fetch them, joining results in a Map while enforcing tenant scope.
- Read only the snapshot for invoice screens; skip loading Product when live data is unnecessary.
- With an ORM, define explicit fetch plans to avoid N+1 queries and over-fetching across associations.

Do not turn on eager loading everywhere mechanically. Measure actual SQL, query counts, payload sizes, and p95/p99 latency against realistic usage scenarios.

## 11. Updates, Deletions, and Concurrency

Referencing and embedding produce distinct failure modes:

**Referencing error:** Product P17 is deleted while OrderLine still holds productId P17. Without an FK or matching scope enforcement, references can become orphaned. With an FK, deletion may be rejected; the design must specify hard delete, discontinuation, or history retention.

**Embedding error:** A Product is renamed, yet 10,000 documents embedding a copy intended to show the **current name** still hold the old name. Here the copy is synchronized data requiring update plans, events, versioning, and reconciliation. When snapshots represent **the name at purchase time**, leaving orders unchanged is the correct behavior.

**Lost update on embedded documents:**

~~~text
t1  A reads Order version=8, quantity=1
t2  B reads Order version=8, quantity=1
t3  A increments quantity to 2, writes whole document
t4  B edits shipping address, writes whole document from version=8
    -> may revert quantity back to 1
~~~

The usual solution is **version-based compare-and-set** or field-level atomic updates when supported by the backend. If a conditional write fails, the application re-reads and resolves the conflict per business rules. **Storing a version field in JSON is not enough**—condition verification and writing must occur atomically.

### When Are Multi-Record Transactions Needed?

- Creating Order and multiple OrderItem rows in a relational schema.
- Moving an object from parent A to parent B along with updating secondary indexes.
- Persisting state and publishing an event for the same business action, requiring a pattern like **transactional outbox** when using a message broker.
- Updating both source records and materialized copies that users must immediately observe consistently.

Not every distributed relationship has a spanning transaction. When using eventual consistency, document acceptable lag windows, intermediate states, retry mechanisms, idempotency, and repair workflows.

## 12. Schema Evolution and Migrating Between the Two Approaches

Over time, you may need to migrate from embedding full customer contact details in every order to referencing **customerId**, or from looking up live prices to embedding order-time price snapshots. Migrations must safeguard legacy data and its meaning.

### From Embedding to Referencing

1. Identify which attributes truly represent the same entity; never merge two people solely by matching name.
2. Build the target entity table/document with stable IDs and appropriate UNIQUE rules.
3. Backfill IDs on parents via a repeatable process; inspect missing, ambiguous, and conflicting values.
4. During transition, use readers supporting both old and new formats; synchronize as needed.
5. Add FKs/indexes or reference checks; reconcile orphan counts.
6. Drop legacy embedded fields only after verifying no system needs old values to explain history.

### From Referencing to Embedded Snapshots

1. Identify the exact **historical point** to capture: order creation, price confirmation, or payment.
2. Check whether the source retains **version history**. You cannot accurately deduce past purchase prices from current prices alone.
3. Backfill verifiable snapshots from history/transaction tables; flag missing data quality gaps and handle per business rules.
4. Update creation flows to capture snapshots within consistent transactions/workflows.
5. Support reading legacy schema versions, monitor record/document sizes, and plan cleanup of obsolete data.

**Never silently write current prices into the "price at purchase" field of old orders.** That falsifies business facts, even if the backfill script succeeds cleanly.

### Versioning Embedded Data

Documents can carry a **schemaVersion** so readers recognize older layouts. For instance, renaming **unitPrice** to **unitPriceMinor** requires migration and explicit conversion rules (currency, decimal digits, rounding). If a newly added field has a default, verify whether that default is accurate for historical records; avoid silently inserting technically valid yet historically false defaults.

## 13. Security, Backups, and Observability

Embedded copies multiply the places where data lives. Embedding **emails**, **shipping addresses**, **phone numbers**, or sensitive fields across many orders complicates access control, encryption, logging, retention, and regulatory erasure requests.

Key principles:

- **Tenant isolation:** references must carry tenant scope or be enforced via composite FKs; document queries must likewise filter by tenant from the authenticated context, never trusting client-declared tenantIds.
- **Least privilege:** embed only attributes the use case genuinely needs; do not duplicate full Product/Customer records containing sensitive fields when an order only needs a display name.
- **Separate lawful historical records:** snapshots may need retention to prove transactions, while other personal fields must be masked, deleted, or handled per retention policy. Base decisions on business and legal requirements.
- **Consistent recovery:** during backup/restore, verify FKs, referenced documents, secondary indexes, and snapshots do not lose one side due to mismatched restore timestamps.
- **Integrity observability:** track orphan reference rates, lagging current-state copies, schema decode errors, version conflicts, timeouts, N+1 queries, and document sizes.
- **Log hygiene:** log correlation IDs, orderIds, and appropriate error codes; avoid logging entire snapshots containing PII.

In multi-source systems, events can update **read models** embedding aggregated data. Events announce changes—they do not automatically guarantee all copies are up to date. Implement idempotency, version/ordering checks, retries, dead-letter queues, lag monitoring, and rebuild plans.

## 14. Evaluating Performance by Access Path

Do not choose referencing vs. embedding simply by counting tables or JOINs. Measure the exact **business queries**:

| Scenario | What to Measure | Considerations |
|---|---|---|
| Show order details | Query count, p95 latency, bytes read, index efficiency | Order-level snapshots avoid joining live catalog |
| List 100 orders | N+1 queries, batch size, rows scanned | JOIN/batch by ID, pagination |
| Rename a product | Copies to update, write amplification, lag | Reference for live state |
| One customer with millions of orders | Document size, pagination cost | Give orders own IDs and index by customer |
| Many writers editing one document | Version conflicts, retries, write latency | Split aggregates or use atomic field updates |
| Cross-region / cross-service reads | Round trips, timeouts, network latency | Controlled read models / snapshots |

Measure p50, p95, and p99 under representative load, dataset sizes, and realistic read/write mixes. **Fewer queries** does not automatically mean **lower latency** if each query reads huge payloads. Conversely, well-indexed relational reference models perform efficiently with well-planned JOINs and properly sized connection pools.

## 15. Model Selection Process

Before designing relationships, answer sequentially:

1. **What is the unit of identity?** Does the child have its own ID and lifecycle, or is it merely a value belonging to the parent?
2. **What is the most common read path?** Reading parent-and-child together or querying children independently—filtering, sorting, and paginating on which attributes?
3. **What is the growth scale?** Small, bounded child count or unbounded growth?
4. **Update frequency and writers?** Can each side change independently, and do multiple writers edit concurrently?
5. **Is live data or historical data needed?** Do current name/price and transaction-time name/price mean the same thing?
6. **Consistency boundaries?** Which fields must change together; does the backend offer transactions or atomic operations at that scope?
7. **Referential integrity and tenant isolation?** Which FKs, composite keys, application checks, or operational reconciliations are required?
8. **Security and retention?** Does embedding copies spread personal data or complicate erasure?
9. **Measure and verify:** do you have evidence of JOIN cost, query count, write amplification, and document sizes under representative load?

An often effective strategy is **referencing entities that have independent identity and lifecycles**, **embedding value objects owned by the parent**, and **capturing snapshots whenever history must not mutate with live records**. Treat this as a questioning framework rather than a rigid formula.

## 16. Practical Exercise: Modeling Orders and Catalog

A multi-tenant Java sales service has a catalog of products with **productId**, name, selling price, and stock; an order contains one to a few dozen lines. Customers may view invoices years later; products may change price, rename, or be discontinued. APIs must list orders by customer, fetch order details by **orderId**, and occasionally find orders containing a specific product.

**Tasks:**

1. Choose which fields in OrderLine should be **references** and which should be **embedded snapshots**; explain what happens when product prices change.
2. Propose an SQL schema with PKs, FKs, tenant constraints, and suitable indexes for the query paths.
3. Sketch an Order document with a bounded line array and state when order lines should be split into separate entities.
4. Describe how to create Order and lines in one transaction; specify handling if the Product is deleted or out of stock mid-checkout.
5. Analyze the **N+1** bug when listing 100 orders alongside catalog details; give two ways to reduce queries.
6. Describe the race condition when two tasks edit an order document concurrently and how to use version/CAS.
7. Plan a migration if an older schema stored only productId without saving purchase-time prices.
8. Propose observability metrics for data quality, query p95, update lag, and decode errors.

**Solution hints:** OrderLine references Product via **(tenantId, productId)** while preserving **productNameAtOrder**, **unitPriceAtOrder**, **currency**, and confirmed pricing components as a snapshot. Orders are queried by tenant/orderId; customer order lists use an index on **(tenantId, customerId, placedAt)** if customerId is in the schema. Product has an independent lifecycle; discontinuation does not erase historical references. Transactions writing Order/OrderItem and inventory sync mechanisms must reflect exact business rules. Historical prices cannot be accurately reconstructed from current prices alone; legacy records require price history or explicit indicators that historical values are unknown.

### Self-Check Questions

- Why does storing **productId** in OrderLine not automatically guarantee the product exists if the backend lacks FKs?
- Why can the same OrderLine contain both **productId** and **productSnapshot**?
- When should a child list be moved to a separate table/document even if it starts as a small array?
- Why does an atomic single-document update not automatically prevent lost updates across two read-then-write flows?
- What is the difference between a copy that must stay synchronized and a **historical snapshot**?
- How do you migrate from a reference-only model to snapshots without introducing historical data inaccuracies?

After this lesson, learners should be able to explain the difference between key referencing and data embedding, decide based on entity lifecycles and access paths, design appropriate Java persistence boundaries, and protect data integrity, consistency, and historical accuracy.
