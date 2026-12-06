# Distinguishing Domain Rule Testing from JPA Mapping Testing

> **Module:** Data Persistence Relational Access ORM JPA  
> **Chapter:** JPA Testing  
> **Lesson:** Distinguishing Domain Rule Testing from JPA Mapping Testing

A class annotated with `@Entity` can both contain business rules and carry Java–SQL mapping metadata. For example, `PurchaseOrder.submit()` can enforce that an empty order cannot be submitted, while `@OneToMany` and `@JoinColumn` describe how order lines are stored in the database. Both live in the same Java source code, yet they **do not belong to the same test contract**.

- **Domain rule testing**: answers “Are the business behavior and object invariants correct?” Usually only requires JUnit and Java objects, without starting an ORM, Spring, or a DB.
- **JPA mapping integration testing**: answers “Does the ORM save, update, retrieve, delete, and translate the object graph to the database according to the metadata?” Requires a JPA provider, transactions, and typically a DB suited to the deployment environment.
- **Database and migration testing**: proves unique/FK/check constraints, transaction/locking characteristics, and real schema upgrade paths.
- **Service/API testing**: proves transaction orchestration, authorization, error mapping, and end-to-end communication.

If you only run unit tests, bugs in `@JoinColumn(name="incorrect_fk")`, `orphanRemoval`, or enum mapping may slip through. If you only run JPA integration tests, the test suite easily becomes slow, tangled, and fails to thoroughly cover business cases like negative quantity, empty orders, or invalid state transitions.

**Lesson principle:** Choose the test type based on what needs to be proven, not on whether the Java class has JPA annotations. An `@Entity` with domain methods can still be unit tested in plain Java; a repository test using mocks does not automatically become evidence for SQL mapping.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish domain invariants, persistence mapping contracts, and database constraints.
2. Identify behavior that should be tested in plain Java, without an EntityManager.
3. Know when a Hibernate/JPA provider and a real database are required.
4. Explain why `new Entity(...)` does not automatically execute `@Column`, `@GeneratedValue`, cascade, or SQL.
5. Write domain unit tests for constructors, value objects, state, and calculations.
6. Write integration tests for generated IDs, enums, embedded fields, owning side, cascade, and orphanRemoval.
7. Use `persist → flush → clear → find` to verify data has been synchronized by the ORM.
8. Understand how the persistence context / first-level cache can mask test bugs.
9. Distinguish Bean Validation, Java validation, and database constraints.
10. Create negative DB tests for NOT NULL, UNIQUE, foreign key, and CHECK.
11. Test `@Version` with two persistence contexts and two transactions.
12. Understand the limitations of `@DataJpaTest` default rollback.
13. Use Testcontainers to verify mappings against a production-like database engine.
14. Distinguish ORM-generated schemas from migration-created schemas.
15. Avoid mocking the JPA provider when the goal is mapping testing.
16. Test repository JPQL/derived queries with a real provider.
17. Determine when to test LAZY loading, fetch plans, caching, and N+1.
18. Design stable fixtures that do not rely on fixed generated IDs.
19. Avoid testing the same edge case unnecessarily at every layer.
20. Design a maintainable test matrix for a JPA project.

---

## 2. Map of Testing Layers

```text
                  BUSINESS REQUIREMENTS
                           |
                           v
                   DOMAIN MODEL/RULES
             invariants, value objects, state
                           |
                   Plain Java UNIT TEST
                           |
                           v
                    APPLICATION SERVICE
              orchestration, authorization,
                   transaction boundary
                           |
                SERVICE/INTEGRATION TEST
                           |
                           v
                      JPA MAPPING
           @Entity @Embedded @JoinColumn @Version
                           |
               JPA PROVIDER INTEGRATION
                           |
                           v
                  JDBC + REAL DATABASE
                 FK, UNIQUE, CHECK, DDL,
                locking, isolation, schema
                           |
             DB/MIGRATION INTEGRATION TEST
                           |
                           v
                       API / SYSTEM
                   HTTP, security, events
                           |
                      END-TO-END TEST
```

| What needs to be proven | Appropriate layer | Example |
|---|---|---|
| Empty order cannot be submitted | Domain unit | `order.submit()` throws |
| Total amount calculated accurately | Domain unit | BigDecimal and Money |
| Cannot edit order after submit | Domain unit | State transition |
| Child inserted with parent | JPA integration | Cascade persist |
| Child deleted when removed from aggregate | JPA integration | orphanRemoval |
| Foreign key is correct | JPA/DB integration | order_lines.order_id |
| @Embedded persists across multiple columns properly | JPA integration | unit_amount/unit_currency |
| @Version detects stale write | Transaction integration | 2 EntityManagers |
| UNIQUE prevents database-wide duplicates | DB integration | Duplicate order_code |
| V1 schema upgrades to V2 without data loss | Migration integration | Flyway/Liquibase |
| HTTP 409 on version conflict | API integration | Error mapping |

**There is no need to test every method at every layer.** Unit tests cover business logic broadly; integration tests target characteristics that only the provider/DB can enforce.

---

## 3. What Is Domain Rule Testing?

A *domain rule* expresses what the business allows or forbids, independent of whether data is stored in SQL, NoSQL, or memory.

Examples for a purchase order:

- Order code is non-empty.
- A new order starts in the `DRAFT` status.
- Quantity of an order line must be greater than 0.
- Price must not be negative.
- Order lines must share the same currency.
- Duplicate SKUs are not allowed within one order.
- An empty order cannot be submitted.
- After submission, lines cannot be added or removed.
- Total amount is the sum of `quantity × unitPrice`.
- Cannot submit twice.

These scenarios can be verified directly on the in-memory object graph without executing SQL.

### 3.1. Testing Invariants and State Transitions

An invariant should be protected through the domain's public API. If `OrderLine` forbids negative quantity, a test should try creating or adding a negative line and verify that an exception occurs **before the object enters an invalid state**.

If `PurchaseOrder.submit()` is only valid from DRAFT and with at least one line, tests must check both the success path and the rejected paths.

### 3.2. Java Annotations Do Not Make a Unit Test a JPA Test

```java
PurchaseOrder order = new PurchaseOrder("PO-001");
order.submit();
```

If this test does not open a persistence context, has no JDBC, and calls no real repository, it remains a **domain unit test**, even though `PurchaseOrder` is annotated with `@Entity`.

### 3.3. When Mockito Is Not Needed

If a test only calls constructors, `addLine`, `submit`, and `total`, there are no external dependencies to mock. Instantiating real objects and asserting the results is usually simpler and more accurate than building numerous mocks.

---

## 4. What Is JPA Mapping Testing?

A mapping test verifies that the provider can read metadata and properly execute the persistence lifecycle.

Examples:

- `@Entity` is recognized and has a valid entity name.
- `@Id`/`@GeneratedValue` generates and preserves identity.
- `@Table`/`@Column` point to actual tables/columns.
- `@Enumerated(STRING)` stores and reads back enums correctly.
- `@Embedded`/`@AttributeOverride` store value objects in the right columns.
- `@ManyToOne`/`@OneToMany` create relationships with the proper owner and foreign key.
- `CascadeType.PERSIST` saves children when persisting the parent.
- `orphanRemoval=true` deletes child rows when detached from the relationship.
- `@Version` controls optimistic updates.
- `@Convert` is invoked when writing/reading data.
- JPQL/Criteria/native queries work against the actual schema/provider.
- Lazy associations behave according to fetch plans and transaction semantics.

**Annotations do not automatically affect the database when merely calling `new`.** A JPA provider must manage the object and execute flush, SQL, and transactions for these to take effect.

---

## 5. Running Example: Purchase Order Aggregate

We will use the following model:

```text
@Embeddable Money
  amount: BigDecimal
  currency: String

@Entity PurchaseOrder
  id: Long                @Id @GeneratedValue
  orderCode: String       @Column(unique=true)
  status: OrderStatus     @Enumerated(STRING)
  version: long           @Version
  lines: List<OrderLine>  @OneToMany(cascade=ALL, orphanRemoval=true)
       |
       +-- @Entity OrderLine
             id: Long           @Id @GeneratedValue
             order              @ManyToOne @JoinColumn(order_id)
             sku: String
             quantity: int
             unitPrice: Money   @Embedded with column overrides
```

The model has both **domain behavior** and **mapping semantics**, helping contrast the two test types on the same data.

---

## 6. Money: Value Object with Domain Rules

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Locale;
import java.util.Objects;

@Embeddable
public class Money {

    @Column(name = "amount",
            precision = 19, scale = 2, nullable = false)
    private BigDecimal amount;

    @Column(name = "currency",
            length = 3, nullable = false)
    private String currency;

    protected Money() {
        // Constructor for JPA provider.
    }

    public Money(BigDecimal amount, String currency) {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Amount must not be negative");
        }

        String code =
            currency.trim().toUpperCase(Locale.ROOT);
        Currency.getInstance(code);

        this.amount = amount.setScale(
            2, RoundingMode.UNNECESSARY);
        this.currency = code;
    }

    public static Money zero(String currency) {
        return new Money(BigDecimal.ZERO, currency);
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other);

        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Cannot add different currencies");
        }

        return new Money(
            amount.add(other.amount), currency);
    }

    public Money times(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }

        return new Money(
            amount.multiply(BigDecimal.valueOf(quantity)),
            currency);
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Money value)) return false;

        return amount.equals(value.amount)
            && currency.equals(value.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount, currency);
    }
}
```

### 6.1. What Needs Domain Unit Tests

- Negative Money is rejected.
- Values with more than two decimal digits are rejected.
- Currency code is normalized.
- Adding two Money instances with different currencies is rejected.
- Value equality is accurate.
- Monetary math is exact using BigDecimal.

### 6.2. What Needs JPA Integration Tests

- Both `amount` and `currency` fields are stored in the correct columns.
- JDBC/DB types preserve precision/scale.
- After `flush/clear/find`, Money has the exact expected value.
- Required columns actually exist and cannot be null.

**Limitation of the example:** Scale 2 is an assumed business policy. Multi-currency systems or complex financial calculations may require different rounding and scale rules.

---

## 7. OrderLine: Domain Rules and Relationship Mapping

```java
package demo.domain;

import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(
        fetch = FetchType.LAZY,
        optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku",
            nullable = false, length = 100)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(
                name = "unit_amount",
                nullable = false,
                precision = 19,
                scale = 2)),
        @AttributeOverride(
            name = "currency",
            column = @Column(
                name = "unit_currency",
                nullable = false,
                length = 3))
    })
    private Money unitPrice;

    protected OrderLine() {}

    OrderLine(
            PurchaseOrder order,
            String sku,
            int quantity,
            Money unitPrice) {

        if (order == null) {
            throw new IllegalArgumentException(
                "Parent order is required");
        }

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU must not be blank");
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }

        this.order = order;
        this.sku = sku.trim();
        this.quantity = quantity;
        this.unitPrice =
            Objects.requireNonNull(unitPrice);
    }

    void detachFromOrder() {
        this.order = null;
    }

    public Money lineTotal() {
        return unitPrice.times(quantity);
    }

    public Long getId() { return id; }
    public PurchaseOrder getOrder() { return order; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
    public Money getUnitPrice() { return unitPrice; }
}
```

### 7.1. Domain Concerns

The constructor rejects blank SKUs, non-positive quantities, or null prices; `lineTotal()` computes accurately.

### 7.2. JPA Concerns

- `order_id` is a real foreign key.
- The provider persists embedded Money into `unit_amount` and `unit_currency`.
- Generated ID is populated after persist.
- LAZY association does not cause faulty behavior when accessed within a valid persistence context.

A `new OrderLine(...)` test cannot prove the SQL foreign key is correct.

---

## 8. PurchaseOrder: Aggregate Root

```java
package demo.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
        name = "order_code",
        nullable = false,
        unique = true,
        length = 80)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(
        name = "status",
        nullable = false,
        length = 20)
    private OrderStatus status;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true)
    private List<OrderLine> lines =
        new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(String orderCode) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException(
                "Order code must not be blank");
        }

        this.orderCode = orderCode.trim();
        this.status = OrderStatus.DRAFT;
    }

    public OrderLine addLine(
            String sku,
            int quantity,
            Money unitPrice) {

        requireDraft();
        Objects.requireNonNull(unitPrice);

        if (!lines.isEmpty()
            && !lines.get(0).getUnitPrice()
                .getCurrency()
                .equals(unitPrice.getCurrency())) {
            throw new IllegalArgumentException(
                "Mixed currencies not allowed");
        }

        String normalized = sku == null
            ? null : sku.trim();

        for (OrderLine existing : lines) {
            if (existing.getSku().equals(normalized)) {
                throw new IllegalArgumentException(
                    "Duplicate SKU");
            }
        }

        OrderLine line = new OrderLine(
            this, normalized, quantity, unitPrice);

        lines.add(line);
        return line;
    }

    public void removeLine(OrderLine line) {
        requireDraft();

        if (line == null || !lines.remove(line)) {
            throw new IllegalArgumentException(
                "Line not owned by this order");
        }

        line.detachFromOrder();
    }

    public void submit() {
        requireDraft();

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Cannot submit empty order");
        }

        status = OrderStatus.SUBMITTED;
    }

    public Money total() {
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Empty order has no currency");
        }

        String currency =
            lines.get(0).getUnitPrice().getCurrency();

        Money result = Money.zero(currency);

        for (OrderLine line : lines) {
            result = result.plus(line.lineTotal());
        }

        return result;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Order already submitted");
        }
    }

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public OrderStatus getStatus() { return status; }
    public long getVersion() { return version; }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
```

Enum:

```java
package demo.domain;

public enum OrderStatus {
    DRAFT,
    SUBMITTED
}
```

### 8.1. Domain Behavior

`addLine` enforces duplicate SKUs, currency, and status. `submit` enforces state transitions. `total` performs pure Java calculation.

### 8.2. ORM Behavior

`@OneToMany(mappedBy="order")` declares the parent as the inverse side, while child `OrderLine.order` is the owning side. `cascade=ALL` and `orphanRemoval=true` control child lifecycle when operating on a managed aggregate. `@Version` helps manage optimistic locking.

### 8.3. Encapsulating the Collection

The getter returns an unmodifiable view, preventing callers from mutating the collection directly. JPA uses **field access** because mapping annotations are placed on fields; domain methods serve as the public entry point to modify the aggregate.

---

## 9. Domain Unit Tests: No Database

```java
package demo.domain;

import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;

class PurchaseOrderDomainTest {

    static Money usd(String amount) {
        return new Money(
            new BigDecimal(amount), "USD");
    }

    @Test
    void newOrderStartsAsDraft() {
        PurchaseOrder order =
            new PurchaseOrder("PO-001");

        assertEquals(
            OrderStatus.DRAFT,
            order.getStatus());

        assertTrue(order.getLines().isEmpty());
        assertNull(order.getId());
    }

    @Test
    void emptyOrderCannotBeSubmitted() {
        PurchaseOrder order =
            new PurchaseOrder("PO-002");

        assertThrows(
            IllegalStateException.class,
            order::submit);

        assertEquals(
            OrderStatus.DRAFT,
            order.getStatus());
    }

    @Test
    void totalUsesExactDecimalMath() {
        PurchaseOrder order =
            new PurchaseOrder("PO-003");

        order.addLine("A", 2, usd("12.50"));
        order.addLine("B", 3, usd("2.25"));

        assertEquals(
            usd("31.75"),
            order.total());
    }

    @Test
    void cannotEditAfterSubmit() {
        PurchaseOrder order =
            new PurchaseOrder("PO-004");

        order.addLine("A", 1, usd("10.00"));
        order.submit();

        assertEquals(
            OrderStatus.SUBMITTED,
            order.getStatus());

        assertThrows(
            IllegalStateException.class,
            () -> order.addLine(
                "B", 1, usd("5.00")));

        assertThrows(
            IllegalStateException.class,
            order::submit);
    }
}
```

### 9.1. This Test Does Not Use JPA

There is no `EntityManager`, no repository, no table creation, and no Spring application context needed.

### 9.2. Null ID Is a Java Observation, Not Proof of Generation

`assertNull(order.getId())` verifies the initial ID of an unpersisted object. It **does not** prove the database/provider will generate an ID upon saving.

### 9.3. Why Is This Test Fast and Clear?

If `submit()` fails to reject an empty order, the test fails due to domain behavior; the developer does not need to investigate migrations, JDBC URLs, or transactions.

---

## 10. Negative Domain Tests

```java
@Test
void rejectsNonPositiveQuantity() {
    PurchaseOrder order =
        new PurchaseOrder("PO-005");

    assertThrows(
        IllegalArgumentException.class,
        () -> order.addLine(
            "BOOK-A", 0, usd("5.00")));

    assertTrue(order.getLines().isEmpty());
}

@Test
void rejectsDuplicateSku() {
    PurchaseOrder order =
        new PurchaseOrder("PO-006");

    order.addLine("BOOK-A", 1, usd("5.00"));

    assertThrows(
        IllegalArgumentException.class,
        () -> order.addLine(
            "BOOK-A", 2, usd("5.00")));

    assertEquals(1, order.getLines().size());
}

@Test
void rejectsMixedCurrencies() {
    PurchaseOrder order =
        new PurchaseOrder("PO-007");

    order.addLine("BOOK-A", 1, usd("5.00"));

    assertThrows(
        IllegalArgumentException.class,
        () -> order.addLine(
            "BOOK-B", 1,
            new Money(
                new BigDecimal("5.00"), "EUR")));
}

@Test
void moneyHasValueEquality() {
    Money a = new Money(
        new BigDecimal("10.0"), "usd");

    Money b = new Money(
        new BigDecimal("10.00"), "USD");

    assertEquals(a, b);
    assertEquals(a.hashCode(), b.hashCode());
}
```

### 10.1. Also Assert State After Failure

Throwing an exception alone is insufficient if the domain added an invalid element before throwing. Verify that `getLines()` and `getStatus()` remain consistent.

### 10.2. Do Not Assert Exact Exception Messages Unless Part of Public Contract

The exception type and invariant are usually more important than a message string that may easily change during refactoring.

### 10.3. Avoid `double` When Testing Monetary Calculations

`new BigDecimal("12.50")` is clearer and safer than constructing a BigDecimal from a floating-point approximation.

---

## 11. How Domain Unit Tests Differ from JPA Tests for Money

Domain unit tests:

- `Money.plus` adds accurately.
- `Money.times` multiplies by quantity accurately.
- Two Money objects with identical values compare equal.
- Negative values or invalid scale are rejected.
- Invalid currency codes are rejected.

JPA integration tests:

- `@Embedded` is recognized.
- `unit_amount` and `unit_currency` map to the right columns in `order_lines`.
- Numeric precision/scale are persisted and read back.
- Values after reload are accurate.
- NOT NULL/CHECK constraints are enforced in the database.

This is the difference between **value semantics** and **how the value is durably represented**.

---

## 12. Why Mocking EntityManager Does Not Test Mapping

A test like:

```java
EntityManager em = mock(EntityManager.class);
PurchaseOrder order =
    new PurchaseOrder("PO-MOCK");

em.persist(order);

verify(em).persist(order);
```

Only proves a method call reached the mock. It does not run the provider, execute SQL, generate keys, or test cascade.

### 12.1. Where Are Mocks Appropriate?

An application service with a repository port can be tested using fakes/mocks to prove it calls load/save and applies business rules in the right order.

### 12.2. Mocks Do Not Replace Integration Tests

If you need to check `@JoinColumn`, `@Embedded`, JPQL, optimistic locking, or database constraints, you must let a real JPA provider handle the actual mapping.

### 12.3. Signs of Over-Mocking

When you try to write mocks simulating `flush`, L1 identity map, cascading, optimistic versions, and JDBC exceptions, you are recreating ORM behavior—usually more error-prone and labor-intensive than writing an integration test with a DB.

---

## 13. What Environment Does a JPA Integration Test Need?

At minimum:

1. A provider such as Hibernate ORM initialized.
2. Entity classes recognized in the persistence unit.
3. Schema with corresponding tables/columns.
4. A real EntityManager/repository.
5. Active transactions.
6. A deliberately chosen test database or engine.
7. Valid test fixtures.
8. Assertions after state is synchronized/reloaded.

Typical flow:

```text
Arrange:
  new PurchaseOrder + OrderLine + Money

Act:
  em.persist(order)
  em.flush()
  store generated IDs
  em.clear()
  em.find(PurchaseOrder.class, orderId)

Assert:
  status, orderCode, IDs
  child count and foreign keys
  unit amount/currency
  database constraints if relevant
```

### 13.1. Tests Using a Real DB Are Integration Tests

They are not fast pure-Java tests; they verify coordination across entity mapping, provider, JDBC, and DBMS.

---

## 14. Flush and Clear: Two Crucial Steps

### 14.1. The Problem Without Clear

```java
em.persist(order);

PurchaseOrder again =
    em.find(PurchaseOrder.class, order.getId());

assertSame(order, again);
```

The persistence context can return **the very same managed instance**. The test might pass without proving data can be read back from the DB.

### 14.2. Flush

```java
em.flush();
```

Instructs the ORM to synchronize pending writes to the database according to flush semantics. Many SQL constraint/mapping errors surface at flush time, though some may be deferred until commit depending on the DB/provider.

### 14.3. Clear

```java
em.clear();
```

Detaches all managed entities from the persistence context. The subsequent `find` will not fetch the same instance from the first-level cache; if a second-level cache is active, the provider may use it, so verifying physical SQL requires instrumentation or bypassing the cache.

### 14.4. Readback Pattern

```java
em.persist(order);
em.flush();

Long id = order.getId();

em.clear();

PurchaseOrder reloaded =
    em.find(PurchaseOrder.class, id);

assertNotNull(reloaded);
assertEquals(
    "PO-ROUNDTRIP",
    reloaded.getOrderCode());
```

This provides stronger evidence than asserting on an object that never left the L1 context.

---

## 15. Spring Boot @DataJpaTest + PostgreSQL Testcontainers

A common integration test setup:

```java
package demo.persistence;

import demo.domain.Money;
import demo.domain.OrderLine;
import demo.domain.OrderStatus;
import demo.domain.PurchaseOrder;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;

@DataJpaTest(properties = {
    "spring.jpa.hibernate.ddl-auto=validate",
    "spring.flyway.enabled=true"
})
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Testcontainers
class PurchaseOrderMappingTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username",
            postgres::getUsername);
        registry.add(
            "spring.datasource.password",
            postgres::getPassword);
    }

    @PersistenceContext
    private EntityManager em;

    private static Money usd(String amount) {
        return new Money(
            new BigDecimal(amount), "USD");
    }

    @Test
    void persistsAndReloadsOrderGraph() {
        PurchaseOrder order =
            new PurchaseOrder("PO-ROUNDTRIP");

        OrderLine line =
            order.addLine("BOOK-A", 2, usd("12.50"));

        order.submit();

        em.persist(order);
        em.flush();

        Long orderId = order.getId();
        Long lineId = line.getId();

        assertNotNull(orderId);
        assertNotNull(lineId);

        em.clear();

        PurchaseOrder loaded =
            em.find(PurchaseOrder.class, orderId);

        assertNotNull(loaded);
        assertEquals(
            OrderStatus.SUBMITTED,
            loaded.getStatus());
        assertEquals(1, loaded.getLines().size());

        OrderLine loadedLine =
            loaded.getLines().get(0);

        assertEquals(
            "BOOK-A", loadedLine.getSku());
        assertEquals(
            2, loadedLine.getQuantity());
        assertEquals(
            usd("12.50"),
            loadedLine.getUnitPrice());
        assertEquals(
            orderId,
            loadedLine.getOrder().getId());
    }
}
```

### 15.1. Execution Requirements

The example requires Spring Data JPA, Spring Test/JUnit, PostgreSQL JDBC, Testcontainers modules, and Flyway/dependencies matching the stack. With `ddl-auto=validate`, the schema must be created by migrations before JPA validation; you cannot simply start an empty container and expect the provider to create tables.

### 15.2. Why Use @AutoConfigureTestDatabase?

`@DataJpaTest` may replace the DataSource with an embedded database depending on version/configuration. If the target is a PostgreSQL container, you need to ensure the test actually connects to PostgreSQL rather than silently falling back to H2.

### 15.3. What Does This Test Verify?

It proves the mappings execute against the migrated DB, and that parent/child and embedded Money persist and reload accurately after flush/clear.

### 15.4. What Does This Test Not Yet Prove?

It does not automatically prove every CHECK/UNIQUE index, transaction rollback, optimistic conflict, concurrency, or upgrade path from older schemas. Those require separate tests.

---

## 16. Illustrative SQL Schema for Testing

Using a PostgreSQL migration:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(80) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_purchase_orders_code
        UNIQUE (order_code)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_amount NUMERIC(19, 2) NOT NULL,
    unit_currency VARCHAR(3) NOT NULL,

    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id),

    CONSTRAINT uq_lines_order_sku
        UNIQUE (order_id, sku),

    CONSTRAINT ck_lines_quantity
        CHECK (quantity > 0),

    CONSTRAINT ck_lines_price
        CHECK (unit_amount >= 0)
);

CREATE INDEX idx_lines_order_id
    ON order_lines(order_id);
```

### 16.1. Domain and DB Can Protect the Same Invariant

The `OrderLine` constructor forbids `quantity <= 0`; the DB CHECK does too. Java protects state via the public domain API, while the DB protects **every write path**, including native SQL or import jobs.

### 16.2. Do Not Assume ORM Validate Checks Every Constraint

Hibernate `ddl-auto=validate` catches certain mismatches between entities and the schema, but it is not guaranteed to verify every CHECK, index, FK option, or unique condition. When those are critical contracts, write negative DB tests.

### 16.3. Do Not Confuse Migration Tests with Schema Generation Tests

If Hibernate `create-drop` generates the schema directly from mappings, forgetting to update the Flyway migration will go unnoticed. Only tests running against a schema created by migrations can catch that drift.

---

## 17. Cascade Persist: Unit Tests Are Insufficient

Domain test:

```java
PurchaseOrder order =
    new PurchaseOrder("PO-CHILD");

order.addLine("SKU-A", 1, usd("8.00"));

assertEquals(1, order.getLines().size());
```

This only confirms the Java collection contains the child.

JPA test:

```java
@Test
void persistingParentCascadesToChild() {
    PurchaseOrder order =
        new PurchaseOrder("PO-CASCADE");

    OrderLine line =
        order.addLine("SKU-A", 1, usd("8.00"));

    em.persist(order);
    em.flush();

    Long parentId = order.getId();
    Long childId = line.getId();

    assertNotNull(parentId);
    assertNotNull(childId);

    em.clear();

    OrderLine reloaded =
        em.find(OrderLine.class, childId);

    assertNotNull(reloaded);
    assertEquals(
        parentId,
        reloaded.getOrder().getId());
}
```

### 17.1. Owning Side

`OrderLine.order` has `@ManyToOne` and `@JoinColumn`, making it the owning side of the association. Parent `mappedBy="order"` is the inverse side. A Java List containing the elements does not prove the FK is right; reading the child in a fresh context provides a proper check.

### 17.2. CascadeType.ALL Has Broad Semantics

It includes persist/merge/remove/refresh/detach per JPA cascade types. Tests should focus on the lifecycle operations actually used by the domain, and avoid assuming cascade is identical to database `ON DELETE CASCADE`.

---

## 18. OrphanRemoval: Verify the Row Is Deleted

A DRAFT order has one Line. When removing the Line from the managed parent, JPA with `orphanRemoval=true` must handle the orphan according to mapping/lifecycle rules.

```java
@Test
void removingLineDeletesPersistedOrphan() {
    PurchaseOrder order =
        new PurchaseOrder("PO-ORPHAN");

    OrderLine line =
        order.addLine("SKU-A", 1, usd("5.00"));

    em.persist(order);
    em.flush();

    Long parentId = order.getId();
    Long childId = line.getId();

    em.clear();

    PurchaseOrder managed =
        em.find(PurchaseOrder.class, parentId);

    OrderLine existing =
        managed.getLines().get(0);

    managed.removeLine(existing);

    em.flush();
    em.clear();

    assertNull(
        em.find(OrderLine.class, childId));
}
```

### 18.1. Corresponding Domain Test

It only needs to verify that `removeLine` shrinks the List by one and forbids removing a line when SUBMITTED.

### 18.2. Corresponding Integration Test

It ensures **the SQL row is gone** after flush, not merely unreferenced in Java memory.

### 18.3. Removing a Child from a List and Deleting Are Not Always Equivalent

If `orphanRemoval` is omitted, or the relationship mapping differs, removing a child might not result in a DELETE. Depending on FK nullability / owning side, detaching the relationship may trigger a constraint error or require an explicit operation.

---

## 19. Embedded Values: Round-Trip and Physical Columns

A Money unit test:

```java
assertEquals(
    usd("30.00"),
    usd("10.00").times(3));
```

A JPA test instead needs to verify `unit_amount` and `unit_currency`.

This can be checked via entity reload as in Section 15, and when the physical representation is a contract, by querying SQL:

```sql
SELECT unit_amount, unit_currency
FROM order_lines
WHERE id = ?;
```

### 19.1. Why Are the Two Test Types Different?

Correct Money math in Java does not prove column overrides are recognized properly by the provider. Conversely, storing/reading Money properly does not prove `Money.plus` handles mixed currencies correctly.

### 19.2. Test Boundary Values

Test 0.00, 12.50, and large values still within NUMERIC(19,2). Check rounding/truncation according to policy. Use data and schemas tailored to the target database.

---

## 20. Enum Mapping: Java Unit Test vs. Persisted Representation

`PurchaseOrder.submit()` transitions status to `OrderStatus.SUBMITTED`: checked by a unit test.

`@Enumerated(EnumType.STRING)` stores the string `SUBMITTED`: checked by a JPA/DB test.

```java
order.submit();

em.persist(order);
em.flush();

Long id = order.getId();
em.clear();

PurchaseOrder loaded =
    em.find(PurchaseOrder.class, id);

assertEquals(
    OrderStatus.SUBMITTED,
    loaded.getStatus());
```

If business rules or migrations depend on the physical representation, you can assert via SQL:

```sql
SELECT status
FROM purchase_orders
WHERE id = ?;
```

### 20.1. Why Test This?

An accidental change from STRING to ORDINAL may not break unit tests, yet will store status as numbers or break compatibility with existing data.

### 20.2. Renaming Enums Also Affects Migrations

If the DB currently contains `SUBMITTED` and Java changes it to `PLACED`, a data migration or transitional strategy is needed. Tests that only build a clean schema from new code may fail to detect legacy values.

---

## 21. Generated ID and Identity Map

After `new`, an entity's generated ID is usually null. After persist/flush:

```java
em.persist(order);
em.flush();

assertNotNull(order.getId());
```

### 21.1. Do Not Assert a Fixed ID Number

`assertEquals(1L, order.getId())` easily breaks when sequence/identity counters vary or tests run in parallel.

### 21.2. IDENTITY May Insert Early

With `GenerationType.IDENTITY`, the provider may need to execute an INSERT early to obtain the generated ID. Consequently, DB constraint errors might occur on `persist` or `flush`, not necessarily at the exact same method in every setup.

### 21.3. First-Level Cache

When an entity is already managed, `em.find` may return the same instance without a SELECT. Do not treat `assertSame(order, em.find(...))` as proof the schema saved correctly.

---

## 22. Database Validation Differs from Domain Validation

Comparing three mechanisms:

| Mechanism | Example | When is it enforced? |
|---|---|---|
| Domain Java | quantity > 0 in constructor | When calling Java API |
| Jakarta Bean Validation | `@Positive`, `@NotNull` | Per validation call / lifecycle integration |
| Database constraint | `CHECK(quantity > 0)` | When the DB evaluates the statement/transaction |

### 22.1. Domain Validation Fails Fast

Methods should reject invalid operations even before a transaction starts.

### 22.2. Bean Validation Does Not Replace Aggregate Rules

`@Positive` can validate a single field, whereas rules like “cannot submit with empty lines” and “cannot edit after submitted” generally require specific domain behavior.

### 22.3. The DB Is the Guardrail for Multiple Writers

Import scripts, direct JDBC writes, or another service can bypass domain methods. UNIQUE/CHECK/FK constraints prevent invalid data at the database level.

### 22.4. Test Each Layer Properly

- Unit test for negative quantity: assert constructor/`addLine` throws.
- DB constraint test for negative quantity: send a SQL INSERT with an invalid value via JDBC/native SQL in a DB test.
- Bean Validation test: invoke the validator or appropriate lifecycle path to verify annotations/groups.

---

## 23. Unique Constraints Require DB Tests

Two separate objects:

```java
new PurchaseOrder("PO-DUP");
new PurchaseOrder("PO-DUP");
```

both have structurally valid codes; database-wide uniqueness has not been tested.

### 23.1. Integration Scenario

1. Persist Order with code `PO-DUP` in transaction A.
2. Commit.
3. Create another Order with the same code in transaction B.
4. Attempt persist/flush/commit.
5. Assert the exact unique constraint error, not an unrelated failure.
6. Rollback B.
7. Read the DB in a new transaction to confirm only one record exists.

### 23.2. Why Not Just Call existsByOrderCode?

Two transactions can both observe the code does not exist and both INSERT. This race requires a database UNIQUE constraint (or an equivalent transaction/lock technique depending on requirements).

### 23.3. Negative Path Tests Must Verify the Root Cause

Asserting only `RuntimeException` is overly broad and can produce false greens due to query syntax, FK, or connection errors. In real projects, assert the SQLState / constraint name / root cause per provider/DB stack.

---

## 24. Testing Foreign Key and CHECK Constraints

Use a disposable test DB containing a valid parent row, then attempt to insert an invalid child.

```sql
-- Example requires purchase_orders.id = 42 to exist.
INSERT INTO order_lines (
    order_id,
    sku,
    quantity,
    unit_amount,
    unit_currency
) VALUES (
    42, 'INVALID', 0, 10.00, 'USD'
);
```

If the schema defines `CHECK(quantity > 0)`, the DB must reject it.

Test an orphan FK:

```sql
INSERT INTO order_lines (
    order_id,
    sku,
    quantity,
    unit_amount,
    unit_currency
) VALUES (
    99999999, 'ORPHAN', 1, 10.00, 'USD'
);
```

If that parent ID does not exist, the DB must reject the FK.

### 24.1. Why Not Create an Invalid Child via the Domain Constructor?

The public domain API already rejects `quantity=0`. If you want to **verify the DB guardrail independently**, you must bypass Java validation using native SQL / test fixtures valid for the test objective.

### 24.2. Do Not Continue Using a Failed Transaction

With PostgreSQL, a failing SQL statement typically forces the transaction to roll back before subsequent statements can execute. Each negative constraint test should run in its own transaction or properly rollback/clean up.

---

## 25. Optimistic Locking: Testing Two Transactions

`@Version` enables JPA to detect stale updates. A unit test on `getVersion()` does not prove concurrency behavior.

Scenario:

```text
Create + COMMIT Order#42, version 0

Transaction A:
    load Order#42, version 0

Transaction B:
    load Order#42, version 0

Transaction A:
    submit order
    flush/commit -> success, version 1

Transaction B:
    submit stale copy
    flush/commit -> optimistic conflict
    rollback

New transaction:
    verify committed state of A
```

### 25.1. Two Real Persistence Contexts Are Required

If two references are fetched in the same EntityManager, the JPA identity map typically returns the same managed instance, failing to simulate two independent clients.

### 25.2. Seed Data Must Be Committed

If the test wraps everything in `@DataJpaTest`'s default rollback transaction, EntityManager B may not see uncommitted seed data.

### 25.3. Errors May Occur at Flush or Commit

Depending on the JPA provider and DBMS, exceptions may be wrapped as `OptimisticLockException`, `RollbackException`, Spring exceptions, or Hibernate stale exceptions. Tests should verify the appropriate root cause/semantics for the stack, rather than catching any `RuntimeException`.

### 25.4. Do Not Forget to Rollback the Losing Transaction

An optimistic conflict renders the transaction unable to commit successfully. Use `finally` cleanup and a fresh context to verify persisted state.

---

## 26. RESOURCE_LOCAL Example for Two EntityManagers

The code below is a pattern for JPA `RESOURCE_LOCAL`. With Spring/JTA, use the appropriate transaction manager instead of `EntityManager.getTransaction()`.

```java
EntityManager seed = emf.createEntityManager();
Long orderId;

try {
    seed.getTransaction().begin();

    PurchaseOrder order =
        new PurchaseOrder("PO-CONCURRENT");

    order.addLine(
        "SKU-A", 1,
        new Money(
            new BigDecimal("10.00"), "USD"));

    seed.persist(order);
    seed.getTransaction().commit();

    orderId = order.getId();
} finally {
    seed.close();
}

EntityManager a = emf.createEntityManager();
EntityManager b = emf.createEntityManager();

try {
    a.getTransaction().begin();
    b.getTransaction().begin();

    PurchaseOrder first =
        a.find(PurchaseOrder.class, orderId);

    PurchaseOrder stale =
        b.find(PurchaseOrder.class, orderId);

    first.submit();
    a.getTransaction().commit();

    stale.submit();

    assertThrows(RuntimeException.class, () -> {
        b.flush();
        b.getTransaction().commit();
    });

} finally {
    if (a.getTransaction().isActive()) {
        a.getTransaction().rollback();
    }

    if (b.getTransaction().isActive()) {
        b.getTransaction().rollback();
    }

    a.close();
    b.close();
}
```

This is an **illustration of transaction coordination**, not a complete production test. You must add assertions verifying the optimistic conflict root cause and final DB state, and also account for locks/isolation on the target DBMS.

---

## 27. @DataJpaTest Rollback: Benefits and Limitations

Spring Boot `@DataJpaTest` normally opens a transaction per test and rolls it back on completion. This keeps tests isolated without manually deleting every row.

However:

- Certain constraints/deferred checks only surface on commit.
- Data inside an uncommitted transaction is invisible to other transactions under standard isolation semantics.
- A test calling a `@Transactional` service might join the test transaction and never perform an actual commit.
- Assertions on rollback after an exception cannot simply inspect a managed object remaining inside the failed transaction.

### 27.1. When to Use TransactionTemplate?

To test multiple transactions / real commits / rollbacks, you can use Spring `TransactionTemplate` or `TestTransaction` depending on version and configuration, or disable test-level transactions for a test class and manage them explicitly.

### 27.2. Do Not Call Self-Invoked Transactional Methods and Assume Proxy Testing

In Spring's proxy model, calling `this.someTransactionalMethod()` bypasses the proxy. Transaction tests must go through the actual invocation path.

---

## 28. Hibernate create-drop vs. Migration Tests

Both tests can produce a clean database, yet **the schema sources differ**.

**Mapping-focused sandbox test:**

```properties
spring.jpa.hibernate.ddl-auto=create-drop
```

The ORM creates a temporary schema based on entity metadata. Useful for checking annotations and CRUD.

**Migration-aligned integration test:**

```properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
```

Flyway/Liquibase creates/upgrades the schema via versioned scripts; Hibernate only validates (within provider limits).

### 28.1. Why Are Both Goals Necessary?

If a developer adds `unit_currency` to an entity, a `create-drop` test still passes because the provider generates the new column; a forgotten production migration will fail. A migration-aligned test catches the missing script.

### 28.2. Upgrade-Path Tests Differ Further

To prove V1→V2 loses no data, you must create the schema at V1, insert legacy data, run pending migrations, and assert rows/constraints. A fresh-install test from an empty DB does not test the upgrade path.

### 28.3. Do Not Use Hibernate Update to Mask Errors

In a migration verification suite, `ddl-auto=update` can alter the schema automatically and cause “false green” tests. Choose a clear source of truth.

---

## 29. H2 vs. PostgreSQL Testcontainers

H2 is convenient for lightweight integration tests and detects many mapping defects. However, H2 is not equivalent to PostgreSQL/MySQL/Oracle/SQL Server regarding:

- Identity/sequence semantics.
- Numeric scale/precision.
- Timestamp/timezone.
- JSON, array, enum columns.
- SQL syntax and identifier quoting.
- Constraints/indexes.
- Transaction isolation/locking.
- Query plans and performance.

### 29.1. When Is H2 Sufficient?

When a test only needs a persistence smoke test that does not depend on database-specific behavior and speed is paramount.

### 29.2. When Is the Target DBMS Needed?

When migrations, native SQL, concurrency, constraints, custom types, converters, dialect-specific queries, or production-like behavior matter.

### 29.3. Containers Do Not Replace Staging

A PostgreSQL container runs a real engine, yet with tiny data, low load, and different topology from production. Performance and lock/DDL behavior on large tables still require appropriate rehearsals.

---

## 30. Repository Query Tests

A Spring Data repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder>
        findByOrderCode(String orderCode);

    @Query("""
        SELECT o
        FROM PurchaseOrder o
        WHERE o.status = :status
        ORDER BY o.id
        """)
    List<PurchaseOrder> findByStatus(
        @Param("status") OrderStatus status);
}
```

### 30.1. What to Check?

- JPQL uses valid entity/persistent attribute names.
- Derived method `findByOrderCode` generates the right query.
- Enum parameters bind properly.
- Filters work accurately with multiple Orders in different states.
- Sorting/pagination works with an appropriate `ORDER BY`.
- Empty results are not mistaken for errors.
- Unintended duplicate roots are not produced when joining collections.

### 30.2. Why Mocking the Repository Is Not Enough?

Mocks return a test-constructed list. They do not parse JPQL, bind parameters, run SQL, or know the schema.

### 30.3. Seed Diverse Rows

A dataset with only one Order fails to detect missing WHERE or ORDER BY clauses. Create DRAFT/SUBMITTED orders, multiple orderCodes, and varying child counts.

---

## 31. LAZY Loading Is an Integration Concern

Domain test:

```java
assertEquals(2, order.getLines().size());
```

does not prove LAZY behavior.

JPA integration can use:

```java
em.flush();
em.clear();

PurchaseOrder loaded =
    em.find(PurchaseOrder.class, orderId);

boolean initiallyLoaded =
    em.getEntityManagerFactory()
      .getPersistenceUnitUtil()
      .isLoaded(loaded, "lines");

int count = loaded.getLines().size();
```

### 31.1. Do Not Assert Every Provider Must Return False

LAZY is a hint in certain mappings, and a provider may fetch eagerly due to query graphs or caching. Portable tests should focus on functional loading; if verifying a specific fetch strategy, use provider/SQL instrumentation with clear expected behavior.

### 31.2. LazyInitializationException Is Not a Domain Rule Bug

Accessing a lazy association outside a persistence context can fail. That is a persistence boundary / fetch-plan issue, not necessarily a bug in `OrderLine` or `submit()`.

### 31.3. Measure N+1 When Performance Is a Requirement

A request accessing Lines of 100 Orders can emit many SQL statements. If a performance budget exists, add an integration test measuring statement counts/rows for the provider version while avoiding overly brittle assertions when caching and batching change.

---

## 32. Transaction Rollback Must Be Tested Against Committed Data

Requirement: when a payment step fails, Order and Payment rows in the same transaction must not commit.

Domain unit tests can prove the service stops business transitions on failure. However, testing real rollback requires checking:

```text
BEGIN
  INSERT Order
  INSERT Lines
  INSERT Payment -> fail
ROLLBACK

new transaction:
  SELECT Orders/Payments
  assert no partial committed data
```

### 32.1. Mocks Only Verify Calls

`verify(repository).save(...)` does not prove SQL rollback.

### 32.2. Check in a Fresh Context/Transaction

Inspecting an undetached object graph in a rolled-back transaction can show Java state that does not reflect the DB. After failure, roll back and query from an independent context.

### 32.3. DB Rollback Does Not Undo External Messages

Emails, Kafka publishes, or HTTP calls executed prior to rollback may still have occurred. Transaction/outbox/integration tests must account for this separately.

---

## 33. Use Pure Domain Test Fixture Builders

```java
final class Orders {

    private Orders() {}

    static Money usd(String amount) {
        return new Money(
            new BigDecimal(amount), "USD");
    }

    static PurchaseOrder draftWithOneLine(
            String orderCode) {

        PurchaseOrder order =
            new PurchaseOrder(orderCode);

        order.addLine(
            "SKU-A", 1, usd("10.00"));

        return order;
    }
}
```

### 33.1. Reuse Across Both Test Types

Domain tests call the builder and assert. JPA tests call the builder and `em.persist`.

### 33.2. Do Not Let Domain Builders Self-Persist

If a builder calls a repository or EntityManager, unit tests become DB-dependent. If the integration suite needs a persist helper, place it in a separate persistence fixture layer.

### 33.3. Do Not Rely on ID=1 or Row Insertion Order

Generated IDs can vary across test runs; SQL rows have no guaranteed order without `ORDER BY`.

---

## 34. Testing Equality and Identity

### 34.1. Value Object Money

Two Money instances with valid equal amounts and currencies are generally considered equal; use unit tests for `equals/hashCode`.

### 34.2. Entity PurchaseOrder

With generated IDs, `equals/hashCode` must be carefully designed. Two transient entities with null IDs should not automatically be considered the same identity. This `PurchaseOrder` example uses `Object`'s default reference equality, avoiding flawed ID-based implementations.

### 34.3. Provider Proxies

If the domain defines custom entity `equals/hashCode` and uses Hibernate proxies, add integration tests for proxy/loaded/detached cases when equality behavior matters. Simple unit tests do not fully simulate proxies.

### 34.4. Persistence Identity Map

Within the same persistence context, looking up an entity type and primary key normally returns the same managed identity. This differs from value equality and is not direct proof of a physical database round-trip.

---

## 35. Organizing the Test Suite by Speed and Reliability

One strategy:

```text
Fast suite (every commit)
  Domain unit tests
  Application service unit tests with fakes

Persistence suite (CI)
  JPA round-trip
  Cascade / orphan
  Embedded / enum
  Repository queries
  DB constraints

Transaction suite (CI)
  Optimistic locking
  Rollback
  Isolation / concurrent updates

Migration suite (CI/release)
  Fresh-install migrations
  Upgrade from old schema
  Hibernate validate
  Legacy data assertions

System suite
  HTTP security / serialization
  Critical business journeys
```

### 35.1. Do Not Duplicate Every Unit Edge Case in Integration Tests

For example, 20 permutations of invalid quantities belong in unit tests; JPA tests need representative valid persists, negative DB constraint paths, and real mapping risks.

### 35.2. Diagnose Failures by Layer

- Unit fail: Java/domain logic.
- JPA fail: annotation/provider/SQL relationship.
- Constraint fail: schema or fixture.
- Migration fail: versioned DDL/data evolution.
- System fail: orchestration/config/security/network.

Layering helps developers pinpoint root causes faster.

---

## 36. Common Pitfalls When Writing JPA Tests

| Pitfall | Problem | How to avoid |
|---|---|---|
| Asserting only on object before persist | No proof of persistence | Flush/clear/reload |
| Finding immediately in same EntityManager | L1 cache may return same instance | Clear/new context |
| Asserting ID = 1 | Generated IDs depend on environment | Assert non-null/unique |
| Asserting List order without ORDER mapping | SQL does not guarantee order | ORDER BY/@OrderColumn if needed |
| Testing DB constraints without flush | Error has not surfaced yet | Flush/commit |
| Catching any RuntimeException | False positive on wrong error type | Inspect root cause/constraint |
| Continuing to use failed transaction | DB/context may be unusable | Rollback/new context |
| Using H2 for PostgreSQL-specific SQL | Dialect not equivalent | Testcontainers target DB |
| Enabling create-drop in migration suite | Masks missing migrations | Flyway + validate |
| Using @DataJpaTest expecting commit | Rollback by default | Explicit transactions |
| Using two EMs with uncommitted seed | Isolation hides data | Commit seed |
| Mocking EntityManager | Skips metadata/SQL | Real provider test |
| Instantiating @Transactional bean via new | No proxy semantics | Obtain Spring bean |
| Accessing detached lazy collection | Possible LazyInitializationException | Fetch properly in transaction |
| Overly tight SQL count assertions | Provider/cache changes cause brittleness | Only when performance contract |
| Self-persisting builders | Unit tests depend on DB | Separate fixture layers |

---

## 37. When to Separate the Pure Domain Model from JPA Entities?

Two common designs exist:

**Same class as both domain entity and JPA entity:**

```text
PurchaseOrder.java
  @Entity + domain methods
```

Domain unit tests invoke methods directly. JPA mapping tests persist/read the same class. Less mapping boilerplate, though the domain depends on JPA annotations / no-arg constructors / access semantics.

**Separating domain and persistence models:**

```text
domain/PurchaseOrder          pure Java
persistence/JpaPurchaseOrder  @Entity
OrderMapper / JpaAdapter      conversion
```

Domain tests have no JPA dependency; adapter integration tests verify mappings between domain and DB. The trade-off is extra conversion code and state synchronization.

### 37.1. Both Approaches Require Clear Test Responsibilities

Do not judge an architecture as “purer” simply for having more layers; choose based on domain complexity, persistence constraints, and maintainability. Whether sharing or separating classes, do not skip mapping integration tests.

---

## 38. Building a Business Test Matrix

| Scenario | Domain unit | JPA integration | DB/migration |
|---|---|---|---|
| DRAFT upon creation | Primary | Representative round-trip | — |
| Forbid empty submit | Primary | No need to repeat all paths | — |
| Quantity > 0 | Primary | Optional representative | CHECK constraint |
| Mixed currency | Primary | When storage policy requires | — |
| Total calculation | Primary | Money round-trip | Precision |
| Duplicate SKU in Order | Primary | Parent/child mapping | UNIQUE(order_id,sku) |
| Generated ID | No | Primary | Identity DDL |
| Cascade insert | No | Primary | FK |
| Orphan delete | Domain collection behavior | Primary | DELETE/FK semantics |
| Enum value | Primary transition | STRING round-trip | Legacy enum migration |
| Optimistic conflict | No | Two transactions | Isolation |
| Service rollback | Service orchestration | Transaction integration | Committed state |
| JPQL findByStatus | No | Primary | Schema |
| Adding new column | No | Mapping validate | Upgrade migration |
| HTTP error 409 | No | Can test service | API/E2E |

This table is a **division of proof**, not a mandate to write all three tests for every row.

---

## 39. Exercise A — Separating Domain Tests from JPA Tests

Given the following test:

```java
@Test
void emptyOrderCannotSubmit() {
    var order = new PurchaseOrder("PO-EMPTY");

    em.persist(order);
    em.flush();

    assertThrows(
        IllegalStateException.class,
        order::submit);
}
```

1. State the exact testing objective.
2. Remove all unnecessary DB steps.
3. Write a plain Java unit test.
4. Write a separate integration test allowing persistence of a DRAFT Order.
5. Compare failure diagnostics and execution time.

---

## 40. Exercise B — Domain Invariant Coverage

1. Blank order code is rejected.
2. Quantity 0 is rejected.
3. Negative quantity is rejected.
4. Negative Money is rejected.
5. Amount with scale exceeding policy is rejected.
6. Mixed currencies are rejected.
7. Duplicate SKU is rejected.
8. Empty submit is rejected.
9. Successful submit.
10. Second submit is rejected.
11. Lines cannot be modified after submit.
12. Verify total with multiple prices/quantities.

All of this requires no database.

---

## 41. Exercise C — Persistence Round-Trip

1. Create a valid Order with two Lines.
2. Persist parent.
3. Flush, save parent/children IDs.
4. Clear.
5. Find Order by ID.
6. Assert orderCode/status.
7. Assert Line count and contents.
8. Assert Money unit price.
9. Assert FK `order_id` equals `child.getOrder().getId()`.
10. Use SQL to inspect columns if needed.
11. Compare with a test that only does `assertSame` in the same EntityManager.

---

## 42. Exercise D — Cascade and orphanRemoval

1. Persist parent with one Line.
2. Check child ID after flush.
3. Clear, reload parent.
4. Remove Line via domain method.
5. Flush/clear.
6. Find child returns null.
7. Try removing `orphanRemoval` in another sandbox.
8. Observe the difference.
9. Distinguish JPA cascade REMOVE from database ON DELETE CASCADE.
10. Verify not deleting a Line belonging to another Order.

---

## 43. Exercise E — DB Constraint Tests

1. Create `UNIQUE(order_code)`.
2. Insert two Orders with duplicate code in separate transactions.
3. Assert the exact unique violation.
4. Use native SQL to insert `quantity=0`, assert CHECK.
5. Use native SQL with a nonexistent `order_id`, assert FK.
6. Insert NULL into a required column, assert NOT NULL.
7. Verify exact SQLState/constraint name if supported by stack.
8. Rollback after negative tests.
9. Do not weaken the domain constructor just to let DB tests pass.

---

## 44. Exercise F — Optimistic Locking

1. Seed/commit a DRAFT Order with a Line.
2. Open two independent EntityManagers.
3. Load the same Order/version.
4. A submits and commits.
5. B submits the stale copy.
6. Assert optimistic conflict at flush/commit.
7. Rollback B.
8. Reload via a fresh context.
9. Assert the DB retains A's state.
10. Explain why a single EntityManager cannot be used to reproduce the conflict.

---

## 45. Exercise G — Schema Generation vs. Migration

1. Enable Hibernate `create-drop` on a disposable test DB.
2. Add a new column to the entity.
3. Run mapping tests, observe the new schema.
4. Disable `create-drop`; use Flyway and `validate`.
5. Intentionally omit the migration for the new column.
6. Observe startup/test failure.
7. Add the versioned migration.
8. Test fresh install.
9. Test upgrade from an older schema with data.
10. Document differences between the two test suites.

---

## 46. Exercise H — Repository Integration

1. Create DRAFT/SUBMITTED Orders.
2. Test `findByOrderCode`.
3. Test `findByStatus`.
4. Test empty result.
5. Test `ORDER BY` across multiple rows.
6. Test pagination by parent.
7. Test enum binding.
8. Test `persist/flush/clear` between arrange and assert.
9. Try an invalid JPQL attribute name in a sandbox.
10. Observe the error from the real provider.

---

## 47. Exercise I — Service Transaction

1. Create a Spring service with `@Transactional`.
2. Seed/commit Order.
3. Call service through the Spring bean/proxy.
4. Assert status persisted via a fresh context.
5. Make a DB operation fail mid-transaction.
6. Assert rollback with no partial rows.
7. Compare against calling `new Service(...)` directly.
8. Try self-invocation and analyze the proxy boundary.
9. Separate domain transition unit tests from transaction integration tests.

---

## 48. Exercise J — H2 and Testcontainers

1. Run the same mapping test on H2.
2. Run on PostgreSQL Testcontainers.
3. Compare ID generation.
4. Compare BigDecimal precision.
5. Check FK/CHECK/UNIQUE.
6. Try a PostgreSQL-specific native query.
7. Test optimistic conflicts.
8. Document the differences.
9. Choose the suite appropriate for the target DBMS.
10. Do not assume all H2 results are portable.

---

## 49. Exercise K — Test Fixture Isolation

1. Create a pure-Java `Orders` builder.
2. Reuse it in unit and integration tests.
3. Do not let the domain builder self-persist.
4. Do not assert specific generated IDs.
5. Do not depend on SQL row order.
6. Use unique business keys per test.
7. Run tests in parallel on isolated schemas if needed.
8. Test cleanup after failed transactions.
9. Verify test data does not leak between cases.

---

## 50. Exercise L — Layer-by-Layer Fault Diagnosis

Intentionally introduce these bugs:

1. Remove the positive quantity check in the constructor.
2. Change `@JoinColumn` to an incorrect name.
3. Omit the `unit_currency` column from the migration.
4. Remove `@Transactional` on the service.
5. Change `EnumType.STRING` to `ORDINAL`.

For each bug: which test fails first? Does the fault belong to domain, ORM, schema, transaction, or API? Which tests can still give false greens? How can the bug be detected faster without adding excessive integration tests?

---

## 51. Pre-Merge Checklist

| Question | Required confirmation |
|---|---|
| Do domain rules have DB-free unit tests? | Yes |
| Do tests avoid using EntityManager merely to verify Java methods? | Yes |
| Are negative/edge domain scenarios covered? | Yes |
| Is state uncorrupted after exceptions? | Yes |
| Are Money equality/BigDecimal checks accurate? | Yes |
| Do mapping tests use a real provider? | Yes |
| Do mapping tests use an appropriate DB? | Yes |
| Do round-trips perform flush/clear/find? | Yes |
| Is L1 cache not confused with persisted data? | Yes |
| Are generated IDs not hardcoded? | Yes |
| Is cascade persist verified? | Yes |
| Is orphan DELETE verified? | Yes |
| Is FK owning side correct? | Yes |
| Do @Embedded fields round-trip accurately? | Yes |
| Is enum representation verified when needed? | Yes |
| Do DB constraints have separate negative tests? | If critical |
| Is DB error root cause verified? | Yes |
| Are failed transactions rolled back / cleaned up? | Yes |
| Does @Version have a two-context test? | If concurrency needed |
| Is seed data committed before concurrent tests? | Yes |
| Are JPA queries tested with multiple records? | Yes |
| Are H2 limitations understood? | Yes |
| Are Testcontainers target DBMS used when needed? | Yes |
| Is the migration suite free from ORM auto-update masking? | Yes |
| Do fresh-install/upgrade tests exist? | If DB has history |
| Is Spring @DataJpaTest rollback understood? | Yes |
| Is service @Transactional tested via proxy? | When needed |
| Do assertions avoid relying on SQL row order without ORDER BY? | Yes |
| Is lazy fetching outside transactions handled? | Yes |
| Is the test suite layered and stable? | Yes |

---

## 52. Common Misconceptions

### 52.1. Having `@Entity` Means Every Test of the Class Must Use a DB

False. Domain methods are still Java and should be unit tested when appropriate.

### 52.2. Passing Domain Tests Means Mappings Are Definitely Right

False. Annotations, FKs, enum mappings, cascades, and DB schemas have not been tested.

### 52.3. Mocking EntityManager verify(persist) Is a Mapping Test

False. Mocks do not execute the JPA provider.

### 52.4. Persisting Then Finding in the Same EntityManager Proves SQL Round-Trip

Insufficient. The L1 identity map can return the same managed instance.

### 52.5. save Always Sends INSERT Immediately

Not by default. Flush/commit and ID generation strategy affect SQL timing.

### 52.6. @Column(nullable=false) Guarantees the Constructor Throws

No. That is mapping metadata, not a substitute for domain validation.

### 52.7. Decreasing List Size Proves orphanRemoval

No. You must verify child row DELETE after persistence synchronization.

### 52.8. @Version Only Needs Asserting an Incremented Number in Java

No. Optimistic locking requires two competing transactions.

### 52.9. Passing on H2 Guarantees Passing on PostgreSQL

No. Dialects, constraints, types, and locking differ.

### 52.10. @DataJpaTest Always Commits

No. This test slice rolls back by default, requiring explicit transaction tests when verifying commits.

### 52.11. Hibernate validate Checks Every Schema Feature

No. It is a scoped guardrail, not a substitute for CHECK/index/FK/data assertions.

### 52.12. Every Domain Edge Case Needs an Identical HTTP/DB Test

No. Partition coverage according to risk and appropriate layers.

### 52.13. Catching Any RuntimeException Suffices for Negative DB Tests

No. It can pass falsely due to an error completely different from the expected constraint.

### 52.14. Asserting ID=1 and Insertion Order Is Reliable

No. Generated IDs and SQL ordering change across test isolation, providers, and DBs.

### 52.15. Testing Spring @Transactional by Instantiating the Service Object Directly Suffices

No. Transaction proxy semantics must be tested on a Spring-managed bean.

---

## 53. Review Questions

1. How do domain unit tests and JPA mapping tests differ in objective?
2. Why does `new PurchaseOrder` not execute `@Column`?
3. When can an annotated entity class still be unit tested without a DB?
4. What is a domain invariant? Give three examples.
5. At which layer should `PurchaseOrder.submit()` be tested?
6. At which layer should `@JoinColumn` be tested?
7. Why is `flush` needed in a JPA test?
8. Why is `clear` needed before finding the entity again?
9. How can the L1 cache create false confidence?
10. Why does `assertSame(order, em.find(...))` not prove a DB round-trip?
11. What two types of tests apply to `@Embedded Money`?
12. Why is BigDecimal value equality a domain test?
13. Why are SQL precision/scale a mapping/DB test?
14. How should `CascadeType.ALL` be verified via the database?
15. How does `orphanRemoval=true` differ from removing from a Java List?
16. Which side owns an `@OneToMany(mappedBy)` and `@ManyToOne` relationship?
17. Why should the DB also enforce CHECK even when domain code guards quantity?
18. Why must UNIQUE constraints be tested inside real transactions?
19. Why does checking `existsByOrderCode` before insert still have a race condition?
20. When might the database report a unique error?
21. Why is rollback required once a SQL statement fails?
22. How is `EnumType.STRING` verified?
23. Why are unit tests on enum transitions insufficient?
24. What effect does `@Version` have on concurrent writes?
25. Why are two EntityManagers needed to test optimistic conflicts?
26. What problem arises from uncommitted seed data?
27. What type of test is a Mockito repository appropriate for?
28. Why does mocking a repository not validate JPQL?
29. What does `@DataJpaTest` do and what are its limitations?
30. How does datasource replacement affect Testcontainers?
31. In what relevant ways does H2 differ from PostgreSQL?
32. How do ORM `create-drop` tests differ from migration-aligned integration tests?
33. How can Hibernate `update` mask a migration bug?
34. How do fresh-install migration tests differ from upgrade-path migration tests?
35. Why must SQL ordering be explicitly defined when asserting?
36. Should generated IDs be hardcoded?
37. When are LAZY/fetch tests needed?
38. When do rollback tests need a new context?
39. Must a JPA entity and a domain model be the same class?
40. For a new project, what minimal domain unit and JPA mapping tests would you pick for `PurchaseOrder`?

---

## 54. Brief Summary

| Concern | Appropriate testing |
|---|---|
| Domain rules and states | Plain Java JUnit |
| Value object behavior | DB-free unit tests |
| Service coordinating dependencies | Unit/fake or service integration |
| Table/column/relationship mappings | JPA provider integration |
| Generated ID, cascade, orphanRemoval | JPA integration with flush/clear |
| Enum/embedded value round-trip | JPA integration |
| NOT NULL, FK, UNIQUE, CHECK | Target DB integration |
| Optimistic locking, rollback | Multiple transactions/contexts |
| Schema creation and upgrades | Migration integration |
| HTTP/security/serialization | API/E2E |

### Decision Rule

```text
             NEED TO VERIFY A BEHAVIOR
                           |
                           v
               Can it be proven using
                 plain Java objects?
                    /           \
                  YES           NO
                   |             |
                   v             v
             DOMAIN UNIT   Depends on JPA/SQL?
                 TEST          /         \
                             YES         NO
                              |           |
                              v           v
                       JPA INTEGRATION  Service/API/
                              |         External tests
                              v
                     Needs DB constraint,
                     locking, or migration?
                           /        \
                         YES        NO
                          |          |
                          v          v
                     DB/TRANSACTION  JPA round-trip
                      INTEGRATION    flush/clear/find
                          |          |
                          +----+-----+
                               |
                               v
                       Assert persistent
                     contract at right layer
```

**Takeaway:** Domain rule testing proves **business correctness** by calling Java methods on object state; JPA mapping testing proves **persistence contract correctness** when the provider executes SQL, lifecycle, transactions, and hydration against the database. Having `@Entity` does not force every behavior to be tested through a DB, nor can Mockito or Java constructors prove `@JoinColumn` or `orphanRemoval` work. A strong test suite pairs fast unit tests for edge cases with purposeful integration tests for mappings, constraints, and concurrency—each layer supplying evidence the other cannot replace.
