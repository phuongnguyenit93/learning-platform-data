# End-to-End Example: Customer and Order Management Application

## 1. Objectives and Business Story

This lesson belongs to the **Overview** chapter of the **Spring Data Couchbase (SPRING_DATA_COUCHBASE)** module. Instead of studying each annotation or API in isolation, we build a cohesive mini-model end to end: a retail system that needs to **manage customers, create orders, view order history, and update order status**. Through it, we connect document mapping, Repositories, `CouchbaseTemplate`, SQL++ queries, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive programming.

After this lesson, you will be able to:

- Design boundaries between customer documents and order documents according to business lifecycles.
- Deliberately choose document IDs and organize buckets, scopes, and collections.
- Map Java classes to JSON documents with Spring Data Couchbase, and create appropriate Repositories and services.
- Distinguish KV-based `findById` from SQL++ and index-backed order-history queries.
- Detect lost updates with `@Version`/CAS when two staff members edit the same order concurrently.
- Explain when multi-document transactions are required, when TTL fits, and why reactive APIs might be chosen.
- Spot production risks: email uniqueness, monetary calculations, authorization, consistency, pagination, and observability.

**Example scope:** The system only manages customers and orders; it does not implement full inventory, payment, or shipping workflows. The Java snippets illustrate design flow inside a compatible Spring Boot project; integration tests, error handling, authorization, and version-specific configuration must be completed before production use.

## 2. Business Requirements and Access Paths to Optimize

Suppose the product team defines these capabilities:

| Code | Feature | Input | Desired Access Path |
| --- | --- | --- | --- |
| UC1 | Register customer | Full name, email | Create document with new ID |
| UC2 | View profile | Customer ID | KV by document key |
| UC3 | Find customer by email | Email | SQL++ by field and secondary index |
| UC4 | Place order | Customer ID, list of SKU/quantity | Read customer by key, validate rules, create one order document |
| UC5 | View order details | Order ID | KV by document key |
| UC6 | View order history | Customer ID, pagination | SQL++ by customer ID + creation timestamp |
| UC7 | Confirm order | Order ID and current status | Read–modify–write with CAS/optimistic locking |
| UC8 | Manage temporary session | Session ID | KV + expiry/TTL |

Three critical questions upfront:

1. **Is the exact key known?** UC2 and UC5 should use KV reads; there is no need for SQL++ just to fetch a document whose ID is known.
2. **Do we need to filter/sort multiple documents?** UC3 and UC6 require SQL++, indexes, and a pagination strategy.
3. **Can two requests write concurrently?** UC7 needs CAS; if one operation touches **multiple documents**, also define transactions or compensating workflows.

This is **access-pattern-driven design**: every API should be able to justify why it uses its chosen access mechanism.

## 3. Choosing Bucket, Scope, Collection, and Document IDs

Suppose the cluster has bucket `shop`, organized as:

~~~mermaid
flowchart TB
    B["Bucket: shop"]
    B --> CRM["Scope: crm"]
    B --> SALES["Scope: sales"]
    B --> AUTH["Scope: auth"]
    CRM --> C["Collection: customers"]
    SALES --> O["Collection: orders"]
    AUTH --> SES["Collection: sessions"]
    C --> CD["ID: customer::c-1001"]
    O --> OD["ID: order::ord-5001"]
    SES --> SD["ID: session::<opaque-id>"]
~~~

The names above are an **illustrative design**, not resources Spring Data provisions automatically. Buckets, scopes, and collections must be created and granted permissions in Couchbase for each environment. A document is uniquely identified by **bucket + scope + collection + ID**; two collections can share an ID string without representing the same document.

### 3.1. Choosing IDs for Read Patterns

| Entity | Example Document ID | Convention |
| --- | --- | --- |
| Customer | `customer::c-1001` | System-issued immutable identifier |
| Order | `order::ord-5001` | Unique ID per order |
| Session | `session::opaque-random-value` | Unpredictable random identifier |

Prefixes like `customer::` and `order::` are **application conventions** to distinguish key types, not mandatory Couchbase syntax. Never use email as a customer key because emails can change; never embed secrets or sensitive data in IDs. In practice, IDs can be generated via UUID/ULID or an ID generator service as long as they remain unique and stable.

### 3.2. Why Separate Customers and Orders?

A customer may place thousands of orders over the years. Embedding every order inside a single customer JSON document would cause unbounded growth, high read/write overhead, and heavy update contention. Therefore:

- **Customer document** holds profile details and attributes with relatively stable lifecycles.
- **Order document** exists independently and includes `customerId` to look up a customer's orders.
- **Order lines** are typically **embedded inside the order** as a snapshot of SKU, quantity, and unit price at checkout time. When a product's current name or price changes later, historical orders preserve the finalized snapshot.

Couchbase does not automatically enforce a foreign key between `Order.customerId` and Customer metadata keys. Services must verify the customer and define policies for deactivated/deleted customers. SQL++ can query across multiple documents, but JOINs should not substitute for proper aggregate boundaries.

## 4. Two JSON Documents and Data Invariants

### 4.1. Customer Document

Location: `shop.crm.customers`; metadata ID: `customer::c-1001`.

~~~json
{
  "fullName": "Nguyen An",
  "email": "an@example.com",
  "status": "ACTIVE",
  "tier": "STANDARD",
  "preferences": {
    "language": "vi",
    "marketingEmails": false
  }
}
~~~

The document ID is metadata, **so an `id` field does not have to appear inside the JSON**. Actual JSON written by Spring Data Couchbase may contain entity-type metadata, such as a type discriminator field, depending on converters and configuration.

### 4.2. Order Document

Location: `shop.sales.orders`; metadata ID: `order::ord-5001`.

~~~json
{
  "customerId": "c-1001",
  "createdAt": "2026-11-25T03:10:00Z",
  "status": "CREATED",
  "currency": "VND",
  "lines": [
    { "sku": "SKU-A", "quantity": 2, "unitPriceVnd": 120000 },
    { "sku": "SKU-B", "quantity": 1, "unitPriceVnd": 90000 }
  ],
  "totalVnd": 330000
}
~~~

**Choosing monetary types:** For VND with no fractional units in this example, use `long` holding integer VND units; never use `double` for money. In multi-currency systems, use each currency's minor units or a decimal type with an explicit data contract and rounding rules.

**Authoritative source data:** Clients should only submit SKUs and quantities. `unitPriceVnd` must come from a trusted server-side pricing source, because accepting browser-submitted unit prices allows tampered order totals. This lesson assumes an internal pricing step runs before saving the Order.

~~~mermaid
flowchart LR
    HTTP["HTTP: customerId, SKU, quantity"] --> VALID["Validation & authorization"]
    VALID --> PR["Server-side price lookup"]
    PR --> CALC["Compute total and create line snapshots"]
    CALC --> REP["OrderRepository.save"]
    REP --> CB[("Order document in Couchbase")]
~~~

## 5. Spring Boot Configuration and Collection Mapping

Example Gradle dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
~~~

Illustrative connection configuration:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: YOUR_COUCHBASE_USERNAME
    password: YOUR_COUCHBASE_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

These are placeholders; real credentials must come from environment variables or a secret manager. All collections and indexes must be provisioned on the cluster with appropriate permissions. Spring Boot/Spring Data configuration properties vary across versions, so verify against your stack's documentation.

With Spring Data Couchbase versions supporting scope and collection mapping, you can annotate the entity:

~~~java
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("crm")
@Collection("customers")
public class CustomerDocument {
    // Fields are shown in the following section.
}
~~~

Similarly, Order uses `@Scope("sales")` and `@Collection("orders")`. If your version uses different mapping rules, adjust configuration/annotations accordingly. **Setting only `bucket-name: shop` does not automatically route entities to `crm.customers` or `sales.orders`.**

## 6. Building the `CustomerDocument` Entity

Example Java entity mapped to the customers collection:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
@Scope("crm")
@Collection("customers")
public class CustomerDocument {

    @Id
    private String id;

    @Field
    private String fullName;

    @Field
    private String email;

    @Field
    private String status;

    @Field
    private String tier;

    @Version
    private Long version;

    public CustomerDocument() {}

    public CustomerDocument(String id, String fullName,
                            String email, String status, String tier) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
        this.status = status;
        this.tier = tier;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public String getTier() { return tier; }
    public void setTier(String tier) { this.tier = tier; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
~~~

- `@Document` marks the Java class for Spring Data Couchbase mapping.
- `@Id` represents document key metadata; `@Field` maps data fields to JSON.
- `@Version` enables optimistic locking backed by Couchbase **CAS**. This is server-managed metadata, not a JPA version column or an application-incremented counter.
- `status` and `tier` are **business values**. Define clear constants or enums in real projects to prevent typos; the simple example uses Strings to focus on data access.

You can use immutable classes, records, or custom converters depending on Spring Data version and mapping strategy. The example above uses a no-arg constructor and getters/setters for clarity.

## 7. Building `OrderDocument` and `OrderLine` Entities

Order is a separate aggregate embedding its line items inside one document.

~~~java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String createdAt;

    @Field
    private String status;

    @Field
    private String currency;

    @Field
    private List<OrderLine> lines;

    @Field
    private long totalVnd;

    @Version
    private Long version;

    public OrderDocument() {}

    public OrderDocument(
            String id, String customerId, String createdAt,
            String status, String currency,
            List<OrderLine> lines, long totalVnd) {
        this.id = id;
        this.customerId = customerId;
        this.createdAt = createdAt;
        this.status = status;
        this.currency = currency;
        this.lines = lines;
        this.totalVnd = totalVnd;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }
    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String createdAt) {
        this.createdAt = createdAt;
    }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getCurrency() { return currency; }
    public void setCurrency(String currency) { this.currency = currency; }
    public List<OrderLine> getLines() { return lines; }
    public void setLines(List<OrderLine> lines) { this.lines = lines; }
    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) { this.totalVnd = totalVnd; }
    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
~~~

~~~java
public class OrderLine {
    private String sku;
    private int quantity;
    private long unitPriceVnd;

    public OrderLine() {}

    public OrderLine(String sku, int quantity, long unitPriceVnd) {
        this.sku = sku;
        this.quantity = quantity;
        this.unitPriceVnd = unitPriceVnd;
    }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }
    public int getQuantity() { return quantity; }
    public void setQuantity(int quantity) { this.quantity = quantity; }
    public long getUnitPriceVnd() { return unitPriceVnd; }
    public void setUnitPriceVnd(long unitPriceVnd) {
        this.unitPriceVnd = unitPriceVnd;
    }
}
~~~

In a Java project, put `OrderLine` in its own file or make it a nested static class per codebase conventions. When saving an Order, `lines` serializes as a nested JSON array. `createdAt` in the example is a UTC ISO 8601 string such as `2026-11-25T03:10:00Z`; use a **fixed, normalized** format for chronological queries and sorting. If you use `Instant`, verify converters, stored representation, and indexes for your stack.

**Atomicity distinction:** updating fields within a single Order document is a single-document operation. Updating an Order while deducting Stock in another document requires an explicit consistency/transaction plan, even though both are Spring Data entities.

## 8. Defining Repositories and Separating KV from SQL++

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<CustomerDocument, String> {

    List<CustomerDocument> findByEmail(String email);
}
~~~

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByCustomerIdOrderByCreatedAtDesc(
            String customerId);
}
~~~

Spring Data implements most of these methods from the interfaces:

- `customers.findById("customer::c-1001")` is a **document ID lookup**, typically routed through Data Service/KV without a secondary index.
- `customers.findByEmail("an@example.com")` is a **derived query on a JSON attribute**, typically using SQL++ and an index.
- `orders.findByCustomerIdOrderByCreatedAtDesc("c-1001")` finds multiple orders and sorts by timestamp; it requires SQL++ and a matching index.

The order-history method returns `List` to keep syntax concise. In production, **never load unbounded order history**; use pagination/`Pageable` or `LIMIT` queries with a tested continuation strategy. With continuously changing datasets, offset pagination can repeat or skip rows, so consider keyset/cursor pagination with a deterministic tie-breaker.

## 9. Flows UC1–UC3: Creating, Reading, and Searching Customers

### 9.1. Creating a Customer with a New ID

~~~java
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {
    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public CustomerDocument register(String fullName, String email) {
        String id = "customer::" + UUID.randomUUID();

        CustomerDocument customer = new CustomerDocument(
                id, fullName, email, "ACTIVE", "STANDARD");

        return customers.save(customer);
    }

    public Optional<CustomerDocument> findById(String rawCustomerId) {
        return customers.findById("customer::" + rawCustomerId);
    }

    public List<CustomerDocument> searchByEmail(String email) {
        return customers.findByEmail(email);
    }

    public CustomerDocument updateEmail(
            String rawCustomerId, String email) {
        CustomerDocument current = findById(rawCustomerId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Customer not found"));

        current.setEmail(email);
        return customers.save(current);
    }
}
~~~

`register` assigns a random ID to reduce collision risk. Add input validation for email and full name, guard against oversized inputs, and map exceptions cleanly in the Controller. `updateEmail` uses `@Version` to detect optimistic locking conflicts if another request modifies the same document concurrently; never retry by overwriting blindly.

**Email uniqueness is a separate business rule.** `findByEmail` and a regular secondary index **do not automatically guarantee unique emails**. If email must be unique, design race-safe email creation/updates—for example, a normalized email-to-customer-ID mapping document created conditionally alongside appropriate multi-document coordination. Never rely on "query finds no email, then save" to prevent duplicates, because two requests can both pass the query check concurrently.

### 9.2. A Key-Based GET Request

~~~text
GET /customers/c-1001

CustomerController
  -> CustomerService.findById("c-1001")
  -> CustomerRepository.findById("customer::c-1001")
  -> Spring Data mapping -> SDK KV get
  -> Couchbase returns JSON document + metadata
  -> Java CustomerDocument -> HTTP response
~~~

If no document exists, translate to HTTP 404 per API contract; never report database connectivity failures as 404. Also authenticate and authorize the caller for the requested customer ID before returning profile data.

### 9.3. Searching by Email Differs Fundamentally from Key-Based GET

~~~sql
SELECT META(c).id AS documentId, c.fullName, c.email, c.status
FROM `shop`.`crm`.`customers` AS c
WHERE c.email = $email;
~~~

Illustrative index:

~~~sql
CREATE INDEX ix_customers_email
ON `shop`.`crm`.`customers`(email);
~~~

The SQL++ query above illustrates the concept and is **not guaranteed to match verbatim what Spring Data Repository generates**. Spring Data queries may add type/discriminator predicates for mapping. Verify the execution plan with `EXPLAIN`, check selectivity, and test against representative data. Pass email as a **query parameter**, never via string concatenation.

## 10. Flow UC4: Placing an Order from a User Request

This flow links Customer and Order without yet updating inventory. Illustrative request:

~~~http
POST /customers/c-1001/orders
Content-Type: application/json

{
  "items": [
    { "sku": "SKU-A", "quantity": 2 },
    { "sku": "SKU-B", "quantity": 1 }
  ]
}
~~~

The request omits `unitPriceVnd` and `totalVnd` so clients cannot dictate prices. An internal pricing service (omitted from this example) produces `OrderLine` entries with trusted unit prices. Business flow:

~~~mermaid
sequenceDiagram
    participant C as OrderController
    participant S as OrderService
    participant CR as CustomerRepository
    participant PR as PricingGateway
    participant OR as OrderRepository
    participant DB as Couchbase
    C->>S: placeOrder(customerId, item requests)
    S->>CR: findById(customerKey)
    CR->>DB: KV get customer
    DB-->>CR: CustomerDocument
    S->>S: Check existence, ACTIVE status, permissions
    S->>PR: Server-side SKU/quantity pricing
    PR-->>S: Priced OrderLines
    S->>S: Compute total using integer math
    S->>OR: save(new OrderDocument)
    OR->>DB: KV write order
    DB-->>OR: Write result
    S-->>C: Order ID and CREATED status
~~~

### 10.1. Integer Math and Overflow Protection

A utility for computing totals:

~~~java
import java.util.List;

public final class OrderTotals {
    private OrderTotals() {}

    public static long calculate(List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain items");
        }

        long total = 0L;
        for (OrderLine line : lines) {
            if (line == null || line.getSku() == null
                    || line.getSku().isBlank()
                    || line.getQuantity() <= 0
                    || line.getUnitPriceVnd() < 0) {
                throw new IllegalArgumentException("Invalid order line");
            }

            long lineTotal = Math.multiplyExact(
                    (long) line.getQuantity(),
                    line.getUnitPriceVnd());

            total = Math.addExact(total, lineTotal);
        }
        return total;
    }
}
~~~

`Math.multiplyExact` and `Math.addExact` catch `long` overflow with an exception rather than silently producing a corrupted total. The pricing service must guarantee non-negative prices, consistent currencies, discounts, taxes, and fees. In multi-currency systems, sum per currency using appropriate units without mixing currencies.

### 10.2. Order Creation Service

To keep the example concise and focused on persistence, `placeOrder` below accepts a **trusted, pre-priced list of `OrderLine` items**, not unvalidated HTTP payloads directly.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final CustomerRepository customers;
    private final OrderRepository orders;

    public OrderService(CustomerRepository customers,
                        OrderRepository orders) {
        this.customers = customers;
        this.orders = orders;
    }

    public OrderDocument placeOrder(
            String rawCustomerId,
            List<OrderLine> trustedPricedLines) {

        CustomerDocument customer = customers.findById(
                "customer::" + rawCustomerId
        ).orElseThrow(() ->
                new IllegalArgumentException("Customer not found"));

        if (!"ACTIVE".equals(customer.getStatus())) {
            throw new IllegalStateException("Customer is inactive");
        }

        long totalVnd = OrderTotals.calculate(trustedPricedLines);

        OrderDocument order = new OrderDocument(
                "order::" + UUID.randomUUID(),
                rawCustomerId,
                Instant.now().toString(),
                "CREATED",
                "VND",
                List.copyOf(trustedPricedLines),
                totalVnd);

        return orders.save(order);
    }

    public OrderDocument getOrder(String orderId) {
        return orders.findById("order::" + orderId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Order not found"));
    }
}
~~~

**Two limitations of this example:**

1. Observing the customer as `ACTIVE` at read time **does not guarantee** that status remains unchanged at every subsequent moment. If business rules require atomic verification across multiple documents, design an appropriate transaction/conditional check.
2. If a client retries `POST` after a timeout, the code generates a new UUID and **can create duplicate orders**. Production systems should use an **idempotency key** on order creation, store request status, and handle duplicate requests cleanly. Never assume a timed-out request did not write.

Also ensure `trustedPricedLines` is an immutable/defensively copied snapshot per business rules so another component cannot alter quantities or prices after total calculation.

## 11. Flows UC5–UC6: Viewing Order Details and Order History

### 11.1. Viewing Order Details by ID

~~~text
GET /orders/ord-5001
  -> OrderService.getOrder("ord-5001")
  -> OrderRepository.findById("order::ord-5001")
  -> KV get in shop.sales.orders
  -> OrderDocument
~~~

When the order ID is known, **no secondary index is required**. Still, the HTTP layer must verify the caller is authorized to view the order; knowing an ID does not grant permission.

### 11.2. Customer Order History Using SQL++

For a request such as:

~~~text
GET /customers/c-1001/orders?limit=20
~~~

We filter by `customerId` and sort by `createdAt`. Illustrative SQL++:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.createdAt, o.status,
       o.currency, o.totalVnd
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC, META(o).id DESC
LIMIT 20;
~~~

Illustrative starter index:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

Here `customerId` is an **Order body field**, distinct from the metadata ID. This runs through SQL++/Query Service; indexes, pagination, projections, and `ORDER BY` must be verified with `EXPLAIN`. If you also want to optimize sorting with ID as a tie-breaker, inspect the query plan and index capabilities; the index above is only a starting point.

The SQL++ query above projects a subset of fields for a list view; mapping a full `OrderDocument` in Spring Data may require additional fields or metadata. Do not drop a partial projection into `@Query` and assume the mapper always reconstructs `lines` and every field. Returning a dedicated list DTO while fetching details via KV by ID is a clean alternative.

### 11.3. Pagination Rules

- Enforce page limits directly in the query; never load the full history into Java and call `subList`.
- Sorting must be deterministic, using a secondary tie-breaker when multiple orders share the same timestamp.
- `OFFSET`-based pagination is simple, but can degrade at deep offsets and duplicate/skip rows when new orders arrive.
- For large feeds, consider keyset pagination on `createdAt` and ID with an explicit cursor and matching index tests.
- Never allow clients to request unbounded page sizes.

## 12. Flow UC7: Confirming an Order and CAS Conflicts

Suppose an order is in `CREATED` state. Two staff members click "Confirm" simultaneously. Without versioning, the second request can overwrite based on stale state.

~~~text
T0: A reads order::ord-5001 (CAS = V1; status = CREATED)
T1: B reads order::ord-5001 (CAS = V1; status = CREATED)
T2: A sets status = CONFIRMED, save -> succeeds, CAS = V2
T3: B sets status = CONFIRMED, save with V1 -> CAS conflict
~~~

With `@Version`, Spring Data Couchbase detects concurrent changes to the same document. This is **optimistic locking**. CAS itself does not prevent two separate requests from creating two brand-new orders with different IDs; that requires idempotency on order creation.

Update service method example:

~~~java
public OrderDocument confirmOrder(String rawOrderId) {
    OrderDocument order = orders.findById(
            "order::" + rawOrderId
    ).orElseThrow(() ->
            new IllegalArgumentException("Order not found"));

    if (!"CREATED".equals(order.getStatus())) {
        throw new IllegalStateException(
                "Order cannot be confirmed from this state");
    }

    order.setStatus("CONFIRMED");
    return orders.save(order);
}
~~~

Place this method in `OrderService`, which already holds `orders`. When a request hits an optimistic locking exception:

1. If the action requires explicit user confirmation, typically return **HTTP 409 Conflict** or notify the user that the order was modified.
2. If business rules allow retrying, re-read the document, re-evaluate the new state, and reapply the transition; **never retry endlessly with the stale entity**.
3. Avoid placing payment calls or emails inside a retryable block, as retries could duplicate side effects. Decouple with outbox/idempotent consumers where needed.

**An atomic single-document update does not make a multi-document workflow atomic.** Keep CAS distinct from transactions.

## 13. When Are Multi-Document Transactions Needed?

The current model creates one Order document after reading the Customer; if only one Order write occurs, that is a single-document mutation. Yet a real system might require:

~~~text
Place order:
  1. Verify customer is ACTIVE
  2. Deduct stock quantity in Inventory document
  3. Create Order document
  4. Record payment/reservation status
~~~

If a business invariant states "inventory and order must stay consistent or both fail," you cannot simply invoke `inventoryRepository.save` followed by `orderRepository.save` independently and assume automatic rollback.

Couchbase supports multi-document transactions in supported versions, with SDK APIs and Spring Data integrations depending on version and configuration. Before adopting them, clarify:

- Which collections do participating documents belong to?
- Do all relevant reads/writes actually run inside the **transaction context**?
- Which isolation, durability, timeout, and retry policies are required?
- Post-commit timeouts can leave the client unsure of final status; is there an idempotency key to reconcile state?
- Does an external payment API sit outside the database transaction? If so, handle cross-system consistency with idempotency/outbox/saga patterns.

Never assume `@Transactional` on any arbitrary Spring method guarantees a Couchbase transaction if the transaction manager and APIs are not compatibly configured. Likewise, a CAS check never replaces a multi-document transaction.

### 13.1. Workflow Boundary Diagram

~~~mermaid
flowchart TD
    A["Place order request"] --> V["Validate customer and price"]
    V --> T{"Need multi-document atomicity?"}
    T -->|No| O["Save Order document"]
    T -->|Yes| C["Couchbase transaction via supported API"]
    C --> INV["Update inventory + create Order"]
    O --> EV["Record result/response"]
    INV --> EV
    EV --> OUT["External effects via reliable, idempotent mechanism"]
~~~

This is a decision diagram, not a complete transaction implementation; transaction code must be written and tested against your exact SDK/Spring Data versions.

## 14. TTL, Sessions, and Data That Must Not Auto-Expire

**Never set a short default TTL on Customer or Order documents** simply because Couchbase supports expiry. Orders normally need retention per accounting, customer support, and archival policies. TTL is valuable for **login sessions, temporary codes, caches**, or guest carts with explicit lifetimes.

Example SDK KV setting a 30-minute expiry on sessions in `shop.auth.sessions` (illustrating Couchbase Java SDK 3.x API):

~~~java
import java.time.Duration;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

public class SessionGateway {
    private final Collection sessions;

    public SessionGateway(Cluster cluster) {
        sessions = cluster.bucket("shop")
                .scope("auth")
                .collection("sessions");
    }

    public void put(String opaqueSessionId, String rawCustomerId) {
        JsonObject payload = JsonObject.create()
                .put("customerId", rawCustomerId);

        sessions.upsert(
                "session::" + opaqueSessionId,
                payload,
                UpsertOptions.upsertOptions()
                        .expiry(Duration.ofMinutes(30))
        );
    }
}
~~~

- `opaqueSessionId` must be cryptographically random and handled per security policies; never log session tokens.
- `expiry` is document metadata, **distinct from** an application-defined `expiresAt` JSON field.
- Updating a session via another API may preserve or reset expiry depending on options/version; define a clear contract.
- Expiry manages data lifecycle, not a millisecond-accurate job scheduler.

A session merely existing in the database is not enough to authorize access; the application must also validate tokens, device bindings, logout/revocation, and authentication rules.

## 15. Reactive: Adapting the Example Flow for WebFlux

If the application uses Spring MVC and mostly synchronous I/O, synchronous Repositories as shown above are clear and maintainable. If the entire HTTP pipeline runs on WebFlux, choose `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate` to preserve non-blocking I/O.

Reactive repository:

~~~java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {

    Flux<OrderDocument> findByCustomerId(String customerId);
}
~~~

Reactive service for both read paths:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ReactiveOrderReadService {
    private final ReactiveOrderRepository orders;

    public ReactiveOrderReadService(ReactiveOrderRepository orders) {
        this.orders = orders;
    }

    public Mono<OrderDocument> getOrder(String rawOrderId) {
        return orders.findById("order::" + rawOrderId);
    }

    public Flux<OrderDocument> listOrders(String rawCustomerId) {
        return orders.findByCustomerId(rawCustomerId);
    }
}
~~~

In this example, `getOrder` typically reads via KV, while `listOrders` queries by `customerId` with an index. `Flux<OrderDocument>` streams multiple documents; add limits/pagination before exposing large datasets to a UI.

A reactive order-creation pipeline still must **compute server-side pricing, validate the customer, calculate totals, and call `save`**. Never fake non-blocking access with `Mono.just(syncRepository.findById(...))`, as the synchronous call runs before the Publisher is created. Never call `block()` on a WebFlux event loop, and never call `subscribe()` inside a service while dropping errors.

**Reactive does not alter business invariants**: CAS, TTL, transactions, authorization, index policies, and idempotency remain mandatory. It improves thread efficiency under concurrent I/O waits, not query speed when indexes are missing.

## 16. Where Do `CouchbaseTemplate` or Java SDK Fit in This Application?

Repositories cover CRUD and simple queries. Still, you can add a persistence class with `CouchbaseTemplate` for dynamic multi-criteria order filters, or use the Java SDK for specialized KV operations.

| Need | API Option | Things to Remember |
| --- | --- | --- |
| Fetch customer by ID, register customer | `CouchbaseRepository` | KV/document mapping |
| Find customer by email | Repository derived query | SQL++ + index; does not automatically guarantee unique email |
| Filter orders with many dynamic filters | `CouchbaseTemplate` or custom repository | Build explicit queries with proper mapping/projections |
| Read raw document and CAS metadata | Couchbase Java SDK | Must handle JSON schema and SDK exceptions |
| Update part of a document | SDK sub-document API when appropriate | Avoid overwriting other fields; manage CAS and expiry |
| Text search on product descriptions | SDK Search/FTS if product collection exists | Separate Search index; does not replace SQL++ indexes |
| WebFlux I/O pipeline | Reactive Repository/Template/SDK | Control concurrency and backpressure |

Example reading Order JSON directly via the SDK:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public class RawOrderGateway {
    private final Collection orders;

    public RawOrderGateway(Cluster cluster) {
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    public JsonObject getRaw(String rawOrderId) {
        return orders.get("order::" + rawOrderId)
                .contentAsObject();
    }
}
~~~

The SDK returns raw JSON bodies and **does not automatically run Spring Data converters or mapping annotations**. If one code path calls SDK `upsert` with only a few fields, it can accidentally wipe out remaining fields and type metadata required by Spring Data. The two approaches can coexist as long as keyspace, schema, CAS, TTL, durability, mapping, and permissions stay aligned.

## 17. Consistency: Placing an Order and Immediately Querying History

A common source of confusion:

~~~text
T0: orders.save(newOrder) completes
T1: orders.findById(orderId) -> reads via KV
T2: orders.findByCustomerIdOrderByCreatedAtDesc(customerId)
    -> queries via SQL++/secondary index
~~~

The KV path needs no secondary index to locate a document by ID. Meanwhile, SQL++ relies on an index for field queries. Indexes can update asynchronously relative to mutations, so queries under default scan consistency **may temporarily omit the newly created order**.

If the UX requires "orders appear immediately right after checkout," options include:

1. After creating the order, use the `save` result / Order ID directly to render the confirmation screen without immediately depending on the history query.
2. If a list query right after writing is mandatory, choose an appropriate scan consistency such as `request_plus` or mutation-token consistency where supported by your API/version, accepting the added latency.
3. If a brief delay is acceptable, design clear UI messaging or refresh behavior—but never use stale search/index results to make payment or inventory decisions.

Transactions and CAS solve different problems; they do not automatically make every secondary/Search index update synchronously on all read paths.

## 18. HTTP API Contract and Error Handling

A REST API might look like:

| Method + Path | Success | Typical Business Errors |
| --- | --- | --- |
| `POST /customers` | 201 + customer ID | 400 invalid input; 409 if identifier/email rules conflict |
| `GET /customers/{id}` | 200 + customer | 404 not found; 403 forbidden |
| `PATCH /customers/{id}/email` | 200 + updated customer | 404 not found; 409 optimistic locking conflict |
| `GET /customers?email=...` | 200 + matching list | 400 invalid email input |
| `POST /customers/{id}/orders` | 201 + order ID | 400 invalid items; 404/409 on customer; 409 idempotency conflict |
| `GET /orders/{id}` | 200 + order | 404 or 403 |
| `GET /customers/{id}/orders` | 200 + history page | 400 invalid pagination params |
| `POST /orders/{id}/confirm` | 200 + new status | 404; 409 invalid state/CAS conflict |

Distinguish **404 for missing documents** from **503/timeout when the database is unavailable**; never collapse every exception into "not found." Depending on your authorization model, you may intentionally return 404 instead of 403 to avoid leaking resource existence; that is an explicit API security decision.

### 18.1. Technical Failures That Must Be Mapped Clearly

| Issue | Consequence if Ignored | Proper Response |
| --- | --- | --- |
| CAS mismatch | Lost updates or opaque 500 errors | Map to 409 or run a controlled retry |
| Query missing index | Order history fails or stalls | Inspect query plan, indexes, and SQL++ errors |
| Couchbase timeout | Unclear whether write committed | Check idempotency/status before retrying |
| Client-supplied product prices | Tampered order totals | Enforce server-side pricing |
| Deactivated customer | Orders placed against business rules | Validate status and use transactions where needed |
| Accessing another user's order | Data exposure | Enforce authorization in service/API |
| Unbounded history response | Memory spikes and high latency | Enforce limits/pagination at query level |
| Wrong TTL | Sessions live too long or expire prematurely | Standardize expiry per document type |

## 19. Integration Testing and Performance Verification

This lesson does not run a live Couchbase instance. When bringing these examples into a project, provision a cluster/test environment with the right bucket/scope/collection, credentials, and indexes. Testcontainers can be used if supported by your environment and versions; what matters is testing against real Couchbase behavior rather than mocking Repositories and assuming mappings/queries work.

### 19.1. Essential Test Suite

1. **Mapping:** Save Customer and Order with nested lines; read back JSON/entities and verify keys and converters.
2. **CRUD/KV:** Create customer, read valid key, read missing key, delete under proper authorization and business rules.
3. **SQL++:** Search customer by email and list orders by customer ID; verify indexes on the exact scope/collection and projections.
4. **CAS:** Read the same document twice, write one first, and verify the second hits an optimistic locking conflict.
5. **Idempotency:** Resubmit an order request with the same key; ensure only one order is treated as the final result.
6. **Consistency:** Write an Order and test history queries across chosen scan consistency levels.
7. **TTL:** Verify sessions expire per real expiry, and updates do not accidentally alter policy.
8. **Transactions:** When multi-document inventory is added, simulate failure mid-flight and verify commit/rollback or compensation.
9. **Security:** Ensure one customer cannot read another customer's Order by ID.
10. **Load:** Exercise key reads, history queries, CAS conflicts, and timeouts under representative traffic.

### 19.2. Useful Metrics

| Metric | What It Reveals |
| --- | --- |
| KV read/write p95/p99 latency | Latency of key-based operations |
| Query latency, `EXPLAIN`, scans/fetches | Efficiency of SQL++ and indexes |
| CAS conflict rate | Contended documents/aggregates |
| Retries, timeouts, ambiguous results | Load amplification and uncertain write outcomes |
| Query index freshness | Delay before new orders appear in lists |
| Document size, orders per customer | Whether aggregate boundaries and pagination hold up |
| JVM heap/GC and connection usage | Application-side bottlenecks |
| Data/Query/Index Service CPU/resources | Couchbase cluster bottlenecks |

## 20. Practice Exercises and Self-Evaluation

### Exercise A — Order History

User `c-1001` has 10,000 orders. The UI only needs the 20 newest orders.

**Question:** Should you load every Order document with `findByCustomerId` and run `stream().limit(20)` in Java?

**Hint:** No. Query with `WHERE customerId`, `ORDER BY createdAt DESC`, and `LIMIT 20`; use a matching index, deterministic pagination, and bounded data transfer.

### Exercise B — Duplicate Email

Two concurrent requests register the same email. Both call `findByEmail`, see an empty list, and each saves a Customer with a different UUID.

**Question:** Why did two customers end up with the same email?

**Hint:** Lookup-then-insert is not an atomic constraint on email; ordinary secondary indexes do not enforce uniqueness. You need an identifier/conditional creation strategy and concurrent write handling.

### Exercise C — Confirming an Order from Two Tabs

Two staff members both load a `CREATED` order and click confirm. One saves first.

**Question:** What does `@Version` help with, and what should the service do on conflict?

**Hint:** CAS detects concurrent modification on the document. Return 409 or re-read and evaluate the current state; avoid blind retries.

### Exercise D — Adding Inventory

The system now needs to decrement `Inventory` when saving an `Order`.

**Question:** Is calling `inventory.save` followed by `order.save` enough?

**Hint:** No, if both must succeed together. Define multi-document transactions and idempotency; external payments may require outbox/saga patterns.

### Exercise E — Reactive

The application switches to WebFlux and writes `Mono.just(orderRepository.findById(id))`.

**Question:** Is this snippet non-blocking?

**Hint:** No. The synchronous Repository call executes before the Mono is constructed. Use Reactive Repository/Template or isolate blocking calls in a controlled transitional wrapper.

## 21. Implementation Checklist

- [ ] Decided bucket, scope, and collection for Customer, Order, and Session, and provisioned those resources.
- [ ] Document IDs are stable and secret-free; metadata IDs and business fields are kept distinct.
- [ ] Customer and Order are separated into distinct aggregates; order lines are proper snapshots.
- [ ] Java entities map to the right collections; converters and type metadata are compatible.
- [ ] `findById` uses KV; queries by email/customerId have secondary indexes verified with `EXPLAIN`.
- [ ] Prices and totals are validated/computed server-side with overflow-safe integer math.
- [ ] Order placement includes validation, authorization, idempotency keys, and clear error responses.
- [ ] Status updates use CAS/`@Version` with domain-appropriate conflict handling.
- [ ] If multi-document writes must be atomic, transaction APIs and retry semantics are verified.
- [ ] TTL applies only to ephemeral data; Customer/Order follow proper retention policies.
- [ ] Query consistency meets "see newly placed order immediately" requirements on mandatory flows.
- [ ] Reactive APIs (if used) maintain non-blocking pipelines and bounded concurrency.
- [ ] Tested mapping, SQL++, conflicts, TTL, error paths, and representative load.

## 22. Conclusion

The **customer and order management** example demonstrates how Spring Data Couchbase brings together **document mapping**, **Repository**, **CouchbaseTemplate**, and the **Couchbase Java SDK** into an intentional data access layer: use KV when the document ID is known, SQL++ with indexes when searching multiple records, CAS to guard single-document updates, and transactions plus idempotency for multi-document write workflows.

Good design starts with **business rules and access patterns**. By drawing clean Customer/Order boundaries, choosing explicit buckets/scopes/collections, snapshotting trusted prices, and controlling concurrency, TTL, and query consistency, an application gains both Spring productivity and real-world correctness, performance, and operability.
