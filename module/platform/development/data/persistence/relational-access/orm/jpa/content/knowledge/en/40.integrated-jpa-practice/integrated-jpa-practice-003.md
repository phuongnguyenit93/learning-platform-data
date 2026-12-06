# Implementing the Order Creation Use Case in a Single Transaction

A customer clicks **Place Order**. The server must check permissions and the cart, verify that products are on sale, reserve sufficient stock, lock in unit prices, create the order along with each order line, and return the order ID. Even though the user sees only a single button, the database must execute **multiple consistent changes**.

If the Order is saved without its OrderLines, the order has no items. If OrderLines succeed while reserving inventory fails, the system might sell out-of-stock goods. If two buyers simultaneously purchase a product with only one unit left, the stock check must be protected against race conditions. If the HTTP response is lost after commit, a retry must not accidentally create a second order.

The lesson **"Implementing the Order Creation Use Case in a Single Transaction"** belongs to the **Integrated Practice** chapter of the **Data Persistence Relational Access ORM JPA** module. We implement a flow from API to entity, repository, transaction, database, and integration tests using **Java, Spring Boot, Jakarta Persistence, Spring Data JPA, and PostgreSQL**.

End goals of this lesson:

- Create an Order along with valid OrderLines.
- Deduct available quantity from each Product in the **same database transaction**.
- Protect price, tenant, state, and stock invariants.
- Prevent overselling when multiple requests run concurrently.
- Roll back **everything** if any mandatory step fails.
- Distinguish database transactions from payments, emails, and message brokers.
- Verify with integration tests against a real database, including failures and concurrency.
- Handle HTTP timeouts after commit and client retries appropriately.

> **Core Principle:** An Order creation use case must have **one transaction boundary in the application service** encompassing all changes that need to be atomic in the same database. The `@Transactional` annotation only manages the transaction boundary; domain invariants, concurrency control, tenant permissions, and idempotency still require deliberate design.

---

# Part I — Analyzing Requirements Before Writing Code

## 1. Order Creation Scenario

Client sends:

```http
POST /api/orders
Content-Type: application/json

{
  "customerId": "6b9c40cc-38d0-4e4e-93b2-020a8cb40201",
  "items": [
    {
      "productId": "096d4f9a-efc9-4a79-9f7e-43c08e131101",
      "quantity": 2
    },
    {
      "productId": "096d4f9a-efc9-4a79-9f7e-43c08e131102",
      "quantity": 1
    }
  ]
}
```

Suppose:

```text
Customer C1: active=true, tenant=ACME
Product P1: stock=5, price=125000.00, currency=VND
Product P2: stock=4, price=125000.00, currency=VND
```

Expected result after commit:

```text
Order:
    status = PENDING_PAYMENT
    totalAmount = 375000.00
    currency = VND
    customer = C1
    lines = [P1 × 2, P2 × 1]

Product P1:
    availableStock = 3

Product P2:
    availableStock = 3
```

There is no payment charge or automatic email inside this Order creation transaction.

## 2. Why Does Order Start as PENDING_PAYMENT?

Placing an order and collecting payment are **two distinct responsibilities**.

At creation:

```text
Order PENDING_PAYMENT
Stock reserved
Database COMMIT
```

Only afterward can the flow proceed to:

```text
PaymentAttempt CREATED
Gateway charge
Gateway confirms success
Order → PAID
```

JPA `@Transactional` cannot roll back an external payment provider transaction over HTTP if the database transaction fails. Therefore, we do not call a payment gateway inside the order creation transaction.

## 3. Conditions That Must Hold After Commit

| Invariant | How It Is Protected |
|---|---|
| Order has at least one order line | Domain validation |
| Each line has a positive quantity | Input/domain validation + DB CHECK |
| Customer belongs to authenticated tenant | Tenant-scoped query + tenant-aware FK |
| Product belongs to tenant | Tenant-scoped locked query + FK |
| Product is active | Business validation inside transaction |
| Non-negative stock | Pessimistic row locks + domain check + DB CHECK |
| OrderLine price is locked in | Snapshot from locked Product |
| Order total equals sum of lines | Computed in domain from Line snapshots |
| No mixed currencies | Currency check |
| Order/Lines/Stock commit or roll back together | Single DB transaction |
| Not prematurely marked PAID | Initial status PENDING_PAYMENT |

No single JPA annotation protects all of these.

## 4. Invariants and Database Transactions Differ

**Transaction atomicity** ensures changes inside a transaction commit or roll back together. Yet a transaction can still commit invalid data if the code allows negative quantities or trusts client-sent prices as authoritative.

Therefore:

```text
Authorization
+ Input validation
+ Domain invariants
+ Database constraints
+ Concurrency control
+ Transaction boundary
= Safe order creation process
```

## 5. Limits of a Local Transaction

Operations that can share a local transaction within the same database/transaction manager:

- UPDATE Product stock.
- INSERT PurchaseOrder.
- INSERT OrderLine.
- INSERT OutboxEvent.

Operations that **cannot automatically roll back** with the database:

- Payment gateways.
- Email, SMS.
- Another HTTP microservice.
- Object storage.
- Kafka/RabbitMQ publishing.
- Search indexes.

Do not use the phrase "all in one transaction" for both HTTP and SQL without a specifically designed distributed protocol.

## 6. ACID in This Scenario

| ACID | Example |
|---|---|
| Atomicity | No committed Order if reserving any Product fails |
| Consistency | No negative stock, orphaned OrderLine, or wrong total |
| Isolation | Two buyers on the same Product check stock under protected state |
| Durability | After successful commit, Order/Lines/stock persist per DB guarantees |

Isolation is where e-commerce implementations most commonly go wrong.

## 7. Classic Race Condition

Only one unit of a Product remains.

```text
Transaction T1                    Transaction T2
--------------------------------------------------
SELECT stock = 1
                                  SELECT stock = 1
if stock>=1 → true
                                  if stock>=1 → true
Create Order A
                                  Create Order B
Update stock
                                  Update stock
COMMIT
                                  COMMIT
```

Without row locks, optimistic concurrency, or an appropriate atomic conditional UPDATE, both transactions can think they bought the item.

**Opening two transactions** does not automatically make check-then-update safe at every isolation level.

## 8. Chosen Practice Strategy

This lesson uses **pessimistic row locking**:

```java
@Lock(LockModeType.PESSIMISTIC_WRITE)
```

Flow:

1. Open a transaction.
2. Fetch Products using a query with `PESSIMISTIC_WRITE`.
3. Check `availableStock >= quantity` while the Product is locked.
4. Deduct stock on the managed entity.
5. Build Order/Lines.
6. Commit.

Buyers competing for the same Product will wait or time out depending on the DB and lock settings.

## 9. Locking Products in a Fixed Order

Two carts:

```text
Cart A: Product X then Y
Cart B: Product Y then X
```

If each transaction locks in input order, deadlock risk increases.

Normalize to:

```text
Cart A: lock X then Y
Cart B: lock X then Y
```

Sorting Product IDs before acquiring locks establishes a consistent order. This **reduces** deadlocks, though it does not guarantee eliminating every deadlock because triggers, foreign keys, and other writers can still interact.

## 10. Transaction Flow Diagram

```mermaid
flowchart TD
    A[Client creates Order] --> B[Auth tenant + validate request]
    B --> C[BEGIN transaction]
    C --> D[Load Customer in tenant]
    D --> E{Customer usable?}
    E -->|No| R[Throw → rollback]
    E -->|Yes| F[Sort Product IDs]
    F --> G[Lock Product, validate stock/price/currency]
    G --> H{All valid?}
    H -->|No| R
    H -->|Yes| I[Reserve stock]
    I --> J[Build Order + Lines + total]
    J --> K[Persist aggregate]
    K --> L[Flush / commit]
    L -->|Success| M[201 Created]
    L -->|Failure| R
```

---

# Part II — Database Design and Relationships

## 11. Data Model

```mermaid
erDiagram
    CUSTOMER ||--o{ PURCHASE_ORDER : places
    PURCHASE_ORDER ||--|{ ORDER_LINE : contains
    PRODUCT ||--o{ ORDER_LINE : referenced_by
    CUSTOMER {
        uuid id PK
        uuid tenant_id
        boolean active
    }
    PRODUCT {
        uuid id PK
        uuid tenant_id
        string sku
        decimal unit_price
        int available_stock
        bigint version
    }
    PURCHASE_ORDER {
        uuid id PK
        uuid tenant_id
        uuid customer_id
        string status
        decimal total_amount
        bigint version
    }
    ORDER_LINE {
        uuid id PK
        uuid tenant_id
        uuid order_id
        uuid product_id
        int quantity
        decimal unit_price_snapshot
        decimal line_total
    }
```

OrderLine keeps the Product ID and a snapshot of the selling price. Never recalculate historical prices from `Product.currentPrice`.

## 12. PostgreSQL DDL — Customer

```sql
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_customer_tenant_id
        UNIQUE (tenant_id, id)
);
```

The `UNIQUE(tenant_id,id)` key supports composite FKs from Order to enforce tenant alignment.

## 13. PostgreSQL DDL — Product

```sql
CREATE TABLE products (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    currency CHAR(3) NOT NULL,
    unit_price NUMERIC(19,2) NOT NULL,
    available_stock INTEGER NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_product_tenant_id
        UNIQUE (tenant_id,id),
    CONSTRAINT uq_product_tenant_sku
        UNIQUE (tenant_id,sku),
    CONSTRAINT ck_product_stock
        CHECK (available_stock >= 0),
    CONSTRAINT ck_product_price
        CHECK (unit_price >= 0)
);
```

Database CHECK is the last line of defense against negative stock; domain logic provides meaningful errors to users.

## 14. PostgreSQL DDL — Order

```sql
CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    status VARCHAR(32) NOT NULL,
    currency CHAR(3) NOT NULL,
    total_amount NUMERIC(19,2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_order_tenant_id
        UNIQUE (tenant_id,id),
    CONSTRAINT fk_order_customer_tenant
        FOREIGN KEY (tenant_id,customer_id)
        REFERENCES customers (tenant_id,id),
    CONSTRAINT ck_order_total
        CHECK (total_amount >= 0),
    CONSTRAINT ck_order_status
        CHECK (status IN (
            'PENDING_PAYMENT','PAID','CANCELLED','EXPIRED'
        ))
);
```

Order starts as `PENDING_PAYMENT`. Ensuring the Customer belongs to the Order's tenant does not rely solely on a Java check.

## 15. PostgreSQL DDL — OrderLine

```sql
CREATE TABLE order_lines (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    product_id UUID NOT NULL,
    sku_snapshot VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_snapshot NUMERIC(19,2) NOT NULL,
    line_total NUMERIC(19,2) NOT NULL,
    CONSTRAINT fk_line_order_tenant
        FOREIGN KEY (tenant_id,order_id)
        REFERENCES purchase_orders (tenant_id,id),
    CONSTRAINT fk_line_product_tenant
        FOREIGN KEY (tenant_id,product_id)
        REFERENCES products (tenant_id,id),
    CONSTRAINT ck_line_quantity
        CHECK (quantity > 0),
    CONSTRAINT ck_line_price
        CHECK (unit_price_snapshot >= 0),
    CONSTRAINT ck_line_total
        CHECK (line_total >= 0)
);
```

Composite FKs ensure OrderLine cannot reference an Order or Product from another tenant.

## 16. Indexes to Consider

```sql
CREATE INDEX idx_orders_tenant_customer_created
ON purchase_orders (
    tenant_id,customer_id,created_at DESC
);

CREATE INDEX idx_lines_tenant_order
ON order_lines (tenant_id,order_id);
```

A unique constraint may already create an index on `(tenant_id,id)`; do not add duplicate indexes unless query plans prove they are needed.

Indexes help queries but do not replace mandatory tenant filters, locks, and integrity constraints.

## 17. Why Must Unit Price Be Snapshotted?

Current Product:

```text
P1 price=125000.00
```

Create OrderLine:

```text
productId=P1
quantity=2
unitPriceSnapshot=125000.00
lineTotal=250000.00
```

A week later, Product changes price to 149000.00. Order history must still show 250000.00 for the old line.

Therefore store `unitPriceSnapshot`, `skuSnapshot`, and `lineTotal`. Never take `price` from client JSON.

## 18. BigDecimal and Money

```java
BigDecimal lineTotal = unitPrice.multiply(
    BigDecimal.valueOf(quantity)
);
```

Avoid `double` for monetary calculations needing decimal precision. Depending on currency/business rules, define precision, scale, rounding, and maximum total. Never add USD and VND directly without a conversion policy.

## 19. An Order Is an Aggregate Root

Order holds its OrderLines. In the domain layer, rather than letting controllers construct Lines arbitrarily, use:

```java
order.addLine(productId,sku,quantity,price);
```

Order itself:

- Checks that status permits adding a line.
- Creates the Line.
- Links the Line to the Order.
- Adds to the order total.
- Ensures line count > 0 before persisting.

This prevents lines that do not belong to a valid aggregate.

---

# Part III — Entity Mapping

## 20. Customer Entity

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private UUID id;

    @Column(name="tenant_id", nullable=false, updatable=false)
    private UUID tenantId;

    @Column(name="display_name", nullable=false)
    private String displayName;

    @Column(nullable=false)
    private boolean active;

    protected Customer() {}

    public UUID getId() { return id; }
    public UUID getTenantId() { return tenantId; }
    public boolean isActive() { return active; }
}
```

In practice, Customer may also carry customer-level permissions: belonging to the right tenant does not automatically mean every user in the tenant can place orders on behalf of every Customer.

## 21. Product Entity and reserve()

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.UUID;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private UUID id;

    @Column(name="tenant_id", nullable=false, updatable=false)
    private UUID tenantId;

    @Column(nullable=false)
    private String sku;

    @Column(nullable=false)
    private boolean active;

    @Column(nullable=false, length=3)
    private String currency;

    @Column(name="unit_price", nullable=false)
    private BigDecimal unitPrice;

    @Column(name="available_stock", nullable=false)
    private int availableStock;

    @Version
    private Long version;

    protected Product() {}

    public UUID getId() { return id; }
    public UUID getTenantId() { return tenantId; }
    public String getSku() { return sku; }
    public String getCurrency() { return currency; }
    public BigDecimal getUnitPrice() { return unitPrice; }
    public int getAvailableStock() { return availableStock; }

    public void reserve(int quantity) {
        if (!active) {
            throw new ProductUnavailableException(
                "Product cannot be purchased"
            );
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (availableStock < quantity) {
            throw new InsufficientStockException(
                id, availableStock, quantity
            );
        }
        availableStock -= quantity;
    }
}
```

Do not let callers arbitrarily invoke `setAvailableStock(-100)`. Product guards its own inventory row invariants.

## 22. OrderStatus and PurchaseOrder

```java
public enum OrderStatus {
    PENDING_PAYMENT, PAID, CANCELLED, EXPIRED
}
```

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private UUID id;

    @Column(name="tenant_id", nullable=false, updatable=false)
    private UUID tenantId;

    @Column(name="customer_id", nullable=false, updatable=false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable=false)
    private OrderStatus status;

    @Column(nullable=false, length=3)
    private String currency;

    @Column(name="total_amount", nullable=false)
    private BigDecimal totalAmount;

    @Column(name="created_at", nullable=false)
    private Instant createdAt;

    @OneToMany(
        mappedBy="order",
        cascade=CascadeType.PERSIST,
        orphanRemoval=true
    )
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    private Long version;

    protected PurchaseOrder() {}

    private PurchaseOrder(
            UUID id,
            UUID tenantId,
            UUID customerId,
            String currency,
            Instant now) {
        this.id = Objects.requireNonNull(id);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.customerId = Objects.requireNonNull(customerId);
        this.currency = Objects.requireNonNull(currency);
        this.createdAt = Objects.requireNonNull(now);
        this.status = OrderStatus.PENDING_PAYMENT;
        this.totalAmount = new BigDecimal("0.00");
    }

    public static PurchaseOrder start(
            UUID id,
            UUID tenantId,
            UUID customerId,
            String currency,
            Instant now) {
        return new PurchaseOrder(
            id,tenantId,customerId,currency,now
        );
    }

    public void addLine(
            UUID productId,
            String sku,
            int quantity,
            BigDecimal unitPrice) {
        if (status != OrderStatus.PENDING_PAYMENT) {
            throw new IllegalStateException(
                "Cannot add line to this order"
            );
        }
        if (quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid line"
            );
        }

        OrderLine line = new OrderLine(
            UUID.randomUUID(),
            tenantId,
            this,
            productId,
            sku,
            quantity,
            unitPrice
        );
        lines.add(line);
        totalAmount = totalAmount.add(
            line.getLineTotal()
        );
    }

    public void assertReady() {
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Order needs at least one line"
            );
        }
    }

    public UUID getId() { return id; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
    public String getCurrency() { return currency; }
}
```

The calculated result from order lines is the source of truth inside the entity. If coupons, taxes, or shipping exist, place those components into a domain pricing policy rather than letting a controller mutate `totalAmount`.

## 23. OrderLine Entity

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.*;

@Entity
@Table(name="order_lines")
public class OrderLine {
    @Id
    private UUID id;

    @Column(name="tenant_id",nullable=false,updatable=false)
    private UUID tenantId;

    @ManyToOne(fetch=FetchType.LAZY,optional=false)
    @JoinColumn(name="order_id",nullable=false)
    private PurchaseOrder order;

    @Column(name="product_id",nullable=false)
    private UUID productId;

    @Column(name="sku_snapshot",nullable=false)
    private String skuSnapshot;

    @Column(nullable=false)
    private int quantity;

    @Column(name="unit_price_snapshot",nullable=false)
    private BigDecimal unitPriceSnapshot;

    @Column(name="line_total",nullable=false)
    private BigDecimal lineTotal;

    protected OrderLine() {}

    OrderLine(
            UUID id,
            UUID tenantId,
            PurchaseOrder order,
            UUID productId,
            String sku,
            int quantity,
            BigDecimal unitPrice) {
        this.id = Objects.requireNonNull(id);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.order = Objects.requireNonNull(order);
        this.productId = Objects.requireNonNull(productId);
        this.skuSnapshot = Objects.requireNonNull(sku);
        this.quantity = quantity;
        this.unitPriceSnapshot = Objects.requireNonNull(unitPrice);
        this.lineTotal = unitPrice.multiply(
            BigDecimal.valueOf(quantity)
        );
    }

    public BigDecimal getLineTotal() {
        return lineTotal;
    }
}
```

The JPA mapping here uses `order_id` for the association. **Composite tenant-aware FKs** from migrations are the layer enforcing tenant alignment in the database; a single `@JoinColumn` does not replace this constraint.

## 24. Cascade PERSIST and Aggregate Lifecycle

When:

```java
order.addLine(...);
em.persist(order);
```

and `@OneToMany(cascade=PERSIST)` is mapped properly, JPA will persist the new OrderLines.

Notes:

- The Line's parent reference must be set properly.
- Do not call `persist(line)` multiple times unnecessarily.
- Do not split Order and Lines into separate committed transactions.
- `orphanRemoval` has specific lifecycle semantics; do not use it to arbitrarily delete lines from completed orders.
- Order/Line UUIDs are assigned in the application, not dependent on INSERT returning generated IDs.

## 25. What Does @Version Do?

On Product and Order:

```java
@Version
private Long version;
```

JPA can detect stale writes when writers update the same entity under the version protocol.

However:

- In this practice, `PESSIMISTIC_WRITE` is the primary stock protection mechanism.
- `@Version` does not replace row locks when the code chooses a locking strategy.
- Native SQL/bulk JPQL must obey the version protocol if any writers go through those paths.
- Version does not protect Customer/Product tenant scope.
- Version does not prevent duplicate CREATE Orders with different IDs.

---

# Part IV — Input Contract and Cart Normalization

## 26. Request DTO

```java
package com.example.shop.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.*;

public record CreateOrderRequest(
    @NotNull UUID customerId,
    @NotEmpty @Size(max=50)
    List<@Valid CreateOrderItemRequest> items
) {}

public record CreateOrderItemRequest(
    @NotNull UUID productId,
    @Min(1) @Max(1000)
    int quantity
) {}
```

Bean Validation is the front line. The service must still validate because it can be called from a CLI, job, or message consumer without going through a REST controller.

## 27. Application Command DTO

```java
public record CreateOrderCommand(
    UUID customerId,
    List<Item> items
) {
    public record Item(
        UUID productId,
        int quantity
    ) {}
}
```

Separating the HTTP DTO from the application command keeps the domain/application layer independent of transport.

There is no client-supplied `tenantId` field as a source of authority. The server resolves tenant from the authenticated principal/membership.

## 28. Duplicate Product IDs in Cart

A request may send:

```text
Product X × 1
Product X × 2
Product Y × 1
```

There are two valid contracts:

- Reject duplicate Product IDs.
- Merge duplicates into X×3.

This lesson chooses to **merge** and then lock each Product exactly once.

## 29. Normalize to Both Validate and Sort

```java
package com.example.shop.application;

import java.util.*;

public final class CartNormalizer {
    private CartNormalizer() {}

    public static List<CreateOrderCommand.Item> normalize(
            CreateOrderCommand command) {
        if (command == null
                || command.customerId() == null
                || command.items() == null
                || command.items().isEmpty()) {
            throw new InvalidOrderRequestException(
                "Empty or invalid cart"
            );
        }

        if (command.items().size() > 50) {
            throw new InvalidOrderRequestException(
                "Too many request lines"
            );
        }

        TreeMap<UUID,Integer> merged = new TreeMap<>();

        for (CreateOrderCommand.Item item : command.items()) {
            if (item == null
                    || item.productId() == null
                    || item.quantity() <= 0
                    || item.quantity() > 1000) {
                throw new InvalidOrderRequestException(
                    "Invalid item"
                );
            }

            try {
                merged.merge(
                    item.productId(),
                    item.quantity(),
                    Math::addExact
                );
            } catch (ArithmeticException overflow) {
                throw new InvalidOrderRequestException(
                    "Quantity overflow"
                );
            }
        }

        if (merged.size() > 50) {
            throw new InvalidOrderRequestException(
                "Too many products"
            );
        }

        for (Integer qty : merged.values()) {
            if (qty > 1000) {
                throw new InvalidOrderRequestException(
                    "Total quantity per product too large"
                );
            }
        }

        return merged.entrySet().stream()
            .map(e -> new CreateOrderCommand.Item(
                e.getKey(),e.getValue()
            ))
            .toList();
    }
}
```

`TreeMap<UUID,...>` establishes a fixed order before acquiring Product locks. Because duplicate lines are merged, the service never deducts the same Product twice due to repeated input data.

## 30. Never Take Price from Client

A request may spoof:

```json
{
  "productId": "096d4f9a-efc9-4a79-9f7e-43c08e131101",
  "quantity": 2,
  "unitPrice": 1,
  "status": "PAID"
}
```

The server must not use `unitPrice`/`status` to calculate the Order. Unknown fields can be rejected via a strict request schema; if the framework ignores them by default, the business service still relies exclusively on defined trusted fields.

## 31. Cart Limits to Protect Resources

A request creating an Order with 500,000 lines would hold vast row locks and memory, risking denial of service.

Limits to consider:

- Number of items.
- Distinct Products.
- Quantity per line and after merge.
- Total units.
- Total amount.
- Request body bytes.
- Tenant-specific quotas/rate limits.
- Transaction timeout.

The values 50/1000 are examples; production picks limits based on domain and SLA.

---

# Part V — Repositories and Locking

## 32. CustomerRepository

```java
package com.example.shop.persistence;

import com.example.shop.domain.Customer;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.*;

public interface CustomerRepository
        extends JpaRepository<Customer,UUID> {
    Optional<Customer> findByIdAndTenantId(
        UUID id,UUID tenantId
    );
}
```

Do not use `findById(id)` as an authorization check on a shared database without proper DB/provider enforcement.

## 33. ProductRepository

```java
package com.example.shop.persistence;

import com.example.shop.domain.Product;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.*;
import org.springframework.data.repository.query.Param;
import java.util.*;

public interface ProductRepository
        extends JpaRepository<Product,UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query(
        """
        select p from Product p
        where p.id = :id
          and p.tenantId = :tenant
        """
    )
    Optional<Product> findForReservation(
        @Param("id") UUID id,
        @Param("tenant") UUID tenantId
    );
}
```

This method must be called inside an active transaction. If the Product does not exist or belongs to another tenant, no entity is returned.

## 34. What Happens with PESSIMISTIC_WRITE?

On PostgreSQL with a compatible Hibernate/JPA provider, a locking query typically translates to a row-level lock such as `SELECT ... FOR UPDATE`.

Two transactions competing for the same Product:

```text
T1: lock Product X
T2: attempt lock Product X → wait or timeout
T1: reserve → COMMIT
T2: continue → read/check state → reserve or fail
```

Exact SQL and lock timeout semantics depend on the provider/DB. Therefore, concurrency tests must run against the target DB.

## 35. Avoiding Request-Order Locking

If clients send X,Y versus Y,X, two transactions could acquire locks in opposite orders. `CartNormalizer` sorts UUIDs and the service reads each Product in that order.

For many Product IDs, locking can be batched to cut round trips, yet `ORDER BY` in a single SQL query does not guarantee **lock acquisition** order across all DBMSs. When optimizing, test real deadlock behavior.

## 36. OrderRepository

```java
package com.example.shop.persistence;

import com.example.shop.domain.PurchaseOrder;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.*;

public interface OrderRepository
        extends JpaRepository<PurchaseOrder,UUID> {
    Optional<PurchaseOrder> findByIdAndTenantId(
        UUID id,UUID tenantId
    );
}
```

This lesson uses `EntityManager.persist(order)` to demonstrate creating a new entity with a pre-assigned UUID. `JpaRepository.save()` can also be used, though with assigned IDs Spring Data has `isNew`/persist-or-merge logic that must match the mapping.

## 37. Is save(product) Needed When Reducing Stock?

If Product is **managed** in the same persistence context:

```java
Product product = products
    .findForReservation(id,tenant)
    .orElseThrow();

product.reserve(quantity);
```

JPA dirty checking generates the UPDATE at flush/commit. You do not need to call `save(product)` just for a managed entity change to be written.

This differs from detached entities or native/bulk SQL updates.

## 38. Beware of REQUIRES_NEW

If `reserveStock()` uses `REQUIRES_NEW` to commit stock in an independent transaction while the outer Order transaction rolls back, stock may remain permanently reduced.

```text
T_stock: reserve + COMMIT
T_order: persist Order + ERROR + ROLLBACK
→ stock reduced yet Order does not exist
```

Changes that must succeed/fail together **must not commit separately**.

---

# Part VI — Application Service Executing the Entire Use Case

## 39. Result DTO

```java
package com.example.shop.application;

import com.example.shop.domain.OrderStatus;
import java.math.BigDecimal;
import java.util.UUID;

public record OrderCreatedResult(
    UUID orderId,
    OrderStatus status,
    BigDecimal totalAmount,
    String currency
) {}
```

Returning a small DTO prevents the API from leaking the managed entity graph.

## 40. Domain Exceptions

```java
public class InvalidOrderRequestException
        extends RuntimeException {
    public InvalidOrderRequestException(String message) {
        super(message);
    }
}

public class ProductUnavailableException
        extends RuntimeException {
    public ProductUnavailableException(String message) {
        super(message);
    }
}

public class CustomerUnavailableException
        extends RuntimeException {
    public CustomerUnavailableException(String message) {
        super(message);
    }
}
```

```java
public class InsufficientStockException
        extends RuntimeException {
    private final UUID productId;

    public InsufficientStockException(
            UUID productId,
            int available,
            int requested) {
        super("Insufficient stock");
        this.productId = productId;
    }

    public UUID getProductId() {
        return productId;
    }
}
```

These classes are standalone illustrations; adjust packages/imports when integrating into a project. Never return internal SQL stack traces or sensitive inventory details to arbitrary callers.

## 41. Clock Bean

```java
@Configuration
public class ClockConfig {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

Injecting `Clock` lets tests use a fixed time:

```java
Clock.fixed(
    Instant.parse("2026-01-01T09:00:00Z"),
    ZoneOffset.UTC
);
```

## 42. Main Service Code

```java
package com.example.shop.application;

import com.example.shop.domain.*;
import com.example.shop.persistence.*;
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;
import java.util.*;

@Service
public class CreateOrderService {

    private final CustomerRepository customers;
    private final ProductRepository products;
    private final EntityManager em;
    private final Clock clock;

    public CreateOrderService(
            CustomerRepository customers,
            ProductRepository products,
            EntityManager em,
            Clock clock) {
        this.customers = customers;
        this.products = products;
        this.em = em;
        this.clock = clock;
    }

    @Transactional
    public OrderCreatedResult create(
            UUID trustedTenant,
            CreateOrderCommand command) {

        Objects.requireNonNull(trustedTenant);

        // 1. Normalize, merge and sort Product IDs.
        List<CreateOrderCommand.Item> items =
            CartNormalizer.normalize(command);

        // 2. Authoritative Customer lookup.
        Customer customer = customers
            .findByIdAndTenantId(
                command.customerId(),trustedTenant
            )
            .orElseThrow(() ->
                new CustomerUnavailableException(
                    "Customer unavailable"
                )
            );

        if (!customer.isActive()) {
            throw new CustomerUnavailableException(
                "Inactive customer"
            );
        }

        // 3. Create an Order in pending-payment state.
        PurchaseOrder order = PurchaseOrder.start(
            UUID.randomUUID(),
            trustedTenant,
            customer.getId(),
            "VND",
            clock.instant()
        );

        // 4. Each Product row is locked in fixed ID order.
        for (CreateOrderCommand.Item item : items) {
            Product product = products
                .findForReservation(
                    item.productId(),trustedTenant
                )
                .orElseThrow(() ->
                    new ProductUnavailableException(
                        "Product unavailable"
                    )
                );

            if (!order.getCurrency().equals(
                    product.getCurrency()
                )) {
                throw new InvalidOrderRequestException(
                    "Mixed currency cart"
                );
            }

            // Stock check and decrement under row lock.
            product.reserve(item.quantity());

            // Use server-side price and SKU snapshots.
            order.addLine(
                product.getId(),
                product.getSku(),
                item.quantity(),
                product.getUnitPrice()
            );
        }

        order.assertReady();

        // 5. Cascade PERSIST inserts all OrderLines.
        em.persist(order);

        // @Transactional interceptor commits before the
        // external caller sees a successful return.
        return new OrderCreatedResult(
            order.getId(),
            order.getStatus(),
            order.getTotalAmount(),
            order.getCurrency()
        );
    }
}
```

The repositories and classes were defined in earlier sections. This is a reference structure for Spring Boot/Jakarta JPA; a real project needs imports/dependencies and migrations.

## 43. What Does Each Service Step Mean?

| Step | Purpose |
|---|---|
| Normalize | Reject bad input and standardize lock order |
| Lookup Customer | Do not create orders for out-of-tenant/inactive Customers |
| Start Order | Initialize aggregate in PENDING_PAYMENT |
| Lock Product | Protect stock read/decision |
| Check currency | Do not add amounts of different currencies |
| Reserve stock | Apply domain invariant while holding lock |
| AddLine | Store snapshots of price, SKU, quantity, line total |
| Persist Order | Cascade persist OrderLines in the same transaction |
| Commit | Finalize all local DB writes |
| Return DTO | Do not return managed entity |

## 44. Why Persist Order at the End?

This lesson reserves stock and builds the Order in memory first, then persists it.

If the second Product lacks stock:

```text
Product X reserved in managed state
Product Y insufficient
Throw runtime exception
Transaction ROLLBACK
```

Product X's change is uncommitted and rolls back.

The order of `persist()` is not what determines atomicity: even if Order were inserted at the start and the transaction rolled back, the Order INSERT would still have to roll back.

## 45. Returning a DTO Does Not Mean Commit Happened on the Return Line

The Spring transaction interceptor normally:

1. Opens or joins a transaction.
2. Runs the method body.
3. Method body creates the return value.
4. Interceptor flushes/commits the transaction.
5. If commit succeeds, the caller receives the result.
6. If commit fails, the exception propagates.

Thus, the controller receives a successful result from the proxied service after the transaction interceptor finishes successfully.

## 46. Should You Call em.flush()?

You can explicitly call:

```java
em.persist(order);
em.flush();
```

to surface many FK/NOT NULL/UNIQUE violations early.

However:

- Flush **is not commit**.
- The transaction can still roll back.
- Some errors surface only at commit.
- Calling flush repeatedly can reduce batching.
- Assigned UUID Order IDs do not require flush to obtain the ID.

For this practice, letting the transaction interceptor flush/commit is also reasonable.

## 47. Spring AOP Self-Invocation

Wrong:

```java
@Service
public class OrderService {
    public Result create(...) {
        return this.createInTransaction(...);
    }

    @Transactional
    public Result createInTransaction(...) {
        // ...
    }
}
```

In proxy-based Spring transaction management, calling `this.createInTransaction()` can bypass the proxy, rendering the annotation ineffective.

Place `@Transactional` on a public method invoked via a Spring-managed bean, as in `CreateOrderService.create()`.

## 48. Runtime vs. Checked Exceptions

Spring `@Transactional` rolls back by default on `RuntimeException` or `Error` in common setups.

Checked exceptions need `rollbackFor` if rollback is desired:

```java
@Transactional(rollbackFor = OrderCheckedException.class)
```

In this lesson, domain failures are modeled with RuntimeException. Never swallow exceptions to force a commit to proceed.

## 49. Do Not Catch Errors to Ignore Them

Wrong:

```java
@Transactional
void create() {
    try {
        product.reserve(qty);
    } catch (InsufficientStockException ex) {
        log.warn("Not enough stock",ex);
    }
    em.persist(order); // Could create an invalid order.
}
```

Right: mandatory rollback failures must propagate or mark rollback-only and terminate the flow per the business contract.

If a persistence/flush failure marks the transaction rollback-only, `em.clear()` cannot rescue that transaction.

---

# Part VII — REST Controller and Error Handling

## 50. Controller Creates Command and Calls Service

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final CreateOrderService service;
    private final TenantAuthorization auth;

    public OrderController(
            CreateOrderService service,
            TenantAuthorization auth) {
        this.service=service;
        this.auth=auth;
    }

    @PostMapping
    public ResponseEntity<OrderCreatedResult> create(
            @Valid @RequestBody CreateOrderRequest request,
            Authentication principal) {

        UUID tenantId = auth
            .requireAuthorizedTenant(principal);

        CreateOrderCommand command =
            new CreateOrderCommand(
                request.customerId(),
                request.items().stream()
                    .map(item ->
                        new CreateOrderCommand.Item(
                            item.productId(),
                            item.quantity()
                        )
                    )
                    .toList()
            );

        OrderCreatedResult result =
            service.create(tenantId,command);

        return ResponseEntity.created(
            URI.create("/api/orders/" + result.orderId())
        ).body(result);
    }
}
```

`TenantAuthorization` is an application-implemented abstraction that checks identity, tenant membership, and operation permissions. Do not treat a raw `X-Tenant-Id` header as proof of permission.

## 51. Successful Response

```http
HTTP/1.1 201 Created
Location: /api/orders/726a0a28-2b21-4d4a-ae1b-7a6cb43068df
Content-Type: application/json

{
  "orderId": "726a0a28-2b21-4d4a-ae1b-7a6cb43068df",
  "status": "PENDING_PAYMENT",
  "totalAmount": 375000.00,
  "currency": "VND"
}
```

Do not return a managed Order entity; the DTO already carries everything the UI needs.

## 52. Suggested Error Mapping

| Situation | HTTP |
|---|---|
| Invalid request/quantity | 400 Bad Request |
| Customer/Product not in tenant scope | 404 or 403 per policy |
| Customer inactive | 409/422 per API contract |
| Product inactive | 409/422 |
| Stock insufficient | 409 Conflict |
| Mixed currencies | 422 or 400 |
| Lock timeout/deadlock after retry exhaustion | Controlled error, possibly 503 |
| Database unavailable | 503 Service Unavailable |
| Unexpected server failure | 500, no DB stack trace exposed |

Codes can be adjusted per API contract; JPA does not mandate a single HTTP code.

## 53. Exception Handler

```java
@RestControllerAdvice
public class OrderApiErrors {

    @ExceptionHandler(InsufficientStockException.class)
    public ResponseEntity<ProblemDetail> stock(
            InsufficientStockException ex) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setTitle("Insufficient stock");
        problem.setDetail(
            "Requested quantity is unavailable"
        );
        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .body(problem);
    }

    @ExceptionHandler(InvalidOrderRequestException.class)
    public ResponseEntity<ProblemDetail> invalid(
            InvalidOrderRequestException ex) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Invalid order request");
        problem.setDetail(ex.getMessage());
        return ResponseEntity.badRequest().body(problem);
    }
}
```

Production needs additional handlers for validation, missing/inactive product/customer, persistence infrastructure, and lock errors. Log enough details for investigation without returning SQL or private data to clients.

---

# Part VIII — Analyzing Rollback Paths

## 54. Case A: All Valid

Initially:

```text
P1 stock=5, price=125000.00
P2 stock=4, price=125000.00
```

Client buys P1×2 and P2×1. After commit:

```text
P1 stock=3
P2 stock=3
Order status=PENDING_PAYMENT
Order total=375000.00
OrderLines count=2
```

This is the happy path, but it must not be the only test.

## 55. Case B: Second Product Lacks Stock

```text
P1 stock=5
P2 stock=0
```

Inside transaction:

```text
BEGIN
    lock P1
    P1.reserve(2) → managed value 3
    lock P2
    P2.reserve(1) → InsufficientStockException
ROLLBACK
```

After rollback:

```text
P1 stock=5
P2 stock=0
Order not created
OrderLines not created
```

This is the decisive case proving **atomic rollback**, because one Product was already mutated in memory before the failure.

## 56. Case C: Inactive Customer

The service reads Customer by tenant and finds `active=false`.

The exception occurs before locking/deducting stock. No Order is created. If Customer BETA exists while the request comes from tenant ACME, the repository must treat it as no valid Customer in scope.

## 57. Case D: FK Constraint Fails at Flush

A programming/migration bug makes an OrderLine point to a Product/Order of a different tenant. The DB composite FK rejects it.

```text
BEGIN
    UPDATE Products
    INSERT Order
    INSERT OrderLine
    FLUSH → FK violation
ROLLBACK
```

All DB writes in the transaction must roll back. JPA may throw the exception at flush/commit, not necessarily right at `persist()`.

## 58. Case E: Failure After em.persist()

```java
em.persist(order);
throw new IllegalStateException(
    "Simulated failure"
);
```

If the exception propagates past the transactional boundary and the transaction rolls back, Order/Lines/stock are all uncommitted, even if entity instances already had IDs in memory.

Having a Java object does not prove a database row exists after rollback.

## 59. Case F: Error at COMMIT

A transaction can fail at commit due to deferred constraints, deadlocks/serialization, or infrastructure failure.

Distinguish two situations:

- **Clear rollback:** DB rejects and the transaction is rolled back.
- **Indeterminate outcome:** connection drops while sending COMMIT or ACK is lost; DB may have committed without the client knowing.

The second case requires idempotency/reconciliation before retrying the order creation command.

## 60. Case G: HTTP Response Lost After Commit

```text
Order COMMIT succeeds
Server sends HTTP 201
Network loses response
Client retries
```

If the retry generates a new Order UUID without an idempotency key, two transactionally valid Orders can be created for the same business intent.

**Atomicity does not replace idempotency.**

---

# Part IX — Integration Testing at the Right Transaction Boundary

## 61. Why Not Just Mock Repositories?

Mock tests can confirm the service calls `reserve()` and `persist()`, yet fail to prove:

- Hibernate cascade PERSIST works properly.
- Foreign keys/checks work properly.
- Locks actually serialize stock contention.
- Dirty checking updates Product.
- Stock rolls back after failure.
- Commit-time exceptions.
- `@Version` conflicts.
- PostgreSQL lock behavior.

Integration tests running a real JPA provider and database are required.

## 62. PostgreSQL/Testcontainers Environment

Skeleton example:

```java
@Testcontainers
@SpringBootTest
@AutoConfigureTestDatabase(
    replace=AutoConfigureTestDatabase.Replace.NONE
)
class CreateOrderIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired
    CreateOrderService service;

    @Autowired
    JdbcTemplate jdbc;

    // Fixtures and tests...
}
```

Appropriate dependencies/imports and migrations are needed. Pin the PostgreSQL version to match production. Do not treat H2 as sufficient proof of another DB's row locks, deadlocks, or foreign keys.

## 63. Do Not Wrap Tests in an Outer Transaction When Asserting Commit

With a test:

```java
@Transactional
@Test
void createsOrder() {
    service.create(...);
}
```

the service can **join the test transaction**, and the test framework rolls it back at the end. That fails to test the service commit boundary as in production.

When verifying post-commit state:

- Do not put outer `@Transactional` on the test.
- Seed fixtures in a committed transaction.
- Call the service via the Spring-managed proxy.
- Re-read DB state after the call.
- Clean up fixtures independently.
- For concurrent tests, each thread has its own transaction.

## 64. Purposeful Fixtures

```text
Tenant ACME:
  Customer C1 active=true
  Product P1 stock=5 price=125000
  Product P2 stock=4 price=125000
  Product P3 stock=0
  Product P4 active=false

Tenant BETA:
  Customer C2 active=true
  Product P5 stock=100
```

The dataset needs enough counterexamples to catch wrong tenant, insufficient stock, inactive product, duplicate lines, and total calculation bugs.

## 65. Testing Successful Order Creation

Pseudo-test:

```java
@Test
void createsOrderLinesAndReservesStock() {
    OrderCreatedResult result =
        service.create(
            acmeTenant,
            command(
                customerC1,
                item(productP1,2),
                item(productP2,1)
            )
        );

    assertEquals(
        OrderStatus.PENDING_PAYMENT,
        result.status()
    );

    assertMoneyEquals(
        "375000.00",result.totalAmount()
    );

    assertEquals(3,stockOf(productP1));
    assertEquals(3,stockOf(productP2));
    assertEquals(2,countLines(result.orderId()));
    assertEquals(1,countOrder(result.orderId()));
}
```

Helpers represent fixture utilities. Assert all DB effects, not just a non-null Order ID.

## 66. Testing Rollback When the Second Product Lacks Stock

```java
@Test
void rollsBackFirstReservationWhenSecondFails() {
    setStock(productP1,5);
    setStock(productP2,0);

    long beforeOrders=countOrders(acmeTenant);
    long beforeLines=countLines(acmeTenant);

    assertThrows(
        InsufficientStockException.class,
        () -> service.create(
            acmeTenant,
            command(
                customerC1,
                item(productP1,2),
                item(productP2,1)
            )
        )
    );

    assertEquals(5,stockOf(productP1));
    assertEquals(0,stockOf(productP2));
    assertEquals(beforeOrders,countOrders(acmeTenant));
    assertEquals(beforeLines,countLines(acmeTenant));
}
```

Note: UUID Product IDs determine lock order. To truly test "second Product fails", fixtures must ensure P1 sorts before P2.

## 67. Testing Cross-Tenant Customer/Product

Have an ACME client send a Customer ID or Product ID belonging to BETA.

Expected:

- No new Order.
- No new OrderLine.
- BETA stock unchanged.
- Response leaks no information from the other tenant.
- Query is scoped to the authenticated tenant.

Do not rely on hard-to-guess UUIDs as an access-control mechanism.

## 68. Testing Inactive Product

Seed P4 `active=false` with sufficient stock.

Expected: `ProductUnavailableException`, entire transaction rolls back.

`Product.reserve()` checks active inside the domain after the locked Product is loaded.

## 69. Testing Duplicate Product ID

Command:

```text
P1 × 1
P1 × 2
```

Expected:

- One OrderLine P1 quantity=3.
- P1 stock decreased by 3.
- Total = 3 × authoritative Product price.
- No out-of-contract duplicate OrderLine.

This tests `CartNormalizer` and transaction handling together.

## 70. Testing Price Snapshot

After committing an Order with P1 price=125000:

1. Change `Product.price` to 140000 in another transaction.
2. Query the old OrderLine.
3. Assert `unitPriceSnapshot=125000`.
4. Assert `lineTotal` is unchanged.
5. Assert Order total is unchanged.

Historical prices are not derived fields from `Product.currentPrice`.

## 71. Concurrency Test: Stock Equals One

Two threads simultaneously create an order for P1×1 when stock=1.

Expected:

- One attempt creates an Order successfully.
- The other attempt fails to create an Order due to stock conflict or receives a lock timeout per policy.
- Final stock=0.
- Exactly one Order committed.
- No negative stock.
- No OrderLine from the failed attempt.

## 72. Coordinating the Concurrency Test

```java
ExecutorService pool =
    Executors.newFixedThreadPool(2);

CountDownLatch start = new CountDownLatch(1);

Callable<Object> attempt = () -> {
    start.await();
    try {
        return service.create(
            acmeTenant,
            command(customerC1,item(productP1,1))
        );
    } catch (InsufficientStockException ex) {
        return ex;
    }
};

Future<Object> a=pool.submit(attempt);
Future<Object> b=pool.submit(attempt);

start.countDown();

Object r1=a.get(10,TimeUnit.SECONDS);
Object r2=b.get(10,TimeUnit.SECONDS);

pool.shutdown();
```

This is a skeleton, not a complete test:

- Seed stock=1 already committed.
- Call the service via the Spring proxy.
- Each thread uses its own transaction/persistence context.
- Add `try/finally` cleanup, timeouts, and assertions.
- If a lock timeout occurs instead of InsufficientStock, handle it per documented policy.
- Never share one EntityManager across threads.

## 73. Why Is Thread.sleep() Not Enough?

A concurrency test using:

```java
Thread.sleep(100);
```

hoping two operations overlap depends heavily on the scheduler/CPU.

Use barriers/latches, test hooks when needed, and assert committed invariants. When proving lock ordering, use DB instrumentation/traces in a test environment.

## 74. Testing DB Constraints with Direct SQL

To prove the DB protects integrity, attempt an invalid INSERT:

```sql
INSERT INTO order_lines (
    id,tenant_id,order_id,product_id,
    sku_snapshot,quantity,unit_price_snapshot,line_total
)
VALUES (
    :id,:acme_tenant,:beta_order,:acme_product,
    'SKU',1,100.00,100.00
);
```

The composite FK must block an ACME OrderLine referencing a BETA Order.

Similarly test `stock<0` and `quantity<=0`. Test against real schema migrations, not just JPA annotations.

## 75. Testing Commit-Time Failures

Some errors appear at `flush()/commit()`, not immediately at `em.persist()`.

You must test the real transaction boundary when verifying:

- Deferred constraints.
- Rollback-only markers.
- After-commit outbox/event semantics.
- Outer transaction interceptor errors.
- Reading state in a new transaction.

`@DataJpaTest` rolling back after every test by default may miss service commit-time behaviors.

---

# Part X — Alternative Concurrency Strategies

## 76. Atomic Conditional UPDATE

An alternative to pessimistic loading:

```sql
UPDATE products
SET available_stock = available_stock - :qty,
    version = version + 1
WHERE id = :product_id
  AND tenant_id = :tenant_id
  AND active = TRUE
  AND available_stock >= :qty;
```

Check affected row count:

- 1: reserved within the transaction.
- 0: not found/invalid/insufficient stock.

Using the condition `stock >= quantity` inside the UPDATE lets the DB protect stock atomically.

## 77. Why Not Mix Two Strategies Arbitrarily?

If you already called:

```java
product.reserve(qty);
```

and also executed:

```sql
UPDATE products SET available_stock = available_stock - :qty
```

stock could be deducted **twice**.

Choose one authoritative write path and document the convention for all writers.

## 78. Atomic UPDATE and Locked-In Price

If you use an atomic decrement and then fetch Product price in a separate query, the price could change in between.

Design explicitly:

- Lock/read with the authoritative price version.
- Use vendor features like `UPDATE ... RETURNING` if appropriate.
- Lock in price from a price-list version/effective time.
- Or keep the pessimistic Product lock as in this practice.

Safe stock deduction **does not automatically make price snapshots consistent**.

## 79. Optimistic Locking

Another option:

1. Load Product with `@Version`.
2. Check stock.
3. Reserve.
4. Flush UPDATE with version predicate.
5. On conflict, roll back the entire transaction.
6. Retry in a new transaction if business state remains valid.

Never retry inside a transaction marked rollback-only. Under high contention, many retries can raise latency; row locks or atomic UPDATEs may be more suitable.

## 80. Lock Timeouts and Deadlocks

Lock waits, lock timeouts, and deadlocks can occur in production.

Policies need:

- Explicit timeouts.
- Bounded attempts.
- Exponential backoff/jitter if retrying is safe.
- A new transaction per attempt.
- Re-reading Product/Customer/business state.
- Never sleeping inside a transaction holding locks.
- Metrics for lock waits/deadlocks.

Do not make every exception retryable; invalid requests or insufficient stock are not fixed by endless backoff.

---

# Part XI — Idempotency for HTTP Retries

## 81. Atomic Transactions Do Not Prevent Duplicate Intent

Two transactions creating two different Order UUIDs can both be database-valid and business-valid if stock suffices.

If the client resends the same action due to a timeout, two Orders can still be created unintentionally.

## 82. Idempotency-Key

The API can accept:

```http
POST /api/orders
Idempotency-Key: 8956b0b2-a6cc-42c4-b1dd-6b707f4d8bcb
```

Rules:

- Same logical intent → keep the same key on retry.
- New purchase intent → new key.
- Scope keys by tenant/operation.
- Same key + different request hash → reject.
- Keys do not replace authentication/authorization.
- Retention long enough for the retry policy.

## 83. Using a Unique Operation Record

```sql
CREATE TABLE idempotency_operations (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    operation_type VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    order_id UUID,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_operation UNIQUE (
        tenant_id,operation_type,idempotency_key
    )
);
```

Do not use check-then-insert in Java as the sole deduplication mechanism because two concurrent requests can both see the key as absent. DB UNIQUE/atomic claim is required.

## 84. Recording the Operation in the Same Transaction

When effects are all inside the same database:

```text
BEGIN
    Register operation K (UNIQUE)
    Lock Products
    Reserve stocks
    Persist Order + Lines
    Mark K SUCCEEDED + orderId
COMMIT
```

If the HTTP response is lost after commit, a retry with the same K can replay the committed result instead of creating a new Order.

## 85. Duplicate Unique Key Must Be Handled After Rollback

If a duplicate INSERT triggers a constraint violation, a PostgreSQL transaction may enter an aborted state. Do not catch the exception and continue querying with that EntityManager/transaction.

Roll back the failed transaction, then read the existing operation in a new transaction or use a database-specific atomic upsert with a clear contract.

## 86. Pending Does Not Mean Succeeded

Idempotency states can include:

```text
RECEIVED
IN_PROGRESS
SUCCEEDED
FAILED_FINAL
NEEDS_RECONCILIATION
```

On a duplicate request:

- SUCCEEDED → replay result.
- IN_PROGRESS → pending/202 or bounded wait.
- Same key/different payload → conflict.
- Unknown commit outcome → query authoritative operation state.
- FAILED_FINAL → replay terminal outcome per policy.

Never assume "key exists means the Order finished creating".

---

# Part XII — Payments and Outbox

## 87. Do Not Call the Payment Gateway Inside the Order Creation Transaction

Wrong:

```java
@Transactional
public void createAndCharge(...) {
    reserveProducts();
    em.persist(order);
    gateway.charge(cardToken,amount);
}
```

If the gateway charge succeeds yet DB commit fails, money has been collected while no Order exists.

HTTP calls do not roll back with JPA transactions.

## 88. Two Transactions and a Worker

```text
T1:
    Order PENDING_PAYMENT
    Reserve stock
    Outbox PaymentRequested
    COMMIT

Worker:
    Call gateway with stable provider key
    Reconcile unknown timeout result

T2:
    Record PaymentSucceeded
    Order PAID
    Outbox OrderPaid
    COMMIT
```

T1 and T2 are **two local transactions** coordinated by a state machine/saga, not an assumed distributed ACID transaction.

## 89. Outbox Schema

```sql
CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);
```

In T1:

```java
em.persist(order);
em.persist(
    OutboxEvent.orderCreated(
        tenantId,order.getId(),clock.instant()
    )
);
```

`OutboxEvent.orderCreated` is an illustrative factory. Appropriate mapping and payload serialization are required.

Order + Stock + Outbox commit or roll back together. The publisher only reads committed outbox rows.

## 90. Outbox Does Not Guarantee Exactly-Once Delivery

A publisher may:

```text
Publish event successfully
Crash before marking published
Restart and publish again
```

Consumers must deduplicate by event ID/business operation and apply state transition guards. At-least-once delivery is the pragmatic model.

## 91. Email After Commit Still Has a Failure Window

An after-commit callback will not send an email before rollback, yet the process can crash after commit and before the callback runs.

If email/notifications require durable retries, use an outbox/queue. If occasional notification loss is acceptable per product policy, an after-commit hook is simpler, but the trade-off must be explicit.

## 92. Cancelling an Order Is a New Compensation

An Order already committed goes unpaid and expires. You cannot roll back the past transaction that created the Order.

Create a new command:

```text
BEGIN
    Lock Order and verify PENDING_PAYMENT
    Transition to EXPIRED
    Restore reserved stock exactly once
    Write outbox
COMMIT
```

Compensation needs idempotency/locking so two workers do not restore stock twice.

---

# Part XIII — Security and Operations

## 93. Tenant Must Be Resolved from Identity

A `tenantId` header/body is untrusted input.

The server must:

1. Authenticate the principal.
2. Validate tenant membership and role.
3. Resolve the allowed selected tenant.
4. Pass the trusted tenant to the application service.
5. Scope all Customer/Product/Order queries by tenant.

Tenant equality alone may not suffice to authorize buying on behalf of a specific Customer; add object-level policies when needed.

## 94. Do Not Leak Cross-Tenant Data via Errors

When a Product ID belongs to tenant BETA yet the caller is ACME, the API can return not-found per policy instead of revealing the BETA Product's name, price, or stock.

Never return database constraint details, SQL, account data, or stack traces to clients.

## 95. Cache Is Not Authoritative Stock

The UI may read cached stock=5, yet by the time the Order is created, stock may be 0.

The transaction must check authoritative DB state using the chosen concurrency strategy. Caches only provide availability hints/snapshots unless a dedicated reservation contract exists.

## 96. Structured Logs

Recommended log fields:

```json
{
  "operation": "CreateOrder",
  "tenant": "ACME",
  "requestId": "req-123",
  "orderId": "726a0a28-2b21-4d4a-ae1b-7a6cb43068df",
  "result": "COMMITTED"
}
```

Never log "COMMITTED" right upon calling `persist()` before the transaction completes. Avoid logging card tokens, full PII, or raw sensitive payloads.

## 97. Useful Metrics

- Order creation success/failure counts.
- Business rejections: stock, inactive product, invalid customer.
- Lock wait timeouts/deadlocks.
- Transaction duration p50/p95.
- Database errors.
- Retry budget exhaustion.
- Idempotency duplicate hit rate.
- Outbox publish lag.
- PENDING_PAYMENT Order age.
- Compensation stock restoration failures.

Distinguish out-of-stock (domain conflict) from database outage (system incident).

---

# Part XIV — Advanced Scenarios

## 98. Reservation Model Instead of Deducting Stock Immediately

This lesson uses:

```text
Product.availableStock -= quantity
```

Another project may use:

```text
InventoryOnHand
InventoryReserved
InventoryAvailable = OnHand - Reserved
Reservation(orderId,productId,qty,expiresAt)
```

When a PENDING_PAYMENT Order expires, a worker idempotently cancels the reservation. This model tracks holds/expirations better, though it is more complex. If Order and Reservations share the same database, they can still commit atomically in T1.

## 99. Discounts/Coupons

When applying discount codes:

- Validate the coupon belongs to the right tenant/campaign.
- Check remaining uses via lock/atomic update.
- Compute discount against authoritative prices.
- Store a discount snapshot.
- Commit coupon redemption along with the Order.
- Roll back coupon usage if Order creation fails.

A coupon service in a separate database requires a saga/reservation contract.

## 100. Shipping/Tax from an External Provider

Do not hold Product locks while waiting tens of seconds for an external shipping quote.

You can fetch a quote beforehand, receive a quote token/expiry, and validate the quote is still valid when creating the Order. If the external provider is the final pricing source, an explicit consistency/compensation strategy is needed.

## 101. Multi-Warehouse Inventory

Stock may live in `InventoryStock(productId,warehouseId)` rather than on Product.

Lock/reserve **authoritative inventory rows**, not just the Product header. Across multiple warehouses, lock by fixed composite key order and decide allocation ahead of or cleanly inside the transaction.

## 102. Bundles and Child Products

A bundle contains multiple components sharing inventory with standalone Products. Normalize into a single set of stock requirements per Product ID before locking to avoid selling the same unit twice via bundle and direct SKU.

## 103. Price Changes During Checkout

In the demo, the Product row lock protects price/stock sitting on the same Product row when all writers obey DB lock semantics.

If prices live in a separate price-list table/service, locking only Product **does not protect external prices**. You need a pricing version/effective-date policy or locks on the pricing source.

## 104. Read Replicas and Stock Decisions

Catalog/search can read from replicas. When reserving stock, however, always check the authoritative write database (or inventory service) per the transaction contract.

Never rely on stale replica stock to guarantee availability.

## 105. When Long-Running Checkout Is Needed

If checkout involves OTP, payment redirects, or multi-step user confirmation, do not keep a database transaction open across the workflow.

Switch to an Order/Reservation state machine, short transactions per state transition, expiration/compensation, and idempotency.

---

# Part XV — Practice Questions

## 106. Exercise 1: Successful Order Creation

P1 stock=5, price 100; P2 stock=3, price 50. Cart P1×2, P2×1.

**Result:** P1 stock=3, P2 stock=2, Order total=250, two Lines, PENDING_PAYMENT. All commit in a single transaction.

## 107. Exercise 2: Second Product Lacks Stock

P1 sufficient, P2 stock=0; service already reserved P1.

**Result:** Entire transaction rolls back; P1 stock is not reduced on commit; Order/Lines do not exist.

## 108. Exercise 3: Two Requests with stock=1

Two buyers simultaneously purchase one unit.

**Result:** Only one Order succeeds; the other attempt receives out-of-stock or lock timeout per contract. No negative stock.

## 109. Exercise 4: Duplicate Lines

Cart sends P1×1 and P1×3.

**Result:** Under the merge contract, creates P1×4, stock drops by 4, and one Line is created. Validate max quantity after merging.

## 110. Exercise 5: Self-Invocation

A bean calls `this.createTransactional()` annotated with `@Transactional`.

**Result:** Can bypass the Spring proxy. Call the public method across a Spring-managed bean boundary.

## 111. Exercise 6: REQUIRES_NEW for Stock

Stock commits via REQUIRES_NEW, while the outer Order transaction fails.

**Result:** Partial commit. Move the stock update back into the same transaction when atomicity is required.

## 112. Exercise 7: em.flush() Followed by Exception

Order INSERT already flushed, yet transaction has not committed, then throws RuntimeException.

**Result:** Rollback; DB keeps no committed Order. Flush is not commit.

## 113. Exercise 8: Client Sends price=1

Product database price=125000.

**Result:** Trust only authoritative price inside the transaction and store a snapshot. Reject/ignore untrusted price input.

## 114. Exercise 9: Wrong-Tenant Product

Customer ACME, Product BETA.

**Result:** Tenant-scoped query returns no Product; nothing is reserved; tenant-aware DB FK blocks cross-tenant Lines if code has a bug.

## 115. Exercise 10: Sending Email Before Commit

Email succeeds, DB rolls back.

**Result:** Email cannot automatically roll back with JPA. Use transactional outbox/after-commit based on durability requirements.

## 116. Exercise 11: Timeout After Commit

Order commits, yet HTTP response is lost and client retries.

**Result:** Reuse idempotency key and replay the existing Order; never blindly create a new Order.

## 117. Exercise 12: Two Currencies

Cart has USD and VND.

**Result:** Reject mixed currencies or use a conversion policy with explicit exchange-rate/currency snapshots; never add BigDecimals directly.

## 118. Exercise 13: Returning Stock After Payment Timeout

PENDING_PAYMENT Order expires.

**Result:** A new compensation transaction changes state and restores stock exactly once, rather than rolling back the already committed Order creation transaction.

## 119. Exercise 14: Native SQL Modifying Stock

An external writer updates stock directly without updating `@Version`.

**Result:** Can break JPA's version protocol. Keep atomic predicates/version updates and cache handling consistent.

## 120. Exercise 15: Test Asserts Only Order ID

Test passes when service returns UUID without checking stock/Lines.

**Result:** Does not prove the transaction is right. Assert Order, Lines, snapshots, stock, and rollback cases against committed database state.

---

# Part XVI — Troubleshooting Table

## 121. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Order exists without Lines | Cascade/mapping/transaction error | Aggregate persist + FK + integration test |
| Stock drops even though Order fails | Partial transaction/REQUIRES_NEW | Share the same transaction |
| Two Orders sell the last unit | Un-locked read/check | Pessimistic lock/atomic update |
| Negative stock | Missing domain guard or DB CHECK | Stock check + lock + DB CHECK |
| OrderLine price changes when Product price changes | No snapshot | Store unitPriceSnapshot |
| Client can order at price 1 | Trusting request price | Server-side pricing |
| Wrong currency total | Adding different currencies | Currency policy |
| Duplicate Product deducted twice | Un-normalized cart | Merge/reject duplicate IDs |
| Deadlock | Inconsistent lock order | Sort Product IDs, safe retries |
| Lock timeout | Transaction holds locks too long | Short transactions, no HTTP inside tx |
| Cross-tenant Product used | Query by ID alone | Tenant predicate + composite FK |
| `@Transactional` does not run | Self-invocation/proxy bypass | Public service proxy boundary |
| Stock commits early | REQUIRES_NEW | Do not split atomic writes |
| `flush()` succeeds yet Order disappears | Rollback after flush | Distinguish flush/commit |
| Exception swallowed, Order still commits | Catch/continue | Propagate rollback-worthy failures |
| Commit fails yet client gets success | Bypassed transaction interceptor boundary | Call proxied service and handle commit errors |
| Test misses rollback | Reading stale managed entity | Read state via fresh context |
| Service test always rolls back | Outer test `@Transactional` | Integration test at commit boundary |
| Native stock update skips version | Inconsistent concurrency protocol | Maintain version/CAS |
| Email sent despite DB rollback | External effect inside tx | Outbox/after-commit |
| Duplicate Orders on retry | No idempotency key | UNIQUE operation record + replay |
| Duplicate payment charges | Gateway retry with new key | Stable provider key + reconciliation |
| Outbox delivers duplicates | At-least-once delivery | Inbox/idempotent consumer |
| Order cancel restores stock twice | Non-idempotent compensation | State/lock/version guards |
| Order marked PAID early | Mixing order creation and payment | PENDING_PAYMENT + payment workflow |
| Product cache shows wrong stock | Stale cache | Reserve on authoritative DB |
| Timeout at COMMIT with unknown effect | Ambiguous commit outcome | Query operation identity before retrying |

---

# Part XVII — Pre-Handoff Checklist

## 122. Input and Business Checks

- Request DTO contains no untrusted price/status/tenant authority?
- Customer ID and Product IDs valid?
- Cart non-empty?
- Quantities positive and bounded?
- Duplicate Product IDs handled intentionally?
- Arithmetic overflow on merge prevented?
- Product active and in right tenant?
- Customer active and in right tenant?
- Currency uniform?
- Prices fetched from authoritative Products?
- OrderLines store snapshots?
- Order total derived from line totals?
- Initial status is PENDING_PAYMENT?

## 123. Transaction Checks

- Public service method has `@Transactional` active via Spring proxy?
- Customer/Product/Order/Line in the same database/transaction manager?
- No accidental REQUIRES_NEW?
- Products locked before stock check?
- Multiple Products locked in fixed order?
- Managed Products dirty-checked/flushed?
- Order cascades persist to Lines?
- Runtime domain errors roll back?
- Persistence exceptions not swallowed?
- Flush not confused with commit?
- No payment/email calls inside local DB transaction?
- EntityManager not shared across threads?

## 124. Schema and Integrity Checks

- Product stock >= 0 DB CHECK?
- OrderLine quantity > 0 DB CHECK?
- Tenant IDs NOT NULL?
- Tenant-aware FK Order→Customer?
- Tenant-aware FK Line→Order and Line→Product?
- Price/line total non-negative?
- `@Version` columns/migrations aligned?
- Physical schema built by tested migrations?
- Indexes matched to query/lock patterns?
- Application DB role/tenant RLS aligned with security model?

## 125. Concurrency Checks

- Two requests at stock=1 do not oversell?
- Deadlocks not caused by differing lock orders?
- Timeouts/metrics in place?
- Retries use new transactions?
- Bounded retry budget in place?
- `@Version`/native writer protocol consistent?
- Price snapshots consistent with source?
- Totals not recomputed from stale cache?
- Lock failures translated into controlled errors?

## 126. API and Reliability Checks

- Tenant authorized before service?
- JPA entities not returned directly?
- 201 returned only after commit?
- Error responses do not leak SQL/PII?
- Idempotency key for retryable CreateOrder?
- Duplicate key backed by UNIQUE constraint?
- Same key/different body rejected?
- Unknown commit outcomes reconciled?
- Payment workflow separated?
- Outbox/consumer idempotency if publishing events?
- Expire/cancel restores stock exactly once?

## 127. Testing Checks

- Success: Order + Lines + Stock?
- Second product failure: first Product rolled back?
- Inactive Customer/Product?
- Cross-tenant negative cases?
- Duplicate cart items?
- Concurrent requests at stock=1?
- Price snapshot after price change?
- Real foreign key/check constraints?
- Flush/commit distinction?
- Service test not wrapped in an outer test transaction?
- Outbox not committed on rollback?
- HTTP lost-response idempotency?
- Target DB/Testcontainers?
- Test data independent, not execution-order dependent?

---

## 128. End-to-End Sequence Diagram

```mermaid
sequenceDiagram
    actor Buyer as Buyer
    participant API as REST API
    participant Auth as Tenant Authorization
    participant S as CreateOrderService
    participant C as Customer Repository
    participant P as Product Repository
    participant EM as EntityManager
    participant DB as PostgreSQL

    Buyer->>API: POST /api/orders
    API->>Auth: Validate authenticated tenant
    Auth-->>API: Trusted tenant
    API->>S: create(tenant,command)
    Note over S,DB: BEGIN one local DB transaction
    S->>S: Validate and normalize cart
    S->>C: findByIdAndTenantId
    C->>DB: SELECT customer
    DB-->>S: Customer
    loop Product IDs in sorted order
        S->>P: findForReservation
        P->>DB: SELECT Product with write lock
        DB-->>S: Locked Product
        S->>S: Check stock/currency, reserve, snapshot
    end
    S->>EM: persist Order and Lines
    EM->>DB: Flush writes
    alt Commit succeeds
        DB-->>S: COMMIT
        S-->>API: OrderCreatedResult
        API-->>Buyer: 201 PENDING_PAYMENT
    else Business/DB failure
        DB-->>S: ROLLBACK
        S-->>API: Exception
        API-->>Buyer: Controlled error
    end
```

In Spring, the transaction interceptor finishes committing **after the method body returns but before the caller receives the normal return value**. The diagram merges those two phases for readability.

## 129. Conclusion

The Order creation practice shows how to wrap a **business use case** inside a genuine JPA transaction.

Key takeaways:

1. **One transaction covers all local DB effects needing atomicity**: stock, Order, OrderLines, and any outbox record.
2. **Request validation does not replace database-state validation**; check stock after protection by locks, versions, or atomic updates.
3. **Pessimistic row locks help prevent overselling** when writers obey the same contract and the DB provider enforces it properly.
4. **Lock multiple Products in a fixed order** to reduce deadlock risk.
5. **Never trust client-declared tenant, price, total, or status**; resolve prices and permissions from authoritative sources.
6. **Order is the aggregate root**; Lines are created via domain methods and persisted in the same transaction.
7. **BigDecimal and line price snapshots** keep amounts and history accurate after Product price changes.
8. **`@Transactional` must be invoked through a transaction-aware Spring proxy**; self-invocation and misplaced REQUIRES_NEW can break atomicity.
9. **Dirty checking updates managed Products**, and `flush()` does not equal COMMIT.
10. **Business/persistence errors must roll back completely**, including stock already mutated before a second Product fails.
11. **HTTP timeouts after commit do not prove rollback**; use idempotency and reconciliation when clients retry.
12. **Payment/email/brokers do not belong in local JPA transactions**; use outbox, state machines, idempotency, and compensation for off-DB workflows.
13. **Tests must observe committed state on a real DB**, covering happy paths, rollbacks, FK constraints, tenant isolation, and stock=1 concurrency.
14. **Never hold transactions open across long-running checkout steps**; each state transition gets a short transaction and clear guards.
15. **Business correctness matters more than `repository.save()` running without errors**; a valid Order must be right across relationships, money, inventory, and access control.

When designed properly, an order creation request yields either **a complete valid Order with protected inventory updates**, or **zero committed database changes**. That is the solid foundation needed before building payments, shipping, reporting, and distributed e-commerce workflows.
